"""Tests for ai_context_bootstrap_check — per-repo disabled switch.

add-ai-context-bootstrap-exclusion: `doctor.ai_context: {layer0: disabled, reason: ...}`
in `.rddf/project.yaml` suppresses ONLY the "config files exist but no Layer 0 block"
WARNING branch.
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "skills" / "rdd-doctor" / "scripts"))

import checks.ai_context_bootstrap_check as check  # noqa: E402
from doctor_render import Severity  # noqa: E402


def _write_project_yaml(root: Path, text: str) -> None:
    p = root / ".rddf" / "project.yaml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_disabled_with_reason_suppresses_no_block_warning(tmp_path):
    """AC-1: disabled + non-empty reason ⇒ the 'has files, no block' WARNING is gone."""
    (tmp_path / "AGENTS.md").write_text("contract text\n", encoding="utf-8")
    _write_project_yaml(
        tmp_path,
        'doctor:\n  ai_context:\n    layer0: disabled\n    reason: "AGENTS.md is a contract"\n',
    )
    assert check.run(tmp_path) == []


def test_disabled_does_not_affect_no_config_files_branch(tmp_path):
    """AC-1: the 'no AI config files' WARNING branch is unchanged by the switch."""
    _write_project_yaml(
        tmp_path,
        'doctor:\n  ai_context:\n    layer0: disabled\n    reason: "no ai files here"\n',
    )
    findings = check.run(tmp_path)
    assert len(findings) == 1
    assert findings[0].severity == Severity.WARNING
    assert "未找到" in findings[0].snippet


def test_disabled_without_reason_still_warns(tmp_path):
    """AC-2: disabled with empty/blank/missing reason ⇒ still reported, same category."""
    (tmp_path / "AGENTS.md").write_text("contract text\n", encoding="utf-8")
    for yaml_text in (
        'doctor:\n  ai_context:\n    layer0: disabled\n    reason: ""\n',
        'doctor:\n  ai_context:\n    layer0: disabled\n    reason: "   "\n',
        "doctor:\n  ai_context:\n    layer0: disabled\n",
    ):
        _write_project_yaml(tmp_path, yaml_text)
        findings = check.run(tmp_path)
        assert any(
            f.severity == Severity.WARNING and f.category == "ai-context-bootstrap"
            for f in findings
        ), (yaml_text, findings)


def test_default_unchanged_and_fix_hint_lists_both_paths(tmp_path):
    """AC-3: no config ⇒ same finding; fix_hint names both the setup command and the switch."""
    (tmp_path / "AGENTS.md").write_text("contract text\n", encoding="utf-8")
    findings = check.run(tmp_path)
    assert len(findings) == 1
    f = findings[0]
    assert f.severity == Severity.WARNING
    assert f.category == "ai-context-bootstrap"
    assert "rddf setup ai-context" in f.fix_hint
    assert "doctor.ai_context" in f.fix_hint


def test_invalid_config_fails_closed(tmp_path):
    """AC-4: broken yaml or out-of-range layer0 ⇒ report invalid config, not healthy/disabled."""
    (tmp_path / "AGENTS.md").write_text("contract text\n", encoding="utf-8")

    _write_project_yaml(tmp_path, "doctor: [unclosed\n")
    findings = check.run(tmp_path)
    assert any("配置非法" in f.snippet for f in findings)
    assert any(f.severity == Severity.WARNING for f in findings)

    _write_project_yaml(
        tmp_path,
        'doctor:\n  ai_context:\n    layer0: external\n    reason: "x"\n',
    )
    findings = check.run(tmp_path)
    assert any("配置非法" in f.snippet for f in findings)
    # not suppressed by an invalid value
    assert any("Layer 0" in f.snippet for f in findings)
