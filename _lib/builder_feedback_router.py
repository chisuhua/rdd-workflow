"""Builder feedback routing to .planner-feedback.json (per spec §3.5.2, batch 4)."""
import json
import os
from pathlib import Path

from _lib.core.lock import FileLock
from _lib.core.atomic_write import atomic_write_json


def route_feedback(
    feedback_entry: dict,
    project_root: str,
    accept_builder_source: bool = True,
    current_change=None,
) -> dict:
    should_promote = (
        feedback_entry.get("kind") == "ac-fail"
        and accept_builder_source
        and (current_change is None or feedback_entry.get("ref_change") == current_change)
    )
    if should_promote:
        _append_to_planner_feedback(project_root, feedback_entry)
    return {
        "feedback_id": feedback_entry.get("feedback_id"),
        "routed_to_planner_feedback": should_promote,
        "routed_at": __import__("datetime").datetime.utcnow().isoformat(),
    }


def _append_to_planner_feedback(project_root: str, feedback_entry: dict) -> None:
    """Append a builder-sourced entry as a legal FeedbackEntry.

    The old body hand-built a dict (extra `from_builder` key, no fingerprint,
    no computed_from, `open_info += 1` ignoring severity).  That entry could
    not be constructed as FeedbackEntry ⇒ compute_planner_feedback raised
    KeyError on the next recompute and `rddf arch feedback` tracebacked.
    """
    from datetime import datetime, timezone

    from _lib.planner_feedback import (
        FeedbackEntry,
        _current_adr_fingerprint,
        _current_arch_handoff_revision,
        _current_codebase_commit,
        _current_planner_state_revision,
        _safe_summary,
        compute_fingerprint,
    )

    planner_feedback_path = Path(project_root) / ".rddf" / "state" / ".planner-feedback.json"
    planner_feedback_path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(planner_feedback_path) + ".lock", timeout=10):
        if planner_feedback_path.exists():
            data = json.loads(planner_feedback_path.read_text())
        else:
            data = {
                "schema": "planner-feedback-v1",
                "version": 1,
                "owner": "rdd-planner",
                "feedbacks": [],
                "summary": {},
            }
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        proposal = feedback_entry.get("proposal", "") or ""
        ref_change = feedback_entry.get("ref_change", "") or "?"
        fingerprint = compute_fingerprint(
            kind="ac-fail",
            proposal=proposal,
            theme="",
            related_adr_ids=[],
            reason=f"builder_source:{ref_change}",
        )
        entries = data.setdefault("feedbacks", [])
        for existing in entries:
            if existing.get("fingerprint") == fingerprint:
                existing["last_seen_at"] = now
                break
        else:
            entry = FeedbackEntry(
                feedback_id=feedback_entry.get("feedback_id") or f"fb-{now}",
                kind=feedback_entry.get("kind", "ac-fail"),
                severity=feedback_entry.get("severity", "critical"),
                status="open",
                fingerprint=fingerprint,
                proposal=proposal,
                theme="",
                related_adr_ids=[],
                message=f"[from_builder:{ref_change}] {feedback_entry.get('message', '')}",
                suggested_action="review the referenced change and decide on the ADR",
                created_at=now,
                last_seen_at=now,
                acknowledged_at=None,
                resolved_at=None,
                resolved_by=None,
                dismissed_at=None,
                dismissed_by=None,
                computed_from={
                    "state_revision": _current_planner_state_revision(project_root),
                    "arch_handoff_revision": _current_arch_handoff_revision(project_root),
                    "codebase_commit": _current_codebase_commit(project_root),
                    "adr_fingerprint": _current_adr_fingerprint(project_root),
                },
            )
            entries.append(dict(entry.__dict__))
        summary, _skipped = _safe_summary(entries)
        data["summary"] = summary
        atomic_write_json(str(planner_feedback_path), data)