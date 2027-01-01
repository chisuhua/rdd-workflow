"""skills/_lib/iteration/post_archive.py — synchronization helper for archive.

Extracted per fix-archive-iteration-sync (P0, 2026-08-05):

  sync_iteration_after_archive(project_root, change_name, archive_commit_sha)
    Safely transition a change to 'archived' in iteration.json:
      - Sets status='archived' if not already
      - Sets archived_at (preserves existing if already set — idempotent)
      - Sets archive_commit_sha (preserves existing if already set — idempotent)
      - Sets tasks_done AND tasks_total (both counted from the archive
        tasks.md.archived-snapshot, falling back to tasks.md); each is
        RAISED to the disk count when the disk count is higher — never
        lowered (fix-iteration-tasks-done-stale-after-archive)
      - Sets plan_path (.rddf/plans/<name>.md)

    Returns:
      None on success
      str (warning message) on failure/missing — caller should log and
      continue; this helper never raises (fail open per MUST NOT clause).

Designed to be called from all archive entry points:
  - archive.sh::archive_change (worktree mode, via auto-merge)
  - tools/archive_on_main.sh (on-main mode, via --confirm-main)
  - rddf status --archive <name>  (CLI invoked)

Not a "writer" — calls existing store.add_or_update_change() so all
schema validation and lock semantics are reused.
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Optional

from _lib.iteration.archive_sidecar import count_tasks

logger = logging.getLogger(__name__)


def _resolve_opencode_session_id() -> str:
    """Best-effort: import the package-level session id used by rddf hooks.

    Falls back to "" if not available. Required by store.add_or_update_change
    env-var contract (PYTHONPATH entry script side).
    """
    try:
        from skills._lib import config  # type: ignore
        return getattr(config, "OPENCODE_SESSION_ID", "") or ""
    except Exception:
        return ""


def count_done_tasks(tasks_path: str) -> int:
    """Count `- [x]` markers in a tasks.md file.

    Returns:
        Number of completed tasks. Returns 0 if file is missing or unreadable.

    Delegates to the canonical counter (``archive_sidecar.count_tasks``) so
    this file cannot drift from the other four call sites. The previous local
    regex agreed with it in practice, but keeping a second copy is exactly how
    `discover_ship_changes.py` ended up ignoring uppercase `[X]`.
    """
    p = Path(tasks_path)
    if not p.is_file():
        return 0
    try:
        text = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        logger.warning("count_done_tasks: cannot read %s: %s", tasks_path, exc)
        return 0
    return count_tasks(text)[0]


def count_tasks_file(tasks_path: str) -> Optional[tuple[int, int]]:
    """Return ``(done, total)`` for a tasks.md file, or None if unreadable."""
    p = Path(tasks_path)
    if not p.is_file():
        return None
    try:
        return count_tasks(p.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        logger.warning("count_tasks_file: cannot read %s: %s", tasks_path, exc)
        return None


# Preference order inside an archive dir. `write_tasks_md_sidecar()` replaces
# tasks.md with a header-only skeleton at archive time, so the snapshot is the
# only file that still holds checkboxes. Reading the skeleton yields (0, 0) —
# which zeroes the record whenever the sync is replayed after archiving.
_ARCHIVE_TASKS_CANDIDATES = ("tasks.md.archived-snapshot", "tasks.md")


def _find_archive_tasks_md(project_root: str, change_name: str) -> Optional[str]:
    """Locate the authoritative tasks.md in archive/, if it exists.

    Searches (snapshot before live file — see _ARCHIVE_TASKS_CANDIDATES):
      1. openspec/changes/archive/<*>-<name>/<candidate>
      2. openspec/changes/archive/<name>/<candidate>

    fix-iteration-tasks-done-stale-after-archive: the directory lookup now
    goes through ``repair.find_archive_dirs`` — the SAME helper the
    reconcile path uses. The two used to disagree (suffix match vs exact
    match; sorted vs unsorted), and under the "always raise tasks_done"
    rule that disagreement makes every sync potentially change the value.

    When several directories match the same name (the repo has changes
    archived under a reused slug — e.g. three ``auto-wave-scheduler``
    directories with 51/51, 0/25 and 5/5), the NEWEST one wins: it is the
    change's final delivered state. Picking the highest COUNT instead
    would select an OLDER directory (51/51 beats the newest 5/5) — the
    count is then compared against the recorded value by the max rule
    downstream, which is where "don't lower a good value" belongs.

    Returns:
        Path to the tasks file if found, else None.
    """
    from skills._lib.iteration.repair import find_archive_dirs

    for change_dir in reversed(find_archive_dirs(project_root, change_name)):
        for name in _ARCHIVE_TASKS_CANDIDATES:
            candidate = Path(change_dir) / name
            if candidate.is_file():
                return str(candidate)

    return None


def _has_effective_change(existing: dict, fields: dict) -> bool:
    """True when applying ``fields`` would actually change the entry.

    ``fields`` may carry a value equal to the recorded one (e.g. a
    re-derived ``tasks_total`` that matches what is already stored) —
    writing in that case is a pure rewrite of the file.

    fix-iteration-tasks-done-stale-after-archive: idempotency must mean
    "no rewrite", not just "same value afterwards". Under
    ``rddf archive-sync --all`` an unconditional save would rewrite every
    archived entry on every run (382 entries in this repo).
    """
    for key, value in fields.items():
        if key == "name":
            continue
        if existing.get(key) != value:
            return True
    return False


def apply_implementation_commit(
    existing: dict,
    fields: dict,
    project_root: str,
    change_name: str,
) -> None:
    """Fill ``implementation_commit_sha`` into ``fields`` — in place, no return.

    The value is the change's **implementation commit** = the
    ``openspec/<change>`` branch tip (ADR-0064's "implementation commit"),
    read from the verifier's verdict cache because that cache outlives the
    branch (deleted at archive time) and therefore lets BOTH archive entry
    points — ``sync_iteration_after_archive`` here and
    ``repair.force_mark_archived`` — produce the **same** value by
    construction rather than by agreement of two copies.

    Idempotent by design: only fills the field when the entry does not
    already carry it (same rule as ``archive_commit_sha``). Silently does
    nothing when no usable cache exists — the caller then leaves the field
    absent, and derived proposals omit the sibling's ``commit`` key rather
    than writing a fake value (fix-archive-sibling-commit-semantics AC-4).

    Never raises: a broken layout or an unreadable cache degrades to "no write".
    """
    if "implementation_commit_sha" in existing:
        return
    try:
        from _lib.verifier.cache import implementation_commit_for
    except ImportError:  # pragma: no cover - 布局异常时降级为不写
        return
    try:
        impl_sha = implementation_commit_for(Path(str(project_root)), str(change_name))
    except Exception:  # noqa: BLE001 - 记账探针不得抛
        return
    if impl_sha:
        fields["implementation_commit_sha"] = impl_sha


def sync_iteration_after_archive(
    project_root: str,
    change_name: str,
    archive_commit_sha: Optional[str] = None,
    plan_path: Optional[str] = None,
    overwrite_archive_commit_sha: bool = False,
) -> Optional[str]:
    """Transition a change to 'archived' in iteration.json (idempotent).

    Behavior:
      - Iteration.json missing → return warning string, NO raise
      - Iteration.json schema-invalid → return warning string, NO raise
      - Change entry not found → return warning string, NO raise
      - All other cases → modify the entry in place, save, return None

    Idempotency:
      - archived_at: preserved if already set (NOT overwritten)
      - archive_commit_sha: preserved if already set (NOT overwritten)
      - status: set to 'archived' (was 'proposed'/'in_worktree'/etc.)
      - tasks_done: raised to the archive's real count when the disk count is
        HIGHER (fix-iteration-tasks-done-stale-after-archive); never lowered,
        so a skeleton tasks.md cannot zero out a good value
      - tasks_total: raised to the archive's real count the same way
      - plan_path: set to .rddf/plans/<name>.md if not already set;
        an explicit ``plan_path`` argument OVERWRITES whatever is there
        (rdd-quick mode (a) plans live at ``.rddf/plans/quick-<name>.md``)
      - no effective change ⇒ the file is NOT rewritten at all

    Args:
        project_root: Absolute path to the project root.
        change_name: Name of the change (matches directory + iteration entry).
        archive_commit_sha: Optional git commit SHA of the archive action.

    Returns:
        None on success.
        str (warning message) on non-fatal failure.
    """
    iter_path = Path(project_root) / ".rddf" / "state" / "iteration.json"
    if not iter_path.is_file():
        msg = f"iteration.json not found at {iter_path}; cannot sync {change_name}"
        logger.warning(msg)
        return msg

    # Lazy import to avoid circular dependency (store.py imports from iteration package)
    from skills._lib.iteration import store  # type: ignore

    try:
        data = store.load(project_root)
    except Exception as exc:
        msg = f"sync_iteration_after_archive: iteration.json unreadable for {change_name}: {exc}"
        logger.warning(msg)
        return msg

    # Locate change entry
    existing = None
    for c in data.get("changes", []):
        if c.get("name") == change_name:
            existing = c
            break
    if existing is None:
        # P0 fix-iteration-phantom-from-deps (2026-08-25): previously
        # this returned a warning and gave up. That left iteration.json
        # out of sync with disk state when an archive ran before
        # propose.md registered the entry. Fall back to on-disk
        # reconciliation (force_mark_archived) which scans
        # openspec/changes/archive/<date>-<name>/ and creates the entry
        # from ground truth. This is idempotent and safe to retry.
        from skills._lib.iteration.repair import force_mark_archived
        recovered = force_mark_archived(
            project_root, change_name, archive_commit_sha=archive_commit_sha,
        )
        if recovered:
            logger.info(
                "sync_iteration_after_archive: change '%s' missing from "
                "iteration.json; auto-recovered via on-disk scan",
                change_name,
            )
            return None
        msg = (
            f"change '{change_name}' not found in iteration.json AND "
            f"no archive dir on disk; archive sync skipped"
        )
        logger.warning(msg)
        return msg

    # Build fields dict — preserve existing values for idempotency
    fields: dict = {"name": change_name, "status": "archived"}

    # archived_at: only set if not already present
    if "archived_at" not in existing:
        from datetime import datetime, timezone
        fields["archived_at"] = datetime.now(timezone.utc).isoformat()

    # archive_commit_sha: 默认「仅在缺失时写入」（幂等）；overwrite=True 时覆盖。
    # fix-archive-moves-commit-and-amend-guard AC-6：amend 会重写提交 SHA ⇒ step 8
    # 写入的 sha 会悬空 ⇒ 归档流程末尾需用 overwrite 回填「当前 HEAD」。
    if archive_commit_sha and (
        overwrite_archive_commit_sha or "archive_commit_sha" not in existing
    ):
        fields["archive_commit_sha"] = archive_commit_sha

    # implementation_commit_sha: the change's **implementation** commit —
    # filled by the shared helper so BOTH archive entry points (here and
    # repair.force_mark_archived) produce the SAME value by construction
    # (AC-2), not merely by tests.
    apply_implementation_commit(existing, fields, project_root, change_name)

    # tasks_done / tasks_total: derive from the archive tasks file if present.
    #
    # fix-iteration-tasks-done-stale-after-archive: the old guard wrote each
    # field ONLY when it was absent ("已存在则不覆盖"). The entry is registered
    # at propose time (tasks_done=0, tasks_total=N) ⇒ the archive's real
    # count was blocked by that guard ⇒ archived entries showed 0/N forever.
    #
    # The new rule takes the MAX of recorded vs disk, never a plain replace:
    #   - disk > recorded ⇒ adopt disk (the fix: a correct value may land);
    #   - disk <= recorded ⇒ keep recorded (monotonic; a skeleton tasks.md
    #     counts (0,0) and must NOT zero out a good value — the exact
    #     regression the sidecar note above warns about);
    #   - unchanged ⇒ no write at all (idempotency means "no rewrite", so
    #     `rddf archive-sync --all` does not rewrite 382 files for nothing).
    # This mirrors writer.py's "never walk a recorded count backwards".
    #
    # `archived_partial` is exempt: partial means "done < total" BY
    # DEFINITION, so the max rule would fight its own semantics.
    tasks_file = _find_archive_tasks_md(project_root, change_name)
    counts = count_tasks_file(tasks_file) if tasks_file else None
    if counts is not None and existing.get("status") != "archived_partial":
        done, total = counts
        recorded_done = existing.get("tasks_done")
        recorded_total = existing.get("tasks_total")

        if not isinstance(recorded_done, int) or done > recorded_done:
            fields["tasks_done"] = done
            if isinstance(recorded_done, int):
                print(
                    f"📊 tasks_done {recorded_done} → {done}"
                    f"（{change_name} · 归档目录计数）"
                )
        if not isinstance(recorded_total, int) or total > recorded_total:
            fields["tasks_total"] = total

    # plan_path: standard convention unless the caller knows the real one.
    #
    # The `plan_path` argument exists for rdd-quick mode (a), whose plan file
    # is `.rddf/plans/quick-<change>.md` (ADR-0067 Decision 7). It OVERWRITES
    # an existing value on purpose: a stale `.rddf/plans/<change>.md` pointer
    # is exactly the drift this parameter repairs, and "the existing value
    # looks right" is not something the archive side can judge.
    if plan_path is not None:
        fields["plan_path"] = plan_path
    elif "plan_path" not in existing:
        fields["plan_path"] = f".rddf/plans/{change_name}.md"

    # Apply mutation via store (handles lock + schema validation + atomic write)
    #
    # fix-iteration-tasks-done-stale-after-archive: skip the write entirely
    # when nothing changes. Idempotency here means "no rewrite", not just
    # "same value" — under `rddf archive-sync --all` an unconditional save
    # would rewrite every archived entry on every run.
    if _has_effective_change(existing, fields):
        try:
            new_data = store.add_or_update_change(data, **fields)
            store.save(project_root, new_data)
        except Exception as exc:
            msg = (
                f"sync_iteration_after_archive: failed to persist for "
                f"{change_name}: {exc}"
            )
            logger.warning(msg)
            return msg

    return None
