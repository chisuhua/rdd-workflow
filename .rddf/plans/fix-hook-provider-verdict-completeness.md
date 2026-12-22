# fix-hook-provider-verdict-completeness Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `verification.provider: hook` emit one verdict item per proposal AC (using `parse_acs` as the single source) so hook verdicts pass the verifier-v2 completeness contract, and pin the skipped/error landing points.

**Architecture:** Rewrite `_hook_runner` in `_lib/cli/rdd_verify_cmd.py` to resolve the proposal (`resolve_artifact_path`) and fan out one verdict item per `parse_acs` entry (`AC-<n>`), satisfying `VERDICT_ITEM_SCHEMA` + `validate_verdict_completeness`. `skipped` returns `exit_code=2` (the pending branch at `run_one_change`), `error` keeps `exit_code=3` with an empty verdict (no cache). Update the live spec delta, the `_hook_runner` docstring and the hook-provider tests.

**Tech Stack:** Python 3.11 stdlib, pytest, bats-core, jsonschema (via existing `_lib/verifier/protocol.py`).

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/cli/rdd_verify_cmd.py` | `_hook_runner` per-AC fan-out + `skipped`→`exit_code=2` + updated docstring |
| `openspec/changes/fix-hook-provider-verdict-completeness/specs/complete-project-yaml-config-gaps/spec.md` | MODIFIED delta for `verifier-hook-provider-routing` |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_rdd_verify_cmd.py` | `_hook_runner` per-AC verdict shape / completeness / skipped / error / table-style AC ids / pending mapping |
| `tests/integration/test_rdd_verifier_hook_provider.bats` | CLI end-to-end: AC-section fixtures, cache landing, skipped pending |

---

### Task 1: `_hook_runner` — fan out one verdict item per proposal AC

**Files:**
- Modify: `_lib/cli/rdd_verify_cmd.py` (`_hook_runner`, `:62-105`)
- Test: `tests/unit/test_rdd_verify_cmd.py`

- [x] **Step 1: Write the failing test**

```python
def test_hook_runner_exit_0_emits_one_verdict_per_ac(tmp_path):
    from _lib.cli.rdd_verify_cmd import _hook_runner
    from _lib.verifier.protocol import (
        parse_acs, validate_verdict_completeness, validate_verdict_items,
    )
    (tmp_path / "tools").mkdir()
    hook = tmp_path / "tools" / "verify_change.sh"
    hook.write_text("#!/bin/sh\nexit 0\n"); hook.chmod(0o755)
    d = tmp_path / "openspec" / "changes" / "ch-test"
    d.mkdir(parents=True)
    proposal = d / "proposal.md"
    proposal.write_text("## Acceptance\n- [ ] AC one\n- [ ] AC two\n")
    result = _hook_runner("ch-test", tmp_path)
    assert result["exit_code"] == 0
    assert [v["ac_id"] for v in result["verdict"]] == ["AC-1", "AC-2"]
    assert all(v["status"] == "pass" for v in result["verdict"])
    assert all(v["confidence"] == 1.0 for v in result["verdict"])
    assert all(len(v["evidence"]) >= 1 and isinstance(v["evidence"][0], dict)
               for v in result["verdict"])
    assert all(v["reasoning"] for v in result["verdict"])
    assert result["failed_acs"] == []
    assert validate_verdict_items(result["verdict"])[1] == []
    assert validate_verdict_completeness(result["verdict"], parse_acs(proposal))[1] == []
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_rdd_verify_cmd.py::test_hook_runner_exit_0_emits_one_verdict_per_ac -q`
Expected: FAIL (current code returns a single `hook-<change>` item with no confidence/reasoning/evidence)

- [x] **Step 3: Write minimal implementation**

In `_lib/cli/rdd_verify_cmd.py`, rewrite `_hook_runner`:

```python
_HOOK_CONFIDENCE = 1.0
_HOOK_PASS_REASONING = "hook exit 0: all acceptance criteria share the hook verdict"
_HOOK_FAIL_REASONING = (
    "hook exit 1: acceptance criteria missing implementation "
    "(hook has a single exit code; all ACs share this verdict)"
)


def _hook_runner(change_name: str, project_root: Path, *, hook_path: Optional[Path] = None) -> dict:
    """External verification hook runner (provider=hook).

    Exit code mapping:
        0 → passed (per-AC verdict items from parse_acs; failed_acs=[])
        1 → failed (per-AC fail items; failed_acs = all ac_ids)
        2+ or timeout → error (exit_code=3, error=str)
        missing hook script → skipped (exit_code=2 → pending branch, no cache)

    When the proposal has no AC entries (0-AC), verdict is empty ⇒ the caller's
    pending / D7 fail-closed path applies.
    HookPathError is propagated, not caught — misconfigured hook path is a setup error.
    """
    verdict = run_verification_hook(change_name, Path(project_root), hook_path=hook_path)

    if verdict == "error":
        return {"exit_code": 3, "verdict": [], "verdict_json": None,
                "failed_acs": [], "error": "hook execution error/timeout",
                "provider": "hook"}
    if verdict == "skipped":
        # exit_code=2 lands on run_one_change's pending branch (archive_ready=False,
        # no cache) — skipped must be neither passed nor failed.
        return {"exit_code": 2, "verdict": [], "verdict_json": None,
                "failed_acs": [], "note": "hook script missing (skipped)",
                "provider": "hook"}

    from _lib.verifier.protocol import parse_acs

    proposal_path = resolve_artifact_path(
        Path(project_root),
        change_name,
        os.path.join("openspec", "changes", change_name, "proposal.md"),
    )
    acs = parse_acs(proposal_path) if proposal_path.is_file() else []

    status = "pass" if verdict == "passed" else "fail"
    rc = 0 if status == "pass" else 1
    reasoning = _HOOK_PASS_REASONING if status == "pass" else _HOOK_FAIL_REASONING
    items = [
        {
            "ac_id": ac["ac_id"],
            "description": ac.get("description", ""),
            "status": status,
            "confidence": _HOOK_CONFIDENCE,
            "evidence": [{
                "tool": "Bash",
                "query": f"tools/verify_change.sh {change_name}",
                "result_summary": f"exit {rc}",
            }],
            "reasoning": reasoning,
        }
        for ac in acs
        if isinstance(ac, dict) and ac.get("ac_id")
    ]
    failed_acs = [it["ac_id"] for it in items] if status == "fail" else []
    return {"exit_code": rc, "verdict": items, "verdict_json": {"verdict": []},
            "failed_acs": failed_acs, "provider": "hook"}
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_rdd_verify_cmd.py::test_hook_runner_exit_0_emits_one_verdict_per_ac -q`
Expected: PASS

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 2: fail / skipped / table-style AC ids / validation contract

**Files:**
- Modify: `tests/unit/test_rdd_verify_cmd.py`
- Test: `tests/unit/test_rdd_verify_cmd.py`

- [x] **Step 1: Write the failing tests**

```python
def test_hook_runner_exit_1_emits_failing_verdict_per_ac(tmp_path):
    from _lib.cli.rdd_verify_cmd import _hook_runner
    from _lib.verifier.protocol import validate_verdict_items
    (tmp_path / "tools").mkdir()
    hook = tmp_path / "tools" / "verify_change.sh"
    hook.write_text("#!/bin/sh\nexit 1\n"); hook.chmod(0o755)
    d = tmp_path / "openspec" / "changes" / "ch-test"; d.mkdir(parents=True)
    (d / "proposal.md").write_text("## Acceptance\n- [ ] AC one\n- [ ] AC two\n")
    result = _hook_runner("ch-test", tmp_path)
    assert result["exit_code"] == 1
    assert [v["ac_id"] for v in result["verdict"]] == ["AC-1", "AC-2"]
    assert all(v["status"] == "fail" for v in result["verdict"])
    assert result["failed_acs"] == ["AC-1", "AC-2"]
    assert validate_verdict_items(result["verdict"])[1] == []


def test_hook_runner_missing_script_returns_skipped_pending(tmp_path):
    from _lib.cli.rdd_verify_cmd import _hook_runner
    result = _hook_runner("ch-test", tmp_path)
    assert result["exit_code"] == 2
    assert result["verdict"] == []
    assert "skipped" in result.get("note", "")


def test_hook_runner_table_style_ac_ids_preserved(tmp_path):
    from _lib.cli.rdd_verify_cmd import _hook_runner
    (tmp_path / "tools").mkdir()
    hook = tmp_path / "tools" / "verify_change.sh"
    hook.write_text("#!/bin/sh\nexit 0\n"); hook.chmod(0o755)
    d = tmp_path / "openspec" / "changes" / "ch-test"; d.mkdir(parents=True)
    (d / "proposal.md").write_text(
        "## Acceptance\n\n| AC | Description |\n|---|---|\n"
        "| AC-2 | second |\n| AC-4 | fourth |\n")
    result = _hook_runner("ch-test", tmp_path)
    assert [v["ac_id"] for v in result["verdict"]] == ["AC-2", "AC-4"]


def test_hook_runner_error_returns_empty_verdict(tmp_path):
    from _lib.cli.rdd_verify_cmd import _hook_runner
    (tmp_path / "tools").mkdir()
    hook = tmp_path / "tools" / "verify_change.sh"
    hook.write_text("#!/bin/sh\nexit 2\n"); hook.chmod(0o755)
    result = _hook_runner("ch-test", tmp_path)
    assert result["exit_code"] == 3
    assert result["verdict"] == []
```

- [x] **Step 2: Run tests to verify they fail**

Run: `python3 -m pytest tests/unit/test_rdd_verify_cmd.py -k hook_runner -q`
Expected: the pre-existing `hook_runner` tests fail too (they assert old `hook-ch-test` / skipped `exit_code=0`) until updated in Step 3.

- [x] **Step 3: Update the pre-existing `_hook_runner` unit tests to the new contract**

Rewrite the five legacy cases (`test_hook_runner_exit_0_maps_to_passed`,
`test_hook_runner_exit_1_maps_to_failed`, `test_hook_runner_missing_script_returns_skipped`,
`test_hook_runner_exit_2_maps_to_error`, `test_hook_runner_path_outside_tools_raises`)
to add an `## Acceptance` section fixture and assert per-AC items /
skipped `exit_code=2` (no use of `hook-<change>`).

- [x] **Step 4: Run tests to verify they pass**

Run: `python3 -m pytest tests/unit/test_rdd_verify_cmd.py -k hook_runner -q`
Expected: PASS

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 3: `run_one_change` pending/cache landing (hook + AC)

**Files:**
- Test: `tests/unit/test_rdd_verify_cmd.py`

- [x] **Step 1: Write the failing test**

```python
def test_run_one_change_hook_skipped_with_ac_is_pending(tmp_path):
    from _lib.cli.rdd_verify_cmd import _hook_runner, run_one_change
    from _lib.verifier.cache import verdict_cache_path
    sha = _commit_branch(tmp_path, "ch-h")
    d = tmp_path / "openspec" / "changes" / "ch-h"; d.mkdir(parents=True)
    (d / "proposal.md").write_text("## Acceptance\n- [ ] AC one\n")
    _setup_state(tmp_path, [{"name": "ch-h", "status": "completed",
                             "tasks_done": 1, "tasks_total": 1}])
    result = run_one_change(tmp_path, "ch-h", _hook_runner)
    assert result["state"] == "pending"
    assert result["archive_ready"] is False
    assert not verdict_cache_path(tmp_path, "ch-h").exists()
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_rdd_verify_cmd.py::test_run_one_change_hook_skipped_with_ac_is_pending -q`
Expected: FAIL before Task 1/2's `_hook_runner` skipped→exit_code=2 change (this test guards the pending landing).

- [x] **Step 3: Write minimal implementation**

No new production code is expected — this asserts the integration of `_hook_runner`'s
`exit_code=2` with `run_one_change`'s pending branch (`rdd_verify_cmd.py:327`). If it
fails, fix the mapping in `_hook_runner` / the caller branch rather than adding a second
pending path.

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_rdd_verify_cmd.py::test_run_one_change_hook_skipped_with_ac_is_pending -q`
Expected: PASS

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 4: Integration bats + spec delta verification

**Files:**
- Modify: `tests/integration/test_rdd_verifier_hook_provider.bats`
- Verify: `openspec/changes/fix-hook-provider-verdict-completeness/specs/complete-project-yaml-config-gaps/spec.md`

- [x] **Step 1: Update bats fixtures to include an `## Acceptance` section**

- exit 0: proposal gets `## Acceptance\n- [ ] AC-1: ...\n- [ ] AC-2: ...`; assert `[ "$status" -eq 0 ]`
  and the cache file `.rddf/state/verifier/.ac-verdict-test-change.json` exists (verdict covers AC-1/AC-2).
- exit 1: assert `[ "$status" -eq 1 ]` and cache exists (failed_acs covers ACs).
- exit 2: assert `[ "$status" -eq 3 ]` and cache does NOT exist.
- missing: proposal gets AC section; assert `[ "$status" -eq 0 ]` and cache does NOT exist (pending).
- keep 0-AC cases (pending) green.

- [x] **Step 2: Run bats to verify it fails before Task 1/2**

Run: `bats tests/integration/test_rdd_verifier_hook_provider.bats`
Expected: failing assertions that the old `_hook_runner` cannot satisfy.

- [x] **Step 3: Apply the fixture assertions above**

Edit `tests/integration/test_rdd_verifier_hook_provider.bats` as described.

- [x] **Step 4: Run bats to verify it passes**

Run: `bats tests/integration/test_rdd_verifier_hook_provider.bats`
Expected: PASS

- [x] **Step 5: Run the gates**

Run: `python3 -m pytest tests/unit/test_rdd_verify_cmd.py tests/unit/test_rdd_verifier_protocol.py tests/unit/test_hook_runner.py -q`
Run: `openspec validate fix-hook-provider-verdict-completeness --strict`
Run: `./test.sh --gates`
Expected: all PASS; `git status` shows only the intended files.

---

### Task 5: Docstring + spec delta sync check

**Files:**
- Verify: `_lib/cli/rdd_verify_cmd.py` docstring for `_hook_runner` (done in Task 1)
- Verify: `openspec/changes/fix-hook-provider-verdict-completeness/specs/complete-project-yaml-config-gaps/spec.md`

- [x] **Step 1: Grep for stale `hook-<change>` references**

Run: `grep -rn "hook-<change>\|hook-ch-test" _lib/ tests/ openspec/specs/complete-project-yaml-config-gaps/spec.md`
Expected: none in production code/tests; the main spec still carries the old wording until archive (the delta is applied at archive time).

- [x] **Step 2: Confirm delta carries all existing scenario names**

Run: `grep -c "^#### Scenario:" openspec/changes/fix-hook-provider-verdict-completeness/specs/complete-project-yaml-config-gaps/spec.md`
Expected: 7 (matches `openspec/specs/complete-project-yaml-config-gaps/spec.md` `verifier-hook-provider-routing`).

- [x] **Step 3: Verify openspec validate**

Run: `openspec validate fix-hook-provider-verdict-completeness --strict`
Expected: valid

- [x] **Step 4: Verify gates**

Run: `./test.sh --gates`
Expected: ALL PASSED

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。
