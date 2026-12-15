"""ai-context-bootstrap check — detect Layer 0 deployment status.

Checks whether the project has rdd-workflow Layer 0 protocol blocks deployed
in its AI configuration files (AGENTS.md, .cursorrules, CLAUDE.md, etc.).

This is a standalone check (no _lib dependency) — it calls the same
detection logic that `rddf setup ai-context` uses.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import List

from doctor_render import Finding, Severity


# Sentinel markers — must match the SSOT template.
_SENTINEL_START = "<!-- RDD-WORKFLOW-CORE-USAGE-START -->"

# AI config file detection order (per ADR-0052).
_AI_CONFIG_FILES = [
    "AGENTS.md",
    ".cursorrules",
    "CLAUDE.md",
    ".clinerules",
    ".continue/rules/*.md",
    ".github/copilot-instructions.md",
]


def _detect_config_files(project_root: Path) -> list[Path]:
    """Return ordered list of existing AI config files."""
    found: list[Path] = []
    for pattern in _AI_CONFIG_FILES:
        full_pattern = project_root / pattern
        if "*" in str(full_pattern):
            matches = sorted(project_root.glob(pattern))
            found.extend(m for m in matches if m.is_file())
        else:
            if full_pattern.is_file():
                found.append(full_pattern)
    return found


def _has_sentinel(content: str) -> bool:
    return _SENTINEL_START in content


_AI_CONTEXT_SWITCH = ("doctor", "ai_context")
_FIX_HINT_BOTH_PATHS = (
    "运行 `rddf setup ai-context` 部署 Layer 0 协议块；"
    "若本项目显式不使用该机制，可在 `.rddf/project.yaml` 里声明 "
    "`doctor.ai_context.layer0: disabled`（必须带非空 reason）。"
)


def _read_ai_context_config(project_root: Path) -> tuple[str, str | None]:
    """Read ``doctor.ai_context`` from project.yaml.

    Returns ``(state, reason)`` where state is one of:
      - ``default``  — no switch (or disabled without a usable reason: AC-2)
      - ``disabled`` — ``layer0: disabled`` with a non-blank reason
      - ``invalid``  — yaml parse failure / ``layer0`` not in the allowed set
    """
    yaml_file = project_root / ".rddf" / "project.yaml"
    if not yaml_file.is_file():
        return "default", None
    try:
        import yaml

        cfg = yaml.safe_load(yaml_file.read_text(encoding="utf-8")) or {}
    except Exception:
        return "invalid", None
    node = cfg
    for key in _AI_CONTEXT_SWITCH:
        node = node.get(key) if isinstance(node, dict) else None
        if node is None:
            return "default", None
    if not isinstance(node, dict):
        return "invalid", None
    layer0 = node.get("layer0")
    if layer0 != "disabled":
        return "invalid", None
    reason = node.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        return "default", None
    return "disabled", reason


def run(project_root: Path | None = None) -> List[Finding]:
    """Run ai-context-bootstrap detection.

    Reports:
      - ✅ healthy: Layer 0 block found in at least one config file
      - ⚠️ warn: no config files found, or none has the block
      - 💡 info: block present but no Hub protocol
    """
    if project_root is None:
        project_root = Path(os.environ.get("RDDF_PROJECT_ROOT", "."))

    findings: List[Finding] = []
    config_files = _detect_config_files(project_root)
    cfg_state, _cfg_reason = _read_ai_context_config(project_root)

    if not config_files:
        findings.append(Finding(
            severity=Severity.WARNING,
            category="ai-context-bootstrap",
            file="(repo-wide)",
            line=None,
            snippet="未找到 AI 配置文件（AGENTS.md 等）。Layer 0 未部署。",
            fix_hint=_FIX_HINT_BOTH_PATHS,
        ))
        if cfg_state == "invalid":
            findings.append(Finding(
                severity=Severity.WARNING,
                category="ai-context-bootstrap",
                file=".rddf/project.yaml",
                line=None,
                snippet="AI 上下文配置非法：doctor.ai_context.layer0 只允许 'disabled'（且 reason 必填）",
                fix_hint="修正 .rddf/project.yaml 的 doctor.ai_context 配置，或删除它恢复默认行为。",
            ))
        return findings

    deployed_count = 0
    for cfg in config_files:
        content = cfg.read_text(encoding="utf-8", errors="replace")
        if _has_sentinel(content):
            deployed_count += 1

    if deployed_count == 0:
        files_list = ", ".join(str(c.relative_to(project_root)) for c in config_files)
        if cfg_state == "disabled":
            pass  # explicit per-repo opt-out with a reason (AC-1)
        else:
            findings.append(Finding(
                severity=Severity.WARNING,
                category="ai-context-bootstrap",
                file="(repo-wide)",
                line=None,
                snippet=(
                    f"找到 {len(config_files)} 个 AI 配置文件但均无 Layer 0 块: {files_list}"
                ),
                fix_hint=_FIX_HINT_BOTH_PATHS,
            ))
        if cfg_state == "invalid":
            findings.append(Finding(
                severity=Severity.WARNING,
                category="ai-context-bootstrap",
                file=".rddf/project.yaml",
                line=None,
                snippet="AI 上下文配置非法：doctor.ai_context.layer0 只允许 'disabled'（且 reason 必填）",
                fix_hint="修正 .rddf/project.yaml 的 doctor.ai_context 配置，或删除它恢复默认行为。",
            ))
    elif deployed_count < len(config_files):
        findings.append(Finding(
            severity=Severity.INFO,
            category="ai-context-bootstrap",
            file="(repo-wide)",
            line=None,
            snippet=(
                f"Layer 0 已部署到 {deployed_count}/{len(config_files)} 个 AI 配置文件"
            ),
            fix_hint=(
                f"运行 `rddf setup ai-context` 部署到剩余文件。"
            ),
        ))
    else:
        # All detected config files have the Layer 0 block — healthy.
        # No findings means exit code 0 (per exit_code_for).
        pass

    return findings