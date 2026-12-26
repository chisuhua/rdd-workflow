"""rdd-doctor category: `deferral-registration`.

A deferral ("本次不做 / 另案立项") closes work legitimately — but only when it
names where the deferred debt lives. Without a registration target the defect
has no debt entry and can be deferred forever (measured: two defects recurred
twice after being closed with「另案」and never got an improvement file).

This category reports every deferral wording in the project's **active**
documents that carries no target:

    另案                      ← reported (no debt entry)
    另案（已登记：fix-foo）    ← OK (the debt is an improvement)
    另案（backlog：主题）      ← OK (the debt is a backlog placeholder)
    另案 `fix-foo`            ← OK (inline slug resolving to a real improvement)

Scope: **documents only** (``.rddf/improvements/**`` / ``.rddf/reviews/**``).
Source comments are the ``review-debt`` category's business — the two surfaces
must not report the same thing.

Terminal / historical documents (an improvement whose ``状态`` classifies
terminal via ``classify_improvement_status``, an explicit ``已推迟``, or
anything under ``.rddf/reviews/**``) are NOT warnings: their historical
deferrals are surfaced as ONE INFO summary pointing at the project-local
census document (``<project_root>/docs/audit/deferral-registration-census-
<date>.md``, resolved per audited project) so the debt is never silently
dropped.

Existing noise is registered once in ``.rddf/deferral-exemptions.txt`` (an
auditable ledger, not a silent ignore). An exemption that no longer matches is
reported as「可清理」so the list cannot rot unnoticed.

Severity: WARNING (action: add the registration target, or remove the
exemption entry); INFO for the terminal-document census summary.
"""
from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from doctor_render import Finding, Severity  # noqa: E402
from _lib.deferral_registration import (  # noqa: E402
    EXEMPTIONS_FILE,
    load_exemptions,
    scan_project,
    scan_terminal_findings,
    stale_exemptions,
)

_CATEGORY = "deferral-registration"
#: Where the project-local census document lives (relative to project_root).
_CENSUS_DIR = "docs/audit"
_CENSUS_NAME_RE = re.compile(r"^deferral-registration-census-(\d{4}-\d{2}-\d{2})\.md$")
_GENERATOR_CMD = (
    "python3 ~/.agents/skills/rdd-doctor/scripts/gen_deferral_census.py "
    "--project-root ."
)


def resolve_census_doc(project_root: str | Path) -> str | None:
    """Return the project-local census doc (posix relpath), or None.

    Strict ISO-date file name; the latest date wins. Never raises: any
    unreadable / malformed ``docs/audit`` is treated as "no census yet".
    """
    try:
        audit = Path(project_root) / _CENSUS_DIR
        if not audit.is_dir():
            return None
        dated: list[tuple[str, str]] = []
        for child in audit.iterdir():
            m = _CENSUS_NAME_RE.match(child.name)
            if m is None or not child.is_file():
                continue
            try:
                date.fromisoformat(m.group(1))
            except ValueError:
                continue
            dated.append((m.group(1), child.name))
        if not dated:
            return None
        return f"{_CENSUS_DIR}/{max(dated)[1]}"
    except OSError:
        return None


def run(project_root: str) -> list[Finding]:
    """Return findings for the `deferral-registration` category. Never raises."""
    try:
        exemptions = load_exemptions(project_root)
        findings = []
        for item in scan_project(project_root, exemptions):
            findings.append(
                Finding(
                    severity=Severity.WARNING,
                    category=_CATEGORY,
                    file=item.path,
                    line=item.line,
                    snippet=item.excerpt[:60],
                    fix_hint=(
                        f"deferral 「{item.phrase}」 没有登记目标 ⇒ 补"
                        f"「另案（已登记：<slug>）」或「另案（backlog：<topic>）」"
                    ),
                )
            )
        for rel in stale_exemptions(project_root, exemptions):
            findings.append(
                Finding(
                    severity=Severity.WARNING,
                    category=_CATEGORY,
                    file=EXEMPTIONS_FILE,
                    line=None,
                    snippet=rel,
                    fix_hint=f"豁免条目已不再命中 —— 可清理：从清单删除 {rel}",
                )
            )
        terminal_items = scan_terminal_findings(project_root, exemptions)
        if terminal_items:
            rel = resolve_census_doc(project_root)
            if rel is not None:
                file_field = rel
                hint = (
                    f"历史欠账清单见 {rel}（供 planner 决定是否补载体；"
                    "更新用 gen_deferral_census.py 重生成）"
                )
            else:
                file_field = _CENSUS_DIR
                hint = f"本仓尚无普查清单 —— 生成：{_GENERATOR_CMD}"
            findings.append(
                Finding(
                    severity=Severity.INFO,
                    category=_CATEGORY,
                    file=file_field,
                    line=None,
                    snippet=(
                        f"count={len(terminal_items)} terminal/historical "
                        "deferrals (census)"
                    ),
                    fix_hint=hint,
                )
            )
        return findings
    except Exception as exc:  # noqa: BLE001 — a diagnostic must never crash doctor
        return [
            Finding(
                severity=Severity.WARNING,
                category=_CATEGORY,
                file=EXEMPTIONS_FILE,
                line=None,
                snippet=str(exc)[:80],
                fix_hint="deferral-registration 检查失败",
            )
        ]
