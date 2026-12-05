"""`rddf status` counts tasks from the **authoritative** tasks.md.

Defect under test: the counter used to be read from the **main repo**
copy. In worktree mode that copy is the stale P1 carry (0/N) for the whole
P2→P3 window, so the view showed ``Tasks: 0/12`` for a change whose
implementation had 11/12 boxes checked in the worktree — while the
``Status:`` next to it was already derived from the worktree. One command,
two roots.

判据来源：读侧口径 = worktree → 主仓 fallback（`_lib/worktree_paths.py`），
与 verifier 队列（`_lib/verifier/discovery.py`）、状态派生
（`_lib/change_status.py`）、P2.5 实现态（`_lib/builder_handoff.py`）同源。
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from _lib.cli.status_cmd import cmd_status, cmd_status_detail


def _git(*args: str, cwd: Path) -> None:
    subprocess.run(
        ["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", *args],
        check=True,
        capture_output=True,
    )


def _repo_with_worktree(tmp_path: Path, name: str) -> tuple[Path, Path]:
    """A main repo plus a worktree on branch ``openspec/<name>``."""
    main = tmp_path / "main"
    main.mkdir()
    _git("init", "-q", ".", cwd=main)
    _git("commit", "-q", "--allow-empty", "-m", "init", cwd=main)
    wt = tmp_path / "wt"
    _git("worktree", "add", "-q", "-b", f"openspec/{name}", str(wt), cwd=main)
    return main, wt


def _write_tasks(root: Path, name: str, body: str) -> None:
    change = root / "openspec" / "changes" / name
    change.mkdir(parents=True, exist_ok=True)
    (change / "tasks.md").write_text(body, encoding="utf-8")


def test_mode_b_counts_the_worktree_copy_not_the_stale_main_repo_copy(tmp_path, capsys):
    """The worktree copy is the one that was implemented and checked."""
    main, wt = _repo_with_worktree(tmp_path, "c1")
    _write_tasks(main, "c1", "- [ ] a\n- [ ] b\n- [ ] c\n")   # stale P1 carry
    _write_tasks(wt, "c1", "- [x] a\n- [x] b\n- [ ] c\n")      # implemented

    assert cmd_status_detail("c1", str(main)) == 0
    out = capsys.readouterr().out
    assert "Tasks: 2/3" in out, out
    assert "Tasks: 0/3" not in out, out


def test_mode_a_counts_the_worktree_copy_too(tmp_path, capsys, monkeypatch):
    """The overview table shares the same counter as the detail view."""
    main, wt = _repo_with_worktree(tmp_path, "c1")
    _write_tasks(main, "c1", "- [ ] a\n- [ ] b\n")
    _write_tasks(wt, "c1", "- [x] a\n- [x] b\n")
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(main))

    assert cmd_status([]) == 0
    out = capsys.readouterr().out
    assert "2/2" in out, out
    assert "0/2" not in out, out


def test_without_a_worktree_the_project_root_copy_is_used(tmp_path, capsys):
    """Lightweight mode (no worktree) keeps the previous behaviour."""
    root = tmp_path / "lightweight"
    root.mkdir()
    _write_tasks(root, "c1", "- [x] a\n- [ ] b\n")

    assert cmd_status_detail("c1", str(root)) == 0
    out = capsys.readouterr().out
    assert "Tasks: 1/2" in out, out


def test_a_change_without_tasks_shows_a_dash(tmp_path, capsys):
    """A skeleton change (no tasks.md yet) must not look like 0/0."""
    root = tmp_path / "skeleton"
    (root / "openspec" / "changes" / "c1").mkdir(parents=True)

    assert cmd_status_detail("c1", str(root)) == 0
    out = capsys.readouterr().out
    assert "Tasks: -" in out, out


def test_mode_b_finds_a_change_that_only_exists_in_its_worktree(tmp_path, capsys):
    """主仓副本被删（只剩 worktree）⇒ 该 change 仍是开着的，不能报「not found」。"""
    main, wt = _repo_with_worktree(tmp_path, "c1")
    _write_tasks(wt, "c1", "- [x] a\n- [x] b\n- [ ] c\n")

    assert cmd_status_detail("c1", str(main)) == 0
    out = capsys.readouterr().out
    assert "Change: c1" in out, out
    assert "Tasks: 2/3" in out, out


def test_mode_a_lists_a_change_that_only_exists_in_its_worktree(tmp_path, capsys, monkeypatch):
    main, wt = _repo_with_worktree(tmp_path, "c1")
    _write_tasks(wt, "c1", "- [x] a\n- [x] b\n")
    (wt / ".rddf" / "plans").mkdir(parents=True)
    (wt / ".rddf" / "plans" / "c1.md").write_text("# plan\n", encoding="utf-8")
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(main))

    assert cmd_status([]) == 0
    out = capsys.readouterr().out
    row = next(line for line in out.splitlines() if line.startswith("c1"))
    assert row.split() == ["c1", "🔧", "in_worktree", "2/2", "y", "-"], row


def test_mode_b_resolves_the_plan_from_the_worktree(tmp_path, capsys):
    """plan 在 P2 被 carry 进 worktree ⇒ 只存在于 worktree 时也要显示出来。"""
    main, wt = _repo_with_worktree(tmp_path, "c1")
    _write_tasks(wt, "c1", "- [x] a\n")
    (wt / ".rddf" / "plans").mkdir(parents=True)
    (wt / ".rddf" / "plans" / "c1.md").write_text("# plan\n", encoding="utf-8")

    assert cmd_status_detail("c1", str(main)) == 0
    out = capsys.readouterr().out
    assert "Plan: no plan" not in out, out
    assert "c1.md" in out, out


def test_mode_b_finds_a_legacy_archive_dir_without_a_date_prefix(tmp_path, capsys):
    """历史归档目录可能没有日期前缀（本仓实测存在）⇒ 仍应显示 archived。"""
    root = tmp_path / "legacy"
    archived = root / "openspec" / "changes" / "archive" / "c1"
    archived.mkdir(parents=True)
    (archived / "tasks.md").write_text("- [x] a\n", encoding="utf-8")

    assert cmd_status_detail("c1", str(root)) == 0
    out = capsys.readouterr().out
    assert "archived" in out, out
