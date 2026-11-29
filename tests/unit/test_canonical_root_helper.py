"""派生器自身的单测：主仓 / linked worktree / submodule / 非 git 四态。

派生器是**测试侧的独立实现**（不得 import 被测实现），所以它本身也要被测。
期望值由**构造出来的临时仓**给出（不依赖本仓自身的拓扑 —— 否则在 linked worktree 内自证）。
"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _canonical_root import canonical_root  # noqa: E402


def _git(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=str(cwd) if cwd else None, capture_output=True, text=True
    )


def _init_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    _git("init", "-q", str(path))
    _git("config", "user.email", "test@example.invalid", cwd=path)
    _git("config", "user.name", "test", cwd=path)
    (path / "file.txt").write_text("x", encoding="utf-8")
    _git("add", ".", cwd=path)
    _git("commit", "-q", "-m", "init", cwd=path)
    return path


def test_canonical_root_of_plain_repo_is_itself(tmp_path):
    repo = _init_repo(tmp_path / "repo")
    assert canonical_root(repo) == repo.resolve()


def test_canonical_root_in_linked_worktree_is_main_root(tmp_path):
    repo = _init_repo(tmp_path / "repo")
    wt = tmp_path / "wt"
    proc = _git("-C", str(repo), "worktree", "add", "--detach", str(wt), "HEAD")
    if proc.returncode != 0:
        pytest.skip(f"git worktree add 不可用: {proc.stderr[:200]}")
    try:
        assert canonical_root(wt) == repo.resolve()
    finally:
        _git("-C", str(repo), "worktree", "remove", "--force", str(wt))
        _git("-C", str(repo), "worktree", "prune")


def test_canonical_root_outside_git_is_start_dir(tmp_path):
    outside = tmp_path / "not-a-repo"
    outside.mkdir()
    assert canonical_root(outside) == outside.resolve()


def test_canonical_root_in_submodule_is_its_own_root(tmp_path):
    sub = _init_repo(tmp_path / "sub")
    parent = _init_repo(tmp_path / "parent")
    proc = _git(
        "-c", "protocol.file.allow=always", "submodule", "add", "--quiet",
        str(sub), str(parent / "vendor" / "sub"), cwd=parent,
    )
    if proc.returncode != 0:
        pytest.skip(f"submodule add 不可用: {proc.stderr[:200]}")
    nested = parent / "vendor" / "sub"
    assert canonical_root(nested) == nested.resolve()
