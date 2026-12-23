"""Tests for RddfSessionCoordinator — user-perspective workflow session persistence (ADR-0017)."""
import json
import time
from pathlib import Path

import jsonschema
import pytest

from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator, RddfSessionError, ConflictError


@pytest.fixture
def sessions_file(tmp_path):
    return tmp_path / "sessions.json"


@pytest.fixture
def coordinator(sessions_file):
    return RddfSessionCoordinator(sessions_file=str(sessions_file))


def test_create_session_returns_valid_id(coordinator):
    """create_session MUST return id matching rds_<12 hex chars>."""
    sid = coordinator.create_session(
        kind="stage_plan",
        owner_opencode_session_id="ses_test123",
        goal={"intent": "guide-plan", "subject": "change-auth", "expected_outcome": "plan-done"},
    )
    assert sid.startswith("rds_")
    assert len(sid) == 16  # "rds_" + 12 hex


def test_create_session_persists_to_file(coordinator, sessions_file):
    """After create_session, sessions.json MUST contain the new entry."""
    sid = coordinator.create_session(
        kind="stage_arch",
        owner_opencode_session_id="ses_abc",
        goal={"intent": "guide-arch"},
    )
    assert sessions_file.exists()
    data = json.loads(sessions_file.read_text())
    assert len(data["sessions"]) == 1
    assert data["sessions"][0]["session_id"] == sid
    assert data["sessions"][0]["state"] == "active"
    assert data["sessions"][0]["kind"] == "stage_arch"


def test_create_session_writes_valid_schema(coordinator, sessions_file):
    """sessions.json output MUST pass sessions_schema.json validation."""
    coordinator.create_session(
        kind="stage_ship",
        owner_opencode_session_id="ses_xyz",
        goal={"intent": "guide-ship", "subject": "change-x"},
    )
    schema_path = Path(__file__).resolve().parents[2] / "_lib" / "schemas" / "sessions_schema.json"
    schema = json.loads(schema_path.read_text())
    data = json.loads(sessions_file.read_text())
    jsonschema.validate(instance=data, schema=schema)


def test_find_session_returns_session(coordinator):
    """find_session MUST return RddfSession for valid id, None otherwise."""
    sid = coordinator.create_session(kind="stage_plan", owner_opencode_session_id="ses_a", goal={})
    found = coordinator.find_session(sid)
    assert found is not None
    assert found.session_id == sid
    assert found.state == "active"


def test_find_session_returns_none_for_unknown(coordinator):
    assert coordinator.find_session("rds_nonexistent") is None


def test_list_sessions_returns_all(coordinator, monkeypatch):
    """list_sessions MUST return all sessions, optionally filtered by kind.

    Uses the cross-stage escape hatch so three kinds can be active at once
    (default policy is stage-level singleton — one active session total).
    """
    monkeypatch.setenv("RDDF_ALLOW_CROSS_STAGE_PARALLEL", "yes")
    coordinator.create_session(kind="stage_arch", owner_opencode_session_id="ses_a", goal={})
    coordinator.create_session(kind="stage_plan", owner_opencode_session_id="ses_a", goal={})
    coordinator.create_session(kind="stage_ship", owner_opencode_session_id="ses_b", goal={})
    all_sessions = coordinator.list_sessions()
    assert len(all_sessions) == 3
    plan_only = coordinator.list_sessions(kind="stage_plan")
    assert len(plan_only) == 1
    assert all(s.kind == "stage_plan" for s in plan_only)


def test_update_session_status_valid(coordinator):
    """update_session_status MUST transition active → completed/failed."""
    sid = coordinator.create_session(kind="stage_arch", owner_opencode_session_id="ses_a", goal={})
    coordinator.update_session_status(sid, "completed", end_reason="arch-done")
    found = coordinator.find_session(sid)
    assert found.state == "completed"
    assert found.end_reason == "arch-done"
    assert found.ended_at is not None


def test_update_session_status_terminal_blocks(coordinator):
    """update_session_status MUST NOT allow transitions from terminal states (completed/failed/abandoned)."""
    sid = coordinator.create_session(kind="stage_arch", owner_opencode_session_id="ses_a", goal={})
    coordinator.update_session_status(sid, "completed", end_reason="x")
    with pytest.raises(RddfSessionError):
        coordinator.update_session_status(sid, "active")


def test_attach_change(coordinator):
    """attach_change MUST add change_name to session's attached_changes."""
    sid = coordinator.create_session(kind="stage_plan", owner_opencode_session_id="ses_a", goal={})
    coordinator.attach_change(sid, "change-auth")
    coordinator.attach_change(sid, "change-user-profile")
    found = coordinator.find_session(sid)
    assert "change-auth" in found.attached_changes
    assert "change-user-profile" in found.attached_changes
    assert len(found.attached_changes) == 2


def test_attach_change_idempotent(coordinator):
    """attach_change MUST NOT duplicate existing entries."""
    sid = coordinator.create_session(kind="stage_plan", owner_opencode_session_id="ses_a", goal={})
    coordinator.attach_change(sid, "change-auth")
    coordinator.attach_change(sid, "change-auth")
    found = coordinator.find_session(sid)
    assert found.attached_changes.count("change-auth") == 1


def test_detach_change(coordinator):
    """detach_change MUST remove change_name from attached_changes."""
    sid = coordinator.create_session(kind="stage_plan", owner_opencode_session_id="ses_a", goal={})
    coordinator.attach_change(sid, "change-auth")
    coordinator.detach_change(sid, "change-auth")
    found = coordinator.find_session(sid)
    assert "change-auth" not in found.attached_changes


def test_refresh_heartbeat(coordinator):
    """refresh_heartbeat MUST update last_heartbeat to now."""
    sid = coordinator.create_session(kind="stage_plan", owner_opencode_session_id="ses_a", goal={})
    before = coordinator.find_session(sid).last_heartbeat
    time.sleep(0.01)
    coordinator.refresh_heartbeat(sid)
    after = coordinator.find_session(sid).last_heartbeat
    assert after >= before


def test_check_heartbeat_timeouts_marks_orphaned(coordinator, sessions_file):
    """Sessions with last_heartbeat > 30min ago MUST be marked orphaned."""
    sid = coordinator.create_session(kind="stage_plan", owner_opencode_session_id="ses_a", goal={})
    # Manually backdate last_heartbeat to 2020 (well past 30min)
    data = json.loads(sessions_file.read_text())
    for s in data["sessions"]:
        if s["session_id"] == sid:
            s["last_heartbeat"] = "2020-01-01T00:00:00+00:00"
    sessions_file.write_text(json.dumps(data))
    newly_orphaned = coordinator.check_heartbeat_timeouts()
    assert sid in newly_orphaned
    found = coordinator.find_session(sid)
    assert found.state == "orphaned"
    assert found.end_reason == "heartbeat-timeout"


def test_check_heartbeat_timeouts_keeps_fresh(coordinator):
    """Sessions with fresh heartbeat MUST NOT be marked orphaned."""
    sid = coordinator.create_session(kind="stage_plan", owner_opencode_session_id="ses_a", goal={})
    newly_orphaned = coordinator.check_heartbeat_timeouts()
    assert sid not in newly_orphaned
    found = coordinator.find_session(sid)
    assert found.state == "active"


def test_detect_conflict_none_when_no_active(coordinator):
    """detect_conflict MUST return None when no active session of that kind exists."""
    result = coordinator.detect_conflict("stage_plan", owner_opencode_session_id="ses_a")
    assert result is None


def test_detect_conflict_none_when_same_owner(coordinator):
    """detect_conflict MUST return None when active session owned by same opencode session."""
    coordinator.create_session(kind="stage_plan", owner_opencode_session_id="ses_a", goal={})
    result = coordinator.detect_conflict("stage_plan", owner_opencode_session_id="ses_a")
    assert result is None


def test_detect_conflict_returns_session_when_different_owner(coordinator):
    """detect_conflict MUST return existing session when owned by different opencode session."""
    coordinator.create_session(kind="stage_plan", owner_opencode_session_id="ses_a", goal={})
    result = coordinator.detect_conflict("stage_plan", owner_opencode_session_id="ses_b")
    assert result is not None
    assert result.execution_session_id == "ses_a"
    assert result.state == "active"


def test_transfer_ownership(coordinator):
    """transfer_ownership MUST update owner_opencode_session_id and refresh heartbeat."""
    sid = coordinator.create_session(kind="stage_plan", owner_opencode_session_id="ses_a", goal={})
    coordinator.transfer_ownership(sid, "ses_b")
    found = coordinator.find_session(sid)
    assert found.execution_session_id == "ses_b"


def test_transfer_ownership_terminal_blocked(coordinator):
    """transfer_ownership MUST reject transfers on terminal sessions."""
    sid = coordinator.create_session(kind="stage_plan", owner_opencode_session_id="ses_a", goal={})
    coordinator.update_session_status(sid, "completed", end_reason="x")
    with pytest.raises(RddfSessionError):
        coordinator.transfer_ownership(sid, "ses_b")


def test_abandon(coordinator):
    """abandon MUST transition state to abandoned with end_reason user-abandoned."""
    sid = coordinator.create_session(kind="stage_plan", owner_opencode_session_id="ses_a", goal={})
    coordinator.abandon(sid)
    found = coordinator.find_session(sid)
    assert found.state == "abandoned"
    assert found.end_reason == "user-abandoned"
    assert found.ended_at is not None


def test_abandon_terminal_blocked(coordinator):
    """abandon MUST reject abandoning an already-terminal session."""
    sid = coordinator.create_session(kind="stage_plan", owner_opencode_session_id="ses_a", goal={})
    coordinator.update_session_status(sid, "completed", end_reason="x")
    with pytest.raises(RddfSessionError):
        coordinator.abandon(sid)


def test_archive_history(coordinator, sessions_file):
    """archive_history MUST move old completed/failed/abandoned sessions to .archive.json, keep recent N."""
    sids = []
    for i in range(5):
        sid = coordinator.create_session(
            kind="stage_arch",
            owner_opencode_session_id=f"ses_{i}",
            goal={"intent": "guide-arch", "subject": f"change-{i}"},
        )
        sids.append(sid)
        # Complete first 4 immediately so next create does not conflict
        # (only one active session per kind is allowed)
        if i < 4:
            coordinator.update_session_status(sid, "completed", end_reason="x")

    archived_count = coordinator.archive_history(keep=2)
    assert archived_count == 2

    remaining = coordinator.list_sessions()
    assert len(remaining) == 3  # 2 most-recent completed + 1 active

    archive_path = sessions_file.with_suffix(".archive.json")
    assert archive_path.exists()
    archive_data = json.loads(archive_path.read_text())
    assert len(archive_data["sessions"]) == 2


def test_archive_history_archives_orphaned_and_keeps_active(coordinator, sessions_file):
    """archive_history(keep=0) MUST archive orphaned sessions while preserving active ones."""
    orphan_sid = coordinator.create_session(
        kind="stage_plan", owner_opencode_session_id="ses_orphan", goal={}
    )
    data = json.loads(sessions_file.read_text())
    data["sessions"][0]["state"] = "orphaned"
    sessions_file.write_text(json.dumps(data))

    active_sid = coordinator.create_session(
        kind="stage_plan", owner_opencode_session_id="ses_active", goal={}
    )

    assert coordinator.archive_history(keep=0, archive_orphans=True) == 1
    assert [s.session_id for s in coordinator.list_sessions()] == [active_sid]

    archive_path = sessions_file.with_suffix(".archive.json")
    archived = json.loads(archive_path.read_text())["sessions"]
    assert [s["session_id"] for s in archived] == [orphan_sid]


def test_create_session_idempotent_same_owner(coordinator):
    """Calling create_session twice with same kind+owner MUST return same session id (no duplicate)."""
    sid1 = coordinator.create_session(
        kind="stage_plan",
        owner_opencode_session_id="ses_a",
        goal={"intent": "guide-plan"},
    )
    sid2 = coordinator.create_session(
        kind="stage_plan",
        owner_opencode_session_id="ses_a",
        goal={"intent": "guide-plan"},
    )
    assert sid1 == sid2
    all_sessions = coordinator.list_sessions()
    assert len(all_sessions) == 1


def test_create_session_raises_conflict_different_owner(coordinator):
    """create_session MUST raise ConflictError when active session has different owner."""
    coordinator.create_session(
        kind="stage_plan",
        owner_opencode_session_id="ses_a",
        goal={"intent": "guide-plan"},
    )
    with pytest.raises(ConflictError):
        coordinator.create_session(
            kind="stage_plan",
            owner_opencode_session_id="ses_b",
            goal={"intent": "guide-plan"},
        )


def test_cross_stage_singleton_blocks_different_kind(coordinator):
    """Default policy: an active stage session blocks creating ANY other kind
    (stage-level singleton), even for the same owner."""
    coordinator.create_session(
        kind="stage_arch", owner_opencode_session_id="ses_a", goal={},
    )
    with pytest.raises(ConflictError, match="stage-level singleton"):
        coordinator.create_session(
            kind="stage_plan", owner_opencode_session_id="ses_a", goal={},
        )
    with pytest.raises(ConflictError, match="stage-level singleton"):
        coordinator.create_session(
            kind="stage_ship", owner_opencode_session_id="ses_b", goal={},
        )


def test_cross_stage_singleton_allows_after_completion(coordinator):
    """Once the active session reaches a terminal state, the next stage may start."""
    sid = coordinator.create_session(
        kind="stage_arch", owner_opencode_session_id="ses_a", goal={},
    )
    coordinator.update_session_status(sid, "completed", end_reason="arch-done")
    plan_sid = coordinator.create_session(
        kind="stage_plan", owner_opencode_session_id="ses_a", goal={},
    )
    assert plan_sid != sid


def test_cross_stage_singleton_allows_orphaned(coordinator):
    """Orphaned sessions (heartbeat timeout) MUST NOT block new stage entries."""
    sid = coordinator.create_session(
        kind="stage_arch", owner_opencode_session_id="ses_a", goal={},
    )
    coordinator.update_session_status(sid, "orphaned")
    plan_sid = coordinator.create_session(
        kind="stage_plan", owner_opencode_session_id="ses_a", goal={},
    )
    assert plan_sid != sid


def test_cross_stage_parallel_escape_hatch(coordinator, monkeypatch):
    """RDDF_ALLOW_CROSS_STAGE_PARALLEL=yes restores legacy cross-stage behavior."""
    monkeypatch.setenv("RDDF_ALLOW_CROSS_STAGE_PARALLEL", "yes")
    coordinator.create_session(kind="stage_arch", owner_opencode_session_id="ses_a", goal={})
    plan_sid = coordinator.create_session(
        kind="stage_plan", owner_opencode_session_id="ses_b", goal={},
    )
    assert plan_sid.startswith("rds_")


def test_heartbeat_config_default():
    """HeartbeatConfig defaults MUST match module constants."""
    from skills.rddf_session.scripts.rddf_session import HeartbeatConfig
    config = HeartbeatConfig()
    assert config.timeout_seconds == 1800
    assert config.refresh_threshold_seconds == 300


def test_heartbeat_config_env_override(monkeypatch):
    """HeartbeatConfig.from_env MUST read RDDF_HEARTBEAT_TIMEOUT_SECONDS and
    RDDF_HEARTBEAT_REFRESH_THRESHOLD_SECONDS."""
    monkeypatch.setenv("RDDF_HEARTBEAT_TIMEOUT_SECONDS", "3600")
    monkeypatch.setenv("RDDF_HEARTBEAT_REFRESH_THRESHOLD_SECONDS", "600")
    from skills.rddf_session.scripts.rddf_session import HeartbeatConfig
    config = HeartbeatConfig.from_env()
    assert config.timeout_seconds == 3600
    assert config.refresh_threshold_seconds == 600


def test_heartbeat_config_illegal_env_fallback(monkeypatch):
    """Illegal or non-positive env var values MUST fall back to defaults."""
    monkeypatch.setenv("RDDF_HEARTBEAT_TIMEOUT_SECONDS", "not-a-number")
    monkeypatch.setenv("RDDF_HEARTBEAT_REFRESH_THRESHOLD_SECONDS", "0")
    from skills.rddf_session.scripts.rddf_session import HeartbeatConfig
    config = HeartbeatConfig.from_env()
    assert config.timeout_seconds == 1800
    assert config.refresh_threshold_seconds == 300


# ── Schema Validation Tests ──


def test_validate_legal_session(sessions_file):
    """Legal sessions.json MUST pass schema validation without error."""
    legal_data = {
        "version": 1,
        "sessions": [
            {
                "session_id": "rds_aaaabbbbcccc",
                "kind": "stage_plan",
                "owner_opencode_session_id": "ses_test",
                "state": "active",
                "started_at": "2026-07-26T00:00:00Z",
                "last_heartbeat": "2026-07-26T00:05:00Z",
            }
        ],
    }
    sessions_file.write_text(json.dumps(legal_data))
    c = RddfSessionCoordinator(sessions_file=str(sessions_file))
    sessions = c.list_sessions()
    assert len(sessions) == 1


def test_validate_missing_required_field(sessions_file):
    """Missing required field (session_id) MUST raise ValidationError."""
    invalid_data = {
        "version": 1,
        "sessions": [
            {
                "kind": "stage_plan",
                "owner_opencode_session_id": "ses_test",
                "state": "active",
                "started_at": "2026-07-26T00:00:00Z",
                "last_heartbeat": "2026-07-26T00:05:00Z",
            }
        ],
    }
    sessions_file.write_text(json.dumps(invalid_data))
    c = RddfSessionCoordinator(sessions_file=str(sessions_file))
    with pytest.raises(jsonschema.ValidationError):
        c.list_sessions()


def test_validate_invalid_field_type(sessions_file):
    """Invalid field type (state is integer, not string) MUST raise ValidationError."""
    invalid_data = {
        "version": 1,
        "sessions": [
            {
                "session_id": "rds_aaaabbbbcccc",
                "kind": "stage_plan",
                "owner_opencode_session_id": "ses_test",
                "state": 42,
                "started_at": "2026-07-26T00:00:00Z",
                "last_heartbeat": "2026-07-26T00:05:00Z",
            }
        ],
    }
    sessions_file.write_text(json.dumps(invalid_data))
    c = RddfSessionCoordinator(sessions_file=str(sessions_file))
    with pytest.raises(jsonschema.ValidationError):
        c.list_sessions()

def test_store_read_normalizes_legacy_owner_field_without_rewriting_file(sessions_file):
    """ADR-0064 Decision 5：读时归一化（校验之前）且**不写回**文件。"""
    from skills.rddf_session.scripts.rddf_session_pkg._store import RddfSessionStore

    legacy = {
        "version": 1,
        "sessions": [
            {
                "session_id": "rds_abc123abc123",
                "kind": "stage_plan",
                "owner_opencode_session_id": "ses_legacy",
                "state": "active",
                "started_at": "2026-12-02T00:00:00Z",
                "last_heartbeat": "2026-12-02T00:05:00Z",
            }
        ],
    }
    sessions_file.write_text(json.dumps(legacy))
    before = sessions_file.read_bytes()
    mtime_before = sessions_file.stat().st_mtime_ns

    data = RddfSessionStore(sessions_file=str(sessions_file)).read_unlocked()

    assert data["sessions"][0]["execution_session_id"] == "ses_legacy"
    assert "owner_opencode_session_id" not in data["sessions"][0]
    # 护栏 G-1：读时归一化**不得**写回文件
    assert sessions_file.read_bytes() == before
    assert sessions_file.stat().st_mtime_ns == mtime_before


def test_session_record_uses_execution_session_id():
    """ADR-0064 Decision 5：dataclass 字段名即序列化名 ⇒ 正名 + 3 个可选字段。"""
    from skills.rddf_session.scripts.rddf_session_pkg._types import RddfSession

    s = RddfSession(
        session_id="rds_abc123abc123",
        kind="stage_builder",
        execution_session_id="ses_x",
    )
    d = s.to_dict()
    assert d["execution_session_id"] == "ses_x"
    assert "owner_opencode_session_id" not in d
    assert d["front_session_id"] is None
    assert d["owner_source"] is None
    assert d["execution_scope"] == "local"


def test_create_session_persists_execution_session_id(coordinator, sessions_file):
    """落盘键必须正名（否则 schema required 拒绝 + 下游读不到 owner）。"""
    coordinator.create_session(
        kind="stage_plan", owner_opencode_session_id="ses_a", goal={"intent": "rdd-builder"}
    )
    raw = json.loads(sessions_file.read_text())
    assert raw["sessions"][0]["execution_session_id"] == "ses_a"
    assert "owner_opencode_session_id" not in raw["sessions"][0]


def test_transfer_ownership_updates_execution_session_id(coordinator):
    """转移所有权写新字段名。"""
    sid = coordinator.create_session(
        kind="stage_plan", owner_opencode_session_id="ses_a", goal={"intent": "rdd-builder"}
    )
    coordinator.transfer_ownership(sid, "ses_b")
    assert coordinator.find_session(sid).execution_session_id == "ses_b"


def _write_legacy_sessions(project_root):
    """写一份只含旧字段名的 sessions.json（存量形态）。"""
    state = project_root / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    (state / "sessions.json").write_text(json.dumps({
        "version": 1,
        "sessions": [{
            "session_id": "rds_abc123abc123",
            "kind": "stage_plan",
            "owner_opencode_session_id": "ses_legacy",
            "state": "active",
            "goal": {"intent": "rdd-planner"},
            "started_at": "2026-12-02T00:00:00Z",
            "last_heartbeat": "2026-12-02T00:05:00Z",
        }],
    }))


def test_read_sessions_normalizes_legacy_owner_field(tmp_path):
    """ADR-0064：直读消费者共用的读取点必须归一化（否则 s.get() 静默 None）。"""
    from _lib.state_reader import read_sessions

    _write_legacy_sessions(tmp_path)
    sessions = read_sessions(str(tmp_path))
    assert sessions is not None
    assert sessions[0]["execution_session_id"] == "ses_legacy"
    assert "owner_opencode_session_id" not in sessions[0]


def test_dashboard_session_rows_use_execution_session_id(tmp_path):
    """dashboard 的 owner 过滤/行字段必须走新字段名（否则静默空值）。"""
    from _lib.dashboard import collect

    _write_legacy_sessions(tmp_path)
    snapshot = collect(str(tmp_path))
    rows = getattr(snapshot, "sessions", None)
    assert rows is not None and rows, "dashboard 未产出 session 行"
    assert rows[0].execution_session_id == "ses_legacy"


# ── ADR-0064 Decision 4：delegate 记录不参与心跳超时 ──────────────────────
def _seed_stale_session(coordinator, sessions_file, *, scope, kind="stage_builder"):
    """写一条心跳已过期的 active 记录（直接改盘，绕开时间模拟）。"""
    sid = coordinator.create_session(
        kind=kind, owner_opencode_session_id="ses_backend_1",
        goal={"intent": "rdd-builder"}, execution_scope=scope,
    )
    data = json.loads(sessions_file.read_text())
    for s in data["sessions"]:
        if s["session_id"] == sid:
            s["last_heartbeat"] = "2020-01-01T00:00:00+00:00"
    sessions_file.write_text(json.dumps(data))
    return sid


def test_delegate_scope_record_is_not_orphaned_by_heartbeat_timeout(coordinator, sessions_file):
    """execution_scope == delegate ⇒ 超时判据整条跳过（不回读 pair.json）。"""
    sid = _seed_stale_session(coordinator, sessions_file, scope="delegate")
    assert coordinator.check_heartbeat_timeouts() == []
    assert json.loads(sessions_file.read_text())["sessions"][0]["state"] == "active"


def test_delegate_scope_record_is_not_reported_in_readonly_scan(coordinator, sessions_file):
    """readonly 扫描同样不报（否则 scan-state.sh 仍会显示为超时）。"""
    _seed_stale_session(coordinator, sessions_file, scope="delegate")
    assert coordinator.check_heartbeat_timeouts(readonly=True) == []


def test_local_scope_record_still_times_out(coordinator, sessions_file):
    """execution_scope == local ⇒ 照常超时转 orphaned（AC-7 的另一半）。"""
    sid = _seed_stale_session(coordinator, sessions_file, scope="local")
    assert coordinator.check_heartbeat_timeouts() == [sid]
    entry = json.loads(sessions_file.read_text())["sessions"][0]
    assert entry["state"] == "orphaned"
    assert entry["end_reason"] == "heartbeat-timeout"


# ── ADR-0064 Decision 4：治理面 outcome → 工作流状态 单向投影 ───────────────
def test_projection_maps_three_outcomes():
    from skills.rddf_session.scripts.rddf_session_pkg._commands import project_outcome_to_state

    assert project_outcome_to_state("succeeded", None) == ("completed", None)
    assert project_outcome_to_state("unverified", None) == ("completed", "unverified")
    assert project_outcome_to_state("blocked", "quota") == ("failed", "blocked:quota")


def test_projection_missing_outcome_keeps_local_reason():
    """查不到 ledger 行 ⇒ 维持原有 close 语义（completed + 调用方 reason）。"""
    from skills.rddf_session.scripts.rddf_session_pkg._commands import project_outcome_to_state

    assert project_outcome_to_state(None, None) == ("completed", None)
    # 词表外的值：不发明新状态，但把原值留在 end_reason 里以便审计
    assert project_outcome_to_state("busy", None) == ("completed", "delegate_outcome:busy")


def test_latest_ledger_outcome_reads_last_matching_row(tmp_path):
    from skills.rddf_session.scripts.rddf_session_pkg._commands import latest_delegate_outcome

    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text("\n".join([
        json.dumps({"backend_session_id": "ses_other", "outcome": "blocked", "blocked_reason": "x"}),
        json.dumps({"backend_session_id": "ses_b", "outcome": "succeeded", "blocked_reason": None}),
        "not-json{",
        json.dumps({"backend_session_id": "ses_b", "outcome": "unverified", "blocked_reason": None}),
        "",
    ]))
    assert latest_delegate_outcome(str(ledger), "ses_b") == ("unverified", None)


def test_latest_ledger_outcome_fail_open(tmp_path):
    """ledger 缺失 / 无匹配 / owner 为空 ⇒ (None, None)，绝不抛错（护栏 G-6）。"""
    from skills.rddf_session.scripts.rddf_session_pkg._commands import latest_delegate_outcome

    missing = tmp_path / "nope.jsonl"
    assert latest_delegate_outcome(str(missing), "ses_b") == (None, None)
    other = tmp_path / "ledger.jsonl"
    other.write_text(json.dumps({"backend_session_id": "ses_x", "outcome": "succeeded"}) + "\n")
    assert latest_delegate_outcome(str(other), "ses_b") == (None, None)
    assert latest_delegate_outcome(str(other), "") == (None, None)

# ── add-delegate-session-leak-visibility ─────────────────────────────────

import hashlib
import os
import subprocess as _sp
import sys


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _seed_delegate_active(sessions_file: Path, *, session_id="rds_deadbeef0001",
                          execution_session_id="ses_backend_1",
                          execution_scope="delegate", state="active",
                          work_root=None, kind="stage_builder", started_at="2026-12-23T00:00:00Z"):
    data = {"version": 1, "sessions": [{
        "session_id": session_id,
        "kind": kind,
        "execution_session_id": execution_session_id,
        "parent_session_id": None,
        "goal": {"intent": "rdd-builder", "subject": "x"},
        "state": state,
        "attached_changes": [],
        "context_pointer": None,
        "started_at": started_at,
        "last_heartbeat": started_at,
        "ended_at": None,
        "end_reason": None,
        "front_session_id": "ses_front_1",
        "owner_source": "pair_lookup",
        "execution_scope": execution_scope,
    }]}
    sessions_file.write_text(json.dumps(data))
    return session_id


def _write_pair(tmp_path: Path, state: str, *, work_root: str, backend_sid="ses_backend_1",
                front_sid="ses_front_1"):
    pair = tmp_path / "pair.json"
    pair.write_text(json.dumps({
        "version": "pair-v2",
        "pairs": {backend_sid: {
            "front_session_id": front_sid,
            "work_root": work_root,
            "state": state,
        }}
    }))
    return pair


def _write_ledger(tmp_path: Path, rows) -> Path:
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return ledger


def _delegate_env(tmp_path: Path, *, work_root: str, pair: Path = None, state_root: Path = None):
    env = os.environ.copy()
    env["RDDF_WORK_ROOT"] = work_root
    env["RDDF_STATE_ROOT"] = str(state_root or tmp_path)
    if pair is not None:
        env["RDDF_PAIR_FILE"] = str(pair)
    else:
        env.pop("RDDF_PAIR_FILE", None)
    return env


def test_delegate_staleness_signal_a_pair_readable_no_slot(tmp_path, monkeypatch):
    """pair.json 可读且本 work_root 无匹配该 backend 的占槽条目 ⇒ stale。"""
    from skills.rddf_session.scripts.rddf_session_pkg._commands import delegate_staleness
    from skills.rddf_session.scripts.rddf_session_pkg._types import RddfSession

    work_root = str(tmp_path / "work")
    os.makedirs(work_root, exist_ok=True)
    monkeypatch.setenv("RDDF_WORK_ROOT", work_root)
    monkeypatch.setenv("RDDF_STATE_ROOT", str(tmp_path))
    monkeypatch.setenv("RDDF_PAIR_FILE", str(_write_pair(tmp_path, "idle", work_root=work_root)))
    s = RddfSession(session_id="rds_deadbeef0001", kind="stage_builder",
                    execution_session_id="ses_backend_1", state="active", execution_scope="delegate")
    assert delegate_staleness(s) is True


def test_delegate_staleness_signal_a_pair_has_other_workroot(tmp_path, monkeypatch):
    """pair 条目属于别的 work_root ⇒ 本 work_root 无占槽条目 ⇒ stale。"""
    from skills.rddf_session.scripts.rddf_session_pkg._commands import delegate_staleness
    from skills.rddf_session.scripts.rddf_session_pkg._types import RddfSession

    work_root = str(tmp_path / "work")
    os.makedirs(work_root, exist_ok=True)
    monkeypatch.setenv("RDDF_WORK_ROOT", work_root)
    monkeypatch.setenv("RDDF_STATE_ROOT", str(tmp_path))
    monkeypatch.setenv("RDDF_PAIR_FILE", str(_write_pair(tmp_path, "active", work_root="/somewhere/else")))
    s = RddfSession(session_id="rds_deadbeef0001", kind="stage_builder",
                    execution_session_id="ses_backend_1", state="active", execution_scope="delegate")
    assert delegate_staleness(s) is True


def test_delegate_staleness_signal_b_ledger_terminal_outcome(tmp_path, monkeypatch):
    """pair 缺失（fail-open）+ ledger 有该 backend 的非空 outcome ⇒ stale。"""
    from skills.rddf_session.scripts.rddf_session_pkg._commands import delegate_staleness
    from skills.rddf_session.scripts.rddf_session_pkg._types import RddfSession

    work_root = str(tmp_path / "work")
    os.makedirs(work_root, exist_ok=True)
    state_root = tmp_path / "state_root"
    (state_root / ".rddf" / "state").mkdir(parents=True)
    _write_ledger(state_root / ".rddf" / "state", [
        {"backend_session_id": "ses_backend_1", "outcome": "succeeded", "blocked_reason": None},
    ])
    monkeypatch.setenv("RDDF_WORK_ROOT", work_root)
    monkeypatch.setenv("RDDF_STATE_ROOT", str(state_root))
    monkeypatch.setenv("RDDF_PAIR_FILE", str(state_root / ".rddf" / "state" / "pair.json"))  # missing
    s = RddfSession(session_id="rds_deadbeef0001", kind="stage_builder",
                    execution_session_id="ses_backend_1", state="active", execution_scope="delegate")
    assert delegate_staleness(s) is True


def test_delegate_staleness_normal_delegate_not_stale(tmp_path, monkeypatch):
    """pair 占槽条目匹配 + ledger 无终端 outcome ⇒ 正常（不 stale）。"""
    from skills.rddf_session.scripts.rddf_session_pkg._commands import delegate_staleness
    from skills.rddf_session.scripts.rddf_session_pkg._types import RddfSession

    work_root = str(tmp_path / "work")
    os.makedirs(work_root, exist_ok=True)
    monkeypatch.setenv("RDDF_WORK_ROOT", work_root)
    monkeypatch.setenv("RDDF_STATE_ROOT", str(tmp_path))
    monkeypatch.setenv("RDDF_PAIR_FILE", str(_write_pair(tmp_path, "active", work_root=work_root)))
    # ledger 存在但无该 backend 的 outcome
    (tmp_path / "ledger.jsonl").write_text(json.dumps({"backend_session_id": "ses_other", "outcome": "succeeded"}) + "\n")
    s = RddfSession(session_id="rds_deadbeef0001", kind="stage_builder",
                    execution_session_id="ses_backend_1", state="active", execution_scope="delegate")
    assert delegate_staleness(s) is False


def test_delegate_staleness_pair_active_long_task_not_misjudged(tmp_path, monkeypatch):
    """pair active 且匹配同一 backend ⇒ 不误判（长任务）。"""
    from skills.rddf_session.scripts.rddf_session_pkg._commands import delegate_staleness
    from skills.rddf_session.scripts.rddf_session_pkg._types import RddfSession

    work_root = str(tmp_path / "work")
    os.makedirs(work_root, exist_ok=True)
    monkeypatch.setenv("RDDF_WORK_ROOT", work_root)
    monkeypatch.setenv("RDDF_STATE_ROOT", str(tmp_path))
    monkeypatch.setenv("RDDF_PAIR_FILE", str(_write_pair(tmp_path, "dispatching", work_root=work_root)))
    s = RddfSession(session_id="rds_deadbeef0001", kind="stage_builder",
                    execution_session_id="ses_backend_1", state="active", execution_scope="delegate")
    assert delegate_staleness(s) is False


def test_delegate_staleness_fail_open_missing_pair_and_ledger(tmp_path, monkeypatch):
    """pair 缺失 + ledger 缺失 ⇒ 两信号均不成立 ⇒ 不判 stale。"""
    from skills.rddf_session.scripts.rddf_session_pkg._commands import delegate_staleness
    from skills.rddf_session.scripts.rddf_session_pkg._types import RddfSession

    work_root = str(tmp_path / "work")
    os.makedirs(work_root, exist_ok=True)
    monkeypatch.setenv("RDDF_WORK_ROOT", work_root)
    monkeypatch.setenv("RDDF_STATE_ROOT", str(tmp_path))
    monkeypatch.setenv("RDDF_PAIR_FILE", str(tmp_path / "no-pair.json"))
    s = RddfSession(session_id="rds_deadbeef0001", kind="stage_builder",
                    execution_session_id="ses_backend_1", state="active", execution_scope="delegate")
    assert delegate_staleness(s) is False


def test_delegate_staleness_fail_open_corrupt_pair(tmp_path, monkeypatch):
    """pair.json 损坏 ⇒ 信号 (a) 不成立；无 ledger ⇒ 不判 stale。"""
    from skills.rddf_session.scripts.rddf_session_pkg._commands import delegate_staleness
    from skills.rddf_session.scripts.rddf_session_pkg._types import RddfSession

    work_root = str(tmp_path / "work")
    os.makedirs(work_root, exist_ok=True)
    pair = tmp_path / "pair.json"
    pair.write_text("{not json")
    monkeypatch.setenv("RDDF_WORK_ROOT", work_root)
    monkeypatch.setenv("RDDF_STATE_ROOT", str(tmp_path))
    monkeypatch.setenv("RDDF_PAIR_FILE", str(pair))
    s = RddfSession(session_id="rds_deadbeef0001", kind="stage_builder",
                    execution_session_id="ses_backend_1", state="active", execution_scope="delegate")
    assert delegate_staleness(s) is False


def test_delegate_staleness_bad_jsonl_line_skipped(tmp_path, monkeypatch):
    """ledger 坏行跳过；后面的有效终端 outcome 仍可命中。"""
    from skills.rddf_session.scripts.rddf_session_pkg._commands import delegate_staleness
    from skills.rddf_session.scripts.rddf_session_pkg._types import RddfSession

    work_root = str(tmp_path / "work")
    os.makedirs(work_root, exist_ok=True)
    state_root = tmp_path / "state_root"
    (state_root / ".rddf" / "state").mkdir(parents=True)
    (state_root / ".rddf" / "state" / "ledger.jsonl").write_text(
        "not-json{\n" + json.dumps({"backend_session_id": "ses_backend_1", "outcome": "blocked", "blocked_reason": "x"}) + "\n"
    )
    monkeypatch.setenv("RDDF_WORK_ROOT", work_root)
    monkeypatch.setenv("RDDF_STATE_ROOT", str(state_root))
    monkeypatch.setenv("RDDF_PAIR_FILE", str(state_root / ".rddf" / "state" / "pair.json"))
    s = RddfSession(session_id="rds_deadbeef0001", kind="stage_builder",
                    execution_session_id="ses_backend_1", state="active", execution_scope="delegate")
    assert delegate_staleness(s) is True


def test_delegate_staleness_local_scope_never_stale(tmp_path, monkeypatch):
    """execution_scope=local（含旧记录归一化后形态）永不判 stale。"""
    from skills.rddf_session.scripts.rddf_session_pkg._commands import delegate_staleness
    from skills.rddf_session.scripts.rddf_session_pkg._types import RddfSession

    work_root = str(tmp_path / "work")
    os.makedirs(work_root, exist_ok=True)
    monkeypatch.setenv("RDDF_WORK_ROOT", work_root)
    monkeypatch.setenv("RDDF_STATE_ROOT", str(tmp_path))
    monkeypatch.setenv("RDDF_PAIR_FILE", str(tmp_path / "no-pair.json"))
    s = RddfSession(session_id="rds_deadbeef0001", kind="stage_builder",
                    execution_session_id="ses_backend_1", state="active", execution_scope="local")
    assert delegate_staleness(s) is False


def test_delegate_staleness_multi_delegate_match_by_execution_session_id(tmp_path, monkeypatch):
    """多 delegate 记录按 execution_session_id 各自匹配。"""
    from skills.rddf_session.scripts.rddf_session_pkg._commands import delegate_staleness
    from skills.rddf_session.scripts.rddf_session_pkg._types import RddfSession

    work_root = str(tmp_path / "work")
    os.makedirs(work_root, exist_ok=True)
    pair = tmp_path / "pair.json"
    pair.write_text(json.dumps({"version": "pair-v2", "pairs": {
        "ses_alive": {"front_session_id": "ses_f", "work_root": work_root, "state": "active"},
    }}))
    monkeypatch.setenv("RDDF_WORK_ROOT", work_root)
    monkeypatch.setenv("RDDF_STATE_ROOT", str(tmp_path))
    monkeypatch.setenv("RDDF_PAIR_FILE", str(pair))
    alive = RddfSession(session_id="rds_deadbeef0001", kind="stage_builder",
                        execution_session_id="ses_alive", state="active", execution_scope="delegate")
    dead = RddfSession(session_id="rds_deadbeef0002", kind="stage_builder",
                       execution_session_id="ses_dead", state="active", execution_scope="delegate")
    assert delegate_staleness(alive) is False
    assert delegate_staleness(dead) is True


def _run_sessions_cli(tmp_path, args, *, env_extra=None):
    cmd = [sys.executable, "-m", "_lib.cli", "sessions"] + args
    env = os.environ.copy()
    env["RDDF_PROJECT_ROOT"] = str(tmp_path)
    env.pop("OPENCODE_SESSION_ID", None)
    if env_extra:
        env.update(env_extra)
    return _sp.run(cmd, cwd=str(Path(__file__).resolve().parents[2]),
                   capture_output=True, text=True, env=env)


def test_sessions_show_and_list_stale_delegate(tmp_path, monkeypatch):
    """AC-1：show 含 effective_state: stale-delegate；list STATE=STALE；正常 delegate 不标记。"""
    work_root = tmp_path
    (work_root / ".rddf" / "state").mkdir(parents=True)
    sid_stale = "rds_deadbeef0001"
    sid_ok = "rds_deadbeef0002"
    data = {"version": 1, "sessions": [
        {"session_id": sid_stale, "kind": "stage_builder", "execution_session_id": "ses_dead",
         "parent_session_id": None, "goal": {"intent": "rdd-builder"},
         "state": "active", "attached_changes": [], "context_pointer": None,
         "started_at": "2026-12-23T00:00:00Z", "last_heartbeat": "2026-12-23T00:00:00Z",
         "ended_at": None, "end_reason": None, "front_session_id": "ses_f",
         "owner_source": "pair_lookup", "execution_scope": "delegate"},
        {"session_id": sid_ok, "kind": "stage_builder", "execution_session_id": "ses_alive",
         "parent_session_id": None, "goal": {"intent": "rdd-builder"},
         "state": "active", "attached_changes": [], "context_pointer": None,
         "started_at": "2026-12-23T00:00:01Z", "last_heartbeat": "2026-12-23T00:00:01Z",
         "ended_at": None, "end_reason": None, "front_session_id": "ses_f",
         "owner_source": "pair_lookup", "execution_scope": "delegate"},
    ]}
    (work_root / ".rddf" / "state" / "sessions.json").write_text(json.dumps(data))
    pair = _write_pair(tmp_path, "active", work_root=str(work_root), backend_sid="ses_alive")
    env = _delegate_env(tmp_path, work_root=str(work_root), pair=pair, state_root=tmp_path)

    r_show = _run_sessions_cli(work_root, ["show", sid_stale], env_extra=env)
    assert r_show.returncode == 0
    assert "effective_state:           stale-delegate" in r_show.stdout

    r_show_ok = _run_sessions_cli(work_root, ["show", sid_ok], env_extra=env)
    assert "effective_state:           stale-delegate" not in r_show_ok.stdout
    assert "effective_state:           active" in r_show_ok.stdout

    r_list = _run_sessions_cli(work_root, ["list"], env_extra=env)
    assert r_list.returncode == 0
    # stale row shows STALE, alive shows active
    lines = [ln for ln in r_list.stdout.splitlines() if sid_stale in ln or sid_ok in ln]
    stale_line = [ln for ln in lines if sid_stale in ln][0]
    ok_line = [ln for ln in lines if sid_ok in ln][0]
    assert "STALE" in stale_line
    assert "STALE" not in ok_line
    assert "active" in ok_line.lower()


def test_sessions_gc_reports_stale_delegate_but_does_not_mutate(tmp_path):
    """AC-2 + AC-5：gc 只报告计数，不转 orphaned、不删、不改写 sessions.json。"""
    work_root = tmp_path
    sessions_path = work_root / ".rddf" / "state" / "sessions.json"
    sessions_path.parent.mkdir(parents=True)
    sid = "rds_deadbeef0001"
    _seed_delegate_active(sessions_path, session_id=sid, execution_session_id="ses_dead")
    # pair 存在但无占槽条目（idle）⇒ stale
    pair = _write_pair(tmp_path, "idle", work_root=str(work_root), backend_sid="ses_dead")
    env = _delegate_env(tmp_path, work_root=str(work_root), pair=pair, state_root=tmp_path)
    before = _sha256(sessions_path)

    r = _run_sessions_cli(work_root, ["gc"], env_extra=env)
    assert r.returncode == 0
    assert "stale delegate sessions: 1" in r.stdout
    assert sid in r.stdout

    after = json.loads(sessions_path.read_text())
    rec = after["sessions"][0]
    assert rec["state"] == "active"
    assert rec["session_id"] == sid
    assert _sha256(sessions_path) == before


def test_sessions_list_show_readonly_sha256(tmp_path):
    """AC-5：list/show 运行前后 sessions.json sha256 不变。"""
    work_root = tmp_path
    sessions_path = work_root / ".rddf" / "state" / "sessions.json"
    sessions_path.parent.mkdir(parents=True)
    sid = "rds_deadbeef0001"
    _seed_delegate_active(sessions_path, session_id=sid, execution_session_id="ses_dead")
    pair = _write_pair(tmp_path, "idle", work_root=str(work_root), backend_sid="ses_dead")
    env = _delegate_env(tmp_path, work_root=str(work_root), pair=pair, state_root=tmp_path)
    before = _sha256(sessions_path)

    r1 = _run_sessions_cli(work_root, ["list"], env_extra=env)
    r2 = _run_sessions_cli(work_root, ["show", sid], env_extra=env)
    assert r1.returncode == 0
    assert r2.returncode == 0
    assert _sha256(sessions_path) == before
