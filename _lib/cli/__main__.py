"""Single CLI entry point: ``python3 -m skills._lib.cli <subcommand> [args...]``.

Responsibilities (per ``docs/superpowers/specs/2026-07-20-dashboard-design.md``
§4.3):

1. **Worktree-safe project root**: use ``git rev-parse --git-common-dir``
   (NOT ``--show-toplevel``). Inside a worktree, ``--show-toplevel``
   returns the worktree path, but state files (``.rddf/state/``) live
   in the main repo. ``--git-common-dir`` returns ``<main>/.git`` for
   the main repo and ``<main>/.git/worktrees/<name>`` for a worktree;
   we strip back to the main repo root in both cases.

2. **Worktree detection**: if running inside a worktree, print an info
   line ``ℹ️  running from worktree, reading state from <main_repo>``
   so the user understands why state is being read from elsewhere.

3. **Non-rdd-workflow project detection**: if ``.rddf/state/`` does
   not exist at the resolved project root, print
   ``ℹ️  not a rdd-workflow project`` and exit 0 (this is not an
   error - the user may have invoked the CLI from the wrong dir and
   a non-zero exit would surprise them).

4. **Subcommand routing**: delegate to :func:`skills._lib.cli.route`.
   Unknown subcommand -> ``❌ unknown command: <name>`` + exit 2.

This module is intentionally thin: all rendering logic lives in the
``*_cmd.py`` handler modules and the libraries they delegate to
(``dashboard``, ``iteration``, ``rddf_session``).
"""
from __future__ import annotations

import os
import subprocess
import sys

from skills._lib.cli import list_commands, route  # noqa: F401


def resolve_project_root(start_dir: str | None = None) -> str:
    """Return the main git repo root, worktree- and submodule-safe.

    ``start_dir`` anchors the git probe (``cwd=`` for every git call). When it
    is ``None`` the probe runs from the current working directory, which is the
    historical behavior. Callers that live inside a skill script pass the
    script's own repository root so that resolution does not depend on where
    the user happened to run the command from.

    Behavior matrix (ADR-0033 / submodule-aware-project-root):

    The result is the **canonical root** — the main repo root for a main repo
    AND for a linked worktree (NOT ``--show-toplevel``). Inside a worktree,
    ``--show-toplevel`` would return the worktree root instead.

    - Main repo (``--show-superproject-working-tree`` empty):
      returns main repo root via ``--git-common-dir`` logic.
    - Linked worktree (same flag empty): returns main repo root
      (3 levels up from ``<main>/.git/worktrees/<name>``).
    - Git submodule (flag non-empty): returns the **submodule's own**
      working tree root via ``--show-toplevel``. ``--git-common-dir``
      inside a submodule points to the superproject's
      ``.git/modules/<name>`` which would resolve to the WRONG dir.
    - Nested submodule: ``--show-toplevel`` still returns the immediate
      submodule's own root; the detection naturally recurses.
    - Non-git directory: falls back to ``os.getcwd()``.
    """
    # Submodule-aware priority branch: detect before --git-common-dir
    # because --git-common-dir inside a submodule returns the
    # superproject's .git/modules/<name>, which would resolve to the
    # wrong directory.
    try:
        r_super = subprocess.run(
            ["git", "rev-parse", "--show-superproject-working-tree"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=start_dir,
        )
        if r_super.returncode == 0 and r_super.stdout.strip():
            r_toplevel = subprocess.run(
                ["git", "rev-parse", "--show-toplevel"],
                capture_output=True,
                text=True,
                timeout=10,
                cwd=start_dir,
            )
            if r_toplevel.returncode == 0 and r_toplevel.stdout.strip():
                return os.path.abspath(r_toplevel.stdout.strip())
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        pass

    # Original worktree / main-repo logic (preserved).
    try:
        r = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=start_dir,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return _fallback_root(start_dir)
    if r.returncode != 0:
        return _fallback_root(start_dir)

    common_dir = r.stdout.strip()
    if not common_dir:
        return _fallback_root(start_dir)
    # git rev-parse --git-common-dir returns a path relative to the directory
    # the git call ran in (i.e. ``start_dir``, not our own cwd), so a relative
    # result must be joined against that same anchor.
    if not os.path.isabs(common_dir):
        common_dir = os.path.abspath(os.path.join(start_dir or os.getcwd(), common_dir))

    if "/.git/worktrees/" in common_dir:
        # common_dir is "<main>/.git/worktrees/<name>"; main root is 3 levels up
        return os.path.abspath(os.path.join(common_dir, "..", "..", ".."))
    if common_dir.endswith("/.git"):
        return os.path.abspath(os.path.join(common_dir, ".."))
    # Bare repo or unusual layout - dirname is the best we can do.
    return os.path.dirname(common_dir)


def _fallback_root(start_dir: str | None) -> str:
    """Non-git fallback for :func:`resolve_project_root`.

    Mirrors the historical ``os.getcwd()`` behavior while honouring the probe
    anchor: when the caller anchored the probe elsewhere, that anchor — not
    our own cwd — is the best available answer.
    """
    return os.path.abspath(start_dir or os.getcwd())


def _is_in_worktree() -> bool:
    """Return True if cwd is inside a linked worktree (not the main repo).

    Compares ``git rev-parse --git-common-dir`` against
    ``git rev-parse --git-dir``: in the main repo they are equal; in a
    linked worktree they differ (common-dir points to ``<main>/.git``,
    git-dir points to ``<main>/.git/worktrees/<name>``).

    Submodule short-circuit (ADR-0033): in a submodule, ``--git-common-dir``
    equals ``--git-dir`` (both point to ``<super>/.git/modules/<name>``),
    so the equality test below would (incorrectly) report ``False``.
    We disambiguate by checking ``--show-superproject-working-tree``
    first and returning ``False`` for submodules.
    """
    try:
        r_super = subprocess.run(
            ["git", "rev-parse", "--show-superproject-working-tree"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if r_super.returncode == 0 and r_super.stdout.strip():
            return False
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        pass

    try:
        common = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        git_dir = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return False
    if common.returncode != 0 or git_dir.returncode != 0:
        return False
    c = os.path.abspath(common.stdout.strip())
    g = os.path.abspath(git_dir.stdout.strip())
    return c != g


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Returns a process exit code.

    Args:
        argv: Argument list (excluding the program name). Defaults to
            ``sys.argv[1:]`` when ``None``.
    """
    if argv is None:
        argv = sys.argv[1:]

    if not argv or argv[0] in ("-h", "--help", "help"):
        _print_help()
        return 0

    subcommand = argv[0]
    rest = argv[1:]

    # Legacy alias: ``session`` → ``sessions`` (bash rddf had this alias).
    _ALIASES = {"session": "sessions"}
    subcommand = _ALIASES.get(subcommand, subcommand)

    # Validate subcommand name BEFORE resolving project root so that
    # ``rddf help`` and unknown-command errors don't pay the git cost.
    if subcommand not in list_commands():
        print(f"❌ unknown command: {subcommand}", file=sys.stderr)
        print(f"   available: {', '.join(list_commands())}", file=sys.stderr)
        return 2

    # The dispatcher root is resolved ONCE and used for both the state check
    # and the handler env injection: non-empty RDDF_PROJECT_ROOT wins (strip +
    # abspath/expanduser; no git/worktree normalization — an explicit override
    # is taken as-is), otherwise resolve_project_root() (git probe).
    raw_root = (os.environ.get("RDDF_PROJECT_ROOT") or "").strip()
    if raw_root:
        project_root = os.path.abspath(os.path.expanduser(raw_root))
    else:
        project_root = resolve_project_root()

    # Worktree detection + info line (only when actually in a worktree).
    # Goes to stderr: subcommands that emit machine-readable output on stdout
    # (e.g. `rddf layout --json`) must keep stdout parseable.
    if _is_in_worktree():
        print(
            f"ℹ️  running from worktree, reading state from {project_root}",
            file=sys.stderr,
        )

    # Non-rdd-workflow project detection.
    # setup deploys to arbitrary target directories; doctor has standalone
    # categories like ai-context-bootstrap — both must run outside a
    # rdd-workflow project. layout prints the product's declared .rddf/ layout,
    # which is independent of any project state — it must run anywhere too.
    # `commit-gate` 也在此列：它的目标仓**正是**「还没 .rddf 的仓」（生成声明是第一步）。
    _NO_STATE_CHECK = {"setup", "doctor", "env-bootstrap", "layout", "status", "openspec",
                       "commit-gate"}
    state_dir = os.path.join(project_root, ".rddf", "state")
    if subcommand not in _NO_STATE_CHECK and not os.path.isdir(state_dir):
        print(f"ℹ️  not a rdd-workflow project (no {state_dir})")
        return 0

    # Inject the SAME project_root the state check used, so handlers can read
    # it via os.environ without re-resolving. (When the caller's env value was
    # non-empty it survives here because project_root == that value.)
    os.environ["RDDF_PROJECT_ROOT"] = project_root

    try:
        return route(subcommand, rest)
    except Exception as e:  # pragma: no cover - defensive
        print(f"❌ {subcommand} failed: {e}", file=sys.stderr)
        return 1


def _print_help() -> None:
    """Print top-level help to stdout."""
    print("usage: python3 -m skills._lib.cli <subcommand> [args...]")
    print()
    print("subcommands:")
    print("  archive <n>  Archive a change (merge → openspec archive → cleanup)")
    print("  cleanup      Clean orphaned worktrees and branches")
    print("  dashboard    Unified dashboard (7 sections). Flags: --json, --plain")
    print("  deps         Dependency analysis table from deps-analysis.json")
    print("  discover-ship-changes  Unified change candidates for rdd-builder")
    print("  env-bootstrap 4-phase env orchestrator (detect→diagnose→suggest→guided-fix)")
    print("  feature      Feature grouping (summary, graph, status, order)")
    print("  guide        Project state scan + recommendation (rdd-arch/rdd-planner/rdd-builder)")
    print("  init [tgt]   Install rdd-workflow to target's .opencode/skills/")
    print("  migrate-improvements  Move legacy improvements/ → .rddf/improvements/")
    print("  iteration    Validate iteration.json (lint, allowed-fields)")
    print("  l2-trend     L2 violation count trend for archived changes")
    print("  monitor      Live monitor (--watch=<sec>)")
    print("  openspec     OpenSpec-side policies. Subcmds: quota [--json] [--limit N], baseline [--quiet] [--project-root P]")
    print("  orchestrate  Phase subprocess orchestrator (subprocess/finalize)")
    print("  sessions     Session management (read-only). Subcmds: show <id>, current, gc")
    print("  status       Change status overview. Flags: --iteration, --roadmap, <name>")
    print("  validate     Quality gate checks")
    print("  version      Print rddf version")
    print()
    print(f"available: {', '.join(list_commands())}")


if __name__ == "__main__":
    sys.exit(main())
