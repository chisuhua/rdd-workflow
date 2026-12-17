"""Contract tests for docs/architecture/README.md + skills/rdd-arch/SKILL.md.

The boundary table and the sync wording are the rdd-workflow-side contract.
This test parses the README markdown table structurally (not a full-text
keyword grep) and checks the cross-file invariants listed in the change ACs.
"""
from __future__ import annotations

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
README = PROJECT_ROOT / "docs" / "architecture" / "README.md"
ARCH_SKILL = PROJECT_ROOT / "skills" / "rdd-arch" / "SKILL.md"
PLANNER_SKILL = PROJECT_ROOT / "skills" / "rdd-planner" / "SKILL.md"

REQUIRED_TYPES = ("ADR", "theme doc", "implementation / process artifacts")
_ALIGN_RE = re.compile(r"^:?-{2,}:?$")


def _parse_boundary_table(text: str):
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if re.match(r"^##\s+Document Types and Boundaries\s*$", line):
            start = i + 1
            break
    assert start is not None, "README missing '## Document Types and Boundaries' section"
    rows = []
    for line in lines[start:]:
        if line.startswith("## "):
            break
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if all(_ALIGN_RE.match(c.replace(" ", "")) for c in cells):
            continue
        rows.append(cells)
    assert rows, "boundary table is empty under '## Document Types and Boundaries'"
    return rows[0], rows[1:]


def _section(text: str, heading: str) -> str:
    m = re.search(rf"^##\s+{re.escape(heading)}\s*$", text, re.MULTILINE)
    assert m, f"missing section: ## {heading}"
    rest = text[m.end():]
    nxt = re.search(r"^##\s+", rest, re.MULTILINE)
    return rest[: nxt.start()] if nxt else rest


def test_boundary_table_has_required_types_and_nonempty_cells():
    header, data = _parse_boundary_table(README.read_text(encoding="utf-8"))
    assert header == ["Type", "Location", "Write", "Do not write"], f"unexpected header: {header}"
    by_type = {}
    for row in data:
        assert len(row) == 4, f"boundary table row must have 4 cells: {row}"
        for cell in row:
            assert cell, f"empty cell in boundary table row {row[0]!r}"
        by_type[row[0].strip("`").strip()] = row
    missing = [t for t in REQUIRED_TYPES if t not in by_type]
    assert not missing, f"boundary table missing required type(s): {missing}"

    assert "implementation steps" in by_type["ADR"][3].lower()
    assert "process" in by_type["ADR"][3].lower() and "ledger" in by_type["ADR"][3].lower()
    assert "decision rationale" in by_type["theme doc"][3].lower()
    assert "decision record" in by_type["implementation / process artifacts"][3].lower()


def test_theme_doc_intro_rewritten():
    text = README.read_text(encoding="utf-8")
    intro = text.split("\n## ", 1)[0]
    assert "intent + trade-offs" not in intro, \
        "README intro still claims theme docs explain intent + trade-offs"
    assert "Decision rationale and alternatives belong to the ADRs" in intro


def test_update_convention_sync_strength_and_triggers():
    section = _section(README.read_text(encoding="utf-8"), "Update Convention")
    assert re.search(r"\bmust\b", section), "Update Convention must keep 'must'"
    low = section.lower()
    for kw in ("new adr", "status", "supersede", "skill", "handoff"):
        assert kw in low, f"Update Convention missing trigger keyword: {kw!r}"
    assert ("one-way" in low or "does not require" in low), \
        "Update Convention must state the sync is one-way"
    assert "adr_index_generator.py" in section


def _paragraph(lines, needle: str) -> str:
    idx = next(i for i, line in enumerate(lines) if needle in line)
    end = idx
    while end < len(lines) and lines[end].strip():
        end += 1
    return "\n".join(lines[idx:end])


def _heading_slugs(text: str) -> set:
    slugs = set()
    for m in re.finditer(r"^#{2,4}\s+(.+)$", text, re.MULTILINE):
        slug = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", m.group(1).strip().lower()).strip("-")
        slugs.add(slug)
    return slugs


def test_skill_sync_sections_use_must_and_no_dangling_reference():
    text = ARCH_SKILL.read_text(encoding="utf-8")
    lines = text.splitlines()

    v22 = _paragraph(lines, "v2.2 简化（per ADR-0057）")
    assert re.search(r"必须|must", v22, re.IGNORECASE), "v2.2 paragraph must require theme-doc sync"
    assert "建议" not in v22, "v2.2 paragraph still says '建议'"

    start = next(i for i, line in enumerate(lines) if line.startswith("**主题文档同步"))
    end = next(i for i, line in enumerate(lines[start:], start) if "工具支持" in line)
    region = "\n".join(lines[start:end])
    assert re.search(r"必须|must", region, re.IGNORECASE), "sync section must require theme-doc sync"
    assert "建议" not in region, "sync section still says '建议'"
    assert "ADR-0057 §Update Convention" not in region
    assert "docs/architecture/README.md#update-convention" in region

    assert "ADR-0057 §Update Convention" not in text
    hits = []
    for base in (PROJECT_ROOT / "docs", PROJECT_ROOT / "skills"):
        for p in base.rglob("*.md"):
            if "ADR-0057 §Update Convention" in p.read_text(encoding="utf-8", errors="replace"):
                hits.append(str(p.relative_to(PROJECT_ROOT)))
    assert not hits, f"dangling 'ADR-0057 §Update Convention' references: {hits}"


def test_update_convention_anchor_resolves():
    assert "update-convention" in _heading_slugs(README.read_text(encoding="utf-8"))


def test_primary_adrs_ownership_three_way_consistent():
    readme = README.read_text(encoding="utf-8")
    arch = ARCH_SKILL.read_text(encoding="utf-8")
    planner = PLANNER_SKILL.read_text(encoding="utf-8")

    assert re.search(r"^\|\s*Doc\s*\|\s*Topic\s*\|\s*Primary ADRs\s*\|", readme, re.MULTILINE), \
        "README Doc Map lost the Primary ADRs column"
    assert not re.search(r"^##\s+Primary ADRs\s*$", arch, re.MULTILINE), \
        "rdd-arch SKILL template still contains '## Primary ADRs' section"
    assert "theme doc 不含 `## Primary ADRs`" in planner, \
        "rdd-planner SKILL lost its Primary-ADRs-ownership assertion"
