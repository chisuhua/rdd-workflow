# fix-theme-doc-p0-source-contract-drift Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 主题文档的 P0 契约引述与生效 ADR-0065 对齐（6 处），并新增 `--superseded-citations` 文档守卫接线 `--gates` 与 CI。

**Architecture:** `workflow-phases.md` 5 处 + `v4-pipeline-data-flow.md` 1 行按锚点文本改写；`tests/scripts/check_md_links.py` 新增具名常量 `SUPERSEDED_TERMS` / `SUPERSEDED_NARRATIVE_MARKERS` / `SUPERSEDED_EXCLUDED_PREFIXES` / `SUPERSEDED_WHITELIST` 与 `check_superseded_citations`（零扫描 fail-closed、与 ADR corpus `Supersedes` 同步）；`test.sh` / `.github/workflows/test.yml` 各接线 1 行；新 bats `tests/integration/test_theme_doc_p0_contract.bats`。

**Tech Stack:** Python 3.9+（stdlib re/pathlib），bats。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `docs/architecture/workflow-phases.md` | 5 处漂移修正（段标题 / LLM 数据源 / FALLBACK→AC 计数源 / AC 数量行 / v4.0.2.1 标题） |
| `docs/architecture/v4-pipeline-data-flow.md` | P0 行为表行改 ADR-0065 |
| `tests/scripts/check_md_links.py` | `--superseded-citations` mode + 具名常量 + 同步自检 + `4.0.2` 工作流版本 |
| `test.sh` / `.github/workflows/test.yml` | 接线各 1 行 |

### Tests

| File | Responsibility |
|---|---|
| `tests/integration/test_theme_doc_p0_contract.bats` | AC-1 ~ AC-6（14 条） |

---

### Task 1: 主题文档 6 处改写

- [x] **Step 1: 写断言** — bats `AC-1 row1..row6` 按锚点文本断言（不按行号）。
- [x] **Step 2: 跑断言确认红** — `bats tests/integration/test_theme_doc_p0_contract.bats` ⇒ row1..row6 红。
- [x] **Step 3: 改文档** — workflow-phases.md 5 处 + v4-pipeline-data-flow.md 1 行。
- [x] **Step 4: 跑断言确认绿** — row1..row6 green。
- [x] **Step 5: Defer commit**。

### Task 2: `--superseded-citations` 守卫 + 接线

- [x] **Step 1: 写断言** — bats AC-2（注入红 / 移除绿 / 白名单不误伤 / 零扫描红）、AC-3（具名常量）、AC-4（接线两处）、AC-5（ADR corpus 同步）、AC-6（--help 盲区成文）。
- [x] **Step 2: 跑断言确认红**。
- [x] **Step 3: 实现** — `check_md_links.py` 新增 mode + 常量 + 零扫描 fail-closed + corpus 同步；`test.sh` / workflow 接线；`KNOWN_WORKFLOW_VERSIONS` 加 `4.0.2`。
- [x] **Step 4: 跑断言确认绿** — 14/14 ok。
- [x] **Step 5: Defer commit**。

### Task 3: 回归 + 判别力

- [x] **Step 1: AC-7** — `./test.sh --gates` ALL PASSED（含新守卫）。
- [x] **Step 2: 判别力** — 临时把 `check_superseded_citations` 的引用判定短路 ⇒ 注入用例红；恢复。
- [x] **Step 3: Defer commit**。
