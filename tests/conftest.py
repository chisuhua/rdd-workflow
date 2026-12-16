"""Pytest configuration: ensure the project root is on sys.path.

Tests under tests/unit/ import from `skills._lib.*`, `skills._lib.core.*`,
and `skills._lib.loop.*`. Because there is no `skills/__init__.py` and
`skills` is not an installed package, pytest must locate the `skills`
directory on sys.path. The project root (parent of this `tests/` directory)
is added so that `import skills._lib.xxx` resolves to `<repo_root>/lib/xxx.py`,
`import skills._lib.core.xxx` resolves to `…/_lib/core/xxx.py`, and
`import skills._lib.loop.xxx` resolves to `…/_lib/loop/xxx.py`.

Phase 3 (skills-reorg-phase3-core): _lib/ reorganized into core/ (6 runtime
kernel modules) + loop/ (15 v2.0 loop engine modules). Top-level cross-cutting
modules stay at _lib/. Import paths now use skills._lib.core.xxx and
skills._lib.loop.xxx in addition to skills._lib.xxx.
"""
import sys
import types
import os
from pathlib import Path

import pytest

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_PROJECT_ROOT_STR = str(_PROJECT_ROOT)

if _PROJECT_ROOT_STR not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT_STR)

# Phase 2 dash-bridge: map skills.<underscore> to skills/<dash>/ directories
_DASH_SKILLS = [
    ("rdd-arch", "rdd_arch"),
    ("rddf-session", "rddf_session"),
    ("cross-repo-protocol", "cross_repo_protocol"),
]

for _dash, _us in _DASH_SKILLS:
    for _level in ("", ".scripts"):
        _mod_name = f"skills.{_us}{_level}"
        if _mod_name not in sys.modules:
            _mod = types.ModuleType(_mod_name)
            _level_dir = _level.lstrip(".") if _level else _level
            _mod.__path__ = [os.path.join(_PROJECT_ROOT_STR, "skills", _dash, _level_dir) if _level_dir else os.path.join(_PROJECT_ROOT_STR, "skills", _dash)]
            sys.modules[_mod_name] = _mod

# skills._lib backward-compat routing with submodule identity-merge (P1-1b).
#
# The canonical implementation lives at repo-root `_lib/`; legacy
# `skills/_lib/X.py` are 4-line shims that do
# `sys.modules[__name__] = _lib.X` so `skills._lib.X is _lib.X` is True.
#
# `skills._lib` is a SEPARATE package (not identity-merged at package level)
# because merging packages would route `import _lib.X` through the shim and
# trigger a recursive placeholder import. Using a separate package with
# `__path__ = [_lib, skills/_lib]` lets canonical `_lib/X.py` load first
# when no shim exists; the shim is the fallback that merges identity.
if "skills._lib" not in sys.modules:
    _lib_mod = types.ModuleType("skills._lib")
    # PREpend skills/_lib/ so identity-merge shims run FIRST for the 10
    # P1-1a migrated modules; canonical `_lib/X.py` is the fallback for
    # modules without a shim. After the shim runs, sys.modules[skills._lib.X]
    # is replaced with sys.modules[_lib.X], achieving identity equality.
    _lib_mod.__path__ = [
        os.path.join(_PROJECT_ROOT_STR, "skills", "_lib"),
        os.path.join(_PROJECT_ROOT_STR, "_lib"),
    ]
    _lib_mod.__file__ = os.path.join(_PROJECT_ROOT_STR, "_lib", "__init__.py")
    sys.modules["skills._lib"] = _lib_mod


@pytest.fixture(autouse=True)
def _restore_rddf_project_root():
    """Snapshot / restore RDDF_PROJECT_ROOT around every test.

    ``_lib/cli/__main__.py::main()`` writes the resolved root into
    ``os.environ["RDDF_PROJECT_ROOT"]``; without this guard one test's temp
    project root would stick around for the next test in the same process
    (e.g. ``test_cli_all_subcommands.py``'s per-param ``main()`` calls).
    """
    had = "RDDF_PROJECT_ROOT" in os.environ
    previous = os.environ.get("RDDF_PROJECT_ROOT")
    yield
    if had:
        os.environ["RDDF_PROJECT_ROOT"] = previous
    else:
        os.environ.pop("RDDF_PROJECT_ROOT", None)
