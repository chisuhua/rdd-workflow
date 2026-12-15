# fix-feature-view-active-fragment-no-change Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** `feat-` 前缀被分组识别（两处副本同改）+ doctor 的 zero-change active feature 从 CRITICAL 降 INFO（真 drift 仍 CRITICAL）+ 全 archived/active 混合态不再报不可收敛的 WARNING。

**Architecture:** `_lib/iteration/store.py` 与 `skills/feature/scripts/feature_view.py` 各加 `_FEAT_PREFIX_RE`（`feat-<kebab>` ⇒ 自身即 feature key）；`roadmap_feature_check` Check 1 按「该 feature 是否有 tracked change」分 INFO/CRITICAL，Check 2 对 `active + done` 降 INFO 并给可执行文案。

**Tech Stack:** Python 3.9+，pytest。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/iteration/store.py` | `_FEAT_PREFIX_RE` + `derive_feature_name` |
| `skills/feature/scripts/feature_view.py` | 同款副本 + `_is_ungrouped` + 分组 |
| `skills/rdd-doctor/scripts/checks/roadmap_feature_check.py` | Check 1 INFO/CRITICAL 分级；Check 2 active+done 降 INFO |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_feature_view.py` | AC-3（feat- 分组 + 两副本一致） |
| `tests/unit/test_roadmap_feature_check.py` | AC-1 / AC-2 / AC-4 / AC-5 |

---

### Task 1: `feat-` 前缀分组（两处同改）

- [x] **Step 1: Write the failing test** — AC-3①（`feat-hierarchical-rtl-output` 分到同名 key）+ AC-3②（与 `store.derive_feature_name` 同 key）。
- [x] **Step 2: Run test to verify it fails** — `pytest tests/unit/test_feature_view.py -q` ⇒ 2 failed。
- [x] **Step 3: Write minimal implementation** — 两份副本加 `_FEAT_PREFIX_RE`，`derive_feature_name` 与 `group_changes_by_feature` 同等处理，`_is_ungrouped` 认 feat-。
- [x] **Step 4: Run test to verify it passes** — 全绿。
- [x] **Step 5: Defer commit**。

### Task 2: doctor 分级（Check 1 / Check 2）

- [x] **Step 1: Write the failing test** — AC-1（zero change ⇒ INFO，同 category）、AC-2（有 change 无 view ⇒ CRITICAL）、AC-4（旧 feature_view 仍报；`rddf feature summary` 重算后收敛）、AC-5（active + done ⇒ 无 WARNING，INFO 带处置文案）；并把旧 `..._reports_critical` 用例改为新语义。
- [x] **Step 2: Run test to verify it fails** — `pytest tests/unit/test_roadmap_feature_check.py -q` ⇒ 4 failed。
- [x] **Step 3: Write minimal implementation** — `_changes_for_feature` 判定 + INFO/CRITICAL；Check 2 `done` 分支 INFO + 可执行 fix_hint。
- [x] **Step 4: Run test to verify it passes** — 全绿；`pytest tests/unit -k 'feature or iteration or roadmap'` 无回归。
- [x] **Step 5: Defer commit**。

### Task 3: 判别力 + 回归

- [x] **Step 1: AC-5 判别力** — 临时把 Check 1 还原恒 CRITICAL ⇒ AC-1 用例红；恢复。
- [x] **Step 2: 回归** — `./test.sh --gates` 全绿。
- [x] **Step 3: Defer commit**。
