# fix-plan-tdd-archive-name-and-recency Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** plan-tdd 的 scope 判定认双向日期归档名、前缀边界豁免（active 优先）、recency 改 creation 时间。

**Architecture:** 单文件 `plan_tdd_check.py`：`_strip_archive_date`（前缀+后缀）、`_matches_change_prefix` / `_matched_archive`（sorted 第一条）、`_git_creation_commit_ts`（min 而非 max）；`_is_in_scope` 先 active 前缀再 archived 前缀。

**Tech Stack:** Python 3.9+，pytest。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rdd-doctor/scripts/checks/plan_tdd_check.py` | 双向剥日期、前缀边界、creation 时间、active 优先 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_doctor_plan_tdd_scope.py` | AC-1 ~ AC-6 |

---

### Task 1: 归档名归一化 + 前缀边界 + active 优先

- [x] **Step 1: Write the failing test** — AC-1（日期后缀归档）、AC-2（`foo`+`foo-phase1` 跳过 / `bar-amend` vs `bar-amendments-x` 仍报）、AC-6（active 前缀优先 + `_matched_archive` sorted 第一条）。
- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_doctor_plan_tdd_scope.py -q` ⇒ 红。
- [x] **Step 3: Write minimal implementation** — `_ARCHIVE_DATE_SUFFIX` + `_strip_archive_date`；`_matches_change_prefix`（`== stem or startswith(stem + "-")`）；`_matched_archive`；`_is_in_scope` active 前缀优先 → archived 前缀 → stamps。
- [x] **Step 4: Run test to verify it passes** — 同命令全绿。
- [x] **Step 5: Defer commit**。

### Task 2: recency 改 creation（min）+ 保守方向

- [x] **Step 1: Write the failing test** — AC-3（90 天前 1 笔 ⇒ out；90 天前创建 + 1 天前改 ⇒ 仍 out；1 天前 ⇒ in）、AC-5①（untracked plan 仍 in scope）。
- [x] **Step 2: Run test to verify it fails** — 同一 pytest ⇒ 红（旧 max 语义把 plan B 判 in scope）。
- [x] **Step 3: Write minimal implementation** — `_git_last_commit_ts` → `_git_creation_commit_ts`（取 min）；`run()` 调用改名。
- [x] **Step 4: Run test to verify it passes** — 全绿。
- [x] **Step 5: Defer commit**。

### Task 3: 判别力自证 + 回归

- [x] **Step 1: AC-5 判别力** — 还原旧 glob/相等判定 ⇒ AC-1/AC-2/AC-3 用例变红；恢复。
- [x] **Step 2: 回归** — `python3 -m pytest tests/unit/ -q`、`./test.sh --gates` 全绿。
- [x] **Step 3: Defer commit**。
