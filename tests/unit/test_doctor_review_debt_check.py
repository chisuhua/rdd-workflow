"""Unit tests for the doctor `review-debt` checker's scope (2026-11-18).

The repo-wide marker scan used to be 52-for-52 noise in this repository:
every hit was either a test fixture (the detector tests NEED unticketed
markers to be meaningful), the vocabulary's own definition files, or a
document-template placeholder. A diagnostic nobody can act on is worse than
no diagnostic, so the checker excludes those three classes — and this file
pins the exclusions, because silently widening them again (or narrowing the
real signal away) is exactly the failure mode being fixed.

Signal that MUST survive: a bare marker in production code.
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "skills" / "rdd-doctor" / "scripts"))

import checks.review_debt_check as review_debt_check  # noqa: E402
from doctor_render import Severity  # noqa: E402


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_production_marker_is_reported(tmp_path):
    _write(tmp_path, "_lib/feature.py", "def f():\n    # TODO: wire this up\n    pass\n")

    findings = review_debt_check.run(tmp_path)

    assert len(findings) == 1
    assert findings[0].severity == Severity.WARNING
    assert findings[0].category == "review-debt.unticketed-marker"
    assert findings[0].file == "_lib/feature.py"
    assert findings[0].line == 2


def test_ticketed_marker_is_silent(tmp_path):
    _write(tmp_path, "_lib/feature.py", "# TODO(RDDF-123): tracked\n")

    assert review_debt_check.run(tmp_path) == []


def test_test_fixtures_are_not_reported(tmp_path):
    # The detector tests must be able to contain a bare marker.
    _write(tmp_path, "tests/unit/test_detector.py", 'FIXTURE = "// TODO: stuff"\n')
    _write(tmp_path, "tests/integration/test_x.bats", '# TODO marker assertion\n')

    assert review_debt_check.run(tmp_path) == []


def test_vocabulary_files_are_not_reported(tmp_path):
    # Files that define or emit the vocabulary by design.
    for rel in review_debt_check._VOCABULARY_FILES:
        _write(tmp_path, rel, "# TODO: this file owns the vocabulary\n")

    assert review_debt_check.run(tmp_path) == []


def test_placeholder_syntax_is_not_reported(tmp_path):
    # `<TODO>` is document-template placeholder syntax, not leftover work.
    _write(tmp_path, "_lib/gate_rules.py", 'PLACEHOLDERS = [r"<TODO>"]\n')

    assert review_debt_check.run(tmp_path) == []


def test_runtime_state_dirs_are_skipped(tmp_path):
    _write(tmp_path, ".rddf/plans/x.md", "# TODO: plan scratch\n")
    _write(tmp_path, ".rddf/notes.py", "# TODO: scratch\n")

    assert review_debt_check.run(tmp_path) == []


def test_every_vocabulary_entry_carries_a_reason():
    """The allowlist is an accountability ledger — no bare paths."""
    from skills._lib.review_debt_checker import _VOCABULARY_FILES

    for rel, reason in _VOCABULARY_FILES.items():
        assert rel.strip() == rel and rel, f"bad path: {rel!r}"
        assert reason.strip(), f"missing reason for {rel}"


# ---------------------------------------------------------------------------
# Per-repo exemption list: .rddf/review-debt-exemptions.txt
# (add-review-debt-vocabulary-config)
# ---------------------------------------------------------------------------

_EXEMPT_REL = ".rddf/review-debt-exemptions.txt"


def _flagged(findings):
    return {(f.file, f.line) for f in findings}


def test_exemption_list_skips_registered_file_only(tmp_path):
    """AC-1: registered file is silent; an unregistered sibling still reports."""
    _write(tmp_path, "tools/lint_x.py", "# TODO: find markers\n")
    _write(tmp_path, "tools/lint_y.py", "# TODO: also a marker\n")
    _write(tmp_path, _EXEMPT_REL, "tools/lint_x.py\n")

    findings = review_debt_check.run(tmp_path)
    files = {f.file for f in findings}
    assert "tools/lint_x.py" not in files
    assert "tools/lint_y.py" in files
    assert len(findings) == 1


def test_no_exemption_file_is_unchanged(tmp_path):
    """AC-2: without the list the findings are the same as scanning everything."""
    _write(tmp_path, "tools/lint_x.py", "# TODO: find markers\n")
    _write(tmp_path, "tools/lint_y.py", "# FIXME: another\n")
    findings = review_debt_check.run(tmp_path)
    assert len(findings) == 2
    assert {f.file for f in findings} == {"tools/lint_x.py", "tools/lint_y.py"}


def test_stale_exemptions_missing_file_and_clean_file(tmp_path):
    """AC-3: nonexistent file and clean file both yield a cleanup WARNING."""
    _write(tmp_path, "tools/clean.py", "x = 1\n")
    _write(tmp_path, _EXEMPT_REL, "tools/nonexistent.py\ntools/clean.py\n")

    findings = review_debt_check.run(tmp_path)
    stale = [f for f in findings if f.category == "review-debt"]
    assert len(stale) == 2
    for f in stale:
        assert f.severity == Severity.WARNING
        assert f.file == _EXEMPT_REL
        assert "可清理" in f.fix_hint
    snippets = {f.snippet for f in stale}
    assert snippets == {"tools/nonexistent.py", "tools/clean.py"}


def test_inline_comment_is_not_stripped(tmp_path):
    """AC-4: `path  # reason` exempts nothing and lands in stale (whole string)."""
    _write(tmp_path, "tools/lint_x.py", "# TODO: find markers\n")
    _write(tmp_path, _EXEMPT_REL, "tools/lint_x.py  # by design\n")

    findings = review_debt_check.run(tmp_path)
    assert ("tools/lint_x.py", 1) in _flagged(findings)
    stale = [f for f in findings if f.category == "review-debt"]
    assert {f.snippet for f in stale} == {"tools/lint_x.py  # by design"}


def test_invalid_entries_fail_closed(tmp_path):
    """AC-5: abs path / traversal / Windows separator do not exempt anything."""
    _write(tmp_path, "tools/win.py", "# TODO: marker\n")
    _write(tmp_path, _EXEMPT_REL, "/abs/tools/win.py\n../escape.py\ntools\\win.py\n")

    findings = review_debt_check.run(tmp_path)
    assert ("tools/win.py", 1) in _flagged(findings)
    stale = [f for f in findings if f.category == "review-debt"]
    assert len(stale) == 3


# ---------------------------------------------------------------------------
# vendor top-level dirs are skipped by default (fix-doctor-review-debt-vendor-skip)
# ---------------------------------------------------------------------------

def test_vendor_top_level_dirs_are_skipped(tmp_path):
    """AC-1 / AC-4①: vendor top-level dirs (third_party/vendor/external) are not scanned."""
    for d in ("third_party", "vendor", "external"):
        _write(tmp_path, f"{d}/x/a.py", "# TODO: vendored marker\n")
    _write(tmp_path, "src/a.py", "# TODO: product marker\n")

    findings = review_debt_check.run(tmp_path)
    files = {f.file for f in findings}
    assert files == {"src/a.py"}, files


def test_vendor_skip_only_applies_to_top_level(tmp_path):
    """AC-2: nested src/third_party/a.py is still scanned (rel.parts[0] only)."""
    _write(tmp_path, "src/third_party/a.py", "# TODO: nested marker\n")
    findings = review_debt_check.run(tmp_path)
    assert {f.file for f in findings} == {"src/third_party/a.py"}


def test_configured_vendor_dirs_extend_builtin_skip(tmp_path):
    """project.yaml doctor.review_debt.vendor_dirs adds project-specific vendor dirs."""
    _write(tmp_path, "deps_fork/x.py", "# TODO: vendored\n")
    _write(tmp_path, ".rddf/project.yaml", "doctor:\n  review_debt:\n    vendor_dirs:\n      - deps_fork\n")
    assert review_debt_check.run(tmp_path) == []


def test_builtin_vendor_skip_beats_allowlist(tmp_path):
    """AC-5: built-in skip > allowlist (allowlist cannot bring vendor back)."""
    _write(tmp_path, "third_party/x/a.py", "# TODO: vendored\n")
    _write(tmp_path, ".rddf/review-debt-exemptions.txt", "third_party/x/a.py\n")
    _write(tmp_path, ".rddf/project.yaml", "doctor:\n  review_debt:\n    vendor_dirs:\n      - third_party\n")
    findings = review_debt_check.run(tmp_path)
    # not reported as debt (built-in skip wins); the allowlist entry is stale
    assert not any(f.category == "review-debt.unticketed-marker" for f in findings)
    stale = [f for f in findings if f.category == "review-debt"]
    assert {f.snippet for f in stale} == {"third_party/x/a.py"}
