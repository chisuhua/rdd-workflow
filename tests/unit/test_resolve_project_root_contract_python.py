"""Verify Python project_root resolution impls satisfy contract invariants.

Per consolidate-resolve-project-root-helpers (P3):
    Tests 3 invariants across 2 Python impls = 6 parametrize cases:
    - skills._lib._python_resolve_project_root.resolve_project_root (skill wrapper)
    - _lib.cli.__main__.resolve_project_root (CLI dispatcher)

Invariants (per _lib/_resolve_project_root_contract.yaml):
    - invariant_env_override: RDDF_PROJECT_ROOT env var wins
    - invariant_git_probe: in git repo → canonical root (main repo root for a
      main repo AND for a linked worktree; the submodule's own root inside a
      submodule) — NOT the raw `git rev-parse --show-toplevel` output
    - invariant_cwd_fallback: non-git → cwd as-is

Note: invariant_function_signature (return type str) is implicit in
the return value checks below; if a future impl returns non-str, the
equality assertions will fail.

Implementation note: We call the functions directly (not via subprocess)
because the wrapper triggers a circular import in fresh interpreters
(via skills/_lib/cli/__init__.py shim — pre-existing issue, see
add-skill-layer-resolve-project-root-helper). Direct calls work fine
in the test process where modules are already loaded.

Expected value: the canonical root, derived by a **test-side independent**
implementation (tests/unit/_canonical_root.py) — the expectation must not come
from the code under test. `REPO_DIR` is the checkout this file lives in (a
linked worktree when the suite runs inside one); `PROJECT_ROOT` is its
canonical root (the main repo root). See fix-worktree-root-resolver-contract.
"""
from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _canonical_root import canonical_root  # noqa: E402

# The checkout this test file lives in (main repo OR linked worktree).
REPO_DIR = Path(__file__).resolve().parents[2]
# The canonical root of that checkout (main repo root; worktree-normalized).
PROJECT_ROOT = canonical_root(REPO_DIR)


# Resolve the 2 Python impls under test.
# Note: return a callable that, when invoked, calls the impl's
# resolve_project_root() — not the function itself.
def _resolve_wrapper():
    """skill layer wrapper (shipped commit 281423d)."""
    mod = importlib.import_module("skills._lib._python_resolve_project_root")
    return mod.resolve_project_root()


def _resolve_cli():
    """CLI dispatcher resolver (per ADR-0033)."""
    mod = importlib.import_module("_lib.cli.__main__")
    return mod.resolve_project_root()


IMPLS = [
    ("skill_wrapper", _resolve_wrapper),
    ("cli_dispatcher", _resolve_cli),
]


@pytest.fixture(autouse=True)
def _isolate_rddf_env_and_cwd(monkeypatch):
    """Strip RDDF_PROJECT_ROOT (avoid leakage from earlier tests via
    cli_main.main()'s os.environ.setdefault at _lib/cli/__main__.py:203)
    and snapshot cwd (restore after each test).
    """
    monkeypatch.delenv("RDDF_PROJECT_ROOT", raising=False)
    monkeypatch.chdir(REPO_DIR)


# ---------------------------------------------------------------------------
# invariant_env_override
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("impl_name,resolve_fn", IMPLS[:1])  # only skill_wrapper
def test_invariant_env_override_wins_when_rddf_set(impl_name, resolve_fn):
    """Contract: if RDDF_PROJECT_ROOT env var set and non-empty, return it.

    Applies to bash_helper and python_wrapper (skill layer).
    NOTE: python_cli dispatcher does NOT honor this invariant — see
    test_python_cli_does_not_honor_env_override for the layer-specific
    exception documented in the contract.
    """
    with mock.patch.dict(os.environ, {"RDDF_PROJECT_ROOT": "/explicit/override"}, clear=False):
        assert resolve_fn() == "/explicit/override"


def test_python_cli_does_not_honor_env_override():
    """Layer-specific exception (per contract): CLI dispatcher does NOT
    honor RDDF_PROJECT_ROOT env var by default. Callers must set env var
    before invoking if override is needed (e.g. _lib.cli.__main__.py:203
    setdefault at cli_main.main() entry does this for the CLI itself).
    """
    with mock.patch.dict(os.environ, {"RDDF_PROJECT_ROOT": "/explicit/override"}, clear=False):
        result = _resolve_cli()
        # CLI dispatcher falls through to git probe (returning PROJECT_ROOT).
        # This is documented behavior per consolidate-resolve-project-root-helpers.
        assert result == str(PROJECT_ROOT)


@pytest.mark.parametrize("impl_name,resolve_fn", IMPLS)
def test_invariant_env_override_empty_falls_through(impl_name, resolve_fn):
    """Contract: empty string falls through to git probe (truthy check)."""
    with mock.patch.dict(os.environ, {"RDDF_PROJECT_ROOT": ""}, clear=False):
        # When in git repo (we are in the checkout per autouse fixture),
        # should return the canonical root not "".
        assert resolve_fn() == str(PROJECT_ROOT)


# ---------------------------------------------------------------------------
# invariant_git_probe
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("impl_name,resolve_fn", IMPLS)
def test_invariant_git_probe_returns_canonical_root_when_in_repo(impl_name, resolve_fn):
    """Contract: env var unset AND cwd in git repo → canonical root.

    The canonical root is the main repo root — for a main repo **and** for a
    linked worktree (ADR-0033). It is NOT the raw `git rev-parse --show-toplevel`
    output when the cwd is a linked worktree.
    """
    # autouse fixture sets cwd=REPO_DIR (the checkout, possibly a worktree)
    assert resolve_fn() == str(PROJECT_ROOT)


# ---------------------------------------------------------------------------
# invariant_cwd_fallback
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("impl_name,resolve_fn", IMPLS)
def test_invariant_cwd_fallback_returns_cwd_when_no_git(
    impl_name, resolve_fn, monkeypatch, tmp_path
):
    """Contract: env var unset AND cwd NOT in git repo → cwd as-is.

    The fallback dir comes from tmp_path (never a git repo). A hardcoded /tmp
    is not safe: on CI / in a worktree it may well be inside a git repo.
    monkeypatch.chdir controls the cwd and restores it afterwards (a raw chdir
    leaks the cwd if the assert fails).
    """
    outside = tmp_path / "not-a-repo"
    outside.mkdir()
    with mock.patch.dict(os.environ, {}, clear=False):
        monkeypatch.chdir(outside)
        assert resolve_fn() == str(outside)


# ---------------------------------------------------------------------------
# invariant_function_signature (implicit via return value checks above)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("impl_name,resolve_fn", IMPLS)
def test_invariant_returns_str_type(impl_name, resolve_fn):
    """Contract: returns absolute path string."""
    result = resolve_fn()
    assert isinstance(result, str), f"{impl_name} returned non-str: {type(result)}"
    assert result.startswith("/"), f"{impl_name} returned non-absolute: {result!r}"