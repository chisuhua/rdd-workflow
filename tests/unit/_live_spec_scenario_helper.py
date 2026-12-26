"""活规范「截断 THEN」守卫族的共享 helper（`test_live_spec_*_then.py` 共用）。

背景（ADR-0069）：旧 P0 生成器对 6 段 `**语义要求**` chunk 静默取前 5 段 ⇒「动作」段被当成 THEN、
真 THEN 被丢 ⇒ 错误 THEN 落进 `openspec/specs/**` 活规范。修正是经 MODIFIED delta 应用；
这些守卫钉住修正后的真语义 WHEN/THEN，并确保旧错文本不再回流。

`openspec/specs/` 缺失的环境（无该目录）⇒ `requires_specs_dir` skip（沿用
`test_spec_requirement_form.py` 的同款约定）。
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SPECS_DIR = REPO_ROOT / "openspec" / "specs"

requires_specs_dir = pytest.mark.skipif(
    not SPECS_DIR.is_dir(),
    reason="openspec/specs/ not present in this environment",
)


def spec_path(capability: str) -> Path:
    return SPECS_DIR / capability / "spec.md"


def scenario_names(text: str) -> list[str]:
    """全文 `#### Scenario:` 标题（有序列表，守恒判据用）。"""
    return re.findall(r"^#### Scenario: (.+)$", text, re.M)


def scenario_block(text: str, name: str) -> str:
    """按 scenario 名取块（到下一个 scenario / requirement / section 标题为止）。"""
    m = re.search(
        rf"^#### Scenario: {re.escape(name)}\s*$(.*?)(?=^#### Scenario:|^### Requirement:|^## |\Z)",
        text,
        re.M | re.S,
    )
    assert m is not None, f"scenario not found: {name}"
    return m.group(1)


def assert_when_then(text: str, scenario: str, when: str, then: str) -> None:
    """断言 scenario 块内 `- **WHEN** …` / `- **THEN** …` 行逐字等于真语义。"""
    lines = [ln.strip() for ln in scenario_block(text, scenario).splitlines() if ln.strip()]
    assert f"- **WHEN** {when}" in lines, lines
    assert f"- **THEN** {then}" in lines, lines
