"""终态入边补 phase_completed（AC-1 / AC-2 / AC-3 / AC-4）。"""
import json

from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator


def _events(path):
    if not path.is_file():
        return []
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def _coord(tmp_path):
    return RddfSessionCoordinator(sessions_file=str(tmp_path / "sessions.json"))


def _make_stale(coord, sid):
    data = coord._store.read_unlocked()
    for s in data["sessions"]:
        if s["session_id"] == sid:
            s["last_heartbeat"] = "2020-01-01T00:00:00+00:00"
    coord._store.atomic_write(data)


def _done(events_path, sid):
    return [e for e in _events(events_path)
            if e.get("event_type") == "phase_completed"
            and (e.get("context") or {}).get("session_id") == sid]


def test_orphaned_by_heartbeat_emits_phase_completed(tmp_path):
    coord = _coord(tmp_path)
    sid = coord.create_session(kind="stage_builder", owner_opencode_session_id="ses_a",
                               goal={"intent": "rdd-builder"})
    _make_stale(coord, sid)
    assert coord.check_heartbeat_timeouts() == [sid]
    evs = _done(tmp_path / "events.jsonl", sid)
    assert len(evs) == 1, evs
    ctx = evs[0]["context"]
    assert ctx["kind"] == "stage_builder"
    assert ctx["owner_opencode_session_id"] == "ses_a"
    assert ctx["end_reason"] == "heartbeat-timeout"


def test_abandon_emits_phase_completed(tmp_path):
    coord = _coord(tmp_path)
    sid = coord.create_session(kind="stage_builder", owner_opencode_session_id="ses_a", goal={})
    coord.abandon(sid)
    evs = _done(tmp_path / "events.jsonl", sid)
    assert len(evs) == 1, evs
    assert evs[0]["context"]["end_reason"] == "user-abandoned"
    assert evs[0]["context"]["owner_opencode_session_id"] == "ses_a"


def test_update_session_status_failed_emits_phase_completed(tmp_path):
    coord = _coord(tmp_path)
    sid = coord.create_session(kind="stage_builder", owner_opencode_session_id="ses_a", goal={})
    coord.update_session_status(sid, "failed", end_reason="delegate-blocked")
    evs = _done(tmp_path / "events.jsonl", sid)
    assert len(evs) == 1, evs
    assert evs[0]["context"]["end_reason"] == "delegate-blocked"


def test_update_session_status_completed_emits_phase_completed(tmp_path):
    coord = _coord(tmp_path)
    sid = coord.create_session(kind="stage_builder", owner_opencode_session_id="ses_a", goal={})
    coord.update_session_status(sid, "completed", end_reason="phase-3-archive")
    evs = _done(tmp_path / "events.jsonl", sid)
    assert len(evs) == 1, evs
    ctx = evs[0]["context"]
    assert ctx["kind"] == "stage_builder"
    assert ctx["owner_opencode_session_id"] == "ses_a"
    assert ctx["end_reason"] == "phase-3-archive"


def test_timeout_idempotent_when_event_exists(tmp_path):
    coord = _coord(tmp_path)
    sid = coord.create_session(kind="stage_builder", owner_opencode_session_id="ses_a", goal={})
    evp = tmp_path / "events.jsonl"
    evp.write_text(json.dumps({
        "event_type": "phase_completed", "ts": "2026-01-01T00:00:00+00:00",
        "context": {"session_id": sid, "kind": "stage_builder",
                    "owner_opencode_session_id": "ses_a", "end_reason": "pre-seeded"},
    }) + "\n")
    _make_stale(coord, sid)
    coord.check_heartbeat_timeouts()
    assert len(_done(evp, sid)) == 1  # 不得追加第二条


def test_heartbeat_timeout_readonly_writes_nothing(tmp_path):
    coord = _coord(tmp_path)
    sid = coord.create_session(kind="stage_builder", owner_opencode_session_id="ses_a", goal={})
    _make_stale(coord, sid)
    before_s = (tmp_path / "sessions.json").read_bytes()
    assert not (tmp_path / "events.jsonl").exists()
    assert coord.check_heartbeat_timeouts(readonly=True) == [sid]
    assert (tmp_path / "sessions.json").read_bytes() == before_s
    assert not (tmp_path / "events.jsonl").exists()


def test_heartbeat_timeout_event_write_failure_does_not_block(tmp_path):
    coord = _coord(tmp_path)
    sid = coord.create_session(kind="stage_builder", owner_opencode_session_id="ses_a", goal={})
    _make_stale(coord, sid)
    (tmp_path / "events.jsonl").mkdir()  # 让 append 的 open 失败（IsADirectoryError）
    assert coord.check_heartbeat_timeouts() == [sid]  # 不抛错
    data = json.loads((tmp_path / "sessions.json").read_text())
    assert [s for s in data["sessions"] if s["session_id"] == sid][0]["state"] == "orphaned"
