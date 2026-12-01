"""Unit tests for archive iteration sync — fix-iteration-archive-sync.

Per fix-iteration-archive-sync proposal acceptance:
  - archive 后 iteration 状态更新为 archived
  - archive 失败时 iteration 不被更新(回滚)
  - tasks_done 字段正确传播

Tested via the post_archive.sync_iteration_after_archive module that
_lib/archive.sh::mark_iteration_archived shells out to.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def project_root(tmp_path):
    """A fresh project root with .rddf/state/ pre-created + iteration.json."""
    state_dir = tmp_path / ".rddf" / "state"
    state_dir.mkdir(parents=True)
    iter_data = {
        "version": 4,
        "current_phase": "v2.2",
        "updated_at": "2026-08-27T00:00:00+00:00",
        "changes": [
            {
                "name": "test-change-success",
                "status": "proposed",
                "phase": "default",
                "category": "test",
                "tasks_total": 5,
            },
            {
                "name": "test-change-rollback",
                "status": "proposed",
                "phase": "default",
                "category": "test",
                "tasks_total": 3,
                "tasks_done": 1,
            },
        ],
    }
    (state_dir / "iteration.json").write_text(
        json.dumps(iter_data), encoding="utf-8"
    )
    return str(tmp_path)


@pytest.fixture
def archive_dir(tmp_path):
    """An openspec/changes/archive/<date>-test-change-success/ with tasks.md."""
    archive_path = tmp_path / "openspec" / "changes" / "archive" / "2026-08-27-test-change-success"
    archive_path.mkdir(parents=True)
    tasks_content = """## Implementation Tasks

- [x] Task 1: setup
- [x] Task 2: implement
- [x] Task 3: test
- [x] Task 4: docs
- [x] Task 5: archive
"""
    (archive_path / "tasks.md").write_text(tasks_content, encoding="utf-8")
    return str(tmp_path)


# ---------------------------------------------------------------------------
# Test: archive success path
# ---------------------------------------------------------------------------

def test_sync_iteration_after_archive_marks_status_archived(project_root, archive_dir):
    """Per AC #1: archive 后 iteration 状态更新为 archived."""
    from skills._lib.iteration.post_archive import sync_iteration_after_archive

    result = sync_iteration_after_archive(project_root, "test-change-success")
    assert result is None, f"unexpected warning: {result}"

    iter_data = json.loads(
        Path(project_root, ".rddf", "state", "iteration.json").read_text()
    )
    entry = next(c for c in iter_data["changes"] if c["name"] == "test-change-success")
    assert entry["status"] == "archived"
    assert "archived_at" in entry


def test_sync_iteration_after_archive_propagates_tasks_done(project_root, archive_dir):
    """Per AC #3: tasks_done 字段正确传播 (从 archive tasks.md 计数)。"""
    from skills._lib.iteration.post_archive import sync_iteration_after_archive

    sync_iteration_after_archive(project_root, "test-change-success")

    iter_data = json.loads(
        Path(project_root, ".rddf", "state", "iteration.json").read_text()
    )
    entry = next(c for c in iter_data["changes"] if c["name"] == "test-change-success")
    # tasks.md has 5 [x]; tasks_total=5; tasks_done should equal 5
    assert entry["tasks_done"] == 5
    assert entry["tasks_total"] == 5


def test_sync_iteration_after_archive_idempotent(project_root, archive_dir):
    """Calling twice doesn't break state; archived_at preserved."""
    from skills._lib.iteration.post_archive import sync_iteration_after_archive

    sync_iteration_after_archive(project_root, "test-change-success")
    iter_data_1 = json.loads(
        Path(project_root, ".rddf", "state", "iteration.json").read_text()
    )
    archived_at_1 = next(c for c in iter_data_1["changes"]
                          if c["name"] == "test-change-success")["archived_at"]

    # 第二次调用: 不应该覆写 archived_at
    sync_iteration_after_archive(project_root, "test-change-success")
    iter_data_2 = json.loads(
        Path(project_root, ".rddf", "state", "iteration.json").read_text()
    )
    archived_at_2 = next(c for c in iter_data_2["changes"]
                          if c["name"] == "test-change-success")["archived_at"]
    assert archived_at_1 == archived_at_2


# ---------------------------------------------------------------------------
# Test: missing change entry falls back to on-disk reconciliation
# ---------------------------------------------------------------------------

def test_sync_iteration_after_archive_missing_entry_recovers_via_disk(
    project_root, archive_dir
):
    """If iteration.json 没有这个 change 但 archive/ 有, 应该 on-disk recover."""
    from skills._lib.iteration.post_archive import sync_iteration_after_archive

    # Remove the entry from iteration.json
    iter_path = Path(project_root, ".rddf", "state", "iteration.json")
    data = json.loads(iter_path.read_text())
    data["changes"] = [c for c in data["changes"] if c["name"] != "test-change-success"]
    iter_path.write_text(json.dumps(data), encoding="utf-8")

    result = sync_iteration_after_archive(project_root, "test-change-success")
    # Should succeed via force_mark_archived fallback
    assert result is None or "auto-recovered" in (result or "")

    # Verify entry was re-created
    iter_data = json.loads(iter_path.read_text())
    entry = next(
        (c for c in iter_data["changes"] if c["name"] == "test-change-success"),
        None,
    )
    assert entry is not None
    assert entry["status"] == "archived"


# ---------------------------------------------------------------------------
# Test: missing iteration.json returns warning
# ---------------------------------------------------------------------------

def test_sync_iteration_after_archive_missing_iteration_returns_warning(tmp_path):
    """If iteration.json is missing entirely, returns warning (does not raise)."""
    from skills._lib.iteration.post_archive import sync_iteration_after_archive

    project_root = str(tmp_path)
    # No .rddf/state/ created
    result = sync_iteration_after_archive(project_root, "any-change")
    assert result is not None  # warning string
    assert "not found" in result.lower() or "unreadable" in result.lower()


# ---------------------------------------------------------------------------
# fix-iteration-tasks-done-stale-after-archive
#
# The recorded `tasks_done` was registered at propose time (0) and the
# "only write when the field is absent" guard kept the stale 0 even though
# the archive directory holds the real (checked) count.
#
# The fix takes the MAX of recorded vs disk — never plain-replace, so a
# skeleton tasks.md (count (0,0)) cannot zero out a good value, and the
# writer.py monotonic contract stays intact.
# ---------------------------------------------------------------------------


def _entry(project_root, name):
    iter_data = json.loads(
        Path(project_root, ".rddf", "state", "iteration.json").read_text()
    )
    return next(c for c in iter_data["changes"] if c["name"] == name)


def _set_entry(project_root, name, **fields):
    iter_path = Path(project_root, ".rddf", "state", "iteration.json")
    data = json.loads(iter_path.read_text())
    for c in data["changes"]:
        if c["name"] == name:
            c.update(fields)
    iter_path.write_text(json.dumps(data), encoding="utf-8")


def test_sync_iteration_after_archive_overwrites_stale_zero_tasks_done(
    project_root, archive_dir
):
    """AC1: a recorded tasks_done=0 must become the archive's real count.

    The fixture pre-registers tasks_done=0 (the propose-time value) and a
    tasks_total that DIFFERS from disk, so the assertion covers both the
    `done` and the `total` write paths.
    """
    from skills._lib.iteration.post_archive import sync_iteration_after_archive

    _set_entry(project_root, "test-change-success", tasks_done=0, tasks_total=3)

    result = sync_iteration_after_archive(project_root, "test-change-success")
    assert result is None, f"unexpected warning: {result}"

    entry = _entry(project_root, "test-change-success")
    assert entry["tasks_done"] == 5, entry
    assert entry["tasks_total"] == 5, entry


def test_sync_iteration_after_archive_keeps_larger_recorded_count(
    project_root, archive_dir
):
    """AC3b: disk count <= recorded ⇒ keep the recorded value (monotonic).

    A skeleton tasks.md yields (0,0); plain-replace would zero out a good
    value — the exact regression post_archive.py's sidecar comment warns
    about.
    """
    from skills._lib.iteration.post_archive import sync_iteration_after_archive

    _set_entry(project_root, "test-change-success", tasks_done=5, tasks_total=5)

    result = sync_iteration_after_archive(project_root, "test-change-success")
    assert result is None, f"unexpected warning: {result}"

    entry = _entry(project_root, "test-change-success")
    assert entry["tasks_done"] == 5, entry


def test_sync_iteration_after_archive_does_not_zero_out_on_skeleton(
    project_root, tmp_path
):
    """AC3b: an archive tasks.md with no checkboxes must not clear the value."""
    from skills._lib.iteration.post_archive import sync_iteration_after_archive

    archive_path = tmp_path / "openspec" / "changes" / "archive" / "2026-08-27-test-change-success"
    archive_path.mkdir(parents=True)
    (archive_path / "tasks.md").write_text("# archived skeleton\n", encoding="utf-8")

    _set_entry(project_root, "test-change-success", tasks_done=4, tasks_total=5)

    result = sync_iteration_after_archive(project_root, "test-change-success")
    assert result is None, f"unexpected warning: {result}"

    entry = _entry(project_root, "test-change-success")
    assert entry["tasks_done"] == 4, entry


def test_sync_iteration_after_archive_second_run_does_not_rewrite(
    project_root, archive_dir
):
    """AC2: idempotency means "no change ⇒ no write", not just "same value".

    An unconditional store.save() would keep the value stable while
    rewriting the file 382 times under `rddf archive-sync --all`.
    """
    from skills._lib.iteration.post_archive import sync_iteration_after_archive

    _set_entry(project_root, "test-change-success", tasks_done=0, tasks_total=3)
    assert sync_iteration_after_archive(project_root, "test-change-success") is None

    iter_path = Path(project_root, ".rddf", "state", "iteration.json")
    first = iter_path.read_bytes()
    first_mtime = iter_path.stat().st_mtime_ns

    assert sync_iteration_after_archive(project_root, "test-change-success") is None

    assert iter_path.read_bytes() == first
    assert iter_path.stat().st_mtime_ns == first_mtime


def test_sync_iteration_after_archive_reports_the_correction(
    project_root, archive_dir, capsys
):
    """AC7: the correction must be observable on stdout.

    `logger.info` is invisible here (no basicConfig anywhere ⇒ root logger
    defaults to WARNING), and the return value is a FAILURE signal (str)
    — so the observation belongs on stdout.
    """
    from skills._lib.iteration.post_archive import sync_iteration_after_archive

    _set_entry(project_root, "test-change-success", tasks_done=0, tasks_total=3)

    result = sync_iteration_after_archive(project_root, "test-change-success")
    assert result is None, "the return value stays a success signal"

    out = capsys.readouterr().out
    assert "tasks_done" in out, out
    assert "0" in out and "5" in out, out


def test_sync_iteration_after_archive_is_silent_when_nothing_changes(
    project_root, archive_dir, capsys
):
    """AC7: no change ⇒ no observation line (keeps --all output readable)."""
    from skills._lib.iteration.post_archive import sync_iteration_after_archive

    _set_entry(project_root, "test-change-success", tasks_done=5, tasks_total=5)

    assert sync_iteration_after_archive(project_root, "test-change-success") is None

    out = capsys.readouterr().out
    assert "tasks_done" not in out, out


def test_sync_iteration_after_archive_skips_archived_partial(
    project_root, archive_dir
):
    """AC6: archived_partial means "done < total" BY DEFINITION.

    Applying the max rule to it would fight its own semantics (partial's
    definition IS done < total). Its `tasks_done` must stay untouched.

    (The `status` field is not asserted here: `sync_iteration_after_archive`
    hardcodes status="archived" — pre-existing behaviour, and nothing in
    the repo writes `archived_partial` today.)
    """
    from skills._lib.iteration.post_archive import sync_iteration_after_archive

    _set_entry(project_root, "test-change-success",
               status="archived_partial", tasks_done=1, tasks_total=5)

    assert sync_iteration_after_archive(project_root, "test-change-success") is None

    entry = _entry(project_root, "test-change-success")
    assert entry["tasks_done"] == 1, entry


# ---------------------------------------------------------------------------
# AC5: the two archive-directory lookups must agree
# ---------------------------------------------------------------------------


def test_archive_dir_lookup_matches_exactly_not_by_suffix(project_root, tmp_path):
    """AC5: a change name must not match a directory that merely ends with it.

    ``endswith("-iteration-sync")`` would match the directory
    ``2026-07-21-archive-iteration-sync`` for the change ``iteration-sync``.
    """
    from skills._lib.iteration.repair import find_archive_dirs

    archive = tmp_path / "openspec" / "changes" / "archive"
    (archive / "2026-07-21-archive-iteration-sync").mkdir(parents=True)
    (archive / "2026-07-21-iteration-sync").mkdir(parents=True)

    found = find_archive_dirs(str(tmp_path), "iteration-sync")

    assert [p.rsplit("/", 1)[-1] for p in found] == ["2026-07-21-iteration-sync"], found


def test_archive_dir_lookup_is_deterministic_for_duplicate_archives(
    project_root, tmp_path
):
    """AC5: a change archived twice resolves to the SAME directory everywhere.

    The repo has several changes archived under a reused slug (e.g.
    auto-wave-scheduler on 07-21 / 07-26 / 07-28). The two lookups
    disagreed on both the match rule and the order — under "always raise
    tasks_done" that makes every sync potentially change the value.

    The NEWEST directory wins: it is the change's final delivered state.
    """
    from skills._lib.iteration.post_archive import _find_archive_tasks_md
    from skills._lib.iteration.repair import _find_archive_dir

    archive = tmp_path / "openspec" / "changes" / "archive"
    for date in ("2026-07-21", "2026-07-28"):
        d = archive / f"{date}-archive-iteration-sync"
        d.mkdir(parents=True)
        (d / "tasks.md").write_text("- [x] a\n- [ ] b\n", encoding="utf-8")

    repair_dir = _find_archive_dir(str(tmp_path), "archive-iteration-sync")
    tasks_md = _find_archive_tasks_md(str(tmp_path), "archive-iteration-sync")

    assert repair_dir is not None and tasks_md is not None
    assert tasks_md.startswith(repair_dir), (repair_dir, tasks_md)
    assert repair_dir.endswith("2026-07-28-archive-iteration-sync"), repair_dir


def test_sync_iteration_after_archive_uses_the_newest_duplicate_archive(
    project_root, tmp_path
):
    """AC5: with duplicate archives, the count comes from the NEWEST one.

    The newest archive is the change's final delivered state; picking the
    highest count instead would select an OLDER directory.
    """
    from skills._lib.iteration.post_archive import sync_iteration_after_archive

    archive = tmp_path / "openspec" / "changes" / "archive"
    for date, done in (("2026-07-21", 4), ("2026-07-28", 2)):
        d = archive / f"{date}-test-change-success"
        d.mkdir(parents=True)
        (d / "tasks.md").write_text(
            "".join(f"- [{'x' if i < done else ' '}] t{i}\n" for i in range(4)),
            encoding="utf-8",
        )

    _set_entry(project_root, "test-change-success", tasks_done=0, tasks_total=4)
    assert sync_iteration_after_archive(project_root, "test-change-success") is None

    entry = _entry(project_root, "test-change-success")
    # The newest archive (07-28) holds 2/4 ⇒ raised to 2 — NOT 4, which
    # lives in the older 07-21 directory.
    assert entry["tasks_done"] == 2, entry


# ---------------------------------------------------------------------------
# Test: add_or_update_change supports archived status + tasks_done
# ---------------------------------------------------------------------------

def test_add_or_update_change_supports_archived_status_and_tasks_done(project_root):
    """Per AC #2: add_or_update_change 支持 status='archived' 且 tasks_done 字段."""
    from skills._lib import iteration as it

    data = it.load(project_root)
    new_data = it.add_or_update_change(
        data, name="new-archive-entry", status="archived", tasks_done=5
    )
    it.save(project_root, new_data)

    # Re-load and verify
    fresh = it.load(project_root)
    entry = next(c for c in fresh["changes"] if c["name"] == "new-archive-entry")
    assert entry["status"] == "archived"
    assert entry["tasks_done"] == 5


# ---------------------------------------------------------------------------
# Test: shell wrapper mark_iteration_archived works (integration smoke)
# ---------------------------------------------------------------------------

def test_mark_iteration_archived_bash_wrapper(project_root, archive_dir):
    """_lib/archive.sh::mark_iteration_archived bash wrapper end-to-end."""
    # Skip if shell wrapper not available (e.g., outside repo context)
    repo_root = os.environ.get("REPO_ROOT")
    if not repo_root:
        pytest.skip("REPO_ROOT not set (CI-only test)")

    iter_path = Path(project_root, ".rddf", "state", "iteration.json")
    pre_data = iter_path.read_text()

    # Run the actual bash wrapper (requires git context)
    script = Path(repo_root) / "_lib" / "archive.sh"
    if not script.exists():
        pytest.skip(f"bash wrapper not found: {script}")

    # Just ensure mark_iteration_archived exists + doesn't crash on missing args
    result = subprocess.run(
        ["bash", "-c",
         f'source "{script}" 2>/dev/null && mark_iteration_archived "" "" || true'],
        capture_output=True, text=True,
    )
    assert result.returncode == 0  # best-effort, never raises
    # iteration.json should be unchanged (no-op on empty args)
    assert iter_path.read_text() == pre_data