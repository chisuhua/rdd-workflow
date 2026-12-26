"""Generator tests for the project-local deferral census (AC-5/6/8)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "skills" / "rdd-doctor" / "scripts" / "gen_deferral_census.py"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _lib.deferral_registration import scan_terminal_findings  # noqa: E402


def _project(root: Path) -> Path:
    p = root / ".rddf" / "improvements" / "done.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('---\n状态: "已归档"\n---\n\n裸写另案。\n', encoding="utf-8")
    r = root / ".rddf" / "reviews" / "x.md"
    r.parent.mkdir(parents=True, exist_ok=True)
    r.write_text("历史另案。\n", encoding="utf-8")
    return root


def _gen(root, out=None, date="2026-12-26", cwd=None, env=None):
    cmd = [sys.executable, str(GEN), "--project-root", str(root), "--date", date]
    if out is not None:
        cmd += ["--out", str(out)]
    return subprocess.run(cmd, capture_output=True, text=True,
                          cwd=str(cwd or root.parent), env=env)


def _run_check(project_root: str):
    checks_dir = ROOT / "skills" / "rdd-doctor" / "scripts"
    for extra in (str(checks_dir), str(ROOT)):
        if extra not in sys.path:
            sys.path.insert(0, extra)
    from checks.deferral_registration_check import run
    return run(project_root)


def _data_rows(text: str) -> list[str]:
    return [ln for ln in text.splitlines() if ln.startswith("| ") and "`.rddf/" in ln]


def test_schema_columns_and_row_count(tmp_path):
    root = _project(tmp_path / "proj")
    out = root / "docs" / "audit" / "deferral-registration-census-2026-12-26.md"
    r = _gen(root, out)
    assert r.returncode == 0, r.stderr
    text = out.read_text(encoding="utf-8")
    assert "| # | 来源文档 | 行号 | 短语 | 文档终态判定 | 建议动作 |" in text
    assert len(_data_rows(text)) == len(scan_terminal_findings(str(root))) == 2
    # AC-5 列值：improvements 行 label 取自 classify_improvement_status；reviews 行固定串
    assert "improvement 终态（已归档）" in text
    assert "reviews 面（历史审查留痕）" in text


def test_idempotent_bytes(tmp_path):
    root = _project(tmp_path / "proj")
    a = root / "a.md"
    b = root / "b.md"
    assert _gen(root, a).returncode == 0
    assert _gen(root, b).returncode == 0
    assert a.read_bytes() == b.read_bytes()


def test_deferred_is_a_terminal_label(tmp_path):
    root = tmp_path / "proj"
    p = root / ".rddf" / "improvements" / "deferred.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('---\n状态: "已推迟"\n---\n\n裸写另案。\n', encoding="utf-8")
    out = root / "docs" / "audit" / "deferral-registration-census-2026-12-26.md"
    assert _gen(root, out).returncode == 0
    text = out.read_text(encoding="utf-8")
    assert "improvement 终态（已推迟）" in text


def test_empty_project_yields_zero_rows(tmp_path):
    root = tmp_path / "empty"
    root.mkdir()
    out = root / "docs" / "audit" / "deferral-registration-census-2026-12-26.md"
    r = _gen(root, out)
    assert r.returncode == 0, r.stderr
    text = out.read_text(encoding="utf-8")
    assert _data_rows(text) == []
    assert "共 **0** 条" in text
    assert "| # | 来源文档 | 行号 | 短语 | 文档终态判定 | 建议动作 |" in text


@pytest.mark.parametrize("rel", [
    ".rddf/reviews/deferral-registration-census-2026-12-26.md",
    ".rddf/improvements/deferral-registration-census-2026-12-26.md",
])
def test_out_in_scan_dirs_is_refused(tmp_path, rel):
    root = tmp_path / "proj"
    root.mkdir()
    bad = root / rel
    r = _gen(root, bad)
    assert r.returncode == 2
    assert not bad.exists()
    assert not (root / ".rddf").exists()


def test_out_scan_dirs_bypass_with_dotdot_and_absolute_refused(tmp_path):
    root = _project(tmp_path / "proj")
    bad_traversal = root / "docs" / ".." / ".rddf" / "reviews" / "census.md"
    r = _gen(root, bad_traversal)
    assert r.returncode == 2
    assert not (root / ".rddf" / "reviews" / "census.md").exists()
    r2 = _gen(root, str(root / ".rddf" / "reviews" / "census2.md"))
    assert r2.returncode == 2


def test_generator_then_doctor_points_at_new_census(tmp_path):
    root = _project(tmp_path / "e2e")
    n_before = len(scan_terminal_findings(str(root)))
    r = _gen(root)
    assert r.returncode == 0, r.stderr
    doc = root / "docs" / "audit" / "deferral-registration-census-2026-12-26.md"
    assert doc.is_file()
    findings = _run_check(str(root))
    warnings = [f for f in findings if f.severity.value == "WARNING"]
    infos = [f for f in findings if f.severity.value == "INFO"]
    assert warnings == []
    assert len(infos) == 1
    assert infos[0].file == "docs/audit/deferral-registration-census-2026-12-26.md"
    assert len(scan_terminal_findings(str(root))) == n_before


def test_generator_from_external_cwd(tmp_path):
    root = _project(tmp_path / "ext")
    cwd = tmp_path / "elsewhere"
    cwd.mkdir()
    r = _gen(root, cwd=cwd)
    assert r.returncode == 0, r.stderr
    assert list((root / "docs" / "audit").glob("deferral-registration-census-*.md"))


def test_rddf_project_root_env_default(tmp_path):
    root = _project(tmp_path / "env")
    env = dict(os.environ, RDDF_PROJECT_ROOT=str(root))
    r = subprocess.run(
        [sys.executable, str(GEN), "--date", "2026-12-26"],
        capture_output=True, text=True, cwd=str(tmp_path), env=env,
    )
    assert r.returncode == 0, r.stderr
    assert (root / "docs" / "audit" / "deferral-registration-census-2026-12-26.md").is_file()


def test_default_out_creates_parent_dir(tmp_path):
    root = _project(tmp_path / "parent")
    assert not (root / "docs").exists()
    r = _gen(root)
    assert r.returncode == 0, r.stderr
    assert (root / "docs" / "audit" / "deferral-registration-census-2026-12-26.md").is_file()
