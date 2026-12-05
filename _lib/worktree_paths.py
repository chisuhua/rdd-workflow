"""Resolve the **authoritative** copy of a change's artifacts.

The repo's existing convention is "权威副本 = worktree" — the copy that was
actually implemented and verified. That convention is currently honoured on
the **archive** side only (``_lib/archive.sh::sync_worktree_artifacts`` says
so in its own comment); every **read** side took ``PROJECT_ROOT`` (the main
repo) as the root, where the ``tasks.md`` is the stale copy carried over at
P1 (0/8 checked) ⇒ ``discover_eligible()`` returned an empty list — a
**silent** degradation, not an error.

This module is the one place that answers "which copy is authoritative?":

- :func:`worktree_path_for_change` — the git worktree on ``openspec/<name>``
  (same semantics as the bash helper ``_lib/worktree.sh::wt_path_for_branch``);
- :func:`authoritative_root` — the worktree when there is one, else the project
  root (**fallback order: worktree → main repo**);
- :func:`authoritative_tasks_path` — that root's ``tasks.md`` for the change;
- :func:`openspec_worktree_roots` — ``{change_name: worktree_root}`` for every
  worktree on an ``openspec/<name>`` branch;
- :func:`change_dir_exists` — whether a change's directory exists **in either**
  root (existence is not a "which copy wins" question; archived is not active);
- :func:`list_change_names` — **every** change open on disk: the main repo's
  ``openspec/changes/*`` plus the ones that exist only in a worktree;
- :func:`resolve_artifact_path` — a change artifact (plan / ``proposal.md``)
  worktree-first **with a fallback on absence**.

⚠ **Asymmetry (deliberate)**: during the P2→P3 window, if somebody edits the
**main repo's** ``tasks.md`` by hand, the read side silently follows the
worktree copy (the worktree wins) while the archive side
(``sync_worktree_artifacts``) reports a **conflict** for the same situation.
The two sides are therefore strict to different degrees. The declaration is
written down in ``docs/architecture/workflow-phases.md`` §「权威副本与读侧解析」.

⚠ **Enumeration is a union, resolution is a priority**: this module answers two
different questions and must not mix them.

- *Which copy do I read?* → :func:`authoritative_tasks_path` — one answer per
  change (worktree wins, main repo is the fallback).
- *Which changes exist?* → :func:`list_change_names` — the **union** of both
  roots. A change whose directory only exists in its worktree (the main repo's
  copy was deleted out of band) is still an open change; listing only the main
  repo made it invisible to the status view **and** to the verifier queue —
  the same root mismatch, one level up.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Optional, Union

__all__ = [
    "worktree_path_for_change",
    "authoritative_root",
    "authoritative_tasks_path",
    "openspec_worktree_roots",
    "archived_change_names",
    "change_dir_exists",
    "list_change_names",
    "resolve_artifact_path",
]

#: ``openspec archive`` names its directories ``<YYYY-MM-DD>-<change>``.
_ARCHIVE_DATE_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}-")

#: Branch namespace of a change's implementation worktree.
_WORKTREE_BRANCH_PREFIX = "refs/heads/openspec/"


def worktree_path_for_change(project_root: Union[str, Path], name: str) -> Optional[str]:
    """Absolute path of the git worktree on branch ``openspec/<name>``.

    Mirrors the bash helper ``_lib/worktree.sh::wt_path_for_branch``
    (``git worktree list --porcelain`` + match on ``refs/heads/openspec/<name>``).

    Returns ``None`` when there is no such worktree, when ``name`` is empty, or
    when git is unavailable. **Never raises** — a probe degrades, it does not
    blank the view.
    """
    if not name:
        return None
    try:
        out = subprocess.check_output(
            ["git", "worktree", "list", "--porcelain"],
            cwd=str(project_root),
        ).decode()
    except Exception:  # noqa: BLE001 - a probe must never raise
        return None
    target = f"refs/heads/openspec/{name}"
    path = ""
    for line in out.splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):].strip()
        elif line.startswith("branch ") and line[len("branch "):].strip() == target:
            return path or None
    return None


def authoritative_root(project_root: Union[str, Path], name: str) -> str:
    """The root that holds the authoritative artifacts.

    **Fallback order: worktree → project root.** A project with no worktree
    for this change (lightweight mode, or before P2 created one) resolves to
    the project root, i.e. exactly the current behaviour.
    """
    wt = worktree_path_for_change(project_root, name)
    return wt if wt else str(project_root)


def authoritative_tasks_path(project_root: Union[str, Path], name: str) -> Path:
    """``openspec/changes/<name>/tasks.md`` of the authoritative copy."""
    return (
        Path(authoritative_root(project_root, name))
        / "openspec"
        / "changes"
        / name
        / "tasks.md"
    )


def openspec_worktree_roots(project_root: Union[str, Path]) -> dict[str, str]:
    """``{change_name: worktree_root}`` for every ``openspec/<name>`` worktree.

    Only worktrees whose branch is ``refs/heads/openspec/<name>`` count: a
    worktree on any other branch belongs to no change and must not leak into
    a change listing. A detached HEAD carries no branch and is skipped.

    Never raises — a probe degrades to an empty mapping, it does not blank the
    view.
    """
    try:
        out = subprocess.check_output(
            ["git", "worktree", "list", "--porcelain"],
            cwd=str(project_root),
        ).decode()
    except Exception:  # noqa: BLE001 - a probe must never raise
        return {}

    roots: dict[str, str] = {}
    path = ""
    for line in out.splitlines():
        if not line.strip():
            continue
        if line.startswith("worktree "):
            path = line[len("worktree "):].strip()
        elif line.startswith("branch "):
            ref = line[len("branch "):].strip()
            if ref.startswith(_WORKTREE_BRANCH_PREFIX) and path:
                name = ref[len(_WORKTREE_BRANCH_PREFIX):].strip()
                if name:
                    roots[name] = path
    return roots


def archived_change_names(project_root: Union[str, Path]) -> set[str]:
    """Change names whose copy already moved under ``openspec/changes/archive/``.

    ``openspec archive`` names its directories ``<YYYY-MM-DD>-<change>``; the
    date prefix is stripped. Used to keep a **stale worktree** (left behind
    by a failed cleanup) from resurrecting an archived change.
    """
    archive_dir = Path(project_root) / "openspec" / "changes" / "archive"
    names: set[str] = set()
    try:
        entries = sorted(archive_dir.iterdir())
    except (FileNotFoundError, NotADirectoryError, OSError):
        return names
    for entry in entries:
        if not entry.is_dir():
            continue
        names.add(_ARCHIVE_DATE_PREFIX.sub("", entry.name))
    return names


def change_dir_exists(project_root: Union[str, Path], name: str) -> bool:
    """Whether the change is **active** on disk, in either root.

    Existence is not a "which copy wins" question: the main repo's copy (the
    P1 carry) and the worktree's copy (the implemented one) are two views of
    the same change. A change that only exists in its worktree is still an
    open change — answering "no" for it made it invisible to the status view.

    An **archived** change is not active: a stale worktree left behind by a
    failed cleanup must not make it look like it is still in flight (the
    caller's archived branch answers for it instead).
    """
    if not name:
        return False
    if name in archived_change_names(project_root):
        return False
    rel = Path("openspec") / "changes" / name
    if (Path(project_root) / rel).is_dir():
        return True
    wt_root = openspec_worktree_roots(project_root).get(name)
    return bool(wt_root) and (Path(wt_root) / rel).is_dir()


def resolve_artifact_path(
    project_root: Union[str, Path], name: str, rel_path: str
) -> Path:
    """Resolve a change artifact **worktree-first, with a fallback on absence**.

    Unlike :func:`authoritative_tasks_path` (worktree only), this falls back
    to the main repo's copy when the worktree copy is **absent**. That is for
    artifacts whose absence in the worktree must not hide the main repo's
    copy: the plan file (``.rddf/plans/<name>.md`` — carried, but easily
    deleted) and ``proposal.md`` (the AC list the verifier must read).

    When both copies exist the worktree wins — the same asymmetry as the rest
    of this module.
    """
    rel = Path(rel_path)
    primary = Path(authoritative_root(project_root, name)) / rel
    if primary.exists():
        return primary
    secondary = Path(project_root) / rel
    return secondary if secondary.exists() else primary


def list_change_names(project_root: Union[str, Path]) -> list[str]:
    """Every change open on disk — the **union** of both roots.

    - the main repo's ``openspec/changes/*`` (excluding ``archive/``);
    - the changes that exist only inside an ``openspec/<name>`` worktree.

    A change that has already been **archived** is not resurrected by a stale
    worktree left behind by a failed cleanup.

    Never raises — an unreadable root degrades to whatever could be read.
    """
    names: set[str] = set()

    changes_dir = Path(project_root) / "openspec" / "changes"
    try:
        entries = sorted(changes_dir.iterdir())
    except (FileNotFoundError, NotADirectoryError, OSError):
        entries = []
    for entry in entries:
        if entry.name == "archive" or not entry.is_dir():
            continue
        names.add(entry.name)

    archived = archived_change_names(project_root)
    for name, wt_root in openspec_worktree_roots(project_root).items():
        if name in archived:
            continue
        if (Path(wt_root) / "openspec" / "changes" / name).is_dir():
            names.add(name)

    return sorted(names)
