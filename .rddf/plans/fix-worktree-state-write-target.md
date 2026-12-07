# fix-worktree-state-write-target

**Goal**: 让 5 个上游阶段入口（P0 / P1 / P1.5 / planner entry / planner exit）在 **cwd 位于 linked worktree 且未显式设置 `PROJECT_ROOT`** 时 **fail-loud 拒绝**（rc=3 + stderr 给可执行的 main 根路径），从而关掉「state 写进 worktree 的 gitignored 副本 ⇒ 静默丢失」这一缺陷类；**不改任何写点落点**（不做根解析分治）。

**Architecture**: 判据下沉为 `_lib/worktree.sh::guard_stage_script_cwd`（`0` 放行 / `3` 拒绝且消息已打印）。判据 = `--git-dir` 与 `--git-common-dir` 各自 abspath 后**比较不等**（+ `--show-superproject-working-tree` 非空则短路放行）。这与 Python 侧既有 `_lib/cli/__main__.py::_is_in_worktree()` **同一判据**，不是第三套口径；也不在 5 个脚本里内联 git 探测（归档 change `2026-12-05-add-worktree-script-smoke-matrix` 的 design.md:30 明确否决「每脚本内联」）。5 个脚本各插 3 行，位置**必须在** `PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}"` 之前（判定用 `${PROJECT_ROOT:-}`，赋值后判恒假）。所有探测 **fail-open**（git / helper 不可得 ⇒ 放行、按今日行为继续）——这是诊断型守卫，不是安全门。

**Tech Stack**: bash（`_lib/worktree.sh` + 5 个入口脚本）、bats（`tests/integration` + `tests/e2e/_lib/worktree_cwd.bash` 真 linked-worktree fixture）、Markdown（2 个 SKILL.md + 1 篇主题文档）。

## 审查记录

**metis**（planner 阶段第 2 轮，模型 `opencode-go/deepseek-v4.1-flash`）：17 条 finding 全部并入 improvement（三处事实错误：守卫判据、`.rddf/plans/` 失败链定性、AC 计数；补 AC-1..AC-12 与边界 12 条）。

**已排除的替代方案**：

| 方案 | 否 |
|---|---|
| 5 个脚本统一改 `PROJECT_ROOT="${PROJECT_ROOT:-$(_rddf_state_root)}"`（P2/P2.5/P3 的写法） | 这 5 个入口是**混合根**：既有 state 写点、又有 artifact 读写（`openspec/changes/<c>/**`、`.rddf/plans/<c>.md`、`AGENTS.md`）⇒ 统一迁根会把 artifact 写/读迁到主仓陈旧副本（design.md:31 已否决的形态） |
| 每脚本内联 `git rev-parse` 探测 | 第三/第四份复制；且消息文案会 5 份漂移（design.md:30） |
| 判据用 `--show-toplevel != main_repo_root`（顺带覆盖「cwd 是主仓子目录」） | 会扩大触发面（子目录 cwd 现状未被判为缺陷），本 change 不扩范围 ⇒ 子目录形态登记为已知未覆盖（improvement 边界段） |
| 判据用 `--git-common-dir` 命中 `*/.git/worktrees/*` | **实测永不成立**（linked worktree 里该值 = `<main>/.git`）⇒ 守卫会静默失效 |
| 加逃生阀（`--allow-worktree-cwd` / `RDDF_ALLOW_WORKTREE_CWD`） | 显式 `PROJECT_ROOT` 已是逃生阀，第二个旋钮只会让「谁覆盖谁」变模糊 |
| fail-closed（helper 缺失也拒绝） | 诊断型守卫；在合法主仓上下文里因缺 helper 拒绝 P0 的代价远大于收益 |

**Risks / Assumptions**：

- **假设**：`tests/e2e/_lib/worktree_cwd.bash::setup` 建的是**真** linked worktree（`git worktree add`）⇒ 新判据能看见它（注意：该 harness 的 `:27` 只断言 `--show-toplevel == WT`，**不保证** `--git-dir != --git-common-dir`；Task 1 的用例自带该断言）。
- **保留的不做项**：不改 `.rddf/plans/` 的 tracked 属性与 P2 `_carry_artifacts`；不改 `worktree.sh::main_repo_root` 里既有的 `*/.git/worktrees/*` 死分支；不修「cwd 是主仓子目录」同族形态；不改 `planner_handoff.py` 的无锁写。

---

### Task 1: 判据 helper（可红可绿的单元锁）

**Files:**
- Modify: `_lib/worktree.sh`（新增 `guard_stage_script_cwd`；紧邻既有 `main_repo_root`，复用其口径注释风格）
- Test: `tests/integration/test_worktree_stage_guard.bats`（新建）

- [x] **Step 1: Write the failing test**
  新建 `tests/integration/test_worktree_stage_guard.bats`（`load ../test_helper`，真 linked-worktree fixture 用 `tests/e2e/_lib/worktree_cwd.bash::setup`），4 条用例：
  1. 主仓 cwd、`PROJECT_ROOT` unset ⇒ `guard_stage_script_cwd` 返回 0、stderr 为空；
  2. linked worktree cwd、`PROJECT_ROOT` unset ⇒ 返回 3、stderr 同时含 main 根 realpath 与 `PROJECT_ROOT`；
  3. 显式 `PROJECT_ROOT=<主仓>`（cwd 在 worktree）⇒ 返回 0；
  4. 非 git 目录 ⇒ 返回 0；
  5. 前置自检：fixture 里 `git rev-parse --git-dir != --git-common-dir`，且 child 里 `PROJECT_ROOT` 确为 unset（`test_helper.bash:16` 全局 export 会造成假绿）。
- [x] **Step 2: Run test to verify it fails** —— `bats tests/integration/test_worktree_stage_guard.bats` ⇒ 红（函数不存在）。
- [x] **Step 3: Write minimal implementation** —— `_lib/worktree.sh` 加 `guard_stage_script_cwd()`：`[ -n "${PROJECT_ROOT:-}" ] && return 0`；`--show-superproject-working-tree` 非空 ⇒ `return 0`；`--git-dir` / `--git-common-dir` 各自 abspath（相对值按 cwd 拼接）后不等 ⇒ 打印单行消息（含 realpath 主仓根、点名 `PROJECT_ROOT`）⇒ `return 3`；其余（含 git 不可用 / 空输出）⇒ `return 0`。所有探测 `|| true` 或置于 `if` 条件内（`set -e` 安全）。
- [x] **Step 4: Run test to verify it passes** —— 同一 bats 命令 ⇒ 绿；`bash -n _lib/worktree.sh` 通过。
- [x] **Step 5: Defer commit** —— 不在本步提交。

### Task 2: 5 个入口接入守卫

**Files:**
- Modify: `skills/rdd-builder/scripts/phase0_approval.sh`
- Modify: `skills/rdd-builder/scripts/phase1_plan.sh`
- Modify: `skills/rdd-builder/scripts/phase1_5_deps.sh`
- Modify: `skills/rdd-planner/scripts/planner_stage_entry.sh`
- Modify: `skills/rdd-planner/scripts/planner_stage_exit.sh`
- Test: `tests/integration/test_worktree_stage_guard.bats`（追加用例）

- [x] **Step 1: Write the failing test** —— 在同一 bats 文件追加：
  - 5 个入口各 1 条：cwd=worktree + `PROJECT_ROOT` unset ⇒ rc=3 且 stderr 含 main realpath 与 `PROJECT_ROOT`（`env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT` + `timeout` + `</dev/null`）；
  - 主仓正向对照 1 条：`phase1_plan.sh` 在主仓 cwd ⇒ 无守卫行且仍写 `<main>/.rddf/plans/<c>.md`；
  - 零写入 1 条：同 G1 场景下 worktree 侧 `.rddf/state/`、`.rddf/plans/` 未创建，主仓 `openspec/changes/<c>/**` 与 `.rddf/plans/<c>.md` 逐文件 `cmp -s` 不变；
  - 静态形状 1 条：每个脚本里守卫调用行的行号 **小于** `PROJECT_ROOT="${PROJECT_ROOT:-` 行的行号。
- [x] **Step 2: Run test to verify it fails** —— 同一 bats 命令 ⇒ 红（5 条触发用例 rc=0 或 2）。
- [x] **Step 3: Write minimal implementation** —— 每个脚本在第 6/7 行**之前**插入：source 同级 `_lib/worktree.sh`（按既有 `PKG_ROOT` 解析顺序，不可得则跳过 = fail-open），随后 `guard_stage_script_cwd || exit $?`。不改任何既有 `exit` 码与写点。
- [x] **Step 4: Run test to verify it passes** —— 同一 bats 命令 ⇒ 全绿；`bash -n` 5 个脚本；`bash tests/scripts/check_test_isolation.sh` 绿（守卫消息里的路径字面量已锚定或 `# isolation-ok:`）。
- [x] **Step 5: Defer commit** —— 不在本步提交。

### Task 3: 文档登记执行位置与 rc=3

**Files:**
- Modify: `skills/rdd-builder/SKILL.md`
- Modify: `skills/rdd-planner/SKILL.md`
- Modify: `docs/architecture/workflow-phases.md`

- [x] **Step 1: 写判据（可机判）** —— 断言三处文档各含「linked worktree」+「rc=3」语义（作为 `check_md_links.py` 之外的一次性 grep 判据写进本 task 的验收行）。
- [x] **Step 2: 先跑判据看红** —— `grep -L 'rc=3' <三处>` ⇒ 红。
- [x] **Step 3: 写最小改动** —— builder SKILL.md 在 P0/P1/P1.5 执行段、planner SKILL.md 在 entry/exit 段各 +1 行：「阶段脚本只在项目根执行；cwd 位于 linked worktree 且未设 `PROJECT_ROOT` 时 rc=3 拒绝」；`workflow-phases.md` 登记 rc=3 语义。
- [x] **Step 4: 验证** —— 同一 grep 判据 ⇒ 绿；`./test.sh --gates` 绿（markdown drift gate 覆盖这三处）。
- [x] **Step 5: Defer commit** —— 不在本步提交。

### Task 4: 全量回归与收尾

**Files:**
- Modify: `tests/fixtures/proposals_corpus_snapshot.json`（若本 change 期间再次改动 tracked improvement 才需要；否则不动）

- [x] **Step 1: 跑受影响面** —— `bats tests/integration/test_root_anchoring_residue.bats tests/integration/test_phase_root_anchoring.bats tests/integration/test_planner_stage_exit_awaiting.bats tests/integration/test_planner_stage_graceful_degradation.bats tests/integration/test_planner_stage_no_inline_python.bats tests/integration/test_rdd_builder_phase0_auto_pick.bats tests/integration/test_rdd_builder_phase0_llm.bats tests/integration/test_rdd_builder_phase0_missing_source.bats tests/integration/test_rdd_builder_phase0_source_resolution.bats tests/e2e/script/test_worktree_cwd_scripts.bats`。
- [x] **Step 2: 记录基线** —— 若红，先判定是否本次引入（`git stash` 前后对比），不静默归因。
- [x] **Step 3: 反向演练（AC-8）** —— 临时把判据改成恒 false / 恒 true，确认 AC-2 / AC-3+AC-7 分别变红；恢复后全绿；把结果写进 change 的验证段。
- [x] **Step 4: 全量** —— `./test.sh --full --regression` ⇒ 全绿或仅 baseline 已知失败。
- [x] **Step 5: Defer commit** —— 聚合提交 = worktree-internal commit（见 change 的 validation 段）。
