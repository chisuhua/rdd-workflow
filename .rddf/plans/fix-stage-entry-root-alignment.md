# fix-stage-entry-root-alignment

**Goal**: 把上游阶段入口的守卫从「不是 linked worktree」收紧为「cwd 身份必须是项目根」，覆盖今天**静默**的「主仓子目录」形态；同时把「哪些脚本的根写法已登记」从字面 grep 换成**有界、可自测**的分类表，让下一次出现新根写法时机制自己会红。

**Architecture**: 两处最小改动 + 一处机制补齐。(1) `_lib/worktree.sh::guard_stage_script_cwd` 换判据：`pwd -P` == `git rev-parse --show-toplevel` 的物理路径，且该 toplevel 不是 linked worktree（`--absolute-git-dir != --git-common-dir` 归一后比较）；子目录优先报 `subdirectory of the project root`，根上是 worktree 报 `linked worktree`。天然覆盖「主仓子目录」，且对 `--separate-git-dir` / `GIT_DIR`+`GIT_WORK_TREE` 不产生假阳（这两个形态 cwd == toplevel 且 git-dir == common-dir）。(2) 新增 `tests/unit/test_stage_entry_root_write_points.py`：universe 限定为「写 `.rddf/state/**` 的阶段入口」（显式 10 文件清单），每条登记 `(file, pattern_id, root_role, disposition)`，三个断言 = 所有 state 写点已登记 / 登记项仍命中 / 登记目标存在；canary fixture 保证正则不失效。(3) 文档与 docstring 同步收紧后语义。

**Tech Stack**: bash（`_lib/worktree.sh`、bats 集成测试）、Python 3.9+（pytest 分类表扫描器，stdlib only）、openspec 1.14（spec delta 校验）。

## 审查记录

**metis**（planner 阶段，第 1 轮，15 条 finding）：已逐条并入 improvement `fix-stage-entry-root-alignment` 的头部表。关键反转：AC-8 改为「18 条不变 + 1 条翻转 + 新增」；变异演练降级为 PR 证据；分类表 universe 从「全仓 88 处 `show-toplevel`」收窄到「写 `.rddf/state/**` 的阶段入口」；delta 载体只 MODIFIED（生成器单模式）。

**oracle 无需**（不是架构决策变更；段 1 只收紧既有守卫的判定范围，段 2 的架构裁决已在上游由用户确认）。

**Risks / Assumptions**:

- 假设 `git rev-parse --show-toplevel` 返回物理路径（symlink 已解析）—— 实测成立；若在大小写不敏感 FS 上返回逻辑路径，两侧都 `cd … && pwd -P` 已兜住。
- 子目录优先于 worktree：worktree 子目录同时满足两条，消息固定报 `subdirectory of the project root`（AC-2 机判）。
- 显式 `PROJECT_ROOT` / `RDDF_PROJECT_ROOT` 的放行**只按 `PROJECT_ROOT` 判**（既有语义，不改）：`phase0_approval.sh` 等 5 个入口都读 `PROJECT_ROOT`。
- 不改 state-only 入口（`write_arch_handoff.sh` / `arch_quality_report.sh`）—— 段 2，另开 change。

---

### Task 1: 守卫谓词收紧为 cwd 身份判定

**Files:**
- Modify: `_lib/worktree.sh`（`guard_stage_script_cwd` 判据与消息；`main_repo_root` 不动）
- Test: `tests/integration/test_worktree_stage_guard.bats`

- [ ] **Step 1: Write the failing test**
  1. **翻转** `tests/integration/test_worktree_stage_guard.bats:132` 的「主仓子目录 cwd => 0」为「=> 3 + stderr 含 `subdirectory of the project root` 与 canonical 根」；
  2. 新增「worktree 子目录 => 3，且理由是 `subdirectory`（优先级固定，不报 `linked worktree`）」；
  3. 新增形态：symlink 进主仓 ⇒ 0；symlink 进 worktree ⇒ 3；`--separate-git-dir` 仓根 ⇒ 0；bare 仓 ⇒ 0；cwd 已删除 ⇒ 0（fail-open）。
- [ ] **Step 2: Run test to verify it fails** —— `bats tests/integration/test_worktree_stage_guard.bats` ⇒ 子目录两条红（旧实现 rc=0），其余绿。
- [ ] **Step 3: Write minimal implementation**
  `guard_stage_script_cwd` 改为：

  ```bash
  [ -n "${PROJECT_ROOT:-}" ] && return 0
  command -v git >/dev/null 2>&1 || return 0
  super=$(git rev-parse --show-superproject-working-tree 2>/dev/null) || super=""
  [ -n "$super" ] && return 0
  physical_cwd=$(cd "$(pwd)" 2>/dev/null && pwd -P) || return 0
  toplevel=$(git rev-parse --show-toplevel 2>/dev/null) || return 0
  [ -n "$toplevel" ] || return 0
  toplevel_phys=$(cd "$toplevel" 2>/dev/null && pwd -P) || return 0
  if [ "$physical_cwd" != "$toplevel_phys" ]; then
      reason="subdirectory of the project root"
  else
      git_dir=$(git rev-parse --absolute-git-dir 2>/dev/null) || return 0
      common_dir=$(cd "$(git rev-parse --git-common-dir 2>/dev/null)" 2>/dev/null && pwd -P) || return 0
      [ "$git_dir" = "$common_dir" ] && return 0
      reason="linked worktree"
  fi
  main_root=$(main_repo_root)
  printf '❌ ... cwd=%s（%s）；请 cd %s 后重跑 ...\n' "$(pwd)" "$reason" "$main_root" "$main_root" >&2
  return 3
  ```

  要求：每条探测失败都 `return 0`（fail-open，不得在 `set -e` 的调用方里崩）；消息同时含固定 reason token 与 `main_root`。
- [ ] **Step 4: Run test to verify it passes** —— 同一 bats 命令全绿；再跑 `./test.sh --gates`。
- [ ] **Step 5: Defer commit** —— 不在本步提交。

### Task 2: 有界分类表 + 自测扫描器

**Files:**
- Create: `tests/unit/test_stage_entry_root_write_points.py`
- Create: `tests/fixtures/stage_entry_root_patterns/`（5 个 canary 样例）
- Modify: `_lib/worktree.sh`（`guard_stage_script_cwd` docstring 的判据说明）

- [ ] **Step 1: Write the failing test**
  1. `UNIVERSE` 显式 10 个文件：5 个 mixed 入口（`phase0_approval.sh` / `phase1_plan.sh` / `phase1_5_deps.sh` / `planner_stage_entry.sh` / `planner_stage_exit.sh`）+ 2 个 state-only（`write_arch_handoff.sh` / `arch_quality_report.sh`）+ 2 个 deps（`deps_iteration_sync.sh` / `deps_render_report.sh`）+ `scripts/approve_proposal.sh`；
  2. `ENTRIES` = `(file, pattern_id, root_role, disposition, reason)`，`root_role ∈ {tool, artifact, state}`、`disposition ∈ {aligned, guarded, read-only, waived, legacy, registered}`、`reason` 为**枚举**（`state-root-ok` / `mixed-guarded` / `state-only-pending` / `tool-root-by-design` / `legacy-adr-0025` / `registered-segment-2`）；
  3. 五个断言：universe 文件都存在；**每个**含 `.rddf/state` 的行都命中某条登记（按 `(file, pattern_id)`，不按行号）；每条登记仍在文件中命中（过期 ⇒ 红）；`disposition=registered` 指向的 improvement 文件存在、`legacy` 指向 ADR-0025；canary 样例（`${PROJECT_ROOT:-$(pwd)}` / `${PROJECT_ROOT:-$(git rev-parse --show-toplevel … || pwd)}` / `${PROJECT_ROOT:-$(_rddf_state_root)}` / `RDDF_PROJECT_ROOT:-$(pwd)` / `local PROJECT_ROOT=`）逐条能被扫描器识别。
- [ ] **Step 2: Run test to verify it fails** —— `python3 -m pytest tests/unit/test_stage_entry_root_write_points.py -q` ⇒ 红（文件不存在）。
- [ ] **Step 3: Write minimal implementation** —— 扫描器用 `re` 逐行匹配（`pattern_id` 即正则串）；`UNIVERSE` 外的命中**不计入**，但有断言「universe 外命中数不增长」（记录成常量，新增外部命中 ⇒ 提示升级，不直接红）。docstring 写明与 `test_resolve_project_root_toplevel_allowlist.py` 的**互斥**：该测试管 resolver/spec 的表述面，本测试管 stage 入口的 state 写点面。
- [ ] **Step 4: Run test to verify it passes** —— 同一 pytest 命令全绿；`./test.sh --quick` 无回归。
- [ ] **Step 5: Defer commit**。

### Task 3: 文档反回归 + delta 校验

**Files:**
- Modify: `docs/architecture/workflow-phases.md`（「主仓及其子目录两者相等 ⇒ 放行」「同族判据」两处措辞）
- Modify: `_lib/worktree.sh`（`guard_stage_script_cwd` docstring 的「同源」→「相关但不等价」）
- Modify: `skills/rdd-builder/SKILL.md`、`skills/rdd-planner/SKILL.md`（执行位置段补「主仓子目录也拒绝」）
- Test: `tests/unit/test_stage_entry_root_write_points.py`（文档措辞断言）

- [ ] **Step 1: Write the failing test** —— 在分类表测试里加一条：活文档中 `主仓及其子目录` / `同源` 的出现次数为 0（限定 4 个文件）。
- [ ] **Step 2: Run test to verify it fails** —— 同上 pytest ⇒ 红（旧措辞仍在）。
- [ ] **Step 3: Write minimal implementation** —— 改 4 个文件措辞：守卫**严格强于** Python `_is_in_worktree`（额外拒绝主仓子目录）；原因 token 两枚；子目录优先级。delta 已在 P0 生成（`openspec/changes/fix-stage-entry-root-alignment/specs/consolidate-resolve-project-root-helpers/spec.md`），本步只校验：`openspec validate fix-stage-entry-root-alignment --strict` 绿且既有场景 `worktree-cwd-rejected-loudly` 逐字保留。
- [ ] **Step 4: Run test to verify it passes** —— pytest 绿 + `./test.sh --gates` + `./test.sh --quick` 全绿。
- [ ] **Step 5: Defer commit** —— 三个 Task 完成后按 P2.5 评审，再统一提交。
