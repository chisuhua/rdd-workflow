"""`plan_path` 参数化（fix-rdd-quick-closeout-gaps AC-4 的实现基础）.

`sync_iteration_after_archive` / `force_mark_archived` 增可选 `plan_path`：
不传 ⇒ 既有行为不变（字段缺失才写 `.rddf/plans/<name>.md`）；
传了 ⇒ **总是覆盖**（mode (a) 的计划文件只有一个正确答案 `quick-<change>.md`，
「既存值正确就不动」会让历史悬空指针永远修不掉）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

# 用 `skills._lib.iteration.*` 路径导入：`_lib.iteration.store` 内部 import
# `skills._lib.iteration.schema`，直接 `import _lib.iteration.X` 会重入包初始化触发
# 循环导入（既有缺陷，`phase1_plan.sh` 的注释已记）。
from skills._lib.iteration.post_archive import sync_iteration_after_archive
from skills._lib.iteration.repair import force_mark_archived


def _seed_iteration(tmp_path: Path, entry: dict) -> Path:
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    iter_path = state / "iteration.json"
    iter_path.write_text(
        json.dumps(
            {
                "version": 4,
                "current_phase": "v2.2",
                "updated_at": "2026-12-01T00:00:00+00:00",
                "changes": [entry],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return iter_path


def _seed_archive_dir(tmp_path: Path, change: str) -> None:
    d = tmp_path / "openspec" / "changes" / "archive" / f"2026-12-09-{change}"
    d.mkdir(parents=True, exist_ok=True)


def _read_entry(iter_path: Path, change: str) -> dict:
    data = json.loads(iter_path.read_text(encoding="utf-8"))
    return next(c for c in data["changes"] if c["name"] == change)


class TestSyncIterationAfterArchive:
    def test_omitted_plan_path_keeps_legacy_convention(self, tmp_path):
        """不传 ⇒ 字段缺失时写约定值（既有行为，不回归）。"""
        _seed_iteration(tmp_path, {"name": "demo", "status": "proposed",
                                   "added_at": "2026-12-01T00:00:00+00:00"})
        _seed_archive_dir(tmp_path, "demo")
        iter_path = tmp_path / ".rddf" / "state" / "iteration.json"

        sync_iteration_after_archive(str(tmp_path), "demo")

        assert _read_entry(iter_path, "demo")["plan_path"] == ".rddf/plans/demo.md"

    def test_explicit_plan_path_overwrites_existing_value(self, tmp_path):
        """传参 ⇒ 覆盖既有 `.rddf/plans/<change>.md`（悬空指针修正）。"""
        _seed_iteration(tmp_path, {
            "name": "demo", "status": "proposed",
            "added_at": "2026-12-01T00:00:00+00:00",
            "plan_path": ".rddf/plans/demo.md",
        })
        _seed_archive_dir(tmp_path, "demo")
        iter_path = tmp_path / ".rddf" / "state" / "iteration.json"

        sync_iteration_after_archive(
            str(tmp_path), "demo", plan_path=".rddf/plans/quick-demo.md"
        )

        assert _read_entry(iter_path, "demo")["plan_path"] == ".rddf/plans/quick-demo.md"

    def test_explicit_plan_path_written_when_absent(self, tmp_path):
        """传参且条目无该字段 ⇒ 写入传入值。"""
        _seed_iteration(tmp_path, {"name": "demo", "status": "proposed",
                                   "added_at": "2026-12-01T00:00:00+00:00"})
        _seed_archive_dir(tmp_path, "demo")
        iter_path = tmp_path / ".rddf" / "state" / "iteration.json"

        sync_iteration_after_archive(
            str(tmp_path), "demo", plan_path=".rddf/plans/quick-demo.md"
        )

        assert _read_entry(iter_path, "demo")["plan_path"] == ".rddf/plans/quick-demo.md"


class TestForceMarkArchived:
    def test_explicit_plan_path_overwrites_existing_value(self, tmp_path):
        """`force_mark_archived` 同样支持覆盖（它是 entry 不存在时的 fallback 入口）。"""
        _seed_iteration(tmp_path, {
            "name": "demo", "status": "proposed",
            "added_at": "2026-12-01T00:00:00+00:00",
            "plan_path": ".rddf/plans/demo.md",
        })
        _seed_archive_dir(tmp_path, "demo")
        iter_path = tmp_path / ".rddf" / "state" / "iteration.json"

        changed = force_mark_archived(
            str(tmp_path), "demo", plan_path=".rddf/plans/quick-demo.md"
        )

        assert changed is True
        assert _read_entry(iter_path, "demo")["plan_path"] == ".rddf/plans/quick-demo.md"

    def test_omitted_plan_path_does_not_invent_one(self, tmp_path):
        """不传 ⇒ 不写 plan_path（repair 的既有行为：它不发明该字段）。"""
        _seed_iteration(tmp_path, {"name": "demo", "status": "proposed",
                                   "added_at": "2026-12-01T00:00:00+00:00"})
        _seed_archive_dir(tmp_path, "demo")
        iter_path = tmp_path / ".rddf" / "state" / "iteration.json"

        force_mark_archived(str(tmp_path), "demo")

        assert "plan_path" not in _read_entry(iter_path, "demo")
