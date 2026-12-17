# add-arch-doc-boundary-convention Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 `docs/architecture/README.md` 落下三类文档（ADR / theme doc / implementation artifacts）的落点边界表，修正 theme doc 定位表述与 Update Convention 触发集合，并同步 `skills/rdd-arch/SKILL.md` 的 must 强度与悬空引用 / Primary ADRs 模板冲突；用一条结构化测试锁住。

**Architecture:** 只在文档 + 一条测试内收敛：README 英文边界段（单一真源）→ rdd-arch SKILL 只留指针（不复制表）→ 测试结构化解析 README 表并断言三处跨文件一致；不改任何 Python/CLI/gate。

**Tech Stack:** Markdown + pytest（stdlib `re` / `Path`）

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `docs/architecture/README.md` | 新增 `## Document Types and Boundaries` 边界表（4 列 / 3 必需 type 键）；改写 intro（去 `intent + trade-offs`）；Update Convention 写死触发集合与单向同步 |
| `skills/rdd-arch/SKILL.md` | `:234` / `:454-469` 同步强度→必须；`:412,454` 悬空引用改指 README 锚点；`:471-488` 模板示例删 `## Primary ADRs` 段改指 README Doc Map |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_arch_doc_boundary_convention.py`（新） | AC-1..AC-4：边界表结构化解析 / intro block 正负锚点 / SKILL 两段强度 + 无悬空引用 + 锚点可解析 / Primary ADRs 三处一致 |

---

### Task 1: README 边界表 + intro 改写 + Update Convention（AC-1 / AC-2 / AC-3 README 侧）

**Files:**
- Modify: `docs/architecture/README.md:5`（intro）
- Modify: `docs/architecture/README.md:31-33`（Update Convention）
- Create: `tests/unit/test_arch_doc_boundary_convention.py`

- [ ] **Step 1: Write the failing test**

新建 `tests/unit/test_arch_doc_boundary_convention.py`，先写 README 侧三组断言（helpers + 3 个测试）：

```python
"""Contract tests for docs/architecture/README.md + skills/rdd-arch/SKILL.md."""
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_arch_doc_boundary_convention.py -q`
Expected: 3 failed（`missing '## Document Types and Boundaries' section` / `intent + trade-offs` 仍在 intro / Update Convention 缺触发词）。

- [ ] **Step 3: Write minimal implementation — 改 `docs/architecture/README.md`**

(a) intro 第 5 行改为（去掉 `intent + trade-offs`，加唯一新短语）：

```markdown
This directory is the **current-architecture snapshot** for rdd-workflow. Every doc here describes the current state of the system and **the key structural seams** (modules, contracts, data flow). Decision rationale and alternatives belong to the ADRs — see [`../adr/README.md`](../adr/README.md). Implementation details (function signatures, line-by-line) live in code + docstrings.
```

(b) 在 `## Doc Map` 表之后、`## Update Convention` 之前插入边界段：

```markdown
## Document Types and Boundaries

This table is the **single source of truth** for what each kind of architecture document owns.
It is **at least** these three types (illustrative, not exhaustive) — append a row when a new artifact type appears.

| Type | Location | Write | Do not write |
|------|----------|-------|--------------|
| `ADR` | `docs/adr/ADR-*.md` | What is decided; why it was decided this way; alternatives table (≥3 rows, conclusion column); consequences / trade-offs; checkbox-forward `## Verification` criteria; related / deviating ADRs + same-change sync requirement | Implementation steps; derivation / evidence; review / process log; queue / ledger counts |
| `theme doc` | `docs/architecture/*.md` | Current-state snapshot and mechanism truth: protocol field tables, state machines, invariants and decision rules, interface matrix, directory layout, operational flows | Decision rationale and alternatives argument — cite ADRs instead (`../adr/README.md`) |
| `implementation / process artifacts` | `openspec/changes/**/design.md`, `tasks.md`, `.rddf/plans/**` | Implementation steps, task breakdown, evidence and acceptance records | The decision record itself — do not invent decisions that live in no ADR; cite the ADR id |

Reconciliation: `design.md` interface lines (`定义|接口|提供：` / `使用|调用|依赖：`) are consumed by
`skills/deps/SKILL.md`; `design.md` must reference ADRs and anti-pattern keywords need ADR
justification (ADR-0019, `_lib/change_alignment.py`).
```

(c) `## Update Convention` 段整体改为：

```markdown
## Update Convention

When you add a new ADR, change an ADR's status (including `supersede`), or add a new skill or
handoff file, the corresponding `architecture/*.md` and `../adr/README.md` must be updated in the
**same change**. This prevents documentation drift. Sync is one-way: editing a theme doc does not
require editing an ADR. `docs/adr/README.md` is maintained by `_lib/adr_index_generator.py`
(guarded by `tests/unit/test_adr_index_gate.py`); do not hand-edit its index block.
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_arch_doc_boundary_convention.py -q`
Expected: 3 passed。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 2: rdd-arch SKILL 同步强度 + 悬空引用 + Primary ADRs 模板（AC-3 SKILL 侧 / AC-4）

**Files:**
- Modify: `skills/rdd-arch/SKILL.md:234`
- Modify: `skills/rdd-arch/SKILL.md:412`
- Modify: `skills/rdd-arch/SKILL.md:454-488`
- Modify: `tests/unit/test_arch_doc_boundary_convention.py`

- [ ] **Step 1: Write the failing tests**（追加到同一测试文件）

```python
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
    end = next(i for i, line in enumerate(lines[start:], start) if line.startswith("**工具支持"))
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
    assert "## Primary ADRs" not in arch, \
        "rdd-arch SKILL template still contains '## Primary ADRs' section"
    assert "theme doc 不含 `## Primary ADRs`" in planner, \
        "rdd-planner SKILL lost its Primary-ADRs-ownership assertion"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_arch_doc_boundary_convention.py -q`
Expected: 新增 3 个测试失败（v2.2 段含「建议」/ region 含「建议」且悬空引用仍在 / rdd-arch SKILL 仍含 `## Primary ADRs`）。

- [ ] **Step 3: Write minimal implementation — 改 `skills/rdd-arch/SKILL.md` 四处**

(a) `:234`（v2.2 段落）：`建议` → `必须`，并指向 README 边界表：

```markdown
> **v2.2 简化（per ADR-0057）**：ADR 创建后**必须**同步更新对应主题架构文档（`docs/architecture/<topic>.md` 的 Primary ADRs 列），保持 ADR ↔ theme doc 双向可追溯。详见 Phase 3 后的"主题文档同步"段；文档类型边界见 `docs/architecture/README.md` 的 `## Document Types and Boundaries`。
```

(b) `:412` 的 echo 行：`(per ADR-0057 §Update Convention)` → `(per docs/architecture/README.md#update-convention)`：

```bash
    echo "📌 下一步: 更新对应主题文档的 Primary ADRs 列表 (per docs/architecture/README.md#update-convention)"
```

(c) `:454` 的段头 + `:456` 的强度：改为

```markdown
**主题文档同步（per [docs/architecture/README.md §Update Convention](../../docs/architecture/README.md#update-convention)）**：

创建/编辑 ADR 后，**必须**同步更新对应主题架构文档（`docs/architecture/<topic>.md` 的 Primary ADRs 列表，索引在 README.md Doc Map）。Update Convention：
```

(d) `:471-488` 的模板示例：删除 `## Primary ADRs` 段（含其 3 行表格），把模板头部改为指向 README Doc Map：

```markdown
主题文档模板示例（per `docs/architecture/README.md` Doc Map convention；Primary ADRs 索引集中在 README.md Doc Map 的 `Primary ADRs` 列，theme doc 本身不放 `## Primary ADRs` 段）：

```markdown
# <Topic> Architecture

## 当前架构

（描述当前实现状态）

## 决策依赖关系

（描述 ADR 之间的依赖链）
```
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_arch_doc_boundary_convention.py -q`
Expected: 6 passed。

- [ ] **Step 5: Defer commit**

---

### Task 3: 链接守卫 + 回归门（AC-5）

**Files:**
- Test: `tests/unit/test_arch_doc_boundary_convention.py`

- [ ] **Step 1: 链接守卫跑通**

Run: `python3 tests/scripts/check_md_links.py --all`
Expected: PASS（新增 README 内链 `../adr/README.md` 等可解析）。

Run: `python3 tests/scripts/check_md_links.py --adr-refs docs/architecture && python3 tests/scripts/check_md_links.py --versions docs/architecture`
Expected: PASS。

- [ ] **Step 2: 相关单测回归**

Run: `python3 -m pytest tests/unit/test_arch_doc_boundary_convention.py tests/unit/test_agent_role_alignment_doc.py -q`
Expected: 全绿（`test_agent_role_alignment_doc.py` 的 Doc Map 一致性断言不被破坏）。

- [ ] **Step 3: 本地门**

Run: `./test.sh --gates`
Expected: ALL PASSED。

- [ ] **Step 4: 单测 / 全量**

Run: `./test.sh --unit`
Expected: ALL PASSED。
归档前再跑 `./test.sh --full --regression`，新增失败 0。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。
