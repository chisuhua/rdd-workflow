"""SHA-fingerprint verdict cache for rdd-verifier (v2 schema).

Per fix-rdd-verifier-lifecycle-dashboard Task 3 + ADR-0034 §7.2:
- Avoids double LLM calls when archive_gate_check runs after rdd-verifier
- v2 schema adds verification_state, failed_acs, schema_version, implementation_ref, source
- Backward compat: v1 entries are read but not upgraded

Cache file: `.rddf/state/verifier/.ac-verdict-<change>.json` (gitignored).

Per consolidate-verifier-state: `.rddf/state/verifier/` is the single namespace
for verifier state. `verdict_cache_path()` below is the ONLY place that spells
the cache path; every other module calls it.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from _lib.worktree_paths import resolve_artifact_path

SCHEMA_VERSION_V1 = 1
SCHEMA_VERSION_V2 = 2
SCHEMA_VERSION_V3 = 3
_SCHEMA_VERSION = SCHEMA_VERSION_V3

# Migration strategy (ADR-0068 D7, `align-gate-at-archive`):
#   * v3 is the write format (adds optional `ac_source` / `ac_source_reason`).
#   * v2 caches stay READABLE — a v2 cache has no `ac_source` field and is
#     treated as `ac_source="proposal"` (the historical meaning). This keeps
#     in-flight / archived caches from being silently locked out by the bump;
#     only the 0-AC fail-closed rule can reject them (which is the intended
#     new gate behaviour for proposals without acceptance criteria).
#   * v1 / missing / unknown schema_version still fail closed (returns None),
#     matching `verifier-v2-hardening` (oracle risk #5).
_READABLE_SCHEMA_VERSIONS = (SCHEMA_VERSION_V2, SCHEMA_VERSION_V3)

# Verifier state namespace (per consolidate-verifier-state / ADR-0034 amendment).
VERIFIER_STATE_DIRNAME = "verifier"


def verdict_cache_path(root: Path, change_name: str) -> Path:
    """Canonical verdict cache path — the single definition point.

    `root` is the caller's project root. Callers that need the *main* repository
    root (archive gate, worktree mode) MUST pass their own root: this function
    resolves no repository root of its own.
    """
    return (Path(root) / ".rddf" / "state" / VERIFIER_STATE_DIRNAME
            / f".ac-verdict-{change_name}.json")


def legacy_verdict_cache_path(root: Path, change_name: str) -> Path:
    """Pre-consolidation cache path (`.rddf/state/.ac-verdict-<change>.json`)."""
    return Path(root) / ".rddf" / "state" / f".ac-verdict-{change_name}.json"


def _cache_path(project_root: Path, change_name: str) -> Path:
    # Kept for backward compatibility (tests import this name); the path
    # expression itself now lives in verdict_cache_path().
    return verdict_cache_path(project_root, change_name)


def audit_log_path(root: Path) -> Path:
    """Canonical shared verification audit log path."""
    return (Path(root) / ".rddf" / "state" / VERIFIER_STATE_DIRNAME
            / ".ac-verification.jsonl")


def blocked_audit_log_path(root: Path) -> Path:
    """Canonical halted-verification audit log path."""
    return (Path(root) / ".rddf" / "state" / VERIFIER_STATE_DIRNAME
            / ".ac-verifier-blocked.jsonl")


def verify_context_path(root: Path, change_name: str) -> Path:
    """Canonical staged verification context path."""
    return (Path(root) / ".rddf" / "state" / VERIFIER_STATE_DIRNAME
            / f"rdd-verify-context-{change_name}.json")


def cache_key(
    change_name: str,
    project_root: Path,
    *,
    provider: str = "llm",
    hook_path: Optional[Path] = None,
) -> str:
    """Compute SHA256 content-derived cache key for a verification verdict.

    Per complete-project-yaml-config-gaps M2 Task 2.4 + spec.md
    'verifier-cache-hook-key' requirement: keys differ across providers
    to prevent cross-provider cache poisoning (e.g. LLM cached verdict
    must not be reused when user switches verification.provider: hook).

    Args:
        change_name: OpenSpec change name.
        project_root: Absolute project root path.
        provider: Verification provider ('llm' or 'hook'). Defaults to 'llm'.
        hook_path: Required when provider='hook' to scope cache by command.

    Returns:
        SHA256 hex digest (64 chars) of canonical JSON payload.
    """
    payload = {
        "change": change_name,
        "root": str(Path(project_root).resolve()),
        "provider": provider,
    }
    if provider == "hook":
        resolved = str(Path(hook_path).resolve()) if hook_path else ""
        payload["hook"] = resolved
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode("utf-8")
    ).hexdigest()


def verdict_cache(
    project_root: Path,
    change_name: str,
    codebase_commit: str,
    verdict: list,
    ran_by: str,
    *,
    verification_state: Optional[str] = None,
    failed_acs: Optional[list] = None,
    implementation_ref: Optional[str] = None,
    ac_fingerprint: Optional[str] = None,
    ac_source: Optional[str] = None,
    ac_source_reason: Optional[str] = None,
) -> Path:
    """Write verdict cache v2 for a change.

    Args:
        project_root: Path to project root (must contain .rddf/state/).
        change_name: OpenSpec change name.
        codebase_commit: git SHA at the time of verification.
        verdict: list of verdict items from ac-verifier.
        ran_by: "rdd-verifier" or "archive_gate_check".
        verification_state: optional state string.
        failed_acs: optional list of failed AC IDs.
        implementation_ref: optional implementation branch reference.
        ac_fingerprint: optional AC-text fingerprint (see
            ``verdict-cache-ac-text-fingerprint``). **Optional on purpose**:
            a cache without one is "unknown", never "stale" — that is the
            storm guard for the ~100 existing caches.

    Returns:
        Path to the written cache file.
    """
    path = _cache_path(Path(project_root), change_name)
    path.parent.mkdir(parents=True, exist_ok=True)

    doc = {
        "schema_version": _SCHEMA_VERSION,
        "version": _SCHEMA_VERSION,
        "change": change_name,
        "codebase_commit": codebase_commit,
        "verdict": verdict,
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "ran_by": ran_by,
        "source": ran_by,
        "verification_state": verification_state,
        "failed_acs": failed_acs or [],
        "implementation_ref": implementation_ref,
        # v3: where the AC set came from. `"proposal"` (default) = parse_acs over
        # proposal.md; `"none"` = explicit 0-AC exemption (requires a reason).
        "ac_source": ac_source or "proposal",
    }
    if ac_source_reason:
        doc["ac_source_reason"] = ac_source_reason
    if ac_fingerprint:
        # Optional field ⇒ only written when it is known. Its ABSENCE must
        # never be read as "the AC text changed" (storm guard).
        doc["ac_fingerprint"] = ac_fingerprint
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False))
    return path


def read_verdict_cache(project_root: Path, change_name: str) -> Optional[dict]:
    """Read verdict cache. Returns None if missing or corrupt.

    verifier-v2-hardening (oracle risk #5): returns None when schema_version
    is missing, == 1 (ac-verifier era, deprecated by ADR-0034, superseded
    by ADR-0045), or unknown. This is fail-closed — readers must treat the
    cache as unusable and re-run `rddf rdd-verify` to populate a v2 cache.
    """
    path = _cache_path(Path(project_root), change_name)
    if not path.is_file():
        return None
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return None
    sv = doc.get("schema_version")
    if sv not in _READABLE_SCHEMA_VERSIONS:
        # Fail closed: unknown / legacy / missing schema_version.
        return None
    return doc


def current_ac_fingerprint(project_root: Path, change_name: str) -> Optional[str]:
    """The AC-text fingerprint of the change's **current** proposal.

    The proposal is resolved with :func:`resolve_artifact_path` — the SAME
    resolver the verification path uses (worktree first, main repo as the
    fallback) ⇒ the fingerprint is computed and judged against the same copy
    (no second path-building rule).

    ``None`` means "unknown" (no proposal, no AC section) ⇒ the freshness
    check must NOT read it as "the AC text changed".
    """
    # Imported here, not at module level: ``protocol`` imports this module.
    from _lib.verifier.protocol import ac_text_fingerprint

    proposal = resolve_artifact_path(
        Path(project_root),
        change_name,
        os.path.join("openspec", "changes", change_name, "proposal.md"),
    )
    if not proposal.is_file():
        return None
    return ac_text_fingerprint(proposal)


def _ac_fingerprint_agrees(
    project_root: Path, change_name: str, cached: dict
) -> bool:
    """Do the cached and the current AC fingerprints agree?

    Storm guards (``verdict-cache-ac-text-fingerprint``) — the strictness may
    ONLY ever apply when BOTH sides are known:

    - a cache without a fingerprint ⇒ unknown ⇒ agree (never stale);
    - a proposal whose fingerprint cannot be computed ⇒ unknown ⇒ agree;
    - two known but different fingerprints ⇒ stale.
    """
    cached_fp = cached.get("ac_fingerprint")
    if not isinstance(cached_fp, str) or not cached_fp.strip():
        return True
    current_fp = current_ac_fingerprint(project_root, change_name)
    if not current_fp:
        return True
    return cached_fp == current_fp


def is_cache_fresh(project_root: Path, change_name: str, current_commit: str) -> bool:
    """Check if cached verdict matches current codebase commit.

    Freshness has TWO independent conditions:

    1. the cached ``codebase_commit`` == the implementation branch tip;
    2. the AC **text** fingerprint (optional) — compared ONLY when both sides
       carry one. A missing fingerprint is "unknown", never "stale"
       (``verdict-cache-ac-text-fingerprint``).

    Returns False if cache is missing, corrupt, or stale.
    """
    cached = read_verdict_cache(project_root, change_name)
    if cached is None:
        return False
    if cached.get("codebase_commit") != current_commit:
        return False
    return _ac_fingerprint_agrees(project_root, change_name, cached)


def cache_has_failed_ac(project_root: Path, change_name: str) -> bool:
    """True if cached verdict contains a failing AC."""
    cached = read_verdict_cache(project_root, change_name)
    if cached is None:
        return False
    failed = cached.get("failed_acs") or []
    if failed:
        return True
    for v in cached.get("verdict", []) or []:
        if v.get("status") == "fail":
            return True
    return False


# ── One-shot migration (per consolidate-verifier-state) ─────────────────────
# Pre-consolidation, four kinds of verifier state lived directly under
# `.rddf/state/`. They now live under `.rddf/state/verifier/`. The migration is
# explicit (not a dual-path read fallback) so that exactly ONE path is in play
# afterwards — a dual-path read would let the bash archive gate and the python
# reader disagree about whether a cache exists.
_LEGACY_EXACT_NAMES = (
    ".ac-verification.jsonl",
    ".ac-verifier-blocked.jsonl",
)
_LEGACY_GLOBS = (
    ".ac-verdict-*.json",
    "rdd-verify-context-*.json",
)


def migrate_legacy_state(
    project_root: Path, dry_run: bool = False
) -> list[tuple[str, str]]:
    """Move pre-consolidation verifier state files into `.rddf/state/verifier/`.

    Returns a list of `(action, filename)` tuples where action is one of
    `moved` / `skipped` / `failed` / `would-move`.

    With `dry_run=True` nothing is written: the files that WOULD be moved are
    reported as `would-move`. `--dry-run` must have no side effects.

    Conservative rules (mirroring the legacy `.verifier-loop.json` migration):
      - an existing destination is never overwritten (`skipped`);
      - each file is handled independently — one failure never aborts the rest
        and never raises (`failed`);
      - missing files are not reported.
    """
    state_dir = Path(project_root) / ".rddf" / "state"
    target_dir = state_dir / VERIFIER_STATE_DIRNAME
    if not state_dir.is_dir():
        return []

    candidates: list[Path] = []
    for name in _LEGACY_EXACT_NAMES:
        candidates.append(state_dir / name)
    for pattern in _LEGACY_GLOBS:
        candidates.extend(sorted(state_dir.glob(pattern)))

    results: list[tuple[str, str]] = []
    for src in candidates:
        if not src.is_file():
            continue
        dest = target_dir / src.name
        if dest.exists():
            results.append(("skipped", src.name))
            continue
        if dry_run:
            results.append(("would-move", src.name))
            continue
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))
            results.append(("moved", src.name))
        except OSError:
            results.append(("failed", src.name))
    return results


def implementation_commit_for(project_root: Path, change_name: str) -> Optional[str]:
    """The **implementation commit** of `change_name` — the openspec branch tip.

    Per ADR-0064 the implementation commit IS the ``openspec/<change>`` branch
    tip, and the verifier's verdict cache stores exactly that value in
    ``codebase_commit`` (its freshness check compares it against
    ``git rev-parse openspec/<change>``). The cache therefore outlives the
    branch (the branch is deleted at archive time) ⇒ it is the one source
    both archive entry points can read to get the *same* value.

    Returns ``None`` when there is no usable cache, or it carries no commit —
    the caller then omits the field rather than writing a fake value. Never
    raises.
    """
    cached = read_verdict_cache(project_root, change_name)
    if not isinstance(cached, dict):
        return None
    commit = cached.get("codebase_commit")
    if not isinstance(commit, str) or not commit.strip():
        return None
    return commit.strip()
