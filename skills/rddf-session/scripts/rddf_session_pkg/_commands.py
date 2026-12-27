"""Session lifecycle commands (CRUD + transitions).

Extracted from the original RddfSessionCoordinator god class.
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import subprocess

from typing import Any, Dict, List, Optional

from ._types import (
    HeartbeatConfig,
    RddfSession,
    RddfSessionError,
    _new_id,
    _now,
    _VALID_KINDS,
    _VALID_STATES,
    _TERMINAL_STATES,
    _normalize_kind,
)
from ._store import RddfSessionStore


# ── ADR-0064 Decision 3 —— 治理面占槽条目反查（只读，fail-open）────────────
# 与 bash 侧 `_rddf_lookup_slot_occupant`（hooks.sh）同判据，与治理面
# `slotHolder` / `SLOT_OCCUPYING` 逐字对齐。**本仓对 pair.json 无写入路径**
# （护栏 G-3：治理面是执行身份唯一权威，项目侧只读消费）。
_SLOT_OCCUPYING_STATES = ("dispatching", "active")


def _slot_pair_file() -> Optional["pathlib.Path"]:
    """pair.json 落点 = <stateRoot>/.rddf/state/pair.json。

    stateRoot 与治理面 `canonicalRoot` 同算法（⚠ 不得复用 workRoot /
    PROJECT_ROOT —— worktree 场景两者必然不同，护栏 G-5）。
    测试/调用方可用 `RDDF_PAIR_FILE` 直接指定。
    """
    override = os.environ.get("RDDF_PAIR_FILE", "").strip()
    if override:
        return pathlib.Path(override)
    root = os.environ.get("RDDF_STATE_ROOT", "").strip()
    if not root:
        root = _git_state_root()
    if not root:
        return None
    return pathlib.Path(root) / ".rddf" / "state" / "pair.json"


def _git_state_root() -> Optional[str]:
    """dirname(abs(git --git-common-dir))；submodule ⇒ superproject。"""
    work = os.environ.get("RDDF_WORK_ROOT", "").strip()
    prefix = ["git", "-C", work] if work else ["git"]

    def _run(args: "list[str]") -> str:
        try:
            out = subprocess.run(prefix + args, capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            return ""
        return (out.stdout or "").strip()

    super_ = _run(["rev-parse", "--show-superproject-working-tree"])
    if super_:
        return super_

    common = _run(["rev-parse", "--path-format=absolute", "--git-common-dir"])
    if not common:
        return None
    if not os.path.isabs(common):
        common = os.path.join(work or os.getcwd(), common.lstrip("./"))
    if not os.path.isdir(common):
        return None
    return os.path.dirname(common)


def _pair_slot_occupant() -> Optional[str]:
    """本工作树占槽条目的 session id。

    返回：None = pair.json 不可用（缺失/损坏/不可解析）；"" = pair 可读但本
    work_root 无占槽条目；否则 = 匹配的占用者 session id。判据与
    `_slot_occupant_session_id()` 相同（`_SLOT_OCCUPYING_STATES`）。
    """
    path = _slot_pair_file()
    if path is None or not path.is_file():
        return None
    work_root = _work_root()
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    pairs = doc.get("pairs") if isinstance(doc, dict) else None
    if not isinstance(pairs, dict):
        return None
    for sid, entry in pairs.items():  # 迭代顺序第一个命中者（单槽约束下唯一）
        if not isinstance(entry, dict):
            continue
        entry_root = entry.get("work_root")
        if not isinstance(entry_root, str) or os.path.abspath(entry_root) != work_root:
            continue
        if entry.get("state") not in _SLOT_OCCUPYING_STATES:
            continue
        return sid if isinstance(sid, str) else ""
    return ""


def _slot_occupant_session_id() -> Optional[str]:
    """本工作树的占槽执行体 session id；任何失败一律 None（护栏 G-6）。"""
    return _pair_slot_occupant() or None


def _ledger_file() -> Optional["pathlib.Path"]:
    """ledger.jsonl 落点 = 与 pair.json 同目录（stateRoot/.rddf/state）。"""
    path = _slot_pair_file()
    if path is None:
        return None
    return path.parent / "ledger.jsonl"


# ── ADR-0064 Decision 4 —— 治理面 outcome 的单向投影（只读 ledger.jsonl）────
def project_outcome_to_state(
    outcome: Optional[str],
    blocked_reason: Optional[str],
) -> "tuple[str, Optional[str]]":
    """治理面执行结果 → 工作流状态（单向，不回写治理面）。

    返回 ``(state, end_reason)``；``end_reason`` 为 None 表示**沿用调用方
    自己的 reason**（投影不覆盖本地语义）。词表外的 outcome 值不发明新状态，
    只把原值留在 ``end_reason`` 里以便审计。
    """
    if outcome is None:
        return ("completed", None)
    if outcome == "succeeded":
        return ("completed", None)
    if outcome == "unverified":
        return ("completed", "unverified")
    if outcome == "blocked":
        return ("failed", f"blocked:{blocked_reason or 'unknown'}")
    return ("completed", f"delegate_outcome:{outcome}")


def latest_delegate_outcome(
    ledger_path: str,
    backend_session_id: str,
) -> "tuple[Optional[str], Optional[str]]":
    """读 ledger.jsonl 中该执行体**最后一条**记录的 outcome / blocked_reason。

    fail-open：文件缺失、坏行、无匹配、owner 为空 ⇒ ``(None, None)``。
    坏行按行跳过（JSONL 允许局部损坏，不影响其余行取证）。
    """
    if not backend_session_id:
        return (None, None)
    result: "tuple[Optional[str], Optional[str]]" = (None, None)
    try:
        with open(ledger_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(row, dict):
                    continue
                if row.get("backend_session_id") != backend_session_id:
                    continue
                outcome = row.get("outcome")
                reason = row.get("blocked_reason")
                result = (
                    outcome if isinstance(outcome, str) else None,
                    reason if isinstance(reason, str) else None,
                )
    except OSError:
        return (None, None)
    return result


def _work_root() -> str:
    """当前工作树根（sessions.json 落点），与 stateRoot 分工不同、不可混用。"""
    env = os.environ.get("RDDF_WORK_ROOT", "").strip()
    if env:
        return os.path.abspath(env)
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=5,
        )
        top = (out.stdout or "").strip()
    except (OSError, subprocess.SubprocessError):
        top = ""
    return os.path.abspath(top or os.getcwd())


def delegate_staleness(session: RddfSession) -> bool:
    """只读派生：该记录是否 `stale-delegate`（不写任何状态）。

    仅对 `state == "active"` 且 `execution_scope == "delegate"` 生效。
    信号（二选一命中即 stale；不可读/缺失则该信号不成立 ⇒ fail-open）：
      (a) pair.json 可读且本 work_root 无匹配该 execution_session_id 的占槽条目；
      (b) ledger.jsonl 可读且该 execution_session_id 有非空 outcome（终端结果）。
    显式排除 `last_heartbeat`（ADR-0064 D4 / V-7：delegate 不受心跳约束）。
    """
    if session.state != "active" or session.execution_scope != "delegate":
        return False
    sid = session.execution_session_id or ""
    if not sid:
        return False
    occupant = _pair_slot_occupant()
    if occupant is not None and occupant != sid:
        return True
    ledger = _ledger_file()
    if ledger is not None and ledger.is_file():
        outcome, _reason = latest_delegate_outcome(str(ledger), sid)
        if outcome:
            return True
    return False


class RddfSessionCommands:
    """Business logic for each rddf-session subcommand."""

    def __init__(self, store: RddfSessionStore, config: HeartbeatConfig):
        self._store = store
        self._config = config

    def create_session(
        self,
        kind: str,
        owner_opencode_session_id: str,
        goal: Dict[str, Any],
        parent_session_id: Optional[str] = None,
        context_pointer: Optional[str] = None,
        front_session_id: Optional[str] = None,
        owner_source: Optional[str] = None,
        execution_scope: str = "local",
    ) -> str:
        """Create a new rddf-session and persist.

        Returns the new (or existing same-owner) session_id. Fails if an active
        session of the same kind exists with a DIFFERENT owner (raises
        ConflictError).

        ADR-0064: ``owner_opencode_session_id`` 是**公开参数名**（保持不变以免
        破坏调用方），其值落盘到 ``execution_session_id``（执行体语义）；
        ``front_session_id`` / ``owner_source`` / ``execution_scope`` 由 owner
        解析层在**创建时**冻结（Decision 2 / Decision 4）。
        """
        if kind not in _VALID_KINDS:
            raise RddfSessionError(
                f"Invalid kind: {kind}. Must be one of {_VALID_KINDS}"
            )
        kind = _normalize_kind(kind)  # Normalize to canonical form
        if not isinstance(goal, dict):
            raise RddfSessionError(
                f"goal must be dict, got {type(goal).__name__}"
            )
        if parent_session_id is not None and not (
            isinstance(parent_session_id, str)
            and parent_session_id.startswith("rds_")
            and len(parent_session_id) == 16
        ):
            raise RddfSessionError(
                f"parent_session_id must be rds_<12 hex>, got {parent_session_id!r}"
            )

        def _do_create():
            data = self._store.read_unlocked()
            for existing in data["sessions"]:
                if existing["kind"] == kind and existing["state"] == "active":
                    if existing["execution_session_id"] != owner_opencode_session_id:
                        from ._types import ConflictError
                        raise ConflictError(
                            f"Active {kind} session {existing['session_id']} "
                            f"owned by {existing['execution_session_id']}; "
                            f"caller {owner_opencode_session_id} must resolve via "
                            f"4-option soft prompt"
                        )
                    return existing["session_id"]

            # Stage-level singleton: cross-stage concurrent runs race on
            # unlocked project singletons (improvement-approved.md, handoffs).
            # RDDF_ALLOW_CROSS_STAGE_PARALLEL=yes restores legacy behavior.
            # v3 (feat-guide-orchestrator-session-event-bus): bidirectional
            # stage_guide exemption per Oracle B1 — guide + builder coexist.
            # v4 (complete-guide-orchestrator-flow Step A.1 / D6): also exempt
            # stage_builder/verify/quick among themselves (multi-window: builder
            # in B + verifier in C can coexist). arch/design/plan/ship still
            # mutually exclusive AND still blocks builder/verify/quick (they
            # own project-level state).
            _V4_NEW_KINDS = ("stage_builder", "stage_verify", "stage_quick")
            # ADR-0064 Decision 3：让位需双条件同时成立 —— (a) 本工作树存在
            # 占槽态条目（dispatching/active），由 _slot_occupant_session_id()
            # 判定；(b) 本次创建的 owner 正是该占槽执行体。idle 残留、条目属于
            # 别的工作树、或主会话场景一律不让位（否则并发控制真空）。
            yields_to_slot = _slot_occupant_session_id() == owner_opencode_session_id
            if (
                not yields_to_slot
                and os.environ.get("RDDF_ALLOW_CROSS_STAGE_PARALLEL", "").lower()
                not in ("yes", "true", "1")
            ):
                for existing in data["sessions"]:
                    if existing["state"] == "active" and existing["kind"] != kind:
                        # v4 exemption: stage_builder/verify/quick can mix with each other
                        if existing["kind"] in _V4_NEW_KINDS and kind in _V4_NEW_KINDS:
                            continue
                        from ._types import ConflictError
                        raise ConflictError(
                            f"Active {existing['kind']} session {existing['session_id']} "
                            f"blocks new {kind} session (stage-level singleton). "
                            f"Resolve via skill_use('rddf-session','resume'|'abandon'), "
                            f"or set RDDF_ALLOW_CROSS_STAGE_PARALLEL=yes to opt into "
                            f"cross-stage parallelism"
                        )

            now = _now()
            session = RddfSession(
                session_id=_new_id(),
                kind=kind,
                execution_session_id=owner_opencode_session_id,
                parent_session_id=parent_session_id,
                goal=goal,
                state="active",
                context_pointer=context_pointer,
                started_at=now,
                last_heartbeat=now,
                front_session_id=front_session_id,
                owner_source=owner_source,
                execution_scope=execution_scope,
            )
            data["sessions"].append(session.to_dict())
            data["updated_at"] = now
            self._store.atomic_write(data)
            return session.session_id

        return self._store.with_file_lock(_do_create)

    def find_session(self, session_id: str) -> Optional[RddfSession]:
        """Look up session by id. Returns a copy or None if not found."""
        def _do_find():
            data = self._store.read_unlocked()
            for s in data["sessions"]:
                if s["session_id"] == session_id:
                    return RddfSession(**s)
            return None
        return self._store.with_file_lock(_do_find)

    def _emit_terminal_event(self, session: Dict[str, Any]) -> None:
        """终态入边补 phase_completed（幂等 + best-effort；须在 store 锁外调用）。"""
        try:
            from ..events_log import EventsLog
            sid = session.get("session_id")
            if not isinstance(sid, str) or not sid:
                return
            log = EventsLog(str(self._store._sessions_file.parent / "events.jsonl"))
            if any(
                e.get("event_type") == "phase_completed"
                and (e.get("context") or {}).get("session_id") == sid
                for e in log.read_since(0)
            ):
                return
            log.append_event(
                event_type="phase_completed",
                severity="info",
                message=(
                    f"rddf-session: {sid} -> {session.get('state')} "
                    f"({session.get('end_reason')})"
                ),
                session_id=sid,
                kind=session.get("kind", ""),
                parent_session_id=session.get("parent_session_id"),
                owner_opencode_session_id=session.get("execution_session_id"),
                extra_context={"end_reason": session.get("end_reason")},
            )
        except Exception:
            pass

    def update_session_status(
        self, session_id: str, new_state: str, end_reason: Optional[str] = None
    ) -> None:
        """Transition session to new_state."""
        if new_state not in _VALID_STATES:
            raise RddfSessionError(
                f"Invalid state: {new_state}. Must be one of {_VALID_STATES}"
            )

        terminal_snapshot: Dict[str, Any] = {}

        def _do_update():
            data = self._store.read_unlocked()
            for s in data["sessions"]:
                if s["session_id"] == session_id:
                    is_orphaned_to_active = (s["state"] == "orphaned" and new_state == "active")
                    if s["state"] in _TERMINAL_STATES and not is_orphaned_to_active:
                        raise RddfSessionError(
                            f"Cannot transition from terminal state {s['state']!r}"
                        )
                    s["state"] = new_state
                    if new_state in _TERMINAL_STATES:
                        s["ended_at"] = _now()
                        s["end_reason"] = end_reason
                        data["updated_at"] = s["ended_at"]
                        terminal_snapshot.update(s)
                    else:
                        if is_orphaned_to_active:
                            s["ended_at"] = None
                            s["end_reason"] = None
                        s["last_heartbeat"] = _now()
                        data["updated_at"] = s["last_heartbeat"]
                    self._store.atomic_write(data)
                    return
            raise RddfSessionError(f"Unknown session: {session_id}")
        self._store.with_file_lock(_do_update)
        if terminal_snapshot:
            self._emit_terminal_event(terminal_snapshot)

    def list_sessions(
        self,
        kind: Optional[str] = None,
        owner_opencode_session_id: Optional[str] = None,
        state: Optional[str] = None,
    ) -> List[RddfSession]:
        """Return sessions filtered by kind/owner/state, sorted by started_at desc.

        v3 (feat-guide-orchestrator-session-event-bus): added owner_opencode_session_id
        and state filters for owner-scoped parent lookup (Metis B3).
        """
        if kind is not None and kind not in _VALID_KINDS:
            raise RddfSessionError(
                f"Invalid kind filter: {kind}. Must be one of {_VALID_KINDS}"
            )
        if state is not None and state not in _VALID_STATES:
            raise RddfSessionError(
                f"Invalid state filter: {state}. Must be one of {_VALID_STATES}"
            )

        def _do_list():
            data = self._store.read_unlocked()
            sessions = [RddfSession(**s) for s in data["sessions"]]
            if kind:
                sessions = [s for s in sessions if s.kind == kind]
            if owner_opencode_session_id is not None:
                sessions = [s for s in sessions if s.execution_session_id == owner_opencode_session_id]
            if state:
                sessions = [s for s in sessions if s.state == state]
            sessions.sort(key=lambda s: s.started_at, reverse=True)
            return sessions
        return self._store.with_file_lock(_do_list)

    def attach_change(self, session_id: str, change_name: str) -> None:
        """Add change_name to session's attached_changes (idempotent)."""
        def _do_attach():
            data = self._store.read_unlocked()
            for s in data["sessions"]:
                if s["session_id"] == session_id:
                    if change_name not in s["attached_changes"]:
                        s["attached_changes"].append(change_name)
                        s["last_heartbeat"] = _now()
                        data["updated_at"] = s["last_heartbeat"]
                        self._store.atomic_write(data)
                    return
            raise RddfSessionError(f"Unknown session: {session_id}")
        self._store.with_file_lock(_do_attach)

    def detach_change(self, session_id: str, change_name: str) -> None:
        """Remove change_name from session's attached_changes (idempotent)."""
        def _do_detach():
            data = self._store.read_unlocked()
            for s in data["sessions"]:
                if s["session_id"] == session_id:
                    if change_name in s["attached_changes"]:
                        s["attached_changes"].remove(change_name)
                        s["last_heartbeat"] = _now()
                        data["updated_at"] = s["last_heartbeat"]
                        self._store.atomic_write(data)
                    return
            raise RddfSessionError(f"Unknown session: {session_id}")
        self._store.with_file_lock(_do_detach)

    def refresh_heartbeat(self, session_id: str) -> None:
        """Update last_heartbeat to now. Only valid for active sessions."""
        def _do_refresh():
            data = self._store.read_unlocked()
            for s in data["sessions"]:
                if s["session_id"] == session_id:
                    if s["state"] != "active":
                        raise RddfSessionError(
                            f"Cannot refresh heartbeat on non-active session "
                            f"(state={s['state']!r})"
                        )
                    s["last_heartbeat"] = _now()
                    data["updated_at"] = s["last_heartbeat"]
                    self._store.atomic_write(data)
                    return
            raise RddfSessionError(f"Unknown session: {session_id}")
        self._store.with_file_lock(_do_refresh)

    def check_heartbeat_timeouts(self, readonly: bool = False) -> List[str]:
        """Mark active sessions with last_heartbeat > timeout as orphaned.

        v3 (feat-guide-orchestrator-session-event-bus): readonly variant for
        scan-state.sh which must NOT mutate sessions.json. Timeout priority:
        explicit HeartbeatConfig.timeout_seconds (non-default) > per-kind default
        in HEARTBEAT_TIMEOUT_BY_KIND > module DEFAULT_HEARTBEAT_TIMEOUT_SECONDS.
        """
        from ._types import HEARTBEAT_TIMEOUT_BY_KIND, DEFAULT_HEARTBEAT_TIMEOUT_SECONDS
        newly_orphaned: List[str] = []
        terminal_snapshots: List[Dict[str, Any]] = []

        def _do_check():
            nonlocal newly_orphaned
            data = self._store.read_unlocked()
            now = datetime.datetime.now(datetime.timezone.utc)
            config_timeout = self._config.timeout_seconds
            for s in data["sessions"]:
                if s["state"] != "active":
                    continue
                # ADR-0064 Decision 4: delegate 执行体由治理面槽位/生命周期
                # 管，不由项目侧心跳管。判据取记录内冻结的 execution_scope，
                # **不回读 pair.json**（心跳是高频路径）。
                if s.get("execution_scope") == "delegate":
                    continue
                last_hb = datetime.datetime.fromisoformat(s["last_heartbeat"])
                if config_timeout != DEFAULT_HEARTBEAT_TIMEOUT_SECONDS:
                    timeout = config_timeout
                else:
                    timeout = HEARTBEAT_TIMEOUT_BY_KIND.get(
                        s["kind"], DEFAULT_HEARTBEAT_TIMEOUT_SECONDS
                    )
                if (now - last_hb).total_seconds() > timeout:
                    if not readonly:
                        s["state"] = "orphaned"
                        s["ended_at"] = _now()
                        s["end_reason"] = "heartbeat-timeout"
                        terminal_snapshots.append(dict(s))
                    newly_orphaned.append(s["session_id"])
            if newly_orphaned and not readonly:
                data["updated_at"] = _now()
                self._store.atomic_write(data)
        self._store.with_file_lock(_do_check)
        for snap in terminal_snapshots:
            self._emit_terminal_event(snap)
        return newly_orphaned

    def transfer_ownership(self, session_id: str, new_owner: str) -> None:
        """Transfer ownership to a new opencode session."""
        def _do_transfer():
            data = self._store.read_unlocked()
            for s in data["sessions"]:
                if s["session_id"] == session_id:
                    if s["state"] != "active":
                        raise RddfSessionError(
                            f"Cannot transfer non-active session (state={s['state']!r})"
                        )
                    s["execution_session_id"] = new_owner
                    s["last_heartbeat"] = _now()
                    data["updated_at"] = s["last_heartbeat"]
                    self._store.atomic_write(data)
                    return
            raise RddfSessionError(f"Unknown session: {session_id}")
        self._store.with_file_lock(_do_transfer)

    def abandon(self, session_id: str) -> None:
        """Mark session as abandoned by current owner."""
        terminal_snapshot: Dict[str, Any] = {}

        def _do_abandon():
            data = self._store.read_unlocked()
            for s in data["sessions"]:
                if s["session_id"] == session_id:
                    if s["state"] in _TERMINAL_STATES:
                        raise RddfSessionError(
                            f"Session already terminal: {s['state']!r}"
                        )
                    s["state"] = "abandoned"
                    s["ended_at"] = _now()
                    s["end_reason"] = "user-abandoned"
                    data["updated_at"] = s["ended_at"]
                    terminal_snapshot.update(s)
                    self._store.atomic_write(data)
                    return
            raise RddfSessionError(f"Unknown session: {session_id}")
        self._store.with_file_lock(_do_abandon)
        if terminal_snapshot:
            self._emit_terminal_event(terminal_snapshot)

    def archive_history(
        self, keep: int = 20, archive_orphans: bool = False
    ) -> int:
        """Move old terminal sessions to .archive.json.

        Non-orphan terminal sessions (completed / failed / abandoned) are
        kept up to ``keep`` most-recent by ``ended_at``. When
        ``archive_orphans`` is True, sessions in the ``orphaned`` state
        are archived regardless of the keep budget. Active sessions are
        never archived. The state machine is unchanged: ``orphaned``
        remains in ``_TERMINAL_STATES``.
        """
        archive_path = self._store._sessions_file.with_suffix(".archive.json")
        if archive_path.exists():
            archive_data = json.loads(archive_path.read_text())
        else:
            archive_data = {"version": 1, "sessions": []}

        def _do_archive():
            nonlocal archive_data
            data = self._store.read_unlocked()
            active = [s for s in data["sessions"] if s["state"] not in _TERMINAL_STATES]
            orphaned = [s for s in data["sessions"] if s["state"] == "orphaned"]
            terminal_non_orphan = [
                s for s in data["sessions"]
                if s["state"] in _TERMINAL_STATES and s["state"] != "orphaned"
            ]
            terminal_non_orphan.sort(
                key=lambda s: s.get("ended_at") or "", reverse=True
            )
            kept_terminal = terminal_non_orphan[:keep]
            to_archive = terminal_non_orphan[keep:]
            if archive_orphans:
                to_archive.extend(orphaned)
            else:
                kept_terminal.extend(orphaned)

            archive_data["sessions"].extend(to_archive)
            archive_data["updated_at"] = _now()
            archive_path.parent.mkdir(parents=True, exist_ok=True)
            with archive_path.open("w") as f:
                json.dump(archive_data, f, indent=2)

            data["sessions"] = active + kept_terminal
            data["updated_at"] = _now()
            self._store.atomic_write(data)
            return len(to_archive)
        return self._store.with_file_lock(_do_archive)
