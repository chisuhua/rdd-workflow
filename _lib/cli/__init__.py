"""CLI subcommand routing table for ``python3 -m skills._lib.cli``.

This package is the single CLI entry point for rdd-workflow. Each
subcommand (``dashboard``, ``status``, ``sessions``) is implemented as a
separate ``*_cmd.py`` module exposing a ``cmd_<name>(args: list[str]) -> int``
function. The routing table here maps subcommand name -> handler callable.

Design (per ``docs/superpowers/specs/2026-07-20-dashboard-design.md``
§4.1): the routing table is a module-level constant so that
``list_commands()`` can be derived from it without duplicating names.
Handlers are imported lazily inside :func:`route` to keep import cost
low for ``--help``-style invocations and to avoid pulling in heavy
dependencies (e.g. ``dashboard`` package) when the user only wants
``status``.

Layering:

    cli/__init__.py        (this file - routing table + route/list_commands)
        ^
        |  delegates
        |
    cli/__main__.py        (entry point: arg parse + project root + route)
        ^
        |  calls route()
        |
    cli/<subcommand>_cmd.py (handler: cmd_<name>(args) -> int)

This module is import-safe: importing it does NOT import the handler
modules or any of their dependencies (``state_reader``, ``dashboard``,
``iteration``, ``rddf_session``). Only :func:`route` triggers lazy
imports.
"""
from __future__ import annotations

import os
import sys
import types
from typing import Callable, Dict

from _lib.commit_gate_declaration import shell_commands_display as _shell_commands_display

# ---------------------------------------------------------------------------
# Dash-bridge: register sys.modules aliases for dash-named skill packages.
#
# Python cannot ``import skills.rddf_session`` when the directory on disk
# is ``skills/rddf-session/`` (dashes are illegal in identifiers). The
# pytest conftest registers synthetic modules for this; standalone
# ``python3 -m skills._lib.cli`` invocations need the same aliases or
# ``sessions_cmd.py``'s import of ``RddfSessionCoordinator`` fails.
#
# Mirrors ``tests/conftest.py`` lines 29-43. Idempotent: skips already-
# registered module names so re-import is cheap.
# ---------------------------------------------------------------------------
_DASH_SKILLS = [
    ("rddf-session", "rddf_session"),
]
_PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)
for _dash, _us in _DASH_SKILLS:
    for _level in ("", ".scripts"):
        _mod_name = f"skills.{_us}{_level}"
        if _mod_name not in sys.modules:
            _mod = types.ModuleType(_mod_name)
            _level_dir = _level.lstrip(".") if _level else _level
            _mod.__path__ = [
                os.path.join(_PROJECT_ROOT, "skills", _dash, _level_dir)
                if _level_dir
                else os.path.join(_PROJECT_ROOT, "skills", _dash)
            ]
            sys.modules[_mod_name] = _mod


# Subcommand -> fully-qualified handler import path.
# Each handler has signature ``cmd_<name>(args: list[str]) -> int`` and
# returns a process exit code (0 = success, non-zero = error).
#
# NOTE on `ac-verify`: Removed per ADR-0045 + `remove-ac-verifier-completely`
# (2026-09-07). The `ac_verify_cmd` module is retained as a friendly-error
# stub (exit 4 + migration hint) but is NOT registered in `_ROUTES` so it
# does not appear in `rddf --help` as an active subcommand.
_ROUTES: Dict[str, str] = {
    "archive": "skills._lib.cli.archive_cmd:cmd_archive",
    "archive-sync": "skills._lib.cli.archive_sync_cmd:cmd_archive_sync",
    "cleanup": "skills._lib.cli.cleanup_cmd:cmd_cleanup",
    "contract-check": "skills._lib.cli.contract_check_cmd:cmd_contract_check",
    "dashboard": "skills._lib.cli.dashboard_cmd:cmd_dashboard",
    "deps": "skills._lib.cli.deps_cmd:cmd_deps",
    "deps.cross-repo": "skills._lib.cli.deps_cmd:cmd_deps_cross_repo",
    "discover-ship-changes": "skills._lib.cli.discover_ship_changes_cmd:cmd_discover_ship_changes",
    "doctor": "skills._lib.cli.doctor_cmd:cmd_doctor",
    "env-bootstrap": "skills._lib.cli.env_bootstrap_cmd:cmd_env_bootstrap",
    "feature": "skills._lib.cli.feature_cmd:cmd_feature",
    "feedback": "skills._lib.cli.feedback_cmd:cmd_feedback",
    "guide": "skills._lib.cli.guide_cmd:cmd_guide",
    "hub": "skills._lib.cli.hub_retry_cmd:cmd_hub_retry",
    "init": "skills._lib.cli.init_cmd:cmd_init",
    "issue": "skills._lib.cli.issue_cmd:cmd_issue",
    "layout": "skills._lib.cli.layout_cmd:cmd_layout",
    "migrate-improvements": "skills._lib.cli.migrate_improvements_cmd:cmd_migrate_improvements",
    "migrate-improvement-status": "skills._lib.cli.migrate_improvement_status_cmd:cmd_migrate_improvement_status",
    "iteration": "skills._lib.cli.iteration_strict_cmd:cmd_iteration",
    "rdd-verify": "skills._lib.cli.rdd_verify_cmd:cmd_rdd_verify",
    "l2-trend": "skills._lib.cli.l2_trend_cmd:cmd_l2_trend",
    "planner": "skills._lib.cli.planner_cmd:cmd_planner",
    "arch": "skills._lib.cli.rdd_arch_cmd:cmd_arch",
    "builder": "skills._lib.cli.builder_cmd:cmd_builder",
    "monitor": "skills._lib.cli.monitor_cmd:cmd_monitor",
    "openspec": "skills._lib.cli.openspec_cmd:cmd_openspec",
    "roadmap": "skills._lib.cli.roadmap_cmd:cmd_roadmap",
    "scheduler": "skills._lib.cli.scheduler_cmd:cmd_scheduler",
    "rdd-hub-bootstrap": "skills._lib.cli.rdd_hub_bootstrap_cmd:cmd_rdd_hub_bootstrap",
    "orchestrate": "skills._lib.cli.orchestrate_cmd:cmd_orchestrate",
    "report-issue": "skills._lib.cli.report_issue_cmd:cmd_report_issue",
    "status": "skills._lib.cli.status_cmd:cmd_status",
    "sessions": "skills._lib.cli.sessions_cmd:cmd_sessions",
    "setup": "skills._lib.cli.setup_cmd:cmd_setup",
    "commit-gate": "skills._lib.cli.commit_gate_cmd:cmd_commit_gate",
    "sync-hub": "skills._lib.cli.sync_hub_cmd:cmd_sync_hub",
    "validate": "skills._lib.cli.validate_cmd:cmd_validate",
    "version": "skills._lib.cli.version_cmd:cmd_version",
    "watch-hub": "skills._lib.cli.watch_hub_cmd:cmd_watch_hub",
}


def list_commands() -> list[str]:
    """Return the sorted list of registered subcommand names."""
    return sorted(_ROUTES.keys())


# Per-subcommand descriptions surfaced via `rddf <sub> --help`.
# Centralized so the dispatcher can print uniform help without invoking
# the underlying handler (which may mis-handle --help/-h as a positional
# argument — see fix-cmd-help-handling).
_SUBCOMMAND_DESCRIPTION: Dict[str, str] = {
    "archive": "Archive an executed OpenSpec change",
    "archive-sync": "Reconcile drift between openspec/changes/<name>/ and openspec/changes/archive/",
    "cleanup": "Cleanup worktrees and branches for archived changes",
    "contract-check": "Validate Spoke local implementation vs Hub OpenAPI contract",
    "dashboard": "Display workflow state dashboard",
    "deps": "Dependency analysis table from deps-analysis.json",
    "deps.cross-repo": "Cross-repo dependency analysis for Spoke federation",
    "discover-ship-changes": "Unified change candidates for rdd-builder",
    "doctor": "Manual read-only diagnostic for workflow state files",
    "env-bootstrap": "4-phase env orchestrator (detect→diagnose→suggest→guided-fix)",
    "feature": "Feature fragment summary / graph / status / order",
    "feedback": "Submit or list user feedback items",
    "guide": "Project state scan + recommendation (rdd-arch/rdd-planner/rdd-builder/rdd-verifier)",
    "hub": "Hub retry-failed commands (cross-repo federation)",
    "init": "Install rdd-workflow to target's .opencode/skills/",
    "issue": "Submit / list / show issues",
    "layout": "Print the .rddf/ layout manifest as JSON (read-only)",
    "migrate-improvements": "Move legacy improvements/ → .rddf/improvements/",
    "migrate-improvement-status": "Write the terminal 状态 of delivered improvements",
    "iteration": "Validate iteration.json (lint, allowed-fields)",
    "rdd-verify": "Batch verify changes via LLM agent protocol",
    "l2-trend": "L2 violation count trend for archived changes",
    "planner": "Stage 2 of v4 architecture (proposal authoring/review/approve)",
    "arch": "Stage 1 of v4 architecture (ADR + roadmap)",
    "builder": "Stage 3 of v4 architecture (approval + plan + execute + archive)",
    "monitor": "Live monitor dashboard (sessions + worktrees + events + phase)",
    "openspec": "OpenSpec-side policies. Subcmds: quota (open-change cap), baseline (spec baseline guard)",
    "roadmap": "Roadmap CRUD: init / status / edit / validate / advance",
    "scheduler": "Cron / fs-watcher / webhook receiver entry point",
    "rdd-hub-bootstrap": "Hub repo (rdd-hub) bootstrap: dir + Projects V2 board + CI",
    "orchestrate": "Phase subprocess orchestrator (subprocess/finalize)",
    "report-issue": "Hub-Spoke [RFC] issue creator",
    "status": "Improvement proposals + active changes (disk-derived)",
    "sessions": "Session management (read-only). Subcmds: show, current, gc",
    # Sub-commands are surfaced in --help (the dispatcher synthesizes help from
    # this string; it never reaches the handler's argparse tree) — same
    # convention as "sessions" above.
    "setup": "Bootstrap a new project with rdd-workflow. Subcmds: ai-context",
    # ⚠ 空壳枚举**从常量渲染**（与生成器 / doctor 同源）—— 用户面的 `--help` 也必须是同一份枚举
    "commit-gate": "Generate <project>/.rddf/commit-gate.json from an existing verify entry "
                   "(ctest / pytest / go / cargo; --timeout-ms <ms>). "
                   f"Shell 判据（同源枚举）: {_shell_commands_display()}",
    "sync-hub": "Hub-Spoke contract pull",
    "validate": "Quality gate checks",
    "version": "Print rddf version",
    "watch-hub": "Hub-Spoke one-shot Hub issue status poll",
}


def _handle_help(subcommand: str) -> int:
    """Print uniform --help for ``subcommand`` and return exit code 0.

    Uses argparse's default help action (which prints usage + sys.exit(0))
    via a lightweight ArgumentParser. This guarantees argparse-style
    EXIT 0 behavior for every subcommand, regardless of whether the
    underlying handler's parser is mis-configured (per fix-cmd-help-handling).

    For subcommands listed in :data:`_SUBCOMMAND_FLAGS`, the dispatcher
    surfaces their actual flags in --help output (so users can discover
    required arguments without invoking the underlying handler). Subcommands
    not listed keep the minimal description-only help.

    Args:
        subcommand: Subcommand name (key of _ROUTES).

    Returns:
        0 always (--help is success).
    """
    import argparse
    description = _SUBCOMMAND_DESCRIPTION.get(subcommand, "")
    parser = argparse.ArgumentParser(
        prog=f"rddf {subcommand}",
        description=description or None,
        add_help=True,
    )
    for spec in _SUBCOMMAND_FLAGS.get(subcommand, ()):
        kwargs = {k: v for k, v in spec.items() if k not in ("flags",)}
        parser.add_argument(*spec["flags"], **kwargs)
    try:
        parser.parse_args(["--help"])
    except SystemExit as e:
        # argparse calls sys.exit(0) on --help. Capture and return as int.
        if e.code is None:
            return 0
        if isinstance(e.code, int):
            return int(e.code)
        return 1
    return 0


# Per-subcommand flag surface for --help. Only subcommands whose underlying
# handler does not run its own argparse (e.g. handlers that forward args
# verbatim to a sub-script) need entries here. Subcommands with their own
# argparse parser (e.g. rdd-arch, contract-check) get the help from
# dispatching to the real handler.
_SUBCOMMAND_FLAGS: Dict[str, tuple] = {
    "sync-hub": (
        {"flags": ["--contract"], "metavar": "CONTRACT",
         "help": "Contract path in Hub contracts/ (e.g. auth-v2.yaml)"},
        {"flags": ["--dry-run"], "action": "store_true",
         "help": "Print planned operations without executing"},
    ),
    "watch-hub": (
        {"flags": ["--once"], "action": "store_true", "required": True,
         "help": "Required: poll Hub once and exit (no daemon)"},
        {"flags": ["--owner"], "metavar": "OWNER",
         "help": "<org>/<repo> of Hub (overrides RDDF_HUB_REPO env)"},
        {"flags": ["--filter"], "metavar": "FILTER",
         "help": "Filter expression (e.g. 'Stakeholders:[email protected]')"},
        {"flags": ["--dry-run"], "action": "store_true",
         "help": "Print planned operations without network access"},
    ),
    "contract-check": (
        {"flags": ["--hub"], "metavar": "HUB", "required": True,
         "help": "Path to Hub OpenAPI contract"},
        {"flags": ["--local"], "metavar": "LOCAL", "required": True,
         "help": "Path to Spoke local implementation"},
        {"flags": ["--cache-file"], "metavar": "CACHE_FILE", "default": None,
         "help": "Path to cross-repo deps cache (24h TTL)"},
        {"flags": ["--format"], "choices": ["json", "markdown"], "default": "markdown",
         "help": "Output format (default: markdown)"},
        {"flags": ["--dry-run"], "action": "store_true",
         "help": "Print diff without writing state files"},
    ),
    "arch": (
        # arch uses real subparsers in its handler; we surface them here
        # as a positional-arg choice so --help lists status/handoff/feedback
        # (matches the rdd_arch_cmd.py subparser spec).
        {"flags": ["subcommand"], "choices": ["status", "handoff", "feedback"],
         "help": "Subcommand to execute (status|handoff|feedback)"},
        {"flags": ["--project-root"], "default": ".",
         "help": "Project root directory"},
    ),
}


def route(subcommand: str, args: list[str]) -> int:
    """Route ``subcommand`` to its handler and invoke with ``args``.

    Imports the handler module lazily (only when this function is
    called) so that ``python3 -m skills._lib.cli help`` and similar
    light invocations do not pay the import cost of every subcommand.

    Help-flag short-circuit (per fix-cmd-help-handling): if ``args[0]``
    is ``--help`` or ``-h``, the dispatcher intercepts and prints uniform
    usage via :func:`_handle_help`, returning exit code 0 without invoking
    the underlying handler. This ensures argparse-style ``--help`` behavior
    across all 36 subcommands, including the four that previously had
    non-zero exit codes (``archive-sync``, ``contract-check``,
    ``feature``, ``issue``).

    Args:
        subcommand: Subcommand name (e.g. ``"dashboard"``, ``"status"``,
            ``"sessions"``). Must be a key in :data:`_ROUTES`.
        args: Remaining CLI args to forward to the handler (e.g.
            ``["--json"]`` for ``dashboard --json``).

    Returns:
        The integer exit code from the handler.

    Raises:
        KeyError: If ``subcommand`` is not in :data:`_ROUTES`. Callers
            (typically :mod:`cli.__main__`) should catch this and print
            a friendly ``unknown command`` message.
    """
    if subcommand not in _ROUTES:
        raise KeyError(subcommand)

    if args and args[0] in ("--help", "-h"):
        return _handle_help(subcommand)

    # Lazy import: "skills._lib.cli.dashboard_cmd:cmd_dashboard"
    module_path, _, func_name = _ROUTES[subcommand].partition(":")
    import importlib

    module = importlib.import_module(module_path)
    handler: Callable[[list[str]], int] = getattr(module, func_name)
    return handler(args)


__all__ = ["route", "list_commands", "_SUBCOMMAND_DESCRIPTION", "resolve_project_root"]


def __getattr__(name: str):
    # PEP 562 lazy hook avoids circular import: __main__.py imports
    # `from skills._lib.cli import list_commands, route` at module load,
    # which would fail if resolve_project_root were imported eagerly here.
    if name == "resolve_project_root":
        from .__main__ import resolve_project_root as _impl
        return _impl
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
