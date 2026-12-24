"""AC-7: 「v4 优先 / v3 回退」只在 state_reader 一处实现，消费方统一走它.

The assertion is scoped to ``_lib/state_reader.py`` only — ``_lib/recommender.py``
and ``_lib/planner_handoff.py`` also mention both handoff filenames, so a
repo-wide uniqueness assertion would be falsely red.

``_lib/cli/validate_cmd.py`` only lists file existence (Out of Scope: validate's
exit-code semantics stay unchanged), so it must not implement the selection
either — the guard asserts it does not call the old readers.
"""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _functions_touching_both_handoffs() -> list[str]:
    src = (ROOT / "_lib" / "state_reader.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        seg = ast.get_source_segment(src, node) or ""
        if '".planner-handoff.json"' in seg and '".plan-handoff.json"' in seg:
            names.append(node.name)
    return names


def test_single_stage_handoff_selection_implementation():
    assert _functions_touching_both_handoffs() == ["read_effective_stage_handoff"]


def test_dashboard_and_monitor_call_the_accessor():
    dash = (ROOT / "_lib" / "dashboard" / "__init__.py").read_text(encoding="utf-8")
    monitor = (ROOT / "_lib" / "cli" / "monitor_cmd.py").read_text(encoding="utf-8")
    assert "read_effective_stage_handoff" in dash
    assert "read_effective_stage_handoff" in monitor
    # Consumers must not do their own v3 selection
    assert "read_plan_handoff" not in monitor
    assert "read_plan_handoff" not in dash


def test_validate_does_not_implement_selection():
    src = (ROOT / "_lib" / "cli" / "validate_cmd.py").read_text(encoding="utf-8")
    assert "read_plan_handoff" not in src
    assert "read_planner_handoff" not in src
    assert ".planner-handoff.json" in src
