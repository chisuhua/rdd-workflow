# add-ai-context-bootstrap-exclusion Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** `doctor.ai_context: {layer0: disabled, reason: "<why>"}`（`.rddf/project.yaml`）可豁免「有文件无块」这一条 WARNING；默认行为不变、非法配置 fail-closed。

**Architecture:** `ai_context_bootstrap_check.py` 新增 `_read_ai_context_config(project_root)` → `(state, reason)`（`default` / `disabled` / `invalid`）；只在 `deployed_count == 0` 分支按 `disabled` 抑制（sentinel 在场仍 healthy）；invalid 额外报「配置非法」且不抑制；fix_hint 列出两条路。

**Tech Stack:** Python 3.9+（PyYAML），pytest。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rdd-doctor/scripts/checks/ai_context_bootstrap_check.py` | `_read_ai_context_config` + 抑制逻辑 + fix_hint 两条路 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_ai_context_bootstrap_check.py` | AC-1 ~ AC-4 |

---

### Task 1: 配置读取 + 抑制 + fail-closed

- [x] **Step 1: Write the failing test** — AC-1（disabled+reason 抑制、无配置文件分支不变）、AC-2（reason 空/缺失仍报且 category 不变）、AC-3（默认集合不变 + fix_hint 含两关键词）、AC-4（yaml 坏 / layer0=external ⇒ 配置非法 + 不抑制）。
- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_ai_context_bootstrap_check.py -q` ⇒ 3 failed。
- [x] **Step 3: Write minimal implementation** — `_read_ai_context_config`；`_FIX_HINT_BOTH_PATHS`；`deployed_count == 0` 分支按 `disabled` 抑制、`invalid` 报配置非法。
- [x] **Step 4: Run test to verify it passes** — 同命令全绿。
- [x] **Step 5: Defer commit**。

### Task 2: 判别力自证 + 回归

- [x] **Step 1: AC-6** — 临时禁用配置读取（恒 default）⇒ AC-1 变红；恢复。
- [x] **Step 2: 回归** — `bats tests/integration/test_doctor_ai_context_bootstrap.bats`；`./test.sh --gates`。
- [x] **Step 3: Defer commit**。
