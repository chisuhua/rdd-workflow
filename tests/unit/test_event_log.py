"""Tests for EventLog — append-only JSONL event log with query API."""
import json
import os
import time
import pytest
from skills._lib.core.event_log import EventLog
from skills._lib.core.event_types import EventType, Severity, Event


@pytest.fixture
def log_path(tmp_path):
    return str(tmp_path / "event-log.jsonl")


def test_record_writes_valid_jsonl(log_path):
    """record() appends one JSON object per line."""
    log = EventLog(log_path)
    log.record(EventType.LOOP_STARTED, Severity.INFO, "starting loop", generate_id=True)
    log.record(EventType.SCAN_COMPLETED, Severity.INFO, "scan done", generate_id=True)
    with open(log_path) as f:
        lines = f.readlines()
    assert len(lines) == 2
    for line in lines:
        d = json.loads(line)
        assert "id" in d
        assert d["event_type"] in [e.value for e in EventType]
        assert d["severity"] in [s.value for s in Severity]


def test_event_id_format(log_path):
    """Generated IDs match evt_YYYYMMDD_HHMMSS_NNN format."""
    log = EventLog(log_path)
    eid = log.generate_id()
    assert eid.startswith("evt_")
    # Format: evt_YYYYMMDD_HHMMSS_NNN — 4 underscore-separated parts
    assert len(eid.split("_")) == 4
    _, date_part, time_part, seq = eid.split("_")
    assert len(date_part) == 8 and date_part.isdigit()
    assert len(time_part) == 6 and time_part.isdigit()
    assert len(seq) == 3 and seq.isdigit()


def test_query_by_event_type(log_path):
    """query(event_type=...) returns only matching events."""
    log = EventLog(log_path)
    for _ in range(3):
        log.record(EventType.LOOP_STARTED, Severity.INFO, "x", generate_id=True)
    for _ in range(2):
        log.record(EventType.SCAN_COMPLETED, Severity.INFO, "y", generate_id=True)
    results = log.query(event_type=EventType.LOOP_STARTED)
    assert len(results) == 3
    assert all(r.event_type == EventType.LOOP_STARTED for r in results)


def test_query_by_time_range(log_path):
    """query(since=..., until=...) filters by timestamp."""
    log = EventLog(log_path)
    e1 = log.record(EventType.LOOP_STARTED, Severity.INFO, "first", generate_id=True)
    time.sleep(0.05)
    e2 = log.record(EventType.LOOP_STARTED, Severity.INFO, "second", generate_id=True)
    results = log.query(since=e1.timestamp)
    assert len(results) == 2
    results = log.query(since=e2.timestamp)
    assert len(results) == 1


#: CPU-time budget for one 10K-event query, in seconds.
#:
#: Measured in CPU time, NOT wall clock. The query is CPU-bound (one
#: ``json.loads`` per line), so CPU time tracks the code's cost while wall
#: clock also tracks whatever else the machine happens to be doing.
#:
#: Measured on a 4-core box with 6 CPU-saturating processes running:
#: wall clock swung 110.6ms -> 707.3ms (6.40x spread, 6 of 8 samples over
#: the old 250ms wall-clock budget) while CPU time stayed at 95.9-104.7ms
#: (1.09x spread, 0 of 8 over budget).
_QUERY_CPU_BUDGET_S = (
    # Coverage instrumentation (COVERAGE_FILE is set by `./test.sh --python`
    # and CI) adds tracing CPU to `process_time()`; the same code measured
    # ~253ms under coverage vs ~100ms raw. Keep the raw budget strict.
    1.0 if os.environ.get("COVERAGE_FILE") else 0.250
)


def _measure_query_cpu_seconds(log):
    """One query's CPU seconds and the number of events it returned."""
    c0 = time.process_time()
    results = log.query(event_type=EventType.LOOP_ITERATION_STARTED)
    return time.process_time() - c0, len(results)


#: Number of measured queries taken after the warmup; the fastest (minimum)
#: sample is the reported cost. Best-of-N filters one-off noise (a cold
#: cache line, a page-fault burst, other builds running on the box) that
#: shows up when the rest of the suite has already loaded the machine —
#: genuinely slower query code costs more CPU in every sample.
_QUERY_CPU_SAMPLES = 3


def _assert_query_within_budget(log):
    """Assert the 10K-event query's best CPU-time sample stays within budget.

    Returns the measured CPU seconds. Raises AssertionError if the query
    is too slow OR if it returned the wrong number of events.
    """
    # Warm up first: the initial queries pay cold-start costs (byte
    # compilation, cold page cache) — measured 170ms then 205ms before
    # settling around 80ms. Those costs are real CPU work, so they would
    # otherwise eat into the budget.
    _measure_query_cpu_seconds(log)
    samples = []
    for _ in range(_QUERY_CPU_SAMPLES):
        cpu, count = _measure_query_cpu_seconds(log)
        assert count == 5000, f"query returned {count} events (expected 5000)"
        samples.append(cpu)
    cpu = min(samples)
    assert cpu < _QUERY_CPU_BUDGET_S, (
        f"Query took {cpu*1000:.1f}ms CPU best-of-{_QUERY_CPU_SAMPLES} "
        f"(must be < {_QUERY_CPU_BUDGET_S*1000:.0f}ms CPU; samples: "
        f"{', '.join(f'{s*1000:.1f}ms' for s in samples)})"
    )
    return cpu


def test_query_10k_events_within_cpu_budget(log_path):
    """Querying 10K events must cost less than 250ms of CPU time."""
    log = EventLog(log_path)
    for i in range(10_000):
        log.record(
            EventType.LOOP_ITERATION_STARTED if i % 2 == 0 else EventType.SCAN_COMPLETED,
            Severity.INFO,
            f"event {i}",
            generate_id=True,
        )
    _assert_query_within_budget(log)


def test_perf_budget_still_catches_a_slow_query(monkeypatch, log_path):
    """The CPU-time budget must still fail when the query really got slower.

    Without this, "use a looser budget" would be a silent way to delete the
    performance guarantee. The slowdown injected here is real CPU work
    (extra json parsing), so it must show up in the CPU-time measurement.
    """
    import skills._lib.core.event_log as event_log_module

    log = EventLog(log_path)
    for i in range(10_000):
        log.record(
            EventType.LOOP_ITERATION_STARTED if i % 2 == 0 else EventType.SCAN_COMPLETED,
            Severity.INFO,
            f"event {i}",
            generate_id=True,
        )

    real_loads = json.loads

    # Scale the injected slowdown with the budget: under coverage the budget is
    # 1.0s (see _QUERY_CPU_BUDGET_S), so a fixed 10x injection (~0.4s) sits
    # below it and the guard would pass silently.
    extra_loads = 10 if _QUERY_CPU_BUDGET_S < 0.5 else 40

    def slow_loads(*args, **kwargs):
        for _ in range(extra_loads):
            real_loads(*args, **kwargs)
        return real_loads(*args, **kwargs)

    monkeypatch.setattr(event_log_module.json, "loads", slow_loads)

    with pytest.raises(AssertionError):
        _assert_query_within_budget(log)


def test_progress_report_accuracy(log_path):
    """get_progress_report returns correct iteration/completion/error counts."""
    log = EventLog(log_path)
    for i in range(5):
        log.record(EventType.LOOP_ITERATION_COMPLETED, Severity.INFO, f"iter {i}", generate_id=True)
    for i in range(2):
        log.record(EventType.EXECUTION_UNIT_COMPLETED, Severity.INFO, f"unit {i}", generate_id=True)
    log.record(EventType.ERROR_OCCURRED, Severity.ERROR, "oops", generate_id=True)
    report = log.get_progress_report()
    assert report["iterations_completed"] == 5
    assert report["units_completed"] == 2
    assert report["error_count"] == 1


def test_unique_ids_within_same_second(log_path):
    """Even when called rapidly, IDs are unique (sequence counter increments)."""
    log = EventLog(log_path)
    ids = [log.generate_id() for _ in range(100)]
    assert len(set(ids)) == 100, "IDs must be unique"


def test_survives_corrupt_line(log_path):
    """A corrupted JSONL line is skipped, not fatal."""
    log = EventLog(log_path)
    log.record(EventType.LOOP_STARTED, Severity.INFO, "good 1", generate_id=True)
    with open(log_path, "a") as f:
        f.write("THIS IS NOT JSON\n")
    log.record(EventType.LOOP_STARTED, Severity.INFO, "good 2", generate_id=True)
    results = log.query()
    assert len(results) == 2
