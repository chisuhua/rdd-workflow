"""Tests for the planner-feedback JSON Schema (AC-1 / AC-2).

The schema is the machine-readable contract of `.rddf/state/.planner-feedback.json`
— the file whose docstring already pointed at it (`_lib/planner_feedback.py:8`)
before this change.

Isolation note: the state file is gitignored and therefore **absent in a linked
worktree** ⇒ the "accepts the real file" assertion is skipped when the file is
missing; the synthetic-entry assertions always run.
"""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import jsonschema
import pytest

from _lib.planner_feedback import (
    VALID_KINDS,
    VALID_SEVERITIES,
    VALID_STATUSES,
    FeedbackEntry,
)

_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = _ROOT / "_lib" / "schemas" / "planner_feedback_schema.json"


def _valid_entry() -> dict:
    """One entry that must satisfy the schema (mirrors the real writer)."""
    return {
        "feedback_id": "pf-20261215-001",
        "kind": "unmapped_proposal",
        "severity": "critical",
        "status": "open",
        "fingerprint": "a3f7b2c1e9d4f5a8",
        "proposal": "demo",
        "theme": "",
        "related_adr_ids": [],
        "message": "m",
        "suggested_action": "a",
        "created_at": "2026-12-15T00:00:00+00:00",
        "last_seen_at": "2026-12-15T00:00:00+00:00",
        "acknowledged_at": None,
        "resolved_at": None,
        "resolved_by": None,
        "dismissed_at": None,
        "dismissed_by": None,
        "computed_from": {"state_revision": 1, "arch_handoff_revision": 0,
                           "codebase_commit": "", "adr_fingerprint": None},
        "stale": False,
    }


def _valid_doc() -> dict:
    return {
        "schema": "planner-feedback-v1",
        "version": 1,
        "owner": "rdd-planner",
        "branch": "master",
        "worktree_root": "/tmp/x",
        "codebase_commit": "",
        "arch_handoff_revision": 0,
        "state_revision": 1,
        "planner_state_last_sync_at": "2026-12-15T00:00:00+00:00",
        "feedbacks": [_valid_entry()],
        "summary": {
            "open_critical": 1, "open_warning": 0, "open_info": 0,
            "acknowledged": 0, "resolved": 0, "dismissed": 0,
        },
    }


def test_schema_file_exists():
    assert SCHEMA_PATH.is_file(), "缺 _lib/schemas/planner_feedback_schema.json"


def test_schema_accepts_a_synthetic_valid_document():
    jsonschema.validate(_valid_doc(), json.loads(SCHEMA_PATH.read_text()))


def test_schema_accepts_the_real_repo_file_when_present():
    """AC-1：接受真实文件（worktree 里该文件被 gitignore ⇒ skip）。"""
    real = _ROOT / ".rddf" / "state" / ".planner-feedback.json"
    if not real.is_file():
        pytest.skip("state file absent (gitignored / linked worktree)")
    jsonschema.validate(json.loads(real.read_text()), json.loads(SCHEMA_PATH.read_text()))


def test_required_set_equals_dataclass_required_fields():
    """AC-2：schema 的 items.required == FeedbackEntry 无默认值的字段集。"""
    schema = json.loads(SCHEMA_PATH.read_text())
    required = set(schema["properties"]["feedbacks"]["items"]["required"])
    expected = {
        f.name
        for f in dataclasses.fields(FeedbackEntry)
        if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING
    }
    assert required == expected


def test_enums_match_code_constants():
    """AC-2：三个 enum 必须等于代码常量（防「手写 schema 与代码各自演化」）。"""
    schema = json.loads(SCHEMA_PATH.read_text())
    item = schema["properties"]["feedbacks"]["items"]["properties"]
    assert set(item["kind"]["enum"]) == set(VALID_KINDS)
    assert set(item["severity"]["enum"]) == set(VALID_SEVERITIES)
    assert set(item["status"]["enum"]) == set(VALID_STATUSES)


def test_items_forbid_extra_keys():
    """「多键」正是要抓的形态（router 曾写 `from_builder`）。"""
    schema = json.loads(SCHEMA_PATH.read_text())
    assert schema["properties"]["feedbacks"]["items"]["additionalProperties"] is False


def test_extra_key_is_rejected():
    entry = _valid_entry()
    entry["from_builder"] = True
    doc = _valid_doc()
    doc["feedbacks"] = [entry]
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(doc, json.loads(SCHEMA_PATH.read_text()))


def test_top_level_required_is_the_writer_intersection():
    """顶层 required 必须是 compute(11 键) ∩ router-bootstrap(5 键) 的交集。"""
    schema = json.loads(SCHEMA_PATH.read_text())
    assert set(schema["required"]) == {"schema", "version", "owner", "feedbacks", "summary"}
