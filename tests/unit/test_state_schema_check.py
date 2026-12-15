"""Tests for state_schema_check (cat-1)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

# Inject scripts dir + checks dir
_SCRIPTS_DIR = Path(__file__).parent.parent.parent / "skills" / "rdd-doctor" / "scripts"
_CHECKS_DIR = _SCRIPTS_DIR / "checks"
sys.path.insert(0, str(_SCRIPTS_DIR))

from doctor_render import Finding, Severity  # noqa: E402
from checks.state_schema_check import _STATE_FILES, _resolve_schema_dir, run as run_check  # noqa: E402

_PACKAGE_SCHEMA_DIR = Path(__file__).parent.parent.parent / "_lib" / "schemas"


def _write_state(tmp_path: Path, name: str, data: dict) -> Path:
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    f = state / name
    f.write_text(json.dumps(data))
    return f


def _valid_iteration() -> dict:
    return {
        "version": 5,
        "updated_at": "2026-08-07T00:00:00+00:00",
        "current_phase": "v2.1",
        "changes": [],
    }


def _setup_real_lib_with_iteration_schema(tmp_path: Path) -> None:
    real_lib = tmp_path / "_lib" / "schemas"
    real_lib.mkdir(parents=True)
    schema_path = real_lib / "iteration_schema.json"
    schema_path.write_text(json.dumps({
        "version": {"const": "v1"},
        "$schema": "http://json-schema.org/draft-07/schema#",
        "type": "object",
        "required": ["version", "updated_at", "current_phase", "changes"],
        "additionalProperties": False,
        "properties": {
            "version": {"type": "integer"},
            "updated_at": {"type": "string"},
            "current_phase": {"type": "string"},
            "changes": {"type": "array"},
        },
    }))


def test_healthy_state_returns_no_findings(tmp_path: Path):
    _setup_real_lib_with_iteration_schema(tmp_path)
    _write_state(tmp_path, "iteration.json", _valid_iteration())
    findings = run_check(project_root=tmp_path)
    assert findings == []


def test_missing_required_field_reports_critical(tmp_path: Path):
    _setup_real_lib_with_iteration_schema(tmp_path)
    bad = _valid_iteration()
    del bad["current_phase"]
    _write_state(tmp_path, "iteration.json", bad)
    findings = run_check(project_root=tmp_path)
    assert any(f.severity == Severity.CRITICAL for f in findings)
    assert any("current_phase" in f.snippet for f in findings)


def test_no_state_directory_emits_no_findings(tmp_path: Path):
    """Empty project (fresh) is OK — INFO not finding."""
    findings = run_check(project_root=tmp_path)
    assert findings == []


def test_uses_real_lib_path_not_shim(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Verify state check resolves _lib/schemas/ from real location, not shim."""
    _write_state(tmp_path, "iteration.json", _valid_iteration())

    # Create real _lib/schemas/ with valid iteration schema
    _setup_real_lib_with_iteration_schema(tmp_path)

    # Create shim skills/_lib/schemas/ with WRONG schema (catches if shim is used)
    shim_lib = tmp_path / "skills" / "_lib" / "schemas"
    shim_lib.mkdir(parents=True)
    (shim_lib / "iteration_schema.json").write_text('{"WRONG": "schema"}')

    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    findings = run_check(project_root=tmp_path)
    # If real path is used: passes. If shim: would fail with CRITICAL.
    assert findings == []


def test_external_ref_in_schema_is_resolved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Schemas with external $ref must be resolved via referencing.Registry.

    Regression test for: iteration_schema.json has
    `$ref: "feature_view_schema.json"` (line 150), and the check was
    raising `_WrappedReferencingError: Unresolvable: feature_view_schema.json`
    because it built `Draft7Validator(schema)` without a Registry.
    """
    real_schemas = tmp_path / "_lib" / "schemas"
    real_schemas.mkdir(parents=True)
    # iteration_schema.json with an external $ref to feature_view_schema.json
    (real_schemas / "iteration_schema.json").write_text(json.dumps({
        "$schema": "http://json-schema.org/draft-07/schema#",
        "$id": "iteration_schema.json",
        "type": "object",
        "required": ["version"],
        "additionalProperties": False,
        "properties": {
            "version": {"type": "integer"},
            "feature_view": {
                "$ref": "feature_view_schema.json",
            },
        },
    }))
    # The external schema that gets $ref'd
    (real_schemas / "feature_view_schema.json").write_text(json.dumps({
        "$schema": "http://json-schema.org/draft-07/schema#",
        "$id": "feature_view_schema.json",
        "type": "object",
        "required": ["schema_version"],
        "properties": {
            "schema_version": {"type": "integer"},
        },
    }))

    _write_state(tmp_path, "iteration.json", {
        "version": 5,
        "feature_view": {"schema_version": 1},
    })

    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    findings = run_check(project_root=tmp_path)

    # Must NOT raise _WrappedReferencingError / Unresolvable
    assert all(
        "Unresolvable" not in f.snippet and "_WrappedReferencingError" not in f.snippet
        for f in findings
    ), f"external $ref not resolved: {[f.snippet for f in findings]}"
    # And the data is valid against the schema
    assert findings == []


def test_state_files_includes_cross_repo_schemas():
    """The 6 new cross-repo federation schemas must be in _STATE_FILES mapping."""
    expected = {
        ".cross-repo-pending.json",
        ".cross-repo-audit.jsonl",
        ".mcp-trace.jsonl",
        ".contract-cache.json",
        ".cross-repo-deps-cache.json",
        ".hub-metrics.json",
    }
    actual = set(_STATE_FILES.keys())
    missing = expected - actual
    assert not missing, f"Missing cross-repo state file mappings: {missing}"
    assert _STATE_FILES[".cross-repo-pending.json"] == "cross_repo_pending_schema.json"
    assert _STATE_FILES[".cross-repo-audit.jsonl"] == "cross_repo_audit_schema.json"
    assert _STATE_FILES[".mcp-trace.jsonl"] == "mcp_trace_schema.json"
    assert _STATE_FILES[".contract-cache.json"] == "contract_cache_schema.json"
    assert _STATE_FILES[".cross-repo-deps-cache.json"] == "cross_repo_deps_cache_schema.json"
    assert _STATE_FILES[".hub-metrics.json"] == "hub_metrics_schema.json"


def test_jsonl_file_not_misreported(tmp_path: Path):
    """G2 rdd-doctor bug: JSONL file with multiple lines should NOT be
    flagged as 'invalid JSON: Extra data' (json.load single-doc parser bug).
    """
    # Create real _lib/schemas/ dir so resolve_real_lib_path finds the schema
    real_schemas = tmp_path / "_lib" / "schemas"
    real_schemas.mkdir(parents=True, exist_ok=True)
    (real_schemas / "mcp_trace_schema.json").write_text(json.dumps({
        "$schema": "http://json-schema.org/draft-07/schema#",
        "type": "object",
        "additionalProperties": True,
        "required": ["version", "timestamp", "direction", "tool_name",
                      "actor_repo", "args_hash", "result_status"],
        "properties": {
            "version": {"type": "integer", "const": 1},
            "timestamp": {"type": "string", "format": "date-time"},
            "direction": {"type": "string", "enum": ["hub-to-spoke", "spoke-to-hub"]},
            "tool_name": {"type": "string"},
            "actor_repo": {"type": "string"},
            "args_hash": {"type": "string"},
            "result_status": {"type": "string", "enum": ["success", "error"]},
        },
    }))

    # Write a multi-line JSONL file
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    (state / ".mcp-trace.jsonl").write_text(
        "\n".join([
            json.dumps({"tool": "a", "ts": 1}),
            json.dumps({"tool": "b", "ts": 2}),
            json.dumps({"tool": "c", "ts": 3}),
        ]) + "\n"
    )

    # Run the check — must NOT raise "Extra data"
    findings = run_check(project_root=tmp_path)
    extra_data = [f for f in findings if "Extra data" in f.snippet]
    assert not extra_data, (
        f"JSONL misreported as Extra data: {[f.snippet for f in extra_data]}"
    )

# ── ADR-0064 Decision 5 / AC-2：doctor 与读取入口共用同一归一化 ─────────────
_REPO_SCHEMA = Path(__file__).parent.parent.parent / "_lib" / "schemas" / "sessions_schema.json"


def _setup_sessions_schema(tmp_path: Path) -> None:
    target = tmp_path / "_lib" / "schemas" / "sessions_schema.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_REPO_SCHEMA.read_text(encoding="utf-8"), encoding="utf-8")


def _legacy_session_record() -> dict:
    return {
        "session_id": "rds_aaaabbbbcccc",
        "kind": "stage_plan",
        "owner_opencode_session_id": "ses_legacy",
        "state": "active",
        "started_at": "2026-12-02T00:00:00+00:00",
        "last_heartbeat": "2026-12-02T00:05:00+00:00",
    }


def test_sessions_with_legacy_field_name_is_not_critical(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """存量旧字段名不得被 schema 拒（否则 doctor 会对健康项目报 CRITICAL）。"""
    _setup_sessions_schema(tmp_path)
    _write_state(tmp_path, "sessions.json", {"version": 1, "sessions": [_legacy_session_record()]})
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    findings = run_check(project_root=tmp_path)
    assert findings == []


def test_sessions_missing_required_field_still_critical(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """归一化不得把真错静音：缺 required 字段仍然 CRITICAL。"""
    _setup_sessions_schema(tmp_path)
    bad = _legacy_session_record()
    del bad["kind"]
    _write_state(tmp_path, "sessions.json", {"version": 1, "sessions": [bad]})
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    findings = run_check(project_root=tmp_path)
    assert any(f.severity == Severity.CRITICAL for f in findings)


def test_sessions_document_missing_sessions_key_is_critical(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """文档级 required 门不被归一化掩盖：缺 `sessions` 键仍 CRITICAL。"""
    _setup_sessions_schema(tmp_path)
    _write_state(tmp_path, "sessions.json", {"version": 1})
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    findings = run_check(project_root=tmp_path)
    assert any(f.severity == Severity.CRITICAL for f in findings)


def _minimal_valid_states() -> dict:
    return {
        "iteration.json": {
            "version": 5,
            "updated_at": "2026-01-01T00:00:00+00:00",
            "current_phase": "default",
            "changes": [],
        },
        "sessions.json": {"version": 1, "sessions": []},
        ".cross-repo-deps-cache.json": {
            "version": 1,
            "cache_generated_at": "2026-01-01T00:00:00+00:00",
            "spokes": [],
            "dependency_graph": {"nodes": [], "edges": []},
        },
    }


def test_resolve_schema_dir_falls_back_to_package(tmp_path: Path):
    """无 _lib/ 的项目 ⇒ 返回包根 _lib/schemas（项目根优先、回落包根）。"""
    resolved = _resolve_schema_dir(tmp_path).resolve()
    assert resolved == _PACKAGE_SCHEMA_DIR.resolve()


def test_resolve_schema_dir_project_override(tmp_path: Path):
    """项目根有 _lib/schemas/iteration_schema.json ⇒ 返回项目根那份（override）。"""
    project_schemas = tmp_path / "_lib" / "schemas"
    project_schemas.mkdir(parents=True)
    (project_schemas / "iteration_schema.json").write_text("{}")
    resolved = _resolve_schema_dir(tmp_path).resolve()
    assert resolved == project_schemas.resolve()


def test_resolve_schema_dir_symlink_equivalence(tmp_path: Path):
    """项目根 _lib 是指向包根的 symlink ⇒ resolve() 后与包根契约等价。"""
    pkg_root = Path(__file__).parent.parent.parent
    (tmp_path / "_lib").symlink_to(pkg_root / "_lib", target_is_directory=True)
    resolved = _resolve_schema_dir(tmp_path).resolve()
    assert resolved == _PACKAGE_SCHEMA_DIR.resolve()


def test_no_lib_project_no_schema_not_found(tmp_path: Path):
    """无 _lib/ 的临时项目 ⇒ 三个已知 state 文件不产生 schema not found。"""
    for name, data in _minimal_valid_states().items():
        _write_state(tmp_path, name, data)
    findings = run_check(project_root=tmp_path)
    assert not any("not found" in f.snippet for f in findings), [
        f.snippet for f in findings
    ]


def test_no_lib_project_validation_actually_runs(tmp_path: Path):
    """无 _lib/ 的临时项目里违反 schema 的 iteration.json ⇒ 必须产出 CRITICAL。"""
    bad = _minimal_valid_states()["iteration.json"]
    bad["changes"] = "not-a-list"
    _write_state(tmp_path, "iteration.json", bad)
    findings = run_check(project_root=tmp_path)
    assert any(
        f.severity == Severity.CRITICAL and "changes" in f.snippet for f in findings
    ), [f"{f.severity}: {f.snippet}" for f in findings]


def test_project_override_schema_used(tmp_path: Path):
    """项目自带 _lib/schemas 时优先用它（override 语义）。"""
    _setup_real_lib_with_iteration_schema(tmp_path)
    data = _minimal_valid_states()["iteration.json"]
    data["extra_field"] = 1  # 项目 schema additionalProperties: false ⇒ 应报红
    _write_state(tmp_path, "iteration.json", data)
    findings = run_check(project_root=tmp_path)
    assert any(f.severity == Severity.CRITICAL for f in findings)
