"""`_lib/delta_carrier.py` —— `**delta**` 头行取值的分类器。

判据来源：improvement `fix-p0-delta-carrier-form-classifier` 的 AC-2 / AC-3 / AC-4。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _lib.delta_carrier import (  # noqa: E402
    DELTA_FORMS,
    classify_delta_field,
    describe_legal_forms,
)


def test_absent_field_is_absent():
    assert classify_delta_field(None) == "absent"
    assert classify_delta_field("") == "absent"
    assert classify_delta_field("   ") == "absent"


def test_explicit_none_forms_are_none():
    for value in ("无", "无（恢复既有契约的可达性，不改对外接口形态）", "none", "None",
                  "no", "N/A", "没有"):
        assert classify_delta_field(value) == "none", value


def test_added_and_modified_are_recognised():
    assert classify_delta_field("added my-capability") == "added"
    assert classify_delta_field("modified my-capability") == "modified"
    assert classify_delta_field("MODIFIED my-capability") == "modified"


def test_anything_else_is_invalid():
    # 散文形态：既不是 added/modified，也不是显式无 delta ⇒ 必须被判为 invalid
    # （否则生成器会推进「必须给语义要求」的死路，门也报不出来）。
    for value in ("行为不变：修的是日志与异常可见性；无需活规范变更",
                  "纯测试面债务与新增 lint；不改对外契约，无需活规范变更",
                  "新增",
                  "added",
                  "modified"):
        assert classify_delta_field(value) == "invalid", value


def test_the_legal_forms_are_documented_for_the_error_message():
    text = describe_legal_forms()
    assert "added" in text and "modified" in text
    assert "none" in text.lower() or "无" in text
    assert text == DELTA_FORMS or DELTA_FORMS in text


# ── parse_semantic_requirements (ADR-0069 / fix-delta-carrier-semantic-parse) ──

from _lib.delta_carrier import parse_semantic_requirements  # noqa: E402

_VALID = "req | body | scenario | when | then"


def _doc(*lines: str) -> str:
    return "\n".join(lines) + "\n"


def test_multiline_head_lines_are_all_collected():
    text = _doc(
        "**语义要求**: req-1 | body-1 | scen-1 | when-1 | then-1",
        "**语义要求**: req-2 | body-2 | scen-2 | when-2 | then-2",
        "**语义要求**: req-3 | body-3 | scen-3 | when-3 | then-3",
    )
    r = parse_semantic_requirements(text)
    assert r.header_count == 3
    assert r.nonempty_chunk_count == 3
    assert r.header_lines == [1, 2, 3]
    assert [q["requirement"] for q in r.requirements] == ["req-1", "req-2", "req-3"]
    assert r.problems == []


def test_single_line_double_semicolon_is_equivalent():
    text = _doc(
        "**语义要求**: req-1 | body-1 | scen-1 | when-1 | then-1 ;; "
        "req-2 | body-2 | scen-2 | when-2 | then-2"
    )
    r = parse_semantic_requirements(text)
    assert [q["requirement"] for q in r.requirements] == ["req-1", "req-2"]


def test_mixed_multiline_and_double_semicolon_preserves_document_order():
    text = _doc(
        "**语义要求**: req-1 | b | s | w | t ;; req-2 | b | s | w | t",
        "**语义要求**: req-3 | b | s | w | t",
    )
    r = parse_semantic_requirements(text)
    assert [q["requirement"] for q in r.requirements] == ["req-1", "req-2", "req-3"]
    assert r.nonempty_chunk_count == 3
    assert r.header_lines == [1, 2]


def test_trailing_and_empty_chunks_are_ignored():
    text = _doc(
        "**语义要求**: req-1 | b | s | w | t ;; ;;  ;; ",
    )
    r = parse_semantic_requirements(text)
    assert r.problems == []
    assert [q["requirement"] for q in r.requirements] == ["req-1"]
    assert r.nonempty_chunk_count == 1


def test_full_width_colon_is_accepted():
    r = parse_semantic_requirements(_doc("**语义要求**： req | b | s | w | t"))
    assert r.header_count == 1
    assert [q["requirement"] for q in r.requirements] == ["req"]


def test_four_field_chunk_is_a_problem_with_index_and_line():
    r = parse_semantic_requirements(_doc("**语义要求**: req | b | s | WHEN x THEN y"))
    assert r.requirements == []
    assert len(r.problems) == 1
    p = r.problems[0]
    assert (p.index, p.found, p.expected, p.line, p.reason) == (1, 4, 5, 1, "field_count")


def test_six_field_chunk_is_a_problem_reporting_actual_count():
    r = parse_semantic_requirements(_doc("**语义要求**: req | b | s | w | extra | t"))
    assert r.requirements == []
    p = r.problems[0]
    assert (p.index, p.found, p.reason) == (1, 6, "field_count")


def test_empty_field_is_a_problem_with_field_index():
    r = parse_semantic_requirements(_doc("**语义要求**: req | b | | w | t"))
    assert r.requirements == []
    p = r.problems[0]
    assert (p.index, p.found, p.reason, p.field_index) == (1, 5, "empty_field", 2)


def test_mixed_valid_and_malformed_returns_no_requirements():
    r = parse_semantic_requirements(_doc(
        "**语义要求**: ok | b | s | w | t ;; bad | b | s | w"
    ))
    assert r.requirements == []
    assert r.nonempty_chunk_count == 2
    p = r.problems[0]
    assert (p.index, p.found, p.reason) == (2, 4, "field_count")


def test_empty_head_line_is_empty_header_problem():
    r = parse_semantic_requirements(_doc("**语义要求**:"))
    assert r.header_count == 1
    assert r.nonempty_chunk_count == 0
    assert r.requirements == []
    p = r.problems[0]
    assert (p.index, p.found, p.reason, p.line) == (None, 0, "empty_header", 1)


def test_nonempty_chunk_count_discriminates_empty_carrier_from_format_error():
    # 「合法 chunk + 空值头行」⇒ nonempty_chunk_count == 1 ⇒ 格式错
    mixed = parse_semantic_requirements(_doc(
        "**语义要求**: req | b | s | w | t",
        "**语义要求**:",
    ))
    assert mixed.header_count == 2
    assert mixed.nonempty_chunk_count == 1
    assert any(p.reason == "empty_header" for p in mixed.problems)
    # 「仅 ;; 头行 + 空值头行」⇒ nonempty_chunk_count == 0 ⇒ 载体为空
    empty = parse_semantic_requirements(_doc(
        "**语义要求**: ;;",
        "**语义要求**:",
    ))
    assert empty.header_count == 2
    assert empty.nonempty_chunk_count == 0
    assert empty.requirements == []


def test_head_lines_inside_fenced_code_block_are_ignored():
    text = "\n".join([
        "```markdown",
        "**语义要求**: fake | b | s | w | t",
        "```",
        "**语义要求**: real | b | s | w | t",
    ]) + "\n"
    r = parse_semantic_requirements(text)
    assert r.header_count == 1
    assert [q["requirement"] for q in r.requirements] == ["real"]


def test_indented_list_prefixed_and_continuation_lines_are_not_head_lines():
    text = "\n".join([
        "  **语义要求**: indented | b | s | w | t",
        "- **语义要求**: listed | b | s | w | t",
        "**语义要求**: real | b | s | w | t",
        "continuation part of then",
    ]) + "\n"
    r = parse_semantic_requirements(text)
    assert r.header_count == 1
    assert [q["requirement"] for q in r.requirements] == ["real"]


def test_bom_prefix_does_not_break_parsing():
    r = parse_semantic_requirements("\ufeff**语义要求**: req | b | s | w | t\n")
    assert r.header_count == 1
    assert [q["requirement"] for q in r.requirements] == ["req"]
