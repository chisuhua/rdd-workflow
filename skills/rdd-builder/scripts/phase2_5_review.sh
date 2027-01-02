#!/usr/bin/env bash
# Phase 2.5: Review (4-option HARD pause dispatch).
# Exit 5 if revise/abandon (no archive).
set -euo pipefail

CHANGE_NAME="${1:-}"

# state root = canonical MAIN repo root (ADR-0033). Reuse the single bash
# implementation (`_lib/worktree.sh::main_repo_root`) — never the raw cwd: in
# a linked worktree the review status would be written into the worktree's
# gitignored `.rddf/state/` and silently lost on cleanup.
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
    echo "phase2_5_review.sh requires <change-name>" >&2
    exit 2
fi

echo "=== Phase 2.5: Review for $CHANGE_NAME ==="

# --- Implementation truth before the decision -------------------------------
# This is the ONLY place in the flow that reads the handoff to decide whether
# to merge (per fix-builder-handoff-p2-lifecycle-truth D-1). It therefore has
# to show the implementation's REAL state — the task counter on disk — and
# flag a handoff that claims "completed" while tasks are unchecked (the
# legacy setup-time value).
PKG_ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]:-$0}")")/../../.." 2>/dev/null && pwd -P)"
if [ -z "$PKG_ROOT" ] || [ ! -d "$PKG_ROOT/_lib" ]; then
    printf '⚠️  RDD_PKG_ROOT_UNRESOLVED: 无法解析包根（self=%s）\n' "${BASH_SOURCE[0]:-$0}" >&2
fi

# --- Refresh task snapshot (bookkeeping) before review decision -------------
# post-P2 / pre-review checkpoint: makes iteration.json reflect the actual
# tasks.md counts so rddf iteration / ROADMAP AUTO-SPRINT are not stale.
# Fail-open: bookkeeping must not block the review.
PKG_ROOT="$PKG_ROOT" PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" python3 - <<'PYEOF' || true
import os, sys
pkg = os.environ.get("PKG_ROOT", "")
if not pkg:
    raise SystemExit(0)
sys.path.insert(0, pkg)
try:
    from _lib.worktree_paths import authoritative_root
    from skills._lib.iteration.writer import record_tasks_snapshot
    project_root = os.environ["PROJECT_ROOT"]
    name = os.environ["CHANGE_NAME"]
    tasks_root = authoritative_root(project_root, name)
    msg = record_tasks_snapshot(project_root, name, phase="execute", tasks_root=tasks_root)
    if msg:
        print(f"  ⚠️ {msg}", file=sys.stderr)
except Exception as e:  # noqa: BLE001
    print(f"  ⚠️ task snapshot refresh failed: {e}", file=sys.stderr)
PYEOF

PKG_ROOT="$PKG_ROOT" PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" python3 - <<'PYEOF'
import os
import sys

sys.path.insert(0, os.environ["PKG_ROOT"])
from _lib.builder_handoff import implementation_state

state = implementation_state(os.environ["PROJECT_ROOT"], os.environ["CHANGE_NAME"])
done, total = state.tasks_done, state.tasks_total
mark = "已完成" if state.actually_complete else "未完成"
print(f"实现状态：tasks {done}/{total}（{mark}）   handoff execution_status="
      f"{state.handoff_status or '-'}")
if state.inconsistent:
    print("⚠️  不一致：handoff 声称 completed，但 tasks 未全勾"
          "（存量 setup 语义或写入方未修）⇒ 以 tasks 为准", file=sys.stderr)
PYEOF

# --- Pre-merge visibility probe (visibility only; ADR-0061 default untouched) --
# 复用 archive_premerge_check 的三态判定（只读）：
#   rc==1 且分支 ref 存在（未合入 / worktree 脏）⇒ 打印可复制命令 + 写 handoff
#   rc==1 但分支不存在（无合并目标）⇒ 不写（archive_premerge_check 已打印找回路径）
#   rc==2（无法判定）⇒ 只打印提示，**不写** needs_manual_merge
#   rc==0（已合入）⇒ 清除陈旧字段（若曾写过）
# 不跑 P3 也可见 —— 这是本探针存在的理由（拒绝信息不能只在归档那一刻出现）。
if [ -f "$PKG_ROOT/_lib/archive.sh" ]; then
    # shellcheck source=/dev/null
    . "$PKG_ROOT/_lib/archive.sh" 2>/dev/null || true
    _probe_branch="openspec/$CHANGE_NAME"
    _probe_default="$(find_default_branch 2>/dev/null || true)"
    [ -z "$_probe_default" ] && _probe_default="master"
    _probe_mode="$(BH="$PROJECT_ROOT/.rddf/state/builder/$CHANGE_NAME.json" python3 - <<'PY' 2>/dev/null || echo worktree
import json, os
try:
    with open(os.environ["BH"], encoding="utf-8") as f:
        d = json.load(f)
    print((d.get("execution_mode_decision") or {}).get("mode") or "worktree")
except Exception:
    print("worktree")
PY
)"
    _probe_wt=""
    if [ "$_probe_mode" = "worktree" ]; then
        _probe_wt="$(wt_path_for_branch "$CHANGE_NAME" 2>/dev/null || true)"
        if [ -z "$_probe_wt" ] && [ -d "$PROJECT_ROOT/.rddf/wt/$CHANGE_NAME" ]; then
            _probe_wt="$PROJECT_ROOT/.rddf/wt/$CHANGE_NAME"
        fi
    fi
    _probe_rc=0
    archive_premerge_check "$PROJECT_ROOT" "$_probe_branch" "$_probe_default" "$_probe_wt" || _probe_rc=$?
    _probe_cmd="git -C '$PROJECT_ROOT' merge --no-ff '$_probe_branch'"
    _probe_branch_exists=0
    if git -C "$PROJECT_ROOT" rev-parse --verify --quiet "refs/heads/$_probe_branch" >/dev/null 2>&1; then
        _probe_branch_exists=1
    fi
    if [ "$_probe_rc" -eq 1 ] && [ "$_probe_branch_exists" -eq 1 ]; then
        echo "⚠️  合入前置：'$_probe_branch' 尚未合入 '$_probe_default'（归档时会被拒绝）"
        echo "   可复制命令：$_probe_cmd"
        PKG_ROOT="$PKG_ROOT" PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" \
        PROBE_BRANCH="$_probe_branch" PROBE_CMD="$_probe_cmd" python3 - <<'PY' || true
import os, sys
sys.path.insert(0, os.environ["PKG_ROOT"])
from _lib.builder_handoff import update_builder_handoff
update_builder_handoff(
    os.environ["PROJECT_ROOT"],
    os.environ["CHANGE_NAME"],
    touch_updated_at=False,
    needs_manual_merge=True,
    needs_manual_merge_branch=os.environ["PROBE_BRANCH"],
    needs_manual_merge_command=os.environ["PROBE_CMD"],
)
PY
    elif [ "$_probe_rc" -eq 2 ]; then
        echo "⚠️  合入前置：无法判定 '$_probe_branch' 是否已合入 '$_probe_default'（不写 needs_manual_merge）"
    elif [ "$_probe_rc" -eq 1 ]; then
        # 分支不存在（无分支可合入）⇒ 不写 needs_manual_merge（无合并目标，命令会失败）
        :
    else
        PKG_ROOT="$PKG_ROOT" PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" python3 - <<'PY' || true
import os, sys
sys.path.insert(0, os.environ["PKG_ROOT"])
from _lib.builder_handoff import remove_builder_handoff_fields
remove_builder_handoff_fields(
    os.environ["PROJECT_ROOT"],
    os.environ["CHANGE_NAME"],
    "needs_manual_merge",
    "needs_manual_merge_branch",
    "needs_manual_merge_command",
    touch_updated_at=False,
)
PY
    fi
fi

# --- Review-debt gate (ADR-0014) — BEFORE the 4-option HARD pause ------------
# An unregistered TODO introduced by THIS change blocks the merge decision with
# exit code 8 (SKILL.md's exit-code table already assigns 6 to the deps gate).
# It runs here — not after the aggregate commit — because once committed
# `git diff` is empty and the scan would find nothing.
if ! PKG_ROOT="$PKG_ROOT" PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" python3 - <<'PYEOF'
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.environ["PKG_ROOT"])
from _lib.review_debt_checker import check_review_debt_recorded  # noqa: E402
from _lib.worktree_paths import authoritative_root  # noqa: E402

root = os.environ["PROJECT_ROOT"]
name = os.environ["CHANGE_NAME"]
# Code lives in the worktree, `.rddf/` (reviews/debt + legacy improvements) in the state root.
scan = authoritative_root(root, name)

# execute_finished_at: the handoff's last write is the end of execute. Naive
# datetimes are rejected because the debt-file mtime is built with tz=utc and
# comparing the two raises TypeError.
ts = datetime.now(timezone.utc)
handoff = Path(root) / ".rddf" / "state" / "builder" / f"{name}.json"
if handoff.is_file():
    try:
        data = json.loads(handoff.read_text(encoding="utf-8"))
        raw = data.get("updated_at") or (
            data.get("execution_mode_decision") or {}
        ).get("decided_at")
        if raw:
            parsed = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
            ts = parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except (OSError, ValueError):
        pass

verdict = check_review_debt_recorded(
    root, name, ts, scan_root=str(scan), debt_root=root, diff_base="HEAD"
)
print(
    f"review-debt: found={verdict.found_count} recorded={verdict.persisted} "
    f"exempted={verdict.exempted_count} sources={','.join(verdict.exemption_sources) or '-'} "
    f"stale_vocab={len(verdict.stale_vocabulary)} — {verdict.reason}",
    file=sys.stderr,
)
sys.exit(0 if (verdict.persisted or verdict.found_count == 0) else 1)
PYEOF
then
    if [ "${SKIP_REVIEW_DEBT:-no}" = "yes" ]; then
        if [ -z "${SKIP_REVIEW_DEBT_REASON:-}" ]; then
            echo "❌ SKIP_REVIEW_DEBT=yes 必须同时给 SKIP_REVIEW_DEBT_REASON（无理由不放行）" >&2
            exit 8
        fi
        if [ -f "$PKG_ROOT/_lib/bypass_audit.sh" ]; then
            # shellcheck source=/dev/null
            . "$PKG_ROOT/_lib/bypass_audit.sh"
            audit_bypass_log "SKIP_REVIEW_DEBT" "$SKIP_REVIEW_DEBT_REASON" "" "phase2.5-review" || true
        fi
        echo "⚠️  review-debt gate bypassed (audited)" >&2
    else
        echo "❌ 本 change 引入了未登记的 TODO ⇒ 落 .rddf/reviews/debt/${CHANGE_NAME}.md（旧 .rddf/improvements/cleanup-${CHANGE_NAME}-debt.md 仍兼容），" >&2
        echo "   或设 SKIP_REVIEW_DEBT=yes 加 SKIP_REVIEW_DEBT_REASON=...（会写 bypass 审计）" >&2
        exit 8
    fi
fi

# HARD pause: 4-option prompt (per spec §5.2, cannot bypass via --no-pause)
echo "1) merge  2) revise  3) abandon  4) archive"
if [ "${AUTO_APPROVE:-0}" = "1" ]; then
    choice="1"
elif [ -t 0 ]; then
    if ! read -r -p "Choose [1-4]: " choice; then
        echo "错误：未读取到选择（EOF）。" >&2
        echo "  用法：bash skills/rdd-builder/scripts/phase2_5_review.sh <change-name> --auto-approve   # 自动选择 merge" >&2
        echo "  或：  printf '1\\n' | bash skills/rdd-builder/scripts/phase2_5_review.sh <change-name>  # 1=merge 2=revise 3=abandon 4=archive" >&2
        exit 2
    fi
else
    # non-tty: read one line (supports pipe); fail fast on EOF/no input
    if ! IFS= read -r choice; then
        echo "错误：phase2_5_review 需要交互选择，但 stdin 不可用（非交互/EOF）。" >&2
        echo "  用法：bash skills/rdd-builder/scripts/phase2_5_review.sh <change-name> --auto-approve   # 自动选择 merge" >&2
        echo "  或：  printf '1\\n' | bash skills/rdd-builder/scripts/phase2_5_review.sh <change-name>  # 1=merge 2=revise 3=abandon 4=archive" >&2
        exit 2
    fi
fi

case "$choice" in
    1) REVIEW_STATUS="merge"; EXIT_CODE=0 ;;
    2) REVIEW_STATUS="revise"; EXIT_CODE=5 ;;
    3) REVIEW_STATUS="abandon"; EXIT_CODE=5 ;;
    4) REVIEW_STATUS="archive"; EXIT_CODE=0 ;;
    *) echo "invalid choice" >&2; exit 2 ;;
esac

python3 <<PYEOF
import sys
sys.path.insert(0, "$PROJECT_ROOT")
from _lib.builder_handoff import update_builder_handoff
# Merge, not overwrite: a full write resets approval_status to its
# "pending" default and drops fields written by earlier phases.
update_builder_handoff(
    "$PROJECT_ROOT",
    "$CHANGE_NAME",
    current_phase="phase-2.5",
    review_status="$REVIEW_STATUS",
)
PYEOF

if [ "$REVIEW_STATUS" = "merge" ] || [ "$REVIEW_STATUS" = "archive" ]; then
    echo "Phase 2.5 done: review=$REVIEW_STATUS, proceeding to Phase 3"
    exit 0
else
    echo "Phase 2.5 done: review=$REVIEW_STATUS, halting (no archive)"
    exit $EXIT_CODE
fi