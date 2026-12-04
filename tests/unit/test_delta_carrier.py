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
