"""Wave compute performance gate (CPU budget for 5 change × 50 task)."""
from __future__ import annotations

import time

import pytest

from _lib.wave_compute import compute_waves

from _perf_budget import assert_cpu_within, measure_cpu


def test_cpu_budget_still_catches_slow_wave_compute(monkeypatch):
    """AC-3: a genuinely slower compute_waves must still trip the CPU budget."""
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