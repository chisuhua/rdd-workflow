"""align-gate-at-archive (ADR-0068 D2/D3/D6/D7) — unit coverage."""
from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]


def _write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _change_root(tmp_path: Path, *, design: str | None = None,
                 tasks: str | None = None, proposal: str | None = None) -> Path:
    d = tmp_path / "openspec" / "changes" / "ch-x"
    d.mkdir(parents=True, exist_ok=True)
    if design is not None:
        (d / "design.md").write_text(design, encoding="utf-8")
    if tasks is not None:
        (d / "tasks.md").write_text(tasks, encoding="utf-8")
    if proposal is not None:
        (d / "proposal.md").write_text(proposal, encoding="utf-8")
    return tmp_path


def _adr(root: Path, adr_id: str, body: str) -> None:
    _write(root, f"docs/adr/ADR-{adr_id}-x.md", f"# ADR-{adr_id}\n\n> **状态**: 已采纳\n\n{body}\n")


# ── D7: 0-AC fail-closed + explicit exemption ─────────────────────────────


def test_validate_cache_for_archive_zero_ac_fails_closed(tmp_path: Path) -> None:
    from _lib.cli.rdd_verify_cmd import validate_cache_for_archive
    from _lib.verifier.cache import verdict_cache

    _change_root(tmp_path, proposal="# Proposal\n\n## Why\n\nno acceptance section\n")
    verdict_cache(tmp_path, "ch-x", "sha", [], ran_by="rdd-verifier",
                  verification_state="passed")
    result = validate_cache_for_archive(tmp_path, "ch-x")
    assert result["complete"] is False
    assert any("0 AC" in p for p in result["problems"])


def test_validate_cache_for_archive_explicit_exemption_requires_reason(tmp_path: Path) -> None:
    from _lib.cli.rdd_verify_cmd import validate_cache_for_archive
    from _lib.verifier.cache import verdict_cache

    _change_root(tmp_path, proposal="# Proposal\n\n## Why\n\nno acceptance section\n")

    verdict_cache(tmp_path, "ch-x", "sha", [], ran_by="rdd-verifier",
                  verification_state="passed", ac_source="none", ac_source_reason="")
    assert validate_cache_for_archive(tmp_path, "ch-x")["complete"] is False

    verdict_cache(tmp_path, "ch-x", "sha", [], ran_by="rdd-verifier",
                  verification_state="passed", ac_source="none",
                  ac_source_reason="no AC by design")
    result = validate_cache_for_archive(tmp_path, "ch-x")
    assert result["complete"] is True
    assert result["ac_exemption_reason"] == "no AC by design"


def _git_project(tmp_path: Path, change: str) -> Path:
    subprocess.run(["git", "init", "-q", "."], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=tmp_path, check=True)
    _write(tmp_path, ".marker", "x\n")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=tmp_path, check=True)
    subprocess.run(["git", "branch", f"openspec/{change}"], cwd=tmp_path, check=True)
    return tmp_path


def test_run_one_change_zero_ac_is_pending_not_archive_ready(tmp_path: Path) -> None:
    from _lib.cli.rdd_verify_cmd import run_one_change

    _git_project(tmp_path, "ch-noac")
    _change_root(tmp_path, tasks="- [x] task\n",
                 proposal="# Proposal\n\n## Why\n\nno acceptance here\n")
    result = run_one_change(tmp_path, "ch-noac")
    assert result["archive_ready"] is False
    assert result["state"] == "pending"


def test_schema_v2_cache_stays_readable_v1_unknown_rejected(tmp_path: Path) -> None:
    from _lib.verifier.cache import read_verdict_cache, verdict_cache_path

    p = verdict_cache_path(tmp_path, "ch-v2")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"schema_version": 2, "change": "ch-v2",
                             "codebase_commit": "sha", "verdict": []}))
    doc = read_verdict_cache(tmp_path, "ch-v2")
    assert doc is not None and doc["schema_version"] == 2

    p.write_text(json.dumps({"schema_version": 1, "change": "ch-v2",
                             "codebase_commit": "sha", "verdict": []}))
    assert read_verdict_cache(tmp_path, "ch-v2") is None
    p.write_text(json.dumps({"schema_version": 99, "change": "ch-v2",
                             "codebase_commit": "sha", "verdict": []}))
    assert read_verdict_cache(tmp_path, "ch-v2") is None


# ── D6: mapping closure ───────────────────────────────────────────────────


def test_missing_verification_chapter_signal(tmp_path: Path) -> None:
    from _lib.change_alignment import adr_verification_findings

    _change_root(tmp_path, design="依据 ADR-0001。\n")
    _adr(tmp_path, "0001", "## Context\n\nbody\n")
    signals = adr_verification_findings(str(tmp_path), "ch-x")
    assert signals["missing_verification"] == ["ADR-0001"]
    assert signals["unmapped_verification"] == []


def test_unmapped_verification_signal_independent_of_missing(tmp_path: Path) -> None:
    from _lib.change_alignment import adr_verification_findings

    _change_root(tmp_path, design="依据 ADR-0001。\n")
    _adr(tmp_path, "0001", "## Verification\n\n- [ ] 略\n")
    signals = adr_verification_findings(str(tmp_path), "ch-x")
    assert signals["missing_verification"] == []
    assert signals["unmapped_verification"] == ["ADR-0001"]


def test_mapping_token_and_reverse_annotation_clear_unmapped(tmp_path: Path) -> None:
    from _lib.change_alignment import adr_verification_findings

    _change_root(tmp_path, design="依据 ADR-0001。\n")
    _adr(tmp_path, "0001", "## Verification\n\n- [ ] V-1 判据 —— AC 映射 → AC-1\n")
    assert adr_verification_findings(str(tmp_path), "ch-x")["unmapped_verification"] == []

    _adr(tmp_path, "0001", "## Verification\n\n- [ ] V-1 判据\n")
    _change_root(tmp_path, design="依据 ADR-0001。\n",
                 proposal="## Acceptance\n\n- [ ] AC-1 对应 ADR-0001 V-1\n")
    assert adr_verification_findings(str(tmp_path), "ch-x")["unmapped_verification"] == []


def test_parse_acs_count_unchanged_by_adr_content(tmp_path: Path) -> None:
    from _lib.change_alignment import adr_verification_findings
    from _lib.verifier.protocol import parse_acs

    proposal = _write(tmp_path, "openspec/changes/ch-x/proposal.md",
                      "## Acceptance\n\n- [ ] AC-1 real criterion\n")
    _write(tmp_path, "openspec/changes/ch-x/design.md", "依据 ADR-0001。\n")
    before = len(parse_acs(proposal))
    _adr(tmp_path, "0001", "## Verification\n\n- [ ] 略\n")
    adr_verification_findings(str(tmp_path), "ch-x")
    assert len(parse_acs(proposal)) == before == 1


def test_unmapped_verification_not_in_shape_judgement() -> None:
    from _lib.arch_quality_gate import adr_shape_findings

    findings = adr_shape_findings({"project_root": str(REPO_ROOT)})
    assert not any(f.signal == "unmapped_verification" for f in findings)
    baseline = (REPO_ROOT / "docs" / "adr" / ".adr-shape-baseline.json").read_text(
        encoding="utf-8"
    )
    assert "unmapped_verification" not in baseline


# ── D3: skipped three-state + strict escalation + stderr notice ───────────


def test_missing_input_is_skipped_warning_by_default(tmp_path: Path) -> None:
    from _lib.change_alignment import ChangeAlignmentReport

    _change_root(tmp_path)  # no design.md / tasks.md
    report = ChangeAlignmentReport.verify(str(tmp_path), "ch-x")
    assert report.passed is True
    assert "change_adr_refs_valid" in report.warnings
    assert report.detail["change_adr_refs_valid"]["severity"] == "skipped"
    assert report.failed_checks == []


def test_missing_input_blocks_under_strict_change_gate(tmp_path: Path, monkeypatch) -> None:
    from _lib.change_alignment import ChangeAlignmentReport

    monkeypatch.setenv("STRICT_CHANGE_GATE", "yes")
    _change_root(tmp_path)
    report = ChangeAlignmentReport.verify(str(tmp_path), "ch-x")
    assert report.passed is False
    assert "change_adr_refs_valid" in report.failed_checks


def test_alignment_helper_prints_citation_empty(tmp_path: Path, capsys,
                                                monkeypatch) -> None:
    from _lib.cli.archive_alignment_cmd import run_alignment_gate

    monkeypatch.delenv("STRICT_CHANGE_GATE", raising=False)
    _change_root(tmp_path)
    rc = run_alignment_gate(str(tmp_path), "ch-x")
    captured = capsys.readouterr()
    assert rc == 0
    assert "引用为空" in captured.err

    monkeypatch.setenv("STRICT_CHANGE_GATE", "yes")
    rc2 = run_alignment_gate(str(tmp_path), "ch-x")
    capsys.readouterr()
    assert rc2 == 1


# ── D2 wiring order ───────────────────────────────────────────────────────


def test_alignment_call_precedes_force_early_return_in_archive_sh() -> None:
    lines = (REPO_ROOT / "_lib" / "archive.sh").read_text(encoding="utf-8").splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("archive_gate_check() {"))
    call_line = next(
        i for i, l in enumerate(lines[start:], start)
        if 'archive_alignment_gate "$tasks_root" "$change_name"' in l
    )
    force_line = next(
        i for i, l in enumerate(lines[start:], start)
        if 'FORCE_ARCHIVE_INCOMPLETE:-no' in l
    )
    assert call_line < force_line


# ── fix-archive-warning-signal-truth AC-1: skipped notice names the missing input ──

_MISSING_LABELED = {"change_adr_refs_valid", "change_no_contradiction",
                    "adr_verification_mapping"}


def test_alignment_helper_names_missing_design_md_only(tmp_path, capsys, monkeypatch):
    from _lib.cli.archive_alignment_cmd import run_alignment_gate

    monkeypatch.delenv("STRICT_CHANGE_GATE", raising=False)
    _change_root(tmp_path, tasks="- [ ] t\n")  # design.md 缺、tasks.md 在
    rc = run_alignment_gate(str(tmp_path), "ch-x")
    err = capsys.readouterr().err
    assert rc == 0
    assert "引用为空" in err
    assert "design.md" in err
    assert "tasks.md" not in err            # 只缺 design.md ⇒ 不得提 tasks.md
    assert "missing design.md / tasks.md" not in err  # 合并文案已废止
    for name in _MISSING_LABELED:
        assert name in err


def test_alignment_helper_names_missing_tasks_md(tmp_path, capsys, monkeypatch):
    from _lib.cli.archive_alignment_cmd import run_alignment_gate

    monkeypatch.delenv("STRICT_CHANGE_GATE", raising=False)
    _change_root(tmp_path, design="# 设计\n")  # tasks.md 缺
    rc = run_alignment_gate(str(tmp_path), "ch-x")
    err = capsys.readouterr().err
    assert rc == 0
    assert "tasks.md" in err
    assert "change_task_traceability" in err
    assert "missing design.md / tasks.md" not in err


def test_alignment_helper_no_skipped_line_when_inputs_present(tmp_path, capsys, monkeypatch):
    from _lib.cli.archive_alignment_cmd import run_alignment_gate

    monkeypatch.delenv("STRICT_CHANGE_GATE", raising=False)
    _change_root(tmp_path, design="# 设计（无 ADR 引用）\n", tasks="- [ ] t\n")
    rc = run_alignment_gate(str(tmp_path), "ch-x")
    err = capsys.readouterr().err
    assert rc == 0
    assert "skipped" not in err
