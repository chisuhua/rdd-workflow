#!/usr/bin/env bash
# _lib/arch_quality_report.sh — extracted from guide-arch.md L564-L595
# Exports: run_arch_quality_report()
#
# Runs arch quality gate (4 default warning-level checks) via ArchQualityReport.verify()
# and writes .rddf/state/.arch-quality-report.json.
# Honors STRICT_ARCH_GATE=yes env var to upgrade warnings to failures (exit 1).
#
# CHANGED 2026-10-28 (per ADR-0060): a 5th check `adr_shape` is opt-in via
# ARCH_SHAPE_CHECK=yes — it flags ADRs that outgrew the decision-document shape.
# Off by default so existing ADRs stay pre-existing debt, not a gate failure.
# For a standalone run over specific files, use skills/rdd-arch/scripts/adr_shape_check.sh.
#
# Oracle C1 safe: python3 - "$PROJECT_ROOT" arg-passing, PYEOF heredoc
# (no bash string interp into Python code).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd)"

run_arch_quality_report() {
  # ── 三角色拆分（ADR-0066 Decision 1）───────────────────────────────────
  # ledger 契约：本文件必须保留**恰好一条** `PROJECT_ROOT="${...:-...}"` 默认值行。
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

  python3 - "$ARTIFACT_ROOT" "$STATE_ROOT" "$TOOL_ROOT" <<'PYEOF'
import sys, json, os
artifact_root, state_root, tool_root = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, tool_root)
from skills._lib.arch_quality_gate import ArchQualityReport, is_strict_mode
report = ArchQualityReport.verify(artifact_root, state_root=state_root)
out_path = os.path.join(state_root, ".rddf", "state", ".arch-quality-report.json")
os.makedirs(os.path.dirname(out_path), exist_ok=True)
with open(out_path, "w", encoding="utf-8") as f:
    json.dump({
        "passed": report.passed,
        "warnings": report.warnings,
        "failed_checks": report.failed_checks,
        "detail": report.detail,
        "notices": report.notices,
        "strict_mode": is_strict_mode(),
    }, f, ensure_ascii=False, indent=2)
# ADR-0066 Decision 3：跨树诊断走独立通道，不参与 strict 升级，不影响退出码
for n in report.notices:
    print(f"ℹ️  {n}")
if report.warnings or report.failed_checks:
    mode = "STRICT" if is_strict_mode() else "WARN"
    print(f"\n⚠️  架构质量门 ({mode}):")
    for w in report.warnings:
        print(f"  - [WARN] {w}: {report.detail[w].get('severity')}")
    for f in report.failed_checks:
        print(f"  - [FAIL] {f}: {report.detail[f].get('severity')}")
    if is_strict_mode():
        sys.exit(1)
else:
    print("\n✅ 架构质量门: 全部通过 (warning 级)")
PYEOF
}