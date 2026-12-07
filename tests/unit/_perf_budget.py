"""CPU-time budget helper for performance assertions (test-side).

Why CPU time and not wall clock: wall clock measures the machine's momentary
load, not the code under test — a commit gate running under a parallel
regression load fails on unrelated CPU contention (measured 2026-12-03:
`test_state_vector.py` asserted `<10ms` and observed `10.18ms`, passing on a
solo re-run).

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

    ``warmup`` runs are excluded from the measurement (regex compilation / cold
    caches are real CPU work but not what the budget is about).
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
