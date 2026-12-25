"""`generate_spec_delta` 的 delta 载体判定。

判据来源：improvement `fix-p0-delta-carrier-form-classifier` 的 AC-1 / AC-2 / AC-3。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load_generator():
    path = ROOT / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"
    spec = importlib.util.spec_from_file_location("gen_full_proposal", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _improvement(delta_value: str | None, semantic: str | None = None) -> str:
    lines = ["---", "优先级: P2", "---", "", "## Why", "x", "", "## What Changes", "x", ""]
    if delta_value is not None:
        lines += [f"**delta**: {delta_value}", ""]
    if semantic is not None:
        lines += [f"**语义要求**: {semantic}", ""]
    return "\n".join(lines)


def test_explicit_none_does_not_request_a_delta():
    """AC-1：显式声明「无 delta」⇒ 走「不生成」路径（不是「必须给语义要求」的死路）。"""
    module = _load_generator()
    try:
        module.generate_spec_delta(_improvement("无（恢复既有契约的可达性）"), "c1")
    except module.DeltaNotRequested as exc:
        assert "delta" in str(exc)
    else:
        raise AssertionError("explicit 'no delta' must not generate a delta")


def test_absent_field_does_not_request_a_delta():
    """AC-3：头行缺省 ⇒ 行为不变（DeltaNotRequested）。"""
    module = _load_generator()
    try:
        module.generate_spec_delta(_improvement(None), "c1")
    except module.DeltaNotRequested:
        pass
    else:
        raise AssertionError("absent delta field must not generate a delta")


def test_invalid_value_names_the_field_and_the_legal_forms():
    """AC-2：非法取值 ⇒ 报错指名该字段 + 合法取值清单，且**不得**说「缺少语义要求」。"""
    module = _load_generator()
    try:
        module.generate_spec_delta(_improvement("行为不变：修的是日志"), "c1")
    except ValueError as exc:
        message = str(exc)
        assert "delta" in message
        assert "added" in message and "modified" in message
        assert "语义要求" not in message, message
    else:
        raise AssertionError("an invalid delta value must be refused")


def test_a_requested_delta_still_requires_the_semantic_carrier():
    """AC-3：真的请求 delta 却没给 `**语义要求**` ⇒ 仍报「缺少语义要求」（原语义不变）。"""
    module = _load_generator()
    try:
        module.generate_spec_delta(_improvement("added my-capability"), "c1")
    except ValueError as exc:
        assert "语义要求" in str(exc)
    else:
        raise AssertionError("a requested delta without 语义要求 must be refused")


# ── ADR-0069 / fix-delta-carrier-semantic-parse: 多行 + 三态诊断 ──────────────


def _md(lines: list[str]) -> str:
    return "\n".join(lines) + "\n"


def test_multiline_semantic_required_bolds_render_all_requirements():
    md = _md([
        "**delta**: added my-capability",
        "**语义要求**: req-1 | body-1 | scene-1 | when-1 | then-1",
        "**语义要求**: req-2 | body-2 | scene-2 | when-2 | then-2",
        "**语义要求**: req-3 | body-3 | scene-3 | when-3 | then-3",
    ])
    module = _load_generator()
    out = module.generate_spec_delta(md, "c1")
    assert out.count("### Requirement:") == 3
    for n in (1, 2, 3):
        assert f"### Requirement: req-{n}" in out
    assert "body-3" in out and "when-3" in out and "then-3" in out


def test_malformed_chunk_message_names_index_count_line_and_hint():
    md = _md(["**delta**: added my-capability",
              "**语义要求**: req | body | scene | WHEN x THEN y"])
    module = _load_generator()
    try:
        module.generate_spec_delta(md, "c1")
    except ValueError as exc:
        m = str(exc)
        assert "第 1 条" in m
        assert "4 段" in m
        assert "5 段" in m
        assert "行" in m
        assert "字段内不得出现" in m
        assert "缺少 **语义要求** 载体" not in m
    else:
        raise AssertionError("expected ValueError")


def test_six_field_chunk_reports_actual_count():
    md = _md(["**delta**: added my-capability",
              "**语义要求**: req | b | s | w | extra | t"])
    module = _load_generator()
    try:
        module.generate_spec_delta(md, "c1")
    except ValueError as exc:
        assert "实际 6 段" in str(exc), str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_empty_field_is_refused_by_field_index():
    md = _md(["**delta**: added my-capability",
              "**语义要求**: req | b | | w | t"])
    module = _load_generator()
    try:
        module.generate_spec_delta(md, "c1")
    except ValueError as exc:
        m = str(exc)
        assert "字段 #2 为空" in m
        assert "缺少 **语义要求** 载体" not in m
    else:
        raise AssertionError("expected ValueError")


def test_empty_carrier_has_distinct_message_not_missing_prefix():
    md = _md(["**delta**: added my-capability", "**语义要求**:"])
    module = _load_generator()
    try:
        module.generate_spec_delta(md, "c1")
    except ValueError as exc:
        m = str(exc)
        assert "载体为空" in m
        assert "缺少 **语义要求** 载体" not in m
        assert "第 2 行" in m
    else:
        raise AssertionError("expected ValueError")


def test_missing_carrier_keeps_exact_prefix():
    md = _md(["**delta**: added my-capability"])
    module = _load_generator()
    try:
        module.generate_spec_delta(md, "c1")
    except ValueError as exc:
        assert str(exc).startswith("缺少 **语义要求** 载体"), str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_empty_head_line_mixed_with_valid_chunk_reports_line():
    md = _md(["**delta**: added my-capability",
              "**语义要求**: ok | b | s | w | t",
              "**语义要求**:",
              "**语义要求**: ok2 | b2 | s2 | w2 | t2"])
    module = _load_generator()
    try:
        module.generate_spec_delta(md, "c1")
    except ValueError as exc:
        m = str(exc)
        assert "第 3 行 **语义要求** 头行值为空" in m, m
        assert "缺少 **语义要求** 载体" not in m
    else:
        raise AssertionError("empty head line must be refused")


def test_mixed_valid_and_malformed_is_refused_whole():
    md = _md(["**delta**: added my-capability",
              "**语义要求**: ok | b | s | w | t",
              "**语义要求**: bad | b | s | w"])
    module = _load_generator()
    try:
        module.generate_spec_delta(md, "c1")
    except ValueError as exc:
        assert "第 2 条" in str(exc)
    else:
        raise AssertionError("mixed valid/malformed must be refused whole")


def test_uppercase_added_and_full_width_colon_are_accepted():
    md = _md(["**delta**: ADDED my-capability",
              "**语义要求**： req | b | s | w | t"])
    module = _load_generator()
    out = module.generate_spec_delta(md, "c1")
    assert "### Requirement: req" in out


def test_fenced_example_head_line_is_ignored():
    md = _md([
        "**delta**: added my-capability",
        "```markdown",
        "**语义要求**: fake | b | s | w | t",
        "```",
        "**语义要求**: real | b | s | w | t",
    ])
    module = _load_generator()
    out = module.generate_spec_delta(md, "c1")
    assert "### Requirement: real" in out
    assert "### Requirement: fake" not in out
