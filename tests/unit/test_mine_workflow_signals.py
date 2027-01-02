"""流程信号检测器（AC-7）：纯函数直接调用（不经 CLI / bats）。"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "skills" / "session-lesson-mining" / "scripts" / "mine_workflow_signals.py"
FRAG = REPO / "tests" / "fixtures" / "rddf_session_events_fragment"
WF = REPO / "tests" / "fixtures" / "workflow_signals"
CLEAN = WF / "clean"

ALLOWED_CONTEXT_KEYS = {
    "session_id", "kind", "parent_session_id",
    "owner_opencode_session_id", "parent_missing", "end_reason",
}


def _load():
    import sys
    spec = importlib.util.spec_from_file_location("mine_workflow_signals", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["mine_workflow_signals"] = mod
    spec.loader.exec_module(mod)
    return mod


mws = _load()


def test_finding_dataclass_shape():
    assert isinstance(mws.Finding, type)
    f = mws.Finding("stage_dangling", "rds_x", "stage_builder", "2026-12-27T00:00:00+00:00",
                    "ses_owner")
    assert f.detector == "stage_dangling"
    assert f.session_id == "rds_x"
    assert f.kind == "stage_builder"
    assert f.ts == "2026-12-27T00:00:00+00:00"
    assert f.owner == "ses_owner"


def test_detect_stage_dangling_on_real_fragment():
    got = mws.detect_stage_dangling(FRAG)
    # 片段里 3 条 phase_started 均无 phase_completed
    assert {f.session_id for f in got} == {
        "rds_000000000001", "rds_000000000002", "rds_000000000003",
    }
    assert all(isinstance(f, mws.Finding) and f.detector == "stage_dangling" for f in got)
    f0 = next(f for f in got if f.session_id == "rds_000000000001")
    assert f0.kind == "stage_builder"
    assert f0.ts == "2026-11-20T10:00:00+00:00"
    assert f0.owner == "ses_fixture_0001"


def test_detect_verifier_without_builder_on_real_fragment():
    got = mws.detect_verifier_without_builder(FRAG)
    assert len(got) == 1
    f = got[0]
    assert f.detector == "verifier_without_builder"
    assert f.session_id == "rds_000000000002"
    assert f.ts == "2026-11-20T10:05:00+00:00"
    assert f.owner == "ses_fixture_0001"


def test_clean_fixture_yields_no_stage_or_verifier_findings():
    assert mws.detect_stage_dangling(CLEAN) == []
    assert mws.detect_verifier_without_builder(CLEAN) == []


def test_clean_fixture_yields_no_workflow_findings_at_all(tmp_path):
    """AC-3：干净事件流（含无 db 的 skip 情形）四个检测器均不误报。"""
    assert mws.detect_stage_dangling(CLEAN) == []
    assert mws.detect_verifier_without_builder(CLEAN) == []
    assert mws.detect_phase_retry(CLEAN) == []
    assert mws.detect_handoff_churn(CLEAN, db_path=tmp_path / "no-such.db") == []


def test_detect_phase_retry_on_fixture():
    got = mws.detect_phase_retry(WF)
    assert len(got) == 1
    f = got[0]
    assert f.detector == "phase_retry"
    assert f.owner == "ses_retry_owner"
    assert f.kind == "stage_builder"
    assert f.count == 2
    # detail 含各次 session_id 与 ts
    assert "rds_aa0000000001" in f.detail and "rds_aa0000000002" in f.detail
    assert "2026-12-27T01:00:00+00:00" in f.detail
    assert "2026-12-27T21:00:00+00:00" in f.detail
    assert f.ts == "2026-12-27T01:00:00+00:00"


def test_detect_phase_retry_outside_window_does_not_fire():
    # 同 fixture，窗口设为 1h 后两次 started 相差 20h ⇒ 不报
    assert mws.detect_phase_retry(WF, window_hours=1) == []


def _mk_db(tmp_path, rows):
    db = tmp_path / "opencode.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE session (id text PRIMARY KEY, parent_id text)")
    con.execute(
        "CREATE TABLE session_part (message_id text, session_id text, ordinal integer,"
        " type text, time_created integer, time_updated integer, data text,"
        " PRIMARY KEY(message_id, ordinal))"
    )
    for i, (sid, name, ms) in enumerate(rows):
        con.execute("INSERT OR IGNORE INTO session VALUES (?, ?)", (sid, None))
        con.execute(
            "INSERT INTO session_part VALUES (?,?,?,?,?,?,?)",
            (f"m{i}", sid, 0, "tool", ms, ms,
             json.dumps({"name": name}, ensure_ascii=False)),
        )
    con.commit()
    con.close()
    return db


def test_detect_handoff_churn_from_db(tmp_path):
    state = tmp_path / "state"
    (state / "handoff").mkdir(parents=True)
    ms = int(datetime(2026, 12, 27, 1, tzinfo=timezone.utc).timestamp() * 1000)
    db = _mk_db(tmp_path, [
        ("ses_c1", "handoff_dispatch", ms),
        ("ses_c1", "handoff_resume", ms + 60_000),
        ("ses_c1", "handoff_dispatch", ms + 120_000),
    ])
    got = mws.detect_handoff_churn(state, db_path=db)
    assert len(got) == 1
    f = got[0]
    assert f.detector == "handoff_churn"
    assert f.session_id == "ses_c1"
    assert f.count >= 3
    assert "handoff_dispatch" in f.detail and "handoff_resume" in f.detail


def test_detect_handoff_churn_combines_db_and_handoff_directory(tmp_path):
    import os

    state = tmp_path / "state"
    hdir = state / "handoff"
    hdir.mkdir(parents=True)
    ms = int(datetime(2026, 12, 27, 1, tzinfo=timezone.utc).timestamp() * 1000)
    f = hdir / "ses_c2.json"
    f.write_text("{}", encoding="utf-8")
    os.utime(f, (ms / 1000 + 180, ms / 1000 + 180))
    db = _mk_db(tmp_path, [
        ("ses_c2", "handoff_dispatch", ms),
        ("ses_c2", "handoff_resume", ms + 60_000),
    ])
    got = mws.detect_handoff_churn(state, db_path=db)
    assert len(got) == 1
    assert got[0].session_id == "ses_c2"
    assert got[0].count == 3  # 2 条 tool 行 + 1 个 handoff/ 文件


def test_detect_handoff_churn_missing_db_is_skipped_not_empty_claim(tmp_path):
    state = tmp_path / "state"
    state.mkdir()
    got = mws.detect_handoff_churn(state, db_path=tmp_path / "none.db")
    assert got == []  # 不误报（skip 原因由 CLI 层写出，见 Task 4）


def test_workflow_signals_fixture_only_structural_fields():
    """AC-9：fixture 只含结构字段，不含会话正文 / 命令 / 绝对路径。"""
    for events in (WF / "events.jsonl", CLEAN / "events.jsonl"):
        lines = events.read_text(encoding="utf-8").splitlines()
        meta = json.loads(lines[0]).get("_meta") or {}
        assert meta.get("source") and meta.get("captured_at"), (events, meta)
        for line in lines[1:]:
            if not line.strip():
                continue
            row = json.loads(line)
            assert "message" not in row
            ctx = row.get("context") or {}
            assert set(ctx) <= ALLOWED_CONTEXT_KEYS, set(ctx) - ALLOWED_CONTEXT_KEYS
            for v in ctx.values():
                assert not (isinstance(v, str) and v.startswith("/"))
    readme = (WF / "README.md").read_text(encoding="utf-8")
    assert "2026-12-27" in readme and ("来源" in readme or "source" in readme.lower())


def test_scan_with_single_detector_does_not_open_session_db(tmp_path, monkeypatch):
    """AC-3①：未选中 handoff_churn ⇒ 不打开 sqlite，也不追加 session db missing。"""
    opened = []

    def _fake_connect(*args, **kwargs):
        opened.append(args)
        raise AssertionError("sqlite3.connect 不得被调用（未选中 handoff_churn）")

    monkeypatch.setattr(mws.sqlite3, "connect", _fake_connect)
    hits, skipped = mws.scan(tmp_path, db_path=tmp_path / "none.db",
                              detectors=["stage_dangling"])
    assert opened == []
    assert hits["stage_dangling"] == []
    assert all("session db missing" not in r for r in skipped), skipped
    assert set(hits) == set(mws.DETECTORS), hits.keys()


def test_unknown_detector_value_is_rejected_by_cli(tmp_path):
    """AC-5：`--detector 未知值` ⇒ 显式报错 + 用法提示 + 退出码非 0。"""
    import subprocess
    import sys
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--state-dir", str(tmp_path),
         "--db", str(tmp_path / "none.db"),
         "--detector", "no_such_detector", "--format", "json"],
        capture_output=True, text=True,
    )
    assert proc.returncode != 0, proc
    assert "no_such_detector" in (proc.stderr + proc.stdout), proc.stderr
    assert "usage" in (proc.stderr + proc.stdout).lower(), proc.stderr


def test_handoff_scan_sql_has_rowid_bounds(tmp_path, monkeypatch):
    """AC-3②：扫描 SQL 必须带边界条件（rowid 区间），不得是无界全表 LIKE。"""
    db = _mk_db(tmp_path, [("ses_c1", "handoff_dispatch", 1_767_000_000_000)])
    seen = []
    real_connect = mws.sqlite3.connect

    class _Wrap:
        def __init__(self, con):
            self._con = con

        def execute(self, sql, params=()):
            seen.append(sql)
            return self._con.execute(sql, params)

        def __getattr__(self, name):
            return getattr(self._con, name)

    def _connect(*args, **kwargs):
        return _Wrap(real_connect(*args, **kwargs))

    monkeypatch.setattr(mws.sqlite3, "connect", _connect)
    mws.detect_handoff_churn(tmp_path, db_path=db)
    scan_sql = [s for s in seen if "session_part" in s and "SELECT" in s]
    assert scan_sql, seen
    for sql in scan_sql:
        assert "rowid" in sql, sql


def test_handoff_churn_timeout_is_explicit_failure(tmp_path):
    """AC-1 后半：deadline 先到 ⇒ 显式失败（skipped 写原因），不得静默空表。"""
    db = _mk_db(tmp_path, [("ses_c1", "handoff_dispatch", 1_767_000_000_000)])
    errors = []
    mws.detect_handoff_churn(tmp_path, db_path=db, scan_timeout=0.0, errors=errors)
    assert any("超时" in e or "截断" in e for e in errors), errors


def test_handoff_churn_broken_db_is_explicit_failure(tmp_path):
    """AC-5 中段：DB 存在但不可用（缺表）⇒ 显式失败，不得静默空表。"""
    db = tmp_path / "broken.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE unrelated (x integer)")
    con.commit()
    con.close()
    errors = []
    got = mws.detect_handoff_churn(tmp_path, db_path=db, errors=errors)
    assert got == []
    assert errors, "DB 不可用必须显式报出（skipped 原因），不得静默空表"


def test_handoff_churn_hit_set_unchanged_on_fixture(tmp_path):
    """AC-2：族内相对窗口语义不变（首条早于窗口、末条在窗口内 ⇒ 仍报同一族）。"""
    state = tmp_path / "state"
    (state / "handoff").mkdir(parents=True)
    ms = int(datetime(2026, 12, 27, 1, tzinfo=timezone.utc).timestamp() * 1000)
    db = _mk_db(tmp_path, [
        ("ses_c1", "handoff_dispatch", ms - 30 * 3600 * 1000),   # 族内首条：窗口外（末条前 30h > 24h）
        ("ses_c1", "handoff_resume", ms - 2 * 3600 * 1000),
        ("ses_c1", "handoff_dispatch", ms),
        ("ses_c1", "handoff_resume", ms + 60_000),
    ])
    got = mws.detect_handoff_churn(state, db_path=db, window_hours=24)
    assert len(got) == 1, got
    assert got[0].session_id == "ses_c1"
    assert got[0].count == 3, got[0].count   # 窗口 = 以末条为基准前推 24h（族内首条在窗口外）
    # ts = 窗口内最早一条命中（族内首条在窗口外 ⇒ 不进窗口）
    assert got[0].ts == datetime.fromtimestamp(
        (ms - 2 * 3600 * 1000) / 1000, tz=timezone.utc).isoformat(), got[0].ts
