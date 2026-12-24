"""planner-handoff.json v1 read/write/validate (per spec §3.3 + §6.1 + ADR-0048).

Env-var pattern (Oracle C1): receives PROJECT_ROOT, PROPOSALS_READY,
PROPOSALS_APPROVED_COUNT, FEATURES_ACTIVE, CURRENT_SPRINT, AWAITING_BUILDER,
RECOMMENDED_ROUTE, ACTIVE_OBJECTIVES_JSON via env vars.

v1.2 (per add-objective-aware-planner, 2026-09-22): added active_objectives
field (optional, defaults to []). rdd-planner LLM reads this at stage entry
to recommend next tasks based on each objective's §10 next_sprint_candidates.
Prompt-not-auto: planner suggests candidate → user runs add-improve HARD-GATE
manually (per objective D5 role boundary).

v1.1 (per ADR-0048, 2026-09-09): added recommended_route as REQUIRED field,
consumed by rdd-builder P0 dispatch-quick decision (option 5).

v1.0 (per fix-v4-rdd-planner-scope-over-assignment): proposals_authored →
proposals_ready rename.

Backward compat: coexists with .planner-state.json (Stage 2) and
.planner-feedback.json (ADR-0042). Each file has its own FileLock.

KNOWN LIMITATION (per 2026-09-09 audit): write/read do NOT use FileLock +
atomic_write (unlike planner_state.py and planner_feedback.py). Single-writer
in current usage (planner_stage_exit.sh) but should be hardened before
concurrent calls. Tracked as separate fix.
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from _lib.core.atomic_write import atomic_write_json


def write_planner_handoff(
    project_root: str,
    proposals_ready: list,
    proposals_approved_count: int,
    features_active: list,
    current_sprint: str,
    awaiting_builder: list | None = None,
    recommended_route: str = "unknown",
    active_objectives: list | None = None,
    planner_complete_at: str | None = None,
) -> dict:
    """Write .planner-handoff.json v1.2 with REQUIRED recommended_route +
    optional active_objectives.

    Args:
        project_root: absolute path to project root
        proposals_ready: list of proposal names ready for builder
        proposals_approved_count: integer count
        features_active: list of feature names
        current_sprint: e.g. "sprint-2026-09"
        awaiting_builder: list of change names waiting for builder P0
        recommended_route: enum "simple"|"complex"|"unknown" (per ADR-0048 §Decision 2)
                          Default "unknown" means planner has not computed advisory;
                          caller (planner_stage_exit.sh) should pass computed value.
        active_objectives: list of objective dicts (id/priority/status/review_by/
                          theme/next_sprint_candidates). Defaults to []. Per
                          add-objective-aware-planner, planner_stage_exit.sh reads
                          .rddf/roadmap/objectives/*.md and serializes here for LLM
                          consumption at stage entry.
        planner_complete_at: explicit event timestamp to preserve (e.g. on an
                          explicit refresh, the completion event must not be
                          rewritten to now). Defaults to the current UTC time.
    """
    # Write-side self-heal (ruling 2026-12-06): a change that is already in the
    # `archived` terminal state must NOT land in the handoff — neither list may
    # keep offering it as a candidate. The criterion stays "the change is
    # archived" (one source of truth); the archive side prunes, this side only
    # heals what the archive side could not reach.
    archived = _archived_change_names(project_root)
    ready = [n for n in list(proposals_ready) if n not in archived]
    waiting = [n for n in list(awaiting_builder or []) if n not in archived]

    handoff = {
        "schema": "planner-handoff-v1",
        "version": 1,
        "owner": "rdd-planner",
        "planner_complete_at": planner_complete_at or datetime.now(timezone.utc).isoformat(),
        "current_sprint": current_sprint,
        "proposals_ready": ready,
        "proposals_approved_count": proposals_approved_count,
        "features_active": list(features_active),
        "awaiting_builder": waiting,
        "recommended_route": recommended_route,
        "active_objectives": list(active_objectives or []),
    }
    state_dir = Path(project_root) / ".rddf" / "state"
    state_dir.mkdir(parents=True, exist_ok=True)
    handoff_path = state_dir / ".planner-handoff.json"
    atomic_write_json(handoff_path, handoff, indent=2)
    return handoff


def read_planner_handoff(project_root: str) -> dict:
    handoff_path = Path(project_root) / ".rddf" / "state" / ".planner-handoff.json"
    if not handoff_path.exists():
        return {}
    with open(handoff_path) as f:
        return json.load(f)


def prune_change_from_handoff(project_root: str, change_name: str) -> bool:
    """Remove ``change_name`` from **both** lists of ``.planner-handoff.json``.

    Called **after a successful archive**: the change is no longer "waiting for
    builder" (it must not invite a re-run of P0) and no longer a "proposal ready
    for approval" (it must not be recommended as a candidate).

    Ruling (own-planner-handoff-archive-prune, 2026-12-06): the **archive side
    is the single implementation** of the ``proposals_ready`` cleanup — one
    function prunes both lists, so the criterion stays "the change is archived"
    (single source of truth). The planner write side only performs a one-time
    self-heal; the read side does NOT filter.

    Contract:
      * **both lists converge** — no "half pruned, half left";
      * **exact string match** — pruning ``demo`` never touches ``demo-2``/``DEMO``;
      * **idempotent** — pruning an absent name is a no-op (returns False);
      * **never raises** — a missing / corrupt / unwritable file is a no-op
        (the archive itself must not fail because of a bookkeeping file);
      * **atomic** — the file is replaced via ``os.replace`` so a concurrent
        reader never sees a half-written document.

    Returns:
        True when the file was rewritten (the name was present), else False.
    """
    if not change_name:
        return False
    handoff_path = Path(project_root) / ".rddf" / "state" / ".planner-handoff.json"
    if not handoff_path.is_file():
        return False
    try:
        with open(handoff_path) as f:
            doc = json.load(f)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return False
    if not isinstance(doc, dict):
        return False
    changed = False
    for key in ("awaiting_builder", "proposals_ready"):
        values = doc.get(key)
        if not isinstance(values, list) or change_name not in values:
            continue
        doc[key] = [n for n in values if n != change_name]
        changed = True
    if not changed:
        return False
    try:
        tmp_path = handoff_path.with_name(handoff_path.name + ".tmp")
        with open(tmp_path, "w") as f:
            json.dump(doc, f, indent=2)
        os.replace(tmp_path, handoff_path)
    except OSError:
        try:
            tmp_path.unlink()
        except OSError:
            pass
        return False
    return True


#: Change statuses that mean "this change reached its terminal state".
#: The iteration schema also allows ``archived_partial`` — a partially archived
#: change is no longer an actionable candidate either, so both count.
_ARCHIVED_STATUSES = ("archived", "archived_partial")


def _archived_change_names(project_root: str) -> set[str]:
    """Names of changes already in a terminal archived state.

    Source of truth = ``.rddf/state/iteration.json`` (``status`` in
    ``_ARCHIVED_STATUSES``: ``archived`` / ``archived_partial`` — the iteration
    schema allows both, and neither is an actionable candidate).

    A missing / corrupt / unexpected file yields an empty set: the self-heal
    must never make a write fail (bookkeeping must not break the workflow).
    """
    path = Path(project_root) / ".rddf" / "state" / "iteration.json"
    try:
        with open(path) as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return set()
    if not isinstance(data, dict):
        return set()
    changes = data.get("changes")
    if not isinstance(changes, list):
        return set()
    return {
        c.get("name")
        for c in changes
        if isinstance(c, dict)
        and c.get("status") in _ARCHIVED_STATUSES
        and isinstance(c.get("name"), str)
    }


if __name__ == "__main__":
    project_root = os.environ.get("PROJECT_ROOT", os.getcwd())
    proposals_ready = [p for p in os.environ.get("PROPOSALS_READY", "").split(",") if p.strip()]
    proposals_approved_count = int(os.environ.get("PROPOSALS_APPROVED_COUNT", "0"))
    features_active = [p for p in os.environ.get("FEATURES_ACTIVE", "").split(",") if p.strip()]
    awaiting_builder = [p for p in os.environ.get("AWAITING_BUILDER", "").split(",") if p.strip()]
    current_sprint = os.environ.get("CURRENT_SPRINT", f"sprint-{datetime.now().strftime('%Y-%m')}")
    recommended_route = os.environ.get("RECOMMENDED_ROUTE", "unknown")
    if recommended_route not in {"simple", "complex", "unknown"}:
        raise ValueError(f"RECOMMENDED_ROUTE must be simple|complex|unknown, got {recommended_route!r}")
    # v1.2: optional ACTIVE_OBJECTIVES_JSON (JSON-encoded list of objective dicts)
    raw_objectives = os.environ.get("ACTIVE_OBJECTIVES_JSON", "")
    if raw_objectives.strip():
        try:
            active_objectives = json.loads(raw_objectives)
            if not isinstance(active_objectives, list):
                raise ValueError(f"ACTIVE_OBJECTIVES_JSON must be a JSON array, got {type(active_objectives).__name__}")
        except json.JSONDecodeError as exc:
            raise ValueError(f"ACTIVE_OBJECTIVES_JSON parse error: {exc}") from exc
    else:
        active_objectives = []
    result = write_planner_handoff(
        project_root, proposals_ready, proposals_approved_count,
        features_active, current_sprint, awaiting_builder,
        recommended_route=recommended_route,
        active_objectives=active_objectives,
    )
    print(f"planner-handoff v1.2 written: {result['planner_complete_at']} (recommended_route={result['recommended_route']}, active_objectives={len(result['active_objectives'])})")