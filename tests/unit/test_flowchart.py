"""Tests for FlowchartGenerator — ASCII real-time progress display."""
import time
import pytest
from _perf_budget import assert_cpu_within, measure_cpu
from skills._lib.loop.flowchart import FlowchartGenerator
from skills._lib.core.state_vector import StateVector
from skills._lib.core.event_log import EventLog


@pytest.fixture
def env(tmp_path):
    sv = StateVector.load(str(tmp_path / "state-vector.json"))
    el = EventLog(str(tmp_path / "event-log.jsonl"))
    return sv, el


def test_flowchart_includes_phase_and_iteration(env):
    """Generated flowchart shows current phase + iteration count."""
    sv, el = env
    fc = FlowchartGenerator(state=sv, event_log=el)
    sv.update_field("loop_state.current_phase", "execute_plan")
    sv.update_field("loop_state.iteration", 7)
    chart = fc.render()
    assert "execute_plan" in chart
    assert "7" in chart


def test_flowchart_includes_event_log_errors(env):
    """Flowchart summarizes recent errors from event log."""
    from skills._lib.core.event_types import EventType, Severity
    sv, el = env
    el.record(
        event_type=EventType.ERROR_OCCURRED,
        severity=Severity.ERROR,
        message="boom",
    )
    fc = FlowchartGenerator(state=sv, event_log=el)
    chart = fc.render()
    assert "error" in chart.lower() or "ERROR" in chart


def test_cpu_budget_still_catches_a_slow_render(env, monkeypatch):
    """AC-3: a genuinely slower render must still trip the CPU budget."""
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


def test_flowchart_renders_under_100ms(env):
    """Flowchart regeneration stays within the CPU budget."""
    sv, el = env
    fc = FlowchartGenerator(state=sv, event_log=el)
    # Warm-up
    fc.render()
    cpu, chart = measure_cpu(fc.render, iterations=1)
    assert_cpu_within(cpu, 0.100, label="FlowchartGenerator.render")
    assert len(chart) > 0
