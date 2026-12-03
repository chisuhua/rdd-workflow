"""`_lib/worktree_paths.py` — 权威副本 resolver 的单测。

判据来源：improvement `fix-worktree-task-authority-readside` 的 AC-5（fallback）、
AC-6（并行隔离）、AC-7（fallback 顺序 = worktree → 主仓）。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _lib.worktree_paths import (  # noqa: E402
    authoritative_root,
    authoritative_tasks_path,
    worktree_path_for_change,
)


def _git(*args: str, cwd: Path) -> None:
    subprocess.run(
        ["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", *args],
        check=True,
        capture_output=True,
    )


def _repo_with_worktree(tmp_path: Path, name: str) -> tuple[Path, Path]:
    main = tmp_path / "main"
    main.mkdir()
    _git("init", "-q", ".", cwd=main)
    _git("commit", "-q", "--allow-empty", "-m", "init", cwd=main)
    _git("worktree", "add", "-q", "-b", f"openspec/{name}", str(tmp_path / "wt"), cwd=main)
    return main, tmp_path / "wt"


def test_no_worktree_falls_back_to_the_project_root(tmp_path):
    """AC-5：无 worktree（lightweight）⇒ 回落主仓，逐值同现状。"""
    assert worktree_path_for_change(str(tmp_path), "c1") is None
    assert authoritative_root(str(tmp_path), "c1") == str(tmp_path)
    assert authoritative_tasks_path(str(tmp_path), "c1") == (
        tmp_path / "openspec" / "changes" / "c1" / "tasks.md"
    )


def test_worktree_wins_over_the_project_root(tmp_path):
    """AC-7：fallback 顺序 = worktree → 主仓（worktree 在前）。"""
    main, wt = _repo_with_worktree(tmp_path, "c1")
    assert worktree_path_for_change(str(main), "c1") == str(wt)
    assert authoritative_root(str(main), "c1") == str(wt)
    assert authoritative_tasks_path(str(main), "c1") == (
        wt / "openspec" / "changes" / "c1" / "tasks.md"
    )


def test_a_worktree_on_another_branch_does_not_leak(tmp_path):
    """AC-6 的前提隔离：只有 `openspec/<name>` 分支的 worktree 才算数。"""
    main, _ = _repo_with_worktree(tmp_path, "c1")
    assert worktree_path_for_change(str(main), "c2") is None
    assert authoritative_root(str(main), "c2") == str(main)


def test_two_changes_resolve_to_their_own_worktrees(tmp_path):
    """AC-6：两个 change 各自在**不同** worktree 中执行 ⇒ 互不串。"""
    main = tmp_path / "main"
    main.mkdir()
    _git("init", "-q", ".", cwd=main)
    _git("commit", "-q", "--allow-empty", "-m", "init", cwd=main)
    wt1 = tmp_path / "wt1"
    wt2 = tmp_path / "wt2"
    _git("worktree", "add", "-q", "-b", "openspec/c1", str(wt1), cwd=main)
    _git("worktree", "add", "-q", "-b", "openspec/c2", str(wt2), cwd=main)
    assert authoritative_root(str(main), "c1") == str(wt1)
    assert authoritative_root(str(main), "c2") == str(wt2)


def test_the_probe_never_raises_on_a_broken_root(tmp_path):
    """探针永不抛（既有约定：探针降级而不是让视图空白）。"""
    missing = tmp_path / "not-a-repo"
    missing.mkdir()
    assert worktree_path_for_change(str(missing), "c1") is None
    assert authoritative_root(str(missing), "c1") == str(missing)


def test_an_empty_name_never_resolves(tmp_path):
    assert worktree_path_for_change(str(tmp_path), "") is None
