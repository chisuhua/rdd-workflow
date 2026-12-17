#!/usr/bin/env bash
# rdd-planner stage exit: emit .planner-handoff.json with awaiting_builder list
set -euo pipefail

CHANGE_NAME="${1:-}"
# --- 上游阶段守卫（fix-worktree-state-write-target）-------------------------
# cwd 在 linked worktree 且未显式设置 PROJECT_ROOT 时，state 会写进 worktree 的
# gitignored 副本（主仓永远读不到）⇒ rc=3 拒绝，并给出 main 根路径。
# helper 不可得 ⇒ 放行（诊断型守卫 fail-open，不改既有行为）。
_rddf_pkg="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]:-$0}")")/../../.." 2>/dev/null && pwd -P || true)"
if [ -n "$_rddf_pkg" ] && [ -f "$_rddf_pkg/_lib/worktree.sh" ]; then
    # shellcheck source=/dev/null
    . "$_rddf_pkg/_lib/worktree.sh"
    guard_stage_script_cwd || exit $?
else
    printf '⚠️  RDD_PKG_ROOT_UNRESOLVED: 无法解析包根（self=%s）\n' "${BASH_SOURCE[0]:-$0}" >&2
fi
unset _rddf_pkg
PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}"

if [ -z "$CHANGE_NAME" ]; then
    echo "planner_stage_exit.sh requires <change-name>" >&2
    exit 2
fi

if [ ! -d "$PROJECT_ROOT/openspec/changes/$CHANGE_NAME" ]; then
    echo "$PROJECT_ROOT/openspec/changes/$CHANGE_NAME not found" >&2
    exit 2
fi

PROPOSALS=$(PROJECT_ROOT="$PROJECT_ROOT" python3 -c "
import json
import os
from pathlib import Path
state = Path(os.environ['PROJECT_ROOT']) / '.rddf' / 'state' / '.planner-state.json'
if state.exists():
    d = json.loads(state.read_text())
    print('\n'.join(d.get('active_projects', [])))
" 2>/dev/null || true)
FEATURES=$(rddf roadmap list-features 2>/dev/null | grep -oE 'feat-[a-zA-Z0-9-]+' | head -10 || true)
CURRENT_SPRINT="sprint-$(date -u +%Y-%m)"
# Count approved items from the improvement truth source
# (improvement-approved.md) via the shared collector. The previous
# `rddf status --json` pipeline never worked: that flag does not exist,
# so the command always failed and `|| echo "0"` swallowed it =>
# APPROVED was permanently 0.
APPROVED=$(PROJECT_ROOT="$PROJECT_ROOT" python3 - <<'PYEOF' 2>/dev/null || echo "0"
import os, sys
root = os.environ.get("PROJECT_ROOT", ".")
sys.path.insert(0, root)
try:
    from skills._lib.dashboard import collect_pending
    snapshot = collect_pending(root)
    print(sum(1 for r in snapshot.approved_proposals if r.section == "approved"))
except Exception:
    print(0)
PYEOF
)
# awaiting_builder 条目名 = **传入的 change 名逐字**。
# 旧实现硬编码 "add-$CHANGE_NAME" ⇒ 名字自带 add- 前缀时变成 add-add-<name>，
# 不带前缀时又被凭空加上 ⇒ builder P0 按精确名查名单永远查不到自己的 change。
# （CHANGE_NAME 就是完整 change 名：本脚本自身要求 openspec/changes/$CHANGE_NAME 存在。）
AWAITING="$CHANGE_NAME"

# ADR-0048 §Decision 2: read recommended_route from planner-state.json (REQUIRED field).
# Default "unknown" only if state missing; planner-done 双门控会拒绝 exit 如果仍为 unknown.
RECOMMENDED=$(PROJECT_ROOT="$PROJECT_ROOT" python3 -c "
import json
import os
from pathlib import Path
state = Path(os.environ['PROJECT_ROOT']) / '.rddf' / 'state' / '.planner-state.json'
if state.exists():
    d = json.loads(state.read_text())
    print(d.get('recommended_route', 'unknown'))
else:
    print('unknown')
" 2>/dev/null || echo "unknown")

ACTIVE_OBJECTIVES_JSON=$(PROJECT_ROOT="$PROJECT_ROOT" python3 - <<'PYEOF' 2>/dev/null || echo "[]"
import os, sys
sys.path.insert(0, os.environ.get("PROJECT_ROOT", "."))
from _lib.objective_parser import collect_active_objectives
print(collect_active_objectives(os.environ.get("PROJECT_ROOT", ".")))
PYEOF
)

export PROJECT_ROOT PROPOSALS_READY="$PROPOSALS" PROPOSALS_APPROVED_COUNT="$APPROVED" FEATURES_ACTIVE="$FEATURES" CURRENT_SPRINT AWAITING_BUILDER="$AWAITING" RECOMMENDED_ROUTE="$RECOMMENDED" ACTIVE_OBJECTIVES_JSON

# 双门控检查 (per ADR-0048 §Decision 2):
#   门控1: .rddf/roadmap.md 必须存在
#   门控2: recommended_route != "unknown"
if [ ! -f "$PROJECT_ROOT/.rddf/roadmap.md" ] && [ ! -f "$PROJECT_ROOT/roadmap.md" ]; then
    echo "planner-done 双门控失败: 门控1 - $PROJECT_ROOT/.rddf/roadmap.md 不存在" >&2
    echo "  请先完成 rdd-planner Phase 0 roadmap-bootstrap 或 Phase 4 audit/sync" >&2
    exit 2
fi

if [ "$RECOMMENDED" = "unknown" ]; then
    echo "planner-done 双门控失败: 门控2 - recommended_route=unknown" >&2
    echo "  请先运行 rddf planner sync --apply 生成 advisory 信号" >&2
    exit 2
fi

# planner-feedback 摘要（advisory；只 stderr，不写进 .planner-handoff.json —— 那是跨阶段 schema）
# 聚合源唯一：`rddf arch status`（不另写一份计数逻辑）；helper 与 rdd-arch 共用。
_summary="${PROJECT_ROOT}/_lib/planner_feedback_summary.sh"
if [ ! -f "$_summary" ]; then
    _pkg="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]:-$0}")")/../../.." 2>/dev/null && pwd -P || true)"
    if [ -n "$_pkg" ]; then
        _summary="$_pkg/_lib/planner_feedback_summary.sh"
    fi
fi
if [ -f "$_summary" ]; then
    bash "$_summary" --label "Planner feedback:" "$PROJECT_ROOT" >&2 || true
fi

python3 -m _lib.planner_handoff
echo "planner stage exit complete: $AWAITING -> rdd-builder (recommended_route=$RECOMMENDED)"

PROJECT_ROOT="$PROJECT_ROOT" python3 - <<'PYEOF' 2>/dev/null || true
import os, sys
sys.path.insert(0, os.environ.get("PROJECT_ROOT", "."))
from _lib.roadmap_state import update_objectives_sentinel
update_objectives_sentinel(os.environ.get("PROJECT_ROOT", "."))
PYEOF

# ── reflect_engine(plan): post-stage-exit reflection hook ──
# Non-blocking: failures here never affect the planner-handoff.json write result.
# Mirrors skills/rdd-arch/scripts/write_arch_handoff.sh:48-66 and
# _lib/archive.sh:642-670 (both wired per ADR-0027 §1.0). Plan phase
# thresholds: same gate+error >=2 OR any unrecovered_failure → propose_issue.
# Reads event_log.json last 20 events filtered to unrecovered_failure/execute_error
# (same pattern as ship hook — arch hook is log-only with empty failures).
if [ "${SKIP_WORKFLOW_REFLECTION:-}" != "1" ]; then
    PROJECT_ROOT="$PROJECT_ROOT" python3 -c "
import os, sys, json
root = os.environ.get('PROJECT_ROOT', '.')
sys.path.insert(0, root)
try:
    from skills._lib.reflect_engine import ReflectEngine
    failures = []
    event_log_path = os.path.join(root, '.rddf', 'state', 'event_log.json')
    if os.path.isfile(event_log_path):
        with open(event_log_path) as f:
            events = json.load(f)
        for ev in events[-20:]:
            if ev.get('type') in ('unrecovered_failure', 'execute_error'):
                failures.append(ev)
    engine = ReflectEngine(phase='plan', project_root=root, timeout=10)
    result = engine.analyze(failures=failures)
    if result.action == 'propose_issue':
        print(f'🔍 Reflect: Plan phase detected failures.')
        print(f'   Fingerprint: {result.fingerprint}')
except Exception:
    pass  # non-blocking
" 2>/dev/null || true
fi