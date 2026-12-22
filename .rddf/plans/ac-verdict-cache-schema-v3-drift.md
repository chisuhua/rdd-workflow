# ac-verdict-cache-schema-v3-drift Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `_lib/schemas/ac_verdict_cache_schema.json` describe the real v3 verdict cache write format (top-level `version.const` stays `"v1"`; `properties.version` + `properties.schema_version` → 3; `verdict[]` accepts `partial` + object `evidence`), rewrite the existing schema unit test, add writer-contract tests, and sync `docs/schemas/README.md`.

**Architecture:** Edit only the schema JSON, its existing unit test, a new contract test, and the README row/note. No changes to `_lib/verifier/cache.py` read/write semantics (v2 stays readable; schema only describes the v3 write format).

**Tech Stack:** Python 3.11, jsonschema (Draft7Validator), pytest.

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/schemas/ac_verdict_cache_schema.json` | v3 write-format schema (payload version 3, `partial`, object evidence, new fields) |
| `docs/schemas/README.md` | version row v2 → v3 + evolution note |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_ac_verdict_cache_schema.py` | rewrite existing assertions to v3; keep `version.const == "v1"` |
| `tests/unit/test_verdict_cache_schema_contract.py` | writer (`verdict_cache()`) output validates against schema; enum/pattern linkage with `protocol.VERDICT_ITEM_SCHEMA`; v2 sample still readable |

---

### Task 1: Schema JSON → v3 write format

**Files:**
- Modify: `_lib/schemas/ac_verdict_cache_schema.json`
- Test: `tests/unit/test_ac_verdict_cache_schema.py`

- [x] **Step 1: Write the failing test**

```python
def test_schema_payload_version_is_3():
    assert SCHEMA["properties"]["version"]["const"] == 3
    assert SCHEMA["properties"]["schema_version"]["const"] == 3
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_ac_verdict_cache_schema.py -q`
Expected: FAIL (`properties.version.const` is 1; `schema_version` missing)

- [x] **Step 3: Update the schema**

- keep top-level `"version": {"const": "v1"}` unchanged (metadata baseline per ADR-0064 supplement B);
- `properties.version` → `{"const": 3}`; add `properties.schema_version` → `{"const": 3}`;
- `verdict.items.properties.status.enum` → `["pass", "fail", "partial"]`;
- `verdict.items.properties.evidence` → `{"type": "array", "minItems": 1, "items": {"type": "object", "required": ["tool", "query", "result_summary"], "properties": {"tool": {"type": "string"}, "query": {"type": "string"}, "result_summary": {"type": "string"}}}}`;
- `verdict.items.properties.reasoning` → `{"type": "string", "minLength": 1}`;
- add top-level optional fields: `verification_state` (`type: ["string", "null"]`, enum values `passed/failed/error`), `failed_acs` (array of string), `implementation_ref` (`type: ["string", "null"]`), `source` (string), `ac_fingerprint` (string), `ac_source` (string), `ac_source_reason` (string).

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_ac_verdict_cache_schema.py -q`
Expected: PASS (after rewriting legacy v1 assertions in Task 2)

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 2: Rewrite existing schema unit test to v3

**Files:**
- Modify: `tests/unit/test_ac_verdict_cache_schema.py`

- [x] **Step 1: Write the failing tests**

Rewrite `test_valid_doc`, `test_valid_multi_ac_verdict` (version 1 → 3, evidence strings → objects), keep `test_schema_loads` asserting `SCHEMA["version"]["const"] == "v1"`, update `test_invalid_status` / `test_invalid_ran_by` / `test_invalid_ac_id_pattern` fixtures to v3 shape, and update the DEPRECATED docstring to reflect that the file is kept (spec `remove-ac-verifier-completely:74`).

- [x] **Step 2: Run tests to verify they fail before Task 1**

Run: `python3 -m pytest tests/unit/test_ac_verdict_cache_schema.py -q`
Expected: FAIL on old schema (status/evidence) before Task 1 lands.

- [x] **Step 3: Apply the rewritten test file**

- [x] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/unit/test_ac_verdict_cache_schema.py tests/unit/test_schema_version_field.py -q`
Expected: PASS

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 3: Writer-contract test matrix + linkage assertions

**Files:**
- Create: `tests/unit/test_verdict_cache_schema_contract.py`
- Test: `tests/unit/test_verdict_cache_schema_contract.py`

- [x] **Step 1: Write the failing test**

```python
def test_verdict_cache_output_validates_against_schema(tmp_path):
    from _lib.verifier.cache import verdict_cache
    from _lib.verifier.protocol import VERDICT_ITEM_SCHEMA
    import jsonschema, json
    from pathlib import Path

    schema = json.loads(Path("_lib/schemas/ac_verdict_cache_schema.json").read_text())
    verdict_cache(
        tmp_path, "ch", "abc1234",
        [{"ac_id": "AC-1", "status": "pass", "confidence": 0.9,
          "evidence": [{"tool": "Bash", "query": "q", "result_summary": "s"}],
          "reasoning": "ok"}],
        ran_by="rdd-verifier", verification_state="passed", failed_acs=[],
    )
    doc = json.loads(Path(tmp_path / ".rddf/state/verifier/.ac-verdict-ch.json").read_text())
    jsonschema.Draft7Validator(schema).validate(doc)
    assert schema["properties"]["verdict"]["items"]["properties"]["status"]["enum"] == VERDICT_ITEM_SCHEMA["properties"]["status"]["enum"]
    assert schema["properties"]["verdict"]["items"]["properties"]["ac_id"]["pattern"] == VERDICT_ITEM_SCHEMA["properties"]["ac_id"]["pattern"]
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_verdict_cache_schema_contract.py -q`
Expected: FAIL (ValidationError on version const / status / evidence)

- [x] **Step 3: Extend matrix**

Add cases: default args (null `verification_state` / `implementation_ref`), with/without `ac_fingerprint`, with/without `ac_source_reason`, 0-AC exemption (`ac_source="none"` + non-empty reason), both `ran_by` values, a `partial` status sample, and a v2 sample still readable via `read_verdict_cache`.

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_verdict_cache_schema_contract.py tests/unit/test_verifier_cache_v2.py -q`
Expected: PASS

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 4: README version row + consumer whitelist check

**Files:**
- Modify: `docs/schemas/README.md`

- [x] **Step 1: Write the failing assertion (grep)**

Run: `grep -n "ac_verdict_cache_schema" docs/schemas/README.md`
Expected: row still says v2 / note says v1 → v2.

- [x] **Step 2: Update README**

Change the `ac_verdict_cache_schema.json` row Version to **v3** and the note to `v1→v2→v3 (v3 = schema_version 3 + ac_source/ac_source_reason + partial)`.

- [x] **Step 3: Verify consumer whitelist**

Run: `grep -rn "ac_verdict_cache_schema" --include=*.py --include=*.sh --include=*.md . | grep -v "\.rddf/" | grep -v "^./docs/superpowers" | grep -v "^./CHANGELOG.md"`
Expected: only self test / `test_schema_version_field.py` / `docs/schemas/README.md` / `docs/adr/ADR-0064` / this change.

- [x] **Step 4: Run gates**

Run: `python3 -m pytest tests/unit/test_ac_verdict_cache_schema.py tests/unit/test_schema_version_field.py tests/unit/test_verifier_cache_v2.py tests/unit/test_verdict_cache_schema_contract.py -q`
Run: `./test.sh --gates`
Expected: ALL PASS

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。
