"""debt-record-path-corpus-collision — execution evidence vs proposal namespace.

ADR-0014 decision 6 (chosen b1): debt receipts live at
``.rddf/reviews/debt/<change>.md``; proposal consumers scan only
``.rddf/improvements/`` so a new receipt must not change any of their results.
The deferral scanner is the opposite: it MUST still scan `.rddf/reviews/debt/`.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
IMPROVEMENTS = REPO_ROOT / ".rddf" / "improvements"
SNAPSHOT = REPO_ROOT / "tests" / "fixtures" / "proposals_corpus_snapshot.json"


def _write_improvement(root: Path, name: str, body: str = None) -> Path:
    imp = root / ".rddf" / "improvements"
    imp.mkdir(parents=True, exist_ok=True)
    path = imp / f"{name}.md"
    if body is None:
        body = f"---\nname: {name}\nstatus: 待审查\npriority: P2\n---\n# {name}\n"
    path.write_text(body, encoding="utf-8")
    return path


def _write_debt_receipt(root: Path, change: str, body: str = "# debt receipt\n") -> Path:
    debt_dir = root / ".rddf" / "reviews" / "debt"
    debt_dir.mkdir(parents=True, exist_ok=True)
    path = debt_dir / f"{change}.md"
    path.write_text(body, encoding="utf-8")
    return path


# ── AC-1: chosen + 3-candidate single source ──────────────────────────────


def test_chosen_b1_is_machine_readable() -> None:
    text = (IMPROVEMENTS / "debt-record-path-corpus-collision.md").read_text(encoding="utf-8")
    assert re.search(r"^chosen: b1$", text, re.MULTILINE), "decision line missing"


def test_debt_candidates_has_new_plus_two_legacy_paths(tmp_path: Path) -> None:
    from skills._lib.review_debt_checker import debt_candidates

    rels = [str(p.relative_to(tmp_path)) for p in debt_candidates(tmp_path, "chg")]
    assert rels == [
        ".rddf/reviews/debt/chg.md",
        ".rddf/improvements/cleanup-chg-debt.md",
        ".rddf/improvements/chg-debt.md",
    ]


# ── AC-3/5: proposal consumers are untouched by a new debt receipt ────────


def test_corpus_tracked_improvements_ignores_new_debt_receipt(tmp_path: Path) -> None:
    refresh_path = REPO_ROOT / "tests" / "fixtures" / "refresh_proposals_corpus_snapshot.py"
    spec = importlib.util.spec_from_file_location("corpus_refresh_sep", refresh_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    subprocess.run(["git", "init", "-q", "."], cwd=tmp_path, check=True)
    _write_improvement(tmp_path, "prop-a")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)

    mod.ROOT = tmp_path
    mod.IMPROVEMENTS_DIR = tmp_path / ".rddf" / "improvements"

    before = [p.stem for p in mod.tracked_improvements()]
    _write_debt_receipt(tmp_path, "some-change")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    after = [p.stem for p in mod.tracked_improvements()]

    assert before == ["prop-a"]
    assert after == before, "a debt receipt must not enter the proposal corpus"


def test_recommender_unchanged_by_new_debt_receipt(tmp_path: Path) -> None:
    from skills._lib.recommender import scan_state

    (tmp_path / "roadmap.md").write_text("# Roadmap\n", encoding="utf-8")
    (tmp_path / "openspec" / "changes").mkdir(parents=True)
    _write_improvement(tmp_path, "prop-a")

    before = scan_state(str(tmp_path))
    _write_debt_receipt(tmp_path, "some-change")
    after = scan_state(str(tmp_path))
    assert after == before, f"recommender changed: {before!r} != {after!r}"


def test_state_reader_and_dashboard_pending_ignore_new_debt_receipt(tmp_path: Path) -> None:
    from skills._lib.dashboard import collect_pending
    from skills._lib.state_reader import read_improvement_entries

    _write_improvement(tmp_path, "prop-a")

    entries_before = [e["name"] for e in read_improvement_entries(str(tmp_path))]
    pending_before = [s.name for s in collect_pending(str(tmp_path)).suggestions]

    _write_debt_receipt(tmp_path, "some-change")

    entries_after = [e["name"] for e in read_improvement_entries(str(tmp_path))]
    pending_after = [s.name for s in collect_pending(str(tmp_path)).suggestions]

    assert entries_after == entries_before == ["prop-a"]
    assert pending_after == pending_before


def test_state_sh_counts_ignore_new_debt_receipt(tmp_path: Path) -> None:
    _write_improvement(tmp_path, "prop-a")
    state_sh = REPO_ROOT / "_lib" / "state.sh"

    def run_count() -> str:
        proc = subprocess.run(
            ["bash", "-c", f'source "{state_sh}"; count_pending_suggestions "{tmp_path}"'],
            capture_output=True, text=True, check=True,
        )
        return proc.stdout.strip()

    before = run_count()
    _write_debt_receipt(tmp_path, "some-change")
    after = run_count()
    assert after == before == "1"


def test_doctor_improvement_checks_ignore_new_debt_receipt(tmp_path: Path) -> None:
    sys.path.insert(0, str(REPO_ROOT / "skills" / "rdd-doctor" / "scripts"))
    import checks.improvement_delta_carrier_check as dc_check  # noqa: E402
    import checks.improvement_frontmatter_check as fm_check  # noqa: E402

    _write_improvement(
        tmp_path,
        "prop-a",
        "---\nname: prop-a\n**delta**: none\n---\n# prop-a\n**delta**: none\n",
    )
    before_fm = [f.file for f in fm_check.run(project_root=tmp_path)]
    before_dc = [f.file for f in dc_check.run(project_root=tmp_path)]

    # A receipt has no improvement frontmatter — that was exactly the old noise.
    _write_debt_receipt(tmp_path, "some-change", "# debt receipt (no frontmatter)\n")

    after_fm = [f.file for f in fm_check.run(project_root=tmp_path)]
    after_dc = [f.file for f in dc_check.run(project_root=tmp_path)]
    assert after_fm == before_fm
    assert after_dc == before_dc


def test_migrate_improvement_frontmatter_does_not_touch_debt_receipt(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from _lib.cli import migrate_improvement_frontmatter as mig

    _write_improvement(tmp_path, "prop-a", "# prop-a\n\n**优先级**: P2\n")
    receipt = _write_debt_receipt(tmp_path, "some-change", "# receipt, no frontmatter\n")
    before = receipt.read_text(encoding="utf-8")

    rc = mig.main(["--project-root", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Migration complete: 1 files" in out
    assert receipt.read_text(encoding="utf-8") == before


# ── AC-4: deferral scanner keeps scanning the debt dir ────────────────────


def test_deferral_scan_still_sees_debt_receipt_and_reports(tmp_path: Path) -> None:
    from _lib.deferral_registration import iter_scan_targets, scan_project

    receipt = _write_debt_receipt(tmp_path, "chg", "这里有个裸的另案待定\n")
    targets = {p.resolve() for p in iter_scan_targets(tmp_path)}
    assert receipt.resolve() in targets, "reviews/debt must stay in the deferral scan surface"

    findings = scan_project(tmp_path)
    assert any(Path(f.path) == Path(".rddf/reviews/debt/chg.md") for f in findings)


# ── AC-6: real proposals still counted (no cleanup-* / *-debt over-filter) ─


def test_real_cleanup_proposals_and_debt_type_improvements_still_counted() -> None:
    data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    seen = set(data["items"])
    for name in ("cleanup-guide-star-residue", "cleanup-rddf-session-residue"):
        assert name in seen, f"{name} must still be counted as a proposal"

    from skills._lib.state_reader import read_improvement_entries

    entries = {e["name"] for e in read_improvement_entries(str(REPO_ROOT))}
    debt_typed = [
        p.stem for p in IMPROVEMENTS.glob("*.md")
        if re.search(r"(?:\*\*)?类型(?:\*\*)?\s*[:：]\s*(debt|tech-debt)", p.read_text(encoding="utf-8"))
    ]
    assert debt_typed, "fixture baseline lost: expected some debt-typed improvements"
    for name in debt_typed:
        assert name in seen, f"debt-typed improvement {name} must still be in corpus"
        assert name in entries, f"debt-typed improvement {name} must still be readable as proposition"
