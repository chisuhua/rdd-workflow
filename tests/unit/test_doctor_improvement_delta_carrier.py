"""doctor 类别 `improvement-delta-carrier`。

判据来源：improvement `fix-p0-delta-carrier-form-classifier` 的 AC-4 / AC-5。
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


def _write_improvement(root: Path, name: str, delta_value: str | None) -> None:
    d = root / ".rddf" / "improvements"
    d.mkdir(parents=True, exist_ok=True)
    lines = ["---", "优先级: P2", "状态: pending", "---", "", "## Why", "x", ""]
    if delta_value is not None:
        lines += [f"**delta**: {delta_value}", ""]
    (d / name).write_text("\n".join(lines), encoding="utf-8")


def test_an_illegal_value_is_reported_as_critical(tmp_path):
    """AC-5：非法取值 ⇒ CRITICAL（该 improvement 的 P0 必然 exit 1 ⇒ 阻塞）。"""
    _write_improvement(tmp_path, "bad.md", "行为不变：修的是日志")
    findings = _run(tmp_path)
    assert findings, "an illegal delta value must be reported"
    assert any(f.severity.value == "CRITICAL" for f in findings), [f.severity for f in findings]
    assert any("delta" in (f.snippet or "") for f in findings)


def test_legal_values_are_silent(tmp_path):
    """AC-4：合法取值（added / modified / 显式无 delta / 缺省）⇒ 零 finding。"""
    _write_improvement(tmp_path, "a.md", "added my-capability")
    _write_improvement(tmp_path, "b.md", "modified my-capability")
    _write_improvement(tmp_path, "c.md", "无（不需要 delta）")
    _write_improvement(tmp_path, "d.md", None)
    findings = _run(tmp_path)
    assert not findings, [f.snippet for f in findings]


def test_a_missing_improvements_directory_is_silent(tmp_path):
    findings = _run(tmp_path)
    assert not findings
