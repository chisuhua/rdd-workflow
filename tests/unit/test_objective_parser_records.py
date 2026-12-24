"""AC-1: objective parsing has ONE record-level implementation."""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from _lib import objective_parser  # noqa: E402


def _write_obj(root: Path, name: str, status: str) -> None:
    d = root / ".rddf" / "roadmap" / "objectives"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.md").write_text(
        f"---\nid: {name}\nstatus: {status}\ncreated: 2026-01-01\n"
        f"last_revised: 2026-01-01\nreview_by: 2999-01-01\nowner: rdd-planner\n"
        f"priority: P1\nmanual_deps: []\ntheme: demo\n---\n",
        encoding="utf-8",
    )


def test_collect_active_objectives_is_a_pure_wrapper_of_records(tmp_path, monkeypatch):
    sentinel = [{"id": "objective-marker", "status": "active", "marker": True}]
    calls = []

    def fake_records(project_root):
        calls.append(project_root)
        return sentinel

    monkeypatch.setattr(objective_parser, "collect_active_objectives_records", fake_records)
    out = objective_parser.collect_active_objectives(tmp_path)
    assert json.loads(out) == sentinel
    assert out == json.dumps(sentinel, ensure_ascii=False)
    assert len(calls) == 1


def test_records_empty_when_no_objectives_dir(tmp_path):
    assert objective_parser.collect_active_objectives_records(tmp_path) == []
    assert objective_parser.collect_active_objectives(tmp_path) == "[]"


def test_records_active_deferred_only(tmp_path):
    _write_obj(tmp_path, "objective-a", "active")
    _write_obj(tmp_path, "objective-b", "deferred")
    _write_obj(tmp_path, "objective-c", "completed")
    recs = objective_parser.collect_active_objectives_records(tmp_path)
    assert {r["id"]: r["status"] for r in recs} == {
        "objective-a": "active",
        "objective-b": "deferred",
    }
