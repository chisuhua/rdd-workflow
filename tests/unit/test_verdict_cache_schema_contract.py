"""Writer-contract tests: `verdict_cache()` output must validate against
`_lib/schemas/ac_verdict_cache_schema.json` (v3 write format).

Per `ac-verdict-cache-schema-v3-drift`: the schema is the exact contract of the
real v3 write format. Top-level metadata `version.const` stays `"v1"`; payload
`version` / `schema_version` are 3. The schema describes the **v3 write format
only** — a v2 cache is still readable by `read_verdict_cache` (reader check is
separate), so we do NOT require v2 docs to validate against the v3 schema.
"""
from __future__ import annotations

import json
from pathlib import Path

import jsonschema

from _lib.verifier.cache import read_verdict_cache, verdict_cache, verdict_cache_path
from _lib.verifier.protocol import VERDICT_ITEM_SCHEMA

SCHEMA = json.loads(
    Path("_lib/schemas/ac_verdict_cache_schema.json").read_text(encoding="utf-8")
)
VALIDATOR = jsonschema.Draft7Validator(SCHEMA)


def _item(ac_id="AC-1", status="pass"):
    return {
        "ac_id": ac_id,
        "status": status,
        "confidence": 0.9,
        "evidence": [{"tool": "Bash", "query": "pytest -q", "result_summary": "passed"}],
        "reasoning": "verified",
    }


def _doc(tmp_path, change="ch"):
    return json.loads(verdict_cache_path(tmp_path, change).read_text(encoding="utf-8"))


def test_default_args_validate(tmp_path):
    """Default args write null verification_state / implementation_ref."""
    verdict_cache(tmp_path, "ch", "abc1234", [_item()], ran_by="rdd-verifier")
    doc = _doc(tmp_path)
    VALIDATOR.validate(doc)
    assert doc["verification_state"] is None
    assert doc["implementation_ref"] is None


def test_with_ac_fingerprint_and_reason_validate(tmp_path):
    verdict_cache(
        tmp_path, "ch", "abc1234", [_item()],
        ran_by="rdd-verifier", verification_state="passed", failed_acs=[],
        implementation_ref="openspec/ch",
        ac_fingerprint="deadbeef" * 8, ac_source="proposal",
        ac_source_reason="proposal AC section",
    )
    doc = _doc(tmp_path)
    VALIDATOR.validate(doc)
    assert doc["ac_fingerprint"] == "deadbeef" * 8
    assert doc["ac_source_reason"] == "proposal AC section"


def test_without_optional_fields_validate(tmp_path):
    """ac_fingerprint / ac_source_reason are optional (only written when truthy)."""
    verdict_cache(tmp_path, "ch", "abc1234", [_item()], ran_by="rdd-verifier",
                  ac_fingerprint=None, ac_source_reason=None)
    doc = _doc(tmp_path)
    VALIDATOR.validate(doc)
    assert "ac_fingerprint" not in doc
    assert "ac_source_reason" not in doc


def test_zero_ac_exemption_validates(tmp_path):
    verdict_cache(
        tmp_path, "ch", "abc1234", [], ran_by="rdd-verifier",
        verification_state="passed", failed_acs=[],
        ac_source="none", ac_source_reason="proposal has no acceptance section",
    )
    VALIDATOR.validate(_doc(tmp_path))


def test_partial_status_validates(tmp_path):
    verdict_cache(tmp_path, "ch", "abc1234", [_item(status="partial")],
                  ran_by="rdd-verifier")
    VALIDATOR.validate(_doc(tmp_path))


def test_both_ran_by_values_validate(tmp_path):
    for name, ran_by in (("ch-v", "rdd-verifier"), ("ch-g", "archive_gate_check")):
        verdict_cache(tmp_path, name, "abc1234", [_item()], ran_by=ran_by,
                      verification_state="passed", failed_acs=[])
        VALIDATOR.validate(_doc(tmp_path, name))


def test_schema_links_to_protocol_verdict_item_schema():
    """schema verdict item constraints stay in sync with protocol.VERDICT_ITEM_SCHEMA."""
    item = SCHEMA["properties"]["verdict"]["items"]["properties"]
    assert item["status"]["enum"] == VERDICT_ITEM_SCHEMA["properties"]["status"]["enum"]
    assert item["ac_id"]["pattern"] == VERDICT_ITEM_SCHEMA["properties"]["ac_id"]["pattern"]


def test_v2_cache_still_readable(tmp_path):
    """v2 cache stays readable via read_verdict_cache (reader is not the schema)."""
    path = verdict_cache_path(tmp_path, "ch-v2")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "schema_version": 2,
        "version": 2,
        "change": "ch-v2",
        "codebase_commit": "abc1234",
        "verdict": [_item()],
        "ran_at": "2026-08-26T00:00:00Z",
        "ran_by": "rdd-verifier",
    }), encoding="utf-8")
    cached = read_verdict_cache(tmp_path, "ch-v2")
    assert cached is not None
    assert cached["schema_version"] == 2
