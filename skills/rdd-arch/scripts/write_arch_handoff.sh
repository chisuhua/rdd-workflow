#!/usr/bin/env bash
# _lib/write_arch_handoff.sh — extracted from guide-arch.md L618-L707
# Exports: write_arch_handoff()
#
# Re-runs ADR-0016 artifact discovery (if helper available) and writes
# .rddf/state/.arch-handoff.json via the Python helper.
#
# Oracle C1: env-var only passing, no bash string interpolation into python.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd)"

write_arch_handoff() {
  # ── 三角色拆分（ADR-0066 Decision 1）───────────────────────────────────
  # ARTIFACT_ROOT = 当前工作树 toplevel（读 ADR / roadmap / theme doc）
  # STATE_ROOT    = canonical 项目根（写 .rddf/state/**，consumers 从这里读）
  # TOOL_ROOT     = 本脚本所在包（source _lib / sys.path），与 cwd 无关
  # ledger 契约（test_stage_entry_root_write_points）：本文件必须保留**恰好一条**
  # `PROJECT_ROOT="${...:-...}"` 默认值行 ⇒ 它是 artifact 根的默认来源。
  PROJECT_ROOT="${PROJECT_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
  local ARTIFACT_ROOT="$PROJECT_ROOT"
  ARTIFACT_ROOT="$(cd "$ARTIFACT_ROOT" 2>/dev/null && pwd -P)" || return 0
  local STATE_ROOT="${STATE_ROOT:-}"
  if [ -z "$STATE_ROOT" ]; then
    STATE_ROOT="$( cd "$ARTIFACT_ROOT" 2>/dev/null && \
      bash -c 'source "$1/../../_lib/orchestrator_entry.sh" 2>/dev/null; _resolve_project_root 2>/dev/null || pwd' \
      _ "$SCRIPT_DIR" )"
  fi
  STATE_ROOT="$(cd "$STATE_ROOT" 2>/dev/null && pwd -P)" || return 0
  local TOOL_ROOT TOOL_LIB
  TOOL_ROOT="$(cd "$SCRIPT_DIR/../../.." 2>/dev/null && pwd -P)" || TOOL_ROOT="$SCRIPT_DIR"
  TOOL_LIB="$(cd "$SCRIPT_DIR/../../_lib" 2>/dev/null && pwd -P)" || TOOL_LIB=""
  export PROJECT_ROOT="$ARTIFACT_ROOT" STATE_ROOT

  # 形态守卫（ADR-0066 Decision 2）：change worktree ⇒ return 3；调用点负责 exit
  if [ -n "$TOOL_LIB" ] && [ -f "$TOOL_LIB/arch_state_guard.sh" ]; then
      # shellcheck source=/dev/null
      source "$TOOL_LIB/arch_state_guard.sh"
      arch_state_entry_guard "$ARTIFACT_ROOT" "$STATE_ROOT" "$TOOL_ROOT" || return $?
  fi

  # 陈旧副本告警（ADR-0066 Decision 3 的最低诊断）：cwd 侧若留着旧 handoff，
  # canonical 的消费者看到的可能不是它 ⇒ 一行告警（不阻断）。
  if [ "$ARTIFACT_ROOT" != "$STATE_ROOT" ] && [ -f "$ARTIFACT_ROOT/.rddf/state/.arch-handoff.json" ]; then
      printf '⚠️  检测到本工作树残留旧 handoff：%s/.rddf/state/.arch-handoff.json（canonical 是 %s）\n' \
        "$ARTIFACT_ROOT" "$STATE_ROOT" >&2
  fi

  # Re-run discovery to ensure latest values (Phase 5 idempotency)
  if [ -n "$TOOL_LIB" ] && [ -f "$TOOL_LIB/skill_root.sh" ]; then
      # shellcheck source=/dev/null
      source "$TOOL_LIB/skill_root.sh"
  else
      source "${PROJECT_ROOT:-/nonexistent}/.opencode/_lib/skill_root.sh" 2>/dev/null || source "$HOME/.agents/skills/_lib/skill_root.sh"
  fi
  if [ -f "$(resolve_rdd_lib_dir)/discover-arch-artifacts.sh" ]; then
      source "$(resolve_rdd_lib_dir)/discover-arch-artifacts.sh"
      discover_adr_dir          >/dev/null
      discover_roadmap          >/dev/null
      discover_architecture_dir >/dev/null
      discover_adr_pattern      >/dev/null
  fi

  mkdir -p "$STATE_ROOT/.rddf/state"

  # Compute ROADMAP_EXISTS_BOOL from filesystem (don't rely on env var — may not propagate
  # between bash code blocks in markdown). DISCOVERED_ROADMAP_PATH is set by discover_roadmap
  # call in this same function above.
  ROADMAP_EXISTS_BOOL=$([ -f "$PROJECT_ROOT/${DISCOVERED_ROADMAP_PATH}" ] && echo "true" || echo "false")

  # Delegate to Python helper via env-var passing only (Oracle C1: no bash string interp)
  PROJECT_ROOT="$PROJECT_ROOT" \
  STATE_ROOT="$STATE_ROOT" \
  DISCOVERED_ADR_DIR="$DISCOVERED_ADR_DIR" \
  DISCOVERED_ROADMAP_PATH="$DISCOVERED_ROADMAP_PATH" \
  DISCOVERED_ARCHITECTURE_DIR="$DISCOVERED_ARCHITECTURE_DIR" \
  DISCOVERED_ADR_PATTERN="$DISCOVERED_ADR_PATTERN" \
  DISCOVERED_ADR_DIR_FOUND="${DISCOVERED_ADR_DIR_FOUND:-false}" \
  DISCOVERED_ROADMAP_FOUND="${DISCOVERED_ROADMAP_FOUND:-false}" \
  DISCOVERED_ARCH_FOUND="${DISCOVERED_ARCH_FOUND:-false}" \
  DISCOVERED_ADR_DIR_TRIED="${DISCOVERED_ADR_DIR_TRIED:-0}" \
  DISCOVERED_ROADMAP_TRIED="${DISCOVERED_ROADMAP_TRIED:-0}" \
  DISCOVERED_ARCH_TRIED="${DISCOVERED_ARCH_TRIED:-0}" \
  ROADMAP_EXISTS_BOOL="$ROADMAP_EXISTS_BOOL" \
  python3 "$SCRIPT_DIR/write_arch_handoff_env.py"

  # ── reflect_engine(arch): post-gate reflection hook ──
  # Non-blocking: failures here never affect the handoff write result.
  # Arch phase is log-only: friction signals are written to
  # .rddf/state/reflect-friction.log for future analysis.
  if [ "${SKIP_WORKFLOW_REFLECTION:-}" != "1" ]; then
    PROJECT_ROOT="$STATE_ROOT" STATE_ROOT="$STATE_ROOT" TOOL_ROOT="$TOOL_ROOT" python3 -c "
import os, sys
root = os.environ.get('PROJECT_ROOT', '.')
sys.path.insert(0, os.environ.get('TOOL_ROOT') or root)
try:
    from skills._lib.reflect_engine import ReflectEngine
    engine = ReflectEngine(phase='arch', project_root=root, timeout=10)
    result = engine.analyze(failures=[])
    if result.action == 'log_friction':
        pass  # arch phase silently logs friction
except Exception:
    pass  # non-blocking
" 2>/dev/null || true
  fi

  # Wave 4 Change 2 hook: auto-recompute planner feedback after arch-done
  if [ -z "${SKIP_AUTO_PLANNER_FEEDBACK:-}" ]; then
    ARTIFACT_ROOT="$ARTIFACT_ROOT" STATE_ROOT="$STATE_ROOT" TOOL_ROOT="$TOOL_ROOT" python3 -c "
import os, sys
artifact_root = os.environ.get('ARTIFACT_ROOT', '.')
state_root = os.environ.get('STATE_ROOT') or artifact_root
sys.path.insert(0, os.environ.get('TOOL_ROOT') or artifact_root)
try:
    from _lib.planner_feedback import safe_recompute_planner_feedback
    safe_recompute_planner_feedback(artifact_root, state_root=state_root)
except Exception as e:
    print(f'WARNING: auto-feedback recompute failed: {e}', file=sys.stderr)
" 2>/dev/null || true
  fi
}