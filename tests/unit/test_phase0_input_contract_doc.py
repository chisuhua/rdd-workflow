"""ADR-0065 文档一致性：P0 输入契约在 SKILL.md / 生成器 docstring 里的表述必须与决策一致。

判据是「关键短语存在 + 矛盾表述不存在」，不是行数或风格 —— 目的：
`rdd-builder` 的读者拿到的数据源结论只有一套（ADR-0065 Decision 1/2/3）。
"""
from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skills" / "rdd-builder" / "SKILL.md"
GEN = REPO / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"


def test_skill_declares_purpose_split_sources():
    text = SKILL.read_text(encoding="utf-8")
    assert "生成真源" in text, "SKILL.md 必须写明 improvement 是生成真源 (ADR-0065 D1)"
    assert "AC 计数源" in text, "SKILL.md 必须写明 AC 计数以 proposal.md 优先 (ADR-0065 D1)"
    assert "四级解析" in text or "四級解析" in text, "缺少来源解析链说明"


def test_skill_declares_exemption_set():
    text = SKILL.read_text(encoding="utf-8")
    for token in ("E1", "E2", "E3", "E4"):
        assert token in text, f"缺少豁免集合条目 {token} (ADR-0065 D3)"
    assert "工件存在性" in text, "必须写明豁免只认工件存在性、不认路由触发方式"


def test_skill_no_longer_claims_improvement_is_guaranteed():
    # 旧句「rdd-builder 入口保证 improvement 存在」把约定当事实，正是静默骨架的根因
    text = SKILL.read_text(encoding="utf-8")
    assert "入口保证 improvement 存在" not in text


def test_skill_states_ac_count_normalization():
    text = SKILL.read_text(encoding="utf-8")
    assert "AC_COUNT" in text or "AC_COUNT` 必须是单个整数" in text
    assert '"0\\n0"' in text or '0\\n0' in text, "必须记录 grep -c 双打印这一实测坑"


def test_generator_docstring_does_not_imply_name_equality():
    text = GEN.read_text(encoding="utf-8")
    assert "IMPROVEMENTS_PATH" in text, "docstring 应说明入参由调用方传入"
    assert "文件名 == change 名" in text, "docstring 必须显式否定「文件名 == change 名」的旧约定"
