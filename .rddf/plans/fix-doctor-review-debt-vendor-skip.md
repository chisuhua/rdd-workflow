# fix-doctor-review-debt-vendor-skip Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** review-debt 扫描内置跳过顶层 vendor 目录（`third_party` / `vendor` / `external`），并支持 `project.yaml` 的 `doctor.review_debt.vendor_dirs` 追加。

**Architecture:** `_SKIP_TOP_DIRS` 扩三条名字；新增 `_read_vendor_dirs(project_root)` 读 `doctor.review_debt.vendor_dirs`；`_scan_repo(skip_top=…)` 只按 `rel.parts[0]` 匹配（只对顶层生效）。顺序：内置跳过 > allowlist > 扫描。

**Tech Stack:** Python 3.9+（PyYAML），pytest。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rdd-doctor/scripts/checks/review_debt_check.py` | vendor 默认跳过 + `vendor_dirs` 配置 + `skip_top` 参数 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_doctor_review_debt_check.py` | AC-1 ~ AC-5 |

---

### Task 1: vendor 跳过 + 配置扩展 + 顺序契约

- [x] **Step 1: Write the failing test** — AC-1/AC-4①（`third_party`/`vendor`/`external` 顶层不报、`src/a.py` 仍报）、AC-2（`src/third_party/a.py` 仍报）、配置 `vendor_dirs` 生效、AC-5（built-in skip 压过 allowlist）。
- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_doctor_review_debt_check.py -q` ⇒ 3 failed。
- [x] **Step 3: Write minimal implementation** — `_SKIP_TOP_DIRS` 扩三条；`_read_vendor_dirs`；`_scan_repo(..., skip_top=…)`；`run()` 传 `vendor_skip`。
- [x] **Step 4: Run test to verify it passes** — 同命令全绿。
- [x] **Step 5: Defer commit**。

### Task 2: 回归 + 判别力

- [x] **Step 1: AC-3** — 既有 `test_production_marker_is_reported` 仍绿（非 vendor 的裸 marker 仍检出）。
- [x] **Step 2: 回归** — `python3 -m pytest tests/unit/ -q`、`./test.sh --gates` 全绿。
- [x] **Step 3: Defer commit**。
