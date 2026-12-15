"""Unit tests for the doctor `layout` checker.

The checker must never let a missing manifest surface as a CRITICAL finding:
doctor_main.py's aggregator turns any checker exception into a CRITICAL, and
this category's contract is "never CRITICAL" (so `rddf doctor` cannot exit 2
because of layout drift in a third-party project).
"""
import importlib
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "skills" / "rdd-doctor" / "scripts"))

import checks.layout_check as layout_check  # noqa: E402
from doctor_render import Severity  # noqa: E402


def test_missing_manifest_degrades_to_warning(tmp_path, monkeypatch):
    """When the manifest cannot be imported, report WARNING — never CRITICAL."""
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "_lib.core.rddf_layout":
            raise ImportError("no _lib in this deployment")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    monkeypatch.delitem(sys.modules, "_lib.core.rddf_layout", raising=False)

    # The manifest is imported at module level, so the module has to be
    # reloaded for the import failure to happen.
    reloaded = importlib.reload(layout_check)
    try:
        findings = reloaded.run(project_root=tmp_path)
        assert findings, "manifest 不可用时必须给出 finding，而不是静默"
        for f in findings:
            assert f.severity is not Severity.CRITICAL
            assert f.category == "layout.unavailable"
    finally:
        monkeypatch.undo()
        importlib.reload(layout_check)


def test_missing_rddf_dir_yields_no_findings(tmp_path):
    """A project without .rddf/ has nothing to diagnose."""
    assert layout_check.run(project_root=tmp_path) == []


def test_manifest_is_available_in_this_checkout():
    """Guard against the degradation path silently swallowing a broken import."""
    assert layout_check._MANIFEST_ERROR is None
    assert layout_check.RDFF_LAYOUT


# ---------------------------------------------------------------------------
# layout.class-mismatch existence gate (fix-layout-class-mismatch-missing-entry)
# ---------------------------------------------------------------------------

import subprocess as _subprocess


def _layout_fixture(tmp_path, dirs=(), ignored=()):
    (tmp_path / ".rddf").mkdir(parents=True)
    for d in dirs:
        (tmp_path / ".rddf" / d).mkdir(parents=True, exist_ok=True)
    (tmp_path / ".gitignore").write_text(
        "".join(f"{x}\n" for x in ignored) or "# empty\n", encoding="utf-8"
    )
    _subprocess.run(["git", "init", "-q", "."], cwd=tmp_path, check=True)
    return tmp_path


def _categories(findings):
    return {f.category for f in findings}


def test_class_mismatch_skips_absent_entries(tmp_path):
    """AC-1: entries absent from this project must not be class-checked."""
    _layout_fixture(tmp_path)
    findings = layout_check.run(project_root=tmp_path)
    assert "layout.class-mismatch" not in _categories(findings), [
        f.snippet for f in findings if f.category == "layout.class-mismatch"
    ]


def test_class_mismatch_still_reports_present_violation(tmp_path):
    """AC-2: a present runtime-only entry that is not ignored is still reported."""
    _layout_fixture(tmp_path, dirs=("state",))
    findings = layout_check.run(project_root=tmp_path)
    mismatches = [f for f in findings if f.category == "layout.class-mismatch"]
    assert len(mismatches) == 1
    assert "state" in mismatches[0].snippet


def test_missing_state_is_single_finding_not_class_mismatch(tmp_path):
    """AC-4: absent state ⇒ only layout.missing-required (no class-mismatch)."""
    _layout_fixture(tmp_path)
    findings = layout_check.run(project_root=tmp_path)
    assert _categories(findings) == {"layout.missing-required"}


def test_this_repo_has_no_class_mismatch():
    """AC-3: rdd-workflow itself emits no layout.class-mismatch."""
    findings = layout_check.run(project_root=PROJECT_ROOT)
    assert "layout.class-mismatch" not in _categories(findings)


# ---------------------------------------------------------------------------
# add-layout-user-check-handoff-dirs: checks/handoffs registered as user dirs
# ---------------------------------------------------------------------------

def test_checks_and_handoffs_not_unregistered(tmp_path):
    """AC-1: .rddf/checks + .rddf/handoffs produce zero layout.unregistered."""
    _layout_fixture(tmp_path, dirs=("checks", "handoffs"))
    findings = layout_check.run(project_root=tmp_path)
    unregistered = [
        f for f in findings if f.category == "layout.unregistered"
    ]
    assert unregistered == [], unregistered


def test_checks_dir_is_treated_as_committed_not_ignored(tmp_path):
    """AC-2 (temp repo, machine-checked): `.rddf/checks` is NOT gitignored."""
    _layout_fixture(tmp_path, dirs=("checks",))
    probe = _subprocess.run(
        ["git", "check-ignore", "-q", "--no-index", ".rddf/checks/.probe"],
        cwd=tmp_path,
    )
    assert probe.returncode == 1, "checks must not be ignored (committed class)"
    findings = layout_check.run(project_root=tmp_path)
    assert not any(
        f.category == "layout.class-mismatch" and "checks" in f.snippet
        for f in findings
    )


def test_other_unregistered_top_level_dir_still_reports_info(tmp_path):
    """AC-4: a genuinely unregistered top-level dir still yields INFO."""
    _layout_fixture(tmp_path, dirs=("my-custom-notes",))
    findings = layout_check.run(project_root=tmp_path)
    assert any(
        f.category == "layout.unregistered" and "my-custom-notes" in f.snippet
        for f in findings
    )
