"""builder-handoff per-change file r/w + FileLock (per spec §6.3 + Oracle H3).

Per-change layout prevents global-file serial-write regression (per ADR-0034 §2).
"""
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from _lib.core.lock import FileLock
from _lib.core.atomic_write import atomic_write_json


def _handoff_path(project_root: str, change_name: str) -> Path:
    return Path(project_root) / ".rddf" / "state" / "builder" / f"{change_name}.json"


def _default_verifier_report_path(change_name: str) -> str:
    """Where the verifier's verdict for this change will live.

    Per consolidate-verifier-state the previous default
    (`.rddf/state/.verifier-report.json`) pointed at a file **nobody writes**
    — it was recorded in the handoff doc and never consumed. The pointer now
    names the artifact that actually exists after verification: the SHA-bound
    verdict cache inside the verifier state namespace.
    """
    return f".rddf/state/verifier/.ac-verdict-{change_name}.json"


def write_builder_handoff(
    project_root: str,
    change_name: str,
    current_phase: str = "phase-0",
    approval_status: str = "pending",
    plan_quality_status: str = "pending",
    execution_mode_decision=None,
    deps_status=None,
    worktree_path: str = "",
    branch: str = "",
    execution_status: str = "pending",
    review_status: str = "pending",
    archive_status: str = "pending",
    verifier_report_path: str = "",
    retry_count: int = 0,
    max_retries: int = 3,
    retry_history=None,
    phase_pause_history=None,
    dispatch_quick_at=None,
    dispatch_quick_outcome=None,
    dispatch_quick_review=None,
    improvement_name=None,
) -> dict:
    """Write per-change builder-handoff v1.1 (per ADR-0048, dispatch-quick fields).

    approval_status enum (per spec §6.3 + ADR-0048):
        pending | approved | rejected | deferred | revising | dispatched_to_quick

    dispatch_quick_at: ISO timestamp when P0 选项 5 触发 (per ADR-0048 §Decision 3)
    dispatch_quick_outcome: enum completed | escalated | unverified (after rdd-quick P4)
    improvement_name: ADR-0065 Decision 2 —— P0 实际解析到的 improvement 名（不带 .md）。
        一个 improvement 可派生多个 change，故来源不能只靠 change 名推导；写进 handoff
        后 revise / P2 回退重入 P0 不再丢来源。缺省不写该键（保持既有文档形状）。
    dispatch_quick_review: LLM hidden complexity check (per ADR-0049 §Decision 5)
        dict with fields:
          complexity_confirmed: simple | complex | unknown
          concerns: list[str]
          suggested_action: proceed | escalate
          reviewed_at: ISO timestamp
          data_source: absolute path of improvement file
          forced_by_user: bool (optional, true if user overrode complex warning)
    """
    if execution_mode_decision is None:
        execution_mode_decision = {}
    if deps_status is None:
        deps_status = {"blockers": [], "manual_deps": [], "cross_repo_pending": []}
    if retry_history is None:
        retry_history = []
    if phase_pause_history is None:
        phase_pause_history = []

    # ADR-0048: validate approval_status enum; backward compat: existing values allowed
    valid_approval = {"pending", "approved", "rejected", "deferred", "revising", "dispatched_to_quick"}
    if approval_status not in valid_approval:
        raise ValueError(
            f"approval_status must be one of {valid_approval}, got {approval_status!r}"
        )

    handoff = {
        "schema": "builder-handoff-v1",
        "version": 1,
        "owner": "rdd-builder",
        "change_name": change_name,
        "current_phase": current_phase,
        "approval_status": approval_status,
        "plan_quality_status": plan_quality_status,
        "execution_mode_decision": execution_mode_decision,
        "deps_status": deps_status,
        "worktree_path": worktree_path,
        "branch": branch,
        "execution_status": execution_status,
        "review_status": review_status,
        "retry_count": retry_count,
        "max_retries": max_retries,
        "retry_history": retry_history,
        "phase_pause_history": phase_pause_history,
        "archive_status": archive_status,
        "verifier_report_path": verifier_report_path or _default_verifier_report_path(change_name),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    # ADR-0065 Decision 2: 来源持久化（可选；未解析到来源时不写该键）
    if improvement_name:
        handoff["improvement_name"] = improvement_name
    # ADR-0048 §Decision 3: dispatch-quick tracking fields (optional; only set when used)
    if dispatch_quick_at is not None:
        handoff["dispatch_quick_at"] = dispatch_quick_at
    if dispatch_quick_outcome is not None:
        if dispatch_quick_outcome not in {"completed", "escalated", "unverified"}:
            raise ValueError(
                f"dispatch_quick_outcome must be completed|escalated|unverified, "
                f"got {dispatch_quick_outcome!r}"
            )
        handoff["dispatch_quick_outcome"] = dispatch_quick_outcome
    # ADR-0049 §Decision 5: LLM hidden complexity check (optional; only set when LLM review ran)
    if dispatch_quick_review is not None:
        _validate_dispatch_quick_review(dispatch_quick_review)
        handoff["dispatch_quick_review"] = dispatch_quick_review

    handoff_path = _handoff_path(project_root, change_name)
    handoff_path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(handoff_path) + ".lock", timeout=10):
        atomic_write_json(str(handoff_path), handoff)
    return handoff


def _validate_dispatch_quick_review(review) -> None:
    """Validate dispatch_quick_review schema (per ADR-0049).

    Raises ValueError on invalid fields. The review dict is mutated to
    normalize reviewed_at if absent.
    """
    if not isinstance(review, dict):
        raise ValueError(
            f"dispatch_quick_review must be dict, got {type(review).__name__}"
        )

    valid_complexity = {"simple", "complex", "unknown"}
    valid_action = {"proceed", "escalate"}

    complexity = review.get("complexity_confirmed")
    if complexity is None:
        raise ValueError(
            "dispatch_quick_review requires complexity_confirmed field "
            f"(one of {valid_complexity})"
        )
    if complexity not in valid_complexity:
        raise ValueError(
            f"dispatch_quick_review.complexity_confirmed must be one of "
            f"{valid_complexity}, got {complexity!r}"
        )

    action = review.get("suggested_action")
    if action is None:
        raise ValueError(
            "dispatch_quick_review requires suggested_action field "
            f"(one of {valid_action})"
        )
    if action not in valid_action:
        raise ValueError(
            f"dispatch_quick_review.suggested_action must be one of "
            f"{valid_action}, got {action!r}"
        )

    concerns = review.get("concerns", [])
    if not isinstance(concerns, list):
        raise ValueError(
            f"dispatch_quick_review.concerns must be list, got {type(concerns).__name__}"
        )
    for i, c in enumerate(concerns):
        if not isinstance(c, str):
            raise ValueError(
                f"dispatch_quick_review.concerns[{i}] must be str, got {type(c).__name__}"
            )

    if "reviewed_at" not in review:
        review["reviewed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")



@dataclass(frozen=True)
class ImplementationState:
    """The implementation's TRUE state (disk) vs what the handoff CLAIMS.

    ``tasks_done`` / ``tasks_total`` are counted from ``tasks.md`` on disk —
    the same counter ``rddf status`` and the verifier queue use. The handoff
    only carries a *claim* (``execution_status``), which may be a legacy
    setup-time value.

    ``inconsistent`` is the case that matters: the handoff says ``completed``
    while tasks are not all checked (the old setup step wrote exactly that).
    It is reported, never trusted.
    """

    tasks_done: int
    tasks_total: int
    handoff_status: str
    claimed_complete: bool
    actually_complete: bool
    inconsistent: bool


def implementation_state(project_root: str, change_name: str) -> ImplementationState:
    """Compute the implementation state of a change (truth from disk).

    - truth = the task counter on disk (``openspec/changes/<name>/tasks.md``);
    - the handoff contributes only its *claim* (``execution_status``);
    - a legacy handoff (written by the old setup step) claims ``completed``
      with nothing implemented ⇒ ``inconsistent=True`` ⇒ callers must not
      read it as "done".

    Never raises: a missing handoff or tasks file yields zeros.
    """
    from _lib.tasks_count import count_tasks
    from _lib.worktree_paths import authoritative_tasks_path

    tasks_path = authoritative_tasks_path(project_root, change_name)
    done = total = 0
    try:
        done, total = count_tasks(tasks_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        pass
    handoff = read_builder_handoff(project_root, change_name)
    status = str(handoff.get("execution_status") or "")
    claimed = status == "completed"
    actually = total > 0 and done == total
    return ImplementationState(
        tasks_done=done,
        tasks_total=total,
        handoff_status=status,
        claimed_complete=claimed,
        actually_complete=actually,
        inconsistent=claimed and not actually,
    )


def read_builder_handoff(project_root: str, change_name: str) -> dict:
    handoff_path = _handoff_path(project_root, change_name)
    if not handoff_path.exists():
        return {}
    with open(handoff_path) as f:
        return json.load(f)


def update_builder_handoff(
    project_root: str, change_name: str, *, touch_updated_at: bool = True, **partial
) -> dict:
    """Merge partial fields into existing handoff; auto-include required fields.

    Single-call update API that replaces the dangerous pattern of
    ``write_builder_handoff(**read_builder_handoff(...))``. Reads the
    current handoff, merges ``partial`` on top, and writes back atomically
    under FileLock. Auto-generated fields (schema, version, owner,
    updated_at) are preserved from the existing handoff or filled in
    from defaults.

    ``touch_updated_at=False`` keeps the existing ``updated_at`` value —
    for annotation-only writes (e.g. the P2.5 pre-merge visibility probe)
    that must not move the "execute finished" anchor the review-debt gate
    measures freshness against.

    Returns the merged dict.
    """
    existing = read_builder_handoff(project_root, change_name)
    merged = {**existing, **partial}
    merged.setdefault("schema", "builder-handoff-v1")
    merged.setdefault("version", 1)
    merged.setdefault("owner", "rdd-builder")
    merged.setdefault("change_name", change_name)
    if touch_updated_at or "updated_at" not in merged:
        merged["updated_at"] = datetime.now(timezone.utc).isoformat()

    handoff_path = _handoff_path(project_root, change_name)
    handoff_path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(handoff_path) + ".lock", timeout=10):
        atomic_write_json(str(handoff_path), merged)
    return merged


def remove_builder_handoff_fields(
    project_root: str,
    change_name: str,
    *fields: str,
    touch_updated_at: bool = True,
) -> dict:
    """Remove partial fields from an existing handoff (FileLock + atomic write).

    ``update_builder_handoff`` merges — it can never delete a field. Callers
    that record a transient state (e.g. the P2.5 pre-merge probe's
    ``needs_manual_merge``) need to clear it once the condition no longer
    holds. Returns the resulting dict (unchanged when nothing was removed).
    """
    existing = read_builder_handoff(project_root, change_name)
    if not existing:
        return {}
    changed = False
    for f in fields:
        if f in existing:
            existing.pop(f, None)
            changed = True
    if not changed:
        return existing
    existing.setdefault("schema", "builder-handoff-v1")
    existing.setdefault("version", 1)
    existing.setdefault("owner", "rdd-builder")
    existing.setdefault("change_name", change_name)
    if touch_updated_at or "updated_at" not in existing:
        existing["updated_at"] = datetime.now(timezone.utc).isoformat()
    handoff_path = _handoff_path(project_root, change_name)
    handoff_path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(handoff_path) + ".lock", timeout=10):
        atomic_write_json(str(handoff_path), existing)
    return existing


def increment_retry(
    project_root: str,
    change_name: str,
    to_phase: str,
    verifier_kind: str,
    verifier_exit_code: int = 1,
) -> dict:
    data = read_builder_handoff(project_root, change_name)
    data["retry_count"] = data.get("retry_count", 0) + 1
    data["current_phase"] = to_phase
    data.setdefault("retry_history", []).append({
        "from_phase": "phase-3",
        "to_phase": to_phase,
        "verifier_exit_code": verifier_exit_code,
        "verifier_kind": verifier_kind,
        "at": datetime.now(timezone.utc).isoformat(),
    })
    data.pop("change_name", None)
    data.pop("schema", None)
    data.pop("version", None)
    data.pop("owner", None)
    data.pop("updated_at", None)
    return update_builder_handoff(project_root, change_name, **data)