"""Stage 3 Change 2: persistent planner review-task storage.

Owner: rdd-planner. Read by rdd-arch Phase 1 + rddf planner feedback CLI.

Per ADR-0042: this is an INDEPENDENT file (not embedded in .arch-handoff.json)
to maintain ADR-0028 role boundaries — planner owns, arch consumes.

Schema: planner-feedback-v1 (see _lib/schemas/planner_feedback_schema.json)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from _lib.core.atomic_write import atomic_write_json
from _lib.core.lock import FileLock

__all__ = [
    "FeedbackEntry",
    "compute_fingerprint",
    "compute_summary",
    "compute_planner_feedback",
    "read_planner_feedback",
    "read_planner_feedback_unlocked",
    "write_planner_feedback",
    "acknowledge_feedback",
    "resolve_feedback",
    "dismiss_feedback",
    "prune_resolved_feedback",
    "FILENAME",
    "LOCK_FILENAME",
]

FILENAME = ".planner-feedback.json"
LOCK_FILENAME = ".planner-feedback.json.lock"

VALID_KINDS = {"unmapped_proposal", "coverage_gap", "adr_drift", "roadmap_staleness", "ac-fail"}
VALID_SEVERITIES = {"critical", "warning", "info"}
VALID_STATUSES = {"open", "acknowledged", "resolved", "dismissed"}


@dataclass
class FeedbackEntry:
    feedback_id: str
    kind: str
    severity: str
    status: str
    fingerprint: str
    proposal: str
    theme: str
    related_adr_ids: List[str]
    message: str
    suggested_action: str
    created_at: str
    last_seen_at: str
    acknowledged_at: Optional[str]
    resolved_at: Optional[str]
    resolved_by: Optional[str]
    dismissed_at: Optional[str]
    dismissed_by: Optional[str]
    computed_from: Dict[str, Any]
    stale: bool = False
    reopened_count: int = 0
    advisory_warning: Optional[str] = None

    def __post_init__(self):
        if self.severity not in VALID_SEVERITIES:
            raise ValueError(f"severity must be one of {VALID_SEVERITIES}, got {self.severity!r}")
        if self.status not in VALID_STATUSES:
            raise ValueError(f"status must be one of {VALID_STATUSES}, got {self.status!r}")
        if self.kind not in VALID_KINDS:
            raise ValueError(f"kind must be one of {VALID_KINDS}, got {self.kind!r}")


def compute_fingerprint(
    kind: str,
    proposal: str,
    theme: str,
    related_adr_ids: List[str],
    reason: str,
) -> str:
    """Deterministic 16-char fingerprint from semantic inputs.

    Same proposal+theme+reason+kind → same fingerprint (idempotent compute).
    """
    canonical = json.dumps(
        {
            "kind": kind,
            "proposal": proposal,
            "theme": theme,
            "related_adr_ids": sorted(related_adr_ids),
            "reason": reason,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def compute_summary(entries: List[FeedbackEntry]) -> Dict[str, int]:
    """Compute status distribution summary from feedback list."""
    s = {
        "open_critical": 0,
        "open_warning": 0,
        "open_info": 0,
        "acknowledged": 0,
        "resolved": 0,
        "dismissed": 0,
    }
    for e in entries:
        if e.status == "open":
            if e.severity == "critical":
                s["open_critical"] += 1
            elif e.severity == "warning":
                s["open_warning"] += 1
            elif e.severity == "info":
                s["open_info"] += 1
        elif e.status in ("acknowledged", "resolved", "dismissed"):
            s[e.status] += 1
    return s


def _safe_summary(entries: List[Dict[str, Any]]) -> Tuple[Dict[str, int], int]:
    """Build the summary from the entries that can be constructed.

    Returns ``(summary, skipped)``.  ``skipped`` counts the entries that are
    structurally invalid (missing / extra keys, bad enum): they stay in the
    file (they are evidence) but they do not contribute to the counters.

    Before this helper every call site built the list itself and blew up on
    the first malformed entry — one bad row took down `acknowledge`,
    `resolve`, `dismiss` and `prune` alike.
    """
    built: List[FeedbackEntry] = []
    skipped = 0
    for e in entries:
        try:
            built.append(FeedbackEntry(**e))
        except (TypeError, ValueError):
            skipped += 1
    return compute_summary(built), skipped


def _warn_skipped(skipped: int) -> None:
    """Report skipped entries on stderr — only when there are any."""
    if skipped:
        print(f"\u26a0 skipped {skipped} unparseable feedback entr(ies)", file=sys.stderr)


def _read_feedback_raw(project_root: str) -> Dict[str, Any]:
    """Read the feedback file, **raising** on corruption.

    ``read_planner_feedback_unlocked`` swallows ``JSONDecodeError`` and
    returns an empty schema — which turns "the file is corrupt" into "the
    file has no entries", so a recompute would overwrite the whole thing
    with an empty document.  This helper is the fail-closed counterpart:
    a missing file still yields the empty schema (a fresh project is
    normal), a corrupt file raises.
    """
    path = _feedback_path(project_root)
    if not os.path.exists(path):
        return _empty_schema(project_root)
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        raise RuntimeError(
            f"planner feedback file is corrupt ({path}): {exc}; "
            "back it up and repair it by hand before recomputing"
        ) from exc


def _feedback_path(project_root: str) -> str:
    return os.path.join(project_root, ".rddf", "state", FILENAME)


def _lock_path(project_root: str) -> str:
    return os.path.join(project_root, ".rddf", "state", LOCK_FILENAME)


def read_planner_feedback_unlocked(project_root: str) -> Dict[str, Any]:
    """Read .planner-feedback.json WITHOUT acquiring FileLock.

    Use only inside an outer FileLock critical section. Otherwise races
    with concurrent writers are possible. See read_planner_feedback
    for the locked equivalent.
    """
    path = _feedback_path(project_root)
    if not os.path.exists(path):
        return _empty_schema(project_root)
    try:
        with open(path) as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return _empty_schema(project_root)


def _write_planner_feedback_unlocked(project_root: str, data: Dict[str, Any]) -> None:
    """Write .planner-feedback.json via atomic_write_json WITHOUT FileLock.

    Use only inside an outer FileLock critical section (FileLock is
    fcntl.flock per-fd, non-reentrant — see write_planner_feedback).
    """
    state_dir = os.path.join(project_root, ".rddf", "state")
    os.makedirs(state_dir, exist_ok=True)
    path = _feedback_path(project_root)
    atomic_write_json(path, data, indent=2, ensure_ascii=False)


def read_planner_feedback(project_root: str) -> Dict[str, Any]:
    """Read .planner-feedback.json under FileLock. Returns empty schema if absent/corrupted."""
    lock = _lock_path(project_root)
    with FileLock(lock, timeout=10.0):
        return read_planner_feedback_unlocked(project_root)


def write_planner_feedback(project_root: str, data: Dict[str, Any]) -> None:
    """Write .planner-feedback.json under FileLock + atomic_write_json."""
    lock = _lock_path(project_root)
    with FileLock(lock, timeout=10.0):
        _write_planner_feedback_unlocked(project_root, data)


def acknowledge_feedback(project_root: str, feedback_id: str) -> bool:
    """Transition feedback to acknowledged status. Returns True if found and updated."""
    lock = _lock_path(project_root)
    with FileLock(lock, timeout=10.0):
        data = _read_feedback_raw(project_root)
        updated = False
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for entry in data.get("feedbacks", []):
            if entry["feedback_id"] == feedback_id and entry["status"] == "open":
                entry["status"] = "acknowledged"
                entry["acknowledged_at"] = now
                updated = True
                break
        if updated:
            summary, skipped = _safe_summary(data["feedbacks"])
            data["summary"] = summary
            _write_planner_feedback_unlocked(project_root, data)
            _warn_skipped(skipped)
        return updated


def resolve_feedback(project_root: str, feedback_id: str, by: str = "architect") -> bool:
    """Transition feedback to resolved status. Returns True if found and updated."""
    lock = _lock_path(project_root)
    with FileLock(lock, timeout=10.0):
        data = _read_feedback_raw(project_root)
        updated = False
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for entry in data.get("feedbacks", []):
            if entry["feedback_id"] == feedback_id and entry["status"] in ("open", "acknowledged"):
                entry["status"] = "resolved"
                entry["resolved_at"] = now
                entry["resolved_by"] = by
                updated = True
                break
        if updated:
            summary, skipped = _safe_summary(data["feedbacks"])
            data["summary"] = summary
            _write_planner_feedback_unlocked(project_root, data)
            _warn_skipped(skipped)
        return updated


def dismiss_feedback(project_root: str, feedback_id: str, by: str = "architect") -> bool:
    """Transition feedback to dismissed status. Returns True if found and updated."""
    lock = _lock_path(project_root)
    with FileLock(lock, timeout=10.0):
        data = _read_feedback_raw(project_root)
        updated = False
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for entry in data.get("feedbacks", []):
            if entry["feedback_id"] == feedback_id and entry["status"] in ("open", "acknowledged"):
                entry["status"] = "dismissed"
                entry["dismissed_at"] = now
                entry["dismissed_by"] = by
                updated = True
                break
        if updated:
            summary, skipped = _safe_summary(data["feedbacks"])
            data["summary"] = summary
            _write_planner_feedback_unlocked(project_root, data)
            _warn_skipped(skipped)
        return updated


def prune_resolved_feedback(project_root: str) -> int:
    """Remove resolved/dismissed entries. Returns count removed."""
    lock = _lock_path(project_root)
    with FileLock(lock, timeout=10.0):
        data = _read_feedback_raw(project_root)
        original = data.get("feedbacks", [])
        kept = [e for e in original if e["status"] not in ("resolved", "dismissed")]
        removed = len(original) - len(kept)
        if removed > 0:
            data["feedbacks"] = kept
            summary, skipped = _safe_summary(kept)
            data["summary"] = summary
            _write_planner_feedback_unlocked(project_root, data)
            _warn_skipped(skipped)
        return removed


def _empty_schema(project_root: str) -> Dict[str, Any]:
    return {
        "schema": "planner-feedback-v1",
        "version": 1,
        "owner": "rdd-planner",
        "branch": _current_branch(project_root),
        "worktree_root": project_root,
        "codebase_commit": "",
        "arch_handoff_revision": 0,
        "state_revision": 0,
        "planner_state_last_sync_at": "",
        "feedbacks": [],
        "summary": {
            "open_critical": 0, "open_warning": 0, "open_info": 0,
            "acknowledged": 0, "resolved": 0, "dismissed": 0,
        },
    }


def _current_codebase_commit(project_root: str) -> str:
    """Return git HEAD commit hash, or empty string if not a git repo."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=project_root, capture_output=True, text=True, timeout=5,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        pass
    return ""


def _current_branch(project_root: str) -> str:
    """Return git HEAD short branch name, with explicit fallback semantics.

    - normal branch (e.g. 'main', 'feat-x') → returns the branch name
    - detached HEAD (raw 'HEAD' from git) → returns 'detached'
    - non-git / subprocess failure → returns 'unknown'
    """
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=project_root, capture_output=True, text=True, timeout=5,
            check=False,
        )
        if result.returncode != 0:
            return "unknown"
        branch = result.stdout.strip()
        if branch == "HEAD":
            return "detached"
        return branch or "unknown"
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return "unknown"


def _current_arch_handoff_revision(project_root: str) -> int:
    """Read arch_handoff_revision from .arch-handoff.json (0 if absent)."""
    path = os.path.join(project_root, ".rddf", "state", ".arch-handoff.json")
    if not os.path.exists(path):
        return 0
    try:
        with open(path) as f:
            data = json.load(f)
        return int(data.get("arch_complete_revision", 0))
    except (json.JSONDecodeError, OSError, ValueError):
        return 0


def _current_adr_fingerprint(project_root: str) -> Optional[str]:
    """Read adr_fingerprint from .arch-handoff.json (None if absent/legacy).

    ADR-0066 Decision 3: revision alone cannot detect a cross-tree overwrite
    when the writer bumped the revision; the fingerprint can. Legacy handoffs
    without the field yield None and simply do not participate in staleness.
    """
    path = os.path.join(project_root, ".rddf", "state", ".arch-handoff.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path) as f:
            data = json.load(f)
        fp = data.get("adr_fingerprint")
        return str(fp) if fp else None
    except (json.JSONDecodeError, OSError, ValueError):
        return None


def _current_planner_state_revision(project_root: str) -> int:
    """Read state_revision from .planner-state.json (0 if absent or legacy)."""
    path = os.path.join(project_root, ".rddf", "state", ".planner-state.json")
    if not os.path.exists(path):
        return 0
    try:
        with open(path) as f:
            data = json.load(f)
        return int(data.get("state_revision", 0))
    except (json.JSONDecodeError, OSError, ValueError):
        return 0


def recompute_planner_feedback(
    project_root: str, state_root: Optional[str] = None
) -> Dict[str, Any]:
    """Single-FileLock critical section: read prior → compute → write.

    Wave 4 Change 2: canonical recompute path used by hooks (planner
    sync --apply, rdd-arch arch-done) and the manual --recompute CLI.
    Centralizing here prevents the RMW race that compute_planner_feedback
    alone has (read outside lock, merge, caller writes).
    """
    state_root = state_root or project_root
    lock = _lock_path(state_root)
    with FileLock(lock, timeout=10.0):
        prior = _read_feedback_raw(state_root)
        new_state = compute_planner_feedback(
            project_root, prior=prior, state_root=state_root
        )
        _write_planner_feedback_unlocked(state_root, new_state)
    return new_state


def safe_recompute_planner_feedback(
    project_root: str, state_root: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """Hook wrapper: catches recompute exceptions, logs warning, never re-raises.

    Wave 4 R4 fix: hooks (sync/arch-done) MUST NOT block their parent
    flow if feedback recompute fails (e.g., corrupt feedback file,
    permission denied, transient FS error).
    """
    try:
        return recompute_planner_feedback(project_root, state_root=state_root)
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning(
            "auto-feedback recompute failed: %s: %s",
            type(exc).__name__, exc,
        )
        return None


def _next_feedback_id(date_prefix: str, prior_entries: List[Dict[str, Any]]) -> str:
    """Allocate next feedback_id of form pf-YYYYMMDD-NNN where NNN = max(prior same-date)+1.

    Defensive: skips malformed feedback_ids (missing -NNN suffix,
    non-numeric suffix, missing key) without crashing. Logs skipped IDs
    at WARNING level for audit.
    """
    prefix = f"pf-{date_prefix}-"
    max_n = 0
    skipped: List[str] = []
    for e in prior_entries:
        fid = e.get("feedback_id")
        if not isinstance(fid, str) or fid.count("-") != 2:
            skipped.append(repr(fid) if fid is not None else "<missing>")
            continue
        if not fid.startswith(prefix):
            continue
        try:
            n = int(fid.rsplit("-", 1)[1])
            max_n = max(max_n, n)
        except (ValueError, IndexError):
            skipped.append(fid)
            continue
    if skipped:
        import logging
        logging.getLogger(__name__).warning(
            "Skipped %d malformed feedback_ids in counter scan: %s",
            len(skipped),
            skipped[:5],
        )
    return f"{prefix}{max_n + 1:03d}"


def _parse_phase_skeleton(project_root: str) -> List[Any]:
    """Phase Skeleton rows (Theme + Status) from the roadmap.

    Single parser: `_lib.populate_lib._parse_main_doc_phase_skeleton`.
    `_extract_main_doc_phases` only returns phase ids (no Theme, no Status),
    so it cannot feed `coverage_gap` / `roadmap_staleness`.
    Empty list = roadmap missing / no `## Phase Skeleton` section / empty
    table → callers must treat that as "no data", never as "all themes gone".
    """
    try:
        from _lib.populate_lib import _parse_main_doc_phase_skeleton
    except ImportError:  # pragma: no cover - import failure is a setup bug
        return []
    for candidate in (
        Path(project_root) / ".rddf" / "roadmap.md",
        Path(project_root) / "roadmap.md",
    ):
        if candidate.is_file():
            try:
                return list(_parse_main_doc_phase_skeleton(candidate))
            except OSError:
                return []
    return []


def _fragment_themes_by_phase(project_root: str) -> Dict[str, List[str]]:
    """Map phase_id -> `主题` spellings found in `.rddf/roadmap/phases/*.md`."""
    import yaml

    phases_dir = Path(project_root) / ".rddf" / "roadmap" / "phases"
    out: Dict[str, List[str]] = {}
    if not phases_dir.is_dir():
        return out
    for f in sorted(phases_dir.glob("*.md")):
        try:
            text = f.read_text(encoding="utf-8")
        except OSError:
            continue
        if not text.startswith("---"):
            continue
        try:
            end = text.index("\n---", 3)
            fm = yaml.safe_load(text[3:end]) or {}
        except (ValueError, yaml.YAMLError):
            continue
        phase_id = fm.get("id")
        if not isinstance(phase_id, str) or not phase_id:
            continue
        raw = fm.get("主题")
        if isinstance(raw, str):
            raw = [raw]
        if not isinstance(raw, list):
            continue
        themes = [t for t in raw if isinstance(t, str) and t]
        if themes:
            out.setdefault(phase_id, []).extend(themes)
    return out


def _theme_key(name: str) -> str:
    """Alias key for a theme spelling: drop a trailing parenthesised note.

    The Phase Skeleton writes `提案生成阶段 — 自动跨仓分析 (A1/A2/A3)` while the
    phase fragment writes `提案生成阶段 — 自动跨仓分析` — both are the same
    theme and both are legal project_ids.  Stripping only the *trailing*
    parenthesised annotation keeps distinct themes of one phase apart
    (a phase has several parallel themes, so grouping by phase_id would
    collapse them — `定时循环与事件触发` is not an alias of `完整多会话支持`).
    """
    return re.sub(r"\s*[\(（][^()（）]*[\)）]\s*$", "", name or "").strip()


def _theme_equivalence_classes(project_root: str) -> Dict[str, List[str]]:
    """Map alias key -> theme spellings that refer to the same theme.

    Both spellings are legal project_ids (`planner_attach.list_valid_projects`),
    so a detector that compares strings alone would report a false
    "coverage gap" for a skeleton theme whose alias already has a project.
    """
    classes: Dict[str, List[str]] = {}
    names: List[str] = [rec.theme for rec in _parse_phase_skeleton(project_root)]
    for themes in _fragment_themes_by_phase(project_root).values():
        names.extend(themes)
    for name in names:
        if not name:
            continue
        bucket = classes.setdefault(_theme_key(name) or name, [])
        if name not in bucket:
            bucket.append(name)
    return classes


def _valid_project_ids(project_root: str) -> set:
    """Legal project_id set: Phase Skeleton Theme ∪ phase-fragment `主题`."""
    try:
        from _lib.planner_attach import list_valid_projects
    except ImportError:  # pragma: no cover - import failure is a setup bug
        return set()
    return list_valid_projects(Path(project_root))


def _current_active_projects(state_root: str) -> List[Dict[str, Any]]:
    """Read `.planner-state.json::active_projects` (empty list when absent)."""
    path = os.path.join(state_root, ".rddf", "state", ".planner-state.json")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return []
    projects = data.get("active_projects") or []
    return [p for p in projects if isinstance(p, dict)]


def _read_arch_handoff(state_root: str) -> Optional[Dict[str, Any]]:
    """Read `.arch-handoff.json` (None when absent or malformed)."""
    path = os.path.join(state_root, ".rddf", "state", ".arch-handoff.json")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _normalize_adr_id(raw: str) -> str:
    """Normalize an ADR id to `ADR-<int>` so 3- and 4-digit repos compare equal.

    The repo uses 4-digit ids; other projects use 3-digit (`ADR-0023`).
    Zero-padding to 4 would fabricate a mismatch for every id.
    """
    digits = re.sub(r"\D", "", raw or "")
    if not digits:
        return (raw or "").strip()
    return f"ADR-{int(digits)}"


def _scan_improvements(project_root: str) -> List[Dict[str, str]]:
    """Parse .rddf/improvements/*.md frontmatter → list of {name, priority, theme_ref}.

    Uses :func:`_lib.state_reader.read_improvement_entries` — the SINGLE
    definition point that normalizes the English/Chinese key aliases
    (``priority`` / ``优先级``).

    This function used to parse the front matter itself and read only the
    English keys. The repo's front matter is mostly **Chinese** (``优先级``),
    so every proposal fell back to the default ``P3`` ⇒ the severity rule
    ("critical if P0/P1") never fired for the 218 real P0/P1 proposals, and
    ``theme_ref`` was read from a key nobody writes (the Chinese key is
    ``主题``). Two readers of the same files, two different answers.
    """
    from _lib.state_reader import read_improvement_entries

    results = []
    for entry in read_improvement_entries(project_root):
        results.append({
            "name": entry.get("name", ""),
            "priority": entry.get("priority") or "P3",
            "theme_ref": entry.get("theme_ref", "") or entry.get("主题", "") or "",
        })
    return results


def compute_planner_feedback(
    project_root: str,
    *,
    codebase_commit: Optional[str] = None,
    force_recompute: bool = False,
    prior: Optional[Dict[str, Any]] = None,
    state_root: Optional[str] = None,
) -> Dict[str, Any]:
    """Scan improvements + ADR + roadmap → emit persistent review tasks.

    Idempotent: same input produces same fingerprint. New entries merge with
    existing open/acknowledged entries; resolved/dismissed entries preserved.

    Stale determination (2-revision):
        is_stale = (prior.arch_handoff_revision != current) OR
                   (prior.state_revision != current)

    codebase_commit is stored in computed_from as informational metadata
    (not used for stale trigger — eliminates Stage 3 doc-only-commit noise).

    Args:
        prior: Optional pre-loaded prior feedback dict. If None, reads via
            read_planner_feedback. Callers inside a FileLock critical
            section should pass prior=read_planner_feedback_unlocked(...)
            to avoid nested-lock deadlock.
    """
    # state_root: where `.rddf/state/**` lives (canonical). project_root stays the
    # ARTIFACT root (ADR-0066 Decision 1): improvements / ADR / roadmap are read
    # from it, while handoff / feedback / planner-state are read+written under
    # state_root. Defaults to project_root for the legacy single-root callers.
    state_root = state_root or project_root

    if codebase_commit is None:
        codebase_commit = _current_codebase_commit(project_root)

    if prior is None:
        # Tolerant read: `compute` alone never writes, so a corrupt prior
        # simply means "rebuild from scratch".  The **writer** path
        # (`recompute_planner_feedback`) is the fail-closed one — it refuses
        # to overwrite a corrupt file (AC-8).
        prior = read_planner_feedback(state_root)
    prior_entries = {e["fingerprint"]: e for e in prior.get("feedbacks", [])}
    arch_handoff_rev = _current_arch_handoff_revision(state_root)
    adr_fp = _current_adr_fingerprint(state_root)
    state_rev = _current_planner_state_revision(state_root)

    new_feedbacks: List[FeedbackEntry] = []
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    date_prefix = now_iso[:10].replace("-", "")
    counter = 1

    improvements = _scan_improvements(project_root)
    for imp in improvements:
        if not imp["theme_ref"]:
            fingerprint = compute_fingerprint(
                kind="unmapped_proposal",
                proposal=imp["name"],
                theme="",
                related_adr_ids=[],
                reason="missing_theme_ref",
            )
            severity = "critical" if imp["priority"] in ("P0", "P1") else "warning"
            feedback_id = f"pf-{date_prefix}-{counter:03d}"
            counter += 1
            new_feedbacks.append(FeedbackEntry(
                feedback_id=feedback_id,
                kind="unmapped_proposal",
                severity=severity,
                status="open",
                fingerprint=fingerprint,
                proposal=imp["name"],
                theme="",
                related_adr_ids=[],
                message=f"proposal '{imp['name']}' ({imp['priority']}) lacks theme_ref",
                suggested_action=(
                    "reference a roadmap theme, or write "
                    "`不适用（reason）` if this proposal belongs to no roadmap theme"
                ),
                created_at=now_iso,
                last_seen_at=now_iso,
                acknowledged_at=None,
                resolved_at=None,
                resolved_by=None,
                dismissed_at=None,
                dismissed_by=None,
                computed_from={
                    "state_revision": state_rev,
                    "arch_handoff_revision": arch_handoff_rev,
                    "adr_fingerprint": adr_fp,
                    "codebase_commit": codebase_commit,
                },
            ))

    # --- roadmap_staleness: an active project points at an unknown theme ---
    # Sentinel (AC-4): no Phase Skeleton ⇒ no roadmap-derived signal at all.
    # Otherwise every active project would look "dangling" against an empty
    # valid-project set.
    skeleton = _parse_phase_skeleton(project_root)
    valid_projects = _valid_project_ids(project_root)
    dangling: Dict[str, List[str]] = {}
    if skeleton:
        for proj in _current_active_projects(state_root):
            pid = proj.get("project_id") or ""
            if pid and pid not in valid_projects:
                dangling.setdefault(pid, []).append(proj.get("proposal") or "?")
    for pid, proposals in sorted(dangling.items()):
        fingerprint = compute_fingerprint(
            kind="roadmap_staleness",
            proposal=proposals[0],
            theme=pid,
            related_adr_ids=[],
            reason="dangling_project_theme",
        )
        feedback_id = f"pf-{date_prefix}-{counter:03d}"
        counter += 1
        new_feedbacks.append(FeedbackEntry(
            feedback_id=feedback_id,
            kind="roadmap_staleness",
            severity="warning",
            status="open",
            fingerprint=fingerprint,
            proposal=proposals[0],
            theme=pid,
            related_adr_ids=[],
            message=(
                f"{len(proposals)} active project(s) reference the unknown theme "
                f"'{pid}': {', '.join(sorted(proposals))}"
            ),
            suggested_action=(
                "attach the projects to an existing theme, or add that theme "
                "to the Phase Skeleton / phase fragment"
            ),
            created_at=now_iso,
            last_seen_at=now_iso,
            acknowledged_at=None,
            resolved_at=None,
            resolved_by=None,
            dismissed_at=None,
            dismissed_by=None,
            computed_from={
                "state_revision": state_rev,
                "arch_handoff_revision": arch_handoff_rev,
                "adr_fingerprint": adr_fp,
                "codebase_commit": codebase_commit,
            },
        ))

    # --- coverage_gap: an active theme has no project at all ---
    active_themes = {p.get("project_id") or "" for p in _current_active_projects(state_root)}
    active_keys = {_theme_key(t) for t in active_themes if t}
    for rec in (skeleton if skeleton else []):
        if rec.status != "active":
            continue
        if (_theme_key(rec.theme) or rec.theme) in active_keys:
            continue
        fingerprint = compute_fingerprint(
            kind="coverage_gap",
            proposal=rec.theme,
            theme=rec.theme,
            related_adr_ids=[],
            reason="theme_without_project",
        )
        feedback_id = f"pf-{date_prefix}-{counter:03d}"
        counter += 1
        new_feedbacks.append(FeedbackEntry(
            feedback_id=feedback_id,
            kind="coverage_gap",
            severity="info",
            status="open",
            fingerprint=fingerprint,
            proposal=rec.theme,
            theme=rec.theme,
            related_adr_ids=[],
            message=f"theme '{rec.theme}' ({rec.phase_id}) has no active project",
            suggested_action=(
                "attach a proposal to this theme; if it is not planned, "
                "annotate it on the roadmap (Status vocabulary TBD)"
            ),
            created_at=now_iso,
            last_seen_at=now_iso,
            acknowledged_at=None,
            resolved_at=None,
            resolved_by=None,
            dismissed_at=None,
            dismissed_by=None,
            computed_from={
                "state_revision": state_rev,
                "arch_handoff_revision": arch_handoff_rev,
                "adr_fingerprint": adr_fp,
                "codebase_commit": codebase_commit,
            },
        ))

    # --- adr_drift: the arch handoff and the ADR directory disagree ---
    handoff = _read_arch_handoff(state_root)
    if handoff and handoff.get("completed_adr_ids") is not None:
        try:
            from _lib.adr_catalog import (
                _resolve_adr_pattern_for_caller,
                scan_adr_catalog,
            )
        except ImportError:  # pragma: no cover - import failure is a setup bug
            scan_adr_catalog = None
            _resolve_adr_pattern_for_caller = None
        if scan_adr_catalog is not None and _resolve_adr_pattern_for_caller is not None:
            recorded = {
                _normalize_adr_id(i)
                for i in list(handoff.get("completed_adr_ids") or [])
                + list(handoff.get("pending_adr_ids") or [])
            }
            recorded.discard("ADR-0")  # ADR-0000 is the template
            pattern = _resolve_adr_pattern_for_caller(Path(project_root))
            catalog = scan_adr_catalog(
                Path(project_root),
                adr_dir=handoff.get("adr_dir") or "docs/adr",
                adr_pattern=pattern,
            )
            on_disk = {_normalize_adr_id(meta.adr_id) for meta in catalog.values()}
            on_disk.discard("ADR-0")  # ADR-0000 is the template
            missing = sorted(recorded - on_disk)
            extra = sorted(on_disk - recorded)
            common_from = {
                "state_revision": state_rev,
                "arch_handoff_revision": arch_handoff_rev,
                "adr_fingerprint": adr_fp,
                "codebase_commit": codebase_commit,
            }
            if missing:
                fingerprint = compute_fingerprint(
                    kind="adr_drift",
                    proposal="",
                    theme="",
                    related_adr_ids=missing[:10],
                    reason="handoff_references_missing_adr",
                )
                feedback_id = f"pf-{date_prefix}-{counter:03d}"
                counter += 1
                new_feedbacks.append(FeedbackEntry(
                    feedback_id=feedback_id,
                    kind="adr_drift",
                    severity="critical",
                    status="open",
                    fingerprint=fingerprint,
                    proposal="",
                    theme="",
                    related_adr_ids=missing[:10],
                    message=(
                        f"handoff references {len(missing)} ADR(s) not on disk: "
                        f"{', '.join(missing[:10])}"
                    ),
                    suggested_action=(
                        "the handoff references ADRs that do not exist — "
                        "re-run arch-done or fix the handoff"
                    ),
                    created_at=now_iso,
                    last_seen_at=now_iso,
                    acknowledged_at=None,
                    resolved_at=None,
                    resolved_by=None,
                    dismissed_at=None,
                    dismissed_by=None,
                    computed_from=dict(common_from),
                ))
            if extra:
                # Both directions are reported independently: they need
                # different fixes (a human vs an arch-done re-run).
                fingerprint = compute_fingerprint(
                    kind="adr_drift",
                    proposal="",
                    theme="",
                    related_adr_ids=extra[:10],
                    reason="adr_disk_ahead_of_handoff",
                )
                feedback_id = f"pf-{date_prefix}-{counter:03d}"
                counter += 1
                new_feedbacks.append(FeedbackEntry(
                    feedback_id=feedback_id,
                    kind="adr_drift",
                    severity="warning",
                    status="open",
                    fingerprint=fingerprint,
                    proposal="",
                    theme="",
                    related_adr_ids=extra[:10],
                    message=(
                        "the ADR catalog on disk has entries the handoff does "
                        f"not record (handoff generated at {handoff.get('arch_complete_at')})"
                    ),
                    suggested_action=(
                        "time to run arch again: re-run arch-done to refresh the handoff"
                    ),
                    created_at=now_iso,
                    last_seen_at=now_iso,
                    acknowledged_at=None,
                    resolved_at=None,
                    resolved_by=None,
                    dismissed_at=None,
                    dismissed_by=None,
                    computed_from=dict(common_from),
                ))

    merged: List[Dict[str, Any]] = []
    new_fps = {f.fingerprint for f in new_feedbacks}
    prior_feedbacks_list = prior.get("feedbacks", [])
    for f in new_feedbacks:
        as_dict = asdict(f)
        prior_match = prior_entries.get(f.fingerprint)
        if prior_match:
            as_dict["feedback_id"] = prior_match.get("feedback_id", as_dict["feedback_id"])
            as_dict["created_at"] = prior_match["created_at"]
            as_dict["last_seen_at"] = prior_match.get("last_seen_at", as_dict["last_seen_at"])
            prior_status = prior_match["status"]
            prior_reopened = int(prior_match.get("reopened_count", 0))
            if prior_status == "resolved":
                as_dict["status"] = "open"
                as_dict["reopened_count"] = prior_reopened + 1
                if as_dict["reopened_count"] >= 3:
                    as_dict["advisory_warning"] = "high_reopen_count"
            else:
                as_dict["status"] = prior_status
                as_dict["reopened_count"] = prior_reopened
            as_dict["acknowledged_at"] = prior_match.get("acknowledged_at")
            as_dict["resolved_at"] = prior_match.get("resolved_at")
            as_dict["resolved_by"] = prior_match.get("resolved_by")
            as_dict["dismissed_at"] = prior_match.get("dismissed_at")
            as_dict["dismissed_by"] = prior_match.get("dismissed_by")
            prior_cf = prior_match.get("computed_from", {})
            prior_arch_rev = int(prior_cf.get("arch_handoff_revision", 0))
            prior_state_rev = int(prior_cf.get("state_revision", 0))
            prior_adr_fp = prior_cf.get("adr_fingerprint")
            # ADR-0066 Decision 3: a cross-tree overwrite can keep the revision
            # moving while the content belongs to another ADR set. Compare the
            # fingerprint too; legacy entries/handoffs without it fall back to
            # the revision comparison only.
            as_dict["stale"] = (
                prior_arch_rev != arch_handoff_rev
                or prior_state_rev != state_rev
                or (
                    prior_adr_fp is not None
                    and adr_fp is not None
                    and prior_adr_fp != adr_fp
                )
            )
        else:
            as_dict["feedback_id"] = _next_feedback_id(date_prefix, prior_feedbacks_list)
            prior_feedbacks_list = prior_feedbacks_list + [as_dict]
        merged.append(as_dict)

    for fp, prior_e in prior_entries.items():
        if fp not in new_fps:
            # Keep every entry this round did not produce — including
            # externally appended `open` ones.  ADR-0043 §5 routes builder
            # `ac-fail` entries into this very file, so deleting them here
            # silently dropped the builder's findings on the next recompute.
            merged.append(prior_e)

    summary_entries: List[FeedbackEntry] = []
    for e in merged:
        try:
            summary_entries.append(FeedbackEntry(**e))
        except (TypeError, ValueError):
            continue
    summary = compute_summary(summary_entries)

    result: Dict[str, Any] = {
        "schema": "planner-feedback-v1",
        "version": 1,
        "owner": "rdd-planner",
        "branch": _current_branch(project_root),
        "worktree_root": project_root,
        "codebase_commit": codebase_commit,
        "arch_handoff_revision": arch_handoff_rev,
        "state_revision": state_rev,
        "planner_state_last_sync_at": now_iso,
        "feedbacks": merged,
        "summary": summary,
    }
    # The return is a fixed-key document, so any runtime switch kept at the
    # top level of the file must be passed through explicitly — otherwise the
    # next compute silently drops it (ADR-0043 §5 `--accept-builder-source`).
    if "accept_builder_source" in prior:
        result["accept_builder_source"] = bool(prior.get("accept_builder_source"))
    return result