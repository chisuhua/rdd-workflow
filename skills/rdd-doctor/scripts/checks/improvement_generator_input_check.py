"""Cat: improvement-generator-input — improvements missing P0 generator input sections (advisory).

Advisory only: this category NEVER emits CRITICAL and never fails a blocking gate
(registered under ``_GATES["advisory"]``). It scans ``.rddf/improvements/*.md`` and
reports, per improvement, the generator input segments that are missing or blank
(judged with the same single-source contract as the P0 generator:
``_lib/improvement_section_contract.py::missing_generator_input_segments``).

Output shape:
  - one WARNING Finding per improvement that lacks one or more segments
    (``snippet`` names the missing segments);
  - one INFO summary Finding: per-segment missing counts + the name list +
    the confirmation timestamp (UTC date of this run).
No ``.rddf/improvements/`` directory => no findings (and no exception).
"""
from __future__ import annotations

import datetime
import os
import sys
from pathlib import Path
from typing import List

from doctor_render import Finding, Severity

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from _lib.improvement_section_contract import (  # noqa: E402
    GENERATOR_INPUT_CANDIDATES,
    missing_generator_input_segments,
)


def run(project_root: Path | None = None) -> List[Finding]:
    if project_root is None:
        project_root = Path(os.environ.get("RDDF_PROJECT_ROOT", "."))

    impr_dir = project_root / ".rddf" / "improvements"
    if not impr_dir.is_dir():
        return []

    findings: List[Finding] = []
    missing_names: list[str] = []
    per_segment: dict[str, int] = {seg: 0 for seg in GENERATOR_INPUT_CANDIDATES}
    total = 0

    for f in sorted(impr_dir.glob("*.md")):
        if not f.is_file():
            continue
        total += 1
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        missing = missing_generator_input_segments(text)
        if not missing:
            continue
        rel = str(f.relative_to(project_root))
        missing_names.append(f.stem)
        for seg in missing:
            per_segment[seg] += 1
        findings.append(Finding(
            severity=Severity.WARNING,
            category="improvement-generator-input",
            file=rel,
            line=None,
            snippet="missing generator input segment(s): " + ", ".join(missing),
            fix_hint=(
                "补齐缺失段（候选标题："
                + "; ".join(
                    f"{seg}={' / '.join(GENERATOR_INPUT_CANDIDATES[seg])}"
                    for seg in missing
                )
                + "）；存量仅提示，不由本检查改写"
            ),
        ))

    if findings:
        today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        counts = ", ".join(f"{seg}={n}" for seg, n in per_segment.items())
        findings.append(Finding(
            severity=Severity.INFO,
            category="improvement-generator-input",
            file=".rddf/improvements",
            line=None,
            snippet=(
                f"确认时点 {today}: {len(missing_names)}/{total} 份 improvement "
                f"缺生成器输入段；分段计数: {counts}；名单: {', '.join(missing_names)}"
            ),
            fix_hint="no action required; informational summary",
        ))
    return findings
