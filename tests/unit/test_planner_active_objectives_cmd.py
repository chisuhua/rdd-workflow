"""AC-2 / AC-4 / AC-5 / AC-6: `rddf planner active-objectives` + `refresh-handoff`."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from _lib.cli.planner_cmd import cmd_planner  # noqa: E402


def _obj(root: Path, name: str, status: str) -> None:
    d = root / ".rddf" / "roadmap" / "objectives"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.md").write_text(
        f"---\nid: {name}\nstatus: {status}\ncreated: 2026-01-01\n"
        f"last_revised: 2026-01-01\nreview_by: 2999-01-01\nowner: rdd-planner\n"
        f"priority: P1\nmanual_deps: []\ntheme: demo\n---\n",
        encoding="utf-8",
    )


def _seed_repo(tmp_path: Path) -> Path:
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    _obj(tmp_path, "objective-a", "active")
    _obj(tmp_path, "objective-b", "deferred")
    _obj(tmp_path, "objective-c", "completed")
    return tmp_path


def test_active_objectives_json_double_set(tmp_path, capsys):
    root = _seed_repo(tmp_path)
    # stale handoff snapshot (lists a completed objective as active) — the
    # read-only outlet must derive from objective files, NOT from this snapshot
    (root / ".rddf" / "state" / ".planner-handoff.json").write_text(
        json.dumps({"schema": "planner-handoff-v1",
                    "active_objectives": [{"id": "objective-c", "status": "active"}]}),
        encoding="utf-8",
    )
    rc = cmd_planner(["active-objectives", "--json", "--project-root", str(root)])
    out = json.loads(capsys.readouterr().out)
    active = {r["id"] for r in out if r["status"] == "active"}
    deferred = {r["id"] for r in out if r["status"] == "deferred"}
    assert active == {"objective-a"}
    assert deferred == {"objective-b"}
    assert rc == 0


def test_active_objectives_is_read_only(tmp_path, capsys):
    root = _seed_repo(tmp_path)
    handoff = root / ".rddf" / "state" / ".planner-handoff.json"
    handoff.write_text(
        json.dumps({"schema": "planner-handoff-v1",
                    "planner_complete_at": "2026-12-22T16:55:34+00:00"}),
        encoding="utf-8",
    )
    before = hashlib.sha256(handoff.read_bytes()).hexdigest()
    cmd_planner(["active-objectives", "--json", "--project-root", str(root)])
    capsys.readouterr()
    assert hashlib.sha256(handoff.read_bytes()).hexdigest() == before


def test_active_objectives_degrades_gracefully_without_dir(tmp_path, capsys):
    rc = cmd_planner(["active-objectives", "--json", "--project-root", str(tmp_path)])
    assert rc == 0
    assert json.loads(capsys.readouterr().out) == []


def test_active_objectives_table_mode(tmp_path, capsys):
    root = _seed_repo(tmp_path)
    rc = cmd_planner(["active-objectives", "--project-root", str(root)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "objective-a" in out and "active" in out


def test_refresh_handoff_preserves_event_time_and_updates_snapshot(tmp_path, capsys):
    import re
    from datetime import datetime, timezone

    root = _seed_repo(tmp_path)
    handoff = root / ".rddf" / "state" / ".planner-handoff.json"
    handoff.write_text(
        json.dumps({
            "schema": "planner-handoff-v1", "version": 1, "owner": "rdd-planner",
            "planner_complete_at": "2026-12-22T16:55:34.550706+00:00",
            "current_sprint": "sprint-2026-11",
            "proposals_ready": ["p1"], "proposals_approved_count": 2,
            "features_active": ["feat-a"], "awaiting_builder": ["c1"],
            "recommended_route": "complex",
            "active_objectives": [{"id": "objective-c", "status": "active"}],
        }),
        encoding="utf-8",
    )
    rc = cmd_planner(["refresh-handoff", "--project-root", str(root)])
    capsys.readouterr()
    assert rc == 0
    doc = json.loads(handoff.read_text(encoding="utf-8"))
    snap = {o["id"]: o["status"] for o in doc["active_objectives"]}
    assert snap == {"objective-a": "active", "objective-b": "deferred"}
    assert doc["planner_complete_at"] == "2026-12-22T16:55:34.550706+00:00"  # event time
    assert doc["current_sprint"] == f"sprint-{datetime.now(timezone.utc):%Y-%m}"
    assert doc["proposals_ready"] == ["p1"]
    assert doc["awaiting_builder"] == ["c1"]
    assert doc["recommended_route"] == "complex"
    assert doc["proposals_approved_count"] == 2
    assert re.match(r"^sprint-\d{4}-\d{2}$", doc["current_sprint"])


def test_refresh_handoff_without_prior_file_sets_complete_at(tmp_path, capsys):
    root = _seed_repo(tmp_path)
    rc = cmd_planner(["refresh-handoff", "--project-root", str(root)])
    capsys.readouterr()
    assert rc == 0
    doc = json.loads((root / ".rddf" / "state" / ".planner-handoff.json").read_text())
    assert doc["planner_complete_at"]
    assert {o["id"]: o["status"] for o in doc["active_objectives"]} == {
        "objective-a": "active",
        "objective-b": "deferred",
    }


def test_refresh_handoff_degrades_without_objectives_dir(tmp_path, capsys):
    rc = cmd_planner(["refresh-handoff", "--project-root", str(tmp_path)])
    capsys.readouterr()
    assert rc == 0
    doc = json.loads((tmp_path / ".rddf" / "state" / ".planner-handoff.json").read_text())
    assert doc["active_objectives"] == []


def test_refresh_handoff_refuses_linked_worktree_root(tmp_path, capsys):
    import subprocess

    def _git(*args, cwd=tmp_path):
        subprocess.run(
            ["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", *args],
            check=True, capture_output=True,
        )

    _git("init", "-q", ".")
    _git("commit", "-q", "--allow-empty", "-m", "init")
    wt = tmp_path.parent / (tmp_path.name + "-wt")
    _git("worktree", "add", "-q", "-b", "openspec/wt-guard", str(wt))
    rc = cmd_planner(["refresh-handoff", "--project-root", str(wt)])
    out = capsys.readouterr()
    assert rc == 3
    assert "worktree" in (out.err + out.out).lower()
    assert not (wt / ".rddf" / "state" / ".planner-handoff.json").exists()


def test_skill_doc_marks_handoff_objectives_as_snapshot():
    text = (PROJECT_ROOT / "skills" / "rdd-planner" / "SKILL.md").read_text(encoding="utf-8")
    assert "写入时点的历史记录" in text
    assert "rddf planner active-objectives" in text
