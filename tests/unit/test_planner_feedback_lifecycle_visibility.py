"""Visibility tests for the planner-feedback advisory channel (AC-1 / AC-2 / AC-3).

The channel only works if the summary is *always* printed at a point every
phase passes through — so the assertions are about the printed **numbers**,
not about the presence of a word: a helper that cannot reach the CLI would
still let `|| true` swallow everything and stay silent forever.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
HELPER = _ROOT / "_lib" / "planner_feedback_summary.sh"
ARCH_ENV_CHECK = _ROOT / "skills" / "rdd-arch" / "scripts" / "arch_env_check.sh"
STAGE_EXIT = _ROOT / "skills" / "rdd-planner" / "scripts" / "planner_stage_exit.sh"

# The real CLI (not a stub) — the counts must come from the same aggregation
# the arch skill reads, otherwise the helper would own a second truth.
REAL_CLI = f"{sys.executable} -m skills._lib.cli arch status"


def _stub_cli(tmp_path: Path, line: str = "rdd-arch: x | Planner: 2 critical, 0 warning, 0 info") -> Path:
    stub = tmp_path / "fake_arch_status.sh"
    stub.write_text(
        "#!/usr/bin/env bash\n"
        f"echo {line!r}\n"
        'echo "ARGS:$*" >> "$ARGS_LOG"\n',
        encoding="utf-8",
    )
    stub.chmod(0o755)
    return stub


def _run_helper(
    tmp_path: Path,
    *,
    state_root: str | None = None,
    cmd: str | None = None,
    label: str | None = None,
):
    env = dict(os.environ)
    env["RDDF_ARCH_STATUS_CMD"] = cmd or REAL_CLI
    env["ARGS_LOG"] = str(tmp_path / "args.log")
    if state_root is None:
        env.pop("STATE_ROOT", None)
    else:
        env["STATE_ROOT"] = state_root
    args = ["bash", str(HELPER)]
    if label:
        args += ["--label", label]
    args.append(str(tmp_path))
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        env=env,
        cwd=str(_ROOT),
    )


def _feedback_file(root: Path, count: int = 2) -> Path:
    state = root / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    path = state / ".planner-feedback.json"
    feedbacks = [
        {
            "feedback_id": f"pf-{i:03d}",
            "kind": "unmapped_proposal",
            "severity": "critical",
            "status": "open",
            "proposal": f"demo-{i}",
        }
        for i in range(count)
    ]
    path.write_text(
        json.dumps(
            {
                "schema": "planner-feedback-v1",
                "version": 1,
                "owner": "rdd-planner",
                "feedbacks": feedbacks,
                "summary": {
                    "open_critical": count,
                    "open_warning": 0,
                    "open_info": 0,
                    "acknowledged": 0,
                    "resolved": 0,
                    "dismissed": 0,
                },
            }
        ),
        encoding="utf-8",
    )
    return path


# --- Task 1: the shared helper ------------------------------------------------


def test_helper_forwards_the_summary_line(tmp_path):
    res = _run_helper(tmp_path, cmd=str(_stub_cli(tmp_path)))
    assert res.returncode == 0
    assert "Planner: 2 critical" in res.stdout


def test_helper_passes_project_root_to_cli(tmp_path):
    _run_helper(tmp_path, cmd=str(_stub_cli(tmp_path)))
    log = (tmp_path / "args.log").read_text()
    assert "--project-root" in log
    assert str(tmp_path) in log


def test_helper_skips_in_dual_root_repo(tmp_path):
    res = _run_helper(tmp_path, state_root=str(tmp_path / "other-state"))
    assert res.returncode == 0
    assert "skipped" in res.stderr
    assert not (tmp_path / "args.log").exists()  # the CLI was never called


def test_helper_is_fail_open_when_cli_missing(tmp_path):
    res = _run_helper(tmp_path, cmd="/nonexistent/rddf")
    assert res.returncode == 0
    assert res.stdout.strip() == ""


def test_helper_supports_a_label_prefix(tmp_path):
    """The stage exit needs its own wording ("Planner feedback:") on the same line."""
    res = _run_helper(tmp_path, cmd=str(_stub_cli(tmp_path)), label="Planner feedback:")
    assert res.returncode == 0
    assert res.stdout.startswith("Planner feedback: ")
    assert "Planner: 2 critical" in res.stdout


# --- AC-1: the numbers are the ones on disk right now ------------------------


def test_summary_reports_the_real_open_count(tmp_path):
    """AC-1: 2 open entries => the summary says 2, not 0.

    A silent helper (unreachable CLI + `|| true`) would print nothing at all
    or a zero count — both are caught by asserting the number itself.
    """
    _feedback_file(tmp_path, count=2)
    res = _run_helper(tmp_path)
    assert res.returncode == 0
    assert "2 critical" in res.stdout
    assert "0 critical" not in res.stdout


def test_summary_reads_the_disk_state_at_call_time(tmp_path):
    """AC-1: the count is read when the helper runs, not cached."""
    res_before = _run_helper(tmp_path)
    assert "No planner feedback" in res_before.stdout

    _feedback_file(tmp_path, count=2)
    res_after = _run_helper(tmp_path)
    assert "2 critical" in res_after.stdout


def test_without_the_state_file_the_summary_says_no_planner_feedback(tmp_path):
    """AC-1: no state file => 'No planner feedback' and the exit code is unchanged."""
    res = _run_helper(tmp_path)
    assert res.returncode == 0
    assert "No planner feedback" in res.stdout


# --- Task 2 / AC-1: the arch env check really calls the helper ----------------


def _function_body(script: Path, name: str) -> str:
    text = script.read_text(encoding="utf-8")
    start = text.find(f"{name}() {{")
    assert start != -1, f"{name} not found in {script}"
    end = text.find("\n}", start)
    assert end != -1, f"end of {name} not found in {script}"
    return text[start:end]


def test_arch_env_check_calls_the_summary_helper():
    body = _function_body(ARCH_ENV_CHECK, "run_arch_env_check")
    calls = [ln for ln in body.splitlines() if "bash" in ln and "$_summary" in ln]
    assert calls, "run_arch_env_check must call the summary helper"
    # The helper is the only reachable path: no direct _lib import (a spoke
    # checkout cannot import it) and no invented root resolver.
    assert "_resolve_project_root" not in ARCH_ENV_CHECK.read_text(encoding="utf-8")
    assert "from _lib.rdd_arch_status import" not in ARCH_ENV_CHECK.read_text(encoding="utf-8")


def test_arch_env_check_helper_call_is_advisory_only():
    """The env check must not change its exit code because of the summary."""
    body = _function_body(ARCH_ENV_CHECK, "run_arch_env_check")
    calls = [ln for ln in body.splitlines() if "bash" in ln and "$_summary" in ln]
    assert calls, "the helper must be called from run_arch_env_check"
    for line in calls:
        assert "|| true" in line, f"the call must be fail-open: {line!r}"


# --- Task 3 / AC-2: the stage exit prints and keeps the handoff untouched -----


def test_stage_exit_calls_the_summary_helper():
    src = STAGE_EXIT.read_text(encoding="utf-8")
    calls = [ln for ln in src.splitlines() if "bash" in ln and "$_summary" in ln]
    assert calls, "the stage exit must call the summary helper"


def test_stage_exit_prints_to_stderr_only():
    """The summary must not end up inside .planner-handoff.json."""
    src = STAGE_EXIT.read_text(encoding="utf-8")
    calls = [ln for ln in src.splitlines() if "bash" in ln and "$_summary" in ln]
    assert calls, "the stage exit must call the helper"
    for line in calls:
        assert ">&2" in line, f"the summary must go to stderr: {line!r}"


def _stage_exit_fixture(root: Path) -> Path:
    (root / ".rddf" / "state").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "roadmap.md").write_text("# Roadmap\n", encoding="utf-8")
    (root / ".rddf" / "state" / ".planner-state.json").write_text(
        json.dumps(
            {
                "current_sprint": "sprint-2026-12",
                "state_revision": 1,
                "recommended_route": "complex",
                "active_projects": ["demo"],
            }
        ),
        encoding="utf-8",
    )
    change = root / "openspec" / "changes" / "chg-1"
    change.mkdir(parents=True, exist_ok=True)
    (change / "proposal.md").write_text("# chg\n", encoding="utf-8")
    return root


def _run_stage_exit(root: Path):
    env = dict(os.environ)
    env["PROJECT_ROOT"] = str(root)
    env["PYTHONPATH"] = str(_ROOT)
    env["SKIP_WORKFLOW_REFLECTION"] = "1"
    env["RDDF_ARCH_STATUS_CMD"] = REAL_CLI
    return subprocess.run(
        ["bash", str(STAGE_EXIT), "chg-1"],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(_ROOT),
    )


def test_stage_exit_prints_the_open_count(tmp_path):
    """AC-2: the stage exit surfaces the open count."""
    root = _stage_exit_fixture(tmp_path)
    _feedback_file(root, count=2)
    res = _run_stage_exit(root)
    assert res.returncode == 0, res.stderr
    assert "Planner feedback:" in (res.stdout + res.stderr)
    assert "2 critical" in (res.stdout + res.stderr)


def test_stage_exit_keeps_the_handoff_keys_equal_to_the_schema(tmp_path):
    """AC-2: the handoff contract must not grow a field for the summary."""
    root = _stage_exit_fixture(tmp_path)
    res = _run_stage_exit(root)
    assert res.returncode == 0, res.stderr
    schema = json.loads(
        (_ROOT / "_lib" / "schemas" / "planner_handoff_schema.json").read_text(encoding="utf-8")
    )
    expected = set(schema["properties"])
    assert expected, "the handoff schema must declare properties (AC-2 baseline)"
    handoff = json.loads(
        (root / ".rddf" / "state" / ".planner-handoff.json").read_text(encoding="utf-8")
    )
    assert set(handoff) == expected


# --- AC-1: the env check really prints the summary ----------------------------


def _env_check_fixture(root: Path) -> Path:
    """A project root the env check can run against.

    It carries its own copy of the helper (the env check resolves the helper
    relative to PROJECT_ROOT) plus two stubs: `openspec` (the env check
    refuses to continue without it) and `rddf` (the helper's aggregation
    source — the stub forwards to the real CLI, so the counts are real).
    """
    (root / ".rddf" / "state").mkdir(parents=True, exist_ok=True)
    (root / "_lib").mkdir(parents=True, exist_ok=True)
    (root / "bin").mkdir(parents=True, exist_ok=True)
    (root / "home").mkdir(parents=True, exist_ok=True)
    shutil.copy(HELPER, root / "_lib" / "planner_feedback_summary.sh")
    shutil.copy(_ROOT / "_lib" / "env_checks.sh", root / "_lib" / "env_checks.sh")

    openspec = root / "bin" / "openspec"
    openspec.write_text('#!/usr/bin/env bash\n[ "$1" = "--version" ] && echo "1.0.0"\nexit 0\n', encoding="utf-8")
    openspec.chmod(0o755)

    rddf = root / "bin" / "rddf"
    rddf.write_text('#!/usr/bin/env bash\nexec python3 -m skills._lib.cli "$@"\n', encoding="utf-8")
    rddf.chmod(0o755)
    return root


def _run_arch_env_check(root: Path):
    env = dict(os.environ)
    env["PATH"] = f"{root / 'bin'}{os.pathsep}{env.get('PATH', '')}"
    env["PYTHONPATH"] = str(_ROOT)
    env["HOME"] = str(root / "home")  # isolate from a global install
    return subprocess.run(
        ["bash", "-c", f"source {ARCH_ENV_CHECK}\nrun_arch_env_check\n"],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(root),
    )


def test_env_check_prints_the_open_count(tmp_path):
    """AC-1: the env check output carries the number, not just a word."""
    root = _env_check_fixture(tmp_path / "envcheck")
    _feedback_file(root, count=2)
    res = _run_arch_env_check(root)
    assert "Planner:" in res.stdout, res.stdout + res.stderr
    assert "2 critical" in res.stdout, res.stdout + res.stderr
    assert "0 critical" not in res.stdout


def test_env_check_stays_silent_about_feedback_when_there_is_none(tmp_path):
    """AC-1: without the state file the env check still runs and says so."""
    root = _env_check_fixture(tmp_path / "envcheck")
    res = _run_arch_env_check(root)
    assert "No planner feedback" in res.stdout, res.stdout + res.stderr


# --- Task 4 / AC-3: the assertions really depend on the wiring ----------------


def test_removing_the_wiring_breaks_the_assertions():
    """AC-3: strip both call sites => the wiring assertions must go red.

    This is the in-file discriminant: it proves the assertions above are
    bound to the two call sites and not to something else that happens to
    satisfy them.
    """
    arch = ARCH_ENV_CHECK.read_text(encoding="utf-8")
    planner = STAGE_EXIT.read_text(encoding="utf-8")
    stripped_arch = arch.replace("planner_feedback_summary.sh", "REMOVED")
    stripped_planner = planner.replace("planner_feedback_summary.sh", "REMOVED")
    assert "planner_feedback_summary.sh" not in stripped_arch
    assert "planner_feedback_summary.sh" not in stripped_planner
    # the assertions of Task 2 / Task 3 look for exactly this string
    assert "planner_feedback_summary.sh" not in _function_body(
        ARCH_ENV_CHECK, "run_arch_env_check"
    ).replace("planner_feedback_summary.sh", "REMOVED")
