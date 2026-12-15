# add-review-debt-vocabulary-config Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** review-debt 支持 per-repo 豁免清单 `.rddf/review-debt-exemptions.txt`（可审计、可 stale 自检、fail-closed）。

**Architecture:** `review_debt_check.py` 读顶层 `.rddf/review-debt-exemptions.txt`（与 `deferral-exemptions.txt` 同语义：整行路径、`#` 整行注释、**不剥行尾注释**）；非法条目（绝对路径 / `..` / `\`）不放行；未命中的条目报「可清理」WARNING（file 指向清单文件）。清单同步登记进 `RDFF_LAYOUT`。

**Tech Stack:** Python 3.9+，pytest。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rdd-doctor/scripts/checks/review_debt_check.py` | `_load_exemptions` / `_is_valid_exemption`；`_scan_repo(exemptions=…)`；stale 告警 |
| `_lib/core/rddf_layout.py` | 新增 `review-debt-exemptions.txt` 条目 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_doctor_review_debt_check.py` | AC-1 ~ AC-5 |
| `tests/unit/test_rddf_layout.py` | expected writer 表加新条目 |

---

### Task 1: 豁免清单读取 + 过滤 + stale

- [x] **Step 1: Write the failing test** — AC-1（登记即豁免、未登记仍报）、AC-2（无清单集合不变）、AC-3（缺失文件/无标记 ⇒ 可清理 WARNING，file=清单）、AC-4（行尾注释不剥离）、AC-5（绝对路径/`..`/`\` 不放行）。
- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_doctor_review_debt_check.py -q` ⇒ 4 failed。
- [x] **Step 3: Write minimal implementation** — `_EXEMPTIONS_REL` / `_load_exemptions` / `_is_valid_exemption` / `_is_excluded(..., exemptions)` / `_scan_repo(..., exemptions)` / `run()` 过滤 + stale。
- [x] **Step 4: Run test to verify it passes** — 同命令全绿。
- [x] **Step 5: Defer commit**。

### Task 2: RDFF_LAYOUT 登记

- [x] **Step 1: Write the failing test** — `test_rddf_layout.py` 的 expected 表加 `"review-debt-exemptions.txt": ["agent"]`。
- [x] **Step 2: Run test to verify it fails** — 红（manifest 无该条目）。
- [x] **Step 3: Write minimal implementation** — `rddf_layout.py` 新增 LayoutEntry（`rdd` / `agent` / `never` / committed / INFO）。
- [x] **Step 4: Run test to verify it passes** — `tests/unit/test_rddf_layout.py` / `test_layout_cmd.py` / `test_doctor_layout_checker.py` 全绿。
- [x] **Step 5: Defer commit**。

### Task 3: 判别力自证 + 回归

- [x] **Step 1: AC-5 判别力** — 临时去掉豁免过滤 ⇒ AC-1 变红；恢复。
- [x] **Step 2: 回归** — `python3 -m pytest tests/unit/ -q`、`./test.sh --gates` 全绿。
- [x] **Step 3: Defer commit**。
