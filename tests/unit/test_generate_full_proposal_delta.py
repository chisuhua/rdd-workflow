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
