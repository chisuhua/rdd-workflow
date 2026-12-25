"""Check the ``**delta**`` head-field value of every improvement.

An improvement's delta carrier has three legal shapes (ADR-0065):

- ``**delta**: added <capability>`` / ``**delta**: modified <capability>``
- ``**delta**: none`` (an explicit "no delta" declaration)
- the head field **omitted** (also "no delta")

Any other value is **invalid**: the P0 delta generator cannot act on it and
used to refuse with a message naming the *wrong* cause ("missing
``**语义要求**``"). An invalid carrier therefore makes that improvement
**un-startable** ⇒ CRITICAL (this category runs in the blocking `structural`
gate).

For ``added`` / ``modified`` deltas the ``**语义要求**`` carrier is checked too
(ADR-0069): every entry must split into exactly five non-empty fields and no
head line may be empty. A malformed or missing semantic requirement makes P0
fail just as surely ⇒ CRITICAL (``line`` points at the offending head line).

The classification and the semantic-requirement parse are delegated to
``_lib.delta_carrier`` — the single source of truth shared with the generator.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import List

from doctor_render import Finding, Severity

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from _lib.delta_carrier import (  # noqa: E402
    classify_delta_field,
    describe_legal_forms,
    parse_semantic_requirements,
)

_HEAD_FIELD_RE = re.compile(r"^\*\*(?P<key>[^*]+)\*\*\s*[:：]\s*(?P<value>.+?)\s*$", re.MULTILINE)


def _delta_value(text: str) -> str | None:
    for m in _HEAD_FIELD_RE.finditer(text):
        if m.group("key").strip() == "delta":
            return m.group("value").strip()
    return None


def run(project_root: Path | None = None) -> List[Finding]:
    if project_root is None:
        project_root = Path(os.environ.get("RDDF_PROJECT_ROOT", "."))

    impr_dir = project_root / ".rddf" / "improvements"
    if not impr_dir.is_dir():
        return []

    findings: List[Finding] = []
    for f in sorted(impr_dir.glob("*.md")):
        if not f.is_file():
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        value = _delta_value(text)
        kind = classify_delta_field(value)
        rel = str(f.relative_to(project_root))
        if kind == "invalid":
            findings.append(Finding(
                severity=Severity.CRITICAL,
                category="improvement-delta-carrier",
                file=rel,
                line=None,
                snippet=f"illegal **delta** value: {value!r} ⇒ 合法取值：{describe_legal_forms()}",
                fix_hint="改成 `added <capability>` / `modified <capability>` / `none`，或删掉该头行",
            ))
            continue
        if kind not in ("added", "modified"):
            continue
        result = parse_semantic_requirements(text)
        if result.problems:
            first = result.problems[0]
            findings.append(Finding(
                severity=Severity.CRITICAL,
                category="improvement-delta-carrier",
                file=rel,
                line=first.line,
                snippet=(
                    f"malformed **语义要求** carrier: {len(result.problems)} problem(s); "
                    f"first: index={first.index} found={first.found} "
                    f"expected={first.expected} reason={first.reason}"
                ),
                fix_hint=(
                    "每条 **语义要求** 头行按 `|` 切成恰好 5 段且均非空"
                    "（requirement | body | scenario | WHEN | THEN）；字段内不得出现 `|`"
                ),
            ))
        elif not result.requirements:
            line = result.header_lines[0] if result.header_lines else None
            findings.append(Finding(
                severity=Severity.CRITICAL,
                category="improvement-delta-carrier",
                file=rel,
                line=line,
                snippet=(
                    "empty **语义要求** carrier: delta declares added/modified "
                    "but no valid semantic requirement"
                ),
                fix_hint="提供 `**语义要求**: <requirement> | <body> | <scenario> | <WHEN> | <THEN>`",
            ))
    return findings
