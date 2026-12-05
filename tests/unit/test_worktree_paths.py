"""`_lib/worktree_paths.py` — 权威副本 resolver 的单测。

判据来源：improvement `fix-worktree-task-authority-readside` 的 AC-5（fallback）、
AC-6（并行隔离）、AC-7（fallback 顺序 = worktree → 主仓）。
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _lib.worktree_paths import (  # noqa: E402
    archived_change_names,
    authoritative_root,
    authoritative_tasks_path,
    change_dir_exists,
    list_change_names,
    openspec_worktree_roots,
    resolve_artifact_path,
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


# ---------------------------------------------------------------------------
# 枚举：worktree 侧存在的 change 也是「开着的 change」
# ---------------------------------------------------------------------------


def _change_dir(root: Path, name: str) -> Path:
    d = root / "openspec" / "changes" / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def test_worktree_roots_map_only_openspec_branches(tmp_path):
    """非 openspec 分支的 worktree 不属于任何 change ⇒ 不得进映射。"""
    main = tmp_path / "main"
    main.mkdir()
    _git("init", "-q", ".", cwd=main)
    _git("commit", "-q", "--allow-empty", "-m", "init", cwd=main)
    _git("worktree", "add", "-q", "-b", "openspec/c1", str(tmp_path / "wt"), cwd=main)
    _git("worktree", "add", "-q", "-b", "feature/x", str(tmp_path / "wt2"), cwd=main)

    roots = openspec_worktree_roots(main)
    assert roots == {"c1": str(tmp_path / "wt")}


def test_change_dir_exists_sees_both_roots(tmp_path):
    main, wt = _repo_with_worktree(tmp_path, "c1")
    _change_dir(main, "c1")
    assert change_dir_exists(str(main), "c1") is True

    shutil.rmtree(main / "openspec" / "changes" / "c1")
    assert change_dir_exists(str(main), "c1") is False

    _change_dir(wt, "c1")
    assert change_dir_exists(str(main), "c1") is True

    assert change_dir_exists(str(main), "other") is False


def test_list_change_names_is_the_union_of_both_roots(tmp_path):
    main, wt = _repo_with_worktree(tmp_path, "c1")
    _change_dir(main, "main-only")
    _change_dir(main, "c1")
    _change_dir(wt, "c1")

    assert list_change_names(str(main)) == ["c1", "main-only"]

    # 主仓那份 P1 carry 副本被删（只剩 worktree 的实施副本）⇒ 该 change 仍算「开着」
    shutil.rmtree(main / "openspec" / "changes" / "c1")
    assert list_change_names(str(main)) == ["c1", "main-only"]


def test_an_archived_change_is_not_resurrected_by_a_stale_worktree(tmp_path):
    """归档后残留的 worktree 不得让已归档的 change 重新变成「开着的」。"""
    main, wt = _repo_with_worktree(tmp_path, "c1")
    _change_dir(wt, "c1")
    archive = main / "openspec" / "changes" / "archive" / "2026-12-05-c1"
    archive.mkdir(parents=True)

    assert archived_change_names(str(main)) == {"c1"}
    assert list_change_names(str(main)) == []


def test_archived_change_names_strips_the_date_prefix(tmp_path):
    main = tmp_path / "main"
    for name in ("2026-12-05-alpha", "2026-01-02-beta", "no-date"):
        (main / "openspec" / "changes" / "archive" / name).mkdir(parents=True)
    assert archived_change_names(str(main)) == {"alpha", "beta", "no-date"}


def test_an_archived_change_is_not_active_even_with_a_worktree(tmp_path):
    """归档后残留的 worktree 不得让 change_dir_exists 说它「开着」。"""
    main, wt = _repo_with_worktree(tmp_path, "c1")
    _change_dir(wt, "c1")
    (main / "openspec" / "changes" / "archive" / "2026-12-05-c1").mkdir(parents=True)
    assert change_dir_exists(str(main), "c1") is False


def test_resolve_artifact_path_prefers_the_worktree(tmp_path):
    main, wt = _repo_with_worktree(tmp_path, "c1")
    (main / ".rddf" / "plans").mkdir(parents=True)
    (wt / ".rddf" / "plans").mkdir(parents=True)
    (main / ".rddf" / "plans" / "c1.md").write_text("main", encoding="utf-8")
    (wt / ".rddf" / "plans" / "c1.md").write_text("worktree", encoding="utf-8")

    path = resolve_artifact_path(str(main), "c1", ".rddf/plans/c1.md")
    assert path == wt / ".rddf" / "plans" / "c1.md"
    assert path.read_text(encoding="utf-8") == "worktree"


def test_resolve_artifact_path_falls_back_when_the_worktree_copy_is_absent(tmp_path):
    """worktree 里没有该文件（如 plan 被删）⇒ 回落到主仓的副本，而不是报缺失。"""
    main, _ = _repo_with_worktree(tmp_path, "c1")
    (main / ".rddf" / "plans").mkdir(parents=True)
    (main / ".rddf" / "plans" / "c1.md").write_text("main", encoding="utf-8")

    path = resolve_artifact_path(str(main), "c1", ".rddf/plans/c1.md")
    assert path == main / ".rddf" / "plans" / "c1.md"


def test_resolve_artifact_path_returns_the_primary_path_when_neither_exists(tmp_path):
    main, wt = _repo_with_worktree(tmp_path, "c1")
    path = resolve_artifact_path(str(main), "c1", "openspec/changes/c1/proposal.md")
    assert path == wt / "openspec" / "changes" / "c1" / "proposal.md"
    assert not path.exists()
