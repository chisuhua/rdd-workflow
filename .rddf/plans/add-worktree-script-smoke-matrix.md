# add-worktree-script-smoke-matrix Implementation Plan

> **For agentic workers:** Use skill_use("execute") to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 6 个 `agent 在 worktree 内会触达` 的入口脚本在 cwd=linked worktree 时行为正确，并用场景矩阵把这些行为钉住。

**Architecture:** 统一到既有 canonical resolver（`_lib/cli/__main__.py::resolve_project_root`，bash 侧 `skills/_lib/orchestrator_entry.sh::_resolve_project_root`），按提案的 per-root 规则分治：**state/registry → 主仓根**，**artifacts → 权威副本（worktree 根）**。不新造第四种解析。

**Tech Stack:** bash 5+、bats-core 1.10+、既有 `tests/e2e/_lib/{isolation,script_smoke}.bash`、git worktree。

**Spec reference:** `.rddf/improvements/add-worktree-script-smoke-matrix.md`（已批准，per-root 规则见其「架构依据」段）。

---

## File Structure

### Production Code (modified)

| File | Modification |
|---|---|
| `skills/rdd-builder/scripts/phase2_execute.sh:13` | state 根 = 主仓；建树落 `$MAIN/.rddf/wt/<name>` |
| `skills/rdd-builder/scripts/phase2_5_review.sh:7` | handoff 写入主仓 state 根 |
| `skills/rdd-builder/scripts/phase3_archive.sh:22` | gate root / state root 均为主仓根 |
| `skills/rdd-verifier/scripts/scan_queue.sh:13` | 显式声明「artifacts 根 = toplevel」，注释说明不是 state 根 |
| `skills/rdd-doctor/scripts/doctor.sh:12` | state 根 = 主仓根（AC-7 裁决） |
| `skills/rdd-verifier/scripts/run_verification.sh:61-80` | 不改；纳入回归锁 |

### Tests (new)

| File | Coverage |
|---|---|
| `tests/e2e/_lib/worktree_cwd.bash` | 真实 linked worktree fixture + 非交互调用器（`env -u` + `timeout` + `</dev/null`） |
| `tests/e2e/script/test_worktree_cwd_scripts.bats` | S-1/S-2/S-3/S-4 场景 + AC-1/AC-2 断言矩阵 |
| `tests/integration/test_worktree_state_authority.bats` | 2 条语义断言（state 落主仓 / `review_status` 不丢） |

---

### Task 1: 场景 harness（真实 linked worktree + 非交互调用器）

**Files:**
- Create: `tests/e2e/_lib/worktree_cwd.bash`

- [ ] **Step 1: Write the failing test**

`tests/e2e/script/test_worktree_cwd_scripts.bats` 里先写一个最小用例：`worktree_cwd::setup` 建出 `<tmp>/main` + `<tmp>/main/.rddf/wt/demo` 且 `git -C <wt> rev-parse --show-toplevel` == `<wt>`。

- [ ] **Step 2: Run test to verify it fails**

`bats tests/e2e/script/test_worktree_cwd_scripts.bats` ⇒ FAIL（helper 不存在，`worktree_cwd::setup: command not found`）。

- [ ] **Step 3: Write minimal implementation**

`worktree_cwd::setup`（git init + 初始 commit + `git worktree add`）与 `worktree_cwd::run`（`env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT timeout "$t" bash <script> ... </dev/null`，cwd=worktree）。复用 `script_smoke::setup_fake_project` 的 fake repo 骨架。

- [ ] **Step 4: Run test to verify it passes**

同命令 ⇒ PASS。

- [ ] **Step 5: Defer commit**

随本 change 的聚合 commit 一起提交（worktree-internal）。

---

### Task 2: S-1 —— `phase3_archive.sh` 从 worktree cwd 运行不得拼出翻倍路径

**Files:**
- Modify: `skills/rdd-builder/scripts/phase3_archive.sh:22`
- Test: `tests/e2e/script/test_worktree_cwd_scripts.bats`

- [ ] **Step 1: Write the failing test**

用例 `S-1: phase3 from worktree cwd — no doubled path`：在 worktree cwd 跑 `phase3_archive.sh demo`，断言 stderr 不含正则 `/.rddf/wt/[^/]+/.rddf/wt/`，且退出码 ∈ {0, 3}（期望表）。

- [ ] **Step 2: Run test to verify it fails**

`bats -f "S-1" tests/e2e/script/test_worktree_cwd_scripts.bats` ⇒ FAIL（stderr 出现 `<wt>/.rddf/wt/demo` 翻倍路径，与 2026-12-05 实测一致）。

- [ ] **Step 3: Write minimal implementation**

`:22` 改为 canonical 主仓根：`PROJECT_ROOT="${PROJECT_ROOT:-$(bash "$REPO_ROOT/skills/_lib/orchestrator_entry.sh" --print-root 2>/dev/null || pwd)}"` 等价实现——优先复用 `_lib/cli/__main__.py::resolve_project_root` 的 bash 镜像（`orchestrator_entry.sh::_resolve_project_root`），**不内联第四种解析**。

- [ ] **Step 4: Run test to verify it passes**

同命令 ⇒ PASS；再跑 `bats tests/integration/test_rdd_builder_phase3_archive.bats tests/integration/test_phase3_archives_in_main_repo.bats` 确认主仓行为不变。

- [ ] **Step 5: Defer commit**

聚合 commit。

---

### Task 3: S-2 —— `phase2_execute.sh` 从 worktree cwd 运行不得嵌套建树

**Files:**
- Modify: `skills/rdd-builder/scripts/phase2_execute.sh:13`
- Test: `tests/e2e/script/test_worktree_cwd_scripts.bats`

- [ ] **Step 1: Write the failing test**

用例 `S-2: phase2 from worktree cwd — no nested worktree`：worktree cwd 跑 `phase2_execute.sh demo2`，断言 `git worktree list --porcelain` 中不以 `"$(pwd -P)"/` 为前缀出现新条目（尾斜杠防 demo/demo2 误匹配）。

- [ ] **Step 2: Run test to verify it fails**

`bats -f "S-2" ...` ⇒ FAIL（`<wt>/.rddf/wt/demo2` 被创建并残留）。

- [ ] **Step 3: Write minimal implementation**

`:13` 改为 canonical 主仓根（同 Task 2 的 resolver 镜像），使 `.rddf/wt/` 恒落主仓；`:224-240` 的 fail-closed 逻辑保持不变。

- [ ] **Step 4: Run test to verify it passes**

`bats -f "S-2" ...` ⇒ PASS；`bats tests/integration/test_phase2_worktree_creation_fail_closed.bats tests/integration/test_phase2_carry_artifacts.bats tests/integration/test_phase2_prereq_check.bats` 保持绿。

- [ ] **Step 5: Defer commit**

聚合 commit。

---

### Task 4: S-3 —— `phase2_5_review.sh` 的 state 写入落主仓

**Files:**
- Modify: `skills/rdd-builder/scripts/phase2_5_review.sh:7`
- Test: `tests/integration/test_worktree_state_authority.bats`

- [ ] **Step 1: Write the failing test**

语义断言：worktree cwd 跑 `phase2_5_review.sh demo --auto-approve` 后，**主仓** `.rddf/state/builder/demo.json::review_status` 被更新，且 worktree 的 `.rddf/state/` 无新文件。

- [ ] **Step 2: Run test to verify it fails**

`bats tests/integration/test_worktree_state_authority.bats` ⇒ FAIL（`review_status` 落在 worktree，主仓无变化）。

- [ ] **Step 3: Write minimal implementation**

`:7` 的 `PROJECT_ROOT` 改为 canonical 主仓根；`:63-75` 的 `update_builder_handoff("$PROJECT_ROOT", …)` 因此落主仓 state。

- [ ] **Step 4: Run test to verify it passes**

同命令 ⇒ PASS；`bats tests/integration/test_phase25_shows_implementation_state.bats` 保持绿。

- [ ] **Step 5: Defer commit**

聚合 commit。

---

### Task 5: S-4 —— 读侧显式化（`scan_queue.sh` artifacts 根 / `doctor.sh` state 根）

**Files:**
- Modify: `skills/rdd-verifier/scripts/scan_queue.sh:13`
- Modify: `skills/rdd-doctor/scripts/doctor.sh:12`
- Test: `tests/e2e/script/test_worktree_cwd_scripts.bats`

- [ ] **Step 1: Write the failing test**

用例 `S-4: read side under worktree cwd`：worktree cwd 跑 `scan_queue.sh` ⇒ 输出必须含该 change（不是只看 rc=0）；`doctor.sh` ⇒ 无 traceback、退出码在文档化集合内。

- [ ] **Step 2: Run test to verify it fails**

`bats -f "S-4" ...` ⇒ FAIL（doctor 把 worktree 缺失的 state 报成 CRITICAL，或 scan_queue 输出为空）。

- [ ] **Step 3: Write minimal implementation**

`scan_queue.sh`：保留 `--show-toplevel`（artifacts 根 = 当前 worktree 是**正确**的），加注释显式声明「这不是 state 根」；`doctor.sh`：state 根改为 canonical 主仓根（AC-7 裁决），不做 cwd 推断。

- [ ] **Step 4: Run test to verify it passes**

`bats -f "S-4" ...` ⇒ PASS；`bats tests/integration/test_verifier_discovery_stale_assertions.bats` 保持绿。

- [ ] **Step 5: Defer commit**

聚合 commit。

---

### Task 6: `run_verification.sh` 回归锁 + 翻倍路径全局断言

**Files:**
- Modify: `tests/e2e/script/test_worktree_cwd_scripts.bats`

- [ ] **Step 1: Write the failing test**

断言：6 个入口全部场景跑完后，汇总 stderr 不含 `/.rddf/wt/[^/]+/.rddf/wt/`；`run_verification.sh` 在 worktree cwd 下解析出的 root == 主仓根（回归锁，防止它被后续重构改坏）。

- [ ] **Step 2: Run test to verify it fails**

`bats tests/e2e/script/test_worktree_cwd_scripts.bats` ⇒ Task 2-5 修好前 FAIL。

- [ ] **Step 3: Write minimal implementation**

无生产代码改动；补断言矩阵与期望结果表（每行写明成功码 / 预期拒绝码）。

- [ ] **Step 4: Run test to verify it passes**

同命令 ⇒ PASS。

- [ ] **Step 5: Defer commit**

聚合 commit。

---

### Task 7: 零污染快照 + 语义断言落地（AC-5）

**Files:**
- Modify: `tests/e2e/script/test_worktree_cwd_scripts.bats`
- Test: `tests/integration/test_worktree_state_authority.bats`

- [ ] **Step 1: Write the failing test**

用 `isolation::snapshot_repo_state` 在场景前后对真实仓做 snapshot/verify：`.rddf/`、`openspec/`、`.rddf/wt/` 无新增；fixture 主仓 `git status --porcelain` 无非预期差异。

- [ ] **Step 2: Run test to verify it fails**

`bats tests/e2e/script/test_worktree_cwd_scripts.bats` ⇒ FAIL（若任一场景写进真实仓）。

- [ ] **Step 3: Write minimal implementation**

所有 fixture 用 `mktemp -d` + `teardown`（`rm -rf` + `git worktree prune`）；调用器已带 `env -u` + `timeout` + `</dev/null`。

- [ ] **Step 4: Run test to verify it passes**

同命令 ⇒ PASS。

- [ ] **Step 5: Defer commit**

聚合 commit。

---

### Task 8: 变红演练记录 + 全量回归（AC-3 / AC-6）

**Files:**
- Modify: `tests/e2e/script/test_worktree_cwd_scripts.bats`（注释）+ `.rddf/reviews/`（演练记录）

- [ ] **Step 1: Write the failing test**

无新测试：按提案「实施记录要求」逐条演练，记录**命令 + 失败断言名**（不接受「必红」）。

- [ ] **Step 2: Run test to verify it fails**

每条演练：改回 `PROJECT_ROOT="$(pwd)"` ⇒ 断言红在指定位置；恢复后 ⇒ 绿。

- [ ] **Step 3: Write minimal implementation**

无生产代码改动；演练结果写入验收报告。

- [ ] **Step 4: Run test to verify it passes**

`./test.sh --full --regression` 全绿或仅 baseline 已知失败；主仓 cwd 的既有测试全绿（AC-6）。

- [ ] **Step 5: Defer commit**

聚合 commit。
