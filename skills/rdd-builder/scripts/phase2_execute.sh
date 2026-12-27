#!/usr/bin/env bash
# Phase 2: Worktree + Execute (TDD 5 步).
#
# No commit gate here: the former repository-wide `git status --porcelain`
# check rejected Phase 2 whenever ANY unrelated file was dirty (e.g. the
# agent's own .rddf/state/role.json), and it was inert for `openspec/` in
# projects where that directory is gitignored (git.openspec_tracked=false).
# Commit semantics for a change are enforced upstream by
# _lib/archive.sh::check_worktree_commits before archive.
set -euo pipefail

CHANGE_NAME="${1:-}"

# state root = canonical MAIN repo root (ADR-0033). Reuse the single bash
# implementation (`_lib/worktree.sh::main_repo_root`) — never the raw cwd: in
# a linked worktree the raw cwd makes `.rddf/wt/` resolve inside the worktree
# and P2 nests a second tree under `<worktree>/.rddf/wt/<name>`.
_rddf_state_root() {
    local pkg
    pkg="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]:-$0}")")/../../.." 2>/dev/null && pwd -P)"
    if [ -n "$pkg" ] && [ -f "$pkg/_lib/worktree.sh" ]; then
        # shellcheck source=/dev/null
        . "$pkg/_lib/worktree.sh"
        main_repo_root
    else
        printf '⚠️  RDD_PKG_ROOT_UNRESOLVED: 无法解析包根（self=%s）⇒ 回落 pwd\n' "${BASH_SOURCE[0]:-$0}" >&2
        pwd
    fi
}
PROJECT_ROOT="${PROJECT_ROOT:-$(_rddf_state_root)}"

AUTO_APPROVE=0
for arg in "$@"; do
    case "$arg" in
        --auto-approve) AUTO_APPROVE=1 ;;
    esac
done
export AUTO_APPROVE

if [ -z "$CHANGE_NAME" ]; then
    echo "phase2_execute.sh requires <change-name>" >&2
    exit 3
fi

echo "=== Phase 2: Worktree + Execute for $CHANGE_NAME ==="

# Resolve the rdd-workflow package root — the directory that CONTAINS
# `_lib/`. It is NOT the project root: in a user project `_lib/` lives under
# the installed rdd-workflow package (~/.agents/skills/rdd-workflow or
# <project>/.opencode/skills/rdd-workflow).
#
# Order matters: the package that OWNS this script is checked first. In a
# dev checkout (or a symlinked global install) that is the running code,
# whereas a project-local install may shadow it with an older copy.
_resolve_pkg_root() {
  local c here
  here="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../../.." 2>/dev/null && pwd -P)"  # package root of this script
  if [ -d "$here/_lib" ]; then
    printf '%s' "$here"
    return 0
  fi
  for c in \
    "$PROJECT_ROOT/.opencode/skills/rdd-workflow" \
    "$HOME/.agents/skills/rdd-workflow" \
    "$HOME/.agents/skills"
  do
    if [ -n "$c" ] && [ -d "$c/_lib" ]; then
      printf '%s' "$c"
      return 0
    fi
  done
  printf '⚠️  RDD_PKG_ROOT_UNRESOLVED: 无法解析包根（self=%s）\n' "${BASH_SOURCE[0]}" >&2
  return 1
}

PKG_ROOT="$(_resolve_pkg_root || true)"

_EXEC_ERR=$(mktemp)
EXEC_MODE=$(PKG_ROOT="$PKG_ROOT" PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" python3 -c "
import os, sys
root = os.environ.get('PKG_ROOT') or ''
if root:
    sys.path.insert(0, root)
from _lib.builder_handoff import read_builder_handoff
print(read_builder_handoff(
    os.environ['PROJECT_ROOT'], os.environ['CHANGE_NAME']
).get('execution_mode_decision', {}).get('mode', 'worktree'))
" 2>"$_EXEC_ERR") || EXEC_MODE=""
if [ -z "$EXEC_MODE" ]; then
    # Do not swallow the reason: a missing/corrupt builder state must not
    # silently downgrade the execution mode.
    echo "⚠️  could not read execution_mode_decision for '$CHANGE_NAME' — falling back to worktree mode" >&2
    [ -s "$_EXEC_ERR" ] && sed 's/^/    /' "$_EXEC_ERR" >&2
    EXEC_MODE="worktree"
fi
rm -f "$_EXEC_ERR"

# Set by the lightweight branch preparation below; they carry the fail-closed
# downgrade out into the handoff.
EXEC_MODE_REASON=""
BRANCH_BASE_SHA=""
BRANCH="openspec/$CHANGE_NAME"

# Carry the change's artifacts into the execution directory.
#
# `git worktree add` builds from HEAD, so files that were never committed are
# absent there. Without this, P2 fails with "plan file missing" for exactly the
# changes that are not committed yet.
#
# REENTRANCY CONTRACT (P2 may be re-run — a retry after a failed pre-check, or
# resuming the same change): carry is idempotent and NEVER overwrites an
# existing destination file whose content differs. The worktree is the
# AUTHORITATIVE copy (it is what gets implemented and verified) — clobbering it
# with the main repo's stale copy silently discards worktree edits. This is the
# most damaging for `.rddf/plans/<name>.md`, whose checkboxes are ticked during
# execution: a re-run would reset `[x]` back to `[ ]` and roll completion back.
#
# Rule: copy only when the destination is MISSING. When it exists and is
# identical ⇒ no-op. When it exists and differs ⇒ keep it, report the path on
# stderr (never silent, never fatal). Files that exist only in the worktree are
# never touched (we iterate the SOURCE side).
#
# The overwrite decision does NOT read the sha256 baseline: it is safe even
# when no baseline exists (no fail-open), and it leaves the archive-time
# four-cell truth table's inputs (main vs baseline vs worktree) untouched. This
# function must not refresh the baseline; `record_artifact_baseline` keeps its
# own idempotency.
#
# Single-process assumption: no lock. Two concurrent P2 runs for the same
# change are out of scope.
#
# Edge cases:
#   - src == dst (lightweight mode, or a worktree creation that fell back):
#     same location — nothing to carry over.
#   - source is a directory: judge per-file (don't create empty dirs specially).
#   - source is a regular file (.rddf/plans/<name>.md): single-file carry.
#   - source shape conflicts with an existing non-file destination, or the
#     source is not a regular file/dir (e.g. a symlink): report the path, never
#     abort P2 with a cryptic error.
#   - symlinks are not carried (`find -type f` skips them); they do not crash.
_carry_one() {
    local _src="$1" _dst="$2" _label="$3"
    local _f _rel _dstfile
    local -a _skipped=()
    if [ -d "$_src" ]; then
        while IFS= read -r -d '' _f; do
            _rel="${_f#"$_src"/}"
            _dstfile="$_dst/$_rel"
            if [ ! -e "$_dstfile" ]; then
                mkdir -p "$(dirname "$_dstfile")"
                cp -p "$_f" "$_dstfile"
            elif ! cmp -s "$_f" "$_dstfile"; then
                _skipped+=("$_label/$_rel")
            fi
        done < <(find "$_src" -type f -print0)
    elif [ -f "$_src" ]; then
        if [ ! -e "$_dst" ]; then
            mkdir -p "$(dirname "$_dst")"
            cp -p "$_src" "$_dst"
        elif ! cmp -s "$_src" "$_dst"; then
            _skipped+=("$_label")
        fi
    else
        # Shape conflict / non-regular source: report, never abort.
        _skipped+=("$_label")
    fi
    if [ "${#_skipped[@]}" -gt 0 ]; then
        # stderr only — stdout carries P2's structured output.
        echo "⚠️  P2 carry：worktree 内已存在且内容不同 ⇒ 不覆盖（worktree 是权威副本）：" >&2
        printf '     - %s\n' "${_skipped[@]}" >&2
    fi
}

# Context subtrees declared in `.rddf/project.yaml` `git.context_paths`
# (ignored by git but read by in-repo gates/tests). Same single entry point as
# `_carry_artifacts` => both worktree creation paths (main + lightweight
# fallback) are covered. Semantics: only fill MISSING files; never overwrite
# an existing different file; never delete. Output goes to stderr only
# (stdout carries P2's structured output).
#
# `RDDF_CONTEXT_CARRY=0` is a TEST-ONLY switch to prove the carry branch is
# load-bearing (mutation test, AC-4). It skips the whole helper on purpose.
_carry_worktree_context() {
    [ "${RDDF_CONTEXT_CARRY:-1}" = "0" ] && return 0
    [ -f "$PKG_ROOT/_lib/worktree_context_parity.py" ] || return 0
    [ -d "$EXEC_DIR" ] || return 0
    local _ctx_out
    _ctx_out="$(PYTHONPATH="$PKG_ROOT${PYTHONPATH:+:$PYTHONPATH}" \
        python3 -m _lib.worktree_context_parity carry \
        --main "$PROJECT_ROOT" --worktree "$EXEC_DIR" 2>&1 || true)"
    if [ -n "$_ctx_out" ]; then
        printf '%s\n' "$_ctx_out" >&2
    fi
}

_carry_artifacts() {
    local _rel _src _dst
    for _rel in "openspec/changes/$CHANGE_NAME" ".rddf/plans/$CHANGE_NAME.md"; do  # isolation-ok: 相对片段，稍后分别与 $PROJECT_ROOT / $EXEC_DIR 拼接
        _src="$PROJECT_ROOT/$_rel"
        _dst="$EXEC_DIR/$_rel"
        [ -e "$_src" ] || continue
        if [ "$_src" = "$_dst" ] || { [ -e "$_dst" ] && [ "$_src" -ef "$_dst" ]; }; then
            continue  # same location — nothing to carry over
        fi
        _carry_one "$_src" "$_dst" "$_rel"
    done
    _carry_worktree_context
}


# --- P2 前置检查（只读）----------------------------------------------------
# `git worktree add` builds the worktree from HEAD ⇒ whatever the MAIN repo
# gained after the recorded baseline — or never committed — is invisible inside
# it. Measured 2026-11-26: an authorization ledger entry committed in the main
# repo after P2 had to be merged into the worktree by hand.
#
# This check only REPORTS (commit sha + file list). It never commits and never
# merges — automating that is out of scope (and risky).
_p2_prereq_check() {
    local dirty base ahead
    dirty="$(git -C "$PROJECT_ROOT" status --porcelain --untracked-files=no 2>/dev/null || true)"
    if [ -n "$dirty" ]; then
        echo "⚠️  P2 前置检查：主仓有未提交的 tracked 改动 ⇒ worktree 从 HEAD 建，看不到它们" >&2
        printf '%s\n' "$dirty" | head -10 | sed 's/^/     /' >&2
        echo "   ⇒ 先把授权类产物（如台账 Entry）commit，再建 worktree" >&2
    fi
    base="$(PKG_ROOT="$PKG_ROOT" PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" python3 -c "
import os, sys
sys.path.insert(0, os.environ.get('PKG_ROOT') or '')
from _lib.builder_handoff import read_builder_handoff
handoff = read_builder_handoff(os.environ['PROJECT_ROOT'], os.environ['CHANGE_NAME'])
print((handoff.get('execution_mode_decision') or {}).get('branch_base_sha') or '')
" 2>/dev/null || true)"
    if [ -n "$base" ]; then
        ahead="$(git -C "$PROJECT_ROOT" rev-list --count "$base"..HEAD 2>/dev/null || echo 0)"
        if [ "$ahead" != "0" ]; then
            echo "⚠️  P2 前置检查：主仓 HEAD 领先上次 P2 基线 $base（$ahead 个 commit）" >&2
            echo "   这些产物在 worktree 里不可见（worktree 从该基线建）：" >&2
            git -C "$PROJECT_ROOT" diff --name-only "$base"..HEAD 2>/dev/null \
                | head -20 | sed 's/^/     /' >&2
        fi
    fi
}

if [ "$EXEC_MODE" = "worktree" ]; then
    # The worktree lives INSIDE the project, not inside whatever directory the
    # caller happened to be in. Without this, a caller whose cwd differs from
    # $PROJECT_ROOT (the phase-2 test does exactly that: it drives the script
    # against a throwaway repo while the cwd is the real repo) creates the
    # worktree — and the branch — in the WRONG repository: the real one got a
    # stray `openspec/<change>` branch and a full-tree checkout it never
    # asked for, and the fake repo got nothing.
    cd "$PROJECT_ROOT" || { echo "❌ cannot cd to project root: $PROJECT_ROOT" >&2; exit 3; }
    WT_PATH="$PROJECT_ROOT/.rddf/wt/$CHANGE_NAME"
    if [ ! -d "$WT_PATH" ]; then
        _p2_prereq_check
        # 建树失败 ⇒ **fail-closed**（不再回落主仓）。
        #
        # 为什么不能回落：回落会让实现**实际发生在主仓**，而 handoff 仍写
        # execution_mode=worktree / worktree_path=<主仓> ⇒ 实现位置与记录不一致
        # （下游「worktree 是权威副本」的机制会按错误前提工作）。
        # 降级分支（lightweight → worktree）对同一情形早已 fail-closed，
        # 并写明「a worktree that cannot be created must not silently degrade
        # into 'run in the main repo'」⇒ 同一条约束，主路径与降级路径必须一致。
        git worktree add "$WT_PATH" -b "$BRANCH" 2>/dev/null || {
            echo "❌ P2 中止：无法在 '$WT_PATH' 创建 worktree（分支 '$BRANCH' 可能已被占用或指向其它提交）" >&2
            echo "   请先删除或改名残留分支 '$BRANCH'，然后重跑 P2。" >&2
            echo "   （不回落主仓：handoff 声称的 worktree 模式必须与实际执行位置一致）" >&2
            exit 3
        }
    fi
    EXEC_DIR="$WT_PATH"
    _carry_artifacts
    # 面 B 的基线：carry 完成后记录每个文件的 sha256（写进 canonical state 根的 builder handoff）
    # ⇒ 归档时能区分「主仓被改过」与「worktree 被改过」（design D-1/D-3）。
    if [ -f "$PKG_ROOT/_lib/archive.sh" ]; then
        # shellcheck disable=SC1090
        ( . "$PKG_ROOT/_lib/worktree.sh" 2>/dev/null || true
          . "$PKG_ROOT/_lib/archive.sh" 2>/dev/null || true
          _STATE_ROOT="$(cd "$PROJECT_ROOT" 2>/dev/null && main_repo_root 2>/dev/null || echo "$PROJECT_ROOT")"
          record_artifact_baseline "$_STATE_ROOT" "$CHANGE_NAME" "$EXEC_DIR" ) || true
    fi
else
    # ── lightweight mode: the implementation branch must EXIST ──────────────
    # Until now this mode declared `branch="openspec/<name>"` in the handoff
    # without creating anything: a ghost branch. The verifier anchors on the
    # branch tip, so a change without a real ref could never be archived
    # (it only passed via an audited bypass).
    #
    # Policy (deliberately explicit — an ambiguous policy here is what
    # produced the ghost branch):
    #   ref missing                     → create it from the default tip
    #   ref exists, tip == default tip  → reuse it
    #   ref exists, tip != default tip  → fail closed → worktree mode
    # A failure to prepare the branch downgrades the mode to `worktree`;
    # the downgrade is written into the handoff's reason so the mode and the
    # reason never contradict the reality.
    BRANCH="openspec/$CHANGE_NAME"
    DEFAULT_BRANCH=""
    if [ -f "$PKG_ROOT/_lib/archive.sh" ]; then
        # shellcheck source=/dev/null
        source "$PKG_ROOT/_lib/archive.sh" 2>/dev/null || true
    fi
    if declare -f lightweight_branch_prepare >/dev/null 2>&1; then
        DEFAULT_BRANCH=$(cd "$PROJECT_ROOT" && find_default_branch 2>/dev/null || echo "")
        _prep_rc=0
        _prep_out=$(lightweight_branch_prepare "$PROJECT_ROOT" "$BRANCH" "$DEFAULT_BRANCH" 2>&1) || _prep_rc=$?
        _prep_reason=""
        while IFS= read -r _line; do
            case "$_line" in
                "base "*)
                    BRANCH_BASE_SHA="${_line#base }"
                    ;;
                "")
                    ;;
                *)
                    if [ -z "$_prep_reason" ]; then
                        _prep_reason="$_line"
                    fi
                    echo "  $_line"
                    ;;
            esac
        done <<< "$_prep_out"
        if [ "$_prep_rc" -ne 0 ]; then
            # Fail closed: the mode must match what actually happens. Record
            # the downgrade NOW — the worktree attempt below may fail, and an
            # aborted P2 must not leave a handoff claiming "lightweight".
            EXEC_MODE="worktree"
            EXEC_MODE_REASON="lightweight 不可用：$_prep_reason"
            PKG_ROOT="$PKG_ROOT" PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" \
            EXEC_MODE_REASON="$EXEC_MODE_REASON" python3 - <<'PYEOF' || true
import os, sys
if os.environ.get('PKG_ROOT'):
    sys.path.insert(0, os.environ['PKG_ROOT'])
from _lib.builder_handoff import read_builder_handoff, update_builder_handoff
existing = read_builder_handoff(os.environ['PROJECT_ROOT'], os.environ['CHANGE_NAME'])
decision = dict(existing.get('execution_mode_decision') or {})
decision['mode'] = 'worktree'
decision['reason'] = os.environ['EXEC_MODE_REASON']
update_builder_handoff(
    os.environ['PROJECT_ROOT'], os.environ['CHANGE_NAME'],
    execution_mode_decision=decision,
)
PYEOF
        fi
    else
        EXEC_MODE="worktree"
        EXEC_MODE_REASON="lightweight 不可用：找不到 _lib/archive.sh（无法建分支）"
    fi
    if [ "$EXEC_MODE" = "lightweight" ]; then
        EXEC_DIR="$PROJECT_ROOT"
    else
        # Fall back to the worktree path — but STRICTLY: a worktree that
        # cannot be created must not silently degrade into "run in the main
        # repo", because the handoff would then claim a mode that the
        # execution does not use.
        WT_PATH="$PROJECT_ROOT/.rddf/wt/$CHANGE_NAME"
        if [ ! -d "$WT_PATH" ]; then
            # `git worktree add` registers the worktree in the repository of the
            # CURRENT directory. Anchoring the path is not enough: without this
            # cd, the worktree would be created inside $PROJECT_ROOT but
            # registered in the CALLER's repository (observed: a stray
            # `openspec/<name>` branch + a prunable worktree entry left in the
            # real repo by the phase-2 test).
            cd "$PROJECT_ROOT" || { echo "❌ cannot cd to project root: $PROJECT_ROOT" >&2; exit 3; }
            git worktree add "$WT_PATH" -b "$BRANCH" 2>/dev/null || {
                echo "❌ lightweight 退回 worktree 模式失败：无法在 '$WT_PATH' 创建 worktree（分支 '$BRANCH' 可能已被占用或指向其它提交）" >&2
                echo "   $EXEC_MODE_REASON" >&2
                echo "   请先删除或改名残留分支 '$BRANCH'，然后重跑 P2。" >&2
                exit 3
            }
        fi
        EXEC_DIR="$WT_PATH"
        _carry_artifacts
        # 降级路径同样记基线（面 B 的四格真值表靠它区分「谁被改过」）⇒ 否则这条路径上
        # 「无基线」必然发生 ⇒ 冲突检测不可用（critic BLOCKER-3 的 ①）。
        if [ -f "$PKG_ROOT/_lib/archive.sh" ]; then
            # shellcheck disable=SC1090
            ( . "$PKG_ROOT/_lib/worktree.sh" 2>/dev/null || true
              . "$PKG_ROOT/_lib/archive.sh" 2>/dev/null || true
              _STATE_ROOT="$(cd "$PROJECT_ROOT" 2>/dev/null && main_repo_root 2>/dev/null || echo "$PROJECT_ROOT")"
              record_artifact_baseline "$_STATE_ROOT" "$CHANGE_NAME" "$EXEC_DIR" ) || true
        fi
    fi
fi

# ── build-directory hint ───────────────────────────────────────────────────
# A fresh worktree has no `build/` directory ⇒ the first full build can take
# many minutes (measured 2026-11-26: 19 minutes on a CMake project with large
# TUs) and the session burned 7 `sleep` polls waiting for it.
#
# ONE fixed-text line on stderr (stdout carries P2's structured output). The
# detection is read-only — no build is triggered, no cache is created, and the
# execution is not changed in any way. Projects that already use ccache (or
# reuse the main repo's build dir) simply ignore the line: the text only
# REFERENCES those options, it never detects them.
#
# Lightweight mode is excluded on purpose: there the "worktree" IS the main
# repo, where an existing `build/` is the normal case and the hint is noise.
if [ "$EXEC_MODE" = "worktree" ] && [ ! -d "$EXEC_DIR/build" ]; then
    echo "⚠️  worktree 内无 build/ 目录 ⇒ 首次构建可能较慢（建议后台任务 + 等完成通知，勿 sleep 轮询）" >&2
fi

# ── abort semantics ───────────────────────────────────────────────────────
# In lightweight mode the MAIN repo's HEAD is parked on `openspec/<name>`.
# If P2 then fails, the user's repo must not be left on that branch: the
# next change would start from the wrong base. The branch itself may stay
# (a leftover is reusable as long as its tip is the default tip — see
# lightweight_branch_prepare's three-tier policy).
_restore_head_on_abort() {
    local rc="${1:-0}"
    [ "$rc" -eq 0 ] && return 0
    if [ "${EXEC_MODE:-}" = "lightweight" ] && [ -n "${DEFAULT_BRANCH:-}" ]; then
        (cd "$PROJECT_ROOT" && git checkout "$DEFAULT_BRANCH" >/dev/null 2>&1) || true
        echo "⚠️  P2 失败（exit $rc）→ 主仓 HEAD 已回到 '$DEFAULT_BRANCH'" >&2
    fi
    return 0
}
trap '_abort_rc=$?; _restore_head_on_abort "$_abort_rc"' EXIT

cd "$EXEC_DIR"
if [ -f "$EXEC_DIR/.rddf/plans/$CHANGE_NAME.md" ]; then
    echo "Phase 2 worktree setup complete (mode=$EXEC_MODE, dir=$EXEC_DIR)"
else
    echo "plan file missing at $EXEC_DIR/.rddf/plans/$CHANGE_NAME.md" >&2
    exit 3
fi

cd "$PROJECT_ROOT"

PKG_ROOT="$PKG_ROOT" PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" EXEC_DIR="$EXEC_DIR" \
EXEC_MODE="$EXEC_MODE" EXEC_MODE_REASON="$EXEC_MODE_REASON" BRANCH_BASE_SHA="$BRANCH_BASE_SHA" \
python3 <<'PYEOF'
import os, sys
root = os.environ.get('PKG_ROOT') or ''
if root:
    sys.path.insert(0, root)
from _lib.builder_handoff import read_builder_handoff, update_builder_handoff
# Merge, not overwrite: a full write resets approval_status to its "pending"
# default (dropping P0's "approved") and any field written by another phase.
#
# execution_mode_decision must describe the mode that ACTUALLY ran. When the
# lightweight branch preparation failed closed, the mode was rewritten to
# "worktree" — leaving the old "lightweight" in the handoff would be a
# declaration that contradicts the execution (the ghost branch all over
# again, one level up).
existing = read_builder_handoff(
    os.environ['PROJECT_ROOT'], os.environ['CHANGE_NAME']
)
decision = dict(existing.get('execution_mode_decision') or {})
decision['mode'] = os.environ['EXEC_MODE']
reason = os.environ.get('EXEC_MODE_REASON') or ''
if reason:
    decision['reason'] = reason
base_sha = os.environ.get('BRANCH_BASE_SHA') or ''
if base_sha:
    decision['branch_base_sha'] = base_sha
update_builder_handoff(
    os.environ['PROJECT_ROOT'],
    os.environ['CHANGE_NAME'],
    current_phase="phase-2",
    # The setup step only PREPARES the worktree — the implementation has not
    # started. Writing "completed" here made every reader (a resumed session,
    # a board, any consumer of the handoff) believe the implementation was
    # done (measured 2026-11-26: 5 files changed, 0 tasks checked, handoff
    # said "completed"). "running" is the truth at this point; "completed" is
    # written by Phase 3, when the tasks are actually checked and the change
    # is archived.
    execution_status="running",
    execution_mode_decision=decision,
    worktree_path=os.environ['EXEC_DIR'],
    branch="openspec/%s" % os.environ['CHANGE_NAME'],
)
PYEOF

# Record execution progress (fix-iteration-tasks-total): a **bookkeeping**
# snapshot of the task counter into iteration.json. It is NOT the verifier's
# eligibility criterion — the queue is disk-derived
# (`_lib/verifier/discovery.py` counts the authoritative tasks.md), so there
# is nothing to update in iteration.json to make a change eligible. The live
# progress is the checked boxes in the authoritative tasks.md.
# Bookkeeping failure must not abort the phase.
PKG_ROOT="$PKG_ROOT" PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" EXEC_DIR="$EXEC_DIR" python3 - <<'PYEOF' || true
import os, sys
root = os.environ.get("PKG_ROOT") or ""
if root:
    sys.path.insert(0, root)
# NOTE: import via the skills._lib shim. `_lib/iteration/store.py` imports
# `skills._lib.iteration.schema`, so a direct `import _lib.iteration.X`
# re-enters the package initialisation and raises a circular-import
# ImportError (pre-existing; see the implementation record).
from skills._lib.iteration.writer import record_tasks_snapshot
msg = record_tasks_snapshot(
    os.environ["PROJECT_ROOT"],
    os.environ["CHANGE_NAME"],
    phase="execute",
    # EXEC_DIR is the **authoritative** root: the worktree in worktree mode,
    # the project root in lightweight mode. Reading tasks.md from PROJECT_ROOT
    # would see the stale P1 carry copy (0/8) and record a false 0/N.
    tasks_root=os.environ.get("EXEC_DIR") or os.environ["PROJECT_ROOT"],
)
if msg:
    print("  ⚠️  " + msg, file=sys.stderr)
PYEOF

exit 0