# fix-coverage-file-env-export-lost Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `./test.sh` export `COVERAGE_FILE=.rddf/state/.coverage` in the main shell (so the pytest process sees it, like CI does), reset the real data file (including the root `.coverage` leftover), and guard the CI↔local env parity with a mirror test layer.

**Architecture:** Add `_coverage_begin()` in `test.sh` (main-shell `mkdir -p .rddf/state` + `export COVERAGE_FILE="${COVERAGE_FILE:-.rddf/state/.coverage}"`), call it in the 4 `COVERAGE_COLLECT=1` branches before `run_pytest_*`; `_coverage_args` only prints the 4 `--cov*` flags; `_reset_coverage_state` also removes the root `.coverage`. Extend `tests/unit/test_ci_local_mirror.py` with an env-mirror layer.

**Tech Stack:** bash 5, pytest.

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `test.sh` | `_coverage_begin()` (main-shell export), `_coverage_args` (flags only), `_reset_coverage_state` (+ root `.coverage`), 4 branch calls |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_ci_local_mirror.py` | Layer 4: CI step env `COVERAGE_FILE` == test.sh exported default; `_coverage_args` must not contain `export` |

---

### Task 1: `test.sh` — main-shell export + reset root `.coverage`

**Files:**
- Modify: `test.sh` (`_coverage_args` :331-338, `_reset_coverage_state` :340-343, `main()` branches :556/:568/:576/:582)
- Test: `tests/unit/test_ci_local_mirror.py`

- [x] **Step 1: Write the failing test** (see Task 2 — the mirror env layer fails until test.sh exports in main shell)

```python
def test_coverage_env_mirrors_ci_steps():
    steps = {s.get("name", ""): s for s in _workflow_steps()}
    for name in ("Python unit tests", "Python integration tests"):
        env_val = (steps[name].get("env") or {}).get("COVERAGE_FILE")
        assert env_val == ".rddf/state/.coverage"
        assert f'export COVERAGE_FILE="${{COVERAGE_FILE:-{env_val}}}"' in _test_sh_text()
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_ci_local_mirror.py -q`
Expected: FAIL (test.sh currently has `export COVERAGE_FILE=".rddf/state/.coverage"` inside `_coverage_args`)

- [x] **Step 3: Write minimal implementation**

In `test.sh`:

```bash
_coverage_begin() {
  mkdir -p .rddf/state
  export COVERAGE_FILE="${COVERAGE_FILE:-.rddf/state/.coverage}"
}

_coverage_args() {
  if [ "$COVERAGE_COLLECT" = "1" ]; then
    printf '%s\n' --cov=_lib --cov=skills --cov-append \
      --cov-report=json:.rddf/state/coverage.json
  fi
}

_reset_coverage_state() {
  mkdir -p .rddf/state
  rm -f .rddf/state/.coverage .rddf/state/coverage.json .coverage
}
```

Call `_coverage_begin` in `main()` right after `COVERAGE_COLLECT=1` in all 4 branches
(`full` / `python` / `unit` / `integration`).

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_ci_local_mirror.py -q`
Expected: PASS

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 2: `tests/unit/test_ci_local_mirror.py` — layer 4 env mirror + no-export-in-subshell guard

**Files:**
- Modify: `tests/unit/test_ci_local_mirror.py`
- Test: `tests/unit/test_ci_local_mirror.py`

- [x] **Step 1: Write the failing test**

```python
def test_coverage_args_has_no_export():
    """export inside _coverage_args runs in a process-substitution subshell and is lost."""
    import re
    m = re.search(r"^_coverage_args\(\) \{\n(.*?)^\}", _test_sh_text(), re.MULTILINE | re.DOTALL)
    assert m, "_coverage_args function not found"
    assert "export " not in m.group(1), "_coverage_args must not export (subshell loses it)"
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_ci_local_mirror.py::test_coverage_args_has_no_export -q`
Expected: FAIL (current `_coverage_args` contains `export COVERAGE_FILE=...`)

- [x] **Step 3: Add the layer-4 tests** (`test_coverage_env_mirrors_ci_steps` + `test_coverage_args_has_no_export`)

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_ci_local_mirror.py -q`
Expected: PASS

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 3: Behavioural verification (`./test.sh --python`)

**Files:**
- Verify: `test.sh`

- [x] **Step 1: Clean root `.coverage` and run merged coverage path**

Run: `rm -f .coverage && ./test.sh --python`
Expected: exit 0; `.rddf/state/.coverage` exists; root `.coverage` does NOT exist; `test_event_log.py` passes; `check_coverage_baseline.py` prints `310 files OK`

- [x] **Step 2: Check `--quick` / `--gates` do not touch coverage artifacts**

Run: `sha256sum .rddf/state/.coverage; ./test.sh --gates; sha256sum .rddf/state/.coverage`
Expected: same hash; `.rddf/state/.coverage` unchanged

- [x] **Step 3: Run gates**

Run: `./test.sh --gates`
Expected: ALL PASSED

- [x] **Step 4: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。
