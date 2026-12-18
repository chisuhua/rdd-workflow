# fix-worktree-merge-untracked-p0p1-artifacts Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** worktree 归档 merge 前对「主仓未跟踪 ∩ 分支 diff」做只读 fail-closed 预检，tracked=true（`merge_feature_branch`）与 tracked=false（`_premerge_refuse`）两条路径给出同一份可执行诊断；不自动删除/移动/备份任何文件。

**Architecture:** `_lib/archive.sh` 新增 1 个共享只读函数 `_merge_untracked_conflict_check <main_root> <branch> <default_branch>`，接入 `merge_feature_branch`（merge 前 + 失败后 TOCTOU 重跑）与 `_premerge_refuse`（unmerged 指引）；因改动 `_lib/archive.sh`，同步重拍 `LOCKED_ARCHIVE_SH`。

**Tech Stack:** bash 4+ + bats

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/archive.sh` | 新增 `_merge_untracked_conflict_check`；`merge_feature_branch` 前/后接线；`_premerge_refuse` unmerged 指引接线 |

### Tests

| File | Responsibility |
|---|---|
| `tests/integration/test_merge_untracked_conflict_check.bats`（新） | AC-1..AC-5：双路径诊断、同内容拒绝、只读、gitignored 不触发、降级放行、TOCTOU |
| `tests/integration/test_rdd_quick_isolation.bats` | 重拍 `LOCKED_ARCHIVE_SH` + date 注记 |

---

### Task 1: 共享只读预检函数 + 只读/gitignored/降级测试（AC-4）

**Files:**
- Modify: `_lib/archive.sh`（新增 `_merge_untracked_conflict_check`）
- Create: `tests/integration/test_merge_untracked_conflict_check.bats`

- [x] **Step 1: Write the failing test**

新建 bats 覆盖：a) 未跟踪冲突被检出（rc=1，输出含路径 + 引号 + 处置指引 + change 产物/其它未跟踪归类）；b) 预检前后未跟踪文件 sha256 不变、不删任何文件；c) gitignored 路径不触发；d) 非 git 仓 / 分支不存在 / detached 降级放行 rc=0。

- [x] **Step 2: Run test to verify it fails**

`bats tests/integration/test_merge_untracked_conflict_check.bats` ⇒ RED（函数不存在）。

- [x] **Step 3: Write minimal implementation**

在 `_lib/archive.sh` 新增函数：冲突集 = `git -C main ls-files --others --exclude-standard` ∩ `git -C main diff --name-only <default>..<branch>`；命中打印逐条路径 + 处置指引并 return 1；只读；非 git / ref 不存在 / 无法判定 ⇒ return 0。

- [x] **Step 4: Run test to verify it passes**

`bats tests/integration/test_merge_untracked_conflict_check.bats` ⇒ GREEN。

- [x] **Step 5: Defer commit**

P2 聚合提交。

---

### Task 2: `merge_feature_branch` 接线 + TOCTOU 兜底（AC-1 / AC-2 / AC-5）

**Files:**
- Modify: `_lib/archive.sh`（`merge_feature_branch`）
- Modify: `tests/integration/test_merge_untracked_conflict_check.bats`

- [x] **Step 1: Write the failing test**

新增用例：a) 主仓未跟踪冲突文件（与分支 diff 同名）时调 `merge_feature_branch` ⇒ rc=1、不产生 `MERGE_HEAD`、输出含路径 + 诊断；b) 未跟踪文件与分支内容逐字节一致仍拒（fail-closed）；c) TOCTOU：预检通过后制造冲突使 merge 失败，输出含同一份冲突诊断。

- [x] **Step 2: Run test to verify it fails**

`bats tests/integration/test_merge_untracked_conflict_check.bats` ⇒ 新增用例 RED。

- [x] **Step 3: Write minimal implementation**

`merge_feature_branch` 在 `git merge` 之前调 `_merge_untracked_conflict_check`；不通过 ⇒ return 1（不产生 MERGE_HEAD）。merge 失败分支输出前重跑预检并打印诊断。

- [x] **Step 4: Run test to verify it passes**

`bats tests/integration/test_merge_untracked_conflict_check.bats` + 既有 `test_archive_trunk_gate.bats` / `test_merge_verification.bats` / `test_archive_with_openspec_tracked_false.bats` ⇒ 全绿。

- [x] **Step 5: Defer commit**

P2 聚合提交。

---

### Task 3: `_premerge_refuse` unmerged 指引附诊断（AC-3）

**Files:**
- Modify: `_lib/archive.sh`（`_premerge_refuse`）
- Modify: `tests/integration/test_merge_untracked_conflict_check.bats`

- [x] **Step 1: Write the failing test**

新增用例：构造 tracked=false 的 unmerged 分支 + 主仓未跟踪冲突文件，调 `archive_premerge_check` ⇒ 输出含 `git -C ... merge --no-ff ...` + 同一预检诊断 + 冲突路径清单。

- [x] **Step 2: Run test to verify it fails**

`bats tests/integration/test_merge_untracked_conflict_check.bats` ⇒ 新增用例 RED。

- [x] **Step 3: Write minimal implementation**

`_premerge_refuse` 在 `kind=unmerged` 打印 merge 命令后调用 `_merge_untracked_conflict_check`（缺省 default_branch 时用 `find_default_branch` 或参数推导），附加同一诊断输出（不改变 rc=1 语义）。

- [x] **Step 4: Run test to verify it passes**

`bats tests/integration/test_merge_untracked_conflict_check.bats` + `test_archive_trunk_gate.bats` ⇒ 全绿。

- [x] **Step 5: Defer commit**

同 Task 1：P2 聚合提交。

---

### Task 4: rdd-quick 隔离锁重拍 + 门（AC-6）

**Files:**
- Modify: `tests/integration/test_rdd_quick_isolation.bats`

- [x] **Step 1: Write the failing test**

已有 `rdd-quick: _lib/archive.sh sha256 unchanged` 因 `_lib/archive.sh` 改动变红。

- [x] **Step 2: Run test to verify it fails**

`bats tests/integration/test_rdd_quick_isolation.bats` ⇒ RED（hash drifted）。

- [x] **Step 3: Write minimal implementation**

重拍 `LOCKED_ARCHIVE_SH` = `sha256sum _lib/archive.sh`，按先例加 date 注记（新增只读预检函数 + 两处接线，不改门逻辑/退出码/bypass 语义，零污染不变量成立）。

- [x] **Step 4: Run test to verify it passes**

`bats tests/integration/test_rdd_quick_isolation.bats` ⇒ ok；`./test.sh --gates` ALL PASSED；相关归档测试套件不回归。

- [x] **Step 5: Defer commit**

P2 聚合提交。
