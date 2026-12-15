# add-layout-user-check-handoff-dirs Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** `RDFF_LAYOUT` 登记 `.rddf/checks` / `.rddf/handoffs`（user-owned committed dir）+ 三处同步 + doc 表 ↔ manifest 全等守卫。

**Architecture:** `_lib/core/rddf_layout.py` 加两条 `LayoutEntry`（`dir` / `read_by=("user",)` / `write_by=("user",)` / `never` / `committed` / `INFO`）；`tests/unit/test_rddf_layout.py` expected 表同步 + 新 anti-drift 测（doc 表 ↔ `as_dicts()`）；`docs/architecture/rddf-layout.md` 条目表按 manifest 重生成（顺带修掉既有 2 条漂移）+ handoffs 命名区分一句。

**Tech Stack:** Python 3.9+，pytest。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/core/rddf_layout.py` | 新增 `checks` / `handoffs` 条目 |
| `docs/architecture/rddf-layout.md` | 条目表与 manifest 全等 + 命名区分说明 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_rddf_layout.py` | expected 精确表 + doc↔manifest 全等 + 字段集不变 |
| `tests/unit/test_doctor_layout_checker.py` | AC-1 / AC-2 / AC-4 |

---

### Task 1: manifest 登记 + 测试

- [x] **Step 1: Write the failing test** — AC-1（checks/handoffs 零 unregistered）、AC-2（临时仓 `git check-ignore` 退出 1 + 无 class-mismatch）、AC-4（其它未登记目录仍 INFO）、AC-5①（manifest 含两条）、AC-3（字段集不变）。
- [x] **Step 2: Run test to verify it fails**。
- [x] **Step 3: Write minimal implementation** — `rddf_layout.py` 加两条；`test_rddf_layout.py` expected 表同步。
- [x] **Step 4: Run test to verify it passes**。
- [x] **Step 5: Defer commit**。

### Task 2: doc 表同步 + anti-drift

- [x] **Step 1: Write the failing test** — AC-5④：doc 表 ↔ `as_dicts()` 全等（现为 16 行 vs manifest 18 条 ⇒ 红）。
- [x] **Step 2: Run test to verify it fails** — `pytest tests/unit/test_rddf_layout.py -q`。
- [x] **Step 3: Write minimal implementation** — 按 `as_dicts()` 重生成 docs/architecture/rddf-layout.md 的条目表（含 commit-gate.json / deferral-exemptions.txt / review-debt-exemptions.txt / checks / handoffs）+ 命名区分一句。
- [x] **Step 4: Run test to verify it passes**；`./test.sh --gates` 全绿。
- [x] **Step 5: Defer commit**。
