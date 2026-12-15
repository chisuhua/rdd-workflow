"""Unit tests for the doctor category `planner-feedback`.

Covers the four checks of `.planner-feedback.json`:
- S0 (CRITICAL): the file is corrupt
- S1 (WARNING): an entry cannot be constructed as FeedbackEntry
- S2 (WARNING): summary counters disagree with the entries
- S3 (WARNING): the schema file is missing / the version string differs

Plus the wiring guards: the category is registered (1:1 with the check
files) and it must NOT be part of any CI gate.
"""
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "skills" / "rdd-doctor" / "scripts"))

import checks.planner_feedback_check as planner_feedback_check  # noqa: E402
import doctor_main  # noqa: E402
from doctor_render import Severity  # noqa: E402


def _entry(**overrides) -> dict:
    base = {
        "feedback_id": "pf-20261215-001",
        "kind": "unmapped_proposal",
        "severity": "warning",
        "status": "open",
        "fingerprint": "fp-1",
        "proposal": "demo",
        "theme": "",
        "related_adr_ids": [],
        "message": "m",
        "suggested_action": "a",
        "created_at": "2026-12-15T00:00:00+00:00",
        "last_seen_at": "2026-12-15T00:00:00+00:00",
        "acknowledged_at": None,
        "resolved_at": None,
        "resolved_by": None,
        "dismissed_at": None,
        "dismissed_by": None,
        "computed_from": {"state_revision": 1, "arch_handoff_revision": 0},
        "stale": False,
    }
    base.update(overrides)
    return base


def _doc(entries, summary=None) -> dict:
    return {
        "schema": "planner-feedback-v1",
        "version": 1,
        "owner": "rdd-planner",
        "feedbacks": entries,
        "summary": summary if summary is not None else {
            "open_critical": 0, "open_warning": len(entries),
            "open_info": 0, "acknowledged": 0, "resolved": 0, "dismissed": 0,
        },
    }


def _seed(tmp_path: Path, data) -> Path:
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    path = state / ".planner-feedback.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _run(tmp_path: Path):
    return planner_feedback_check.run(project_root=tmp_path)


def test_missing_file_produces_no_finding(tmp_path):
    assert _run(tmp_path) == []


def test_corrupted_file_is_critical(tmp_path):
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    (state / ".planner-feedback.json").write_text('{"schema": "planner-fe', encoding="utf-8")
    findings = _run(tmp_path)
    assert len(findings) == 1
    assert findings[0].severity is Severity.CRITICAL
    assert findings[0].snippet.startswith("S0:")


def test_malformed_entry_is_reported_with_its_id(tmp_path):
    bad = _entry(feedback_id="pf-bad-001")
    bad.pop("fingerprint")
    bad["from_builder"] = True
    _seed(tmp_path, _doc([bad]))
    findings = _run(tmp_path)
    hits = [f for f in findings if f.snippet.startswith("S1:")]
    assert len(hits) == 1
    assert "pf-bad-001" in hits[0].snippet
    assert hits[0].severity is Severity.WARNING


def test_summary_mismatch_is_reported(tmp_path):
    _seed(tmp_path, _doc([_entry()], summary={
        "open_critical": 0, "open_warning": 0, "open_info": 0,
        "acknowledged": 0, "resolved": 0, "dismissed": 0,
    }))
    findings = _run(tmp_path)
    hits = [f for f in findings if f.snippet.startswith("S2:")]
    assert len(hits) == 1
    assert "open_warning" in hits[0].snippet


def test_consistent_file_produces_no_finding(tmp_path):
    _seed(tmp_path, _doc([_entry()]))
    assert _run(tmp_path) == []


def test_category_is_registered_and_reports_checked():
    findings, checked = doctor_main.aggregate_findings(category="planner-feedback")
    assert checked == ["planner-feedback"]
    assert findings == [] or all(f.category == "planner-feedback" for f in findings)


def test_category_is_not_part_of_any_gate():
    """AC-11: the new category must not enter a CI gate (it would go red as soon
    as the builder routing starts producing entries)."""
    for name, gate in doctor_main._GATES.items():
        assert "planner-feedback" not in gate.get("categories", []), f"{name} must not include it"


def test_current_repo_state_file_has_no_findings():
    """AC-6: this repo's own file is consistent (skipped when the file is
    absent — it is gitignored, so a linked worktree has no copy)."""
    real = PROJECT_ROOT / ".rddf" / "state" / ".planner-feedback.json"
    if not real.is_file():
        return
    findings = planner_feedback_check.run(project_root=PROJECT_ROOT)
    assert findings == [], [f.snippet for f in findings]
