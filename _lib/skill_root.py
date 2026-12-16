"""Single Python resolver for the CLI's bundled skill scripts.

Per ``fix-cli-skill-script-path-installed-root``: the CLI handlers used to
resolve skill scripts against the TARGET project root
(``<project_root>/skills/<name>/...``). A spoke (global / project-local
install) has no ``<project>/skills/`` ⇒ ``rddf roadmap ...`` /
``rddf deps ...`` etc. failed with "script not found" / "can't open file".

This helper resolves the CLI's OWN bundled scripts first (the package root
that owns ``_lib/``), then falls back through the documented tiers.

Tier order (fixed; locked by tests):

1. package root         ``<pkg_root>/skills/<name>/<rel>`` (and ``<pkg_root>/_lib/<rel>``)
2. project-local bundle ``<project_root>/.opencode/skills/rdd-workflow/skills/<name>/<rel>``
3. per-skill global     ``$HOME/.agents/skills/<name>/<rel>``
4. dev source           ``$RDD_WORKFLOW_SRC/skills/<name>/<rel>``

Returns ``None`` when no tier has the file; callers print a unified error
(``missing_script_error``) and return 3 — do not let it bubble to the generic
``except`` in ``__main__.py``.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

_PKG_ROOT = Path(__file__).resolve().parents[1]


def _project_root(project_root: Optional[object] = None) -> Path:
    """Resolve the target project root (explicit arg > env > git probe)."""
    if project_root is not None:
        return Path(project_root)
    env = (os.environ.get("RDDF_PROJECT_ROOT") or "").strip()
    if env:
        return Path(env)
    from _lib.cli import resolve_project_root  # lazy: avoid import cycle at module load

    return Path(resolve_project_root())


def _skill_roots(project_root: Path) -> list[Path]:
    roots: list[Path] = [_PKG_ROOT / "skills"]
    roots.append(project_root / ".opencode" / "skills" / "rdd-workflow" / "skills")
    home = os.environ.get("HOME")
    if home:
        roots.append(Path(home) / ".agents" / "skills")
    src = os.environ.get("RDD_WORKFLOW_SRC")
    if src:
        roots.append(Path(src) / "skills")
    return roots


def _lib_roots(project_root: Path) -> list[Path]:
    roots: list[Path] = [_PKG_ROOT / "_lib"]
    roots.append(project_root / ".opencode" / "skills" / "rdd-workflow" / "_lib")
    home = os.environ.get("HOME")
    if home:
        roots.append(Path(home) / ".agents" / "_lib")
    src = os.environ.get("RDD_WORKFLOW_SRC")
    if src:
        roots.append(Path(src) / "_lib")
    return roots


def resolve_skill_dir(skill_name: str, project_root: Optional[object] = None) -> Optional[Path]:
    """Return the first existing tier dir for ``skill_name``, else None."""
    for root in _skill_roots(_project_root(project_root)):
        candidate = root / skill_name
        if candidate.is_dir():
            return candidate
    return None


def resolve_skill_script(
    skill_name: str, rel: str, project_root: Optional[object] = None
) -> Optional[Path]:
    """Return the first existing tier path for ``skills/<skill_name>/<rel>``, else None."""
    for root in _skill_roots(_project_root(project_root)):
        candidate = root / skill_name / rel
        if candidate.is_file():
            return candidate
    return None


def resolve_lib_script(rel: str, project_root: Optional[object] = None) -> Optional[Path]:
    """Return the first existing tier path for ``_lib/<rel>``, else None."""
    for root in _lib_roots(_project_root(project_root)):
        candidate = root / rel
        if candidate.is_file():
            return candidate
    return None


def missing_script_error(subcommand: str, script: object) -> str:
    """Uniform stderr message when a skill script cannot be resolved (AC-6)."""
    return f"❌ {subcommand}: 脚本缺失于 {script}（安装损坏，请重跑 install.sh）"


__all__ = [
    "resolve_skill_dir",
    "resolve_skill_script",
    "resolve_lib_script",
    "missing_script_error",
]
