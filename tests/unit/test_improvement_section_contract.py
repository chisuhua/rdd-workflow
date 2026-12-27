"""improvement 章节契约单一真源 + 三向一致（防漂移）断言（AC-3）。"""
from __future__ import annotations

import pathlib
import re

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_GENERATOR = _ROOT / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"
_GATE = _ROOT / "skills" / "rdd-workflow-brainstorm" / "scripts" / "pre_create_brainstorm_check.sh"
_DOCTOR = _ROOT / "skills" / "rdd-doctor" / "scripts" / "checks" / "improvement_generator_input_check.py"


def test_generator_candidates_five_segments():
    from _lib.improvement_section_contract import GENERATOR_INPUT_CANDIDATES

    assert set(GENERATOR_INPUT_CANDIDATES) == {
        "why", "scope", "scenarios", "constraints", "acceptance",
    }
    assert GENERATOR_INPUT_CANDIDATES["scenarios"] == ["关键场景", "Scenarios"]
    assert GENERATOR_INPUT_CANDIDATES["acceptance"] == [
        "验收", "验收标准", "Acceptance", "Acceptance Criteria",
    ]


def test_gate_required_groups_include_key_scenarios():
    from _lib.improvement_section_contract import GATE_REQUIRED_SECTION_GROUPS

    groups = [tuple(g) for g in GATE_REQUIRED_SECTION_GROUPS]
    assert ("关键场景", "Scenarios") in groups
    flat = {c for g in groups for c in g}
    for sec in ("架构依据", "范围", "Why", "What Changes",
                "Acceptance", "Capabilities", "Impact"):
        assert sec in flat


def test_scenarios_group_is_the_generator_scenarios_apiary():
    from _lib.improvement_section_contract import (
        GATE_REQUIRED_SECTION_GROUPS,
        GENERATOR_INPUT_CANDIDATES,
    )

    gen = [tuple(GENERATOR_INPUT_CANDIDATES["scenarios"])]
    assert ("关键场景", "Scenarios") in [tuple(g) for g in GATE_REQUIRED_SECTION_GROUPS]
    assert gen == [("关键场景", "Scenarios")]


def test_generator_reads_single_source_not_literal_candidates():
    src = _GENERATOR.read_text(encoding="utf-8")
    assert "from _lib.improvement_section_contract import" in src
    assert "GENERATOR_INPUT_CANDIDATES" in src
    for key in ("why", "scope", "scenarios", "constraints", "acceptance"):
        assert f'cand["{key}"]' in src, f"generator 未引用 GENERATOR_INPUT_CANDIDATES[{key!r}]"
    # 不得再出现写死的候选标题列表（如 _extract_section(improvements_md, ["范围", "What Changes", "Scope"])）
    literal = re.search(
        r'_extract_section(?:_raw)?\(\s*improvements_md,\s*\[[^\]]*(?:"范围"|"关键场景"|"验收")[^\]]*\]',
        src,
    )
    assert literal is None, f"生成器仍写死候选标题：{literal.group(0)}"


def test_gate_reads_single_source_not_bash_array():
    src = _GATE.read_text(encoding="utf-8")
    assert "GATE_REQUIRED_SECTION_GROUPS" in src
    assert "from _lib.improvement_section_contract import GATE_REQUIRED_SECTION_GROUPS" in src
    # Check 1 不得再枚举写死章节数组
    assert 'for sec in "架构依据" "范围"' not in src


def test_doctor_check_references_same_constant():
    assert _DOCTOR.is_file(), "doctor 巡检面尚未实现"
    src = _DOCTOR.read_text(encoding="utf-8")
    assert "GENERATOR_INPUT_CANDIDATES" in src
    assert "_lib.improvement_section_contract" in src
