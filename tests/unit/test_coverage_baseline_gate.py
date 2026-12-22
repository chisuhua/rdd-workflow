"""Unit tests for tests/scripts/check_coverage_baseline.py (per-file ratchet)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tests" / "scripts"))

import check_coverage_baseline as ccb  # noqa: E402


def _setup(tmp_path: Path, files: dict[str, float], ledger: list[str]):
    for rel in files:
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x = 1\n")
    coverage = tmp_path / "coverage.json"
    coverage.write_text(json.dumps({
        "files": {rel: {"summary": {"percent_covered": pct}} for rel, pct in files.items()}
    }))
    ledger_path = tmp_path / "KNOWN_COVERAGE.txt"
    ledger_path.write_text("# header\n" + "\n".join(ledger) + "\n")
    return coverage, ledger_path


def test_passes_when_measured_meets_floor(tmp_path: Path) -> None:
    cov, led = _setup(tmp_path, {"_lib/a.py": 55.6, "skills/b.py": 80.0},
                      ["_lib/a.py\t55.6", "skills/b.py\t80.0"])
    ok, messages = ccb.check(cov, led, tmp_path)
    assert ok, messages


def test_below_floor_fails(tmp_path: Path) -> None:
    cov, led = _setup(tmp_path, {"_lib/a.py": 55.59}, ["_lib/a.py\t55.6"])
    ok, messages = ccb.check(cov, led, tmp_path)
    assert not ok
    assert any("below floor" in m and "_lib/a.py" in m for m in messages)


def test_floor_rounds_to_0_1_point(tmp_path: Path) -> None:
    # 55.69 floors to 55.6 ⇒ meets 55.6; 55.79 floors to 55.7 ⇒ also meets.
    cov, led = _setup(tmp_path, {"_lib/a.py": 55.69}, ["_lib/a.py\t55.6"])
    ok, messages = ccb.check(cov, led, tmp_path)
    assert ok, messages


def test_orphan_ledger_row_fails(tmp_path: Path) -> None:
    cov, led = _setup(tmp_path, {"_lib/a.py": 90.0},
                      ["_lib/a.py\t50.0", "_lib/gone.py\t10.0"])
    ok, messages = ccb.check(cov, led, tmp_path)
    assert not ok
    assert any("orphan ledger row" in m and "_lib/gone.py" in m for m in messages)


def test_unlisted_coverage_file_fails(tmp_path: Path) -> None:
    cov, led = _setup(tmp_path, {"_lib/a.py": 90.0, "_lib/new.py": 100.0},
                      ["_lib/a.py\t50.0"])
    ok, messages = ccb.check(cov, led, tmp_path)
    assert not ok
    assert any("unlisted file" in m and "_lib/new.py" in m for m in messages)


def test_duplicate_physical_file_key_fails(tmp_path: Path) -> None:
    cov, led = _setup(tmp_path, {"_lib/a.py": 90.0}, ["_lib/a.py\t50.0"])
    payload = json.loads(cov.read_text())
    payload["files"][str(tmp_path / "_lib/a.py")] = {"summary": {"percent_covered": 90.0}}
    cov.write_text(json.dumps(payload))
    ok, messages = ccb.check(cov, led, tmp_path)
    assert not ok
    assert any("duplicate physical file" in m for m in messages)


def test_missing_coverage_report_fails(tmp_path: Path) -> None:
    ok, messages = ccb.check(tmp_path / "nope.json", tmp_path / "ledger", tmp_path)
    assert not ok
    assert any("coverage report missing" in m for m in messages)


def test_single_step_prints_skip_notice(tmp_path: Path, capsys) -> None:
    rc = ccb.main(["--single-step"])
    out = capsys.readouterr()
    assert rc == 0
    assert "skipped in single-step mode" in out.err


def test_test_sh_has_bypass_audit_and_single_step_notice() -> None:
    text = (REPO_ROOT / "test.sh").read_text(encoding="utf-8")
    assert "audit_bypass_log \"SKIP_COVERAGE\"" in text
    assert "SKIP_COVERAGE=1 requires SKIP_COVERAGE_REASON" in text
    assert "skipped in single-step mode" in text
    assert "check_coverage_baseline.py" in text


def test_workflow_has_coverage_gate_and_bypass_counter_step() -> None:
    wf = (REPO_ROOT / ".github" / "workflows" / "test.yml").read_text(encoding="utf-8")
    assert "Coverage baseline gate (per-file ratchet)" in wf
    assert "Coverage-gate bypass must not be set in CI" in wf
    assert "SKIP_COVERAGE" in wf
    assert "--cov=_lib --cov=skills --cov-append" in wf
