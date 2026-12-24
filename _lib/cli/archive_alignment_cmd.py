#!/usr/bin/env python3
"""Archive-gate alignment CLI (ADR-0068 D2/D3/D6).

Called from `_lib/archive.sh::archive_gate_check` **before** the
`FORCE_ARCHIVE_INCOMPLETE` early return. The authoritative artifact root is
resolved with `authoritative_root(tasks_root, change_name)` (worktree first,
main repo as fallback) so the gate reads the copy that was actually implemented.

Exit codes: 0 = allow (warnings / skipped inputs do not block unless
STRICT_CHANGE_GATE=yes), 1 = blocked (failed_checks non-empty).
"""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from _lib.change_alignment import (  # noqa: E402
    ChangeAlignmentReport,
    adr_verification_findings,
)
from _lib.worktree_paths import authoritative_root  # noqa: E402


#: Which input file makes each change-alignment check skip. Single mapping
#: point in the CLI — the check return signatures stay untouched (they return
#: ``(passed, severity)``, not a reason).
_MISSING_INPUT_BY_CHECK: dict[str, str] = {
    "change_adr_refs_valid": "design.md",
    "change_no_contradiction": "design.md",
    "change_task_traceability": "tasks.md",
    "adr_verification_mapping": "design.md",
}


def _skipped_notice(skipped: list[str]) -> str:
    """Truthful skipped notice: which input is missing ⇒ which checks skipped."""
    by_input: dict[str, list[str]] = {}
    for name in skipped:
        by_input.setdefault(_MISSING_INPUT_BY_CHECK.get(name, "?"), []).append(name)
    parts = [
        f"missing {missing} ⇒ skipped: {', '.join(names)}"
        for missing, names in by_input.items()
    ]
    return "⚠️  change_alignment: 引用为空（" + "；".join(parts) + "）"


def run_alignment_gate(project_root: str, change_name: str) -> int:
    root = authoritative_root(project_root, change_name)
    report = ChangeAlignmentReport.verify(root, change_name)

    skipped = [
        name for name, info in report.detail.items()
        if isinstance(info, dict) and info.get("severity") == "skipped"
    ]
    if skipped:
        print(_skipped_notice(skipped), file=sys.stderr)
    for name in report.warnings:
        if name in skipped:
            continue
        print(f"⚠️  change_alignment warning: {name}")
    for name in report.failed_checks:
        print(f"❌ change_alignment failed: {name}")

    signals = adr_verification_findings(root, change_name)
    for signal in ("missing_verification", "verification_section_empty", "unmapped_verification"):
        if signals.get(signal):
            label = "warning" if not report.strict_mode else "failed"
            print(
                f"⚠️  change_alignment [{label}] {signal}: "
                + ", ".join(signals[signal])
            )

    if not report.passed:
        print("❌ change_alignment gate: blocked (set STRICT_CHANGE_GATE off to downgrade)")
        return 1
    return 0


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("usage: archive_alignment_cmd.py <tasks_root> <change_name>", file=sys.stderr)
        return 2
    return run_alignment_gate(argv[0], argv[1])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
