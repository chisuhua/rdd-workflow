"""On-disk reconciliation helpers for iteration.json after archive.

When ``mark_iteration_archived`` (bash wrapper around
``sync_iteration_after_archive``) fails to update iteration.json — typically
due to a transient exception in the Python helper — this module provides a
deterministic fallback: scan the on-disk archive directory and force-set
the iteration entry.

Public surface:
    - ``force_mark_archived(project_root, change_name, archive_commit_sha=None)``
      Returns ``True`` if iteration.json was modified, ``False`` on no-op.
"""
from __future__ import annotations

import glob
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# Archive dirs follow the format ``<YYYY>-<MM>-<DD>-<name>/``. The
# date prefix must be enforced as an exact prefix (not a suffix) to
# avoid glob matching bugs where ``*-<name>`` matches ``<YYYY>-<MM>-<DD>-
# <name>`` even when ``<name>`` itself starts with digits (e.g. ``*-08-
# 16-foo`` matches ``2026-08-16-foo`` because the dir happens to end
# with ``-08-16-foo``). See P0 fix-iteration-phantom-from-deps.
_DATE_PREFIX_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-")


def strip_date_prefix(dir_name: str) -> str:
    """Return the change name carried by an archive directory name.

    The archive layout is ``<date>-<change-name>``; the legacy layout has no
    date prefix at all (the name is then the whole directory name).

    Single definition point for that rule — the shell side has its own copy
    (``_lib/archive.sh`` reconcile loop) and the Python side has two
    (``repair._find_archive_dir`` and ``post_archive._find_archive_tasks_md``).
    fix-iteration-tasks-done-stale-after-archive: the two Python lookups
    disagreed (suffix match vs exact match, sorted vs unsorted), and under
    the "always raise tasks_done" rule that disagreement makes every sync
    potentially change the value.
    """
    m = _DATE_PREFIX_RE.match(dir_name)
    return dir_name[m.end():] if m else dir_name


def find_archive_dirs(project_root: str, change_name: str) -> list:
    """All archive directories belonging to ``change_name``, in a stable order.

    Matched by stripping the date prefix and comparing the remainder
    EXACTLY — a suffix match (``endswith``) mis-matches: the change name
    ``iteration-sync`` would match ``2026-07-21-archive-iteration-sync``.

    Ordered OLDEST → NEWEST (by directory name), so the LAST element is the
    most recent archive. Every caller resolves the same directory for a
    change that was archived more than once.

    fix-iteration-tasks-done-stale-after-archive: the repo has changes
    archived under a reused slug (e.g. three ``archive-iteration-sync``
    directories). The two lookups disagreed on both the match rule and the
    order — under the "always raise tasks_done" rule that disagreement
    makes every sync potentially change the value.
    """
    archive_base = os.path.join(project_root, "openspec", "changes", "archive")
    if not os.path.isdir(archive_base):
        return []
    try:
        entries = sorted(os.listdir(archive_base))
    except OSError:
        return []

    found = []
    for entry in entries:
        if strip_date_prefix(entry) != change_name:
            continue
        full = os.path.join(archive_base, entry)
        if os.path.isdir(full):
            found.append(full)

    # Backward-compat: the legacy no-date-prefix form is also a match.
    legacy = os.path.join(archive_base, change_name)
    if os.path.isdir(legacy) and legacy not in found:
        found.append(legacy)

    return found


def _find_archive_dir(project_root: str, change_name: str) -> Optional[str]:
    """Locate the archive directory for a change.

    Returns the path of ``openspec/changes/archive/<date>-<change_name>/``
    if it exists, otherwise ``None``.

    Strict matching: the directory name MUST start with a valid
    ``<YYYY>-<MM>-<DD>-`` date prefix and, after stripping the prefix,
    the remainder MUST equal ``change_name`` exactly. The previous
    glob ``*-<change_name>`` was too permissive — it matched dirs
    whose names happened to end with the suffix (e.g. wrong-name
    "08-16-foo" matched real dir "2026-08-16-foo" because the dir
    ends with ``-08-16-foo``). See P0 fix-iteration-phantom-from-deps.

    fix-iteration-tasks-done-stale-after-archive: now delegates to the
    shared :func:`find_archive_dirs`, so this locator and
    ``post_archive._find_archive_tasks_md`` resolve the SAME directory for
    a change that was archived more than once (the repo has ≥6 such
    changes) — they used to disagree on both the match rule and the order.

    The NEWEST directory wins (the last element of the oldest→newest
    ordering): the most recent archive is the change's final delivered
    state, and it agrees with the max-count pick the tasks lookup makes.
    """
    dirs = find_archive_dirs(project_root, change_name)
    return dirs[-1] if dirs else None



def force_mark_archived(
    project_root: str,
    change_name: str,
    archive_commit_sha: Optional[str] = None,
    plan_path: Optional[str] = None,
) -> bool:
    """Force-mark a change as archived in iteration.json from on-disk truth.

    Returns ``True`` if iteration.json was modified, ``False`` if no-op.

    Idempotent: if the entry already has ``archived_at``, only forces
    ``status`` to 'archived' (preserves the original timestamp). A second
    call when nothing changed returns ``False``.
    """
    archive_dir = _find_archive_dir(project_root, change_name)
    if archive_dir is None:
        return False

    iter_file = Path(project_root) / ".rddf" / "state" / "iteration.json"
    if not iter_file.is_file():
        return False

    try:
        data = json.loads(iter_file.read_text())
    except (json.JSONDecodeError, OSError):
        return False

    changes = data.get("changes", [])
    existing = None
    for c in changes:
        if c.get("name") == change_name:
            existing = c
            break
    if existing is None:
        # Create a synthetic entry so future lookups don't fail.
        existing = {
            "name": change_name,
            "added_at": datetime.now(timezone.utc).isoformat(),
        }
        changes.append(existing)

    fields: dict = {}
    if existing.get("status") != "archived":
        fields["status"] = "archived"
    if "archived_at" not in existing:
        fields["archived_at"] = datetime.now(timezone.utc).isoformat()
    if archive_commit_sha and "archive_commit_sha" not in existing:
        fields["archive_commit_sha"] = archive_commit_sha
    # Same contract as the archive entry point (ADR-0067 Decision 7): an
    # explicit plan_path overwrites; omitted leaves the field alone (this
    # function never invented one before, and still does not).
    if plan_path is not None:
        fields["plan_path"] = plan_path
    # implementation_commit_sha: same source and same semantics as the archive
    # entry point — delegated to the shared helper so the two entry points
    # agree **by construction** (fix-archive-sibling-commit-semantics AC-2),
    # not merely because two copies happen to look alike.
    # Imported inside the function: post_archive imports this module at
    # function level too, so a module-level cross-import would risk a cycle.
    try:
        from _lib.iteration.post_archive import apply_implementation_commit
    except ImportError:  # pragma: no cover - 布局异常时降级为不写
        apply_implementation_commit = None
    if apply_implementation_commit is not None:
        apply_implementation_commit(existing, fields, project_root, change_name)

    if not fields:
        return False

    existing.update(fields)
    data["changes"] = changes

    iter_file.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    return True