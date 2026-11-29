"""AC6：全局安装布局下，bash helper 的解析结果与源码布局一致。

`install.sh:161-162` 只把 `skills/_lib/orchestrator_entry.sh` 装到 `~/.agents/skills/_lib/`
⇒ 全局安装面用的是**副本**，不是 `_lib/` 那份（design D-2）。

本用例把副本放到临时的「全局安装」布局里，并在**用户项目本身是 linked worktree** 的情形下断言：
解析结果 = 用户主仓根（= 用户项目的 canonical root），不是 worktree 根（design D-11）。
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
INSTALLED_COPY = REPO / "skills" / "_lib" / "orchestrator_entry.sh"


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


@pytest.mark.skipif(shutil.which("git") is None, reason="git 不可用")
def test_installed_helper_layout_resolves_canonical_root_in_worktree(tmp_path):
    agents_dir = tmp_path / "agents"
    installed = agents_dir / "skills" / "_lib"
    installed.mkdir(parents=True)
    shutil.copy2(INSTALLED_COPY, installed / "orchestrator_entry.sh")

    user_repo = _init_repo(tmp_path / "user-project")
    user_wt = tmp_path / "user-wt"
    proc = _git("-C", str(user_repo), "worktree", "add", "--detach", str(user_wt), "HEAD")
    if proc.returncode != 0:
        pytest.skip(f"git worktree add 不可用: {proc.stderr[:200]}")
    try:
        bash = subprocess.run(
            [
                "bash",
                "-c",
                f'unset RDDF_PROJECT_ROOT; cd "{user_wt}"; '
                f'source "{installed}/orchestrator_entry.sh"; _resolve_project_root',
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert bash.returncode == 0, bash.stderr
        assert Path(bash.stdout.strip()).resolve() == user_repo.resolve()
    finally:
        _git("-C", str(user_repo), "worktree", "remove", "--force", str(user_wt))
        _git("-C", str(user_repo), "worktree", "prune")
