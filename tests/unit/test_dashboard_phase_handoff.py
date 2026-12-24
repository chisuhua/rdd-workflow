"""Dashboard phase panel reads the effective (v4-first) stage handoff.

Covers AC-1 / AC-3 (dashboard side) / AC-4 / AC-5 / AC-6 of
``fix-v4-phase-status-handoff-read``:

  - v4 ``.planner-handoff.json`` ⇒ Plan done in plain + terminal render modes,
    json carries ``plan_complete_at`` (event time, never refreshed) + ``active_changes``
  - v4 + v3 both present ⇒ v4 wins
  - v4 corrupt ⇒ explicit "unknown" panel, no fallback to v3
  - no handoff ⇒ "not started", never raises
  - v3-only fixture ⇒ behaviour unchanged
  - old v1.0 handoff without ``planner_complete_at`` ⇒ "not started"
  - ADR count is disk-derived (``adr_catalog.discover_adr_files``)
"""
from __future__ import annotations

import json
from pathlib import Path

from skills._lib.dashboard import collect
from skills._lib.dashboard.renderer import render

V4_HANDOFF = {
    "schema": "planner-handoff-v1",
    "planner_complete_at": "2026-12-22T16:55:34.550706+00:00",
    "awaiting_builder": ["fix-a", "fix-b"],
}

ARCH_HANDOFF = {
    "arch_complete_at": "2026-08-15T16:40:59.312736+00:00",
    "adr_count": 1,  # stale snapshot — the panel MUST NOT read it
}


def _make_project(tmp_path: Path, *, planner_handoff=None, plan_handoff=None, arch_handoff=None):
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    for name, payload in (
        (".planner-handoff.json", planner_handoff),
        (".plan-handoff.json", plan_handoff),
        (".arch-handoff.json", arch_handoff),
    ):
        if payload is None:
            continue
        text = payload if isinstance(payload, str) else json.dumps(payload)
        (state / name).write_text(text, encoding="utf-8")
    return str(tmp_path)


def _write_adrs(tmp_path: Path, n: int):
    adr_dir = tmp_path / "docs" / "adr"
    adr_dir.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        (adr_dir / f"ADR-{i:04d}-x.md").write_text(f"# ADR {i}\n", encoding="utf-8")


def _render_terminal(data, tmp_path: Path) -> str:
    """Terminal mode bypasses the non-TTY auto-degrade via output_file."""
    return render(data, mode="terminal", output_file=str(tmp_path / "dash.txt"))


def test_collect_v4_sets_event_time_and_awaiting_builder(tmp_path):
    root = _make_project(tmp_path, planner_handoff=V4_HANDOFF)
    data = collect(root)
    assert data.plan.plan_complete_at == "2026-12-22T16:55:34.550706+00:00"
    assert data.plan.active_changes == 2
    assert data.plan.committed_changes == ["fix-a", "fix-b"]
    assert data.plan.plan_corrupt is False


def test_collect_v4_awaiting_builder_missing_or_non_list(tmp_path):
    for payload in (
        {"planner_complete_at": "2026-12-22T16:55:34+00:00"},
        {"planner_complete_at": "2026-12-22T16:55:34+00:00", "awaiting_builder": "oops"},
    ):
        root = _make_project(tmp_path, planner_handoff=payload)
        data = collect(root)
        assert data.plan.active_changes == 0
        assert data.plan.committed_changes == []
        assert data.plan.plan_complete_at == "2026-12-22T16:55:34+00:00"


def test_collect_v3_fallback_unchanged(tmp_path):
    root = _make_project(
        tmp_path,
        plan_handoff={
            "plan_complete_at": "2020-01-01T00:00:00Z",
            "active_changes": 3,
            "committed_changes": ["old-a"],
        },
    )
    data = collect(root)
    assert data.plan.plan_complete_at == "2020-01-01T00:00:00Z"
    assert data.plan.active_changes == 3
    assert data.plan.committed_changes == ["old-a"]


def test_collect_v4_corrupt_no_fallback_to_v3(tmp_path):
    root = _make_project(
        tmp_path,
        planner_handoff="{not json",
        plan_handoff={"plan_complete_at": "2020-01-01T00:00:00Z", "active_changes": 1},
    )
    data = collect(root)
    assert data.plan.plan_corrupt is True
    assert data.plan.plan_complete_at is None
    assert data.plan.active_changes is None


def test_v4_plan_done_in_plain_and_terminal_and_json(tmp_path):
    root = _make_project(tmp_path, arch_handoff=ARCH_HANDOFF, planner_handoff=V4_HANDOFF)
    data = collect(root)
    plain = render(data, mode="plain")
    terminal = render(data, mode="terminal", output_file=str(tmp_path / "dash.txt"))
    assert "[$] Plan  done" in plain
    assert "2026-12-22T16:55:34.550706+00:00" in plain  # event time, as-is
    assert "💼 Plan  done" in terminal
    for out in (plain, terminal):
        assert "not started" not in out
        assert "Ship waiting on plan" not in out
    parsed = json.loads(render(data, mode="json"))
    assert parsed["plan"]["plan_complete_at"] == "2026-12-22T16:55:34.550706+00:00"
    assert parsed["plan"]["active_changes"] == 2


def test_v4_corrupt_panels_say_unknown_not_started(tmp_path):
    root = _make_project(
        tmp_path,
        arch_handoff=ARCH_HANDOFF,
        planner_handoff="{not json",
        plan_handoff={"plan_complete_at": "2020-01-01T00:00:00Z", "active_changes": 1},
    )
    data = collect(root)
    plain = render(data, mode="plain")
    terminal = render(data, mode="terminal", output_file=str(tmp_path / "dash.txt"))
    for out in (plain, terminal):
        assert "损坏" in out
        assert "not started" not in out
        assert "Ship waiting on plan" not in out
        assert "2020-01-01T00:00:00Z" not in out  # v3 was NOT consumed
    assert "[!]" in plain
    assert "⚠️" in terminal


def test_v4_old_handoff_without_complete_at_shows_not_started(tmp_path):
    """Old v1.0 handoff (no planner_complete_at) ⇒ do NOT pretend complete."""
    root = _make_project(
        tmp_path,
        planner_handoff={"schema": "planner-handoff-v1", "proposals_ready": []},
    )
    data = collect(root)
    assert data.plan.plan_complete_at is None
    out = render(data, mode="plain")
    assert "[ ] Plan  not started" in out


def test_no_handoff_shows_not_started_and_no_stack(tmp_path):
    root = _make_project(tmp_path)
    data = collect(root)
    out = render(data, mode="plain")
    assert "[ ] Plan  not started" in out


def test_dashboard_adr_count_is_disk_derived(tmp_path):
    from _lib.adr_catalog import discover_adr_files

    root = _make_project(tmp_path, arch_handoff=ARCH_HANDOFF)
    _write_adrs(tmp_path, 3)
    data = collect(root)
    expected = len(discover_adr_files(Path(root))[1])
    assert expected == 3
    assert data.arch.adr_count == 3  # not the stale snapshot value 1
    # Mutating the snapshot must not change the panel (proves it no longer reads it)
    (tmp_path / ".rddf" / "state" / ".arch-handoff.json").write_text(
        json.dumps({**ARCH_HANDOFF, "adr_count": 99}), encoding="utf-8"
    )
    assert collect(root).arch.adr_count == 3
