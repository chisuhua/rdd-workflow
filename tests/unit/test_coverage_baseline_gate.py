"""Unit tests for tests/scripts/check_coverage_baseline.py (per-file ratchet)."""
from __future__ import annotations

import json
import subprocess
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


# ── linked-worktree advisory (fix-worktree-coverage-baseline-false-red) ──

def test_linked_worktree_advisory_exits_0_with_notice(tmp_path: Path, monkeypatch, capsys) -> None:
    cov, led = _setup(tmp_path, {"_lib/a.py": 10.0}, ["_lib/a.py\t50.0"])
    monkeypatch.setattr(ccb, "_is_linked_worktree", lambda root: True)
    monkeypatch.delenv("CI", raising=False)
    rc = ccb.main(["--coverage", str(cov), "--ledger", str(led), "--root", str(tmp_path)])
    err = capsys.readouterr().err
    assert rc == 0
    assert "linked worktree" in err
    assert "ratchet not verified here" in err


def test_linked_worktree_ci_still_strict(tmp_path: Path, monkeypatch, capsys) -> None:
    cov, led = _setup(tmp_path, {"_lib/a.py": 10.0}, ["_lib/a.py\t50.0"])
    monkeypatch.setattr(ccb, "_is_linked_worktree", lambda root: True)
    monkeypatch.setenv("CI", "1")
    rc = ccb.main(["--coverage", str(cov), "--ledger", str(led), "--root", str(tmp_path)])
    assert rc == 1
    assert "below floor" in capsys.readouterr().out


def test_main_repo_below_floor_still_strict(tmp_path: Path, monkeypatch) -> None:
    cov, led = _setup(tmp_path, {"_lib/a.py": 10.0}, ["_lib/a.py\t50.0"])
    monkeypatch.setattr(ccb, "_is_linked_worktree", lambda root: False)
    monkeypatch.delenv("CI", raising=False)
    rc = ccb.main(["--coverage", str(cov), "--ledger", str(led), "--root", str(tmp_path)])
    assert rc == 1


def test_main_repo_missing_coverage_still_strict(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(ccb, "_is_linked_worktree", lambda root: False)
    monkeypatch.delenv("CI", raising=False)
    rc = ccb.main([
        "--coverage", str(tmp_path / "nope.json"),
        "--ledger", str(tmp_path / "led.txt"),
        "--root", str(tmp_path),
    ])
    assert rc == 1


def test_git_unavailable_is_strict(tmp_path: Path, monkeypatch) -> None:
    def _boom(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(ccb.subprocess, "run", _boom)
    assert ccb._is_linked_worktree(tmp_path) is False


def test_git_timeout_is_strict(tmp_path: Path, monkeypatch) -> None:
    def _boom(*args, **kwargs):
        raise subprocess.TimeoutExpired("git", 10)

    monkeypatch.setattr(ccb.subprocess, "run", _boom)
    assert ccb._is_linked_worktree(tmp_path) is False


def test_submodule_short_circuit_is_strict(tmp_path: Path, monkeypatch) -> None:
    class _Result:
        returncode = 0
        stdout = ""

    def _fake(cmd, **kwargs):
        r = _Result()
        if "--show-superproject-working-tree" in cmd:
            r.stdout = "/super\n"
        else:
            r.stdout = "/a/.git\n"
        return r

    monkeypatch.setattr(ccb.subprocess, "run", _fake)
    assert ccb._is_linked_worktree(tmp_path) is False


def test_real_git_worktree_is_advisory(tmp_path: Path, monkeypatch, capsys) -> None:
    main = tmp_path / "main"
    main.mkdir()

    def git(*args: str, cwd: Path = main):
        return subprocess.run(
            ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
            cwd=cwd, capture_output=True, text=True, check=True,
        )

    git("init", "-q")
    (main / "a.py").write_text("x = 1\n", encoding="utf-8")
    git("add", "a.py")
    git("commit", "-qm", "init")
    wt = tmp_path / "wt"
    git("worktree", "add", "-q", str(wt), "-b", "wt-branch")
    (wt / "_lib").mkdir()
    (wt / "_lib" / "a.py").write_text("x = 1\n", encoding="utf-8")
    (wt / "coverage.json").write_text(json.dumps(
        {"files": {"_lib/a.py": {"summary": {"percent_covered": 10.0}}}}
    ), encoding="utf-8")
    (wt / "led.txt").write_text("_lib/a.py\t50.0\n", encoding="utf-8")
    monkeypatch.delenv("CI", raising=False)
    rc = ccb.main([
        "--coverage", str(wt / "coverage.json"),
        "--ledger", str(wt / "led.txt"),
        "--root", str(wt),
    ])
    err = capsys.readouterr().err
    assert rc == 0
    assert "linked worktree" in err
    assert "ratchet not verified here" in err
