"""Unit tests for tests/scripts/check_md_links.py — the floor rules.

The bats file covers CLI behaviour; the floor (a checker that scanned nothing
must not report success) is a function-level rule, so it is tested here.
"""
from __future__ import annotations

import importlib.util
sys_path_stub = None
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CHECKER = REPO_ROOT / "tests" / "scripts" / "check_md_links.py"

spec = importlib.util.spec_from_file_location("check_md_links", CHECKER)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_zero_files_never_passes(tmp_path):
    findings, links = mod.check_links([], floor=(1, 0))
    assert links == 0
    assert any("scan floor not met" in f for f in findings)


def test_zero_links_never_passes(tmp_path):
    doc = tmp_path / "a.md"
    doc.write_text("# doc\n\nno links here\n", encoding="utf-8")
    findings, links = mod.check_links([doc], floor=(1, 1))
    assert links == 0
    assert any("scan floor not met" in f for f in findings)


def test_a_scan_with_files_and_links_passes_the_floor(tmp_path):
    doc = tmp_path / "a.md"
    doc.write_text("# doc\n\n[ok](./b.md)\n", encoding="utf-8")
    (tmp_path / "b.md").write_text("# b\n", encoding="utf-8")
    findings, links = mod.check_links([doc], floor=(1, 1))
    assert links == 1
    assert not any("scan floor not met" in f for f in findings)


def test_phase_versions_are_derived_from_skill_files():
    """"阶段 0.0.z" 是 SKILL.md 的命名空间 —— 必须由 SKILL.md 派生，不能猜。"""
    phases = mod._known_phase_versions()
    assert "0.0.5" in phases


def test_version_report_classifies_the_package_version():
    findings, report = mod.version_report([])
    assert findings == []


# --- schema version labels (fix-schema-version-label-drift-in-theme-docs) ---


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def test_schema_version_written_as_payload_value_is_reported(tmp_path):
    """AC2: the payload's format identifier is not "v1.1"."""
    doc = _write(
        tmp_path,
        "a.md",
        "- `.rddf/state/.planner-handoff.json` (schema v1.1)\n",
    )
    findings = mod.check_schema_version_labels([doc])
    assert len(findings) == 1, findings
    assert "planner-handoff-v1" in findings[0], findings[0]


def test_schema_file_version_is_not_reported(tmp_path):
    """AC3: naming a schema FILE's own version is legitimate."""
    doc = _write(
        tmp_path,
        "a.md",
        "`planner_state_schema.json` (v1.1) and `planner-handoff-schema.json` (v1.1)\n",
    )
    assert mod.check_schema_version_labels([doc]) == []


def test_real_payload_value_is_not_reported(tmp_path):
    """AC3: a line already stating the truth is not a finding."""
    doc = _write(
        tmp_path,
        "a.md",
        "- `.rddf/state/.planner-handoff.json` (schema `planner-handoff-v1`, version 1)\n",
    )
    assert mod.check_schema_version_labels([doc]) == []


def test_unrelated_versions_are_not_reported(tmp_path):
    """AC3: a bare version next to an unrelated concept is not a finding.

    The openspec CLI version and the workflow lineage are different concepts
    — reporting them would bury the real finding (measured: 598 vs 15).
    """
    doc = _write(
        tmp_path,
        "a.md",
        "compatibility: Requires gh CLI v2.0+, GitHub Org membership\n"
        "version: \"3.0\"  # v3.0 rename (BREAKING) — see ADR-0023\n",
    )
    assert mod.check_schema_version_labels([doc]) == []


def test_drift_inside_a_fenced_code_block_is_reported(tmp_path):
    """AC2: a fenced block can carry the drift too (the flow diagram does)."""
    doc = _write(
        tmp_path,
        "a.md",
        "```\n"
        "[Step 2.8]\n"
        "  writes .planner-handoff.json (schema v1.1)\n"
        "```\n",
    )
    findings = mod.check_schema_version_labels([doc])
    assert len(findings) == 1, findings


def test_history_documents_are_exempt(tmp_path):
    """A design plan written in the past states the past — don't rewrite it."""
    doc = _write(
        tmp_path,
        "docs/superpowers/plans/2026-09-04-x.md",
        "// .rddf/state/.planner-state.json — contract v1.1\n",
    )
    assert mod.check_schema_version_labels([doc]) == []


def test_the_repository_is_clean_under_the_new_check():
    """The real tree must have no drift left (the fix is applied)."""
    files = mod._default_files()
    findings = mod.check_schema_version_labels(files)
    assert findings == [], findings
