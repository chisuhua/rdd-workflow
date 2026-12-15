"""Tests for the three new planner-feedback kinds (AC-1..AC-9).

The detectors are read-only checks over data that already exists on disk:
Phase Skeleton (roadmap.md), `active_projects` (.planner-state.json), the
valid project_id set, and the ADR directory vs the arch handoff.  Every
assertion is about the *kind + severity* produced, never about a count
snapshot of this repo (the roadmap changes weekly).
"""
from __future__ import annotations

import json
from pathlib import Path

from _lib.planner_feedback import compute_planner_feedback

SKELETON = """# Roadmap

## Phase Skeleton
| Phase | Theme | Status | Started | Done |
|-------|-------|--------|---------|------|
| phase-3 | 流程定制层 | active | | |
| phase-4 | 多方对称 + 回归 (P1-P3, 后续) | active | | |
"""

SKELETON_CROSS_REPO = """# Roadmap

## Phase Skeleton
| Phase | Theme | Status | Started | Done |
|-------|-------|--------|---------|------|
| phase-1 | 提案生成阶段 — 自动跨仓分析 (A1/A2/A3) | active | | |
"""


def _project(
    tmp_path: Path,
    *,
    skeleton: str = SKELETON,
    fragment_themes: list[str] | None = None,
    fragment_phase: str = "phase-4",
    active: list[dict] | None = None,
    unmapped: bool = False,
) -> Path:
    root = tmp_path
    (root / ".rddf" / "roadmap").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "state").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "improvements").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "roadmap.md").write_text(skeleton, encoding="utf-8")
    if fragment_themes is not None:
        frag = root / ".rddf" / "roadmap" / "phases"
        frag.mkdir(parents=True, exist_ok=True)
        (frag / f"{fragment_phase}.md").write_text(
            "---\n"
            f"id: {fragment_phase}\n"
            "kind: phase\n"
            "status: active\n"
            f"主题: [{', '.join(fragment_themes)}]\n"
            "---\n",
            encoding="utf-8",
        )
    if unmapped:
        (root / ".rddf" / "improvements" / "unmapped-demo.md").write_text(
            "---\n优先级: P1\n---\n# x\n", encoding="utf-8"
        )
    (root / ".rddf" / "state" / ".planner-state.json").write_text(
        json.dumps(
            {
                "current_sprint": "sprint-2026-12",
                "state_revision": 1,
                "active_projects": active or [],
                "unmapped_proposals": [],
            }
        ),
        encoding="utf-8",
    )
    return root


def _kinds(data: dict) -> set:
    return {e["kind"] for e in data["feedbacks"]}


def _handoff(
    root: Path,
    *,
    completed=(),
    pending=(),
    arch_complete_at: str = "2026-08-15T00:00:00+00:00",
) -> Path:
    path = root / ".rddf" / "state" / ".arch-handoff.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "adr_dir": "docs/adr",
                "completed_adr_ids": list(completed),
                "pending_adr_ids": list(pending),
                "adr_count": len(completed) + len(pending),
                "arch_complete_at": arch_complete_at,
                "arch_complete_revision": 3,
            }
        ),
        encoding="utf-8",
    )
    return path


def _adr(root: Path, *ids: str) -> None:
    d = root / "docs" / "adr"
    d.mkdir(parents=True, exist_ok=True)
    for i in ids:
        (d / f"ADR-{i}-x.md").write_text("# ADR\n", encoding="utf-8")


# --- Task 1 / AC-4: sentinels ------------------------------------------------


def test_no_roadmap_produces_no_roadmap_kinds(tmp_path):
    """AC-4 sentinel: without a roadmap no roadmap kind may be emitted."""
    root = tmp_path / "bare"
    (root / ".rddf" / "state").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "improvements").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "state" / ".planner-state.json").write_text(
        json.dumps(
            {
                "state_revision": 1,
                "active_projects": [
                    {"project_id": "任意主题", "phase": "phase-1", "proposal": "x"}
                ],
                "unmapped_proposals": [],
            }
        ),
        encoding="utf-8",
    )
    data = compute_planner_feedback(str(root))
    assert "roadmap_staleness" not in _kinds(data)
    assert "coverage_gap" not in _kinds(data)


def test_empty_skeleton_table_produces_no_roadmap_kinds(tmp_path):
    """AC-4: a roadmap without a Phase Skeleton table is the same as no roadmap."""
    root = _project(tmp_path, skeleton="# Roadmap\n\n## Notes\n\nnothing here\n")
    data = compute_planner_feedback(str(root))
    assert "roadmap_staleness" not in _kinds(data)
    assert "coverage_gap" not in _kinds(data)


def test_no_handoff_produces_no_adr_drift(tmp_path):
    """AC-4: without .arch-handoff.json there is nothing to compare against."""
    root = _project(tmp_path)
    _adr(root, "0001")
    data = compute_planner_feedback(str(root))
    assert "adr_drift" not in _kinds(data)


# --- Task 2: roadmap_staleness -------------------------------------------------


def test_dangling_theme_is_reported(tmp_path):
    root = _project(
        tmp_path,
        active=[{"project_id": "不存在的主题", "phase": "phase-3", "proposal": "demo"}],
    )
    data = compute_planner_feedback(str(root))
    stale = [e for e in data["feedbacks"] if e["kind"] == "roadmap_staleness"]
    assert len(stale) == 1
    assert "不存在的主题" in stale[0]["message"]
    assert stale[0]["severity"] == "warning"


def test_legal_alias_theme_is_not_reported(tmp_path):
    """The fragment alias (多方对称与回归) is a legal project_id."""
    root = _project(
        tmp_path,
        fragment_themes=["多方对称与回归", "多方对称 + 回归 (P1-P3, 后续)"],
        active=[{"project_id": "多方对称与回归", "phase": "phase-4", "proposal": "demo"}],
    )
    data = compute_planner_feedback(str(root))
    assert "roadmap_staleness" not in _kinds(data)


# --- Task 3: coverage_gap (theme equivalence classes) --------------------------


def test_empty_theme_is_reported_as_info(tmp_path):
    root = _project(
        tmp_path,
        active=[{"project_id": "流程定制层", "phase": "phase-3", "proposal": "demo"}],
    )
    data = compute_planner_feedback(str(root))
    gaps = [e for e in data["feedbacks"] if e["kind"] == "coverage_gap"]
    assert len(gaps) == 1
    assert gaps[0]["severity"] == "info"
    assert "多方对称 + 回归 (P1-P3, 后续)" in gaps[0]["theme"]


def test_attaching_to_fragment_alias_clears_the_gap(tmp_path):
    """AC-5: attaching to the fragment alias clears the skeleton theme's gap."""
    root = _project(
        tmp_path,
        skeleton=SKELETON_CROSS_REPO,
        fragment_themes=["提案生成阶段 — 自动跨仓分析"],
        fragment_phase="phase-1",
        active=[
            {
                "project_id": "提案生成阶段 — 自动跨仓分析",
                "phase": "phase-1",
                "proposal": "demo",
            }
        ],
    )
    data = compute_planner_feedback(str(root))
    gaps = [e for e in data["feedbacks"] if e["kind"] == "coverage_gap"]
    assert not any("提案生成阶段" in g["theme"] for g in gaps)


def test_removing_the_alias_project_restores_the_gap(tmp_path):
    """AC-5 discriminant: without the project the same skeleton theme is a gap."""
    root = _project(
        tmp_path,
        skeleton=SKELETON_CROSS_REPO,
        fragment_themes=["提案生成阶段 — 自动跨仓分析"],
        fragment_phase="phase-1",
        active=[],
    )
    data = compute_planner_feedback(str(root))
    gaps = [e for e in data["feedbacks"] if e["kind"] == "coverage_gap"]
    assert len(gaps) == 1
    assert "提案生成阶段" in gaps[0]["theme"]


# --- Task 4: adr_drift ---------------------------------------------------------


def test_handoff_referencing_missing_adr_is_critical(tmp_path):
    root = _project(tmp_path)
    _adr(root, "0001")
    _handoff(root, completed=["0001", "9999"])
    data = compute_planner_feedback(str(root))
    drift = [e for e in data["feedbacks"] if e["kind"] == "adr_drift"]
    assert len(drift) == 1
    assert drift[0]["severity"] == "critical"
    assert "9999" in drift[0]["message"]


def test_disk_ahead_of_handoff_is_warning(tmp_path):
    root = _project(tmp_path)
    _adr(root, "0001", "0002", "0003")
    _handoff(root, completed=["0001"])
    data = compute_planner_feedback(str(root))
    drift = [e for e in data["feedbacks"] if e["kind"] == "adr_drift"]
    assert len(drift) == 1
    assert drift[0]["severity"] == "warning"
    # AC-3: the warning carries the handoff timestamp, not a diff count
    assert "2026-08-15" in drift[0]["message"]
    assert "ADR-0000" not in drift[0]["message"]
    assert " 3 " not in drift[0]["message"]
    assert " 2 " not in drift[0]["message"]


def test_pending_ids_count_as_recorded(tmp_path):
    """AC-3: a pending id that exists on disk must not be reported critical."""
    root = _project(tmp_path)
    _adr(root, "0001", "0030")
    _handoff(root, completed=["0001"], pending=["0030"])
    data = compute_planner_feedback(str(root))
    assert not [
        e for e in data["feedbacks"] if e["kind"] == "adr_drift" and e["severity"] == "critical"
    ]


def test_template_adr_is_excluded(tmp_path):
    """AC-2: ADR-0000 is the template and must not count as a difference."""
    root = _project(tmp_path)
    _adr(root, "0000", "0001")
    _handoff(root, completed=["0001"])
    data = compute_planner_feedback(str(root))
    # template excluded ⇒ recorded == disk(non-template) ⇒ no drift at all
    assert "adr_drift" not in _kinds(data)


def test_template_only_repo_produces_no_drift(tmp_path):
    """AC-2: a disk holding only the template yields no adr_drift at all."""
    root = _project(tmp_path)
    _adr(root, "0000")
    _handoff(root, completed=[])
    data = compute_planner_feedback(str(root))
    assert "adr_drift" not in _kinds(data)


def test_three_digit_adr_ids_do_not_produce_false_positives(tmp_path):
    """AC-2: 3-digit repo — compare numerically, never by zero padding."""
    root = _project(tmp_path)
    _adr(root, "001")
    (root / ".rddf" / "project.yaml").write_text(
        "adr:\n  pattern: '^ADR-(\\d{3})-.*\\.md$'\n", encoding="utf-8"
    )
    _handoff(root, completed=["001"])
    data = compute_planner_feedback(str(root))
    assert not [e for e in data["feedbacks"] if e["kind"] == "adr_drift"]


def test_three_digit_missing_adr_is_critical(tmp_path):
    """AC-2 (4): a missing 3-digit id still produces a critical entry."""
    root = _project(tmp_path)
    _adr(root, "001")
    (root / ".rddf" / "project.yaml").write_text(
        "adr:\n  pattern: '^ADR-(\\d{3})-.*\\.md$'\n", encoding="utf-8"
    )
    _handoff(root, completed=["001", "999"])
    data = compute_planner_feedback(str(root))
    drift = [e for e in data["feedbacks"] if e["kind"] == "adr_drift"]
    assert len(drift) == 1
    assert drift[0]["severity"] == "critical"
    assert "999" in drift[0]["message"]


def test_both_directions_produce_two_entries_with_different_severity(tmp_path):
    """AC-3 (4): both directions at once -> 2 entries, different severities."""
    root = _project(tmp_path)
    _adr(root, "0001", "0002", "0003")
    _handoff(root, completed=["0001", "9999"])
    data = compute_planner_feedback(str(root))
    drift = [e for e in data["feedbacks"] if e["kind"] == "adr_drift"]
    assert len(drift) == 2
    assert {e["severity"] for e in drift} == {"critical", "warning"}


# --- AC-1: all four kinds from one fixture -------------------------------------


def test_all_four_kinds_are_emitted(tmp_path):
    """AC-1: roadmap + dangling project + handoff drift + unmapped proposal."""
    root = _project(
        tmp_path,
        active=[{"project_id": "不存在的主题", "phase": "phase-3", "proposal": "demo"}],
        unmapped=True,
    )
    _adr(root, "0001", "0002")
    _handoff(root, completed=["0001", "9999"])
    data = compute_planner_feedback(str(root))
    assert _kinds(data) == {
        "unmapped_proposal",
        "roadmap_staleness",
        "coverage_gap",
        "adr_drift",
    }


# --- Task 5 / AC-7 + AC-8: computed_from, stale, id stability ------------------


def test_new_entries_carry_computed_from_and_are_not_stale(tmp_path):
    """AC-7: the three new kinds carry the revision tuple and stay non-stale."""
    root = _project(
        tmp_path,
        active=[{"project_id": "不存在的主题", "phase": "phase-3", "proposal": "demo"}],
    )
    _adr(root, "0001")
    _handoff(root, completed=["0001", "9999"])
    compute_planner_feedback(str(root))
    second = compute_planner_feedback(str(root))
    seen = False
    for e in second["feedbacks"]:
        if e["kind"] in ("roadmap_staleness", "coverage_gap", "adr_drift"):
            seen = True
            assert set(e["computed_from"]) >= {"state_revision", "arch_handoff_revision"}
            assert e["stale"] is False
    assert seen, "the fixture must produce at least one new-kind entry"


def test_feedback_ids_are_stable_across_computes(tmp_path):
    """AC-8: new detectors must not disturb the id allocation."""
    root = _project(
        tmp_path,
        active=[{"project_id": "不存在的主题", "phase": "phase-3", "proposal": "demo"}],
        unmapped=True,
    )
    _adr(root, "0001")
    _handoff(root, completed=["0001", "9999"])
    first = compute_planner_feedback(str(root))
    second = compute_planner_feedback(str(root))
    assert {e["feedback_id"] for e in first["feedbacks"]} == {
        e["feedback_id"] for e in second["feedbacks"]
    }
    assert {e["kind"] for e in first["feedbacks"]} == {e["kind"] for e in second["feedbacks"]}


# --- Task 6 / AC-9: existing detection is unchanged ----------------------------


def test_unmapped_proposal_detection_is_unchanged(tmp_path):
    """AC-9: the existing unmapped_proposal rule and severity are untouched."""
    root = tmp_path / "imp"
    (root / ".rddf" / "improvements").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "state").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "improvements" / "no-theme.md").write_text(
        "---\n优先级: P1\n---\n# x\n", encoding="utf-8"
    )
    data = compute_planner_feedback(str(root))
    unmapped = [e for e in data["feedbacks"] if e["kind"] == "unmapped_proposal"]
    assert len(unmapped) == 1
    assert unmapped[0]["severity"] == "critical"


# --- AC-6: property assertions on the real repo (no count snapshot) -----------


def test_repo_level_properties_hold():
    """AC-6: property checks on the real repo state — no snapshot numbers.

    Skipped when the gitignored `.rddf/state/` is absent (a fresh worktree
    never carries it) — the real evidence is taken in the main repo.
    """
    import pytest

    from _lib.planner_attach import list_valid_projects

    root = Path(__file__).resolve().parents[2]
    state = root / ".rddf" / "state"
    if not (state / ".planner-state.json").is_file():
        pytest.skip("real repo state absent (gitignored in a worktree)")

    data = compute_planner_feedback(str(root))
    valid = list_valid_projects(root)

    from _lib.planner_feedback import _theme_equivalence_classes

    classes = _theme_equivalence_classes(str(root))
    active = {
        p.get("project_id") or ""
        for p in json.loads((state / ".planner-state.json").read_text(encoding="utf-8")).get(
            "active_projects", []
        )
        if isinstance(p, dict)
    }
    handoff_path = state / ".arch-handoff.json"
    arch_complete_at = ""
    if handoff_path.is_file():
        arch_complete_at = json.loads(handoff_path.read_text(encoding="utf-8")).get(
            "arch_complete_at", ""
        )

    for e in data["feedbacks"]:
        if e["kind"] == "roadmap_staleness":
            # (1) every reported theme really is outside the valid set
            assert e["theme"] not in valid
            # (2) the legal alias is never reported as dangling
            assert "多方对称与回归" not in e["theme"]
        if e["kind"] == "coverage_gap":
            # (3) info only, and the theme's equivalence class really has 0 projects
            assert e["severity"] == "info"
            spelling = e["theme"]
            group = next(
                (themes for themes in classes.values() if spelling in themes),
                [spelling],
            )
            assert not any(t in active for t in group), (
                f"theme {spelling!r} has an active project in its equivalence class"
            )
        if e["kind"] == "adr_drift" and e["severity"] == "warning":
            # (4) the warning names the handoff timestamp, never a diff count
            if arch_complete_at:
                assert arch_complete_at in e["message"]

