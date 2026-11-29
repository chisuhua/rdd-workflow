"""AC1 守卫：linked worktree 内，三个 resolver 都必须返回 canonical root（主仓根）。

被测代码 = 本 worktree 内的副本（`Path(__file__).parents[2]`），期望值 = canonical root（主仓根）。
teardown 双清理（remove --force + prune）—— 残留的 `<main>/.git/worktrees/<name>`
会影响 `git worktree list --porcelain` 驱动的 wt_path_for_branch（design D-10）。
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _canonical_root import canonical_root  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
MAIN_ROOT = canonical_root(REPO)
HELPER = REPO / "_lib" / "orchestrator_entry.sh"


@pytest.fixture(autouse=True)
def _isolate_rddf_env(monkeypatch):
    """清掉 `RDDF_PROJECT_ROOT` —— skill 层 wrapper 优先吃 env var，
    而 cli_main.main() 的 `os.environ.setdefault` 会把 env 泄漏给后续测试
    （与 test_resolve_project_root_contract_python.py 的同款隔离）。
    """
    monkeypatch.delenv("RDDF_PROJECT_ROOT", raising=False)


@pytest.fixture(scope="session")
def linked_worktree(tmp_path_factory):
    if shutil.which("git") is None:
        pytest.skip("git 不可用（design D-9：skip-not-fail）")
    wt = tmp_path_factory.mktemp("wt") / "linked"
    proc = subprocess.run(
        ["git", "-C", str(MAIN_ROOT), "worktree", "add", "--detach", str(wt), "HEAD"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        pytest.skip(f"git worktree add 不可用: {proc.stderr[:200]}")
    try:
        yield wt
    finally:
        subprocess.run(
            ["git", "-C", str(MAIN_ROOT), "worktree", "remove", "--force", str(wt)],
            capture_output=True,
            text=True,
        )
        subprocess.run(
            ["git", "-C", str(MAIN_ROOT), "worktree", "prune"], capture_output=True, text=True
        )


def _bash_helper_root(cwd: Path) -> str:
    proc = subprocess.run(
        [
            "bash",
            "-c",
            f'unset RDDF_PROJECT_ROOT; cd "{cwd}"; source "{HELPER}"; _resolve_project_root',
        ],
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def test_bash_helper_returns_main_root_in_linked_worktree(linked_worktree):
    assert Path(_bash_helper_root(linked_worktree)).resolve() == MAIN_ROOT


def test_python_cli_returns_main_root_in_linked_worktree(linked_worktree):
    from _lib.cli.__main__ import resolve_project_root

    assert Path(resolve_project_root(str(linked_worktree))).resolve() == MAIN_ROOT


def test_python_wrapper_returns_main_root_in_linked_worktree(linked_worktree):
    from skills._lib._python_resolve_project_root import resolve_project_root

    assert Path(resolve_project_root(str(linked_worktree))).resolve() == MAIN_ROOT


def test_env_override_still_wins_in_linked_worktree(linked_worktree, monkeypatch):
    """override 优先：bash helper 与 skill wrapper 都吃 `RDDF_PROJECT_ROOT`。"""
    from skills._lib._python_resolve_project_root import resolve_project_root

    monkeypatch.setenv("RDDF_PROJECT_ROOT", "/explicit/override")
    assert resolve_project_root(str(linked_worktree)) == "/explicit/override"
    proc = subprocess.run(
        [
            "bash",
            "-c",
            f'export RDDF_PROJECT_ROOT=/explicit/override; cd "{linked_worktree}"; '
            f'source "{HELPER}"; _resolve_project_root',
        ],
        capture_output=True,
        text=True,
    )
    assert proc.stdout.strip() == "/explicit/override"


def test_python_cli_layer_exception_ignores_env_override(linked_worktree, monkeypatch):
    """契约里记明的层例外：python CLI 层**不**默认吃 `RDDF_PROJECT_ROOT`（design D-5 的邻近条款）。

    断言的是「例外仍在」——若哪天 CLI 层开始吃 override，这条会红并提醒同步契约。
    """
    from _lib.cli.__main__ import resolve_project_root

    monkeypatch.setenv("RDDF_PROJECT_ROOT", "/explicit/override")
    assert Path(resolve_project_root(str(linked_worktree))).resolve() == MAIN_ROOT
