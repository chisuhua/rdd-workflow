# fix-layout-class-mismatch-missing-entry Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** doctor layout 的 class-mismatch 分支补**存在性门**（gate on `present`）⇒ spoke 仓不再被上游目录结构绑架。

**Architecture:** `layout_check.py::run()` 的 ③ 分支：非 glob 条目先 `if e.path not in present: continue`（glob 分支保持现状）；`present` 取法不变。单文件改动。

**Tech Stack:** Python 3.9+（stdlib），pytest，bats。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rdd-doctor/scripts/checks/layout_check.py` | ③ class-mismatch 循环加 `present` 存在性门（非 glob 分支） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_doctor_layout_checker.py` | 不存在即跳过 / 存在且违规仍报 / 双报变单报 / 本仓无 class-mismatch |

---

### Task 1: 存在性门 + 单测

**Files:**
- Modify: `skills/rdd-doctor/scripts/checks/layout_check.py:152-160`
- Test: `tests/unit/test_doctor_layout_checker.py`

- [x] **Step 1: Write the failing test**
  新 helper `_layout_fixture(tmp_path, dirs=(), ignored=())`（`git init` + `.rddf/` + `.gitignore`）：
  1. `test_class_mismatch_skips_absent_entries`（AC-1）：`.rddf/` 存在、无 `state` 等、`.gitignore` 不忽略 ⇒ 无 `layout.class-mismatch` finding；
  2. `test_class_mismatch_still_reports_present_violation`（AC-2）：建 `.rddf/state/` + `.gitignore` 不忽略 ⇒ 恰 1 条 class-mismatch；
  3. `test_missing_state_is_single_finding_not_class_mismatch`（AC-4）：无 `state` ⇒ category 集合恰为 `{layout.missing-required}`（不含 class-mismatch）；
  4. `test_this_repo_has_no_class_mismatch`（AC-3 前半）：`run_check(PROJECT_ROOT)` 无 class-mismatch。
- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_doctor_layout_checker.py -q` ⇒ 1 红（不存在即跳过失败：旧代码报 4 条 class-mismatch）。
- [x] **Step 3: Write minimal implementation** — ③ 分支非 glob 分支加：
  ```python
  else:
      if e.path not in present:
          continue
      targets = [e.path]
  ```
- [x] **Step 4: Run test to verify it passes** — 同命令全绿；`bats tests/integration/test_doctor_layout.bats` 全绿。
- [x] **Step 5: Defer commit**。

### Task 2: 判别力自证 + 回归

- [x] **Step 1: AC-5** — 临时删除存在性门（还原 `targets = [e.path]`）⇒ AC-1 用例变红；恢复。
- [x] **Step 2: 回归** — `python3 -m pytest tests/unit/ -q`、`./test.sh --gates` 全绿。
- [x] **Step 3: Defer commit**。
