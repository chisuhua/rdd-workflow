#!/usr/bin/env bash
# _lib/quick_closeout.sh
#
# rdd-quick mode (a) 的归档收口入口 —— ADR-0067 的实现载体。
#
# 形态：**纯库**（不是脚本）。直接执行 ⇒ fail loud（exit 2）。
#   先例：`_lib/post_archive_cleanup.sh` 尾段明写「直接执行曾被视为静默 no-op，
#   而这正是 improvement-approved 同步丢失的成因」。双形态（既能 source 又能
#   直接跑）会让「忘传参 ⇒ 静默成功」成为默认失败模式，与本篇要修的主题相悖。
#
# 用法:
#   source _lib/quick_closeout.sh
#   quick_closeout <change-name> [--assume-mode-a]
#
# 环境:
#   PROJECT_ROOT              项目根（缺省 = 当前目录）
#   RDDF_QUICK_CLOSEOUT_SKIP  唯一逃生口：逗号分隔的步骤名，见 _QC_STEPS。
#                             只跳过**命名**的步骤，且每跳过一个都写审计
#                             （stderr + .rddf/state/.quick-closeout-audit.jsonl）。
#                             未知名 ⇒ 拒绝（exit 2）：拼错一个字母就静默不生效，
#                             正是本入口要消灭的失败模式。
#
# 退出码:
#   0  全成功（或 --dry-run-mode 的判定输出）
#   2  参数 / 前置守卫拒绝（未做任何写）
#   3  归档成功但记账收口失败（输出 partial；ADR-0067 Decision 2/6）
#
# 设计约束（ADR-0067）:
#   - 入口落在 `_lib/` 侧，**不在** `skills/rdd-quick/` 下（Decision 1 / V-10）
#   - quick 自身不写四阶段账；写由本入口完成（Decision 1）
#   - `plan_path` 由本入口带参数传给既有写入函数（Decision 7）
#   - 半完成态写 `unverified`（Decision 6），不写 `completed`
#   - 归档侧步骤逐项复用（Decision 9），不复制实现

# 本文件是**库**：不设 shell 选项（`set -e/-u/pipefail`），否则会污染 source 它的
# 调用方 shell。代价是变量拼错不再报错 ⇒ 入口函数对每个外部变量都用 `${x:-}` 取值。

_QC_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd)"

# ---------------------------------------------------------------- 库自检
if [ "${BASH_SOURCE[0]}" = "$0" ]; then
    echo "❌ quick_closeout.sh is a library, not a script." >&2
    echo "   source it, then call: quick_closeout <change-name> [--assume-mode-a]" >&2
    exit 2
fi

# ---------------------------------------------------------------- 根
_quick_closeout_root() {
    printf '%s\n' "${PROJECT_ROOT:-$(pwd)}"
}

# ---------------------------------------------------------------- mode 判定
# 三来源（ADR-0067 Decision 4），按优先级取第一个命中者：
#   1. .rddf/state/rdd-quick-context.json 的 from_builder
#   2. .rddf/state/builder/<change>.json 的 approval_status=dispatched_to_quick
#   3. 磁盘事实：.rddf/plans/quick-<change>.md 且 openspec/changes/archive/*-<change>
# 皆缺 ⇒ mode-b（保守：宁可不收口，也不误改四阶段账）
_quick_closeout_detect_mode() {
    local root="$1" change="$2"
    local ctx="$root/.rddf/state/rdd-quick-context.json"

    if [ -f "$ctx" ]; then
        local fb
        fb=$(QC_JSON="$ctx" python3 -c 'import json,os
try:
    print(json.load(open(os.environ["QC_JSON"], encoding="utf-8")).get("from_builder", False))
except Exception:
    print(False)' 2>/dev/null)
        [ "$fb" = "True" ] && { printf 'mode-a\n'; return 0; }
    fi

    local bh="$root/.rddf/state/builder/$change.json"
    if [ -f "$bh" ]; then
        local st
        st=$(QC_JSON="$bh" python3 -c 'import json,os
try:
    print(json.load(open(os.environ["QC_JSON"], encoding="utf-8")).get("approval_status", ""))
except Exception:
    print("")' 2>/dev/null)
        [ "$st" = "dispatched_to_quick" ] && { printf 'mode-a\n'; return 0; }
    fi

    if [ -f "$root/.rddf/plans/quick-$change.md" ] \
       && ls -1d "$root"/openspec/changes/archive/*-"$change" >/dev/null 2>&1; then
        printf 'mode-a\n'; return 0
    fi

    printf 'mode-b\n'
}

# ---------------------------------------------------------------- 记账（直调既有 python 入口）
# `mark_iteration_archived` 的 shell 包装只传 sha（`_lib/archive.sh:1553-1554`），
# 而 mode (a) 需要 plan_path ⇒ 直调其底层。**不复制**任何实现（Decision 1）。
_qc_iteration_closeout() {
    local root="$1" change="$2" plan_path="$3" sha="${4:-}" overwrite="${5:-}"
    # ⚠ 包根（含 `skills/` 的那一层 = 本库所在树的根）也要进 sys.path，且排在
    #   `$root` 之前：否则 linked worktree 下会回落到 .pth 指向的主仓副本
    #   （同一模块两个版本 ⇒ 新增参数对不上，实测 TypeError）。
    local pkg_root
    pkg_root="$(cd "$_QC_LIB_DIR/.." 2>/dev/null && pwd)"
    QC_ROOT="$root" QC_PKG_ROOT="$pkg_root" QC_CHANGE="$change" QC_PLAN="$plan_path" QC_SHA="$sha" \
    QC_OVERWRITE="$overwrite" python3 -c 'import os,sys
root = os.environ["QC_ROOT"]
for _p in (os.environ.get("QC_PKG_ROOT") or "", root):
    if _p and _p not in sys.path:
        sys.path.insert(0, _p)
from skills._lib.iteration.post_archive import sync_iteration_after_archive
warning = sync_iteration_after_archive(
    root,
    os.environ["QC_CHANGE"],
    archive_commit_sha=(os.environ.get("QC_SHA") or None),
    plan_path=os.environ["QC_PLAN"],
    overwrite_archive_commit_sha=(os.environ.get("QC_OVERWRITE") or "") == "overwrite",
)
if warning:
    print(warning, file=sys.stderr)
    sys.exit(1)'
}

_qc_prune_handoff() {
    local root="$1" change="$2"
    QC_ROOT="$root" QC_CHANGE="$change" python3 -c 'import os,sys
root = os.environ["QC_ROOT"]
sys.path.insert(0, root)
from skills._lib.planner_handoff import prune_change_from_handoff
prune_change_from_handoff(root, os.environ["QC_CHANGE"])' || true
}

# 半完成态的统一收尾：partial 文案 + 失败文案 + 一行 unverified 审计（AC-9）
_qc_fail_partial() {
    local root="$1" change="$2" total="$3" outcome="${4:-unverified}"
    _qc_write_outcome "$root" "$change" "$outcome" || true
    _qc_history_unverified "$root" "$change" "$total" || true
    echo "partial: archive succeeded but bookkeeping failed for '$change'" >&2
    echo "quick closeout failed: $change" >&2
}

# 半完成态写**一行**审计（ADR-0067 Decision 6）：schema 的 outcome 无「失败」值，
# 用既有 `unverified` + `verdict_summary.fail >= 1` 表达。**不是零行** —— 零行会
# 让这次执行不可追。判据只统计本函数写的条目（`cleanup_context.sh` 的非 schema
# 行是既存缺陷，另案）。
_qc_history_unverified() {
    local root="$1" change="$2" total="$3"
    local history="${RDDF_QUICK_HISTORY_FILE:-$root/.rddf/state/.quick-history.jsonl}"
    QC_ROOT="$root" QC_CHANGE="$change" QC_TOTAL="$total" QC_HIST="$history" \
    python3 -c 'import os, sys
from datetime import datetime, timezone
root = os.environ["QC_ROOT"]
sys.path.insert(0, root)
from skills._lib.quick_history import append_entry
now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
total = int(os.environ["QC_TOTAL"] or 0)
entry = {
    "name": "quick-" + os.environ["QC_CHANGE"],
    "started_at": now,
    "ended_at": now,
    "plan_file": ".rddf/plans/quick-%s.md" % os.environ["QC_CHANGE"],
    "complexity": "simple",
    "reviewed_by": [],
    "verdict_summary": {"total": total, "pass": 0, "fail": max(total, 1)},
    "retry_count": 0,
    "outcome": "unverified",
    "commit_sha": None,
    "upgraded_to_change": None,
}
from pathlib import Path
append_entry(entry, Path(os.environ["QC_HIST"]))
print("audit: one line written with outcome=unverified")'
}

# ---------------------------------------------------------------- improvement 状态写回
# AC-12 的后半句：收口后该 improvement **文件自身**的 `状态:` 必须变成终态。
# 复用 `_lib/cli/migrate_improvement_status_cmd.py::apply_terminal_status`（单一实现），
# **不用**批量命令 `rddf migrate-improvement-status --apply` —— 那会顺带改写其它
# improvement 的文件，超出本次收口的范围。
_qc_improvement_status() {
    local root="$1" change="$2"
    local date
    date="$(ls -1d "$root"/openspec/changes/archive/*-"$change" 2>/dev/null \
            | head -1 | xargs -r -n1 basename | cut -d- -f1-3)"
    QC_ROOT="$root" QC_CHANGE="$change" QC_DATE="${date:-}" python3 -c 'import os, sys
root = os.environ["QC_ROOT"]
sys.path.insert(0, root)
from _lib.builder_handoff import read_builder_handoff
from _lib.cli.migrate_improvement_status_cmd import apply_terminal_status

change = os.environ["QC_CHANGE"]
date = os.environ.get("QC_DATE") or ""
if not date:
    print("WARNING: no archive directory for %r — skipping the improvement 状态 write-back"
          % change, file=sys.stderr)
    raise SystemExit(0)

handoff = read_builder_handoff(root, change) or {}
# ADR-0065 Decision 2: 一个 improvement 可派生多个 change，故名字优先取 handoff。
name = handoff.get("improvement_name") or change
result = apply_terminal_status(root, name, source="archived", date=date)
if result == "failed":
    print("WARNING: could not write the terminal 状态 of improvement %r" % name,
          file=sys.stderr)
    raise SystemExit(1)
if result == "absent":
    print("note: no improvement file for %r — nothing to mark" % name, file=sys.stderr)'
}

_qc_write_outcome() {
    local root="$1" change="$2" outcome="$3"
    QC_ROOT="$root" QC_CHANGE="$change" QC_OUTCOME="$outcome" python3 -c 'import os,sys
root = os.environ["QC_ROOT"]
sys.path.insert(0, root)
from skills._lib.builder_handoff import update_builder_handoff
update_builder_handoff(root, os.environ["QC_CHANGE"], dispatch_quick_outcome=os.environ["QC_OUTCOME"])'
}

# ---------------------------------------------------------------- 0 AC / plan 存在
_qc_plan_ac_count() {
    local root="$1" change="$2"
    local plan="$root/.rddf/plans/quick-$change.md"
    [ -f "$plan" ] || { printf '0\n'; return 0; }
    QC_PLAN="$plan" python3 -c 'import os,re
text = open(os.environ["QC_PLAN"], encoding="utf-8").read()
m = re.search(r"^##\s+(?:验收标准|Acceptance Criteria|Acceptance)(?:\s*\([^)]*\))?\s*$", text, re.M)
if not m:
    print(0); raise SystemExit
sec = text[m.end():]
nxt = re.search(r"^##\s", sec, re.M)
if nxt:
    sec = sec[:nxt.start()]
print(len(re.findall(r"^- \[[ xX]\]", sec, re.M)))'
}

# ---------------------------------------------------------------- 主体
_quick_closeout_run() {
    local root="$1" change="$2"
    local plan_path=".rddf/plans/quick-$change.md"
    local tracked="true"

    # 0. 双根断言（AC-20）：本入口只服务原地执行（mode (a) 无 worktree）
    local repo_toplevel
    repo_toplevel="$(git -C "$root" rev-parse --show-toplevel 2>/dev/null || printf '%s' "$root")"
    if [ "$repo_toplevel" != "$root" ]; then
        echo "ERROR: quick_closeout must run at the project root (got root=$root, toplevel=$repo_toplevel)" >&2
        return 2
    fi

    # 1. tracked 态（决定 amend 与 archive_commit_sha 语义）
    if [ -f "$root/.rddf/project.yaml" ] && [ -f "$_QC_LIB_DIR/project_config.sh" ]; then
        # shellcheck source=/dev/null
        . "$_QC_LIB_DIR/project_config.sh"
        tracked="$(PROJECT_ROOT="$root" project_yaml_get "git.openspec_tracked" "true")"
        case "$tracked" in False|false) tracked="false" ;; *) tracked="true" ;; esac
    fi

    # 2. 脏工作区守卫（AC-18）：非白名单 staged 改动 ⇒ 拒绝
    local staged f allowed=no
    staged="$(git -C "$root" diff --cached --name-only 2>/dev/null || true)"
    if [ -n "$staged" ]; then
        while IFS= read -r f; do
            [ -z "$f" ] && continue
            case "$f" in
                openspec/changes/*|openspec/specs/*|.rddf/plans/*|.rddf/improvement-approved.md) ;;
                *) allowed=yes ;;
            esac
        done <<< "$staged"
        if [ "$allowed" = "yes" ]; then
            echo "ERROR: non-whitelisted staged changes present; refusing to amend them into an archive commit" >&2
            printf '%s\n' "$staged" | sed 's/^/       /' >&2
            return 2
        fi
    fi

    # 3. 0 AC 判失败（AC-14）
    local ac_count
    ac_count="$(_qc_plan_ac_count "$root" "$change")"
    if [ "$ac_count" -eq 0 ]; then
        echo "ERROR: plan '$plan_path' has no acceptance criteria (0 AC) ⇒ refusing to archive" >&2
        return 2
    fi

    # 3.5 iteration.json **文件**缺失 ⇒ 显式 3（不静默 0）：
    #     `_lib/archive.sh:1526-1529` 现在静默 return 0 ⇒ 收口会报成功但账本没动。
    if [ ! -f "$root/.rddf/state/iteration.json" ]; then
        echo "quick closeout failed: $change" >&2
        echo "ERROR: iteration.json missing at $root/.rddf/state/iteration.json — cannot reconcile the ledger" >&2
        _qc_history_unverified "$root" "$change" "$ac_count" || true
        return 3
    fi

    # 4. 归档侧库
    if [ -f "$_QC_LIB_DIR/archive.sh" ]; then
        # shellcheck source=/dev/null
        . "$_QC_LIB_DIR/archive.sh"
    else
        echo "ERROR: _lib/archive.sh not found next to quick_closeout.sh" >&2
        return 2
    fi
    if [ -f "$_QC_LIB_DIR/post_archive_cleanup.sh" ]; then
        # shellcheck source=/dev/null
        . "$_QC_LIB_DIR/post_archive_cleanup.sh"
    fi

    # 5. delta 预检（AC-14 的 delta 部分）
    #    ⚠ 「目标 capability 存在性」与「delta 形态预检」同属 delta 预检 ⇒ 共用
    #    同一个 skip 语义（_qc_skip_step ... preflight），不另开旁路口。
    #    （守卫本身住在 _lib/archive.sh，本文件已在 :281 source 它。）
    if ! _qc_skip_step "$root" "$change" preflight; then
        if declare -f archive_delta_target_check >/dev/null 2>&1; then
            ( cd "$root" && archive_delta_target_check "$root" "$change" ) || return 2
        fi
        if declare -f archive_spec_preflight >/dev/null 2>&1; then
            ( cd "$root" && archive_spec_preflight "$root" "$change" ) || return 2
        fi
    fi

    # 6. archive（幂等：archive 目录已存在 ⇒ 跳过）
    local already=no
    ls -1d "$root"/openspec/changes/archive/*-"$change" >/dev/null 2>&1 && already=yes

    if [ "$already" = "no" ]; then
        # 6a. 二次归档守卫 + tasks 门。
        #
        # archive_gate_check 里有**两道**验证门，mode (a) 都有等价物，故都显式豁免：
        #   ① verifier_contract_check  —— quick 的 P3 verdict 替代（不走 rdd-verifier）
        #   ② verdict-cache AC 验证     —— 同上；quick 的 AC 在 plan 上，从不写 cache
        # 这不是「继承逃生阀」（AC-19 管的是 SKIP_POST_ARCHIVE_CLEANUP 之类会跳过
        # **步骤**的变量），而是 ADR-0067 Decision 9 要求的 mode (a) 等价物。
        # 二次归档守卫（:736-752）与 tasks 门不受这两个变量影响，仍然生效。
        #
        # ② 的旁路不再是静默的：必须给理由（缺一 ⇒ 门 fail closed），理由与
        # scope 一起写进 bypass 审计。scope=quick-mode-a 让 doctor 的
        # bypass-audit 统计把它排除在**用户旁路**额度之外（等价物不是旁路）。
        if ! _qc_skip_step "$root" "$change" gate; then
            if declare -f archive_gate_check >/dev/null 2>&1; then
                ( cd "$root" \
                  && SKIP_VERIFIER_CONTRACT=yes \
                     SKIP_AC_VERIFICATION=yes \
                     RDDF_AC_VERIFY_BYPASS_REASON="rdd-quick mode (a) 等价物：AC 由 rdd-quick P3 verdict 满足（ADR-0067 D9）" \
                     RDDF_BYPASS_SCOPE=quick-mode-a \
                     archive_gate_check "$change" "$root" ) || return 2
            fi
        fi
        # 6b. 真归档
        if ! _qc_skip_step "$root" "$change" archive; then
            ( cd "$root" && openspec archive "$change" --yes ) || {
                echo "ERROR: openspec archive failed for '$change'" >&2
                return 2
            }
        fi
    fi

    # 7. tracked=true ⇒ 先落归档提交（archive_commit_sha 必须取**归档**提交，
    #    与 _lib/archive.sh:1380-1381 同序）。tracked=false ⇒ 从不 commit。
    local rc=0 archive_sha="" QC_ARCHIVE_SHA=""
    if [ "$tracked" = "true" ] && ! _qc_skip_step "$root" "$change" commit; then
        if declare -f commit_archive_moves >/dev/null 2>&1; then
            # AC-19：不继承 SKIP_ARCHIVE_AUTO_COMMIT
            # ⚠ 捕获 stdout 以取回 ARCHIVE_COMMIT_SHA（命令替换的 stdout 回到本 shell
            #   ⇒ 跨 subshell 有效；shell 变量赋值在子 shell 内不可见，故不能靠变量回传）。
            _qc_out="$( cd "$root" && SKIP_ARCHIVE_AUTO_COMMIT=no commit_archive_moves "$change" "$root" )" || rc=3
            printf '%s\n' "$_qc_out" | grep -v '^ARCHIVE_COMMIT_SHA=' || true
            QC_ARCHIVE_SHA="$(printf '%s\n' "$_qc_out" | sed -n 's/^ARCHIVE_COMMIT_SHA=//p' | tail -n1)"
            archive_sha="$(git -C "$root" rev-parse HEAD 2>/dev/null || true)"
        fi
    fi

    # 8. 记账同批（AC-11：collect_l2 与 iteration 收口同批，顺序不影响最终值）
    #
    # 故障注入（仅测试用；生产环境不设该变量）：模拟三个可恢复断点，
    # 重跑后应收敛到与正常路径一致的状态（AC-16）。
    case "${RDDF_QUICK_CLOSEOUT_FAULT:-}" in
        before-bookkeeping)
            echo "injected fault: before-bookkeeping" >&2
            _qc_fail_partial "$root" "$change" "$ac_count"
            return 3 ;;
    esac
    if ! _qc_skip_step "$root" "$change" iteration; then
        if ! _qc_iteration_closeout "$root" "$change" "$plan_path" "$archive_sha"; then
            rc=3
        fi
    fi
    if ! _qc_skip_step "$root" "$change" prune-handoff; then
        _qc_prune_handoff "$root" "$change" || rc=3
    fi
    if ! _qc_skip_step "$root" "$change" l2; then
        if declare -f collect_l2_count_wrapper >/dev/null 2>&1; then
            ( cd "$root" && collect_l2_count_wrapper "$change" "$root" ) || rc=3
        fi
    fi

    # 9. 收尾：cleanup；tracked=true 时把它并进归档提交（amend 必须在其后）
    case "${RDDF_QUICK_CLOSEOUT_FAULT:-}" in
        before-cleanup)
            echo "injected fault: before-cleanup" >&2
            _qc_fail_partial "$root" "$change" "$ac_count"
            return 3 ;;
    esac
    if ! _qc_skip_step "$root" "$change" cleanup; then
        if declare -f post_archive_cleanup >/dev/null 2>&1; then
            # AC-19：不继承 SKIP_POST_ARCHIVE_CLEANUP（它不是调用方的逃生口）
            ( cd "$root" && SKIP_POST_ARCHIVE_CLEANUP=no post_archive_cleanup "$root" "$change" ) || rc=3
        fi
    fi
    if ! _qc_skip_step "$root" "$change" improvement-status; then
        _qc_improvement_status "$root" "$change" || rc=3
    fi
    case "${RDDF_QUICK_CLOSEOUT_FAULT:-}" in
        after-cleanup)
            echo "injected fault: after-cleanup" >&2
            _qc_fail_partial "$root" "$change" "$ac_count"
            return 3 ;;
    esac
    # cleanup 残留落库 —— 守卫（fix-archive-moves-commit-and-amend-guard AC-4/AC-5）：
    # 只有 HEAD 确实是本次归档提交（QC_ARCHIVE_SHA）才允许 amend；否则独立提交，
    # **绝不改写既有提交**；索引为空则什么都不做（空索引 amend 也会重写提交 SHA）。
    if [ "$tracked" = "true" ] && declare -f _archive_amend_guard >/dev/null 2>&1; then
        _archive_amend_guard "$root" "$change" "${QC_ARCHIVE_SHA:-}"
    fi

    # 9.5 amend 之后回填 SHA（archive_sha 会因 amend 悬空）
    if [ "$tracked" = "true" ]; then
        _qc_final_sha="$(git -C "$root" rev-parse HEAD 2>/dev/null || true)"
        if [ -n "$_qc_final_sha" ] && [ "$_qc_final_sha" != "$archive_sha" ]; then
            if declare -f _qc_iteration_closeout >/dev/null 2>&1; then
                _qc_iteration_closeout "$root" "$change" "$plan_path" "$_qc_final_sha" "overwrite" || true
            fi
        fi
    fi

    # 10. outcome 回执（AC-3）：completed 的前提是记账全成功
    if [ "$rc" -eq 0 ] && ! _qc_skip_step "$root" "$change" outcome; then
        _qc_write_outcome "$root" "$change" completed || rc=3
    fi

    if [ "$rc" -ne 0 ]; then
        _qc_fail_partial "$root" "$change" "$ac_count"
        return 3
    fi

    echo "✅ quick closeout: $change"
    return 0
}

# ---------------------------------------------------------------- 逃生阀（AC-19）
# 唯一允许跳过步骤的入口。既有的 `SKIP_POST_ARCHIVE_CLEANUP` /
# `SKIP_ARCHIVE_AUTO_COMMIT` / `SKIP_TASKS_GATE` 等**不继承**（见各步骤调用点）。
_QC_STEPS="preflight gate archive commit iteration prune-handoff l2 cleanup improvement-status outcome"

_qc_skip_list() {
    printf '%s' "${RDDF_QUICK_CLOSEOUT_SKIP:-}"
}

# 未知名 ⇒ 返回 2（不是「静默不生效」）
_qc_validate_skip_list() {
    local list step
    list="$(_qc_skip_list)"
    [ -z "$list" ] && return 0
    local IFS=,
    for step in $list; do
        [ -z "$step" ] && continue
        case " $_QC_STEPS " in
            *" $step "*) ;;
            *)
                echo "ERROR: RDDF_QUICK_CLOSEOUT_SKIP has unknown step '$step'" >&2
                echo "       known: ${_QC_STEPS// /,}" >&2
                return 2 ;;
        esac
    done
    return 0
}

_qc_audit_skip() {
    local root="$1" change="$2" step="$3"
    local audit="$root/.rddf/state/.quick-closeout-audit.jsonl"
    echo "AUDIT: skipped step '$step' for '$change' (RDDF_QUICK_CLOSEOUT_SKIP=$(_qc_skip_list))" >&2
    mkdir -p "$(dirname "$audit")" 2>/dev/null || true
    if ! QC_AUDIT="$audit" QC_CHANGE="$change" QC_STEP="$step" \
         QC_LIST="$(_qc_skip_list)" python3 -c 'import json,os
from datetime import datetime, timezone
rec = {
    "event": "quick_closeout_skip",
    "change": os.environ["QC_CHANGE"],
    "step": os.environ["QC_STEP"],
    "skip_list": os.environ["QC_LIST"],
    "at": datetime.now(timezone.utc).isoformat(),
}
with open(os.environ["QC_AUDIT"], "a", encoding="utf-8") as f:
    f.write(json.dumps(rec, ensure_ascii=False) + "\n")'; then
        echo "WARNING: could not persist the skip audit to $audit" >&2
    fi
}

# 0 = 该跳过（并已写审计）；1 = 正常执行
_qc_skip_step() {
    local root="$1" change="$2" step="$3"
    local list
    list="$(_qc_skip_list)"
    [ -z "$list" ] && return 1
    case ",$list," in
        *",$step,"*) _qc_audit_skip "$root" "$change" "$step"; return 0 ;;
    esac
    return 1
}

# ---------------------------------------------------------------- 入口
quick_closeout() {
    local change="" assume=no dry=no outcome=""
    while [ $# -gt 0 ]; do
        case "$1" in
            --assume-mode-a) assume=yes; shift ;;
            --dry-run-mode)  dry=yes; shift ;;
            --outcome)
                outcome="${2:-}"
                shift 2 || shift ;;
            -h|--help)
                echo "Usage: quick_closeout <change-name> [--assume-mode-a] [--outcome escalated]"
                return 0 ;;
            -*)
                echo "ERROR: unknown option: $1" >&2; return 2 ;;
            *)
                if [ -n "$change" ]; then
                    echo "ERROR: unexpected extra argument: $1" >&2
                    return 2
                fi
                change="$1"; shift ;;
        esac
    done

    if [ -z "$change" ]; then
        echo "ERROR: change name required" >&2
        return 2
    fi

    _qc_validate_skip_list || return 2

    local root
    root="$(_quick_closeout_root)"

    # --outcome escalated（AC-3 第 3 分句 + ADR-0067 Decision 5/8）：
    # 升级路径**只写回执**，不跑 finalize（不归档、不记账、不动 iteration.json）。
    # 允许用户传 completed/unverified 等于允许伪造完成 —— 一律拒绝。
    if [ -n "$outcome" ]; then
        if [ "$outcome" != "escalated" ]; then
            echo "ERROR: --outcome accepts only 'escalated' (got: $outcome)" >&2
            echo "       completed / unverified are derived by the closeout itself" >&2
            return 2
        fi
        local handoff="$root/.rddf/state/builder/$change.json"
        if [ ! -f "$handoff" ]; then
            echo "ERROR: cannot record an escalation for '$change': no builder-handoff at .rddf/state/builder/$change.json" >&2
            echo "       (mode (b) changes have no handoff — refusing to create one)" >&2
            return 2
        fi
        _qc_write_outcome "$root" "$change" escalated || return 3
        echo "✅ quick escalation recorded: $change"
        return 0
    fi

    # --assume-mode-a 的守卫（AC-17）：change 必须真实存在 —— 逃生阀不得成为
    # 「把一次不存在的 quick 归档」的入口。
    if [ "$assume" = "yes" ]; then
        if [ ! -d "$root/openspec/changes/$change" ] \
           && ! ls -1d "$root"/openspec/changes/archive/*-"$change" >/dev/null 2>&1; then
            echo "ERROR: --assume-mode-a refused: change '$change' not found" >&2
            echo "       (neither openspec/changes/$change/ nor openspec/changes/archive/*-$change)" >&2
            return 2
        fi
        # 已有 escalated 记录且尚未归档 ⇒ 该 change 仍待重做，逃生阀不得把它归档
        local history="${RDDF_QUICK_HISTORY_FILE:-$root/.rddf/state/.quick-history.jsonl}"
        if [ -f "$history" ] && ! ls -1d "$root"/openspec/changes/archive/*-"$change" >/dev/null 2>&1; then
            local last_outcome
            last_outcome=$(QC_HIST="$history" QC_NAME="quick-$change" python3 -c 'import json,os
last = None
try:
    for line in open(os.environ["QC_HIST"], encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except Exception:
            continue
        if rec.get("name") == os.environ["QC_NAME"]:
            last = rec
except OSError:
    pass
print((last or {}).get("outcome", ""))' 2>/dev/null)
            if [ "$last_outcome" = "escalated" ]; then
                echo "ERROR: --assume-mode-a refused: '$change' has an escalated record and is not archived ⇒ still needs rework" >&2
                return 2
            fi
        fi

        # 第三子情形（AC-17）：已经归档，但账本里没有该条目、且没有 builder-handoff
        # ⇒ 这次归档不是本流程产生的（或账本已丢），收口没有任何可对账的依据。
        # 放行会从磁盘事实**重建**条目、并凭空创建 builder-handoff —— 那正是
        # AC-5 明令防的「凭空建文件」形态。
        if ls -1d "$root"/openspec/changes/archive/*-"$change" >/dev/null 2>&1; then
            local has_entry
            has_entry=$(QC_ITER="$root/.rddf/state/iteration.json" QC_CHANGE="$change" \
                python3 -c 'import json, os
try:
    doc = json.load(open(os.environ["QC_ITER"], encoding="utf-8"))
except Exception:
    print("no"); raise SystemExit
names = {c.get("name") for c in (doc.get("changes") or []) if isinstance(c, dict)}
print("yes" if os.environ["QC_CHANGE"] in names else "no")' 2>/dev/null)
            if [ "$has_entry" != "yes" ] \
               && [ ! -f "$root/.rddf/state/builder/$change.json" ]; then
                echo "ERROR: --assume-mode-a refused: '$change' is already archived but has neither an iteration entry nor a builder-handoff" >&2
                echo "       (nothing to reconcile — the ledger does not explain this archive)" >&2
                return 2
            fi
        fi
    fi

    local mode
    if [ "$assume" = "yes" ]; then
        mode=mode-a
    else
        mode="$(_quick_closeout_detect_mode "$root" "$change")"
        if [ "$mode" = "mode-b" ]; then
            echo "WARNING: no mode-a source (context / builder-handoff / disk facts) for '$change' ⇒ treating as mode (b); no closeout performed" >&2
            if [ "$dry" = "yes" ]; then
                echo "$mode"
            fi
            return 0
        fi
    fi

    if [ "$dry" = "yes" ]; then
        echo "$mode"
        return 0
    fi

    _quick_closeout_run "$root" "$change"
}
