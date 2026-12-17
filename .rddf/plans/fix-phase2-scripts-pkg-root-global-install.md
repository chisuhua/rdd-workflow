# fix-phase2-scripts-pkg-root-global-install Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 把 8 个阶段脚本的 9 个「包根 `../../..` 逻辑路径」点位改为 `readlink -f "${BASH_SOURCE[0]}"` 物理解析（全局安装 symlink 布局下得到真实包根）；失败保留既有 fallback + stderr token `RDD_PKG_ROOT_UNRESOLVED`；新增 symlink 布局回归测试。

**Architecture:** 每个脚本把 `dirname "${BASH_SOURCE[0]:-$0}"/../../..` 换成 `dirname "$(readlink -f "${BASH_SOURCE[0]:-$0}")"/../../..`（`doctor.sh:18` 先例）；`_resolve_pkg_root` 仅改首层 `here`，tier 兜底保留；`_rddf_state_root` / `PKG_ROOT` 解析失败时打印 token 且保持既有行为（不改退出码）。

**Tech Stack:** bash 4+（`readlink -f`）+ bats

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rdd-builder/scripts/phase0_approval.sh` | `:18` `_rddf_pkg`、`:26-27` `SCRIPT_DIR`/`REPO_ROOT` 物理解析 |
| `skills/rdd-builder/scripts/phase1_plan.sh` | `:11` `_rddf_pkg`、`:71` `PKG_ROOT` 物理解析 |
| `skills/rdd-builder/scripts/phase1_5_deps.sh` | `:11` `_rddf_pkg`、`:53` `_resolve_pkg_root` 首层 `here` 物理解析 |
| `skills/rdd-builder/scripts/phase2_execute.sh` | `:20` `_rddf_state_root`、`:56` `_resolve_pkg_root` 首层 `here` 物理解析 |
| `skills/rdd-builder/scripts/phase2_5_review.sh` | `:14` `_rddf_state_root` + `:46` `PKG_ROOT`（原无兜底）物理解析 |
| `skills/rdd-builder/scripts/phase3_archive.sh` | `:29` `_rddf_state_root`、`:63` `_resolve_pkg_root` 首层 `here` 物理解析 |
| `skills/rdd-planner/scripts/planner_stage_entry.sh` | `:10` `_rddf_pkg` 物理解析 |
| `skills/rdd-planner/scripts/planner_stage_exit.sh` | `:10` `_rddf_pkg`、`:106` `_pkg` 物理解析 |

### Tests

| File | Responsibility |
|---|---|
| `tests/integration/test_pkg_root_symlink_layout.bats`（新） | 3 要素 symlink 布局行为测试（phase2_5_review PKG_ROOT import + state root；phase2_execute state root）+ 9 点位 source 级 `readlink -f` 断言 + 失败 token 断言 |

---

### Task 1: 9 个点位改 readlink -f 物理解析 + 失败 token（AC-1 / AC-2 / AC-4 / AC-5）

**Files:**
- Modify: `skills/rdd-builder/scripts/phase0_approval.sh:18,26-27`
- Modify: `skills/rdd-builder/scripts/phase1_plan.sh:11,71`
- Modify: `skills/rdd-builder/scripts/phase1_5_deps.sh:11,53`
- Modify: `skills/rdd-builder/scripts/phase2_execute.sh:20,56`
- Modify: `skills/rdd-builder/scripts/phase2_5_review.sh:14,46`
- Modify: `skills/rdd-builder/scripts/phase3_archive.sh:29,63`
- Modify: `skills/rdd-planner/scripts/planner_stage_entry.sh:10`
- Modify: `skills/rdd-planner/scripts/planner_stage_exit.sh:10,106`

- [x] **Step 1: Write the failing test**

新建 `tests/integration/test_pkg_root_symlink_layout.bats`：构造 `$HOME/.agents/skills/<skill>` → `$REPO_ROOT/skills/<skill>`、`$HOME/.agents/skills/_lib` → `$REPO_ROOT/_lib`；目标项目 `proj`（`git init`，**无 `_lib/`**）；`unset PROJECT_ROOT`、`cd "$proj"`、经 symlink 路径调用 `phase2_5_review.sh c1 --auto-approve`；断言 stderr 无 `No module named`、无 `RDD_PKG_ROOT_UNRESOLVED`、stdout 含 `实现状态：tasks`、`proj/.rddf/state/builder/c1.json` 的 `review_status=merge`。

- [x] **Step 2: Run test to verify it fails**

`bats tests/integration/test_pkg_root_symlink_layout.bats` ⇒ 预期 RED（`phase2_5_review.sh` 的 `PKG_ROOT` 解析成 `$HOME/.agents` ⇒ `from _lib.builder_handoff import ...` 失败）。

- [x] **Step 3: Write minimal implementation**

8 个脚本 9 点位全部把 `dirname "${BASH_SOURCE[0]:-$0}"/../../..` 改成 `dirname "$(readlink -f "${BASH_SOURCE[0]:-$0}")"/../../..`（`phase0` 的 `SCRIPT_DIR` 同理）；`_rddf_state_root` / `_resolve_pkg_root` / `phase2_5_review PKG_ROOT` 失败分支打印 `RDD_PKG_ROOT_UNRESOLVED` 到 stderr 并保持既有 fallback（`pwd` / `return 1`），不改退出码。

- [x] **Step 4: Run test to verify it passes**

`bats tests/integration/test_pkg_root_symlink_layout.bats` ⇒ GREEN。

- [x] **Step 5: Defer commit**

本任务不单独 commit；P2 聚合提交。

---

### Task 2: 三布局 + 9 点位 source 断言 + 失败 token（AC-3 / AC-4 / AC-5 / AC-6）

**Files:**
- Test: `tests/integration/test_pkg_root_symlink_layout.bats`
- Modify: `skills/rdd-builder/scripts/phase0_approval.sh`
- Modify: `skills/rdd-builder/scripts/phase1_plan.sh`
- Modify: `skills/rdd-builder/scripts/phase1_5_deps.sh`
- Modify: `skills/rdd-builder/scripts/phase2_execute.sh`
- Modify: `skills/rdd-builder/scripts/phase2_5_review.sh`
- Modify: `skills/rdd-builder/scripts/phase3_archive.sh`
- Modify: `skills/rdd-planner/scripts/planner_stage_entry.sh`
- Modify: `skills/rdd-planner/scripts/planner_stage_exit.sh`

- [x] **Step 1: Write the failing test**

补充用例：① 9 点位 source 级断言（每个脚本含 `readlink -f "${BASH_SOURCE` 且不再有裸 `dirname "${BASH_SOURCE[0]:-$0}"/../../..`）；② `phase2_execute.sh` 在 symlink 布局下 state root 解析（stderr 无 token / 无 `$HOME/.agents` 回落）；③ 失败路径（合成包根无 `_lib/worktree.sh`）⇒ stderr 出现 `RDD_PKG_ROOT_UNRESOLVED` 且退出码与既有行为一致；④ 三布局（dev checkout / `.opencode/skills/rdd-workflow` / 全局 symlink）脚本所属包优先。

- [x] **Step 2: Run test to verify it fails**

补齐用例后先在未改（或仅部分改）状态下确认有 RED；逐点位断言在 Task 1 实现前应红。

- [x] **Step 3: Write minimal implementation**

若逐点位断言有遗漏则补齐对应脚本行；确保无残留裸 `../../..` 模式。

- [x] **Step 4: Run test to verify it passes**

`bats tests/integration/test_pkg_root_symlink_layout.bats` + 相关既有 bats（`test_phase25_shows_implementation_state.bats` / `test_phase_auto_approve.bats` / `test_rdd_builder_phases.bats` / `test_worktree_cwd_scripts.bats`）全绿；`./test.sh --gates` ALL PASSED。

- [x] **Step 5: Defer commit**

同 Task 1：P2 聚合提交。
