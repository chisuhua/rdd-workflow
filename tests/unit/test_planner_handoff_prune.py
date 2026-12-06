"""`planner_handoff.prune_change_from_handoff` — 归档成功后两份名单同时收敛。

背景：`.planner-handoff.json` 是阶段推荐的**权威来源**，其两份名单各自有陷阱：
  * `awaiting_builder` 是 builder P0 的**入队名单**（`skills/rdd-builder/SKILL.md`
    让 agent「查该数组确认 change 在列」）⇒ 归档后仍留着会诱导对已归档 change 重跑 P0；
  * `proposals_ready` 是「可立项候选」名单 ⇒ 归档后仍留着，推荐器会把已归档 change
    当作待立项候选。

裁决（own-planner-handoff-archive-prune，2026-12-06）：归档侧是**唯一**实现
`proposals_ready` 清理的地方 —— 同一处同时剪两份名单；planner 写入侧只做一次性自愈；
读取侧不过滤。

契约（与实现一一对应）：
  * **两份名单同时收敛** —— 剪掉目标名（**精确串匹配**：`demo` 不动 `demo-2`/`DEMO`），
    **保留**其它名；
  * 幂等：再剪一次返回 False 且文件不变；
  * 缺文件 / 损坏 / 名单不是数组 ⇒ 静默 no-op（不抛异常）—— 记账失败绝不能让归档失败；
  * 原子写（`os.replace`）：并发读者不会看到半截文件；
  * 写入侧自愈：已 `archived` 的 change 不会落进新写的 handoff（两份名单都过滤）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from _lib.planner_handoff import (  # noqa: E402
    prune_change_from_handoff,
    write_planner_handoff,
)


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


def _write_both_lists(root: Path, ready, awaiting) -> Path:
    path = _write_handoff(root, awaiting)
    doc = _read(path)
    doc["proposals_ready"] = list(ready)
    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return path


def _write_iteration(root: Path, changes) -> None:
    state = root / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    (state / "iteration.json").write_text(
        json.dumps({"version": 7, "changes": changes}, indent=2), encoding="utf-8"
    )


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_prunes_the_target_and_keeps_the_rest(tmp_path):
    path = _write_handoff(tmp_path, ["demo", "other"])
    assert prune_change_from_handoff(str(tmp_path), "demo") is True
    doc = _read(path)
    assert doc["awaiting_builder"] == ["other"]
    # the rest of the document must survive untouched
    assert doc["recommended_route"] == "complex"
    assert doc["schema"] == "planner-handoff-v1"


def test_is_idempotent(tmp_path):
    path = _write_handoff(tmp_path, ["demo"])
    assert prune_change_from_handoff(str(tmp_path), "demo") is True
    before = path.read_text(encoding="utf-8")
    assert prune_change_from_handoff(str(tmp_path), "demo") is False
    assert path.read_text(encoding="utf-8") == before


def test_missing_file_is_a_noop(tmp_path):
    assert prune_change_from_handoff(str(tmp_path), "demo") is False


def test_corrupt_file_is_a_noop_and_not_rewritten(tmp_path):
    path = tmp_path / ".rddf" / "state" / ".planner-handoff.json"
    path.parent.mkdir(parents=True)
    path.write_text("{not json", encoding="utf-8")
    assert prune_change_from_handoff(str(tmp_path), "demo") is False
    assert path.read_text(encoding="utf-8") == "{not json"


def test_missing_or_non_list_awaiting_builder_is_a_noop(tmp_path):
    path = _write_handoff(tmp_path, [])
    doc = _read(path)
    del doc["awaiting_builder"]
    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    assert prune_change_from_handoff(str(tmp_path), "demo") is False

    path2 = _write_handoff(tmp_path / "b", "not-a-list")
    assert prune_change_from_handoff(str(tmp_path / "b"), "demo") is False
    assert _read(path2)["awaiting_builder"] == "not-a-list"


def test_empty_change_name_is_a_noop(tmp_path):
    path = _write_handoff(tmp_path, ["demo"])
    assert prune_change_from_handoff(str(tmp_path), "") is False
    assert _read(path)["awaiting_builder"] == ["demo"]


def test_prunes_both_lists(tmp_path):
    """AC-2/AC-3：两份名单同时收敛，不出现一半清一半留。"""
    path = _write_both_lists(tmp_path, ["demo", "other"], ["demo", "other"])
    assert prune_change_from_handoff(str(tmp_path), "demo") is True
    doc = _read(path)
    assert doc["awaiting_builder"] == ["other"]
    assert doc["proposals_ready"] == ["other"]


def test_exact_match_only_similar_names_survive(tmp_path):
    """AC-4：精确串匹配 —— `demo` 的剪枝不动 `demo-2` / `DEMO`。"""
    path = _write_both_lists(tmp_path, ["demo", "demo-2", "DEMO"], ["demo"])
    assert prune_change_from_handoff(str(tmp_path), "demo") is True
    doc = _read(path)
    assert doc["proposals_ready"] == ["demo-2", "DEMO"]
    assert doc["awaiting_builder"] == []


def test_write_side_self_heal_drops_archived_entries(tmp_path):
    """写入侧一次性自愈：已 archived 的 change 不落进新写的 handoff（两份名单）。"""
    _write_iteration(tmp_path, [{"name": "old-change", "status": "archived"},
                                {"name": "live-change", "status": "in_worktree"}])
    write_planner_handoff(str(tmp_path), ["old-change", "live-change"], 1, [], "sprint-x",
                           awaiting_builder=["old-change"])
    doc = _read(tmp_path / ".rddf" / "state" / ".planner-handoff.json")
    assert doc["proposals_ready"] == ["live-change"]
    assert doc["awaiting_builder"] == []


def test_write_side_self_heal_is_a_noop_without_iteration_state(tmp_path):
    """缺 iteration.json ⇒ 不过滤（自愈不得让写入失败）。"""
    write_planner_handoff(str(tmp_path), ["live-change"], 1, [], "sprint-x")
    doc = _read(tmp_path / ".rddf" / "state" / ".planner-handoff.json")
    assert doc["proposals_ready"] == ["live-change"]


def test_write_side_self_heal_recognises_archived_partial(tmp_path):
    """终态含 `archived_partial`（iteration schema 允许）⇒ 同样不得落进 handoff。"""
    _write_iteration(tmp_path, [{"name": "partial-change", "status": "archived_partial"}])
    write_planner_handoff(str(tmp_path), ["partial-change"], 1, [], "sprint-x",
                           awaiting_builder=["partial-change"])
    doc = _read(tmp_path / ".rddf" / "state" / ".planner-handoff.json")
    assert doc["proposals_ready"] == []
    assert doc["awaiting_builder"] == []
