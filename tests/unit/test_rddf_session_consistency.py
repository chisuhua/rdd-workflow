"""两面一致性核对函数（AC-5 / AC-7 / AC-8）。"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from _lib.rddf_session_consistency import check_consistency

REPO = Path(__file__).resolve().parents[2]
FIX = REPO / "tests" / "fixtures" / "rddf_session_consistency"
FRAG = REPO / "tests" / "fixtures" / "rddf_session_events_fragment"

ALLOWED_SESSION_KEYS = {"session_id", "kind", "ts", "state", "end_reason"}
ALLOWED_CONTEXT_KEYS = {
    "session_id", "kind", "parent_session_id",
    "owner_opencode_session_id", "parent_missing", "end_reason",
}


def test_consistent_fixture_zero_missing():
    r = check_consistency(FIX)
    assert r["terminal_count"] >= 1
    assert r["terminal_count"] == r["with_phase_completed_count"]
    assert r["missing_count"] == 0 and r["missing"] == []
    assert all("has_phase_completed" in s and "state" in s for s in r["sessions"])


def test_archived_sessions_are_included():
    r = check_consistency(FIX)
    archived = json.loads((FIX / "sessions.archive.json").read_text())
    arch_ids = {s["session_id"] for s in archived["sessions"]}
    assert arch_ids and arch_ids <= {s["session_id"] for s in r["sessions"]}


def test_historical_fragment_reports_missing_honestly():
    r = check_consistency(FRAG)
    assert r["missing_count"] == 3, r
    assert len(r["missing"]) == 3
    for s in r["sessions"]:
        assert s["has_phase_completed"] is False
        assert s["state"] in ("completed", "failed", "abandoned", "orphaned")


def test_repo_state_reports_shape_if_present():
    st = REPO / ".rddf" / "state"
    if not (st / "sessions.json").is_file():
        pytest.skip("no local .rddf/state")
    r = check_consistency(st)
    assert isinstance(r["missing_count"], int)
    assert r["terminal_count"] == r["with_phase_completed_count"] + r["missing_count"]


def test_cli_entry_prints_json():
    p = subprocess.run([sys.executable, "-m", "_lib.rddf_session_consistency", str(FIX)],
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)
    assert out["missing_count"] == 0


def test_fixture_header_has_source_and_date():
    for d in (FIX, FRAG):
        readme = (d / "README.md").read_text(encoding="utf-8")
        assert "2026-12-27" in readme and ("来源" in readme or "source" in readme.lower())
        first = (d / "events.jsonl").read_text(encoding="utf-8").splitlines()[0]
        meta = json.loads(first).get("_meta") or {}
        assert meta.get("source") and meta.get("captured_at")


def test_fixture_only_structural_fields():
    for d in (FIX, FRAG):
        for name in ("sessions.json", "sessions.archive.json"):
            p = d / name
            if not p.is_file():
                continue
            for s in json.loads(p.read_text(encoding="utf-8")).get("sessions", []):
                assert set(s) <= ALLOWED_SESSION_KEYS, (name, set(s) - ALLOWED_SESSION_KEYS)
                for v in s.values():
                    assert not (isinstance(v, str) and v.startswith("/")), (name, v)
        for line in (d / "events.jsonl").read_text(encoding="utf-8").splitlines()[1:]:
            if not line.strip():
                continue
            row = json.loads(line)
            ctx = row.get("context") or {}
            assert set(ctx) <= ALLOWED_CONTEXT_KEYS, set(ctx) - ALLOWED_CONTEXT_KEYS
            assert "message" not in row  # 不含会话正文
