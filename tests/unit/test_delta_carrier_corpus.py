"""ADR-0069 AC-7 / AC-8：`**语义要求**` 语料回归。

- AC-8：所有含 `**语义要求**` 头行的 improvement ⇒ `parse_semantic_requirements`
  零 problem 且 requirements 非空；
- AC-7：3 份 / 4 条 6 段 chunk 规范化后，条目数不变且 when/then 等于真语义值。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _lib.delta_carrier import parse_semantic_requirements  # noqa: E402

_IMPROVEMENTS = ROOT / ".rddf" / "improvements"


def _parse(name: str):
    text = (_IMPROVEMENTS / name).read_text(encoding="utf-8")
    return parse_semantic_requirements(text)


def test_all_improvements_with_carrier_parse_cleanly():
    checked = 0
    for path in sorted(_IMPROVEMENTS.glob("*.md")):
        result = parse_semantic_requirements(path.read_text(encoding="utf-8"))
        if result.header_count == 0:
            continue
        checked += 1
        assert result.problems == [], (path.name, result.problems)
        assert result.requirements, path.name
    assert checked >= 22, checked


def _by_req(result, name: str) -> dict[str, str]:
    matches = [r for r in result.requirements if r["requirement"] == name]
    assert len(matches) == 1, [r["requirement"] for r in result.requirements]
    return matches[0]


def test_deferral_registration_guard_carrier_then_is_true_semantics():
    r = _parse("add-deferral-registration-guard.md")
    req = _by_req(r, "Deferral statements SHALL carry a registration target")
    assert req["when"] == (
        "an improvement document contains a deferral statement without a "
        "registration target and `rddf doctor` runs"
    )
    assert req["then"] == "it reports one warning naming the file and the line"


def test_arch_state_root_diagnostics_carriers_then_are_true_semantics():
    r = _parse("align-arch-state-root-diagnostics.md")
    assert len(r.requirements) == 3
    c0 = _by_req(r, "cross-tree-handoff-detection")
    assert c0["when"] == "消费者在 A 树读到由 B 树写入的 handoff（同 ADR 集）并运行 arch 质量门"
    assert c0["then"] == (
        "输出一条 artifact_root 相关的 notice，报告 passed 仍为 True，且 strict 模式不将其升级为失败"
    )
    c1 = _by_req(r, "planner-feedback-fingerprint-staleness")
    assert c1["when"] == (
        "另一棵 ADR 集不同的树覆盖了 canonical handoff，revision 递增但 feedback 的 "
        "computed_from 记录的是旧指纹并重新计算 planner feedback"
    )
    assert c1["then"] == "该 feedback 被标记为 stale"


def test_worktree_build_hint_carrier_then_is_true_semantics():
    r = _parse("improve-worktree-build-hint.md")
    req = _by_req(r, "Worktree creation SHALL announce a missing build directory")
    assert req["when"] == (
        "Phase 2 created a worktree whose directory has no `build/` "
        "and the Phase 2 output is inspected"
    )
    assert req["then"] == "stderr contains the fixed hint line and stdout does not"
