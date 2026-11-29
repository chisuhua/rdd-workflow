"""spec delta 的 **MODIFIED 语义** + 版本分流（AC8 / AC9 / AC13）。

载体（design D-1，**粗体头行**）::

    **delta**: modified <capability>
    **语义要求**: <requirement> | <body> | <scenario> | <WHEN> | <THEN>

MODIFIED 的硬约束：块内**必须含 main spec 该 requirement 的全部既有 Scenario**
（openspec 归档时逐个比对，缺一个即 abort）。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

_SCRIPT = _ROOT / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"
_spec = importlib.util.spec_from_file_location("gen_fp_modified", _SCRIPT)
gen_fp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen_fp)

_SPEC_DIR = _ROOT / "openspec" / "specs" / "generator-scope-extraction" / "spec.md"
_TARGET_REQ = "generate-proposal-backward-compatible"
_EXISTING_SCENARIO = "bullet-only file produces same item count"


def _md(capability: str | None, requirement: str, mode: str = "modified") -> str:
    head = f"**delta**: {mode} {capability}\n" if capability else ""
    return (
        f"{head}**语义要求**: {requirement} | 系统 SHALL 以 golden snapshot 断言语料回归"
        " | 语料快照随语料增长刷新 | 语料新增 improvement 时 | 快照被同 PR 刷新\n\n"
        "## Acceptance\n\n- [ ] 一条验收\n"
    )


def test_modified_target_is_emitted() -> None:
    out = gen_fp.generate_spec_delta(
        _md("generator-scope-extraction", _TARGET_REQ), "probe"
    )
    assert out.splitlines()[0] == "## MODIFIED Requirements", out[:200]
    assert f"### Requirement: {_TARGET_REQ}" in out, out
    # 既有 Scenario 必须**逐字保留**（openspec 归档前置）
    assert f"#### Scenario: {_EXISTING_SCENARIO}" in out, out
    # 作者的新场景也要在
    assert "#### Scenario: 语料快照随语料增长刷新" in out, out


def test_same_title_scenario_is_replaced_not_duplicated() -> None:
    """作者场景名**命中**既有场景名 ⇒ 用作者版本**替换**该条（不留两条同名）。

    实测依据（openspec 1.14.3）：守恒检查按**场景名**键控 ⇒ 同名改写正文是合法替代；
    旧实现逐字复制 + 追加 ⇒ 归档后 spec 出现两条同名且 THEN 矛盾的场景（openspec 不报）。
    """
    md = (
        "**delta**: modified generator-scope-extraction\n"
        "**语义要求**: generate-proposal-backward-compatible | 系统 SHALL 拒绝空转入口"
        f" | {_EXISTING_SCENARIO} | 语料新增 improvement 时 | 生成器拒绝并给模板\n"
    )
    out = gen_fp.generate_spec_delta(md, "probe")
    assert out.count(f"#### Scenario: {_EXISTING_SCENARIO}") == 1, out
    assert "- **THEN** 生成器拒绝并给模板" in out, out


def test_conservation_guard_refuses_dropped_scenario() -> None:
    """既有场景名不在输出里 ⇒ 拒绝（openspec <1.7.0 时这是唯一守卫）。"""
    main = (
        "### Requirement: R\n\nbody\n\n"
        "#### Scenario: keep me\n\n- **WHEN** a\n- **THEN** b"
    )
    out_block = (
        "### Requirement: R\n\nnb\n\n"
        "#### Scenario: another\n\n- **WHEN** a\n- **THEN** b"
    )
    with pytest.raises(ValueError) as exc:
        gen_fp.assert_scenarios_conserved(main, out_block)
    assert "keep me" in str(exc.value), str(exc.value)


def test_skill_doc_states_title_keyed_conservation() -> None:
    """D3 契约措辞必须是「按场景名保留」（比 openspec 真实判据更严的「逐字」已废止）。"""
    text = (_ROOT / "skills/rdd-builder/SKILL.md").read_text(encoding="utf-8")
    assert "按场景名" in text, "D3 措辞未更新为按场景名保留"
    assert "必须逐字保留" not in text, "旧的「必须逐字保留」措辞仍在"


def test_missing_target_requirement_is_refused() -> None:
    with pytest.raises(ValueError) as exc:
        gen_fp.generate_spec_delta(_md("generator-scope-extraction", "no-such-requirement"), "probe")
    assert "no-such-requirement" in str(exc.value), str(exc.value)


def test_unknown_capability_is_refused() -> None:
    with pytest.raises(ValueError) as exc:
        gen_fp.generate_spec_delta(_md("no-such-capability", _TARGET_REQ), "probe")
    assert "no-such-capability" in str(exc.value), str(exc.value)


def test_added_mode_when_declared_as_added() -> None:
    out = gen_fp.generate_spec_delta(
        _md("probe-capability", "family-domain-has-four-values", mode="added"), "probe"
    )
    assert out.splitlines()[0] == "## ADDED Requirements", out[:200]


def test_no_declaration_is_skip() -> None:
    """opt-in：未声明 ⇒ DeltaNotRequested（不是失败）。"""
    with pytest.raises(gen_fp.DeltaNotRequested):
        gen_fp.generate_spec_delta(_md(None, "family-domain-has-four-values"), "probe")


def test_version_comparison_is_semantic_not_lexicographic() -> None:
    """AC13：版本比较必须**语义化**（`1.14.3 > 1.7.0`，字符串比较会判反）。"""
    from _lib import openspec_version as ov

    assert ov.at_least((1, 7, 0), (1, 14, 3)) is True
    assert ov.at_least((1, 7, 0), (1, 4, 1)) is False
    assert ov.at_least((1, 7, 0), (1, 7, 0)) is True
    assert ov.native_scenario_conservation_available((1, 14, 3)) is True
    assert ov.native_scenario_conservation_available((1, 4, 1)) is False


def test_legacy_openspec_still_gets_local_guard(monkeypatch, capsys) -> None:
    """AC13：<1.7.0（无原生检查）时**本地预检仍是唯一守卫** ⇒ 必须显式告警。"""
    monkeypatch.setenv("RDDF_OPENSPEC_VERSION", "1.4.1")
    out = gen_fp.generate_spec_delta(
        _md("generator-scope-extraction", _TARGET_REQ), "probe"
    )
    assert f"#### Scenario: {_EXISTING_SCENARIO}" in out, out
    assert "本地预检" in capsys.readouterr().err


def test_missing_openspec_cli_is_not_fatal(monkeypatch) -> None:
    """边界：本机没有 openspec CLI ⇒ 探测返回 None（**不崩**），并按「无原生检查」保守处理。"""
    from _lib import openspec_version as ov

    monkeypatch.delenv("RDDF_OPENSPEC_VERSION", raising=False)

    def _boom(*a, **k):
        raise FileNotFoundError("openspec")

    monkeypatch.setattr(ov.subprocess, "run", _boom)
    assert ov.current_version() is None
    assert ov.native_scenario_conservation_available() is False
    # 生成侧仍能工作（本地预检兜底），不因探测失败而崩
    out = gen_fp.generate_spec_delta(
        _md("generator-scope-extraction", "generate-proposal-backward-compatible"), "probe"
    )
    assert f"#### Scenario: {_EXISTING_SCENARIO}" in out


#: 主 spec 该 requirement 的正文独有短语（用于断言「旧正文不得残留」）。
_OLD_BODY_PHRASE = "Corpus regression MUST be asserted by a checked-in"


def test_modified_body_is_author_body_not_main_spec_body() -> None:
    """MODIFIED 的 requirement 正文 = 作者正文；主 spec 的旧正文**不得**残留。

    回归背景：`_split_scenarios` 的 `header` 含「标题 + 旧正文」，旧实现直接拼 header
    ⇒ 输出 = 旧正文 + 作者正文 ⇒ 归档后 requirement 自相矛盾而 `openspec validate` 不报。
    """
    out = gen_fp.generate_spec_delta(
        _md("generator-scope-extraction", _TARGET_REQ), "probe"
    )
    assert _OLD_BODY_PHRASE not in out, (
        "旧正文被拼接进 MODIFIED 块（应为作者正文替换旧正文）:\n" + out[:600]
    )
    assert "系统 SHALL 以 golden snapshot 断言语料回归" in out, out


_ARCHIVED_IMPROVEMENT = (
    _ROOT / ".rddf" / "improvements" / "fix-commit-gate-generator-fake-green.md"
)
#: 该 improvement 要 modified 的 capability 主 spec 正文独有短语。
_COMMIT_GATE_OLD_BODY_PHRASE = "only auto-derive verification commands"


def test_archived_corpus_has_no_old_body_leftover(monkeypatch) -> None:
    """真实语料（**已归档** improvement）：MODIFIED 输出不得含主 spec 的旧正文短语。

    只用已归档 improvement 当语料 —— 仍在演进的 improvement 会让断言输入随别人的修订漂移
    （design D-4：避免双向依赖）。
    """
    monkeypatch.setenv("PROJECT_ROOT", str(_ROOT))
    out = gen_fp.generate_spec_delta(
        _ARCHIVED_IMPROVEMENT.read_text(encoding="utf-8"), "probe"
    )
    assert _COMMIT_GATE_OLD_BODY_PHRASE not in out, (
        "旧正文残留（语料级）:\n" + out[:600]
    )
