"""Type definitions and constants for rddf-session.

Extracted from the original RddfSessionCoordinator god class
(split-rddf-god-class change).
"""
from __future__ import annotations

import datetime
import enum
import json
import os
import uuid

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


SCHEMA_PATH = Path(__file__).resolve().parent.parent.parent.parent.parent / "_lib" / "schemas" / "sessions_schema.json"
DEFAULT_HEARTBEAT_TIMEOUT_SECONDS = 30 * 60  # 30 minutes
HEARTBEAT_REFRESH_THRESHOLD_SECONDS = 5 * 60  # 5 minutes
LOCK_TIMEOUT_SECONDS = 5.0

# v2.1: Accept both naming conventions for better UX
# - stage_arch / stage_design / stage_plan / stage_ship (internal canonical)
# - rdd-arch / guide-design / guide-plan / guide-ship (user-friendly, matches skill names)
# v3 (feat-guide-orchestrator-session-event-bus): add stage_guide + guide-orchestrator
#   RETIRED by ADR-0063 — values kept as legacy so pre-2026-11-19 sessions.json validates.
# v4 (complete-guide-orchestrator-flow Step A.1 / D6): add stage_builder/verify/quick
#   + rdd-builder/verifier/quick aliases to fix root cause of empty events.jsonl
#   (SKILL.md passes these names but kind-enum rejected silently).
_VALID_KINDS = ("stage_arch", "stage_design", "stage_plan", "stage_ship", "stage_guide",
               "stage_builder", "stage_verify", "stage_quick",
               "rdd-arch", "guide-design", "guide-plan", "guide-ship", "guide-orchestrator",
               "rdd-builder", "rdd-verifier", "rdd-quick")
_KIND_ALIAS = {
    "rdd-arch": "stage_arch",
    "guide-design": "stage_design",
    "guide-plan": "stage_plan",
    "guide-ship": "stage_ship",
    "guide-orchestrator": "stage_guide",
    # v4 (complete-guide-orchestrator-flow Step A.1 / D6): new aliases
    "rdd-builder": "stage_builder",
    "rdd-verifier": "stage_verify",
    "rdd-quick": "stage_quick",
}

# v3: Per-kind heartbeat timeout. Defaults to HEARTBEAT_TIMEOUT_BY_KIND per kind;
# HeartbeatConfig.timeout_seconds acts as fallback for any kind not listed.
HEARTBEAT_TIMEOUT_BY_KIND = {
    "stage_arch": 30 * 60,           # 30 min (existing)
    "stage_design": 30 * 60,
    "stage_plan": 30 * 60,
    "stage_ship": 30 * 60,
    "stage_guide": 8 * 60 * 60,      # 8 hours (long-lived main orchestrator)
    # v4 (complete-guide-orchestrator-flow Step A.1 / D6):
    # stage_builder/stage_verify = 2h (long-running execute loops)
    # stage_quick = 30min (transient, single-pass)
    "stage_builder": 2 * 60 * 60,
    "stage_verify": 2 * 60 * 60,
    "stage_quick": 30 * 60,
}


def _normalize_kind(kind: str) -> str:
    """Normalize kind to canonical internal form."""
    return _KIND_ALIAS.get(kind, kind)


_VALID_STATES = ("active", "completed", "failed", "orphaned", "abandoned")
_TERMINAL_STATES = frozenset(("completed", "failed", "abandoned", "orphaned"))


class RddfSessionState(str, enum.Enum):
    """Lifecycle states of an rddf-session."""

    ACTIVE = "active"
    COMPLETED = "completed"
    FAILED = "failed"
    ORPHANED = "orphaned"
    ABANDONED = "abandoned"


class RddfSessionError(Exception):
    """Base error for rddf-session operations."""


class SchemaValidationError(RddfSessionError):
    """Raised when sessions.json fails schema validation."""


class ConflictError(RddfSessionError):
    """Raised on cross-opencode-session conflict (caller must invoke 4-option prompt)."""


def _new_id() -> str:
    """Generate rds_<12 hex chars>."""
    return f"rds_{uuid.uuid4().hex[:12]}"


def _now() -> str:
    """ISO 8601 UTC timestamp with timezone."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


@dataclass
class RddfSession:
    """A single rddf-session record (mirrors ADR-0017 schema).

    ADR-0064 Decision 5：``owner_opencode_session_id`` 更名为
    ``execution_session_id`` —— 该字段记的是**执行体**会话（delegate 场景下
    执行体 ≠ 发起者），不是「发起者」。字段名即序列化键名 ⇒ 落盘格式随之正名；
    存量记录由 ``_lib/session_normalize.py`` 在读时归一化（不写回）。
    """

    session_id: str
    kind: str
    execution_session_id: Optional[str]
    parent_session_id: Optional[str] = None
    goal: Dict[str, Any] = field(default_factory=dict)
    state: str = "active"
    attached_changes: List[str] = field(default_factory=list)
    context_pointer: Optional[str] = None
    started_at: str = ""
    last_heartbeat: str = ""
    ended_at: Optional[str] = None
    end_reason: Optional[str] = None
    sub_phase: Optional[str] = None
    workflow_group: Optional[str] = None
    #: 委托链上游（front/plan 会话）；非 delegate 场景 = None
    front_session_id: Optional[str] = None
    #: owner 解析来源（env / pair_lookup / cache / opencode-session-aware / proc / trap-shell-pid / shell_pid）
    owner_source: Optional[str] = None
    #: 创建时冻结：delegate（治理面占槽执行体） | local
    execution_scope: str = "local"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class HeartbeatConfig:
    """Configurable heartbeat timeout threshold, parsed from env vars.

    Defaults match the module-level constants. Use ``from_env()`` to
    override from ``RDDF_HEARTBEAT_TIMEOUT_SECONDS`` and
    ``RDDF_HEARTBEAT_REFRESH_THRESHOLD_SECONDS`` environment variables.
    """

    timeout_seconds: int = DEFAULT_HEARTBEAT_TIMEOUT_SECONDS
    refresh_threshold_seconds: int = HEARTBEAT_REFRESH_THRESHOLD_SECONDS

    @staticmethod
    def from_env() -> "HeartbeatConfig":
        timeout = DEFAULT_HEARTBEAT_TIMEOUT_SECONDS
        threshold = HEARTBEAT_REFRESH_THRESHOLD_SECONDS

        raw = os.environ.get("RDDF_HEARTBEAT_TIMEOUT_SECONDS", "")
        if raw:
            try:
                parsed = int(raw)
                if parsed > 0:
                    timeout = parsed
            except ValueError:
                pass  # illegal value → fall back to default

        raw = os.environ.get("RDDF_HEARTBEAT_REFRESH_THRESHOLD_SECONDS", "")
        if raw:
            try:
                parsed = int(raw)
                if parsed > 0:
                    threshold = parsed
            except ValueError:
                pass

        return HeartbeatConfig(timeout_seconds=timeout, refresh_threshold_seconds=threshold)