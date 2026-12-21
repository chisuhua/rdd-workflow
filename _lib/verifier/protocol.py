"""LLM Verification Protocol data layer for rdd-verifier v2.0.

Per ADR-0045 (inline-ac-verifier-into-rdd-verifier) + change verifier-v2-hardening
(oracle follow-up, ses_f8610cbf6ffeVLcEjlRw3s2COt):
- AC extraction rules migrated from skills/ac-verifier/scripts/ac_verifier.py
  (parse_acs) so the protocol lives in the verifier data layer, not in the
  deprecated ac-verifier skill.
- build_verification_context() stages a JSON context file that the executing
  AI agent reads before performing verification per
  skills/rdd-verifier/SKILL.md § "LLM Verification Protocol".
- validate_verdict_completeness() enforces verdict-length-equals-AC-count
  (P1 fix per oracle risk #1; without this, agent writing [AC-1 pass] for a
  5-AC proposal silently passes archive_gate_check).

The executing AI agent IS the LLM (v2.0 core design decision). This module
only prepares structured inputs; it never invokes an LLM.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from _lib.verifier.branch import resolve_implementation_commit
from _lib.verifier.cache import (
    audit_log_path, verdict_cache_path, verify_context_path,
)
from _lib.worktree_paths import resolve_artifact_path

# Section header (Chinese + English variants) — identical to ac_verifier.py
# so caches and fixtures remain interoperable during the shim window.
# The heading may carry a parenthesised annotation — `rdd-quick` syncs its AC
# segment under `## Acceptance (from rdd-quick plan)`. Requiring an exact
# heading made that segment invisible to this parser, so the bridge wrote ACs
# no consumer read. Optional suffix keeps every previously accepted form valid.
_AC_SECTION_HEADERS = re.compile(
    r"^##\s+(?:验收标准|Acceptance Criteria|Acceptance)(?:\s*\([^)]*\))?\s*$",
    re.MULTILINE,
)
_SECTION_END = re.compile(r"^##\s+", re.MULTILINE)
_BULLET_LINE = re.compile(r"^- (?:\[([ x])\]\s+)?(.+)$")
# Table-form AC rows: `| AC-1 | description |`. Only rows whose first cell is
# an explicit `AC-N` identifier are treated as acceptance criteria — the
# header row (`| AC | 描述 |`) and the separator row (`|----|------|`) are
# skipped, so a table without explicit AC numbering contributes nothing.
_TABLE_ROW = re.compile(r"^\|(.+)\|$")
_AC_ID_CELL = re.compile(r"^AC-(\d+)$", re.IGNORECASE)

# Reasoning keywords the agent MUST embed in verdict reasoning so that
# _lib/verifier/classify.py::classify_failure continues to work unchanged.
DRIFT_KEYWORDS = ("exists but", "discrepan", "mismatch", "differs from ac")
GAP_KEYWORDS = ("not implement", "missing", "absent", "todo: implement")

# Verdict item schema (verifier-v2-hardening Phase 2: strict per oracle risk #2).
# Per ADR-0045 + SKILL.md § LLM Verification Protocol Step 3:
# - evidence non-empty (≥1 tool-call record per AC)
# - reasoning non-empty (mandatory explanation)
# - status enum unchanged
VERDICT_ITEM_SCHEMA = {
    "type": "object",
    "required": ["ac_id", "status", "confidence", "reasoning"],
    "properties": {
        "ac_id": {"type": "string", "pattern": r"^AC-\d+$"},
        "description": {"type": "string"},
        "status": {"enum": ["pass", "fail", "partial"]},
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "evidence": {"type": "array", "minItems": 1},
        "reasoning": {"type": "string", "minLength": 1},
    },
}
VERDICT_SCHEMA = {"type": "array", "items": VERDICT_ITEM_SCHEMA}

CONTEXT_SCHEMA_VERSION = 1


def parse_acs(proposal_path: Path) -> list[dict]:
    """Extract AC entries from `## 验收标准` / `## Acceptance Criteria` section.

    Returns list of {ac_id: 'AC-N', description: str, has_checkbox: bool}.
    Empty list if section missing or has no AC entries.

    Two authoring styles are supported:
      - bullet: `- description` / `- [ ] description` / `- [x] description`
        → ids are assigned sequentially (AC-1, AC-2, ...)
      - table: `| AC-1 | description |`
        → ids are taken verbatim from the first column so the numbering
          authored in the proposal is preserved.

    Behavior-identical to skills/ac-verifier/scripts/ac_verifier.py::parse_acs
    for bullet-style proposals (kept in sync during the ac-verifier shim
    window; ac-verifier is the copy scheduled for removal, this module is
    canonical). Table-style rows are an extension beyond that legacy parser.
    """
    proposal_path = Path(proposal_path)
    if not proposal_path.is_file():
        return []
    text = proposal_path.read_text(encoding="utf-8")

    section_match = _AC_SECTION_HEADERS.search(text)
    if not section_match:
        return []

    section_start = section_match.end()
    section_end_match = _SECTION_END.search(text, pos=section_start)
    section_end = section_end_match.start() if section_end_match else len(text)
    section_text = text[section_start:section_end]

    acs: list[dict] = []
    seen_ids: set[str] = set()
    seq = 0
    for line in section_text.splitlines():
        stripped = line.strip()
        m = _BULLET_LINE.match(stripped)
        if m:
            seq += 1
            marker = m.group(1)
            description = m.group(2).strip()
            ac_id = f"AC-{seq}"
            if ac_id in seen_ids:
                continue
            seen_ids.add(ac_id)
            acs.append({
                "ac_id": ac_id,
                "description": description,
                "has_checkbox": marker in (" ", "x"),
            })
            continue
        # Table form: `| AC-1 | description |` — the AC id is taken verbatim
        # from the first cell so the numbering authored in the proposal is
        # preserved (sequential renumbering would silently shift ids).
        tm = _TABLE_ROW.match(stripped)
        if tm:
            cells = [c.strip() for c in tm.group(1).split("|")]
            if len(cells) >= 2:
                idm = _AC_ID_CELL.match(cells[0])
                if idm:
                    description = " ".join(c for c in cells[1:] if c)
                    if not description:
                        continue
                    ac_id = f"AC-{int(idm.group(1))}"
                    if ac_id in seen_ids:
                        continue
                    seen_ids.add(ac_id)
                    acs.append({
                        "ac_id": ac_id,
                        "description": description,
                        "has_checkbox": False,
                    })
    return acs


def ac_text_fingerprint(proposal_path: Path) -> Optional[str]:
    """sha256 of the proposal's **AC text** — path-independent.

    Per improvement ``verdict-cache-ac-text-fingerprint``: a verdict must be
    able to prove it judged *that* AC text, not merely *that* code. The
    fingerprint is derived from :func:`parse_acs` — the single AC parser —
    over the normalized ``(ac_id, description)`` pairs.

    **Path-independent by construction**: only the AC text enters the hash,
    so the same AC text under ``openspec/changes/<name>/`` and under
    ``archive/<date>-<name>/`` yields the same value (otherwise archiving
    would invalidate every verdict).

    Returns ``None`` when the proposal has no AC section ⇒ "unknown", which
    the freshness check treats as *not stale* (never a storm).
    """
    return fingerprint_from_acs(parse_acs(proposal_path))


def fingerprint_from_acs(acs: list[dict]) -> Optional[str]:
    """sha256 over the normalized ``(ac_id, description)`` pairs of ``acs``.

    The single fingerprint definition point — :func:`ac_text_fingerprint`
    and the cache writer both go through it, so the value can never drift
    between the write side and the judge side.
    """
    if not acs:
        return None
    payload = "\n".join(
        f"{ac.get('ac_id', '')}\t{' '.join(str(ac.get('description', '')).split())}"
        for ac in acs
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_verification_context(
    change_name: str,
    project_root: Path,
    *,
    codebase_commit: Optional[str] = None,
) -> Optional[dict]:
    """Build the agent verification context doc for one change.

    Returns None when proposal.md is missing (caller maps to exit 2/skip
    semantics at the CLI layer).
    """
    project_root = Path(project_root)
    # The AC list comes from the proposal that was implemented — worktree
    # first, main repo as the fallback (see ``_lib/worktree_paths``).
    proposal_path = resolve_artifact_path(
        project_root, change_name, f"openspec/changes/{change_name}/proposal.md"
    )
    if not proposal_path.is_file():
        return None
    acs = parse_acs(proposal_path)
    # The AC-text fingerprint travels WITH the context so the agent copies it
    # into the verdict cache verbatim (no second derivation, no hand-typed
    # hash). It is optional: a cache without it is "unknown", never stale.
    ac_fingerprint = fingerprint_from_acs(acs)
    if codebase_commit is None:
        # The anchor the archive gate compares against is the implementation
        # BRANCH TIP (``openspec/<change>``), not HEAD: on the tracked=false
        # path the main repo has just been switched to the default branch, so
        # HEAD != branch tip and a HEAD value is rejected as stale
        # (``_lib/archive.sh`` resolves the same ref). When the branch does
        # not exist the value stays None on purpose — the gate refuses such a
        # change anyway, and a HEAD value could never pass it.
        codebase_commit = resolve_implementation_commit(project_root, change_name)
    return {
        "schema_version": CONTEXT_SCHEMA_VERSION,
        "change": change_name,
        "proposal_path": str(proposal_path),
        "codebase_commit": codebase_commit,
        "ac_count": len(acs),
        "acs": acs,
        "ac_fingerprint": ac_fingerprint,
        "cache_path": str(verdict_cache_path(project_root, change_name)),
        "audit_log_path": str(audit_log_path(project_root)),
        "expected_verdict_schema": VERDICT_SCHEMA,
        "reasoning_keywords": {
            "drift": list(DRIFT_KEYWORDS),
            "gap": list(GAP_KEYWORDS),
            "note": ("Embed at least one drift/gap keyword in the reasoning field "
                     "of failed ACs so classify_failure routes correctly. "
                     "Ambiguous failures default to implementation_gap."),
        },
        "instruction": (
            "Perform verification per skills/rdd-verifier/SKILL.md § "
            "'LLM Verification Protocol'. For each AC: collect at least one "
            "tool-call evidence, cross-reference against implementation, emit "
            "verdict JSON array (length == ac_count), write cache_path (schema "
            "v2) and append audit_log_path (JSONL). "
            "codebase_commit is the implementation branch tip "
            "(git rev-parse --verify --quiet openspec/<change>) — copy it "
            "into the verdict cache verbatim; if it is null the branch does "
            "not exist, so do not write a cache (the archive gate rejects "
            "such a change either way). ac_fingerprint is this context's AC "
            "text fingerprint — copy it into the verdict cache verbatim too "
            "(it is optional; a cache without it is treated as 'unknown', "
            "never as stale)."
        ),
        "staged_at": datetime.now(timezone.utc).isoformat(),
        "staged_by": "rdd-verifier-v2",
    }


def stage_verification_context(
    change_name: str,
    project_root: Path,
    *,
    codebase_commit: Optional[str] = None,
) -> Optional[Path]:
    """Write the context doc to .rddf/state/verifier/rdd-verify-context-<change>.json.

    Returns the written path, or None when proposal.md is missing.

    Atomic write (verifier-v2-hardening Phase 5 / oracle risk #5): temp file +
    rename prevents interleaving when two processes stage the same change
    concurrently. POSIX `Path.replace` is atomic on the same filesystem.
    """
    doc = build_verification_context(
        change_name, project_root, codebase_commit=codebase_commit,
    )
    if doc is None:
        return None
    out = verify_context_path(project_root, change_name)
    out.parent.mkdir(parents=True, exist_ok=True)
    # Atomic: write to temp, then rename. Concurrent stagings can race on the
    # write but only one rename will land as the final file content.
    tmp = out.with_suffix(out.suffix + ".tmp")
    tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False))
    tmp.replace(out)
    return out


def validate_verdict_items(items: list) -> tuple[list, list]:
    """Best-effort schema check of a verdict array.

    Returns (valid_items, problems) where problems is a list of
    "<ac_id>: <reason>" strings. Never raises — invalid entries are
    treated as fail by the caller (SKILL.md § Step 3 hard constraints).

    Per oracle risk #2 (verifier-v2-hardening Phase 2): enforces evidence
    non-empty (≥1 tool-call record per AC) and, for fail/partial status,
    reasoning MUST contain at least one drift/gap keyword so that
    _lib/verifier/classify.py::classify_failure routes correctly.
    Pass status does not require keyword (passes don't route).
    """
    problems: list[str] = []
    valid: list = []
    if not isinstance(items, list):
        return [], ["verdict: not a JSON array"]
    structural_only = False
    try:
        import jsonschema
        from jsonschema.exceptions import ValidationError as _JsonschemaError

        for idx, item in enumerate(items):
            try:
                jsonschema.validate(item, VERDICT_ITEM_SCHEMA)
                valid.append(item)
            except _JsonschemaError as e:
                ac_id = item.get("ac_id", f"index-{idx}") if isinstance(item, dict) else f"index-{idx}"
                problems.append(f"{ac_id}: {e.message}")
                # keep the item; caller downgrades to fail
                valid.append(item)
    except ImportError:
        structural_only = True
        # jsonschema not installed — structural checks only (oracle risk #5:
        # never silently accept; the warning is appended at the end so the
        # caller is informed the strict schema was bypassed).
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                problems.append(f"index-{idx}: not an object")
                continue
            if not re.match(r"^AC-\d+$", str(item.get("ac_id", ""))):
                problems.append(f"{item.get('ac_id', f'index-{idx}')}: bad ac_id")
            if item.get("status") not in ("pass", "fail", "partial"):
                problems.append(f"{item.get('ac_id', f'index-{idx}')}: invalid status")
            valid.append(item)

    # Enforce semantic constraints beyond schema: pass/partial need ≥1 evidence;
    # fail/partial need reasoning with at least one drift/gap keyword.
    # (pass does not require keyword; partial and fail do for routing.)
    for item in valid:
        if not isinstance(item, dict):
            continue
        ac_id = item.get("ac_id", "?")
        status = item.get("status")
        evidence = item.get("evidence") or []
        reasoning = (item.get("reasoning") or "").lower()
        if not isinstance(evidence, list) or len(evidence) < 1:
            problems.append(f"{ac_id}: evidence empty (requires ≥1 tool-call record)")
        if status in ("fail", "partial"):
            kw_match = any(kw in reasoning for kw in DRIFT_KEYWORDS) or \
                       any(kw in reasoning for kw in GAP_KEYWORDS)
            if not kw_match:
                problems.append(
                    f"{ac_id}: {status} reasoning must contain a drift/gap keyword"
                )

    if structural_only:
        problems.append(
            "schema validator unavailable; structural-only check applied"
        )
    return valid, problems


def validate_verdict_completeness(
    verdict: list, acs: list
) -> tuple[list, list]:
    """Enforce verdict array covers exactly the proposal's AC set (P1 oracle risk #1).

    Returns (valid_items, problems). Empty problems list means the verdict is
    complete: length matches len(acs), every AC is covered exactly once with
    no missing/unknown/duplicate ac_id entries.

    Without this guard, an agent that emits [AC-1 pass] for a 5-AC proposal
    silently passes is_cache_fresh and is consumed by archive_gate_check. This
    function closes that silent-corruption gap.
    """
    problems: list[str] = []
    if not isinstance(verdict, list):
        return [], ["verdict: not a JSON array"]
    expected_ids = [ac["ac_id"] for ac in acs if isinstance(ac, dict)]
    expected_set = set(expected_ids)
    seen_ids: list[str] = []
    for item in verdict:
        if not isinstance(item, dict):
            continue
        ac_id = item.get("ac_id")
        if not isinstance(ac_id, str) or not re.match(r"^AC-\d+$", ac_id):
            continue
        seen_ids.append(ac_id)
    seen_set = set(seen_ids)
    missing = expected_set - seen_set
    for ac_id in sorted(missing):
        problems.append(f"missing {ac_id}")
    unknown = seen_set - expected_set
    for ac_id in sorted(unknown):
        problems.append(f"{ac_id}: unknown ac_id")
    seen_counts: dict[str, int] = {}
    for ac_id in seen_ids:
        seen_counts[ac_id] = seen_counts.get(ac_id, 0) + 1
    for ac_id, count in sorted(seen_counts.items()):
        if count > 1:
            problems.append(f"{ac_id}: duplicate ac_id ({count}x)")
    return verdict, problems
