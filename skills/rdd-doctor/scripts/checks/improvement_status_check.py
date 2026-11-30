"""Cat: improvement-status — delivered improvements whose ``状态`` is missing or stale.

Read-only counterpart of ``rddf migrate-improvement-status``: this check
REPORTS the entries whose front-matter ``状态`` field does not record a
terminal marker even though their work is delivered (archived change, or a
ledger ``## 已实施`` row).  The write side lives in
``rddf migrate-improvement-status`` — both read the SAME verdict
(``collect_pending().status_diagnostics``), so the finding and the fix can
never drift apart.

The check is **read-only** by contract (ADR-0027 §1.0: rdd-doctor is a
static scanner; findings are fixed in the project, not reported as
rdd-workflow bugs).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import List

from doctor_render import Finding, Severity


_PROJECT_ROOT = Path(__file__).resolve().parents[4]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))


def run(project_root: Path | None = None) -> List[Finding]:
    """Report delivered improvements whose ``状态`` field is missing / stale."""
    if project_root is None:
        project_root = Path(os.environ.get("RDDF_PROJECT_ROOT", "."))

    try:
        from _lib.dashboard import collect_pending
    except Exception as exc:  # noqa: BLE001 - never raise: a broken reader
        # must not turn the whole doctor run into a CRITICAL.
        return [Finding(
            severity=Severity.WARNING,
            category="improvement-status",
            file="",
            line=None,
            snippet=f"cannot load the dashboard reader: {exc}",
            fix_hint="check that _lib/ and skills/ are present",
        )]

    try:
        snapshot = collect_pending(str(project_root))
    except Exception as exc:  # noqa: BLE001 - never raise
        return [Finding(
            severity=Severity.WARNING,
            category="improvement-status",
            file="",
            line=None,
            snippet=f"failed to scan improvements: {exc}",
            fix_hint="run `rddf status` to see the underlying error",
        )]

    findings: List[Finding] = []
    for diag in snapshot.status_diagnostics:
        rel = os.path.join(".rddf", "improvements", f"{diag.name}.md")
        if diag.kind == "missing":
            snippet = (
                f"'{diag.name}' is delivered ({diag.source}"
                f"{' ' + diag.date if diag.date else ''}) but its front matter "
                f"carries no 状态 field"
            )
        else:
            snippet = (
                f"'{diag.name}' is delivered ({diag.source}"
                f"{' ' + diag.date if diag.date else ''}) but its 状态 line "
                f"is not a terminal marker"
            )
        findings.append(Finding(
            severity=Severity.WARNING,
            category="improvement-status",
            file=rel,
            line=None,
            snippet=snippet,
            fix_hint=(
                "run `rddf migrate-improvement-status --apply` to write the "
                "terminal marker (the date is taken from the archive dir / "
                "the ledger — it is never invented)"
            ),
        ))
    return findings
