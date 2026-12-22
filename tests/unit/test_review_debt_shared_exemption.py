"""share-review-debt-exemption-policy — shared judgement + attribution (ADR-0014 decision 6).

The P2.5 gate (`_lib/review_debt_checker.py`) and rdd-doctor's review-debt
checker must share ONE predicate for "what counts as leftover debt". The scan
surfaces deliberately differ (language set / skip dirs / vendor_dirs / scan
root / report shape) and that difference is documented, not flattened.
"""
from __future__ import annotations

import inspect
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "skills" / "rdd-doctor" / "scripts"))

import checks.review_debt_check as doctor_rd  # noqa: E402
from doctor_render import Severity  # noqa: E402


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _verdict(root: Path, change: str = "chg"):
    from skills._lib.review_debt_checker import check_review_debt_recorded

    return check_review_debt_recorded(
        str(root), change, datetime.now(timezone.utc)
    )


# ── AC-1/2: attribution (counts + sources) ────────────────────────────────


def test_classify_marker_covers_all_sources() -> None:
    from skills._lib.review_debt_checker import classify_marker

    ex = {"tools/exempt.py"}
    assert classify_marker("# TODO(RDDF-1): tracked", "_lib/x.py", ex) == "exempt:ticket"
    assert classify_marker('X = "<TODO>"', "_lib/x.py", ex) == "exempt:placeholder"
    assert classify_marker("# TODO: fixture", "tests/x.py", ex) == "exempt:path-prefix"
    assert classify_marker(
        "# TODO: vocab", "skills/rdd-doctor/scripts/checks/review_debt_check.py", ex
    ) == "exempt:vocabulary"
    assert classify_marker("# TODO: exempt", "tools/exempt.py", ex) == "exempt:repo-exemptions-file"
    assert classify_marker("# TODO: real", "_lib/real.py", ex) == "debt"


def test_gate_reports_exempted_count_and_sources(tmp_path: Path) -> None:
    _write(tmp_path, "tests/unit/test_x.py", "# TODO: fixture\n")
    _write(
        tmp_path,
        "skills/rdd-doctor/scripts/checks/review_debt_check.py",
        "# TODO: vocabulary\n",
    )
    _write(tmp_path, "_lib/placeholder.py", 'X = "<TODO>"\n')
    _write(tmp_path, "_lib/mod.py", "# TODO(RDDF-1): tracked\n")
    _write(tmp_path, "tools/exempt.py", "# TODO: exempt\n")
    _write(tmp_path, ".rddf/review-debt-exemptions.txt", "tools/exempt.py\n")
    _write(tmp_path, "_lib/real.py", "# TODO: real leftover\n")

    v = _verdict(tmp_path)
    assert v.found_count == 1
    assert [(p,) for p, _ in v.new_todos] == [("_lib/real.py",)]
    assert v.exempted_count == 5
    assert set(v.exemption_sources) == {
        "path-prefix",
        "vocabulary",
        "placeholder",
        "ticket",
        "repo-exemptions-file",
    }


# ── AC-4: fail-closed + forbidden repo exemption entries ─────────────────


def test_invalid_and_forbidden_repo_exemptions_do_not_exempt(tmp_path: Path) -> None:
    _write(tmp_path, "tools/win.py", "# TODO: marker\n")
    _write(tmp_path, "_lib/forbidden.py", "# TODO: marker\n")
    _write(
        tmp_path,
        ".rddf/review-debt-exemptions.txt",
        "/abs/x.py\n../escape.py\ntools\\win.py\n_lib/forbidden.py\n",
    )

    v = _verdict(tmp_path)
    assert {p for p, _ in v.new_todos} == {"tools/win.py", "_lib/forbidden.py"}
    findings = doctor_rd.run(tmp_path)
    flagged = {f.file for f in findings if f.category == "review-debt.unticketed-marker"}
    assert flagged == {"tools/win.py", "_lib/forbidden.py"}
    forbidden = [f for f in findings if "不得指向检查机械自身" in f.fix_hint]
    assert any(f.snippet == "_lib/forbidden.py" for f in forbidden)


def test_repo_exemption_file_forbidden_prefixes_are_blocked() -> None:
    from skills._lib.review_debt_checker import is_allowed_repo_exemption

    assert not is_allowed_repo_exemption("_lib/x.py")
    assert not is_allowed_repo_exemption("skills/rdd-builder/scripts/phase2_5_review.sh")
    assert not is_allowed_repo_exemption("skills/rdd-doctor/scripts/checks/review_debt_check.py")
    assert is_allowed_repo_exemption("tools/lint_x.py")


def test_real_repo_exemption_list_respects_forbidden_prefixes() -> None:
    from skills._lib.review_debt_checker import (
        _load_exemptions,
        is_allowed_repo_exemption,
    )

    for entry in _load_exemptions(REPO_ROOT):
        assert is_allowed_repo_exemption(entry), f"forbidden repo exemption: {entry}"


# ── AC-7: empty / missing exemption file is equivalent ───────────────────


def test_missing_and_comment_only_exemption_file_are_equivalent(tmp_path: Path) -> None:
    _write(tmp_path, "tests/x.py", "# TODO: fixture\n")
    _write(tmp_path, "skills/rdd-doctor/scripts/checks/review_debt_check.py", "# TODO: vocab\n")

    without = doctor_rd.run(tmp_path)
    v_without = _verdict(tmp_path)

    _write(tmp_path, ".rddf/review-debt-exemptions.txt", "# only comments\n\n")
    with_file = doctor_rd.run(tmp_path)
    v_with_file = _verdict(tmp_path)

    assert without == with_file
    assert v_without.found_count == v_with_file.found_count == 0
    assert v_without.exempted_count == v_with_file.exempted_count == 2
    assert not any(f.category == "review-debt" for f in with_file)


# ── AC-8: single source of the predicate ─────────────────────────────────


def test_doctor_does_not_define_shared_predicate() -> None:
    src = inspect.getsource(doctor_rd)
    assert "def _load_exemptions" not in src
    assert "def _is_valid_exemption" not in src
    assert not re.search(r"^_VOCABULARY_FILES\s*=", src, re.M)

    from skills._lib import review_debt_checker as shared

    shared_src = inspect.getsource(shared)
    assert "def _load_exemptions" in shared_src
    assert "def _is_valid_exemption" in shared_src
    assert re.search(r"^_VOCABULARY_FILES(?:\s*:\s*[^=]+)?\s*=", shared_src, re.M)


# ── AC-5: parity in restricted domain; documented difference for .go ─────


def test_doctor_and_gate_agree_in_restricted_domain(tmp_path: Path) -> None:
    _write(tmp_path, "_lib/feature.py", "# TODO: real leftover\n")
    _write(tmp_path, "_lib/ticketed.py", "# TODO(RDDF-1): tracked\n")

    v = _verdict(tmp_path)
    findings = doctor_rd.run(tmp_path)
    doc_real = {f.file for f in findings if f.category == "review-debt.unticketed-marker"}
    assert v.found_count == 1
    assert doc_real == {"_lib/feature.py"}


def test_go_marker_is_gate_only_documented_difference(tmp_path: Path) -> None:
    _write(tmp_path, "src/main.go", "// TODO: gate-only marker\n")

    v = _verdict(tmp_path)
    findings = doctor_rd.run(tmp_path)
    assert v.found_count == 1, "gate scans 18 language extensions (ADR-0027)"
    assert findings == [], "doctor scans only .py/.sh/.bats (documented difference)"


def test_allowed_difference_table_is_documented() -> None:
    doc = (REPO_ROOT / "docs" / "architecture" / "improvement-check-mechanisms.md").read_text(
        encoding="utf-8"
    )
    for dimension in ("扫描语言集合", "skip 目录集合", "vendor_dirs", "stale-exemption", "扫描根"):
        assert dimension in doc, f"allowed-difference table missing dimension: {dimension}"


# ── AC-10/11: stale vocabulary sweep + graded authorization ──────────────


def test_stale_vocabulary_entry_is_reported_by_both(tmp_path: Path) -> None:
    # A vocabulary entry whose file exists but holds no marker wording.
    _write(tmp_path, "_lib/hook_whitelist.py", "x = 1\n")

    v = _verdict(tmp_path)
    assert "_lib/hook_whitelist.py" in v.stale_vocabulary

    findings = doctor_rd.run(tmp_path)
    stale = [f for f in findings if "词表条目已不含 TODO 字样" in f.fix_hint]
    assert [f.snippet for f in stale] == ["_lib/hook_whitelist.py"]
    assert all(f.severity == Severity.WARNING for f in stale)


def test_real_repo_has_no_stale_vocabulary_entries() -> None:
    from skills._lib.review_debt_checker import stale_vocabulary_entries

    assert stale_vocabulary_entries(REPO_ROOT) == []


def test_vocabulary_may_point_at_production_source_with_reason() -> None:
    from skills._lib.review_debt_checker import _VOCABULARY_FILES

    production_entries = [rel for rel in _VOCABULARY_FILES if rel.startswith("_lib/")]
    assert production_entries, "code-level vocabulary legally points at production source"
    for rel in production_entries:
        assert _VOCABULARY_FILES[rel].strip(), f"missing reason for {rel}"


def test_phase2_5_stderr_prints_exemption_distribution() -> None:
    src = (REPO_ROOT / "skills" / "rdd-builder" / "scripts" / "phase2_5_review.sh").read_text(
        encoding="utf-8"
    )
    assert "exempted=" in src
    assert "sources=" in src
