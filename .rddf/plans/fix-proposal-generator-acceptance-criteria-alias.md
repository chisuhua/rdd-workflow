# fix-proposal-generator-acceptance-criteria-alias Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** `generate_full_proposal.py` 的 AC 段头候选表在两处调用点补上 `Acceptance Criteria`（候选序定案在 `Acceptance` 之后），使 improvement 使用 `## Acceptance Criteria` 时生成的 proposal AC 段落不再落 TBD，并保持四种标题逐例不回归 + 逐字节一致。

**Architecture:** 只动 2 个文件：generator 的两处候选表（`:370` `acceptance` 与 `:375` `_acceptance_raw`）+ 单测新增行为用例与四标题逐例断言。不改 `_extract_section` / `_extract_section_raw` 的精确匹配语义。

**Tech Stack:** Python 3.11 + pytest（stdlib）

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rdd-builder/scripts/generate_full_proposal.py` | 两处 AC 候选表追加 `Acceptance Criteria`（候选序 `["验收","验收标准","Acceptance","Acceptance Criteria"]`）；`:346` 注释同步 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_generate_full_proposal.py` | 新增 `## Acceptance Criteria` 行为用例（非 TBD + 逐字节一致）、两处候选表同改断言、四种标题逐例回归与候选序优先级 |

---

### Task 1: generator 两处候选表补别名 + 候选序定案（AC-1 / AC-2）

**Files:**
- Modify: `skills/rdd-builder/scripts/generate_full_proposal.py:346,370,375`
- Test: `tests/unit/test_generate_full_proposal.py`

- [x] **Step 1: Write the failing test**

在 `tests/unit/test_generate_full_proposal.py` 新增用例：improvement 文本用 `## Acceptance Criteria\n\n- [x] alpha\n- [x] beta` 调用 `generate_full_proposal("demo", md)`，断言输出 `## Acceptance` 段包含 `alpha` / `beta`、不含 `TBD`、且与源段逐字节一致。

- [x] **Step 2: Run test to verify it fails**

`python3 -m pytest tests/unit/test_generate_full_proposal.py -q -k "acceptance_criteria"` ⇒ 预期 RED（当前产出 `TBD — 验收标准 from .rddf/improvements 头部未提供`）。

- [x] **Step 3: Write minimal implementation**

在 `generate_full_proposal.py` 的两处候选表都追加 `"Acceptance Criteria"`（顺序 `["验收", "验收标准", "Acceptance", "Acceptance Criteria"]`）：`:370` `acceptance = _extract_section(...)` 与 `:375` `_extract_section_raw(...)`；同步 `:346` 注释。

- [x] **Step 4: Run test to verify it passes**

`python3 -m pytest tests/unit/test_generate_full_proposal.py -q -k "acceptance_criteria"` ⇒ GREEN。

- [x] **Step 5: Defer commit**

本任务不单独 commit（TDD 5 步内不逐任务提交）；由 P2 聚合后提交。

---

### Task 2: 四标题逐例回归 + 候选序 + 两处候选表断言（AC-3 / AC-4）

**Files:**
- Test: `tests/unit/test_generate_full_proposal.py`
- Modify: `skills/rdd-builder/scripts/generate_full_proposal.py:346,370,375`

- [x] **Step 1: Write the failing test**

新增断言：四种标题（`## 验收` / `## 验收标准` / `## Acceptance` / `## Acceptance Criteria`）逐例抽取到各自正文；同一文档同时有 `## Acceptance` 与 `## 验收标准` 时按候选序只取 `验收标准` 的内容；断言 `acceptance` 与 `_acceptance_raw` 两条路径都覆盖 `Acceptance Criteria`（如通过 monkeypatch/输出断言）。

- [x] **Step 2: Run test to verify it fails**

若 `Acceptance Criteria` 尚未加则 RED（与 Task 1 同批：先确认 Task 1 后该用例才 GREEN；保留 failing-first 记录）。

- [x] **Step 3: Write minimal implementation**

如 Task 1 的实现已覆盖，无需额外生产代码；否则补齐两处候选表。

- [x] **Step 4: Run test to verify it passes**

`python3 -m pytest tests/unit/test_generate_full_proposal.py tests/unit/test_generate_full_proposal_corpus.py -q` ⇒ 全部 GREEN。

- [x] **Step 5: Defer commit**

同 Task 1：P2 聚合提交。
