"""Unit tests for the doctor category `objective-lifecycle`.

Deterministic fixtures for every branch of
`skills/rdd-doctor/scripts/checks/objective_lifecycle_check.py::run`
(they were previously covered only incidentally, through the real repo's
objectives state — coverage therefore fluctuated with that state).
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "skills" / "rdd-doctor" / "scripts"))

import checks.objective_lifecycle_check as lifecycle  # noqa: E402
from doctor_render import Severity  # noqa: E402

_VALID = """---
id: objective-demo
status: {status}
created: 2026-01-01
last_revised: 2026-01-01
review_by: {review_by}
owner: rdd-planner
priority: P1
manual_deps: []
theme: demo
---
"""


def _objective(root: Path, name: str, *, status: str = "active",
               review_by: str = "2999-01-01") -> Path:
    d = root / ".rddf" / "roadmap" / "objectives"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{name}.md"
    p.write_text(_VALID.format(status=status, review_by=review_by), encoding="utf-8")
    return p


def test_missing_objectives_dir_returns_empty(tmp_path):
    assert lifecycle.run(tmp_path) == []


def test_valid_objective_within_grace_has_no_findings(tmp_path):
    _objective(tmp_path, "objective-demo")
    assert lifecycle.run(tmp_path) == []


def test_parse_error_is_critical(tmp_path):
    d = tmp_path / ".rddf" / "roadmap" / "objectives"
    d.mkdir(parents=True)
    (d / "objective-bad.md").write_text("no frontmatter at all\n", encoding="utf-8")
    findings = lifecycle.run(tmp_path)
    assert len(findings) == 1
    assert findings[0].severity == Severity.CRITICAL
    assert "parse error" in findings[0].snippet


def test_invalid_status_is_critical(tmp_path):
    _objective(tmp_path, "objective-demo", status="bogus")
    findings = lifecycle.run(tmp_path)
    assert len(findings) == 1
    assert findings[0].severity == Severity.CRITICAL
    assert "invalid status" in findings[0].snippet


def test_missing_review_by_is_warning(tmp_path):
    _objective(tmp_path, "objective-demo", review_by="not-a-date")
    findings = lifecycle.run(tmp_path)
    assert len(findings) == 1
    assert findings[0].severity == Severity.WARNING
    assert "non-ISO review_by" in findings[0].snippet


def test_grace_exceeded_is_warning(tmp_path):
    _objective(tmp_path, "objective-demo", status="active", review_by="2000-01-01")
    findings = lifecycle.run(tmp_path)
    assert len(findings) == 1
    assert findings[0].severity == Severity.WARNING
    assert "grace exceeded" in findings[0].snippet


# --- handoff snapshot drift (fix-planner-handoff-objective-drift AC-3) -------


def _handoff(root: Path, objectives: list) -> Path:
    import json
    p = root / ".rddf" / "state" / ".planner-handoff.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "schema": "planner-handoff-v1",
        "planner_complete_at": "2026-12-22T00:00:00+00:00",
        "active_objectives": objectives,
    }), encoding="utf-8")
    return p


def test_handoff_snapshot_drift_is_warning(tmp_path):
    _objective(tmp_path, "objective-demo", status="completed", review_by="2999-01-01")
    _handoff(tmp_path, [{"id": "objective-demo", "status": "active"}])
    findings = lifecycle.run(tmp_path)
    drift = [f for f in findings if "handoff" in f.snippet and "objective-demo" in f.snippet]
    assert len(drift) == 1
    assert drift[0].severity == Severity.WARNING
    assert "active" in drift[0].snippet and "completed" in drift[0].snippet


def test_handoff_snapshot_matches_no_drift_warning(tmp_path):
    _objective(tmp_path, "objective-demo", status="active", review_by="2999-01-01")
    _handoff(tmp_path, [{"id": "objective-demo", "status": "active"}])
    assert lifecycle.run(tmp_path) == []


def test_missing_handoff_reports_no_drift(tmp_path):
    _objective(tmp_path, "objective-demo", status="active", review_by="2999-01-01")
    assert lifecycle.run(tmp_path) == []


def test_handoff_drift_clears_after_snapshot_fix(tmp_path):
    _objective(tmp_path, "objective-demo", status="completed", review_by="2999-01-01")
    _handoff(tmp_path, [{"id": "objective-demo", "status": "active"}])
    assert lifecycle.run(tmp_path) != []
    _handoff(tmp_path, [])
    assert lifecycle.run(tmp_path) == []
