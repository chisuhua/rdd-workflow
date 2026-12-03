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
- :func:`authoritative_tasks_path` — that root's ``tasks.md`` for the change.

⚠ **Asymmetry (deliberate)**: during the P2→P3 window, if somebody edits the
**main repo's** ``tasks.md`` by hand, the read side silently follows the
worktree copy (the worktree wins) while the archive side
(``sync_worktree_artifacts``) reports a **conflict** for the same situation.
The two sides are therefore strict to different degrees. The declaration is
written down in ``docs/architecture/workflow-phases.md`` §「权威副本与读侧解析」.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional, Union

__all__ = [
    "worktree_path_for_change",
    "authoritative_root",
    "authoritative_tasks_path",
]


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
