"""rdd-doctor category: planner-feedback (per add-planner-feedback-schema-and-doctor).

Inspects `.rddf/state/.planner-feedback.json` — the planner→arch advisory channel:

- S0 (CRITICAL): the file is corrupt (json.load raises) — **must not** be masked
  as "the file has no entries".  `read_planner_feedback()` swallows
  JSONDecodeError and returns an empty schema, so a check built on it would
  never see the corruption that a recompute then overwrites away.
- S1 (WARNING): an entry cannot be constructed as `FeedbackEntry`
  (missing / extra keys, bad enum) — it stays in the file but is silently
  dropped from the counters.
- S2 (WARNING): `summary` counters disagree with the actual entries.
- S3 (WARNING): the schema file is missing, or the top-level `schema` value
  is not "planner-feedback-v1".

Pure read-only; never writes the state file.  The file being absent (or an
empty shell) is a normal state for a fresh project ⇒ no finding.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from doctor_render import Finding, Severity  # noqa: E402

#: Package root (the directory that CONTAINS `_lib/`) — used to find the
#: schema file in layouts where the project does not carry `_lib/` itself
#: (spoke projects install the package elsewhere).
_PACKAGE_ROOT = _PROJECT_ROOT

_OPEN_STATUSES = ("open", "acknowledged", "resolved", "dismissed")


def _feedback_path(project_root: Path) -> Path:
    return project_root / ".rddf" / "state" / ".planner-feedback.json"


def _schema_path(project_root: Path) -> Path | None:
    """Locate `planner_feedback_schema.json` (project copy first, package second)."""
    candidates = [
        project_root / "_lib" / "schemas" / "planner_feedback_schema.json",
        _PACKAGE_ROOT / "_lib" / "schemas" / "planner_feedback_schema.json",
    ]
    for c in candidates:
        if c.is_file():
            return c
    return None


def _constructible(entry: dict) -> bool:
    """True when the entry can be built as a `FeedbackEntry`."""
    from _lib.planner_feedback import FeedbackEntry
    try:
        FeedbackEntry(**entry)
    except (TypeError, ValueError):
        return False
    return True


def _group_counts(entries: list) -> dict:
    """Count the entries the way `compute_summary` does."""
    counts = {
        "open_critical": 0,
        "open_warning": 0,
        "open_info": 0,
        "acknowledged": 0,
        "resolved": 0,
        "dismissed": 0,
    }
    for e in entries:
        status = e.get("status")
        if status == "open":
            severity = e.get("severity")
            if severity == "critical":
                counts["open_critical"] += 1
            elif severity == "warning":
                counts["open_warning"] += 1
            else:
                counts["open_info"] += 1
        elif status in counts:
            counts[status] += 1
    return counts


def run(project_root: Path | None = None) -> List[Finding]:
    import os

    if project_root is None:
        project_root = Path(os.environ.get("RDDF_PROJECT_ROOT", "."))

    path = _feedback_path(project_root)
    if not path.is_file():
        return []

    findings: List[Finding] = []
    rel = str(path.relative_to(project_root))

    # --- S0: corruption (explicit json.load — NOT read_planner_feedback) ---
    try:
        with path.open(encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        findings.append(Finding(
            severity=Severity.CRITICAL,
            category="planner-feedback",
            file=rel,
            line=None,
            snippet=f"S0: state file unreadable/corrupt: {exc}",
            fix_hint=("back up .rddf/state/.planner-feedback.json, then repair it by hand; "
                      "a recompute would otherwise overwrite it with an empty document"),
        ))
        return findings

    entries = data.get("feedbacks") or []

    # --- S1: entries that cannot be constructed ---
    bad = [e for e in entries if isinstance(e, dict) and not _constructible(e)]
    if bad:
        shown = bad[:10]
        listing = ", ".join(str(e.get("feedback_id", "?")) for e in shown)
        extra = f" (+{len(bad) - 10} more)" if len(bad) > 10 else ""
        findings.append(Finding(
            severity=Severity.WARNING,
            category="planner-feedback",
            file=rel,
            line=None,
            snippet=(f"S1: {len(bad)} entr(ies) cannot be constructed as FeedbackEntry "
                     f"(they stay in the file but are dropped from the counters): "
                     f"{listing}{extra}"),
            fix_hint="fix or remove the malformed entries (missing / extra keys, bad enum)",
        ))

    # --- S2: summary vs entries ---
    summary = data.get("summary")
    if isinstance(summary, dict) and summary:
        actual = _group_counts(entries)
        diff = {k: (summary.get(k, 0), actual[k]) for k in actual if summary.get(k, 0) != actual[k]}
        if diff:
            detail = "; ".join(
                f"{k}: summary={s} actual={a}" for k, (s, a) in sorted(diff.items())
            )
            findings.append(Finding(
                severity=Severity.WARNING,
                category="planner-feedback",
                file=rel,
                line=None,
                snippet=f"S2: summary disagrees with the entries — {detail}",
                fix_hint="run `rddf planner feedback --recompute` or fix the summary by hand",
            ))

    # --- S3: contract (schema file present + version string) ---
    schema_file = _schema_path(project_root)
    if schema_file is None:
        findings.append(Finding(
            severity=Severity.WARNING,
            category="planner-feedback",
            file=rel,
            line=None,
            snippet="S3: schema file planner_feedback_schema.json is missing",
            fix_hint="add _lib/schemas/planner_feedback_schema.json (package side)",
        ))
    elif data.get("schema") != "planner-feedback-v1":
        findings.append(Finding(
            severity=Severity.WARNING,
            category="planner-feedback",
            file=rel,
            line=None,
            snippet=(f"S3: top-level schema = {data.get('schema')!r} "
                     "(expected 'planner-feedback-v1')"),
            fix_hint="align the file with the schema version",
        ))

    return findings
