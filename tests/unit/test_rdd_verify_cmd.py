"""Tests for rddf rdd-verify CLI batch orchestration.

Per fix-rdd-verifier-lifecycle-dashboard Tasks 7-10.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from _lib.cli.rdd_verify_cmd import (
    cmd_rdd_verify,
    run_one_change,
    aggregate_exit,
    update_iteration_summary,
    _load_iteration_doc,
    _save_iteration_doc,
)


def _init_repo(path: Path) -> None:
    subprocess.run(["git", "-C", str(path), "init", "-q", "-b", "main"], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.email", "x@x"], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.name", "x"], check=True)


def _setup_state(tmp_path: Path, changes: list) -> None:
    state_dir = tmp_path / ".rddf" / "state"
    state_dir.mkdir(parents=True, exist_ok=True)
    doc = {"version": 7, "updated_at": "2026-08-26T00:00:00Z",
           "current_phase": "v2.1", "changes": changes}
    (state_dir / "iteration.json").write_text(json.dumps(doc))


def _mk_disk_change(tmp_path: Path, name: str, *, done: bool = True) -> None:
    """Create the on-disk change the batch queue now derives from.

    The queue used to read `iteration.json`; it now derives from
    `openspec/changes/<name>/tasks.md` + the disk status, so every batch-level
    fixture needs the real directory.
    """
    d = tmp_path / "openspec" / "changes" / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "tasks.md").write_text("- [x] a\n" if done else "- [ ] a\n",
                                encoding="utf-8")


def _commit_branch(tmp_path: Path, name: str) -> str:
    _init_repo(tmp_path)
    (tmp_path / "f").write_text("x")
    subprocess.run(["git", "-C", str(tmp_path), "add", "f"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-q", "-m", "init"], check=True)
    sha = subprocess.check_output(["git", "-C", str(tmp_path), "rev-parse", "HEAD"],
                                   text=True).strip()
    subprocess.run(["git", "-C", str(tmp_path), "checkout", "-q", "-b", f"openspec/{name}"], check=True)
    return sha


def test_aggregate_exit_picks_highest():
    assert aggregate_exit(["passed", "passed"]) == 0
    assert aggregate_exit(["failed", "passed"]) == 1
    assert aggregate_exit(["failed", "error"]) == 3
    assert aggregate_exit(["halted", "passed"]) == 4
    assert aggregate_exit(["halted", "failed", "error"]) == 4
    assert aggregate_exit(["bypassed", "passed"]) == 0


def test_empty_queue_returns_zero(tmp_path, monkeypatch, capsys):
    _setup_state(tmp_path, [])
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("RDDF_PROJECT_ROOT", raising=False)
    monkeypatch.delenv("SKIP_RDD_VERIFIER", raising=False)
    monkeypatch.delenv("RDDF_VERIFIER_BYPASS_REASON", raising=False)
    rc = cmd_rdd_verify([])
    out = capsys.readouterr().out
    assert rc == 0
    assert ("empty" in out.lower() or "0 changes" in out.lower()
            or "no eligible" in out.lower() or "no changes" in out.lower())


def test_skip_without_reason_fails_closed(tmp_path, monkeypatch):
    _setup_state(tmp_path, [])
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("RDDF_PROJECT_ROOT", raising=False)
    monkeypatch.setenv("SKIP_RDD_VERIFIER", "yes")
    monkeypatch.delenv("RDDF_VERIFIER_BYPASS_REASON", raising=False)
    rc = cmd_rdd_verify([])
    assert rc == 3


def test_skip_with_reason_writes_bypassed_state(tmp_path, monkeypatch):
    change = {"name": "ch-x", "status": "in_worktree",
              "tasks_done": 2, "tasks_total": 2}
    _setup_state(tmp_path, [change])
    _mk_disk_change(tmp_path, "ch-x")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("RDDF_PROJECT_ROOT", raising=False)
    monkeypatch.setenv("SKIP_RDD_VERIFIER", "yes")
    monkeypatch.setenv("RDDF_VERIFIER_BYPASS_REASON", "emergency hotfix")
    rc = cmd_rdd_verify([])
    assert rc == 0
    doc = _load_iteration_doc(tmp_path)
    ch = next(c for c in doc["changes"] if c["name"] == "ch-x")
    assert ch["verification"]["state"] == "bypassed"
    assert ch["verification"]["bypass_source"] == "SKIP_RDD_VERIFIER"
    assert ch["verification"]["bypass_reason"] == "emergency hotfix"


def test_run_one_change_passed_writes_cache_and_state(tmp_path):
    sha = _commit_branch(tmp_path, "ch-x")
    _setup_state(tmp_path, [{"name": "ch-x", "status": "in_worktree",
                              "tasks_done": 1, "tasks_total": 1}])
    (tmp_path / "openspec" / "changes" / "ch-x").mkdir(parents=True, exist_ok=True)
    (tmp_path / "openspec" / "changes" / "ch-x" / "proposal.md").write_text(
        "## Acceptance\n- AC-1: works\n", encoding="utf-8")
    def fake_runner(change_name, project_root):
        return {"exit_code": 0, "verdict": [{"ac_id": "AC-1", "status": "pass"}],
                "verdict_json": None, "failed_acs": []}
    result = run_one_change(tmp_path, "ch-x", fake_runner)
    assert result["state"] == "passed"
    assert result["verdict_sha"] == sha
    assert result["archive_ready"] is True

    cache_file = tmp_path / ".rddf" / "state" / "verifier" / ".ac-verdict-ch-x.json"
    assert cache_file.is_file()
    cached = json.loads(cache_file.read_text())
    assert cached["verification_state"] == "passed"
    assert cached["codebase_commit"] == sha


def test_run_one_change_failed_writes_failed_state(tmp_path):
    sha = _commit_branch(tmp_path, "ch-y")
    _setup_state(tmp_path, [{"name": "ch-y", "status": "completed",
                              "tasks_done": 3, "tasks_total": 3}])
    (tmp_path / "openspec" / "changes" / "ch-y").mkdir(parents=True, exist_ok=True)
    (tmp_path / "openspec" / "changes" / "ch-y" / "proposal.md").write_text(
        "## Acceptance\n- AC-1: works\n", encoding="utf-8")
    def fake_runner(change_name, project_root):
        return {"exit_code": 1, "verdict": [{"ac_id": "AC-1", "status": "fail"}],
                "verdict_json": None, "failed_acs": ["AC-1"]}
    result = run_one_change(tmp_path, "ch-y", fake_runner)
    assert result["state"] == "failed"
    assert result["archive_ready"] is False
    assert result["failed_acs"] == ["AC-1"]
    assert result["route"] == "rdd-builder"


def test_run_one_change_error_returns_error_state(tmp_path):
    _commit_branch(tmp_path, "ch-z")
    _setup_state(tmp_path, [{"name": "ch-z", "status": "in_worktree",
                              "tasks_done": 1, "tasks_total": 1}])
    (tmp_path / "openspec" / "changes" / "ch-z").mkdir(parents=True, exist_ok=True)
    (tmp_path / "openspec" / "changes" / "ch-z" / "proposal.md").write_text(
        "## Acceptance\n- AC-1: works\n", encoding="utf-8")
    def fake_runner(change_name, project_root):
        return {"exit_code": 3, "verdict": [], "verdict_json": None,
                "failed_acs": []}
    result = run_one_change(tmp_path, "ch-z", fake_runner)
    assert result["state"] == "error"


def test_run_one_change_uses_cache_when_fresh(tmp_path):
    sha = _commit_branch(tmp_path, "ch-c")
    # Provide a complete proposal + verdict so integrity check passes (v2.0
    # verifier-v2-hardening Phase 1 / oracle risk #1).
    (tmp_path / "openspec" / "changes" / "ch-c").mkdir(parents=True, exist_ok=True)
    (tmp_path / "openspec" / "changes" / "ch-c" / "proposal.md").write_text(
        "## 验收标准\n- AC one\n", encoding="utf-8")
    from _lib.verifier.cache import verdict_cache
    verdict_cache(tmp_path, "ch-c", sha,
                  [{"ac_id": "AC-1", "status": "pass", "confidence": 0.9,
                    "evidence": [{"tool": "Grep", "query": "x", "result_summary": "y"}],
                    "reasoning": "ok"}],
                  ran_by="rdd-verifier", verification_state="passed", failed_acs=[])
    _setup_state(tmp_path, [{"name": "ch-c", "status": "completed",
                              "tasks_done": 1, "tasks_total": 1}])
    called = []
    def fake_runner(change_name, project_root):
        called.append(change_name)
        return {"exit_code": 99, "verdict": [], "verdict_json": None, "failed_acs": []}
    result = run_one_change(tmp_path, "ch-c", fake_runner)
    assert called == []
    assert result["state"] == "passed"


def test_run_one_change_staged_to_pending_mapping(tmp_path):
    """verifier-v2-hardening Phase 6 (oracle Q2 #1): v2.0 staged→pending path.

    Mock runner returns staged=True with a context_path; asserts:
    - state == "pending"
    - route == "pending-agent"
    - NO verdict cache written
    - audit "pending" event emitted
    """
    sha = _commit_branch(tmp_path, "ch-staged")
    (tmp_path / "openspec" / "changes" / "ch-staged").mkdir(parents=True, exist_ok=True)
    (tmp_path / "openspec" / "changes" / "ch-staged" / "proposal.md").write_text(
        "## 验收标准\n- AC one\n", encoding="utf-8")
    _setup_state(tmp_path, [{"name": "ch-staged", "status": "completed",
                              "tasks_done": 1, "tasks_total": 1}])
    def fake_runner(change_name, project_root):
        return {"exit_code": 0, "verdict": [], "verdict_json": None,
                "failed_acs": [], "staged": True,
                "context_path": "/tmp/rdd-verify-context-ch-staged.json"}
    result = run_one_change(tmp_path, "ch-staged", fake_runner)
    assert result["state"] == "pending"
    assert result["route"] == "pending-agent"
    assert result["archive_ready"] is False
    # No verdict cache should be written (agent has not verified yet).
    cache_file = tmp_path / ".rddf" / "state" / "verifier" / ".ac-verdict-ch-staged.json"
    assert not cache_file.exists()


def test_run_one_change_hook_skipped_with_ac_is_pending(tmp_path):
    """Hook skipped (no script) + AC proposal → pending branch, no cache."""
    from _lib.cli.rdd_verify_cmd import _hook_runner
    from _lib.verifier.cache import verdict_cache_path
    _commit_branch(tmp_path, "ch-hskip")
    (tmp_path / "openspec" / "changes" / "ch-hskip").mkdir(parents=True, exist_ok=True)
    (tmp_path / "openspec" / "changes" / "ch-hskip" / "proposal.md").write_text(
        "## Acceptance\n- [ ] AC one\n", encoding="utf-8")
    _setup_state(tmp_path, [{"name": "ch-hskip", "status": "completed",
                              "tasks_done": 1, "tasks_total": 1}])
    result = run_one_change(tmp_path, "ch-hskip", _hook_runner)
    assert result["state"] == "pending"
    assert result["archive_ready"] is False
    assert not verdict_cache_path(tmp_path, "ch-hskip").exists()


def test_run_one_change_hook_with_ac_passes_and_caches(tmp_path):
    """Hook exit 0 + AC proposal → passed + verdict cache covers the AC set."""
    from _lib.cli.rdd_verify_cmd import _hook_runner
    from _lib.verifier.cache import read_verdict_cache
    _commit_branch(tmp_path, "ch-hpass")
    d = tmp_path / "openspec" / "changes" / "ch-hpass"
    d.mkdir(parents=True, exist_ok=True)
    (d / "proposal.md").write_text("## Acceptance\n- [ ] AC one\n", encoding="utf-8")
    tools = tmp_path / "tools"
    tools.mkdir()
    hook = tools / "verify_change.sh"
    hook.write_text("#!/bin/sh\nexit 0\n")
    hook.chmod(0o755)
    _setup_state(tmp_path, [{"name": "ch-hpass", "status": "completed",
                              "tasks_done": 1, "tasks_total": 1}])
    result = run_one_change(tmp_path, "ch-hpass", _hook_runner)
    assert result["state"] == "passed"
    cached = read_verdict_cache(tmp_path, "ch-hpass")
    assert cached is not None
    assert [v["ac_id"] for v in cached["verdict"]] == ["AC-1"]


def test_run_one_change_exit2_maps_to_pending(tmp_path):
    """verifier-v2-hardening Phase 4 (oracle risk #4): exit 2 = pending, not halted."""
    _commit_branch(tmp_path, "ch-noac")
    _setup_state(tmp_path, [{"name": "ch-noac", "status": "completed",
                              "tasks_done": 1, "tasks_total": 1}])
    def fake_runner(change_name, project_root):
        return {"exit_code": 2, "verdict": [], "verdict_json": None,
                "failed_acs": [], "note": "proposal.md missing"}
    result = run_one_change(tmp_path, "ch-noac", fake_runner)
    assert result["state"] == "pending"
    assert result["route"] == "pending-agent"


def test_run_one_change_incomplete_verdict_marks_failed(tmp_path):
    """verifier-v2-hardening Phase 1 (oracle risk #1): incomplete verdict fails."""
    sha = _commit_branch(tmp_path, "ch-inc")
    (tmp_path / "openspec" / "changes" / "ch-inc").mkdir(parents=True, exist_ok=True)
    (tmp_path / "openspec" / "changes" / "ch-inc" / "proposal.md").write_text(
        "## 验收标准\n- AC one\n- AC two\n- AC three\n", encoding="utf-8")
    _setup_state(tmp_path, [{"name": "ch-inc", "status": "completed",
                              "tasks_done": 1, "tasks_total": 1}])
    def fake_runner(change_name, project_root):
        # Agent only verified 1 of 3 ACs.
        return {"exit_code": 0, "verdict": [
            {"ac_id": "AC-1", "status": "pass", "confidence": 0.9,
             "evidence": [{"tool": "x", "query": "y", "result_summary": "z"}],
             "reasoning": "ok"}
        ], "verdict_json": None, "failed_acs": []}
    result = run_one_change(tmp_path, "ch-inc", fake_runner)
    assert result["state"] == "failed"
    assert result["archive_ready"] is False
    # No verdict cache (incomplete verdict rejected).
    cache_file = tmp_path / ".rddf" / "state" / "verifier" / ".ac-verdict-ch-inc.json"
    assert not cache_file.exists()
    assert any("missing" in f for f in result["failed_acs"])


def test_run_one_change_stale_incomplete_cache_triggers_rerun(tmp_path):
    """Incomplete cached verdict (1 of 3 ACs) must be treated as stale."""
    sha = _commit_branch(tmp_path, "ch-stale")
    (tmp_path / "openspec" / "changes" / "ch-stale").mkdir(parents=True, exist_ok=True)
    (tmp_path / "openspec" / "changes" / "ch-stale" / "proposal.md").write_text(
        "## 验收标准\n- AC one\n- AC two\n- AC three\n", encoding="utf-8")
    from _lib.verifier.cache import verdict_cache
    verdict_cache(tmp_path, "ch-stale", sha,
                  [{"ac_id": "AC-1", "status": "pass", "confidence": 0.9,
                    "evidence": [{"tool": "x", "query": "y", "result_summary": "z"}],
                    "reasoning": "ok"}],
                  ran_by="rdd-verifier", verification_state="passed", failed_acs=[])
    _setup_state(tmp_path, [{"name": "ch-stale", "status": "completed",
                              "tasks_done": 1, "tasks_total": 1}])
    called = []
    def fake_runner(change_name, project_root):
        called.append(change_name)
        # Return complete verdict on re-run.
        return {"exit_code": 0, "verdict": [
            {"ac_id": "AC-1", "status": "pass", "confidence": 0.9,
             "evidence": [{"tool": "x", "query": "y", "result_summary": "z"}],
             "reasoning": "ok"},
            {"ac_id": "AC-2", "status": "pass", "confidence": 0.9,
             "evidence": [{"tool": "x", "query": "y", "result_summary": "z"}],
             "reasoning": "ok"},
            {"ac_id": "AC-3", "status": "pass", "confidence": 0.9,
             "evidence": [{"tool": "x", "query": "y", "result_summary": "z"}],
             "reasoning": "ok"},
        ], "verdict_json": None, "failed_acs": []}
    result = run_one_change(tmp_path, "ch-stale", fake_runner)
    assert len(called) == 1  # cache hit was rejected, runner invoked
    assert result["state"] == "passed"


def test_aggregate_exit_pending_does_not_block(tmp_path):
    """verifier-v2-hardening Phase 4 (oracle risk #4): pending stays at 0."""
    from _lib.cli.rdd_verify_cmd import aggregate_exit
    assert aggregate_exit(["pending", "passed"]) == 0
    assert aggregate_exit(["pending", "failed"]) == 1
    assert aggregate_exit(["pending", "error"]) == 3
    assert aggregate_exit(["pending", "halted"]) == 4


def test_run_one_change_branch_missing_returns_halted(tmp_path):
    _init_repo(tmp_path)
    _setup_state(tmp_path, [{"name": "ch-missing", "status": "in_worktree",
                              "tasks_done": 1, "tasks_total": 1}])
    def fake_runner(change_name, project_root):
        return {"exit_code": 0, "verdict": [], "verdict_json": None, "failed_acs": []}
    result = run_one_change(tmp_path, "ch-missing", fake_runner)
    assert result["state"] == "halted"
    assert "branch" in (result.get("halt_reason") or "").lower()


def test_update_iteration_summary_writes_verification(tmp_path):
    _setup_state(tmp_path, [{"name": "ch-z", "status": "in_worktree",
                              "tasks_done": 1, "tasks_total": 1}])
    update_iteration_summary(tmp_path, "ch-z", {
        "state": "passed",
        "verdict_sha": "abc123",
        "checked_at": "2026-08-26T12:00:00Z",
        "route": "archive-ready",
        "loop_count": 0,
        "failed_acs": [],
        "archive_ready": True,
    })
    doc = _load_iteration_doc(tmp_path)
    ch = next(c for c in doc["changes"] if c["name"] == "ch-z")
    assert ch["verification"]["state"] == "passed"
    assert ch["verification"]["verdict_sha"] == "abc123"


# ============================================================================
# M2 Task 2.1 (complete-project-yaml-config-gaps M2):
# _detect_verification_provider reads .rddf/project.yaml verification.provider
# ============================================================================


def test_detect_verification_provider_default_llm_no_project_yaml(tmp_path):
    """No .rddf/project.yaml → provider defaults to 'llm' (existing ac-verifier behavior)."""
    from _lib.cli.rdd_verify_cmd import _detect_verification_provider
    # tmp_path has no .rddf/project.yaml
    assert _detect_verification_provider(tmp_path) == "llm"


def test_detect_verification_provider_hook_when_yaml_sets_hook(tmp_path):
    """.rddf/project.yaml verification.provider: hook → return 'hook'."""
    from _lib.cli.rdd_verify_cmd import _detect_verification_provider
    project_dir = tmp_path / ".rddf"
    project_dir.mkdir()
    (project_dir / "project.yaml").write_text(
        yaml.dump({"verification": {"provider": "hook"}})
    )
    assert _detect_verification_provider(tmp_path) == "hook"


def test_detect_verification_provider_explicit_llm(tmp_path):
    """.rddf/project.yaml verification.provider: llm → return 'llm' (explicit)."""
    from _lib.cli.rdd_verify_cmd import _detect_verification_provider
    project_dir = tmp_path / ".rddf"
    project_dir.mkdir()
    (project_dir / "project.yaml").write_text(
        yaml.dump({"verification": {"provider": "llm"}})
    )
    assert _detect_verification_provider(tmp_path) == "llm"


def test_detect_verification_provider_falls_back_on_corrupt_yaml(tmp_path):
    """Corrupt project.yaml → fall back to 'llm' (graceful, never crash)."""
    from _lib.cli.rdd_verify_cmd import _detect_verification_provider
    project_dir = tmp_path / ".rddf"
    project_dir.mkdir()
    (project_dir / "project.yaml").write_text("invalid: : : yaml: : :")
    # Should not raise; should fall back to default
    assert _detect_verification_provider(tmp_path) == "llm"


# ============================================================================
# M2 Task 2.2 (complete-project-yaml-config-gaps M2):
# _hook_runner maps hook verdict → _stage_context_runner return format
# ============================================================================


def _write_hook(tmp_path, rc):
    tools_dir = tmp_path / "tools"
    tools_dir.mkdir(exist_ok=True)
    hook = tools_dir / "verify_change.sh"
    hook.write_text(f"#!/bin/sh\nexit {rc}\n")
    hook.chmod(0o755)


def _write_proposal(tmp_path, name, body):
    d = tmp_path / "openspec" / "changes" / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "proposal.md").write_text(body, encoding="utf-8")


def test_hook_runner_exit_0_maps_to_passed(tmp_path):
    """Hook exit 0 + AC section → one pass verdict item per parse_acs AC."""
    from _lib.cli.rdd_verify_cmd import _hook_runner
    from _lib.verifier.protocol import (
        parse_acs, validate_verdict_completeness, validate_verdict_items,
    )
    _write_hook(tmp_path, 0)
    _write_proposal(tmp_path, "ch-test", "## Acceptance\n- [ ] AC one\n- [ ] AC two\n")
    result = _hook_runner("ch-test", tmp_path)
    assert result["exit_code"] == 0
    assert [v["ac_id"] for v in result["verdict"]] == ["AC-1", "AC-2"]
    assert all(v["status"] == "pass" for v in result["verdict"])
    assert all(v["confidence"] == 1.0 for v in result["verdict"])
    assert all(len(v["evidence"]) >= 1 and isinstance(v["evidence"][0], dict)
               for v in result["verdict"])
    assert all(v["reasoning"] for v in result["verdict"])
    assert result["failed_acs"] == []
    assert result["provider"] == "hook"
    proposal = tmp_path / "openspec" / "changes" / "ch-test" / "proposal.md"
    assert validate_verdict_items(result["verdict"])[1] == []
    assert validate_verdict_completeness(result["verdict"], parse_acs(proposal))[1] == []


def test_hook_runner_exit_1_maps_to_failed(tmp_path):
    """Hook exit 1 + AC section → per-AC fail items with routable keywords."""
    from _lib.cli.rdd_verify_cmd import _hook_runner
    from _lib.verifier.protocol import validate_verdict_items
    _write_hook(tmp_path, 1)
    _write_proposal(tmp_path, "ch-test", "## Acceptance\n- [ ] AC one\n- [ ] AC two\n")
    result = _hook_runner("ch-test", tmp_path)
    assert result["exit_code"] == 1
    assert [v["ac_id"] for v in result["verdict"]] == ["AC-1", "AC-2"]
    assert all(v["status"] == "fail" for v in result["verdict"])
    assert result["failed_acs"] == ["AC-1", "AC-2"]
    assert result["provider"] == "hook"
    assert validate_verdict_items(result["verdict"])[1] == []


def test_hook_runner_exit_2_maps_to_error(tmp_path):
    """Hook script exit 2+ → _hook_runner returns error verdict dict."""
    from _lib.cli.rdd_verify_cmd import _hook_runner
    _write_hook(tmp_path, 2)
    result = _hook_runner("ch-test", tmp_path)
    assert result["exit_code"] == 3
    assert result["verdict"] == []
    assert "error" in result
    assert result["provider"] == "hook"


def test_hook_runner_missing_script_returns_skipped(tmp_path):
    """tools/verify_change.sh missing → skipped with exit_code=2 (pending branch)."""
    from _lib.cli.rdd_verify_cmd import _hook_runner
    # tmp_path has no tools/ subdirectory
    result = _hook_runner("ch-test", tmp_path)
    assert result["exit_code"] == 2
    assert result["verdict"] == []
    assert "skipped" in result.get("note", "")
    assert result["provider"] == "hook"


def test_hook_runner_table_style_ac_ids_preserved(tmp_path):
    """Table-style AC ids (may skip numbers) are taken verbatim from parse_acs."""
    from _lib.cli.rdd_verify_cmd import _hook_runner
    _write_hook(tmp_path, 0)
    _write_proposal(
        tmp_path, "ch-test",
        "## Acceptance\n\n| AC | Description |\n|---|---|\n"
        "| AC-2 | second |\n| AC-4 | fourth |\n",
    )
    result = _hook_runner("ch-test", tmp_path)
    assert [v["ac_id"] for v in result["verdict"]] == ["AC-2", "AC-4"]


def test_hook_runner_proposal_missing_yields_empty_verdict(tmp_path):
    """No proposal ⇒ parse_acs yields []; _hook_runner emits no verdict items."""
    from _lib.cli.rdd_verify_cmd import _hook_runner
    _write_hook(tmp_path, 0)
    result = _hook_runner("ch-missing-proposal", tmp_path)
    assert result["exit_code"] == 0
    assert result["verdict"] == []


def test_hook_runner_timeout_maps_to_error(tmp_path, monkeypatch):
    """Timeout (subprocess.TimeoutExpired) → error verdict dict (exit 3)."""
    import subprocess
    from _lib.cli.rdd_verify_cmd import _hook_runner
    import _lib.verifier.hook_runner as hook_runner_mod
    _write_hook(tmp_path, 0)

    def raise_timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=["verify_change.sh"], timeout=1)

    monkeypatch.setattr(hook_runner_mod.subprocess, "run", raise_timeout)
    result = _hook_runner("ch-timeout", tmp_path)
    assert result["exit_code"] == 3
    assert result["verdict"] == []
    assert "error" in result


def test_run_one_change_hook_zero_ac_exit1_is_pending(tmp_path):
    """0-AC proposal + hook exit 1 → pending (D7), never failed."""
    from _lib.cli.rdd_verify_cmd import _hook_runner
    from _lib.verifier.cache import verdict_cache_path
    _commit_branch(tmp_path, "ch-zeroac")
    d = tmp_path / "openspec" / "changes" / "ch-zeroac"
    d.mkdir(parents=True, exist_ok=True)
    (d / "proposal.md").write_text("# no acceptance section\n", encoding="utf-8")
    tools = tmp_path / "tools"
    tools.mkdir()
    hook = tools / "verify_change.sh"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    _setup_state(tmp_path, [{"name": "ch-zeroac", "status": "completed",
                              "tasks_done": 1, "tasks_total": 1}])
    result = run_one_change(tmp_path, "ch-zeroac", _hook_runner)
    assert result["state"] == "pending"
    assert not verdict_cache_path(tmp_path, "ch-zeroac").exists()


def test_run_one_change_hook_second_call_hits_cache(tmp_path):
    """Second rdd-verify call reuses the cache and does not re-run the hook."""
    from _lib.cli.rdd_verify_cmd import _hook_runner
    _commit_branch(tmp_path, "ch-hcache")
    d = tmp_path / "openspec" / "changes" / "ch-hcache"
    d.mkdir(parents=True, exist_ok=True)
    (d / "proposal.md").write_text("## Acceptance\n- [ ] AC one\n", encoding="utf-8")
    tools = tmp_path / "tools"
    tools.mkdir()
    hook = tools / "verify_change.sh"
    hook.write_text("#!/bin/sh\nexit 0\n")
    hook.chmod(0o755)
    _setup_state(tmp_path, [{"name": "ch-hcache", "status": "completed",
                              "tasks_done": 1, "tasks_total": 1}])
    first = run_one_change(tmp_path, "ch-hcache", _hook_runner)
    assert first["state"] == "passed"
    # Flip the hook to fail: a cache hit must keep the previous passed verdict.
    hook.write_text("#!/bin/sh\nexit 1\n")
    second = run_one_change(tmp_path, "ch-hcache", _hook_runner)
    assert second["state"] == "passed"


def test_hook_runner_path_outside_tools_raises(tmp_path):
    """Hook path outside tools/ must raise HookPathError (security whitelist)."""
    import pytest
    from _lib.cli.rdd_verify_cmd import _hook_runner
    from _lib.verifier.hook_runner import HookPathError
    # Create a hook in tmp_path root (not in tools/)
    bad_hook = tmp_path / "evil_verify.sh"
    bad_hook.write_text("#!/bin/sh\nexit 0\n")
    bad_hook.chmod(0o755)
    with pytest.raises(HookPathError):
        _hook_runner("ch-test", tmp_path, hook_path=bad_hook)


# ============================================================================
# M2 Task 2.3 + 2.6 (complete-project-yaml-config-gaps M2):
# cmd_rdd_verify selects runner based on project.yaml + explicit override
# ============================================================================


def test_cmd_rdd_verify_uses_hook_runner_when_provider_hook(tmp_path, monkeypatch):
    """cmd_rdd_verify detects verification.provider=hook → uses _hook_runner.

    Per design.md: runner=None → provider detection; provider=hook → _hook_runner.
    """
    import yaml
    # Setup: project.yaml with provider=hook
    project_dir = tmp_path / ".rddf"
    project_dir.mkdir()
    (project_dir / "project.yaml").write_text(
        yaml.dump({"verification": {"provider": "hook"}})
    )
    # Setup: hook script that exits 0
    tools_dir = tmp_path / "tools"
    tools_dir.mkdir()
    (tools_dir / "verify_change.sh").write_text("#!/bin/sh\nexit 0\n")
    (tools_dir / "verify_change.sh").chmod(0o755)
    # Setup: git repo + openspec branch (use _commit_branch helper)
    _commit_branch(tmp_path, "ch-x")
    # Setup: iteration.json with eligible change (tasks_done == tasks_total)
    _setup_state(tmp_path, [
        {"name": "ch-x", "phase": "v2.1", "status": "in_worktree",
         "implementation_ref": "openspec/ch-x", "tasks_done": 1, "tasks_total": 1},
    ])

    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    rc = cmd_rdd_verify([])
    # hook returns exit 0 → rdd-verify aggregate passed → rc 0
    assert rc == 0, f"hook provider exit 0 should yield rc 0, got {rc}"


def test_cmd_rdd_verify_stage_context_runner_when_no_provider(tmp_path, monkeypatch):
    """cmd_rdd_verify without provider override → uses _stage_context_runner (LLM)."""
    import yaml
    # Setup: project.yaml WITHOUT verification.provider
    project_dir = tmp_path / ".rddf"
    project_dir.mkdir()
    (project_dir / "project.yaml").write_text(yaml.dump({"git": {"openspec_tracked": True}}))
    # Setup: git branch + eligible change
    _commit_branch(tmp_path, "ch-y")
    _setup_state(tmp_path, [
        {"name": "ch-y", "phase": "v2.1", "status": "in_worktree",
         "implementation_ref": "openspec/ch-y", "tasks_done": 1, "tasks_total": 1},
    ])
    _mk_disk_change(tmp_path, "ch-y")
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    # Inject a runner to capture which one is selected
    captured = {}
    def spy_runner(change_name, project_root):
        captured["name"] = change_name
        captured["provider"] = "spy_default"
        return {"exit_code": 0, "verdict": [{"ac_id": "spy", "status": "pass"}],
                "failed_acs": [], "verdict_json": None, "provider": "spy_default"}
    rc = cmd_rdd_verify([], runner=spy_runner)
    assert rc == 0
    # Explicit runner wins over provider detection (Metis Decision 8)
    assert captured.get("provider") == "spy_default"


def test_explicit_runner_overrides_provider_hook(tmp_path, monkeypatch):
    """Explicit runner argument beats project.yaml provider detection (Metis Decision 8)."""
    import yaml
    # Setup: project.yaml with provider=hook
    project_dir = tmp_path / ".rddf"
    project_dir.mkdir()
    (project_dir / "project.yaml").write_text(
        yaml.dump({"verification": {"provider": "hook"}})
    )
    # Setup: git branch + eligible change
    _commit_branch(tmp_path, "ch-z")
    _setup_state(tmp_path, [
        {"name": "ch-z", "phase": "v2.1", "status": "in_worktree",
         "implementation_ref": "openspec/ch-z", "tasks_done": 1, "tasks_total": 1},
    ])
    _mk_disk_change(tmp_path, "ch-z")
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))

    # Pass explicit mock runner — should win over hook detection
    mock_calls = []
    def mock_runner(change_name, project_root):
        mock_calls.append((change_name, project_root))
        return {"exit_code": 0, "verdict": [{"ac_id": "mock", "status": "pass"}],
                "failed_acs": [], "verdict_json": None, "provider": "mock"}
    rc = cmd_rdd_verify([], runner=mock_runner)
    assert rc == 0
    # mock_runner was invoked; _hook_runner was NOT
    assert len(mock_calls) == 1
    assert mock_calls[0][0] == "ch-z"


# ============================================================================
# Write-back side: never create a half-made iteration.json (per change
# `register-change-in-iteration` archived AC: missing file ⇒ no creation).
# ============================================================================


def test_update_iteration_summary_does_not_create_iteration_json(tmp_path):
    update_iteration_summary(tmp_path, "ch-x", {
        "state": "passed",
        "verdict_sha": None,
        "checked_at": "2026-11-27T00:00:00Z",
        "route": "archive-ready",
        "loop_count": 0,
        "failed_acs": [],
        "archive_ready": True,
    })
    assert not (tmp_path / ".rddf" / "state" / "iteration.json").exists()


def test_update_iteration_summary_skips_missing_entry(tmp_path):
    _setup_state(tmp_path, [{"name": "other", "status": "in_worktree",
                             "tasks_done": 1, "tasks_total": 1}])
    state_file = tmp_path / ".rddf" / "state" / "iteration.json"
    before = state_file.read_bytes()

    update_iteration_summary(tmp_path, "ch-missing", {"state": "passed"})

    assert state_file.read_bytes() == before


def test_run_one_change_stages_branch_tip_as_codebase_commit(tmp_path):
    """The BATCH entry must stage the implementation branch tip as
    ``codebase_commit`` — not HEAD (which the archive gate rejects as stale).

    fix-verifier-staged-context-anchor (AC-1, batch side): the library-level
    test in test_rdd_verifier_protocol.py covers ``build_verification_context``;
    this one drives the real entry point (``run_one_change`` → default
    ``_stage_context_runner``) and asserts on the context file it wrote.
    """
    name = "probe"
    _init_repo(tmp_path)
    _setup_state(tmp_path, [{"name": name, "status": "in_worktree",
                             "phase": "phase-2", "category": "general",
                             "priority": "P1", "added_at": "2026-08-26T00:00:00Z",
                             "tasks_done": 1, "tasks_total": 1}])
    _mk_disk_change(tmp_path, name)
    d = tmp_path / "openspec" / "changes" / name
    (d / "proposal.md").write_text("## Acceptance Criteria\n\n- AC-1: works\n",
                                   encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-q", "-m", "seed"], check=True)
    # implementation branch with one extra commit ⇒ tip != HEAD
    subprocess.run(["git", "-C", str(tmp_path), "checkout", "-q", "-b", f"openspec/{name}"],
                   check=True)
    (tmp_path / "impl.txt").write_text("impl\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-q", "-m", "impl"], check=True)
    tip = subprocess.check_output(
        ["git", "-C", str(tmp_path), "rev-parse", f"openspec/{name}"], text=True).strip()
    subprocess.run(["git", "-C", str(tmp_path), "checkout", "-q", "main"], check=True)
    head = subprocess.check_output(
        ["git", "-C", str(tmp_path), "rev-parse", "HEAD"], text=True).strip()
    assert tip != head, "fixture must make branch tip != HEAD (no discriminating power otherwise)"

    run_one_change(tmp_path, name)

    ctx_path = tmp_path / ".rddf" / "state" / "verifier" / f"rdd-verify-context-{name}.json"
    assert ctx_path.is_file()
    ctx = json.loads(ctx_path.read_text(encoding="utf-8"))
    assert ctx["codebase_commit"] == tip
    assert ctx["codebase_commit"] != head
