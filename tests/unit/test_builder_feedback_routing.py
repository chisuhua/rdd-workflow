"""End-to-end tests for the builder -> arch ac-fail routing (AC-1..AC-9).

The channel is four contracts at once: a kind in the planner vocabulary, a
schema-valid entry written by the router, a flag persisted across recomputes,
and a wiring point that derives the real active change.  Each test exercises
one of them through the same entry points an operator uses.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from _lib.planner_feedback import (
    VALID_KINDS,
    FeedbackEntry,
    read_planner_feedback,
    write_planner_feedback,
)

_ROOT = Path(__file__).resolve().parents[2]


def _project(tmp_path: Path) -> Path:
    (tmp_path / ".rddf" / "improvements").mkdir(parents=True, exist_ok=True)
    (tmp_path / ".rddf" / "state").mkdir(parents=True, exist_ok=True)
    (tmp_path / ".rddf" / "improvements" / "demo.md").write_text(
        "---\nname: demo\n优先级: P2\n主题: 流程定制层\n---\n# demo\n",
        encoding="utf-8",
    )
    return tmp_path


def _add_change(root: Path, name: str) -> Path:
    d = root / "openspec" / "changes" / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "proposal.md").write_text("# x\n", encoding="utf-8")
    return d


def _add_builder_acfail(root: Path, *, ref_change: str = "chg-1", body: str = "boom"):
    from _lib.cli.feedback_cmd import cmd_feedback

    return cmd_feedback(
        [
            "add",
            "demo",
            "--from",
            "rdd-builder",
            "--kind",
            "ac-fail",
            "--body",
            body,
            "--ref-change",
            ref_change,
            "--project-root",
            str(root),
        ]
    )


# --- Task 1: vocabulary + argparse derivation ---------------------------------


def test_valid_kinds_contains_ac_fail():
    assert "ac-fail" in VALID_KINDS


def test_cli_kind_choices_derive_from_valid_kinds():
    """The third copy must be gone: argparse choices == VALID_KINDS."""
    src = (_ROOT / "_lib" / "cli" / "planner_cmd.py").read_text(encoding="utf-8")
    assert "choices=sorted(VALID_KINDS)" in src
    assert '"unmapped_proposal", "coverage_gap", "adr_drift", "roadmap_staleness"' not in src


def test_cli_accept_builder_source_flag_exists():
    res = subprocess.run(
        [sys.executable, "-m", "skills._lib.cli", "planner", "feedback", "--help"],
        capture_output=True,
        text=True,
        cwd=str(_ROOT),
    )
    assert "--accept-builder-source" in res.stdout


# --- Task 2: the router writes a constructible FeedbackEntry -----------------


def test_routed_entry_is_a_constructible_feedback_entry(tmp_path):
    """AC-2: the routed entry must pass FeedbackEntry(**e) — else downstream
    silently drops its counters."""
    from _lib.builder_feedback_router import route_feedback

    route_feedback(
        {
            "feedback_id": "fb-1",
            "kind": "ac-fail",
            "severity": "critical",
            "proposal": "demo",
            "ref_change": "chg-1",
            "message": "boom",
        },
        str(tmp_path),
        accept_builder_source=True,
        current_change="chg-1",
    )
    doc = read_planner_feedback(str(tmp_path))
    assert len(doc["feedbacks"]) == 1
    entry = doc["feedbacks"][0]
    FeedbackEntry(**entry)  # no raise => the shape is legal
    assert entry["kind"] == "ac-fail"
    assert entry["severity"] == "critical"
    assert "from_builder" not in entry
    assert entry["fingerprint"]
    assert entry["message"].startswith("[from_builder:chg-1]")


# --- Task 3: --accept-builder-source survives a recompute ---------------------


def test_accept_builder_source_survives_recompute(tmp_path):
    """AC-1: the top-level key must be passed through by compute."""
    from _lib.planner_feedback import compute_planner_feedback

    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    write_planner_feedback(
        str(tmp_path),
        {
            "schema": "planner-feedback-v1",
            "version": 1,
            "owner": "rdd-planner",
            "feedbacks": [],
            "summary": {},
            "accept_builder_source": False,
        },
    )
    out = compute_planner_feedback(str(tmp_path))
    assert out.get("accept_builder_source") is False


def test_cli_accept_builder_source_no_persists_across_recompute(tmp_path):
    """AC-1: --accept-builder-source no writes false; --recompute keeps it."""
    from _lib.cli.planner_cmd import cmd_planner

    root = _project(tmp_path)
    rc = cmd_planner(
        ["feedback", "--accept-builder-source", "no", "--project-root", str(root)]
    )
    assert rc == 0
    assert read_planner_feedback(str(root)).get("accept_builder_source") is False

    rc = cmd_planner(["feedback", "--recompute", "--project-root", str(root)])
    assert rc == 0
    assert read_planner_feedback(str(root)).get("accept_builder_source") is False


# --- Task 4: wiring point + current_change derivation -------------------------


def test_ac_fail_entry_is_routed(tmp_path):
    """AC-2: rddf feedback add --from rdd-builder --kind ac-fail -> planner pool."""
    from _lib.cli.planner_cmd import cmd_planner

    root = _project(tmp_path)
    _add_change(root, "chg-1")
    rc = _add_builder_acfail(root)
    assert rc == 0

    doc = read_planner_feedback(str(root))
    assert [e["kind"] for e in doc["feedbacks"]] == ["ac-fail"]
    entry = doc["feedbacks"][0]
    FeedbackEntry(**entry)
    # AC-2: summary classifies by severity — it must NOT land in open_info
    assert doc["summary"]["open_critical"] == 1
    assert doc["summary"]["open_info"] == 0

    rc = cmd_planner(["feedback", "--kind", "ac-fail", "--project-root", str(root)])
    assert rc == 0


def test_ref_change_mismatch_is_not_routed(tmp_path):
    """AC-5: two active changes -> current_change is the other one -> mismatch."""
    root = _project(tmp_path)
    _add_change(root, "chg-a")
    _add_change(root, "chg-b")
    rc = _add_builder_acfail(root, ref_change="chg-b")
    assert rc == 0
    doc = read_planner_feedback(str(root))
    assert doc["feedbacks"] == []


def test_single_active_change_is_routed(tmp_path):
    """AC-5: only one active change and ref_change == it -> routed."""
    root = _project(tmp_path)
    _add_change(root, "chg-1")
    rc = _add_builder_acfail(root, ref_change="chg-1")
    assert rc == 0
    doc = read_planner_feedback(str(root))
    assert [e["kind"] for e in doc["feedbacks"]] == ["ac-fail"]


def test_archive_directory_is_not_an_active_change(tmp_path):
    """AC-5: `openspec/changes/archive/` never counts as the active change."""
    root = _project(tmp_path)
    _add_change(root, "chg-1")
    archived = root / "openspec" / "changes" / "archive" / "2026-01-01-chg-old"
    archived.mkdir(parents=True, exist_ok=True)
    (archived / "proposal.md").write_text("# old\n", encoding="utf-8")
    rc = _add_builder_acfail(root, ref_change="chg-1")
    assert rc == 0
    doc = read_planner_feedback(str(root))
    assert [e["kind"] for e in doc["feedbacks"]] == ["ac-fail"]


# --- Task 5: survive / no-crash / reconciliation / opt-out / dedupe -----------


def test_routed_entry_survives_a_recompute(tmp_path):
    """AC-3: rddf planner sync --apply (triggers recompute) keeps the entry."""
    from _lib.cli.planner_cmd import cmd_planner

    root = _project(tmp_path)
    _add_change(root, "chg-1")
    rc = _add_builder_acfail(root)
    assert rc == 0
    before = read_planner_feedback(str(root))["feedbacks"]
    assert len(before) == 1
    fid = before[0]["feedback_id"]

    rc = cmd_planner(["sync", "--apply", "--project-root", str(root)])
    assert rc == 0

    after = read_planner_feedback(str(root))["feedbacks"]
    by_id = {e["feedback_id"]: e for e in after}
    assert fid in by_id
    assert by_id[fid]["status"] == "open"


def test_entry_does_not_break_arch_feedback_or_recompute_or_ack(tmp_path):
    """AC-4: the three paths that used to traceback on a builder entry."""
    from _lib.cli.planner_cmd import cmd_planner
    from _lib.cli.rdd_arch_cmd import cmd_arch

    root = _project(tmp_path)
    _add_change(root, "chg-1")
    rc = _add_builder_acfail(root)
    assert rc == 0
    fid = read_planner_feedback(str(root))["feedbacks"][0]["feedback_id"]

    assert cmd_arch(["feedback", "--project-root", str(root)]) == 0
    assert cmd_planner(["feedback", "--recompute", "--project-root", str(root)]) == 0
    assert cmd_planner(["feedback", "--acknowledge", fid, "--project-root", str(root)]) == 0


def test_opt_out_skips_routing_but_still_writes_feedback_section(tmp_path):
    """AC-6: accept_builder_source=false => no routing, improvement section stays."""
    from _lib.cli.planner_cmd import cmd_planner

    root = _project(tmp_path)
    _add_change(root, "chg-1")
    rc = cmd_planner(
        ["feedback", "--accept-builder-source", "no", "--project-root", str(root)]
    )
    assert rc == 0
    rc = _add_builder_acfail(root, body="opt-out-body")
    assert rc == 0

    doc = read_planner_feedback(str(root))
    assert doc["feedbacks"] == []
    improvement = (root / ".rddf" / "improvements" / "demo.md").read_text(encoding="utf-8")
    assert "## Feedback" in improvement
    assert "opt-out-body" in improvement


def test_same_entry_is_deduplicated(tmp_path):
    """AC-7: same proposal + kind + ref_change twice -> one entry."""
    from _lib.builder_feedback_router import route_feedback

    payload = {
        "feedback_id": "fb-1",
        "kind": "ac-fail",
        "severity": "critical",
        "proposal": "demo",
        "ref_change": "chg-1",
        "message": "boom",
    }
    route_feedback(dict(payload), str(tmp_path), accept_builder_source=True, current_change="chg-1")
    route_feedback(dict(payload), str(tmp_path), accept_builder_source=True, current_change="chg-1")
    doc = read_planner_feedback(str(tmp_path))
    assert len(doc["feedbacks"]) == 1


def test_arch_status_count_matches_arch_feedback_rows(tmp_path, capsys):
    """AC-8: open count +1, and it equals the number of `arch feedback` rows."""
    from _lib.cli.rdd_arch_cmd import cmd_arch
    from _lib.rdd_arch_status import build_arch_status

    root = _project(tmp_path)
    _add_change(root, "chg-1")
    before = build_arch_status(str(root))["planner"]
    before_open = before["open_total"] if before else 0

    rc = _add_builder_acfail(root)
    assert rc == 0

    after = build_arch_status(str(root))["planner"]
    assert after["open_total"] == before_open + 1

    capsys.readouterr()
    assert cmd_arch(["feedback", "--project-root", str(root)]) == 0
    out = capsys.readouterr().out
    rows = [
        line
        for line in out.splitlines()
        if line.startswith("| ") and not line.startswith("| ID") and not line.startswith("|----")
    ]
    assert len(rows) == after["open_total"]
