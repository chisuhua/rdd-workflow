"""improvement 章节契约的**单一真源**（契约 A = brainstorm HARD-GATE；契约 B = P0 生成器输入）。

两套契约分属不同机制、不同年代：
- 契约 B（`GENERATOR_INPUT_CANDIDATES`）：P0 `generate_full_proposal.py` 读取的 5 段输入
  候选标题；任一缺失 / 正文空白 ⇒ 拒绝生成（`MissingGeneratorInputError`）。
- 契约 A（`GATE_REQUIRED_SECTION_GROUPS`）：`pre_create_brainstorm_check.sh` 的必需章节组；
  每组任一候选标题命中即算该章节存在（`关键场景` / `Scenarios` 是 2026-12 增补，锁定两契约对齐）。

gate（经 python 读本模块）/ 生成器 / doctor 巡检面 / 单测**都引用同一份常量** ⇒
「守卫改 A、生成器仍按 B 判」的漂移不再可能悄悄发生。
"""
from __future__ import annotations

import re

GENERATOR_INPUT_CANDIDATES: dict[str, list[str]] = {
    "why": ["Why", "架构依据"],
    "scope": ["范围", "What Changes", "Scope"],
    "scenarios": ["关键场景", "Scenarios"],
    "constraints": ["技术约束", "Capabilities", "Constraints"],
    "acceptance": ["验收", "验收标准", "Acceptance", "Acceptance Criteria"],
}

# 契约 A：每组任一候选标题命中即算该章节存在。
# Why / What Changes 在 gate 的 Check 1 与 Check 2 中被双计（有意保留，见 gate 注释）。
GATE_REQUIRED_SECTION_GROUPS: list[tuple[str, ...]] = [
    ("架构依据",),
    ("范围",),
    ("Why",),
    ("What Changes",),
    ("Acceptance",),
    ("Capabilities",),
    ("Impact",),
    ("关键场景", "Scenarios"),
]


def _extract_first_section(md: str, titles: list[str]) -> str | None:
    """Return the body of the first candidate heading found; None if no heading exists."""
    for t in titles:
        m = re.search(
            rf"^## {re.escape(t)}\s*$(.*?)(?=^## |\Z)", md, re.MULTILINE | re.DOTALL
        )
        if m:
            return m.group(1)
    return None


def generator_input_problems(improvements_md: str) -> list[tuple[str, str]]:
    """Return ``[(segment, reason)]`` for the 5 generator inputs.

    ``reason`` is ``"missing"`` (no accepted heading present) or ``"empty"``
    (heading present but extracted body is blank). This mirrors the P0
    generator's acceptance rule exactly:
      - first matching candidate heading wins (priority order);
      - ``why`` merges both accepted headings (either non-empty counts as present).
    """
    problems: list[tuple[str, str]] = []
    for segment, titles in GENERATOR_INPUT_CANDIDATES.items():
        bodies = [_extract_first_section(improvements_md, [t]) for t in titles]
        present = any(b is not None for b in bodies)
        if segment == "why":
            nonempty = any(b and b.strip() for b in bodies)
        else:
            first = next((b for b in bodies if b is not None), None)
            nonempty = bool(first and first.strip())
        if not present:
            problems.append((segment, "missing"))
        elif not nonempty:
            problems.append((segment, "empty"))
    return problems


def missing_generator_input_segments(improvements_md: str) -> list[str]:
    """Segment keys (of ``GENERATOR_INPUT_CANDIDATES``) that are missing or blank."""
    return [segment for segment, _reason in generator_input_problems(improvements_md)]
