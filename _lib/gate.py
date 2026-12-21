"""Arch-handoff path resolver — surviving helper of the retired gate mechanism.

ADR-0068 D1 retired the phase-transition gate registration layer (check
registry, transition class, plugin registration API): it had zero production
call sites. What remains here is `_read_arch_handoff_paths`, which the loop
engine (`_lib/loop/actions.py`, `_lib/loop/detectors.py`) still calls to
resolve arch artifact paths.
"""
from __future__ import annotations

import json
from pathlib import Path


_DEFAULT_ADR_DIR = "docs/adr"
_DEFAULT_ROADMAP_PATH = "roadmap.md"
_DEFAULT_ARCHITECTURE_DIR = "docs/architecture"
_DEFAULT_ADR_PATTERN = "ADR-*.md"


def _read_arch_handoff_paths(project_root: str, *, state_root: str | None = None) -> dict:
    """Read paths from env-cache → handoff → defaults (3-level fallback).

    ``project_root`` stays the ARTIFACT root (returned paths are relative to
    it). ``state_root``, when given, is where the two state files
    (``.env-cache.json`` / ``.arch-handoff.json``) are read from — ADR-0066
    Decision 1. Keyword-only with a ``None`` default so existing single-arg
    callers (loop actions/detectors, tests) are unchanged.

    ADR-0016 Layer 3 + add-env-cache-arch-discovery extension.
    Priority chain:
      1. .rddf/state/.env-cache.json "discovered_*" fields (auto-discovered by rdd-env-check)
      2. .rddf/state/.arch-handoff.json (arch-done contract)
      3. Hardcoded v2.0 defaults

    Backward-compat: env-cache files lacking discovered_* fall through to handoff.
    Empty-string discovered_* fields are treated as missing → fall through.
    Returns dict with keys: adr_dir, roadmap_path, architecture_dir, adr_pattern.
    """
    pr = Path(project_root)
    state = Path(state_root) if state_root else pr
    env_cache = state / ".rddf" / "state" / ".env-cache.json"
    handoff = state / ".rddf" / "state" / ".arch-handoff.json"

    def _from_env_cache() -> dict | None:
        if not env_cache.exists():
            return None
        try:
            data = json.loads(env_cache.read_text())
        except (json.JSONDecodeError, OSError):
            return None
        result = {}
        for cache_key, out_key in (
            ("discovered_adr_dir", "adr_dir"),
            ("discovered_roadmap_path", "roadmap_path"),
            ("discovered_architecture_dir", "architecture_dir"),
            ("discovered_adr_pattern", "adr_pattern"),
        ):
            val = data.get(cache_key, "")
            if val:
                result[out_key] = val
        return result or None

    def _from_handoff() -> dict | None:
        if not handoff.exists():
            return None
        try:
            data = json.loads(handoff.read_text())
        except (json.JSONDecodeError, OSError):
            return None
        return {
            "adr_dir": data.get("adr_dir", _DEFAULT_ADR_DIR),
            "roadmap_path": data.get("roadmap_path", _DEFAULT_ROADMAP_PATH),
            "architecture_dir": data.get("architecture_dir", _DEFAULT_ARCHITECTURE_DIR),
            "adr_pattern": data.get("adr_pattern", _DEFAULT_ADR_PATTERN),
        }

    env_vals = _from_env_cache() or {}
    handoff_vals = _from_handoff() or {}
    defaults = {
        "adr_dir": _DEFAULT_ADR_DIR,
        "roadmap_path": _DEFAULT_ROADMAP_PATH,
        "architecture_dir": _DEFAULT_ARCHITECTURE_DIR,
        "adr_pattern": _DEFAULT_ADR_PATTERN,
    }
    return {
        k: env_vals.get(k) or handoff_vals.get(k) or defaults[k]
        for k in defaults
    }
