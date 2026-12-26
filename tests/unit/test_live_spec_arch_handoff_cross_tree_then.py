"""活规范 THEN 截断残留守卫：`arch-handoff-cross-tree-diagnostics`（ADR-0069）。

旧 P0 生成器把 6 段 `**语义要求**` chunk 静默截断成前 5 段 ⇒「动作」段被当成 THEN
（旧错文本 = THEN 只写 `运行 arch 质量门` / `重新计算 planner feedback`），真 THEN 被丢。
修正经 MODIFIED delta 应用到 `openspec/specs/arch-handoff-cross-tree-diagnostics/spec.md`
（change `fix-live-spec-arch-handoff-cross-tree-then`，2 条 requirement）。

本守卫钉住 2 条真语义 WHEN/THEN、旧错文本不回流、场景名有序列表守恒、以及
第 3 条 `submodule-phase-path-split`（未截断）逐字不变。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _live_spec_scenario_helper import (  # noqa: E402
    assert_when_then,
    requires_specs_dir,
    scenario_names,
    spec_path,
)

CAPABILITY = "arch-handoff-cross-tree-diagnostics"
CROSS_TREE_SCENARIO = "cross-tree-notice-nonblocking"
STALE_SCENARIO = "fingerprint-staleness-without-revision-bump"
SUBMODULE_SCENARIO = "submodule-phase-actual-paths"

CROSS_TREE_WHEN = "消费者在 A 树读到由 B 树写入的 handoff（同 ADR 集）并运行 arch 质量门"
CROSS_TREE_THEN = (
    "输出一条 artifact_root 相关的 notice，报告 passed 仍为 True，"
    "且 strict 模式不将其升级为失败"
)
STALE_WHEN = (
    "另一棵 ADR 集不同的树覆盖了 canonical handoff，revision 递增但 feedback 的 "
    "computed_from 记录的是旧指纹并重新计算 planner feedback"
)
STALE_THEN = "该 feedback 被标记为 stale"

SUBMODULE_WHEN = "在 git submodule 内完成一次 arch phase"
SUBMODULE_THEN = (
    "`.arch-handoff.json` 与 `sessions.json` 位于 submodule 根，"
    "`ledger.jsonl` 位于 superproject，三条路径均可断言"
)

OLD_TEXTS = ("- **THEN** 运行 arch 质量门", "- **THEN** 重新计算 planner feedback")


def _text() -> str:
    return spec_path(CAPABILITY).read_text(encoding="utf-8")


@requires_specs_dir
def test_cross_tree_scenario_when_then_is_true_semantics() -> None:
    assert_when_then(_text(), CROSS_TREE_SCENARIO, CROSS_TREE_WHEN, CROSS_TREE_THEN)


@requires_specs_dir
def test_fingerprint_staleness_scenario_when_then_is_true_semantics() -> None:
    assert_when_then(_text(), STALE_SCENARIO, STALE_WHEN, STALE_THEN)


@requires_specs_dir
def test_old_truncated_thens_are_gone() -> None:
    text = _text()
    for old in OLD_TEXTS:
        assert old not in text


@requires_specs_dir
def test_scenario_title_list_is_conserved() -> None:
    assert scenario_names(_text()) == [
        CROSS_TREE_SCENARIO,
        STALE_SCENARIO,
        SUBMODULE_SCENARIO,
    ]


@requires_specs_dir
def test_submodule_requirement_is_unchanged() -> None:
    text = _text()
    assert (
        "arch phase 在 submodule 内 SHALL 把 handoff 与 sessions.json 写入 submodule 自身根，"
        "而治理 ledger 写入 superproject"
    ) in text
    assert_when_then(text, SUBMODULE_SCENARIO, SUBMODULE_WHEN, SUBMODULE_THEN)
    assert re.findall(r"^### Requirement: (.+)$", text, re.M) == [
        "cross-tree-handoff-detection",
        "planner-feedback-fingerprint-staleness",
        "submodule-phase-path-split",
    ]
