# fix-doctor-baseline-freshness-spoke-script Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** baseline-freshness 改为 opt-in：仅当 `.rddf/project.yaml` 的 `doctor.baseline_freshness.enabled: true` 时才检查；未采纳 ⇒ INFO `baseline-freshness.disabled`（不再报 missing-file WARNING / 不被超期推高 CRITICAL）。

**Architecture:** `baseline_freshness_check.run()` 首行读开关（`_baseline_enabled`）；未开启直接返回 disabled INFO；开启后走完全不变的原路径。本仓 `project.yaml` 显式开启（有 baseline 消费者）⇒ findings 不变。

**Tech Stack:** Python 3.9+（PyYAML），pytest。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rdd-doctor/scripts/checks/baseline_freshness_check.py` | `_baseline_enabled` + disabled INFO 早退 |
| `.rddf/project.yaml` | 本仓显式 `doctor.baseline_freshness.enabled: true` |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_baseline_freshness_check.py` | 既有 8 例加开关；新增 AC-1/AC-2/AC-4/AC-5 四例 |

---

### Task 1: opt-in 开关

- [x] **Step 1: Write the failing test** — AC-1（无开关 ⇒ 无 missing-file、有 disabled INFO）、AC-2（开关 + 60 天 ⇒ WARNING）、AC-4（无开关 + 120 天 ⇒ 无 CRITICAL）、AC-5（开关 + 45 天 ⇒ stale）。
- [x] **Step 2: Run test to verify it fails** — `pytest tests/unit/test_baseline_freshness_check.py -q` ⇒ 2 failed。
- [x] **Step 3: Write minimal implementation** — `_baseline_enabled(project_root)` 读 `doctor.baseline_freshness.enabled`；`run()` 首部早退 disabled INFO。
- [x] **Step 4: Run test to verify it passes** — 同命令全绿（既有 8 例补 `_enable_switch`）。
- [x] **Step 5: Defer commit**。

### Task 2: 本仓开关 + 回归

- [x] **Step 1:** `.rddf/project.yaml` 加 `doctor.baseline_freshness.enabled: true`；`doctor.sh --category baseline-freshness` ⇒ 仍 healthy INFO（AC-3）。
- [x] **Step 2:** `./test.sh --gates` 全绿。
- [x] **Step 3: Defer commit**。
