"""Doctor category ``improvement-generator-input`` — advisory missing-input face (AC-6 / AC-7)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "rdd-doctor" / "scripts"
for p in (str(ROOT), str(SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from doctor_render import Severity  # noqa: E402

from checks.improvement_generator_input_check import run  # noqa: E402

COMPLETE = """# ok

## Why

why.

## 范围

- 改 A

## 关键场景

- GIVEN x WHEN y THEN z

## 技术约束

- MUST x

## Acceptance

- [ ] a
- [ ] b
- [ ] c
"""

MISSING_SCENARIO = COMPLETE.replace("## 关键场景\n\n- GIVEN x WHEN y THEN z\n\n", "")


def _write(root: Path, name: str, content: str) -> None:
    d = root / ".rddf" / "improvements"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.md").write_text(content, encoding="utf-8")


def test_reports_missing_generator_input_fixture(tmp_path: Path) -> None:
    """Synthetic fixture MUST be reported (not self-proving)."""
    _write(tmp_path, "no-scenarios", MISSING_SCENARIO)
    _write(tmp_path, "ok-one", COMPLETE)

    findings = run(tmp_path)
    warn = [f for f in findings if f.severity == Severity.WARNING]
    assert len(warn) == 1, warn
    assert warn[0].category == "improvement-generator-input"
    assert "scenarios" in warn[0].snippet
    assert warn[0].file.endswith("no-scenarios.md")

    info = [f for f in findings if f.severity == Severity.INFO]
    assert len(info) == 1, info
    assert "确认时点" in info[0].snippet
    assert "scenarios=1" in info[0].snippet
    assert "no-scenarios" in info[0].snippet


def test_one_finding_per_improvement_even_with_multiple_missing(tmp_path: Path) -> None:
    _write(tmp_path, "bare", "# bare\n")
    warn = [f for f in run(tmp_path) if f.severity == Severity.WARNING]
    assert len(warn) == 1
    for seg in ("why", "scope", "scenarios", "constraints", "acceptance"):
        assert seg in warn[0].snippet


def test_no_improvements_dir_returns_no_findings(tmp_path: Path) -> None:
    assert run(tmp_path) == []


def test_registered_in_advisory_gate_not_structural() -> None:
    from doctor_main import _CHECKERS, _GATES

    assert "improvement-generator-input" in _CHECKERS
    assert "improvement-generator-input" in _GATES["advisory"]["categories"]
    assert "improvement-generator-input" not in _GATES["structural"]["categories"]
    assert _GATES["advisory"]["blocking"] is False


def test_doctor_cli_reports_counts_names_and_exit_1(tmp_path: Path) -> None:
    _write(tmp_path, "no-scenarios", MISSING_SCENARIO)
    env = dict(os.environ)
    env["RDDF_PROJECT_ROOT"] = str(tmp_path)
    res = subprocess.run(
        ["bash", str(SCRIPTS / "doctor.sh"), "--category", "improvement-generator-input"],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )
    assert res.returncode == 1, res.stdout + res.stderr
    out = res.stdout
    assert "分段计数" in out
    assert "scenarios=1" in out
    assert "no-scenarios" in out
    assert "确认时点" in out
