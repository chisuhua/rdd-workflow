"""Tests for fix-review-debt-recorded-gate: Phase 2.5 pre-commit helper."""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest


@pytest.fixture
def fresh_project(tmp_path: Path) -> Path:
    """Create a project root with a TODO marker + no historic debt file."""
    (tmp_path / "main.go").write_text(
        "package main\n// TODO: refactor this part\nfunc main() {}\n"
    )
    (tmp_path / ".rddf").mkdir()
    (tmp_path / ".rddf" / "improvements").mkdir()
    return tmp_path


def test_is_skipped_path_outside_scan_root(tmp_path: Path) -> None:
    from skills._lib.review_debt_checker import _is_skipped

    outside = tmp_path / "elsewhere" / "x.py"
    assert _is_skipped(tmp_path / "root", outside) is True


def test_load_exemptions_unreadable_file_returns_empty(tmp_path: Path) -> None:
    from skills._lib.review_debt_checker import _load_exemptions

    (tmp_path / ".rddf").mkdir()
    (tmp_path / ".rddf" / "review-debt-exemptions.txt").write_bytes(b"\xff\xfe\x00")
    assert _load_exemptions(tmp_path) == []


def test_improvements_path_not_a_directory_returns_verdict(tmp_path: Path) -> None:
    from skills._lib.review_debt_checker import check_review_debt_recorded

    (tmp_path / ".rddf").mkdir()
    (tmp_path / ".rddf" / "improvements").write_text("not a dir\n")
    verdict = check_review_debt_recorded(
        project_root=str(tmp_path),
        change_name="add-foo",
        execute_finished_at=datetime.now(timezone.utc),
    )
    assert verdict.persisted is False
    assert "improvements" in verdict.reason


def test_go_project_todo_detected(fresh_project: Path) -> None:
    """Scenario A: .go file with TODO -> found_count > 0, persisted=False."""
    from skills._lib.review_debt_checker import check_review_debt_recorded
    verdict = check_review_debt_recorded(
        project_root=str(fresh_project),
        change_name="add-foo",
        execute_finished_at=datetime.now(timezone.utc),
    )
    assert verdict.found_count >= 1
    assert verdict.persisted is False
    assert "TODO" in verdict.reason


def test_rust_project_todo_detected(fresh_project: Path) -> None:
    """Scenario D: .rs file with TODO -> found_count > 0."""
    (fresh_project / "main.rs").write_text(
        "fn main() {}\n// TODO: handle error properly\n"
    )
    from skills._lib.review_debt_checker import check_review_debt_recorded
    verdict = check_review_debt_recorded(
        project_root=str(fresh_project),
        change_name="add-foo",
        execute_finished_at=datetime.now(timezone.utc),
    )
    assert verdict.found_count >= 1


def test_permission_error_not_swallowed(fresh_project: Path) -> None:
    """Scenario C: PermissionError on .rddf/improvements must NOT silent-pass."""
    import stat
    improvements = fresh_project / ".rddf" / "improvements"
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        pytest.skip("Running as root - chmod ineffective")
    try:
        improvements.chmod(stat.S_IWUSR | stat.S_IXUSR)  # remove read
    except OSError:
        pytest.skip("chmod unavailable")
    try:
        from skills._lib.review_debt_checker import check_review_debt_recorded
        verdict = check_review_debt_recorded(
            project_root=str(fresh_project),
            change_name="add-foo",
            execute_finished_at=datetime.now(timezone.utc),
        )
        # Should NOT silent-pass; either raises or returns non-OK verdict
        assert verdict.persisted is False or "permission" in verdict.reason.lower()
    finally:
        improvements.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)


def test_historic_debt_file_not_counted(fresh_project: Path) -> None:
    """Scenario E: old debt file (mtime before execute_finished_at) doesn't count."""
    debt = fresh_project / ".rddf" / "improvements" / "cleanup-old-debt.md"
    debt.write_text("# historic debt\n")
    old_time = time.time() - 86400
    os.utime(debt, (old_time, old_time))

    from skills._lib.review_debt_checker import check_review_debt_recorded
    finish_time = datetime.now(timezone.utc)
    verdict = check_review_debt_recorded(
        project_root=str(fresh_project),
        change_name="add-foo",
        execute_finished_at=finish_time,
    )
    assert verdict.persisted is False


def test_helper_uses_project_root_not_cwd(tmp_path: Path, monkeypatch) -> None:
    """Project root param must be honored even when cwd != project_root."""
    project = tmp_path / "myproject"
    project.mkdir()
    (project / "main.go").write_text("// TODO: stuff\n")
    (project / ".rddf" / "improvements").mkdir(parents=True)

    other = tmp_path / "other-subdir"
    other.mkdir()
    # monkeypatch.chdir restores the cwd afterwards, even if the assert fails.
    monkeypatch.chdir(other)
    from skills._lib.review_debt_checker import check_review_debt_recorded
    verdict = check_review_debt_recorded(
        project_root=str(project),
        change_name="add-foo",
        execute_finished_at=datetime.now(timezone.utc),
    )
    assert verdict.found_count >= 1, "must find TODO regardless of cwd"


# ---------------------------------------------------------------------------
# wire-review-debt-gate-phase25
# ---------------------------------------------------------------------------


def _mk_tree(tmp_path: Path) -> Path:
    (tmp_path / ".rddf" / "improvements").mkdir(parents=True)
    return tmp_path


def test_nested_source_is_scanned_and_undiffed_scan_says_so(tmp_path: Path) -> None:
    """The old top-level glob made this gate permanently green in a repo whose
    sources all live under `_lib/` and `skills/` — and it stayed silent."""
    from skills._lib.review_debt_checker import check_review_debt_recorded

    _mk_tree(tmp_path)
    (tmp_path / "_lib").mkdir()
    (tmp_path / "_lib" / "mod.py").write_text("x = 1  # TODO: nested marker\n")
    verdict = check_review_debt_recorded(
        str(tmp_path), "t-nested", datetime.now(timezone.utc)
    )
    assert verdict.found_count == 1, verdict.reason
    assert verdict.new_todos[0][0].startswith("_lib"), verdict.new_todos
    assert "未做 diff" in verdict.reason, "an undiffed scan must not pass silently"


def test_ticketed_marker_is_exempt(tmp_path: Path) -> None:
    """`TODO(RDDF-1)` is registered work, not leftover debt."""
    from skills._lib.review_debt_checker import check_review_debt_recorded

    _mk_tree(tmp_path)
    (tmp_path / "_lib").mkdir()
    (tmp_path / "_lib" / "mod.py").write_text(
        "a = 1  # TODO(RDDF-1): tracked work\nb = 2  # TODO: bare marker\n"
    )
    verdict = check_review_debt_recorded(
        str(tmp_path), "t-ticket", datetime.now(timezone.utc)
    )
    assert verdict.found_count == 1, verdict.new_todos
    assert verdict.new_todos[0][1] == 2, verdict.new_todos


def test_ticket_pattern_is_shared_with_doctor() -> None:
    """One grammar, two consumers: the P2.5 gate and rdd-doctor must agree."""
    from skills._lib.review_debt_checker import _TICKETED_PATTERN

    assert _TICKETED_PATTERN.search("TODO(RDDF-1): x")
    assert _TICKETED_PATTERN.search("FIXME(core-22): y")
    assert not _TICKETED_PATTERN.search("TODO(RDDF): missing number")
    assert not _TICKETED_PATTERN.search("TODO: bare")


def test_skip_dirs_are_never_scanned(tmp_path: Path) -> None:
    """Planning prose under .rddf/ is full of the word TODO; it is not debt."""
    from skills._lib.review_debt_checker import check_review_debt_recorded

    _mk_tree(tmp_path)
    (tmp_path / ".rddf" / "improvements" / "x.md").write_text("# TODO: not code\n")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "lib.js").write_text("// TODO: vendored\n")
    verdict = check_review_debt_recorded(
        str(tmp_path), "t-skip", datetime.now(timezone.utc)
    )
    assert verdict.found_count == 0, verdict.new_todos


def test_stale_debt_file_does_not_clear_the_gate(tmp_path: Path) -> None:
    """ADR-0014 Scenario E: only a debt file newer than execute_finished_at counts."""
    from skills._lib.review_debt_checker import check_review_debt_recorded

    _mk_tree(tmp_path)
    (tmp_path / "mod.py").write_text("x = 1  # TODO: still open\n")
    debt = tmp_path / ".rddf" / "improvements" / "cleanup-t-stale-debt.md"
    debt.write_text("# debt\n")
    old = time.time() - 3600
    os.utime(debt, (old, old))
    verdict = check_review_debt_recorded(
        str(tmp_path), "t-stale", datetime.now(timezone.utc)
    )
    assert verdict.persisted is False, verdict.reason


def test_scan_root_and_debt_root_are_independent(tmp_path: Path) -> None:
    """Worktree mode: code lives in the worktree, debt files in the state root."""
    from skills._lib.review_debt_checker import check_review_debt_recorded

    worktree = tmp_path / "wt"
    state_root = tmp_path / "main"
    (worktree / "_lib").mkdir(parents=True)
    (state_root / ".rddf" / "improvements").mkdir(parents=True)
    (worktree / "_lib" / "mod.py").write_text("x = 1  # TODO: in worktree\n")

    without_debt = check_review_debt_recorded(
        str(state_root), "t-roots", datetime.now(timezone.utc),
        scan_root=str(worktree), debt_root=str(state_root),
    )
    assert without_debt.found_count == 1, without_debt.new_todos
    assert without_debt.persisted is False

    debt = state_root / ".rddf" / "improvements" / "cleanup-t-roots-debt.md"
    debt.write_text("# debt\n")
    with_debt = check_review_debt_recorded(
        str(state_root), "t-roots", datetime(2020, 1, 1, tzinfo=timezone.utc),
        scan_root=str(worktree), debt_root=str(state_root),
    )
    assert with_debt.persisted is True, with_debt.reason


def test_diff_base_limits_the_scan_to_touched_files(tmp_path: Path) -> None:
    """With a base ref, only this change's files are charged — and untracked
    new files are included, which plain `git diff` would miss."""
    import subprocess

    from skills._lib.review_debt_checker import check_review_debt_recorded

    _mk_tree(tmp_path)
    # `other.py` is committed and left untouched: it must NOT be charged to this
    # change. `new_mod.py` is created afterwards and never added — plain
    # `git diff --name-only` would miss it entirely, which is why the checker
    # also runs `ls-files --others`.
    lib = tmp_path / "_lib"
    lib.mkdir()
    (lib / "other.py").write_text("y = 1  # TODO: someone else's\n")
    (tmp_path / ".gitignore").write_text("")
    subprocess.run(["git", "init", "-q", "."], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "base"],
        cwd=tmp_path, check=True,
    )
    mine = tmp_path / "skills"
    mine.mkdir()
    (mine / "new_mod.py").write_text("z = 1  # TODO: mine, untracked\n")

    verdict = check_review_debt_recorded(
        str(tmp_path), "t-diff", datetime.now(timezone.utc), diff_base="HEAD"
    )
    assert [p for p, _ in verdict.new_todos] == ["skills/new_mod.py"], verdict.new_todos
    assert "未做 diff" not in verdict.reason


def test_unusable_diff_base_falls_back_and_reports(tmp_path: Path) -> None:
    """A bad ref must not mean 'scan nothing' (that would be a silent pass)."""
    from skills._lib.review_debt_checker import check_review_debt_recorded

    _mk_tree(tmp_path)
    (tmp_path / "_lib").mkdir()
    (tmp_path / "_lib" / "mod.py").write_text("x = 1  # TODO: fallback\n")
    verdict = check_review_debt_recorded(
        str(tmp_path), "t-badref", datetime.now(timezone.utc),
        diff_base="refs/heads/definitely-not-here",
    )
    assert verdict.found_count == 1, verdict.reason
    assert "未做 diff" in verdict.reason

# ---------------------------------------------------------------------------
# debt-record-path-corpus-collision (ADR-0014 decision 6 / chosen b1)
# ---------------------------------------------------------------------------


def test_debt_candidates_is_single_source_with_three_paths(tmp_path: Path) -> None:
    """3 candidates (1 new + 2 legacy) come from debt_candidates only."""
    import inspect

    from skills._lib.review_debt_checker import (
        check_review_debt_recorded,
        debt_candidates,
        find_persisted_receipt,
    )

    cands = debt_candidates(tmp_path, "chg-x")
    assert [str(p.relative_to(tmp_path)) for p in cands] == [
        ".rddf/reviews/debt/chg-x.md",
        ".rddf/improvements/cleanup-chg-x-debt.md",
        ".rddf/improvements/chg-x-debt.md",
    ]
    # The receipt rule (paths + freshness) lives in ONE function; both the P2.5
    # gate and the P3 archive gate go through it.
    src = inspect.getsource(find_persisted_receipt)
    assert "debt_candidates(" in src
    assert "cleanup-" not in src, "paths must not be re-hardcoded outside debt_candidates"
    p25_src = inspect.getsource(check_review_debt_recorded)
    assert "find_persisted_receipt(" in p25_src, (
        "the P2.5 gate must not re-implement the receipt rule"
    )
    assert "cleanup-" not in p25_src, "paths must not be re-hardcoded outside debt_candidates"


def test_new_debt_path_counts_when_fresh(tmp_path: Path) -> None:
    """A receipt at .rddf/reviews/debt/<change>.md with fresh mtime clears the gate."""
    from skills._lib.review_debt_checker import check_review_debt_recorded

    _mk_tree(tmp_path)
    (tmp_path / "mod.py").write_text("x = 1  # TODO: open\n")
    receipt = tmp_path / ".rddf" / "reviews" / "debt" / "t-new.md"
    receipt.parent.mkdir(parents=True)
    receipt.write_text("# debt\n")

    verdict = check_review_debt_recorded(
        str(tmp_path), "t-new", datetime(2020, 1, 1, tzinfo=timezone.utc)
    )
    assert verdict.found_count == 1
    assert verdict.persisted is True, verdict.reason


def test_new_debt_path_must_be_newer_than_execute(tmp_path: Path) -> None:
    """Scenario E still applies to the new path."""
    from skills._lib.review_debt_checker import check_review_debt_recorded

    _mk_tree(tmp_path)
    (tmp_path / "mod.py").write_text("x = 1  # TODO: open\n")
    receipt = tmp_path / ".rddf" / "reviews" / "debt" / "t-stale.md"
    receipt.parent.mkdir(parents=True)
    receipt.write_text("# debt\n")
    old = time.time() - 3600
    os.utime(receipt, (old, old))

    verdict = check_review_debt_recorded(
        str(tmp_path), "t-stale", datetime.now(timezone.utc)
    )
    assert verdict.persisted is False, verdict.reason


@pytest.mark.parametrize(
    "relpath",
    [
        ".rddf/improvements/cleanup-t-legacy-debt.md",
        ".rddf/improvements/t-legacy-debt.md",
    ],
)
def test_legacy_debt_paths_are_dual_read(tmp_path: Path, relpath: str) -> None:
    """Both legacy forms stay valid forever (permanent dual-read)."""
    from skills._lib.review_debt_checker import check_review_debt_recorded

    _mk_tree(tmp_path)
    (tmp_path / "mod.py").write_text("x = 1  # TODO: open\n")
    debt = tmp_path / relpath
    debt.write_text("# debt\n")

    verdict = check_review_debt_recorded(
        str(tmp_path), "t-legacy", datetime(2020, 1, 1, tzinfo=timezone.utc)
    )
    assert verdict.persisted is True, verdict.reason
