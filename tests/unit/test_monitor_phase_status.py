"""rddf monitor Phase Status + ADR count + rddf validate state-file list.

Covers AC-2 / AC-3 (monitor side) / AC-4 (corrupt) / AC-8 of
``fix-v4-phase-status-handoff-read``.
"""
from __future__ import annotations

import io
import json
from contextlib import redirect_stdout
from pathlib import Path


def _make_project(tmp_path: Path, *, arch_handoff=None, planner_handoff=None, plan_handoff=None):
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    for name, payload in (
        (".arch-handoff.json", arch_handoff),
        (".planner-handoff.json", planner_handoff),
        (".plan-handoff.json", plan_handoff),
    ):
        if payload is None:
            continue
        text = payload if isinstance(payload, str) else json.dumps(payload)
        (state / name).write_text(text, encoding="utf-8")
    return str(tmp_path)


def _capture_monitor(project_root: str) -> str:
    from _lib.cli.monitor_cmd import _render_monitor

    buf = io.StringIO()
    with redirect_stdout(buf):
        _render_monitor(project_root)
    return buf.getvalue()


def _write_adrs(tmp_path: Path, n: int):
    adr_dir = tmp_path / "docs" / "adr"
    adr_dir.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        (adr_dir / f"ADR-{i:04d}-x.md").write_text(f"# ADR {i}\n", encoding="utf-8")


ARCH = {"arch_complete_at": "2026-08-15T16:40:59Z", "adr_count": 1}


def test_monitor_adr_count_is_disk_derived(tmp_path):
    from _lib.adr_catalog import discover_adr_files

    root = _make_project(tmp_path, arch_handoff=ARCH)
    _write_adrs(tmp_path, 3)
    assert len(discover_adr_files(Path(root))[1]) == 3
    out = _capture_monitor(root)
    assert "✅ arch done (3 ADRs)" in out
    assert "(1 ADRs)" not in out
    # Mutating the snapshot must not change the panel
    (tmp_path / ".rddf" / "state" / ".arch-handoff.json").write_text(
        json.dumps({**ARCH, "adr_count": 99}), encoding="utf-8"
    )
    assert "✅ arch done (3 ADRs)" in _capture_monitor(root)


def test_monitor_v4_plan_done_with_event_time(tmp_path):
    root = _make_project(
        tmp_path,
        arch_handoff=ARCH,
        planner_handoff={
            "schema": "planner-handoff-v1",
            "planner_complete_at": "2026-12-22T16:55:34+00:00",
        },
    )
    out = _capture_monitor(root)
    assert "plan done (2026-12-22T16:55:34+00:00)" in out
    assert "plan not done" not in out


def test_monitor_v4_old_handoff_without_complete_at_not_done(tmp_path):
    root = _make_project(
        tmp_path,
        arch_handoff=ARCH,
        planner_handoff={"schema": "planner-handoff-v1", "proposals_ready": []},
    )
    out = _capture_monitor(root)
    assert "plan not done" in out


def test_monitor_v3_plan_status_unchanged(tmp_path):
    root = _make_project(
        tmp_path,
        arch_handoff=ARCH,
        plan_handoff={"active_changes": 2, "plan_complete_at": "2020-01-01"},
    )
    out = _capture_monitor(root)
    assert "plan done (2 active changes)" in out


def test_monitor_corrupt_handoff_says_damaged(tmp_path):
    root = _make_project(tmp_path, arch_handoff=ARCH, planner_handoff="{not json")
    out = _capture_monitor(root)
    assert "plan handoff 损坏" in out


def test_monitor_none_handoff_says_not_done(tmp_path):
    root = _make_project(tmp_path, arch_handoff=ARCH)
    out = _capture_monitor(root)
    assert "plan not done" in out


def test_validate_lists_planner_handoff(tmp_path, monkeypatch):
    from _lib.cli.validate_cmd import cmd_validate

    root = _make_project(tmp_path)
    monkeypatch.setenv("RDDF_PROJECT_ROOT", root)
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = cmd_validate([])
    out = buf.getvalue()
    assert rc == 0
    assert ".rddf/state/.planner-handoff.json" in out
    assert ".rddf/state/.plan-handoff.json" in out  # v3 entry kept
