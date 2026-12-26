"""活规范 THEN 截断残留守卫：`deferral-registration`（ADR-0069）。

旧 P0 生成器把 6 段 `**语义要求**` chunk 静默截断成前 5 段 ⇒「动作」段被当成 THEN
（旧错文本 = THEN 只写 `rddf doctor runs`），真 THEN 被丢。修正经 MODIFIED delta 应用到
`openspec/specs/deferral-registration/spec.md`（change `fix-live-spec-deferral-registration-then`）。

本守卫钉住真语义 WHEN/THEN、旧错文本不回流、以及场景名有序列表守恒。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _live_spec_scenario_helper import (  # noqa: E402
    assert_when_then,
    requires_specs_dir,
    scenario_names,
    spec_path,
)

CAPABILITY = "deferral-registration"
SCENARIO = "An unregistered deferral is reported"
TRUE_WHEN = (
    "an improvement document contains a deferral statement without a "
    "registration target and `rddf doctor` runs"
)
TRUE_THEN = "it reports one warning naming the file and the line"
OLD_THEN = "- **THEN** `rddf doctor` runs"


def _text() -> str:
    return spec_path(CAPABILITY).read_text(encoding="utf-8")


@requires_specs_dir
def test_scenario_when_then_is_true_semantics() -> None:
    assert_when_then(_text(), SCENARIO, TRUE_WHEN, TRUE_THEN)


@requires_specs_dir
def test_old_truncated_then_is_gone() -> None:
    assert OLD_THEN not in _text()


@requires_specs_dir
def test_scenario_title_list_is_conserved() -> None:
    assert scenario_names(_text()) == [SCENARIO]
