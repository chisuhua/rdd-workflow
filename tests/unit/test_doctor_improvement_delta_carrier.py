"""doctor 类别 `improvement-delta-carrier`。

判据来源：improvement `fix-p0-delta-carrier-form-classifier` 的 AC-4 / AC-5；
`fix-delta-carrier-semantic-parse` 的 AC-4（语义要求校验，ADR-0069）。
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "rdd-doctor" / "scripts"
for p in (str(ROOT), str(SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)


def _run(project_root: Path):
    module = importlib.import_module("checks.improvement_delta_carrier_check")
    return module.run(project_root)


_VALID_SEMANTIC = "req-a | body-a | scenario-a | when-a | then-a"


def _write_improvement(
    root: Path,
    name: str,
    delta_value: str | None,
    semantic: str | None = None,
) -> None:
    d = root / ".rddf" / "improvements"
    d.mkdir(parents=True, exist_ok=True)
    lines = ["---", "优先级: P2", "状态: pending", "---", "", "## Why", "x", ""]
    if delta_value is not None:
        lines += [f"**delta**: {delta_value}", ""]
    if semantic is not None:
        lines += [f"**语义要求**: {semantic}", ""]
    (d / name).write_text("\n".join(lines), encoding="utf-8")


def test_an_illegal_value_is_reported_as_critical(tmp_path):
    """AC-5：非法取值 ⇒ CRITICAL（该 improvement 的 P0 必然 exit 1 ⇒ 阻塞）。"""
    _write_improvement(tmp_path, "bad.md", "行为不变：修的是日志")
    findings = _run(tmp_path)
    assert findings, "an illegal delta value must be reported"
    assert any(f.severity.value == "CRITICAL" for f in findings), [f.severity for f in findings]
    assert any("delta" in (f.snippet or "") for f in findings)


def test_legal_values_are_silent(tmp_path):
    """AC-4：合法取值（added / modified / 显式无 delta / 缺省）+ 合法载体 ⇒ 零 finding。"""
    _write_improvement(tmp_path, "a.md", "added my-capability", _VALID_SEMANTIC)
    _write_improvement(tmp_path, "b.md", "modified my-capability", _VALID_SEMANTIC)
    _write_improvement(tmp_path, "c.md", "无（不需要 delta）")
    _write_improvement(tmp_path, "d.md", None)
    findings = _run(tmp_path)
    assert not findings, [f.snippet for f in findings]


def test_added_delta_without_semantic_carrier_is_critical(tmp_path):
    """AC-4（ADR-0069）：added/modified 缺 `**语义要求**` ⇒ CRITICAL。"""
    _write_improvement(tmp_path, "a.md", "added my-capability")
    findings = _run(tmp_path)
    assert findings, "a delta request without a semantic carrier must be reported"
    assert any(f.severity.value == "CRITICAL" for f in findings)
    assert any("语义要求" in (f.snippet or "") for f in findings)


def test_malformed_semantic_carrier_is_critical_with_line(tmp_path):
    """AC-4：段数错 ⇒ CRITICAL 且 Finding.line 指向出错头行。"""
    _write_improvement(
        tmp_path, "a.md", "added my-capability", "req | body | scenario | WHEN x THEN y"
    )
    findings = _run(tmp_path)
    assert findings
    assert any(f.severity.value == "CRITICAL" and f.line for f in findings), findings


def test_empty_semantic_carrier_is_critical(tmp_path):
    """AC-4：空载体（头行值为空）⇒ CRITICAL。"""
    _write_improvement(tmp_path, "a.md", "added my-capability", "")
    findings = _run(tmp_path)
    assert findings
    assert any(f.severity.value == "CRITICAL" and f.line for f in findings), findings


def test_none_delta_ignores_semantic_carrier(tmp_path):
    """AC-4：delta none/缺省 即使带 `**语义要求**` 也不校验。"""
    _write_improvement(tmp_path, "a.md", "无（不需要 delta）", "not five fields")
    _write_improvement(tmp_path, "b.md", None, "also not five fields")
    findings = _run(tmp_path)
    assert not findings, [f.snippet for f in findings]


def test_invalid_delta_short_circuits_semantic_error(tmp_path):
    """AC-4：invalid 取值短路在前（不叠加语义要求报错）。"""
    _write_improvement(tmp_path, "a.md", "行为不变：修的是日志", "req | body | s | w | t")
    findings = _run(tmp_path)
    assert len(findings) == 1, [f.snippet for f in findings]
    assert "illegal" in (findings[0].snippet or "")


def test_a_missing_improvements_directory_is_silent(tmp_path):
    findings = _run(tmp_path)
    assert not findings
