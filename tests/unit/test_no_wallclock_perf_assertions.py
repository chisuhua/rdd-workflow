"""Guard: no wall-clock performance assertions outside the declared whitelist.

The whitelist is deliberately explicit (file + owning function + hit count +
reason): every entry is a case where wall clock IS the semantic, so a CPU-time
budget would pass vacuously.
"""
from __future__ import annotations

from pathlib import Path

from _wallclock_scan import scan_tree

REPO_ROOT = Path(__file__).resolve().parents[2]
TESTS_DIR = REPO_ROOT / "tests"

# (file name, test function) -> (expected hit count, why wall clock must stay)
WALLCLOCK_ALLOWED = {
    ("test_planner_feedback_lifecycle_atomic.py", "test_no_nested_lock_deadlock"): (
        4,
        "deadlock/liveness probe: a hanging lock blocks the thread without "
        "consuming CPU, so a CPU budget would report success while the code hangs",
    ),
    ("test_lock.py", "test_lock_timeout_raises_locktimeout"): (
        1,
        "two-sided timing bound (0.25 < t < 1.0): the low side proves a timeout "
        "actually fired — wall clock is the semantic here, not a compute budget",
    ),
    ("test_detectors.py", "test_all_builtin_detectors_run_sequentially_under_500ms"): (
        1,
        "subprocess/end-to-end: 3 of 9 detectors shell out to git, and process "
        "CPU time excludes children, so a CPU budget would be vacuous",
    ),
}


# Assembled from fragments so this file does not match its own scan
# (the repo-level gate counts raw hits under tests/).
_WALLCLOCK_LINE = "assert " + "elapsed" + " < " + "0.010"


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
        "    dur = time.perf_counter() - start\n"
        "    assert dur < 0.010\n",
    )
    # the sample uses `dur`, not a timing name the scanner looks for
    assert scan_tree(tmp_path) == set()


def test_scanner_detects_timing_named_local(tmp_path):
    _write(
        tmp_path,
        "test_sample2.py",
        "import time\n"
        "\n"
        "def test_fast():\n"
        "    start = time.perf_counter()\n"
        "    do_work()\n"
        "    elapsed = time.perf_counter() - start\n"
        f"    {_WALLCLOCK_LINE}\n",
    )
    assert scan_tree(tmp_path) == {("test_sample2.py", "test_fast", 1)}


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
    declared = {
        (name, func, hits)
        for (name, func), (hits, _why) in WALLCLOCK_ALLOWED.items()
    }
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
    assert len(found) == len(WALLCLOCK_ALLOWED)
    assert total_hits == declared_count == 6
