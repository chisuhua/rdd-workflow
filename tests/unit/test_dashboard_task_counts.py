"""The dashboard's task column is **live**, not the iteration.json pair.

``iteration.json`` records the task counter only at plan time and at the
P2 setup snapshot (0/N); nothing writes it between there and the P3
archive sync. Rendering that pair as progress made the dashboard show
``0/12`` for a change with 11/12 boxes checked in its worktree.

判据来源：dashboard 的 Changes 段渲染的是**进度**（renderer 直接显示
``done/total``），所以它必须读真源 —— 权威 tasks.md（worktree → 主仓
fallback），与 `rddf status` 同源；归档条目保留记账快照。
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from skills._lib.dashboard import collect


def _git(*args: str, cwd: Path) -> None:
    subprocess.run(
        ["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", *args],
        check=True,
        capture_output=True,
    )


def _write_iteration(root: Path, changes: list[dict]) -> None:
    state = root / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    (state / "iteration.json").write_text(
        json.dumps(
            {
                "version": 7,
                "updated_at": "2026-12-05T00:00:00Z",
                "current_phase": "default",
                "changes": changes,
            }
        ),
        encoding="utf-8",
    )


def _write_tasks(root: Path, name: str, body: str) -> None:
    change = root / "openspec" / "changes" / name
    change.mkdir(parents=True, exist_ok=True)
    (change / "tasks.md").write_text(body, encoding="utf-8")


def _entry(data, name: str):
    return next(c for c in data.changes if c.name == name)


def test_an_active_change_shows_the_live_count_not_the_recorded_one(tmp_path):
    root = tmp_path / "proj"
    root.mkdir()
    _write_iteration(
        root,
        [{"name": "c1", "status": "in_worktree", "tasks_done": 0, "tasks_total": 12}],
    )
    _write_tasks(root, "c1", "- [x] a\n- [x] b\n- [x] c\n- [ ] d\n")

    data = collect(str(root))
    entry = _entry(data, "c1")
    assert (entry.tasks_done, entry.tasks_total) == (3, 4), entry


def test_the_worktree_copy_wins_over_the_stale_main_repo_copy(tmp_path):
    main = tmp_path / "main"
    main.mkdir()
    _git("init", "-q", ".", cwd=main)
    _git("commit", "-q", "--allow-empty", "-m", "init", cwd=main)
    wt = tmp_path / "wt"
    _git("worktree", "add", "-q", "-b", "openspec/c1", str(wt), cwd=main)

    _write_iteration(
        main,
        [{"name": "c1", "status": "in_worktree", "tasks_done": 0, "tasks_total": 5}],
    )
    _write_tasks(main, "c1", "- [ ] a\n- [ ] b\n- [ ] c\n- [ ] d\n- [ ] e\n")
    _write_tasks(wt, "c1", "- [x] a\n- [x] b\n- [x] c\n- [x] d\n- [ ] e\n")

    data = collect(str(main))
    entry = _entry(data, "c1")
    assert (entry.tasks_done, entry.tasks_total) == (4, 5), entry


def test_an_archived_change_keeps_its_recorded_snapshot(tmp_path):
    """The change directory has moved under ``changes/archive/`` — the
    recorded pair is the archive's own snapshot."""
    root = tmp_path / "proj"
    root.mkdir()
    _write_iteration(
        root,
        [{"name": "old", "status": "archived", "tasks_done": 120, "tasks_total": 120}],
    )

    data = collect(str(root))
    entry = _entry(data, "old")
    assert (entry.tasks_done, entry.tasks_total) == (120, 120), entry


def test_a_change_without_tasks_md_falls_back_to_the_recorded_pair(tmp_path):
    """rdd-quick has no tasks.md — the recorded pair is all there is."""
    root = tmp_path / "proj"
    root.mkdir()
    _write_iteration(
        root,
        [{"name": "quick", "status": "in_worktree", "tasks_done": 0, "tasks_total": 0}],
    )

    data = collect(str(root))
    entry = _entry(data, "quick")
    assert (entry.tasks_done, entry.tasks_total) == (0, 0), entry


def test_a_worktree_only_change_is_listed_and_does_not_warn(tmp_path):
    """主仓副本被删（只剩 worktree）⇒ 该 change 仍进 Changes 段，且不报漂移。

    漂移检测若只看主仓，会把这种 change 误报成「iteration 有记录但目录不见了」。
    """
    main = tmp_path / "main"
    main.mkdir()
    _git("init", "-q", ".", cwd=main)
    _git("commit", "-q", "--allow-empty", "-m", "init", cwd=main)
    wt = tmp_path / "wt"
    _git("worktree", "add", "-q", "-b", "openspec/c1", str(wt), cwd=main)

    _write_iteration(
        main,
        [{"name": "c1", "status": "in_worktree", "tasks_done": 0, "tasks_total": 4}],
    )
    _write_tasks(wt, "c1", "- [x] a\n- [x] b\n")

    data = collect(str(main))
    entry = _entry(data, "c1")
    assert (entry.tasks_done, entry.tasks_total) == (2, 2), entry
    assert not [w for w in data.divergence_warnings if "c1" in w], data.divergence_warnings
