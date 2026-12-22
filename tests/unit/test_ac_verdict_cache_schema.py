"""Tests for .ac-verdict-<name>.json schema (v3 write format).

Per ADR-0034 §7.2 + Oracle §C: SHA-fingerprint verdict cache to avoid
double LLM calls between rdd-verifier and archive_gate_check.

The file is kept (per `openspec/specs/remove-ac-verifier-completely/spec.md`
"preserved archive-gate tests"): it tests the rdd-verifier cache schema, not
the removed ac-verifier skill. Assertions track the v3 write format
(`ac-verdict-cache-schema-v3-drift`): top-level metadata `version.const` stays
`"v1"`, payload `version` / `schema_version` are `3`, `verdict[].status` allows
`partial`, `evidence` items are `{tool, query, result_summary}` objects.
"""
import json
from pathlib import Path

import jsonschema
import pytest

SCHEMA = json.loads(
    Path("_lib/schemas/ac_verdict_cache_schema.json").read_text(encoding="utf-8")
)


def _v3_doc(verdict=None, **overrides):
    doc = {
        "schema_version": 3,
        "version": 3,
        "change": "test-change",
        "codebase_commit": "abc1234567",
        "verdict": verdict if verdict is not None else [
            {"ac_id": "AC-1", "status": "pass", "confidence": 0.95,
             "evidence": [{"tool": "Read", "query": "file:x", "result_summary": "ok"}],
             "reasoning": "All good"}
        ],
        "ran_at": "2026-08-26T00:00:00Z",
        "ran_by": "rdd-verifier",
    }
    doc.update(overrides)
    return doc


def test_schema_loads():
    assert SCHEMA["version"]["const"] == "v1"


def test_payload_versions_are_3():
    assert SCHEMA["properties"]["version"]["const"] == 3
    assert SCHEMA["properties"]["schema_version"]["const"] == 3


def test_valid_doc():
    jsonschema.validate(_v3_doc(), SCHEMA)


def test_valid_multi_ac_verdict():
    doc = _v3_doc(verdict=[
        {"ac_id": "AC-1", "status": "pass", "confidence": 0.9,
         "evidence": [{"tool": "Grep", "query": "x", "result_summary": "y"}],
         "reasoning": "ok"},
        {"ac_id": "AC-2", "status": "fail", "confidence": 0.7,
         "evidence": [{"tool": "Read", "query": "src/foo.py", "result_summary": "mismatch"}],
         "reasoning": "mismatch"},
    ], ran_by="archive_gate_check")
    jsonschema.validate(doc, SCHEMA)


def test_valid_partial_status():
    doc = _v3_doc(verdict=[
        {"ac_id": "AC-1", "status": "partial", "confidence": 0.6,
         "evidence": [{"tool": "Read", "query": "src/foo.py", "result_summary": "partial"}],
         "reasoning": "partially implemented"},
    ])
    jsonschema.validate(doc, SCHEMA)


def test_valid_optional_fields():
    doc = _v3_doc(
        verification_state=None, implementation_ref=None, failed_acs=[],
        source="rdd-verifier", ac_source="proposal",
    )
    jsonschema.validate(doc, SCHEMA)


def test_invalid_status():
    doc = _v3_doc(verdict=[
        {"ac_id": "AC-1", "status": "unknown", "confidence": 0.5,
         "evidence": [{"tool": "Read", "query": "x", "result_summary": "y"}],
         "reasoning": "x"}
    ])
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(doc, SCHEMA)


def test_invalid_ran_by():
    doc = _v3_doc(ran_by="INVALID")
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(doc, SCHEMA)


def test_invalid_ac_id_pattern():
    doc = _v3_doc(verdict=[
        {"ac_id": "BAD-ID", "status": "pass", "confidence": 0.5,
         "evidence": [{"tool": "Read", "query": "x", "result_summary": "y"}],
         "reasoning": "x"}
    ])
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(doc, SCHEMA)


def test_invalid_confidence_out_of_range():
    doc = _v3_doc(verdict=[
        {"ac_id": "AC-1", "status": "pass", "confidence": 1.5,
         "evidence": [{"tool": "Read", "query": "x", "result_summary": "y"}],
         "reasoning": "x"}
    ])
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(doc, SCHEMA)


def test_legacy_string_evidence_rejected():
    """v1-style string evidence is no longer valid in the v3 write format."""
    doc = _v3_doc(verdict=[
        {"ac_id": "AC-1", "status": "pass", "confidence": 0.9,
         "evidence": ["file:tests/test_foo.py:10"], "reasoning": "ok"}
    ])
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(doc, SCHEMA)
