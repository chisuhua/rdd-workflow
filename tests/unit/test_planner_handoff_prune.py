"""`planner_handoff.prune_awaiting_builder` — 归档成功后剪掉已归档的 change。

背景：`.planner-handoff.json::awaiting_builder` 是 builder P0 的**入队名单**
（`skills/rdd-builder/SKILL.md` 让 agent「查该数组确认 change 在列」）。
归档成功后若不剪枝，已归档的 change 仍显示「等待 builder」⇒ 诱导对已归档的
change 重跑 P0。

契约（与实现一一对应）：
  * 剪掉目标名，**保留**其它名；
  * 幂等：再剪一次返回 False 且文件不变；
  * 缺文件 / 损坏 / `awaiting_builder` 不是数组 ⇒ 静默 no-op（不抛异常）——
    记账失败绝不能让归档失败；
  * 原子写（`os.replace`）：并发读者不会看到半截文件。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from _lib.planner_handoff import prune_awaiting_builder  # noqa: E402


def _write_handoff(root: Path, awaiting) -> Path:
    state = root / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    path = state / ".planner-handoff.json"
    doc = {
        "schema": "planner-handoff-v1",
        "version": 1,
        "owner": "rdd-planner",
        "awaiting_builder": awaiting,
        "recommended_route": "complex",
    }
    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return path


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_prunes_the_target_and_keeps_the_rest(tmp_path):
    path = _write_handoff(tmp_path, ["demo", "other"])
    assert prune_awaiting_builder(str(tmp_path), "demo") is True
    doc = _read(path)
    assert doc["awaiting_builder"] == ["other"]
    # the rest of the document must survive untouched
    assert doc["recommended_route"] == "complex"
    assert doc["schema"] == "planner-handoff-v1"


def test_is_idempotent(tmp_path):
    path = _write_handoff(tmp_path, ["demo"])
    assert prune_awaiting_builder(str(tmp_path), "demo") is True
    before = path.read_text(encoding="utf-8")
    assert prune_awaiting_builder(str(tmp_path), "demo") is False
    assert path.read_text(encoding="utf-8") == before


def test_missing_file_is_a_noop(tmp_path):
    assert prune_awaiting_builder(str(tmp_path), "demo") is False


def test_corrupt_file_is_a_noop_and_not_rewritten(tmp_path):
    path = tmp_path / ".rddf" / "state" / ".planner-handoff.json"
    path.parent.mkdir(parents=True)
    path.write_text("{not json", encoding="utf-8")
    assert prune_awaiting_builder(str(tmp_path), "demo") is False
    assert path.read_text(encoding="utf-8") == "{not json"


def test_missing_or_non_list_awaiting_builder_is_a_noop(tmp_path):
    path = _write_handoff(tmp_path, [])
    doc = _read(path)
    del doc["awaiting_builder"]
    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    assert prune_awaiting_builder(str(tmp_path), "demo") is False

    path2 = _write_handoff(tmp_path / "b", "not-a-list")
    assert prune_awaiting_builder(str(tmp_path / "b"), "demo") is False
    assert _read(path2)["awaiting_builder"] == "not-a-list"


def test_empty_change_name_is_a_noop(tmp_path):
    path = _write_handoff(tmp_path, ["demo"])
    assert prune_awaiting_builder(str(tmp_path), "") is False
    assert _read(path)["awaiting_builder"] == ["demo"]
