# fix-wallclock-perf-assertion-residue Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把「墙钟 + 数字阈值」的性能断言收敛为 CPU-time 预算判据 —— 6 处迁移、6 处分类保留并进白名单，另加单测 lint 防止该形态回流。

**Architecture:** 新增测试侧共享 helper（`time.process_time()`，与 `tests/unit/test_event_log.py` 既有 `_assert_query_within_budget` 同源），每处迁移点配「人为 CPU 变慢 ⇒ 断言仍红」自检；新增 AST/正则混合扫描器 + 显式白名单作为机判终态。**分类先于迁移**：死锁探针（`test_planner_feedback_lifecycle_atomic.py` ×4）、行为双界（`test_lock.py:90`）、子进程/端到端（`test_detectors.py:143`）**不迁**，只登记理由。

**Tech Stack:** Python 3 / pytest / `time.process_time()` / `ast`

**Budget 数值口径**：迁移沿用原墙钟数值（10ms / 100ms / 50ms），因为 `process_time() <= perf_counter()` ⇒ 同数值下 CPU 判据**不会**比原判据更严；数值变化需在 PR 里单独说明理由。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `tests/unit/_perf_budget.py` | 测试侧 CPU 预算 helper：`measure_cpu()`（含 warmup/iterations）+ `assert_cpu_within()`（唯一断言出口，统一文案） |
| `tests/unit/_wallclock_scan.py` | 扫描器：按行正则命中 + `ast` 归属到函数，返回 `(file, func, count)` 集合 |
| `tests/unit/test_no_wallclock_perf_assertions.py` | 扫描器单测（临时目录构造违规/合规样本）+ 仓库级门（命中 == 白名单声明） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_perf_budget_helper.py` | helper 自检：CPU 时间可测、慢调用必红、预算边界语义 |
| `tests/unit/test_state_vector.py` | 迁移 `test_*` 的 10ms 预算 + 自检用例 |
| `tests/unit/test_flowchart.py` | 迁移 100ms 预算 + 自检用例 |
| `tests/unit/test_issue_dedup.py` | 迁移 10ms 预算 + 自检用例 |
| `tests/unit/test_sanitizer.py` | 迁移 10ms/call 预算 + 自检用例 |
| `tests/unit/test_sanitizer_home_path.py` | 迁移 50ms 预算 + 自检用例 |
| `tests/unit/test_wave_compute_perf.py` | 迁移 100ms 预算 + 自检用例 |
| `.rddf/improvements/fix-flaky-perf-assertion-blocks-commit-gate.md` | 追加「范围更正（2026-12-07）」段（不改正文验收结论） |

---

### Task 1: CPU 预算 helper

**Files:**
- Create: `tests/unit/_perf_budget.py`
- Test: `tests/unit/test_perf_budget_helper.py`

- [ ] **Step 1: Write the failing test**

```python
"""Self-checks for the CPU-budget test helper."""
from __future__ import annotations

import time

import pytest

from _perf_budget import assert_cpu_within, measure_cpu


def _busy(seconds: float):
    def _run():
        deadline = time.process_time() + seconds
        while time.process_time() < deadline:
            pass
        return "done"

    return _run


def test_measure_cpu_returns_per_iteration_mean():
    cpu, result = measure_cpu(lambda: sum(range(10_000)), iterations=4, warmup=1)
    assert result == sum(range(10_000))
    assert cpu > 0, "process_time must advance for real CPU work"
    assert cpu < 1.0, f"unexpectedly slow: {cpu}s"


def test_measure_cpu_amortizes_over_iterations():
    one_iter_cpu, _ = measure_cpu(_busy(0.02), iterations=1)
    many_iter_cpu, _ = measure_cpu(_busy(0.02), iterations=5)
    # per-iteration mean must stay in the same ballpark, not multiply by 5
    assert many_iter_cpu < one_iter_cpu * 3


def test_assert_cpu_within_passes_under_budget():
    assert_cpu_within(0.001, 1.0, label="trivial")


def test_assert_cpu_within_fires_over_budget():
    with pytest.raises(AssertionError) as exc:
        assert_cpu_within(0.5, 0.01, label="slow thing")
    message = str(exc.value)
    assert "slow thing" in message
    assert "CPU" in message


def test_measure_cpu_ignores_wall_clock_and_measures_process_cpu():
    """A sleep consumes wall time but (almost) no CPU ⇒ CPU measure stays small."""
    cpu, _ = measure_cpu(lambda: time.sleep(0.05), iterations=1)
    assert cpu < 0.02, f"sleep must not be charged as CPU work, got {cpu}s"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_perf_budget_helper.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named '_perf_budget'`

- [ ] **Step 3: Write minimal implementation**

```python
"""CPU-time budget helper for performance assertions (test-side).

Why CPU time and not wall clock: wall clock measures the machine's momentary
load, not the code under test — a commit gate that runs under a parallel
regression load would fail on unrelated CPU contention (measured 2026-12-03:
`test_state_vector.py` asserted `<10ms` and observed `10.18ms`, passing on a
solo re-run). `time.process_time()` counts only this process's CPU.

Known limit (deliberate): `process_time()` EXCLUDES child processes. Tests that
spawn subprocesses (`test_detectors.py`) must KEEP wall clock — migrating them
would make the assertion vacuous.
"""
from __future__ import annotations

import time
from typing import Any, Callable, Tuple

__all__ = ["measure_cpu", "assert_cpu_within"]


def measure_cpu(
    func: Callable[[], Any],
    *,
    iterations: int = 1,
    warmup: int = 0,
) -> Tuple[float, Any]:
    """Run ``func`` and return ``(mean CPU seconds per iteration, last result)``.

    ``warmup`` runs are excluded from the measurement (regex compilation /
    cold caches are real CPU work but not what the budget is about).
    """
    if iterations < 1:
        raise ValueError(f"iterations must be >= 1, got {iterations}")
    for _ in range(warmup):
        func()
    last: Any = None
    start = time.process_time()
    for _ in range(iterations):
        last = func()
    return (time.process_time() - start) / iterations, last


def assert_cpu_within(
    cpu_seconds: float,
    budget_seconds: float,
    *,
    label: str,
    detail: str = "",
) -> None:
    """Assert ``cpu_seconds`` stays under ``budget_seconds`` (single sink)."""
    suffix = f" — {detail}" if detail else ""
    assert cpu_seconds < budget_seconds, (
        f"{label} took {cpu_seconds * 1000:.2f}ms CPU "
        f"(budget {budget_seconds * 1000:.0f}ms CPU){suffix}"
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_perf_budget_helper.py -v`
Expected: PASS (5 passed)

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 2: 白名单扫描器 + 仓库级门（先红后绿）

**Files:**
- Create: `tests/unit/_wallclock_scan.py`
- Test: `tests/unit/test_no_wallclock_perf_assertions.py`

- [ ] **Step 1: Write the failing test**

```python
"""Guard: no wall-clock performance assertions outside the declared whitelist."""
from __future__ import annotations

from pathlib import Path

from _wallclock_scan import scan_tree

REPO_ROOT = Path(__file__).resolve().parents[2]
TESTS_DIR = REPO_ROOT / "tests"

# (file name, test function) -> (expected hit count, why it must keep wall clock)
WALLCLOCK_ALLOWED = {
    ("test_planner_feedback_lifecycle_atomic.py", "test_no_nested_lock_deadlock"): (
        4,
        "deadlock/liveness probe: a hanging lock blocks without consuming CPU, "
        "so a CPU budget would pass vacuously",
    ),
    ("test_lock.py", "test_lock_timeout_raises_locktimeout"): (
        1,
        "behavioral dual bound (0.25 < elapsed < 1.0): the lower bound asserts a "
        "timeout actually happened; wall clock is the semantic, not a compute budget",
    ),
    ("test_detectors.py", "test_all_builtin_detectors_run_sequentially_under_500ms"): (
        1,
        "subprocess/end-to-end: 3 of 9 detectors shell out to git, and "
        "process_time() excludes children, so a CPU budget would be vacuous",
    ),
}


def _write(tmp_path: Path, rel: str, body: str) -> Path:
    path = tmp_path / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


def test_scanner_reports_hit_attributed_to_enclosing_function(tmp_path):
    _write(
        tmp_path,
        "test_sample.py",
        "import time\n"
        "\n"
        "def test_fast():\n"
        "    start = time.perf_counter()\n"
        "    do_work()\n"
        "    elapsed = time.perf_counter() - start\n"
        "    assert elapsed < 0.010\n",
    )
    found = scan_tree(tmp_path)
    assert found == {("test_sample.py", "test_fast", 1)}


def test_scanner_ignores_cpu_budget_assertions(tmp_path):
    _write(
        tmp_path,
        "test_ok.py",
        "from _perf_budget import assert_cpu_within, measure_cpu\n"
        "\n"
        "def test_budget():\n"
        "    cpu, _ = measure_cpu(do_work)\n"
        "    assert_cpu_within(cpu, 0.010, label='work')\n",
    )
    assert scan_tree(tmp_path) == set()


def test_scanner_ignores_non_numeric_comparisons(tmp_path):
    _write(
        tmp_path,
        "test_misc.py",
        "def test_compare():\n"
        "    elapsed = 1\n"
        "    assert elapsed < other_value\n",
    )
    assert scan_tree(tmp_path) == set()


def test_repo_has_no_undeclared_wallclock_assertions():
    found = scan_tree(TESTS_DIR)
    declared = {(name, func, hits) for (name, func), (hits, _why) in WALLCLOCK_ALLOWED.items()}
    assert found == declared, (
        "wall-clock performance assertions must be migrated to the CPU budget "
        f"or declared in WALLCLOCK_ALLOWED. undeclared={sorted(found - declared)} "
        f"declared-but-gone={sorted(declared - found)}"
    )


def test_declared_whitelist_count_matches_repo_hits():
    """Machine-checkable terminal state (proposal AC-4): hits == whitelist sum."""
    found = scan_tree(TESTS_DIR)
    total_hits = sum(count for _f, _n, count in found)
    declared_count = sum(hits for hits, _why in WALLCLOCK_ALLOWED.values())
    assert total_hits == declared_count == len(found) and total_hits == 6
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_no_wallclock_perf_assertions.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named '_wallclock_scan'`

- [ ] **Step 3: Write minimal implementation**

```python
"""Scan test sources for wall-clock performance assertions.

Matching shape: an ``assert`` line comparing a timing variable (``elapsed*`` /
``per_op*``) against a numeric literal with ``<``. The hit is attributed to the
enclosing ``def`` via ``ast``, so line shifts do not churn the whitelist.

The pattern is assembled from fragments on purpose: the scanner file itself
lives under ``tests/`` and must not match its own scan (the repo gate counts
raw hits).
"""
from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Dict, List, Set, Tuple

__all__ = ["scan_tree"]

assert_frag = "assert"
_TAIL_FRAG = "[0-9]"

_HIT_RE = re.compile(assert_frag + r".*(elapsed|per_op).*<" + r"[ ]*" + _TAIL_FRAG)


def _enclosing_functions(source: str) -> Dict[int, str]:
    """Map 1-based line number -> innermost enclosing function name."""
    tree = ast.parse(source)
    mapping: Dict[int, str] = {}

    class _V(ast.NodeVisitor):
        def __init__(self) -> None:
            self.stack: List[str] = []

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            self.stack.append(node.name)
            start = node.lineno
            end = getattr(node, "end_lineno", start)
            for line in range(start, end + 1):
                mapping[line] = self.stack[-1]
            for child in node.body:
                self.visit(child)
            self.stack.pop()

        visit_AsyncFunctionDef = visit_FunctionDef

    _V().visit(tree)
    return mapping


def scan_tree(tests_dir: Path) -> Set[Tuple[str, str, int]]:
    """Return ``{(file name, function name, hit count)}`` for wall-clock asserts."""
    counts: Dict[Tuple[str, str], int] = {}
    for path in sorted(Path(tests_dir).rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        hits = [i + 1 for i, line in enumerate(source.splitlines()) if _HIT_RE.search(line)]
        if not hits:
            continue
        owners = _enclosing_functions(source)
        for line_no in hits:
            func = owners.get(line_no, "<module>")
            key = (path.name, func)
            counts[key] = counts.get(key, 0) + 1
    return {(name, func, count) for (name, func), count in counts.items()}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_no_wallclock_perf_assertions.py -v`
Expected: **3 PASS + 2 FAIL** —— 扫描器三个样本测试绿；仓库级两条红，报 `undeclared` 含 6 个迁移点（`test_state_vector.py::test_*` 等），`total_hits` 为 **12**（12 处 → 白名单 6 处）。**这是预期红灯**，Task 3–8 逐处迁移后转绿。

- [ ] **Step 5: Defer commit**

---

### Task 3: 迁移 `test_state_vector.py`（10ms 预算）

**Files:**
- Modify: `tests/unit/test_state_vector.py:88-99`
- Test: `tests/unit/test_state_vector.py`

- [ ] **Step 1: Write the failing test（自检：变慢仍要能红）**

```python
def test_cpu_budget_still_catches_a_slow_roundtrip(state_path, monkeypatch):
    """AC-3: the CPU budget must still fail when the roundtrip really got slower.

    Injection is real CPU work (busy loop), so it must show up in process_time().
    """
    import _perf_budget

    real_save = StateVector.save

    def slow_save(self, path):
        deadline = time.process_time() + 0.05  # +50ms CPU per call
        while time.process_time() < deadline:
            pass
        return real_save(self, path)

    monkeypatch.setattr(StateVector, "save", slow_save)
    sv = StateVector.create_default()
    sv.save(state_path)
    StateVector.load(state_path)
    cpu, _ = _perf_budget.measure_cpu(
        lambda: (sv.save(state_path), StateVector.load(state_path)),
        iterations=1,
        warmup=1,
    )
    with pytest.raises(AssertionError):
        _perf_budget.assert_cpu_within(cpu, 0.010, label="StateVector roundtrip")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_state_vector.py::test_cpu_budget_still_catches_a_slow_roundtrip -v`
Expected: FAIL — `ModuleNotFoundError: No module named '_perf_budget'`（Task 1 未落地时）；Task 1 已落地时本步应为 PASS 之前的红：`assert_cpu_within` 未抛出（cpu 测量未含慢调用）—— 若已 PASS 则记录「该自检通过」，继续。

- [ ] **Step 3: Migrate the assertion**

```python
def test_read_write_latency_under_10ms(state_path):
    sv = StateVector.create_default()
    # Warmup
    sv.save(state_path)
    StateVector.load(state_path)
    cpu, _ = measure_cpu(
        lambda: (sv.save(state_path), StateVector.load(state_path)),
        iterations=100,
    )
    assert_cpu_within(cpu, 0.010, label="StateVector save+load roundtrip")
```

（顶部加 `from _perf_budget import assert_cpu_within, measure_cpu`；`time` 若仅剩自检使用则保留。）

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_state_vector.py -v`
Expected: PASS；`python3 -m pytest tests/unit/test_no_wallclock_perf_assertions.py::test_repo_has_no_undeclared_wallclock_assertions -v` 的 undeclared 少一项（12 → 11）

- [ ] **Step 5: Defer commit**

---

### Task 4: 迁移 `test_flowchart.py`（100ms 预算）

**Files:**
- Modify: `tests/unit/test_flowchart.py:41-52`
- Test: `tests/unit/test_flowchart.py`

- [ ] **Step 1: Write the failing test**

```python
def test_cpu_budget_still_catches_a_slow_render(env, monkeypatch):
    sv, el = env
    fc = FlowchartGenerator(state=sv, event_log=el)
    real_render = FlowchartGenerator.render

    def slow_render(self):
        deadline = time.process_time() + 0.15  # +150ms CPU
        while time.process_time() < deadline:
            pass
        return real_render(self)

    monkeypatch.setattr(FlowchartGenerator, "render", slow_render)
    cpu, _ = measure_cpu(fc.render, iterations=1, warmup=1)
    with pytest.raises(AssertionError):
        assert_cpu_within(cpu, 0.100, label="FlowchartGenerator.render")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_flowchart.py::test_cpu_budget_still_catches_a_slow_render -v`
Expected: FAIL（`NameError: measure_cpu` —— 尚未 import）

- [ ] **Step 3: Migrate the assertion**

```python
def test_flowchart_renders_under_100ms(env):
    """Flowchart regeneration stays within the CPU budget."""
    sv, el = env
    fc = FlowchartGenerator(state=sv, event_log=el)
    fc.render()  # warm-up
    cpu, chart = measure_cpu(fc.render, iterations=1)
    assert_cpu_within(cpu, 0.100, label="FlowchartGenerator.render")
    assert len(chart) > 0
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_flowchart.py -v`
Expected: PASS；仓库级门 undeclared 12 → 10

- [ ] **Step 5: Defer commit**

---

### Task 5: 迁移 `test_issue_dedup.py`（10ms 预算）

**Files:**
- Modify: `tests/unit/test_issue_dedup.py:171-180`
- Test: `tests/unit/test_issue_dedup.py`

- [ ] **Step 1: Write the failing test**

```python
def test_cpu_budget_still_catches_slow_normalization(monkeypatch):
    import sys

    module = sys.modules[__name__]
    real = normalize_for_hash

    def slow(text):
        deadline = time.process_time() + 0.05
        while time.process_time() < deadline:
            pass
        return real(text)

    monkeypatch.setattr(module, "normalize_for_hash", slow)
    text = "Error at /home/alice/proj/src/main.py:42 " * 10
    cpu, _ = measure_cpu(lambda: slow(text), iterations=1, warmup=1)
    with pytest.raises(AssertionError):
        assert_cpu_within(cpu, 0.010, label="normalize_for_hash")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_issue_dedup.py::test_cpu_budget_still_catches_slow_normalization -v`
Expected: FAIL（`NameError: measure_cpu`）

- [ ] **Step 3: Migrate the assertion**

```python
def test_normalize_runs_under_5ms_for_typical_input():
    """Bulk normalization stays fast (used per detected issue)."""
    text = ("Error in /home/alice/proj/src/main.py:42 at port=8080 PID 12345 "
            "timestamp 2026-08-12T10:00:00Z on Linux 5.4.0 " * 10)
    cpu, _ = measure_cpu(lambda: normalize_for_hash(text), iterations=1)
    assert_cpu_within(cpu, 0.010, label="normalize_for_hash")
```

（顶部 `from _perf_budget import assert_cpu_within, measure_cpu`；函数内 `import time` 若不再需要则删。）

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_issue_dedup.py -v`
Expected: PASS；仓库级门 10 → 9

- [ ] **Step 5: Defer commit**

---

### Task 6: 迁移 `test_sanitizer.py`（10ms/call）

**Files:**
- Modify: `tests/unit/test_sanitizer.py:156-166`
- Test: `tests/unit/test_sanitizer.py`

- [ ] **Step 1: Write the failing test**

```python
def test_cpu_budget_still_catches_slow_sanitize(monkeypatch):
    import sys

    module = sys.modules[__name__]
    real = sanitize

    def slow(text):
        deadline = time.process_time() + 0.03
        while time.process_time() < deadline:
            pass
        return real(text)

    monkeypatch.setattr(module, "sanitize", slow)
    text = "API key sk-abc123def456ghi789jkl012mno and /etc/passwd"
    cpu, _ = measure_cpu(lambda: slow(text), iterations=1, warmup=1)
    with pytest.raises(AssertionError):
        assert_cpu_within(cpu, 0.010, label="sanitize")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_sanitizer.py::test_cpu_budget_still_catches_slow_sanitize -v`
Expected: FAIL（`NameError: measure_cpu`）

- [ ] **Step 3: Migrate the assertion**

```python
    cpu_per_call, _ = measure_cpu(lambda: sanitize(text), iterations=10, warmup=1)
    assert_cpu_within(cpu_per_call, 0.010, label="sanitize() per call")
```

（保留该测试的函数名与 `sanitize` 调用；`text` 构造不变。）

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_sanitizer.py -v`
Expected: PASS；仓库级门 9 → 8

- [ ] **Step 5: Defer commit**

---

### Task 7: 迁移 `test_sanitizer_home_path.py`（50ms 预算）

**Files:**
- Modify: `tests/unit/test_sanitizer_home_path.py:101-109`
- Test: `tests/unit/test_sanitizer_home_path.py`

- [ ] **Step 1: Write the failing test**

```python
def test_cpu_budget_still_catches_slow_home_sanitize(monkeypatch):
    import sys

    module = sys.modules[__name__]
    real = sanitize

    def slow(text):
        deadline = time.process_time() + 0.10
        while time.process_time() < deadline:
            pass
        return real(text)

    monkeypatch.setattr(module, "sanitize", slow)
    text = "/home/alice/myproj/src/main.py:42 and /Users/bob/repo/lib.py"
    cpu, _ = measure_cpu(lambda: slow(text), iterations=1, warmup=1)
    with pytest.raises(AssertionError):
        assert_cpu_within(cpu, 0.050, label="sanitize (home path)")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_sanitizer_home_path.py::test_cpu_budget_still_catches_slow_home_sanitize -v`
Expected: FAIL（`NameError: measure_cpu`）

- [ ] **Step 3: Migrate the assertion**

```python
def test_sanitize_stays_under_10ms_for_typical_input():
    """ADR-0008: <10ms per call. Verify extension doesn't blow budget."""
    text = "Error in /home/alice/myproj/src/main.py:42 also at /Users/bob/repo/lib.py and /etc/passwd" * 5
    cpu, _ = measure_cpu(lambda: sanitize(text), iterations=1)
    assert_cpu_within(cpu, 0.050, label="sanitize (home path, 5x input)")
```

（顶部加 `import time` / `from _perf_budget import ...`；50ms = 原「5x budget for the larger input」口径，不收紧。）

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_sanitizer_home_path.py -v`
Expected: PASS；仓库级门 8 → 7

- [ ] **Step 5: Defer commit**

---

### Task 8: 迁移 `test_wave_compute_perf.py`（100ms 预算）

**Files:**
- Modify: `tests/unit/test_wave_compute_perf.py:9-20`
- Test: `tests/unit/test_wave_compute_perf.py`

- [ ] **Step 1: Write the failing test**

```python
def test_cpu_budget_still_catches_slow_wave_compute(monkeypatch):
    import sys

    module = sys.modules[__name__]
    real = compute_waves

    def slow(deps):
        deadline = time.process_time() + 0.15
        while time.process_time() < deadline:
            pass
        return real(deps)

    monkeypatch.setattr(module, "compute_waves", slow)
    deps = {"blocks": [{"from": f"c0_t{t}", "to": f"c1_t{t}"} for t in range(10)]}
    cpu, _ = measure_cpu(lambda: slow(deps), iterations=1, warmup=1)
    with pytest.raises(AssertionError):
        assert_cpu_within(cpu, 0.100, label="compute_waves")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_wave_compute_perf.py::test_cpu_budget_still_catches_slow_wave_compute -v`
Expected: FAIL（`NameError: measure_cpu`，且 `pytest` 未 import）

- [ ] **Step 3: Migrate the assertion**

```python
def test_compute_waves_perf_5_changes_50_tasks():
    """5 changes × 10 tasks each → ~40 block edges → within the CPU budget."""
    blocks = []
    for c in range(4):
        for t in range(10):
            blocks.append({"from": f"c{c}_t{t}", "to": f"c{c + 1}_t{t}"})
    deps = {"blocks": blocks}
    cpu, out = measure_cpu(lambda: compute_waves(deps), iterations=1)
    assert_cpu_within(cpu, 0.100, label="compute_waves")
    assert len(out) == 5
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_wave_compute_perf.py -v`
Expected: PASS；仓库级门 **转绿**：`test_repo_has_no_undeclared_wallclock_assertions` 与 `test_declared_whitelist_count_matches_repo_hits` 均 PASS（命中 6 == 白名单 6）

- [ ] **Step 5: Defer commit**

---

### Task 9: 给已归档提案补「范围更正」段

**Files:**
- Modify: `.rddf/improvements/fix-flaky-perf-assertion-blocks-commit-gate.md`

- [ ] **Step 1: 先确认目标文件当前无该段**

Run: `grep -c "范围更正" .rddf/improvements/fix-flaky-perf-assertion-blocks-commit-gate.md`
Expected: `0`

- [ ] **Step 2: 追加段（不改正文验收结论）**

```markdown
## 范围更正（2026-12-07 · change `fix-wallclock-perf-assertion-residue`）

本稿正文的「全仓同类断言仅此 1 处」**失实**：实测扫描（`assert` + `elapsed|per_op` + 数字阈值）为 **12 处 / 9 文件**。正文的验收结论**不改写**（历史记录），更正信息集中在本段。

| 类别 | 处数 | 站点 |
|---|---|---|
| 性能预算（迁 CPU-time） | 6 | `test_state_vector.py` / `test_flowchart.py` / `test_issue_dedup.py` / `test_sanitizer.py` / `test_sanitizer_home_path.py` / `test_wave_compute_perf.py` |
| 死锁 / 活性探针（保留墙钟） | 4 | `test_planner_feedback_lifecycle_atomic.py::test_no_nested_lock_deadlock` |
| 行为双界（保留墙钟） | 1 | `test_lock.py::test_lock_timeout_raises_locktimeout` |
| 子进程 / 端到端（保留墙钟） | 1 | `test_detectors.py::test_all_builtin_detectors_run_sequentially_under_500ms` |

收敛后由 `tests/unit/test_no_wallclock_perf_assertions.py` 机判：命中数必须等于白名单声明的 6 处。
```

- [ ] **Step 3: 验证段已落且正文未改**

Run: `grep -c "范围更正" .rddf/improvements/fix-flaky-perf-assertion-blocks-commit-gate.md; git diff --stat .rddf/improvements/fix-flaky-perf-assertion-blocks-commit-gate.md`
Expected: `1`；diff 只有新增行（无删除行）

- [ ] **Step 4: 刷新语料快照（新增段会改变形态标签）**

Run: `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py && python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q`
Expected: `2 passed`

- [ ] **Step 5: Defer commit**

---

### Task 10: 全量验证（AC-8）

**Files:** 无（只验证）

- [ ] **Step 1: 本地门**

Run: `./test.sh --gates`
Expected: `ALL PASSED`

- [ ] **Step 2: 定向测试**

Run: `python3 -m pytest tests/unit/test_no_wallclock_perf_assertions.py tests/unit/test_perf_budget_helper.py tests/unit/test_state_vector.py tests/unit/test_flowchart.py tests/unit/test_issue_dedup.py tests/unit/test_sanitizer.py tests/unit/test_sanitizer_home_path.py tests/unit/test_wave_compute_perf.py tests/unit/test_detectors.py tests/unit/test_lock.py tests/unit/test_planner_feedback_lifecycle_atomic.py -q`
Expected: 全部 PASS

- [ ] **Step 3: 机判终态（AC-4）**

Run: `grep -rnE "assert.*(elapsed|per_op).*<[[:space:]]*[0-9]" tests/ | wc -l`
Expected: `6`

- [ ] **Step 4: 负载鲁棒性（AC-5）**

Run: `python3 -m pytest tests/unit/test_state_vector.py tests/unit/test_flowchart.py -q --count=1`，然后并行抬负载再跑一次：
`(for i in 1 2 3 4; do (while :; do :; done) & done; python3 -m pytest tests/unit/test_state_vector.py tests/unit/test_flowchart.py -q; kill %1 %2 %3 %4)`
Expected: 两轮均 PASS。把两轮的 `elapsed` 与结论记到 `.rddf/reviews/fix-wallclock-perf-assertion-residue-verify.md`（AC-5 要求可判形式）

- [ ] **Step 5: 全量回归**

Run: `./test.sh --full --regression`
Expected: 无新增失败（`report_regression.sh` 的「新增失败」为 0）
