"""rdd-doctor category `deferral-registration`: AC-1/AC-2/AC-6 at check level."""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _run(project_root: str):
    checks_dir = PROJECT_ROOT / "skills" / "rdd-doctor" / "scripts"
    for extra in (str(checks_dir), str(PROJECT_ROOT)):
        if extra not in sys.path:
            sys.path.insert(0, extra)
    from checks.deferral_registration_check import run
    return run(project_root)


def _project(tmp_path, files, exemptions=None):
    for rel, body in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    if exemptions is not None:
        exc = tmp_path / ".rddf" / "deferral-exemptions.txt"
        exc.parent.mkdir(parents=True, exist_ok=True)
        exc.write_text("".join(f"{e}\n" for e in exemptions), encoding="utf-8")
    return tmp_path


ACTIVE = "---\n状态: \"待审查\"\n---\n\n# x\n"
TERMINAL = "---\n状态: \"已完成并归档\"\n---\n\n裸写另案。\n"


def test_active_bare_deferral_is_a_warning(tmp_path):
    root = _project(tmp_path, {".rddf/improvements/fix-a.md": ACTIVE + "裸写另案。\n"})
    findings = [f for f in _run(str(root)) if f.severity.value == "WARNING"]
    assert len(findings) == 1
    assert findings[0].category == "deferral-registration"


def test_terminal_deferrals_become_one_info_summary(tmp_path):
    root = _project(tmp_path, {
        ".rddf/improvements/done.md": TERMINAL,
        ".rddf/reviews/r.md": "残留另案。\n",
        ".rddf/improvements/fix-a.md": ACTIVE,
    })
    findings = _run(str(root))
    warnings = [f for f in findings if f.severity.value == "WARNING"]
    infos = [f for f in findings if f.severity.value == "INFO"]
    assert warnings == []
    assert len(infos) == 1
    assert "count=2" in infos[0].snippet
    # AC-1：无项目内清单时不得引用字面路径（更不得指向工具仓）
    assert infos[0].file == "docs/audit"
    assert "docs/audit/deferral-registration-census-" not in infos[0].fix_hint
    assert "gen_deferral_census.py" in infos[0].fix_hint
    assert "--project-root ." in infos[0].fix_hint


def test_no_census_doc_does_not_fake_literal_path(tmp_path):
    root = _project(tmp_path, {".rddf/improvements/done.md": TERMINAL})
    f = next(f for f in _run(str(root)) if f.severity.value == "INFO")
    assert f.file == "docs/audit"
    assert not f.file.startswith("/") and ".." not in f.file
    assert "docs/audit/deferral-registration-census-" not in f.fix_hint
    assert "gen_deferral_census.py" in f.fix_hint
    assert "--project-root ." in f.fix_hint


def test_project_local_census_is_used(tmp_path):
    root = _project(tmp_path, {".rddf/improvements/done.md": TERMINAL})
    doc = root / "docs" / "audit" / "deferral-registration-census-2026-12-24.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text("# x\n", encoding="utf-8")
    f = next(f for f in _run(str(root)) if f.severity.value == "INFO")
    assert f.file == "docs/audit/deferral-registration-census-2026-12-24.md"
    assert f.file in f.fix_hint
    assert "gen_deferral_census.py" in f.fix_hint


def test_latest_strict_date_wins_and_loose_names_ignored(tmp_path):
    root = _project(tmp_path, {".rddf/improvements/done.md": TERMINAL})
    d = root / "docs" / "audit"
    d.mkdir(parents=True, exist_ok=True)
    for name in (
        "deferral-registration-census-2026-11-01.md",
        "deferral-registration-census-2026-12-24.md",
        "deferral-registration-census-2026-12-24-full.md",
        "deferral-registration-census-batch2.md",
        "deferral-registration-census.md",
        "deferral-registration-census-2026-1-5.md",
    ):
        (d / name).write_text("# x\n", encoding="utf-8")
    f = next(f for f in _run(str(root)) if f.severity.value == "INFO")
    assert f.file == "docs/audit/deferral-registration-census-2026-12-24.md"


def test_invalid_date_name_is_ignored(tmp_path):
    root = _project(tmp_path, {".rddf/improvements/done.md": TERMINAL})
    d = root / "docs" / "audit"
    d.mkdir(parents=True, exist_ok=True)
    (d / "deferral-registration-census-2026-13-99.md").write_text("# x\n", encoding="utf-8")
    f = next(f for f in _run(str(root)) if f.severity.value == "INFO")
    assert f.file == "docs/audit"


def test_docs_audit_is_a_file_is_tolerated(tmp_path):
    root = _project(tmp_path, {".rddf/improvements/done.md": TERMINAL})
    (root / "docs").mkdir()
    (root / "docs" / "audit").write_text("not a dir", encoding="utf-8")
    infos = [f for f in _run(str(root)) if f.severity.value == "INFO"]
    assert len(infos) == 1
    assert infos[0].file == "docs/audit"
    assert infos[0].category == "deferral-registration"


def test_run_is_read_only(tmp_path):
    root = _project(tmp_path, {".rddf/improvements/done.md": TERMINAL})
    before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    _run(str(root))
    after = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert before == after


def test_no_info_when_there_are_no_terminal_deferrals(tmp_path):
    root = _project(tmp_path, {".rddf/improvements/fix-a.md": ACTIVE})
    assert _run(str(root)) == []


def test_repo_has_zero_deferral_registration_warnings():
    findings = _run(str(PROJECT_ROOT))
    warnings = [f for f in findings
                if f.category == "deferral-registration" and f.severity.value == "WARNING"]
    assert warnings == [], warnings[:5]


def test_census_doc_exists_and_is_complete():
    doc = PROJECT_ROOT / "docs/audit/deferral-registration-census-2026-12-24.md"
    assert doc.is_file()
    text = doc.read_text(encoding="utf-8")
    for header in ("来源文档", "行号", "短语", "文档终态判定", "建议动作"):
        assert header in text, header
    # census doc itself is outside SCAN_DIRS ⇒ 0 findings
    from _lib.deferral_registration import scan_project, scan_terminal_findings

    assert scan_project(str(PROJECT_ROOT)) == []
    n_terminal = len(scan_terminal_findings(str(PROJECT_ROOT)))
    rows = [ln for ln in text.splitlines() if ln.startswith("| ") and "`.rddf/" in ln]
    assert len(rows) == n_terminal, (len(rows), n_terminal)
