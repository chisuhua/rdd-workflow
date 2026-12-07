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


def test_measured_slow_down_fires_the_budget():
    """End-to-end self-check: a measured slowdown must trip the budget."""
    cpu, _ = measure_cpu(_busy(0.05), iterations=1)
    assert cpu > 0.01, f"busy loop must be measurable, got {cpu}s"
    with pytest.raises(AssertionError):
        assert_cpu_within(cpu, 0.010, label="busy loop")


def test_measure_cpu_ignores_wall_clock_and_measures_process_cpu():
    """A sleep consumes wall time but (almost) no CPU ⇒ CPU measure stays small."""
    cpu, _ = measure_cpu(lambda: time.sleep(0.05), iterations=1)
    assert cpu < 0.02, f"sleep must not be charged as CPU work, got {cpu}s"
