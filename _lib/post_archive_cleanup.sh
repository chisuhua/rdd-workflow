#!/usr/bin/env bash
# _lib/post_archive_cleanup.sh
#
# post_archive_cleanup <project_root> <change_name>
#
# Idempotent post-archive cleanup. After openspec archive <change_name>
# finishes moving files, this hook:
#   1. Syncs improvement-approved.md — moves any approved entry whose
#      matching archive/<date>-<name>/ dir exists into the
#      "## 已实施" section (delegates to state.sh::sweep_implemented_proposals).
#   2. Scans `git status --porcelain` for residue
#   3. Classifies into 3 buckets: deleted-tracked (whitelist), modified-critical (whitelist),
#      other (untouched)
#   4. git rm -f deleted-tracked items
#   5. git add modified-critical items (does NOT auto-commit them)
#   6. Auto-commit only the rm bucket (commit subject: chore(post-archive): clean
#      residue from <change_name>); idempotent no-op when buckets empty
#
# Env vars:
#   SKIP_POST_ARCHIVE_CLEANUP=yes        — early-return 0 (escape hatch)
#   DRY_RUN_POST_ARCHIVE_CLEANUP=yes     — echo actions instead of running git
#
# Exit codes:
#   0 — always (idempotent / non-blocking), except:
#   2 — the improvement 状态 write-back failed. The archive itself is NOT
#       rolled back (it already happened and is irreversible), but the step
#       is NOT complete: bookkeeping success is a precondition of "done"
#       (same semantics as quick_closeout.sh's outcome receipt).
#
# Root causes this hook fixes (see .rddf/improvements/post-archive-cleanup-hook.md
# and fix-proposal-approved-sync.md):
#   1. ship_archive.sh:256 cleanup_plan_file() uses rm -f instead of git rm
#   2. _lib/archive.sh:515 commit_archive_moves() only stages 3 paths, misses .rddf/
#   3. _lib/state.sh:452 check_dirty_key_files() is a sentinel that only warns
#   4. sweep_implemented_proposals is defined but no caller wired it
#      → improvement-approved.md drifts away from openspec/changes/archive/

set -uo pipefail

# Whitelist: deleted-tracked paths to git rm
_WHITELIST_DELETED_PATTERNS=(
  ".rddf/plans/"
  ".rddf/state/.arch-handoff.json.tmp"
  ".rddf/state/.plan-handoff.json.tmp"
  "openspec/changes/"
)

# Whitelist: modified-critical paths to git add (staged, not committed)
_WHITELIST_MODIFIED_PATTERNS=(
  "improvement-approved.md"
  "improvement-suggestions.md"
  ".rddf/improvement-approved.md"
  ".rddf/improvement-suggestions.md"
  "roadmap.md"
  ".rddf/roadmap.md"
)

# Check if a relative path matches any glob-style prefix in patterns.
_matches_prefix() {
  local path="$1"; shift
  for pat in "$@"; do
    case "$path" in
      ${pat}*) return 0 ;;
    esac
  done
  return 1
}

# _pac_is_pre_dirty <path> <pre_dirty...>
#   True when <path> was already modified before the sweeps ran.
_pac_is_pre_dirty() {
  local path="$1"; shift
  local p
  for p in "$@"; do
    [ "$p" = "$path" ] && return 0
  done
  return 1
}

# _pac_stage_sweep_only <project_root> <path> <pre_dir>
#   暂存「仅 sweep 产生的增量」而不夹带 sweep 前已有的他人改动。
#     index 内容 I（git show :path） + base = sweep 前快照 P + theirs = 当前 worktree Q
#     用 `git merge-file -p I P Q` 做三方合并 ⇒ 结果只含 Q 相对 P 的改动。
#   - 快照与当前一致（sweep 未改它）⇒ 不暂存 + 告警（留待人工处理）
#   - 无索引内容 / 合并冲突 ⇒ 不暂存 + 告警
#   - 成功 ⇒ hash-object -w + update-index --cacheinfo（只动索引，不动工作区）
_pac_stage_sweep_only() {
  local project_root="$1" path="$2" pre_dir="$3"
  local pre_file cur_file
  pre_file="$pre_dir/$(printf '%s' "$path" | tr '/' '_')"
  cur_file="$project_root/$path"

  if [ ! -f "$pre_file" ] || [ ! -f "$cur_file" ]; then
    echo "⚠️  未暂存 $path：sweep 前已脏（缺快照/工作区文件），留待人工处理" >&2
    return 0
  fi
  if cmp -s "$pre_file" "$cur_file"; then
    echo "⚠️  未暂存 $path：sweep 之前已被其它改动改脏（sweep 未修改它），留待人工处理" >&2
    return 0
  fi

  local tmp_idx tmp_base tmp_merged rc=0
  tmp_idx="$(mktemp)"; tmp_base="$(mktemp)"; tmp_merged="$(mktemp)"
  if ! git -C "$project_root" show ":$path" > "$tmp_idx" 2>/dev/null; then
    rm -f "$tmp_idx" "$tmp_base" "$tmp_merged"
    echo "⚠️  未暂存 $path：无法读取索引内容（sweep 前已脏），留待人工处理" >&2
    return 0
  fi
  cp "$pre_file" "$tmp_base"
  git merge-file -p "$tmp_idx" "$tmp_base" "$cur_file" > "$tmp_merged" 2>/dev/null || rc=$?
  if [ "$rc" -ne 0 ]; then
    rm -f "$tmp_idx" "$tmp_base" "$tmp_merged"
    echo "⚠️  未暂存 $path：sweep 增量与已有改动冲突，留待人工处理" >&2
    return 0
  fi
  local mode blob
  mode="$(git -C "$project_root" ls-files -s -- "$path" 2>/dev/null | awk 'NR==1{print $1}')"
  [ -z "$mode" ] && mode="100644"
  blob="$(git -C "$project_root" hash-object -w --stdin < "$tmp_merged")" || {
    rm -f "$tmp_idx" "$tmp_base" "$tmp_merged"
    echo "⚠️  未暂存 $path：写入 blob 失败，留待人工处理" >&2
    return 0
  }
  git -C "$project_root" update-index --cacheinfo "$mode,$blob,$path" || {
    rm -f "$tmp_idx" "$tmp_base" "$tmp_merged"
    echo "⚠️  未暂存 $path：更新索引失败，留待人工处理" >&2
    return 0
  }
  rm -f "$tmp_idx" "$tmp_base" "$tmp_merged"
  echo "🧹 staged (sweep-only): $path"
  return 0
}

# ---------------------------------------------------------------- improvement 状态写回
# P3 归档成功后，源 improvement 的 `状态` 必须是终态 —— 否则「change 已归档、
# 提案账本仍说待审查」的矛盾会在每一次归档复发（实测 1/456 个归档 change）。
#
# 复用 `_lib/cli/migrate_improvement_status_cmd.py::apply_terminal_status`
# （与 rdd-quick 收尾步同一函数 = 单一实现），**不**新写第二份终态写入逻辑。
#
# 名字解析顺序复用 `_lib/archive.sh` 的 file-presence guard（ADR-0065 Decision 2：
# 一个 improvement 可派生多个 change）：builder handoff 的 improvement_name
# → change 名回落 → 找不到就显式报出来。
#
# 退出码：0 = 已写入 / 已是终态 / 无 improvement 文件（显式提示）；
#         2 = 写回失败（记账未完成 ⇒ 该步不算完成）。
_pac_writeback_improvement_status() {
  local project_root="${1:-}" change_name="${2:-}"
  [ -n "$project_root" ] && [ -n "$change_name" ] || return 0

  # `_lib/` lives in the PACKAGE root in a user project
  # (~/.agents/skills/rdd-workflow/_lib), not in the project root ⇒ the
  # package root has to be on sys.path for the single implementation.
  local _pac_pkg_root
  _pac_pkg_root="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." 2>/dev/null && pwd -P)"

  PAC_ROOT="$project_root" PAC_CHANGE="$change_name" PAC_PKG_ROOT="$_pac_pkg_root" \
  python3 - <<'PYEOF'
import os
import sys

root = os.environ["PAC_ROOT"]
change = os.environ["PAC_CHANGE"]
pkg_root = os.environ.get("PAC_PKG_ROOT") or ""

for path in (pkg_root, root):
    if path and path not in sys.path:
        sys.path.insert(0, path)

try:
    from _lib.builder_handoff import read_builder_handoff
    from _lib.cli.migrate_improvement_status_cmd import apply_terminal_status
except Exception as exc:  # noqa: BLE001 - the step must fail loudly, not silently
    print(f"❌ post_archive_cleanup: cannot load the improvement-status writer: {exc}",
          file=sys.stderr)
    raise SystemExit(2)

# --- name resolution (same order as _lib/archive.sh's file-presence guard) ---
handoff = read_builder_handoff(root, change) or {}
name = handoff.get("improvement_name") or change

# --- archive date (archive/<yyyy>-<mm>-<dd>-<change>/) ---------------------
date = ""
archive_root = os.path.join(root, "openspec", "changes", "archive")
if os.path.isdir(archive_root):
    for entry in sorted(os.listdir(archive_root)):
        if entry.endswith("-" + change):
            parts = entry.split("-")[:3]
            if len(parts) == 3:
                date = "-".join(parts)
                break

if not date:
    print(f"⚠  post_archive_cleanup: no archive directory for {change!r} under "
          f"{archive_root} ⇒ the improvement 状态 write-back was skipped",
          file=sys.stderr)
    raise SystemExit(0)

result = apply_terminal_status(root, name, source="archived", date=date)
if result == "failed":
    print(f"❌ post_archive_cleanup: could not write the terminal 状态 of improvement "
          f"{name!r} (change {change!r})", file=sys.stderr)
    raise SystemExit(2)
if result == "absent":
    print(f"⚠  post_archive_cleanup: no improvement file for {name!r} "
          f"(change {change!r}) ⇒ nothing to mark", file=sys.stderr)
elif result == "already":
    print(f"✅ improvement {name} — 状态已是终态（无需写回）")
else:
    print(f"✅ improvement {name} — 状态已写回终态（{date} 归档）")
PYEOF
}

post_archive_cleanup() {
  local project_root="${1:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
  local change_name="${2:-}"
  local dry_run="${DRY_RUN_POST_ARCHIVE_CLEANUP:-no}"
  local skip="${SKIP_POST_ARCHIVE_CLEANUP:-no}"

  if [ "$skip" = "yes" ]; then
    echo "⏭️  post_archive_cleanup: SKIPPED (SKIP_POST_ARCHIVE_CLEANUP=yes)"
    return 0
  fi

  cd "$project_root" || { echo "❌ post_archive_cleanup: cannot cd to $project_root" >&2; return 1; }

  # --- pre-sweep snapshot (AC-4): record which whitelisted files were ALREADY
  # dirty (and their pre-sweep content) BEFORE any sweep runs, so the staging
  # step can tell "sweep changed this" from "another session already changed it".
  local _pac_pre_dir _pac_pre_dirty=() _pac_line _pac_path
  _pac_pre_dir="$(mktemp -d)"
  while IFS= read -r _pac_line; do
    [ -z "$_pac_line" ] && continue
    _pac_path="${_pac_line:3}"
    case "$_pac_path" in *" -> "*) _pac_path="${_pac_path##* -> }" ;; esac
    [ -z "$_pac_path" ] && continue
    if _matches_prefix "$_pac_path" "${_WHITELIST_MODIFIED_PATTERNS[@]}"; then
      _pac_pre_dirty+=("$_pac_path")
      if [ -f "$project_root/$_pac_path" ]; then
        cp "$project_root/$_pac_path" "$_pac_pre_dir/$(printf '%s' "$_pac_path" | tr '/' '_')" 2>/dev/null || true
      fi
    fi
  done < <(git -C "$project_root" status --porcelain --untracked-files=no 2>/dev/null || true)

  # Sync improvement-approved.md with archive/ tree. Idempotent + non-blocking.
  # state.sh ships with this library, not with the project: in a user project
  # `_lib/` lives in the install tree (~/.agents/skills/_lib or
  # <project>/.opencode/skills/rdd-workflow/_lib). Prefer the project copy when
  # present (dev checkout), otherwise fall back to this library's own directory
  # — mirroring the _LIB_DIR self-discovery used by archive.sh.
  local _cleanup_lib_dir _state_sh=""
  _cleanup_lib_dir="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd)"
  if [ -f "$project_root/_lib/state.sh" ]; then
    _state_sh="$project_root/_lib/state.sh"
  elif [ -n "$_cleanup_lib_dir" ] && [ -f "$_cleanup_lib_dir/state.sh" ]; then
    _state_sh="$_cleanup_lib_dir/state.sh"
  fi
  if [ -n "$_state_sh" ]; then
    # shellcheck source=/dev/null
    if ! source "$_state_sh"; then
      echo "⚠️  post_archive_cleanup: failed to source $_state_sh — skipping proposal sync" >&2
    fi
  else
    echo "⚠️  post_archive_cleanup: state.sh not found — skipping proposal sync" >&2
  fi
  if declare -f sweep_implemented_proposals > /dev/null 2>&1; then
    sweep_implemented_proposals "$project_root" || true
  fi
  # Ghost rows in the suggestions table: proposals that already moved into the
  # approved index (approved / implemented) but are still listed as 待审查.
  # The sweep existed but had NO caller ⇒ 28 such rows accumulated
  # (measured 2026-12-06). The archive cleanup is the natural caller: it
  # already syncs the approved index above.
  if declare -f sweep_stale_suggestions > /dev/null 2>&1; then
    sweep_stale_suggestions "$project_root" || true
  fi

  # Remove the change's plan file. It is per-change scratch, and the archive is
  # the last place that knows the change name — relying on "somebody already
  # deleted it" kept 104 stale plans for archived changes on disk.
  #
  # History: `cleanup_plan_file()` used to live in
  # skills/guide-ship/scripts/ship_archive.sh and disappeared with the v4 stage
  # merge (ADR-0043 / ADR-0044 / ADR-0048). The whitelist below only ever saw a
  # ` D` entry when something ELSE had deleted the file first, so the hook went
  # silent for exactly the case it was written for.
  local plan_rel=".rddf/plans/${change_name}.md"
  if [ -n "$change_name" ] && [ -e "$project_root/$plan_rel" ]; then
    if [ "$dry_run" = "yes" ]; then
      printf '   would remove %s\n' "$plan_rel"
    elif git -C "$project_root" ls-files --error-unmatch "$plan_rel" >/dev/null 2>&1; then
      git -C "$project_root" rm -f -- "$plan_rel" 1>/dev/null
      printf '🧹 removed plan file: %s\n' "$plan_rel"
    else
      rm -f -- "$project_root/$plan_rel"
      printf '🧹 removed untracked plan file: %s\n' "$plan_rel"
    fi
  fi

  # Build maps of basename → paths matching each bucket
  local modified_to_add=()
  local deleted_to_rm=()

  while IFS= read -r line; do
    # porcelain v1 format: XY <path>
    # X = index status, Y = worktree status
    local x="${line:0:1}" y="${line:1:1}"
    local path="${line:3}"
    [ -z "$path" ] && continue

    # Strip leading "renamed: " / "copied: " etc. prefix if any (defensive)
    case "$x$y" in
      ' D')   # deleted in worktree, not staged
        if _matches_prefix "$path" "${_WHITELIST_DELETED_PATTERNS[@]}"; then
          # openspec/changes/<name>/* requires archive-presence check to prevent
          # accidental deletion of active (non-archived) changes.
          case "$path" in
            openspec/changes/archive/*) ;;
            openspec/changes/*)
              name=$(echo "$path" | cut -d/ -f3)
              if compgen -G "openspec/changes/archive/[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-$name" > /dev/null; then
                deleted_to_rm+=("$path")
              else
                echo "⚠️  skip $path (no archive/<date>-$name/)" >&2
              fi
              ;;
            *)
              deleted_to_rm+=("$path")
              ;;
          esac
        fi
        ;;
      'M '|'A '|' M')  # modified/added in index, or modified in worktree
        if _matches_prefix "$path" "${_WHITELIST_MODIFIED_PATTERNS[@]}"; then
          if _pac_is_pre_dirty "$path" "${_pac_pre_dirty[@]}"; then
            _pac_stage_sweep_only "$project_root" "$path" "$_pac_pre_dir"
          else
            modified_to_add+=("$path")
          fi
        fi
        ;;
      'MM'|'AM'|'MD'|'MA')  # also modified in worktree
        if _matches_prefix "$path" "${_WHITELIST_MODIFIED_PATTERNS[@]}"; then
          if _pac_is_pre_dirty "$path" "${_pac_pre_dirty[@]}"; then
            _pac_stage_sweep_only "$project_root" "$path" "$_pac_pre_dir"
          else
            modified_to_add+=("$path")
          fi
        fi
        ;;
    esac
  done < <(git status --porcelain)

  # Apply: git rm deleted bucket
  if [ "${#deleted_to_rm[@]}" -gt 0 ]; then
    if [ "$dry_run" = "yes" ]; then
      printf '   would git rm -f %s\n' "${deleted_to_rm[@]}"
    else
      git rm -f "${deleted_to_rm[@]}" 1>/dev/null
      printf '🧹 cleaned: %s\n' "${deleted_to_rm[@]}"
    fi
  fi

  # Apply: git add modified bucket (only staged, not committed)
  if [ "${#modified_to_add[@]}" -gt 0 ]; then
    if [ "$dry_run" = "yes" ]; then
      printf '   would git add %s\n' "${modified_to_add[@]}"
    else
      git add "${modified_to_add[@]}" 1>/dev/null
      printf '🧹 staged: %s\n' "${modified_to_add[@]}"
    fi
  fi

  # (reduce-archive-commit-noise v2.2.4+): 不再独立 commit cleanup —
  # 由 archive_change 主体 commit 通过 --amend 合并 cleanup stage,
  # 消除每个 archive 多个 commit 的 git history noise。
  # 阶段已 git rm + git add 完成,留给 caller amend。

  # ---------------------------------------------------------------- improvement 状态写回
  # P3 归档成功 ⇒ 源 improvement 的 `状态` 必须是终态。两条归档路径
  # （worktree 模式经 archive.sh、lightweight 模式经 phase3_archive.sh）
  # 都经过本函数 ⇒ 挂在这里 = 一个调用点覆盖两种模式。
  #
  # 写回放在残留清理**之后**：写回失败不得连带跳过残留清理（那会让归档
  # 留下比现在更多的残渣）。写回失败时**不**回滚归档（openspec archive 已
  # 发生、不可逆），但该步**不算完成**：stderr 显式报错 + 返回非 0
  # （记账成功才算该步完成，与 quick_closeout 的 outcome 收据同构）。
  #
  # 写回改动的 improvement 文件**不**自动 stage：本 hook 的 modified 白名单
  # （improvement-approved.md / improvement-suggestions.md / roadmap.md）刻意
  # 不含 `.rddf/improvements/`（内容文件留给作者提交），此处不越权。
  rm -rf "$_pac_pre_dir" 2>/dev/null || true

  _pac_writeback_improvement_status "$project_root" "$change_name"
  local _pac_rc=$?
  if [ "$_pac_rc" -ne 0 ]; then
    echo "❌ post_archive_cleanup: improvement 状态写回失败（记账未完成 ⇒ 该步不算完成）" >&2
    return "$_pac_rc"
  fi

  return 0
}

# Executed directly instead of sourced? Say so. Running this library with
# `bash` used to be a silent no-op with exit 0 — that failure mode is how the
# improvement-approved.md sync went missing (doctor proposal-section CRITICAL).
if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  echo "❌ post_archive_cleanup.sh is a library, not a script." >&2
  echo "   source it, then call: post_archive_cleanup <project_root> <change_name>" >&2
  exit 2
fi
