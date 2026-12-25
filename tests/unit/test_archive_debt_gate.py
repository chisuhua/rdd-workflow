"""P3 归档门的 review-debt 债务登记检查 —— 单元覆盖。

覆盖：
- ``scan_committed_delta``：只扫 **已提交** 的 delta（base..tip），内容读在 tip 上；
- ``find_persisted_receipt``：回执路径 + 「写在窗口内」的时效规则（单一真源）；
- ``run_debt_gate``：未登记 ⇒ 阻断；已登记 ⇒ 放行；无法界定 delta ⇒ 可见的跳过。
"""
from __future__ import annotations

import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


@pytest.fixture
def repo_with_debt(tmp_path: Path) -> dict:
    """A repo whose ``openspec/ch-x`` branch adds one unregistered TODO."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "T")
    (repo / "base.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")
    base = _git(repo, "rev-parse", "HEAD")

    _git(repo, "checkout", "-q", "-b", "openspec/ch-x")
    (repo / "mod.py").write_text("y = 2  # TODO: finish this\n", encoding="utf-8")
    _git(repo, "add", "mod.py")
    _git(repo, "commit", "-q", "-m", "impl")
    tip = _git(repo, "rev-parse", "HEAD")
    return {"repo": repo, "base": base, "tip": tip}


def test_scan_committed_delta_finds_marker(repo_with_debt: dict) -> None:
    from skills._lib.review_debt_checker import scan_committed_delta

    delta = scan_committed_delta(
        repo_with_debt["repo"], repo_with_debt["base"], repo_with_debt["tip"]
    )
    assert delta.scope_established is True
    assert delta.markers == [("mod.py", 1)]
    assert delta.files_scanned == 1


def test_scan_committed_delta_ignores_files_outside_delta(repo_with_debt: dict) -> None:
    """The base file predates the change ⇒ not this change's debt."""
    from skills._lib.review_debt_checker import scan_committed_delta

    (repo_with_debt["repo"] / "base.py").write_text(
        "x = 1  # TODO: ancient marker\n", encoding="utf-8"
    )
    delta = scan_committed_delta(
        repo_with_debt["repo"], repo_with_debt["base"], repo_with_debt["tip"]
    )
    assert [rel for rel, _ in delta.markers] == ["mod.py"]


def test_scan_committed_delta_unscoped_when_git_cannot_answer(repo_with_debt: dict) -> None:
    from skills._lib.review_debt_checker import scan_committed_delta

    delta = scan_committed_delta(
        repo_with_debt["repo"], "no-such-rev", repo_with_debt["tip"]
    )
    assert delta.scope_established is False
    assert delta.markers == []


def test_find_persisted_receipt_respects_window(repo_with_debt: dict) -> None:
    from skills._lib.review_debt_checker import find_persisted_receipt

    root = repo_with_debt["repo"]
    receipt = root / ".rddf" / "reviews" / "debt" / "ch-x.md"
    receipt.parent.mkdir(parents=True)
    receipt.write_text("# debt\n", encoding="utf-8")

    assert find_persisted_receipt(root, "ch-x", datetime(2020, 1, 1, tzinfo=timezone.utc))
    assert find_persisted_receipt(root, "ch-x", datetime.now(timezone.utc)) is None


def test_run_debt_gate_blocks_on_unregistered_debt(repo_with_debt: dict) -> None:
    from _lib.cli.archive_debt_gate_cmd import run_debt_gate

    rc = run_debt_gate(
        str(repo_with_debt["repo"]),
        str(repo_with_debt["repo"]),
        "ch-x",
        repo_with_debt["tip"],
        repo_with_debt["base"],
    )
    assert rc == 1


def test_run_debt_gate_allows_registered_debt(repo_with_debt: dict) -> None:
    from _lib.cli.archive_debt_gate_cmd import run_debt_gate

    root = repo_with_debt["repo"]
    receipt = root / ".rddf" / "reviews" / "debt" / "ch-x.md"
    receipt.parent.mkdir(parents=True)
    receipt.write_text("# debt\n", encoding="utf-8")

    rc = run_debt_gate(
        str(root), str(root), "ch-x",
        repo_with_debt["tip"], repo_with_debt["base"],
    )
    assert rc == 0


def test_run_debt_gate_skips_visibly_when_delta_unscoped(repo_with_debt: dict, capsys) -> None:
    from _lib.cli.archive_debt_gate_cmd import run_debt_gate

    rc = run_debt_gate(
        str(repo_with_debt["repo"]),
        str(repo_with_debt["repo"]),
        "ch-x",
        repo_with_debt["tip"],
        "no-such-base",
    )
    assert rc == 0
    assert "未执行" in capsys.readouterr().out


def test_cli_requires_five_args() -> None:
    from _lib.cli.archive_debt_gate_cmd import main

    assert main(["a", "b", "c"]) == 2
