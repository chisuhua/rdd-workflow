#!/usr/bin/env python3
"""Report 待审 drafts in the active proposal pool that miss P0 generator inputs.

Read-only reminder for ``add-improve``: scans ``.rddf/improvement-suggestions.md``
for rows whose status column is ``待审`` and checks each linked improvement
against the single-source generator input contract
(``_lib/improvement_section_contract.py::missing_generator_input_segments``).

Prints one line per incomplete draft naming the missing segments and their
accepted titles. Never writes any file. Exit code is always 0 (advisory).
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from _lib.improvement_section_contract import (  # noqa: E402
    GENERATOR_INPUT_CANDIDATES,
    missing_generator_input_segments,
)

_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def _pending_links(suggestions_file: Path) -> list[str]:
    """Return link targets whose row status column is exactly ``待审``."""
    links: list[str] = []
    try:
        lines = suggestions_file.read_text(encoding="utf-8").splitlines()
    except OSError:
        return links
    for line in lines:
        if not line.startswith("|"):
            continue
        parts = line.rsplit("|", 2)
        if len(parts) < 3:
            continue
        status = parts[1].strip()
        if status != "待审":
            continue
        m = _LINK_RE.search(parts[0])
        if m:
            links.append(m.group(1))
    return links


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="check_pending_drafts")
    parser.add_argument(
        "--project-root",
        default=os.environ.get("PROJECT_ROOT", "."),
        help="project root (default: $PROJECT_ROOT or cwd)",
    )
    args = parser.parse_args(argv)
    project_root = Path(args.project_root).resolve()
    rddf_dir = project_root / ".rddf"
    suggestions = rddf_dir / "improvement-suggestions.md"
    if not suggestions.is_file():
        return 0

    for link in _pending_links(suggestions):
        draft = (rddf_dir / link).resolve()
        if not draft.is_file():
            continue
        try:
            text = draft.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        missing = missing_generator_input_segments(text)
        if not missing:
            continue
        detail = "; ".join(
            f"{seg}（可接受标题：{' / '.join(GENERATOR_INPUT_CANDIDATES[seg])}）"
            for seg in missing
        )
        print(f"⚠️ 待审稿缺生成器输入段: {draft.stem} — 缺 {', '.join(missing)} | {detail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
