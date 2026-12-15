"""tests/unit/test_session_metrics.py — sessions schema const + v2 兼容断言.

ADR-0064 增补 B：顶层 `version.const` 是 schema 元数据基线，恒 `v1`；
能力谱系见 `properties.version.description`。`metrics` 属性已由
`cleanup-rddf-session-residue` AC-3 删除（全仓无生产者）。
"""
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
schema = json.loads((REPO_ROOT / "_lib" / "schemas" / "sessions_schema.json").read_text())
SESSION_PROPS = schema["$defs"]["Session"]["properties"]


def test_schema_version_const_is_v1():
    assert schema["version"]["const"] == "v1"


def test_session_schema_has_no_metrics_field():
    assert "metrics" not in SESSION_PROPS


def test_v2_entry_without_metrics_still_valid():
    """v2 data (no metrics field) must remain valid without a metrics property."""
    v2_entry = {
        "session_id": "rds_abcdef012345",
        "kind": "stage_arch",
        "state": "completed",
        "started_at": "2026-08-15T16:40:00+00:00",
        "last_heartbeat": "2026-08-15T16:50:00+00:00",
        "owner_opencode_session_id": "sess_test",
        "parent_session_id": None
    }
    # v2-style had 'stage'/'status'/'added_at' fields not in the schema
    # (renamed: stage→kind, status→state, added_at→started_at)
    assert 'kind' in SESSION_PROPS
    assert 'state' in SESSION_PROPS
    assert 'started_at' in SESSION_PROPS
    # ADR-0064 Decision 5: 旧字段名（owner_opencode_session_id）在读时归一化，
    # 所以兼容性断言作用在归一化之后的对象上。
    from _lib.session_normalize import normalize_session_record
    for k in normalize_session_record(v2_entry):
        assert k in SESSION_PROPS, f"v2 field {k} not in schema"
