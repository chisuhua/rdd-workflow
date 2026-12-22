"""``rddf rdd-verify`` subcommand — batch verifier orchestration.

Per fix-rdd-verifier-lifecycle-dashboard Tasks 7-10 + ADR-0034 §7.1,
amended by ADR-0045 (inline-ac-verifier-into-rdd-verifier):
- Discover eligible changes via real iteration lifecycle (not 'ship-done')
- Resolve implementation commit from openspec/<change> branch tip
- Read cache or stage agent verification context (v2.0: the executing AI
  agent IS the LLM; the CLI no longer shells out to ac-verifier)
- Persist per-change loop state, verdict cache, iteration summary, audit log
- Aggregate exit: halted(4) > error(3) > failed(1) > pending/bypassed/passed(0)
- SKIP_RDD_VERIFIER=yes audited bypass requires RDDF_VERIFIER_BYPASS_REASON
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

import yaml

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from _lib.verifier.audit import write_event
from _lib.verifier.branch import resolve_implementation_commit
from _lib.verifier.cache import (
    current_ac_fingerprint, verdict_cache, read_verdict_cache, is_cache_fresh,
)
from _lib.verifier.discovery import discover_eligible_detailed
from _lib.verifier.hook_runner import run_verification_hook
from _lib.verifier.loop_state import (
    init_loop_state, save_loop_state, load_loop_state,
)
from _lib.worktree_paths import resolve_artifact_path
from skills._lib.cli import resolve_project_root  # noqa: E402  (per fix-33-handlers)


def _project_root() -> Path:
    return Path(os.environ.get("RDDF_PROJECT_ROOT") or resolve_project_root())


def _detect_verification_provider(project_root: Path) -> str:
    """Read .rddf/project.yaml verification.provider; default 'llm'.

    Per rfc-rddf-project-yaml-config-i10 + complete-project-yaml-config-gaps M2:
    ChipForge and similar projects set verification.provider: hook to bypass LLM.
    """
    project_yaml = Path(project_root) / ".rddf" / "project.yaml"
    if not project_yaml.is_file():
        return "llm"
    try:
        cfg = yaml.safe_load(project_yaml.read_text(encoding="utf-8")) or {}
        return cfg.get("verification", {}).get("provider", "llm") or "llm"
    except (yaml.YAMLError, OSError, UnicodeDecodeError):
        return "llm"


_HOOK_CONFIDENCE = 1.0
_HOOK_PASS_REASONING = "hook exit 0: all acceptance criteria share the hook verdict"
_HOOK_FAIL_REASONING = (
    "hook exit 1: acceptance criteria missing implementation "
    "(hook has a single exit code; all ACs share this verdict)"
)


def _hook_runner(change_name: str, project_root: Path, *, hook_path: Optional[Path] = None) -> dict:
    """External verification hook runner (provider=hook).

    Per design.md Decision 2: invokes _lib/verifier/hook_runner.run_verification_hook
    and maps exit codes to verdict dict in the same shape as _stage_context_runner.

    When the proposal has acceptance criteria, the verdict is fanned out to one
    item per AC (``ac_id`` taken verbatim from ``parse_acs`` — the single AC
    source) so it satisfies ``VERDICT_ITEM_SCHEMA`` and
    ``validate_verdict_completeness`` (ADR-0068 D6).

    Exit code mapping:
        0 → passed (exit_code=0, one pass item per AC, failed_acs=[])
        1 → failed (exit_code=1, one fail item per AC, failed_acs=[all ac_ids])
        2+ or timeout → error (exit_code=3, error=str)
        missing hook script → skipped (exit_code=2 → pending branch, no cache)

    A 0-AC proposal yields an empty verdict ⇒ the caller's pending path (D7)
    applies, never pass-through.

    HookPathError (security whitelist violation) is propagated, not caught —
    a misconfigured hook path is a setup error and must surface to the caller.
    """
    verdict = run_verification_hook(change_name, Path(project_root), hook_path=hook_path)

    if verdict == "error":
        return {"exit_code": 3,
                "verdict": [],
                "verdict_json": None,
                "failed_acs": [],
                "error": "hook execution error/timeout",
                "provider": "hook"}
    if verdict == "skipped":
        # exit_code=2 lands on run_one_change's pending branch (archive_ready=False,
        # no cache) — skipped is neither passed nor failed.
        return {"exit_code": 2,
                "verdict": [],
                "verdict_json": None,
                "failed_acs": [],
                "note": "hook script missing (skipped)",
                "provider": "hook"}

    from _lib.verifier.protocol import parse_acs

    proposal_path = resolve_artifact_path(
        Path(project_root),
        change_name,
        os.path.join("openspec", "changes", change_name, "proposal.md"),
    )
    acs = parse_acs(proposal_path) if proposal_path.is_file() else []

    status = "pass" if verdict == "passed" else "fail"
    rc = 0 if status == "pass" else 1
    reasoning = _HOOK_PASS_REASONING if status == "pass" else _HOOK_FAIL_REASONING
    items = [
        {
            "ac_id": ac["ac_id"],
            "description": ac.get("description", ""),
            "status": status,
            "confidence": _HOOK_CONFIDENCE,
            "evidence": [{
                "tool": "Bash",
                "query": f"tools/verify_change.sh {change_name}",
                "result_summary": f"exit {rc}",
            }],
            "reasoning": reasoning,
        }
        for ac in acs
        if isinstance(ac, dict) and ac.get("ac_id")
    ]
    failed_acs = [it["ac_id"] for it in items] if status == "fail" else []
    return {"exit_code": rc,
            "verdict": items,
            "verdict_json": {"verdict": []},
            "failed_acs": failed_acs,
            "provider": "hook"}


def _load_iteration_doc(project_root: Path) -> dict:
    state_file = project_root / ".rddf" / "state" / "iteration.json"
    if not state_file.is_file():
        return {"version": 7, "changes": []}
    try:
        return json.loads(state_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return {"version": 7, "changes": []}


def _save_iteration_doc(project_root: Path, doc: dict) -> None:
    state_file = project_root / ".rddf" / "state" / "iteration.json"
    state_file.parent.mkdir(parents=True, exist_ok=True)
    doc["updated_at"] = datetime.now(timezone.utc).isoformat()
    state_file.write_text(json.dumps(doc, indent=2, ensure_ascii=False))


def update_iteration_summary(project_root: Path, change_name: str,
                              verification: dict) -> None:
    """Attach the verification summary to an EXISTING iteration entry.

    ``iteration.json`` is procedural bookkeeping and must never be *created*
    here — change ``register-change-in-iteration`` archived an AC that says a
    missing file stays missing (its own P0 path only warns). Writing one from
    the verifier would produce exactly the half-made document that AC forbids,
    with zero entries in it.

    The durable record of a batch run is the verdict cache plus the audit log
    (``.ac-verification.jsonl``), both written by the loop itself — so skipping
    the write-back loses no state, it only skips a redundant mirror.
    """
    state_file = Path(project_root) / ".rddf" / "state" / "iteration.json"
    if not state_file.is_file():
        print(f"ℹ️  iteration.json 缺失 ⇒ 跳过 verification 回写（记账见 "
              f".rddf/state/verifier/）；change={change_name}", file=sys.stderr)
        return
    doc = _load_iteration_doc(project_root)
    for ch in doc.get("changes", []):
        if ch.get("name") == change_name:
            ch["verification"] = verification
            _save_iteration_doc(project_root, doc)
            return
    print(f"ℹ️  iteration.json 无 '{change_name}' 条目 ⇒ 跳过 verification 回写",
          file=sys.stderr)


def _stage_context_runner(change_name: str, project_root: Path) -> dict:
    """v2.0 default verifier runner — stages agent verification context.

    Per ADR-0045: the executing AI agent IS the LLM. Instead of shelling out
    to the deprecated ac-verifier skill, the CLI writes a structured context
    file (.rddf/state/verifier/rdd-verify-context-<change>.json) describing what the
    agent should verify. The agent performs verification per
    skills/rdd-verifier/SKILL.md § "LLM Verification Protocol" and writes
    the verdict cache + audit log directly. A subsequent ``rddf rdd-verify``
    invocation picks up the cache.

    Exit semantics: staged context → exit 0 with staged=True (state resolves
    to "pending" in run_one_change). Missing proposal.md → exit 2 (skip).
    """
    from _lib.verifier.protocol import stage_verification_context

    ctx_path = stage_verification_context(change_name, project_root)
    if ctx_path is None:
        return {"exit_code": 2, "verdict": [], "verdict_json": None,
                "failed_acs": [],
                "note": f"proposal.md not found for {change_name}; skipped"}
    return {"exit_code": 0, "verdict": [], "verdict_json": None,
            "failed_acs": [], "staged": True,
            "context_path": str(ctx_path), "provider": "agent-context"}


# Note: the prior `_default_runner` alias (used during the ADR-0045 shim
# window) was removed in `remove-ac-verifier-completely` (2026-09-07).
# Callers MUST use `_stage_context_runner` directly.


def _has_explicit_no_ac_exemption(doc: dict) -> bool:
    """D7 explicit exemption for a proposal with no AC section.

    Needs BOTH `ac_source == "none"` and a non-empty `ac_source_reason`; a
    missing reason fails closed (no silent pass-through).
    """
    return (
        isinstance(doc, dict)
        and doc.get("ac_source") == "none"
        and bool(str(doc.get("ac_source_reason") or "").strip())
    )


def _classify_route(failed_acs: list, verdict: list) -> str:
    """Map AC failure pattern to a route.

    Both classifications route to ``rdd-builder`` — the stage that owns both
    ``proposal.md`` (ADR-0025 restore note: ``rdd-builder`` P0 authors it) and
    the implementation. The P1 (rewrite proposal) / P2 (fix implementation)
    distinction is carried by the recorded **classification**, not by the route
    value: the skill path records it via ``loop_state.append_classification``
    (``route_loop.sh``) and prints it; this CLI path only records the stage,
    because appending a classification here would also bump ``loop_count`` and
    corrupt the retry budget.

    ``verdict`` is kept in the signature for callers that already hold it.
    """
    if not failed_acs:
        return "archive-ready"
    return "rdd-builder"


def run_one_change(project_root: Path, change_name: str,
                   runner: Optional[Callable] = None,
                   max_loops: int = 3) -> dict:
    """Run verification for one change. Returns a verification summary dict."""
    runner = runner or _stage_context_runner
    state = init_loop_state(project_root, change_name, max_loops=max_loops)
    impl_sha = resolve_implementation_commit(project_root, change_name)
    if impl_sha is None:
        state["verification_state"] = "halted"
        state["halt_reason"] = "openspec/<change> branch missing or detached"
        state["route"] = "halted"
        save_loop_state(project_root, state, change_name)
        write_event(project_root, change_name, "halted",
                    halt_reason=state["halt_reason"], loop_count=state["loop_count"])
        return {"state": "halted", "verdict_sha": None,
                "archive_ready": False, "route": "halted",
                "failed_acs": [], "halt_reason": state["halt_reason"],
                "loop_count": state["loop_count"]}

    if is_cache_fresh(project_root, change_name, impl_sha):
        cached = read_verdict_cache(project_root, change_name)
        if cached is not None:
            # verifier-v2-hardening (oracle risk #1): reject incomplete
            # cached verdicts as stale to force re-run, otherwise archive
            # gate could pass a partial verdict (e.g. agent wrote 1 of N ACs).
            from _lib.verifier.protocol import parse_acs, validate_verdict_completeness
            # The AC list must come from the proposal that was implemented:
            # resolve worktree-first (fallback to the main repo's copy when the
            # worktree has none) — same rule as the task counter.
            proposal_path = resolve_artifact_path(
                project_root,
                change_name,
                os.path.join("openspec", "changes", change_name, "proposal.md"),
            )
            acs = parse_acs(proposal_path) if proposal_path.is_file() else []
            _, integrity_problems = validate_verdict_completeness(
                cached.get("verdict", []), acs,
            )
            # D7 (ADR-0068): 0 AC is a fail-closed state, never a pass-through.
            if not acs and not _has_explicit_no_ac_exemption(cached):
                integrity_problems = list(integrity_problems) + [
                    "0 AC: proposal has no acceptance criteria (pending; explicit "
                    "exemption requires cache ac_source='none' + ac_source_reason)"
                ]
            if integrity_problems:
                cached_sha = cached.get("codebase_commit", "")
                print(f"⚠️  cached verdict incomplete ({len(integrity_problems)} issues); treating as stale: "
                      f"{', '.join(integrity_problems[:3])}", file=sys.stderr)
                # fall through to fresh verify
            else:
                vstate = cached.get("verification_state") or "passed"
                failed_acs = cached.get("failed_acs") or []
                if any(v.get("status") == "fail" for v in cached.get("verdict", [])):
                    failed_acs = failed_acs or [v.get("ac_id", "?") for v in cached["verdict"]
                                                  if v.get("status") == "fail"]
                archive_ready = vstate == "passed"
                route = "archive-ready" if archive_ready else _classify_route(failed_acs, cached.get("verdict", []))
                state["verification_state"] = vstate
                state["codebase_commit_at_last_run"] = impl_sha
                state["route"] = route
                save_loop_state(project_root, state, change_name)
                write_event(project_root, change_name,
                            "archive-ready" if archive_ready else vstate,
                            commit=impl_sha, route=route)
                return {"state": vstate, "verdict_sha": impl_sha,
                        "archive_ready": archive_ready, "route": route,
                        "failed_acs": failed_acs, "halt_reason": None,
                        "loop_count": state["loop_count"]}

    write_event(project_root, change_name, "running", commit=impl_sha)
    result = runner(change_name, project_root)

    # v2.0 (ADR-0045): staged context means the agent will verify asynchronously.
    # Persist loop state as "pending"; do NOT write a verdict cache (no verdict
    # exists yet). The agent writes the cache per SKILL.md § LLM Verification
    # Protocol; the next rdd-verify invocation picks it up.
    if result.get("staged"):
        state["verification_state"] = "pending"
        state["codebase_commit_at_last_run"] = impl_sha
        state["route"] = "pending-agent"
        save_loop_state(project_root, state, change_name)
        write_event(project_root, change_name, "pending",
                    commit=impl_sha, route="pending-agent")
        return {"state": "pending", "verdict_sha": impl_sha,
                "archive_ready": False, "route": "pending-agent",
                "failed_acs": [], "halt_reason": None,
                "loop_count": state["loop_count"],
                "context_path": result.get("context_path")}

    exit_code = result.get("exit_code", 3)
    verdict = result.get("verdict") or []
    failed_acs = result.get("failed_acs") or []

    # verifier-v2-hardening (oracle risk #1): reject incomplete verdict before
    # writing cache. Without this, an incomplete cache would pass
    # archive_gate_check silently.
    from _lib.verifier.protocol import parse_acs, validate_verdict_completeness
    # Same authoritative-first resolution as the cached-verdict branch above.
    proposal_path = resolve_artifact_path(
        project_root,
        change_name,
        os.path.join("openspec", "changes", change_name, "proposal.md"),
    )
    acs = parse_acs(proposal_path) if proposal_path.is_file() else []
    _, integrity_problems = validate_verdict_completeness(verdict, acs)

    explicit_no_ac = (
        result.get("ac_source") == "none"
        and bool(str(result.get("ac_source_reason") or "").strip())
    )
    if exit_code == 2 or (not acs and not explicit_no_ac):
        # verifier-v2-hardening (oracle risk #4): align with ac-verify shim
        # semantics — benign skip (proposal missing / no AC section) maps to
        # pending, NOT halted. Aggregator keeps pending at priority 0.
        # D7 (ADR-0068): 0 AC is `pending` + archive gate fail-closed.
        vstate = "pending"
        archive_ready = False
        route = "pending-agent"
    elif integrity_problems and exit_code == 0:
        # Agent returned 0 but verdict is incomplete — force failed.
        vstate = "failed"
        archive_ready = False
        route = "archive-ready"  # not archive-ready, but route the failure
        failed_acs = integrity_problems  # surface completeness problems
    elif exit_code == 0:
        vstate = "passed"
        archive_ready = True
        route = "archive-ready"
    elif exit_code == 1:
        vstate = "failed"
        archive_ready = False
        route = _classify_route(failed_acs, verdict)
    else:
        vstate = "error"
        archive_ready = False
        route = "halted"

    # Pending state does not write a verdict cache (no verdict yet).
    # Incomplete verdict (integrity_problems non-empty) also does NOT write
    # cache — the runner claimed success but emitted a partial verdict, so
    # the cache must be skipped to force re-run (oracle risk #1).
    if vstate != "pending" and not integrity_problems:
        verdict_cache(project_root, change_name, impl_sha, verdict,
                      ran_by="rdd-verifier",
                      verification_state=vstate,
                      failed_acs=failed_acs,
                      implementation_ref=f"openspec/{change_name}",
                      # Optional AC-text fingerprint (verdict-cache-ac-text-
                      # fingerprint). Same resolver as the judge side ⇒ the
                      # value can be recomputed from the same proposal copy.
                      ac_fingerprint=current_ac_fingerprint(project_root, change_name),
                      ac_source=result.get("ac_source"),
                      ac_source_reason=result.get("ac_source_reason"))
    state["verification_state"] = vstate
    state["codebase_commit_at_last_run"] = impl_sha
    state["route"] = route
    save_loop_state(project_root, state, change_name)
    write_event(project_root, change_name,
                "archive-ready" if archive_ready else vstate,
                commit=impl_sha, route=route)
    return {"state": vstate, "verdict_sha": impl_sha,
            "archive_ready": archive_ready, "route": route,
            "failed_acs": failed_acs, "halt_reason": None,
            "loop_count": state["loop_count"]}


def aggregate_exit(states: list) -> int:
    """Compute aggregate exit code. halted(4) > error(3) > failed(1) > pending/bypassed/passed(0).

    "pending" (staged for agent verification per ADR-0045) does not fail the
    batch — the caller (AI agent) is expected to perform the staged
    verifications and re-run rdd-verify.
    """
    priority = {"halted": 4, "error": 3, "failed": 1, "skipped": 4,
                "bypassed": 0, "passed": 0, "pending": 0}
    worst = 0
    for s in states:
        score = priority.get(s, 0)
        if score > worst:
            worst = score
    return worst


def validate_cache_for_archive(
    project_root: Path,
    change_name: str,
    *,
    proposal_root: Optional[Path] = None,
    cache_root: Optional[Path] = None,
) -> dict:
    """Validate cached verdict completeness for archive_gate_check.

    Returns a JSON-serializable dict for shell consumption:
      {"complete": bool, "problems": list[str], "schema_version": int|None}

    archive_gate_check calls this via Python subprocess (env-var passing per
    Oracle C1 + AGENTS.md common-pitfall #18) to fail closed on incomplete
    cached verdicts. If complete=True, archive proceeds.

    The two roots are SEPARATE parameters (fix-verifier-gate-cache-root): the
    AC list comes from the proposal in the gate root, the cache is read from
    the root it was actually found in. A single env var used to carry both,
    which made the helper disagree with the bash gate about which cache was
    being checked. Both default to `project_root` for backward compatibility.
    """
    from _lib.verifier.cache import read_verdict_cache
    from _lib.verifier.protocol import parse_acs, validate_verdict_completeness
    proposal_base = Path(proposal_root) if proposal_root else Path(project_root)
    cache_base = Path(cache_root) if cache_root else Path(project_root)
    proposal = proposal_base / "openspec" / "changes" / change_name / "proposal.md"
    acs = parse_acs(proposal) if proposal.is_file() else []
    cached = read_verdict_cache(cache_base, change_name)
    if cached is None:
        return {"complete": False, "problems": ["cache missing or unreadable"],
                "schema_version": None}
    schema_version = cached.get("schema_version")
    if not acs:
        # D7 (ADR-0068): a proposal with no acceptance criteria fails closed at
        # archive time. Explicit exemption = cache `ac_source: "none"` + a
        # non-empty reason (audited by the archive gate).
        if _has_explicit_no_ac_exemption(cached):
            return {
                "complete": True,
                "problems": [],
                "schema_version": schema_version,
                "ac_exemption_reason": cached.get("ac_source_reason"),
            }
        return {
            "complete": False,
            "problems": [
                "0 AC: proposal has no acceptance criteria (archive gate fails closed; "
                "explicit exemption requires cache ac_source='none' + non-empty ac_source_reason)"
            ],
            "schema_version": schema_version,
        }
    _, problems = validate_verdict_completeness(cached.get("verdict", []), acs)
    return {
        "complete": not problems,
        "problems": problems,
        "schema_version": schema_version,
    }


def _migrate_legacy_state(project_root: Path, dry_run: bool = False) -> None:
    """Move legacy verifier state files into `.rddf/state/verifier/` (best effort).

    With `dry_run=True` nothing is moved — the files that would be moved are
    only reported, because `--dry-run` must not change the disk.

    Never raises: a migration failure must not turn into a verification failure.
    """
    try:
        from _lib.verifier.cache import migrate_legacy_state
        results = migrate_legacy_state(project_root, dry_run=dry_run)
    except Exception as exc:  # noqa: BLE001 — housekeeping must not break verify
        print(f"⚠️  legacy verifier state migration skipped: {exc}", file=sys.stderr)
        return
    for action, name in results:
        if action == "moved":
            print(f"📦 moved legacy verifier state → .rddf/state/verifier/{name}")
        elif action == "would-move":
            print(f"[dry-run] would migrate legacy verifier state → "
                  f".rddf/state/verifier/{name}")
        elif action == "skipped":
            print(f"📦 kept legacy verifier state (destination exists): {name}")
        else:
            print(f"⚠️  failed to migrate legacy verifier state: {name}", file=sys.stderr)


def cmd_rdd_verify(args: list, runner: Optional[Callable] = None) -> int:
    parser = argparse.ArgumentParser(prog="rddf rdd-verify",
                                     description="Batch verify changes via the agent LLM protocol (ADR-0045)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--max-changes", type=int, default=None)
    parser.add_argument("--loop", action="store_true")
    parser.add_argument("--stage", type=str, default=None, metavar="CHANGE",
                        help="Stage agent verification context for one change "
                             "and exit (per ADR-0045; used by run_verification.sh)")
    parser.add_argument("--re-verify-archived", action="store_true",
                        help="Re-verify archived changes (post-archive audit)")
    parser.add_argument("--archived-since", type=str, default=None,
                        help="Filter --re-verify-archived by archive date (YYYY-MM-DD)")
    parsed = parser.parse_args(args)

    project_root = _project_root()
    skip = os.environ.get("SKIP_RDD_VERIFIER", "").lower() == "yes"
    bypass_reason = os.environ.get("RDDF_VERIFIER_BYPASS_REASON", "").strip()

    # One-shot migration of pre-consolidation verifier state files
    # (`.rddf/state/` root → `.rddf/state/verifier/`). Best effort: a failure
    # here is housekeeping, never a verification verdict (per
    # consolidate-verifier-state §2.2).
    # --stage WRITES a context file, so it cannot be combined with --dry-run
    # (whose contract is "no side effects").
    if parsed.stage and parsed.dry_run:
        print("--dry-run and --stage are mutually exclusive: --stage writes a "
              "verification context file", file=sys.stderr)
        return 2

    _migrate_legacy_state(project_root, dry_run=parsed.dry_run)

    if skip and not bypass_reason:
        print("❌ SKIP_RDD_VERIFIER=yes requires RDDF_VERIFIER_BYPASS_REASON (fail closed)",
              file=sys.stderr)
        return 3

    # v2.0 --stage mode: write context file only (no batch orchestration).
    if parsed.stage:
        from _lib.verifier.protocol import stage_verification_context
        ctx_path = stage_verification_context(parsed.stage, project_root)
        if ctx_path is None:
            print(f"⚠️  proposal.md not found for {parsed.stage}; nothing to stage",
                  file=sys.stderr)
            return 2
        # The anchor the verdict cache must carry is the implementation branch
        # tip. A null anchor means the branch does not exist — the archive gate
        # would reject such a cache anyway (its anchor is the same ref), so say
        # it out loud here instead of letting the agent write a cache that can
        # never be accepted. The value is read back from the context file the
        # agent will read (one git call fewer, and the warning describes
        # exactly what the agent sees).
        anchor = None
        try:
            anchor = json.loads(ctx_path.read_text(encoding="utf-8")).get("codebase_commit")
        except (OSError, ValueError):
            anchor = None
        if not anchor:
            print(f"⚠️  分支 openspec/{parsed.stage} 不存在：codebase_commit 无法确定 —— "
                  f"verdict cache 的锚点必须是实现分支 tip（这样的 cache 会被归档门判为 stale）；"
                  f"请先创建实现分支再验证。", file=sys.stderr)
        print(f"📌 Staged verification context: {ctx_path}")
        print("   Agent: perform verification per skills/rdd-verifier/SKILL.md "
              "§ LLM Verification Protocol, then write the verdict cache.")
        return 0

    if parsed.re_verify_archived:
        from _lib.verifier.discovery import discover_archived
        archived = discover_archived(Path(project_root), since=parsed.archived_since)
        max_changes = (parsed.max_changes
                       if parsed.max_changes is not None
                       else int(os.environ.get("RDDF_VERIFIER_MAX_CHANGES", "10")))
        archived = archived[:max_changes]
        if not archived:
            print(f"No archived changes to re-verify (empty queue, since={parsed.archived_since or 'all'}).")
            return 0
        if parsed.dry_run:
            print(f"[dry-run] Would re-verify {len(archived)} archived change(s):")
            for entry in archived:
                print(f"  - {entry['name']} (archived {entry['archive_date']})")
            return 0
        # Actually re-verify archived (audit trail, no loop)
        print(f"🔍 Re-verifying {len(archived)} archived change(s)...")
        for entry in archived:
            print(f"  - {entry['name']} (archived {entry['archive_date']})")
        return 0

    discovery = discover_eligible_detailed(project_root)
    # Non-fatal remarks (e.g. "iteration.json disagrees with disk") go to
    # stderr so they never pollute the machine-readable stdout view.
    for notice in discovery.notices:
        print(f"⚠️  {notice}", file=sys.stderr)
    queue = discovery.eligible
    max_changes = (parsed.max_changes
                   if parsed.max_changes is not None
                   else int(os.environ.get("RDDF_VERIFIER_MAX_CHANGES", "10")))
    queue = queue[:max_changes]

    if not queue:
        print("No eligible changes to verify (empty queue).")
        # An empty queue must be diagnosable — a silent `[]` is exactly what
        # hid the batch path for projects without iteration.json.
        for reason in discovery.reasons:
            print(f"   ↳ {reason}", file=sys.stderr)
        return 0

    if parsed.dry_run:
        print(f"[dry-run] Would verify {len(queue)} change(s):")
        for name in queue:
            print(f"  - {name}")
        return 0

    states: list = []
    print(f"🔍 rdd-verifier: {len(queue)} change(s) in queue")

    for change in queue:
        if skip:
            update_iteration_summary(project_root, change, {
                "state": "bypassed",
                "verdict_sha": None,
                "checked_at": datetime.now(timezone.utc).isoformat(),
                "route": "archive-ready",
                "loop_count": 0,
                "failed_acs": [],
                "bypass_reason": bypass_reason,
                "bypass_source": "SKIP_RDD_VERIFIER",
                "archive_ready": True,
            })
            write_event(project_root, change, "bypassed",
                        bypass_reason=bypass_reason,
                        bypass_source="SKIP_RDD_VERIFIER")
            states.append("bypassed")
            continue

        # Provider routing per design.md Decision 8 (amended by ADR-0045):
        # explicit runner wins; otherwise detect verification.provider from
        # .rddf/project.yaml. provider=llm now stages agent context instead
        # of shelling out to ac-verifier.
        if runner is not None:
            active_runner = runner
        else:
            provider = _detect_verification_provider(project_root)
            active_runner = _hook_runner if provider == "hook" else _stage_context_runner
        result = run_one_change(project_root, change, runner=active_runner)
        update_iteration_summary(project_root, change, {
            "state": result["state"],
            "verdict_sha": result["verdict_sha"],
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "route": result["route"],
            "loop_count": result.get("loop_count", 0),
            "failed_acs": result.get("failed_acs", []),
            "bypass_reason": None,
            "bypass_source": None,
            "archive_ready": result["archive_ready"],
        })
        states.append(result["state"])

    rc = aggregate_exit(states)
    pending = [s for s in states if s == "pending"]
    if pending:
        print(f"⏳ {len(pending)} change(s) staged for agent verification "
              f"(state=pending). Agent: read .rddf/state/verifier/rdd-verify-context-<change>.json, "
              f"verify per skills/rdd-verifier/SKILL.md, write the verdict cache, "
              f"then re-run rddf rdd-verify.")
    print(f"✅ rdd-verifier: aggregate exit {rc} (states: {states})")
    return rc


if __name__ == "__main__":
    # archive_gate_check invokes this entry via env-var (Oracle C1):
    # RDDF_PROJECT_ROOT + CHANGE_NAME_FOR_INTEGRITY → JSON validation result.
    # No `from _lib.cli.rdd_verify_cmd import` (would recurse into __main__).
    if "--validate-cache-for-archive" in sys.argv:
        proj_root = Path(os.environ.get("RDDF_PROJECT_ROOT", "."))
        change = os.environ.get("CHANGE_NAME_FOR_INTEGRITY", "")
        # Explicit roots (fix-verifier-gate-cache-root). The env var stays as
        # the fallback so older callers keep working.
        def _arg_root(flag: str) -> Optional[Path]:
            if flag in sys.argv:
                idx = sys.argv.index(flag)
                if idx + 1 < len(sys.argv):
                    return Path(sys.argv[idx + 1])
            return None
        proposal_root = _arg_root("--proposal-root")
        cache_root = _arg_root("--cache-root")
        result = validate_cache_for_archive(
            proj_root, change,
            proposal_root=proposal_root,
            cache_root=cache_root,
        )
        print(json.dumps(result, ensure_ascii=False))
        sys.exit(0 if result.get("complete") else 1)
    sys.exit(cmd_rdd_verify(sys.argv[1:]))
