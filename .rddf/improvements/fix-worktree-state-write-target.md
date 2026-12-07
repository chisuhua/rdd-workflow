---
优先级: P2
来源: 2026-12-05 `add-worktree-script-smoke-matrix` 的具名 gap（design.md 登记为 `backlog：P0/P1 入口的 worktree 根解析修复`）—— 2026-12-07 逐入口逐写点核实：5 个上游阶段入口在 cwd=linked worktree 时把 state 写进 gitignored 的 worktree 副本 ⇒ 静默丢失、无报错
阶段: phase-4
分类: core-impl
类型: fix
状态: ✅ **已完成并归档**（2026-12-08 归档，目录 `2026-12-08-fix-worktree-state-write-target`）·
  原记录：已批准（2026-12-07 · planner · metis 第 2 轮 P0 全闭 · 方案取 fail-loud 守卫）
主题: 多方对称与回归
依赖: add-worktree-script-smoke-matrix（per-root 规则已于 2026-12-05 裁决并实施；本稿只加**守卫**，不做根解析分治）
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

**优先级**: P2 | **来源**: 2026-12-05 具名 gap + 2026-12-07 逐写点核实 | **阶段**: phase-4 | **分类**: core-impl | **类型**: fix

## metis 审查结论（第 2 轮 · 2026-12-07 · 权威轮）

上一轮记录（commit `f62248e5`）保留在 git 历史，但没有对应的实际 metis 会话 ⇒ 不作为审查凭据。**本轮是实际执行的一轮**，其材料驱动了下面的 P0 修订。metis 只产出材料（无判定行）；每条处置由 planner 作出并写在此表。

| # | finding（metis） | 处置 |
|---|---|---|
| P0-1 | 守卫判据写错：linked worktree 里 `git rev-parse --git-common-dir` = `<main>/.git`（**不含** `worktrees` 段）⇒ 按原稿写法守卫**永不触发**，AC 只会全红 | 已改为调用新增的 `_lib/worktree.sh::guard_stage_script_cwd`，判据 = `--git-dir` 与 `--git-common-dir` 各自 abspath 后**比较不等**（+ `--show-superproject-working-tree` 短路）。该判据在 Python 侧已有先例（`_lib/cli/__main__.py::_is_in_worktree`）⇒ 不是新口径 |
| P0-2 | 「`PROJECT_ROOT` 是否显式设置」的判定必须早于默认化赋值 —— 5 个脚本第 6/7 行就赋了默认值，赋值后判定恒为 false | 已写入技术约束：守卫块必须**文本上位于** `PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}"` 之前，判定用 `${PROJECT_ROOT:-}`；并给可机判形状（守卫标记行号 < 默认化行号，一条 bats 覆盖 5 文件） |
| P0-3 | 两稿矛盾无权威序（旧稿 `add-worktree-script-smoke-matrix.md:72` 说 `phase1_5_deps.sh` 排除、`.rddf/plans/` 是真 gap；本稿相反） | 已在「架构依据」定权威序：**代码事实 > 本稿 > 旧稿 addendum**；旧稿按其既有惯例追加更正行（不追溯改写原文），并同 commit 刷新语料快照 |
| P0-4 | `.rddf/plans/` 漂移的真实形态被写错：不是「复现不出来」，而是**真存在但响亮** —— P2 在 `EXEC_DIR` 查 plan（`:397-402`，缺 ⇒ exit 3），carry 源在 `PROJECT_ROOT`（`:174-177`，源缺 `continue`）；只有当 plan 落在**另一个** worktree（或该树已删）才缺 | 已改写「触发路径」并补场景 G5（含复现步骤）；它仍**不进修复范围**（守卫后不可达），但必须有场景事实与 AC（守卫须先于 `phase1_plan.sh:31 mkdir -p`） |
| P0-5 | 守卫消息只要求「含 main_root 与 worktree 字样」⇒ 用户照 `RDDF_PROJECT_ROOT` 设会**永远打转**（这 5 个脚本只认 `PROJECT_ROOT`） | 已定死消息模板：必须点名「本脚本读 `PROJECT_ROOT`，不读 `RDDF_PROJECT_ROOT`」 |
| P0-6 | 5 份逐字复制 + 「5 文件文本相同」的断言 = 奖励复制粘贴、惩罚重构，且违反已归档 change `design.md:30`（否决「每脚本内联 git 探测」） | 已改为 **1 个 helper + 5 处调用**（消息文本单一真源）；删掉「每份约 5 行同一段文本」约束 |
| P1-7 | 「既有退出码 3」是假的：这 5 个脚本今日**没有** `exit 3`（只有 0/1/2/6） | 已改口径为「**新增** 3（前置条件拒绝），与 P2/P3 同码」，并在文档登记 rc=3 语义 |
| P1-8 | 缺「主仓正向对照」AC ⇒ 「守卫恒触发」的坏实现能通过原 AC-1+AC-3 | 新增 AC-3（主仓 cwd 不触发且仍写主仓） |
| P1-9 | 缺「守卫先于任何写/交互」AC ⇒ 守卫排在 `mkdir -p` / `read -p` / `rddf feedback add` 之后也过 | 新增 AC-4（stdin 关闭 + 只读夹具 ⇒ rc=3） |
| P1-10 | 缺 fail-open 口径（git 缺失 / helper 不可得）。诊断型守卫不应 fail-closed，且 `set -e` 下 `x=$(git …)` 会直接崩在守卫里 | 新增边界条 + AC-7；实现须 `|| true` 或放 `if` 条件 |
| P1-11 | 原 AC-3 的「4 条」是错数：`test_root_anchoring_residue.bats` 实际 **6 条**（entry×2 / exit×3 / archive_gate×1）；且漏了另外 4 个会红的测试文件 | 已重写为 AC-9 并逐文件点名 |
| P1-12 | 守卫是拒绝不是修复 ⇒ 文档层缺「执行位置」规则时，它会变成反复摩擦 | In Scope 第 3 条：builder/planner 两个 SKILL.md + `docs/architecture/workflow-phases.md` 各 +1 行（rc=3 语义） |
| P2-13 | 判据必须可红可绿的**单元锁**先落地，否则 AC-1 全红也不告诉你判据错在哪 | AC-1 三态单元锁，要求先红后绿 |
| P2-14 | 语料快照：本稿与旧稿都是 tracked 且被 sha 冻结 ⇒ 不同步刷新必红 | AC-12（同 commit 跑 `refresh_proposals_corpus_snapshot.py`） |
| P2-15 | 漏掉一条支路：`phase0_approval.sh:473/478/483` 的 `rddf feedback add` 走 CLI canonical resolver ⇒ 落**主仓** append-only 审计面，而同轮 `write_builder_handoff` 落 worktree ⇒ split-brain | 已写进「触发路径」：本 change 仍判 P2，但**注明该支路留下不可回收的审计记录**（不是「重跑即恢复」形态） |
| P2-16 | `update_objectives_sentinel` 写 `AGENTS.md`（**tracked**）⇒ worktree 内会脏 `git status` | 已在逐写点表点明该后果（守卫顺带解决） |
| P2-17 | 子目录 cwd 属同族缺陷（`PROJECT_ROOT=$(pwd)` 指向子目录时 `.rddf/` 也写错地方） | **本稿不修**（会扩大触发面）；在「边界与不做的事」登记为已知未覆盖 |

## 架构依据

已落地的 per-root 规则（`openspec/changes/archive/2026-12-05-add-worktree-script-smoke-matrix/design.md`，实现 `d4e89fbf`）：**artifacts → 权威副本（worktree）**、**state/registry → canonical 主仓根**（`_lib/worktree.sh::main_repo_root`）。该 change 覆盖了 P2/P2.5/P3/scan_queue/doctor/run_verification 六个入口，**明确把 P0/P1/planner 的入口留作另案**（design.md:50 `backlog：P0/P1 入口的 worktree 根解析修复`；design.md:53-55 另记 `backlog：入口脚本根解析胶水抽取`）。

**两稿权威序**：代码事实 > 本稿 > `add-worktree-script-smoke-matrix.md` 的 2026-12-07 复核段（旧稿只作 addendum 更正，不改写原文；已归档 change 的 `design.md` 是终态，不动）。

**同一判据已有先例**：`_lib/cli/__main__.py::_is_in_worktree()` 就是用「`--git-common-dir` vs `--git-dir` 不等」判 linked worktree（并带 submodule 短路）。本稿在 bash 侧落同一判据，不是第三套口径；`worktree.sh::main_repo_root` 里那个 `*/.git/worktrees/*` 分支在实测下是死分支，属既有残留，本稿不改它。

### 逐入口逐写点核实表（2026-12-07，读代码得出）

| 入口（根解析行） | state 写点（落 `.rddf/state/**`） | artifact / 其他读写点 | cwd=worktree 时的丢失形态 |
|---|---|---|---|
| `skills/rdd-builder/scripts/phase0_approval.sh`（:14） | `:400` `write_builder_handoff`（整写，含 `approval_status`）、`:565` `update_builder_handoff`、`:552` `rdd-quick-context.json` | 读 `:70` `proposal.md`、`:141` AC 计数；写 `:313` `specs/<cap>/` delta、`:389` `proposal.md` | 主仓读不到 `approval_status` ⇒ builder P0 查不到批准态；且 `:473/478/483` 的 `rddf feedback add` 落**主仓**审计面 ⇒ **split-brain**（主仓记 rejected/deferred，handoff 一无所知，审计不可回收） |
| `skills/rdd-builder/scripts/phase1_plan.sh`（:7） | `:71` `record_tasks_snapshot`（`iteration.json::tasks_total`）、`:84` `update_builder_handoff` | `:31` `mkdir -p` + `:32` 写 `.rddf/plans/<c>.md`（**tracked**）、`:45` 写 `openspec/changes/<c>/tasks.md` | 任务计数与 handoff 落 worktree 副本；plan 只在该 worktree ⇒ 换树/删树后 P2 `plan file missing`（exit 3） |
| `skills/rdd-builder/scripts/phase1_5_deps.sh`（:7） | `:139` `update_builder_handoff`（`execution_mode_decision` + `deps_status`） | 读 `:78` `roadmap-meta.yaml`、`:29` legacy `.plan-handoff.json`（无 writer） | **执行模式决定丢失 ⇒ P2 静默回退到默认模式** |
| `skills/rdd-planner/scripts/planner_stage_entry.sh`（:6） | `:57` `python3 -m _lib.planner_handoff` ⇒ 写 `.rddf/state/.planner-handoff.json`（`planner_handoff.py`） | 读 `:22` `.planner-state.json` | builder P0 按名单查不到自己的 change |
| `skills/rdd-planner/scripts/planner_stage_exit.sh`（:6） | `:91` `python3 -m _lib.planner_handoff` | 读 `:22`/`:58` `.planner-state.json`、`:79` `.rddf/roadmap.md`；写 `:97-98` `update_objectives_sentinel`（**AGENTS.md 是 tracked** ⇒ worktree 内会脏 `git status`） | awaiting_builder 名单丢失 ⇒ builder 阶段不被推荐/派发 |

### 触发路径（据实改写，不夸大）

这 5 个入口都在**建树之前**运行；全仓**没有任何文档**指示在 worktree 里跑 P0/P1/planner 脚本（`skills/rdd-builder/SKILL.md:494` 讲的是「归档前先把 worktree 内未提交改动 commit 掉」，**不是**「阶段脚本以 worktree 为 cwd 运行」；`skills/rdd-planner/SKILL.md:125,131` 给的是从仓根相对路径调用）。

⇒ 触发路径属**未文档化的 agent 行为，未实测**。丢失形态分两档：

1. **静默档（本 change 修的对象）**：`.rddf/state/**` 写进 worktree 的 gitignored 副本 ⇒ 主仓读不到，无报错；回主仓重跑该阶段可重建 state。
2. **响亮档（守卫后不可达，但必须写清）**：`.rddf/plans/<c>.md` 只落在 worktree ⇒ P2 在新/旧树里找不到 plan ⇒ `plan file missing` + **exit 3**。复现：worktree A 内跑 `phase1_plan.sh <c>`（plan 只进 A）→ 主仓跑 `phase2_execute.sh <c>`（carry 源 = 主仓，源缺 `continue`；`EXEC_DIR` 查 plan 缺失）→ exit 3。同一路径的树仍在时不会缺（P2 复用已有 `$WT_PATH`）。

优先级 **P2**（不是 P1：触发路径无文档依据、state 可再生；不是 P3：命中时是静默丢失、排查成本高）。**一处例外**须写明：`phase0_approval.sh` 的 feedback 分支会在主仓留下不可回收的审计记录（split-brain），它不满足「重跑即恢复」，但也不升级优先级（仍是未文档化路径 + 记录本身无害）。

## 范围

**In Scope**

1. **新增 bash helper** `_lib/worktree.sh::guard_stage_script_cwd`：
   - 返回值：`0` = 放行；`3` = 拒绝（**消息已由 helper 打到 stderr**，脚本只需 `exit 3`）。
   - 判据：`PROJECT_ROOT` 未显式设置（`${PROJECT_ROOT:-}` 为空）**且** cwd 在 linked worktree（`--git-dir` 与 `--git-common-dir` 各自 abspath 后不等；`--show-superproject-working-tree` 非空 ⇒ 视为 submodule ⇒ 放行；git 不可用 / 空输出 ⇒ 放行）。
   - 消息（单一真源，模板固定）：`❌ 本脚本必须在项目根运行：cwd=<realpath> 是 linked worktree；请 cd <main_realpath> 后重跑，或显式设置 PROJECT_ROOT=<main_realpath>（本脚本读 PROJECT_ROOT，不读 RDDF_PROJECT_ROOT）`。
2. **5 个入口各插 3 行守卫**，位置 = `PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}"` 之前：
   `guard_stage_script_cwd || exit $?`（helper 不可得时按 fail-open 继续 —— 见边界）。
3. **文档 3 处**：`skills/rdd-builder/SKILL.md`、`skills/rdd-planner/SKILL.md` 各 +1 行「P0/P1/P1.5（或 planner entry/exit）只在项目根执行，否则 rc=3」；`docs/architecture/workflow-phases.md` 登记 rc=3 语义。
4. **旧稿更正**：`.rddf/improvements/add-worktree-script-smoke-matrix.md:72` 追加一行 `> **2026-12-07 更正（fix-worktree-state-write-target）**：…`（保留原文，按其既有「只补记」惯例）。
5. **测试**（复用 `tests/e2e/_lib/worktree_cwd.bash`）：
   - 判据单元锁：helper 三态（主仓 cwd / linked worktree / 非 git）+ submodule（git 支持时，否则 skip-not-fail）；
   - 5 入口各 1 条触发用例（rc=3 + stderr 关键片段）；
   - 主仓正向对照 1 条（不触发且仍写主仓）；
   - harness 自检：child 里 `PROJECT_ROOT` 确为 unset（`test_helper.bash` 全局 export 会造成假绿）。

**Out Scope**

- **不做根解析分治**（不引入 `state_root`/`work_root` 两套根、不改任何写点落点）⇒ 避免 design.md:31 已否决的「artifact 误迁到主仓」形态。
- **不做胶水抽取**（既有 `backlog：入口脚本根解析胶水抽取` 保持未动；本稿的 helper 是**守卫**，不是根解析器）。
- **不覆盖「cwd 是主仓子目录」形态**（同族缺陷，登记为已知未覆盖）。
- 不新增第 5 条 invariant、不改 `_lib/_resolve_project_root_contract.yaml`。
- 不加逃生阀（`--allow-worktree-cwd` / 环境变量开关）；显式 `PROJECT_ROOT` 已是逃生阀。
- 不新增 doctor category（cwd 事后不可检测，只能是空转分类）。
- 不铺 5 入口 × N 条件的测试矩阵（3 类用例够）。
- 不改 `.rddf/plans/` 的 tracked 属性、不改 P2 的 `_carry_artifacts` 机制。
- 不并入已归档 change（`openspec/changes/archive/` 是终态）。

## 边界与不做的事

- **显式 `PROJECT_ROOT` 指向 worktree**：覆盖优先 ⇒ 守卫**不触发**（bug 原样保留，这是调用方的明确选择；`test_root_anchoring_residue.bats` 的用例正是钉死该语义）。
- **只设 `RDDF_PROJECT_ROOT`**：这 5 个脚本只认 `PROJECT_ROOT` ⇒ 守卫触发（正确），但消息**必须**点名「本脚本读 `PROJECT_ROOT`」，否则用户会在两个变量间打转。
- **非 git 目录**：探测不可得 ⇒ 不触发（`main_repo_root` 同样回落 `pwd`，语义一致）。
- **git 二进制缺失 / helper 文件不可得**：**fail-open**（不触发、按今天行为继续）。诊断型守卫不是安全门；且 `set -e` 下必须 `|| true` 或放 `if` 条件，不得崩在守卫里。
- **relative `--git-common-dir` 陷阱**：主仓**子目录**里 `--git-common-dir` 返回相对路径（`../.git`）⇒ 比较前必须 abspath 归一，否则子目录假阳。
- **bare / `GIT_DIR` / `GIT_WORK_TREE` / `--separate-git-dir`**：探测不确定 ⇒ 不触发。
- **符号链接 cwd**：消息里的 main_root 必须是 realpath（否则用户 `cd` 不过去）。
- **submodule**：`main_repo_root`（`worktree.sh:76-81`）返回 submodule 自身根，`rddf_session_hooks.sh:64` 返回 superproject 根 —— 两处语义本来就不一致；守卫用 `--show-superproject-working-tree` 短路 ⇒ 不触碰该分歧，只登记。
- **守卫必须先于一切写与交互**：`phase1_plan.sh:31 mkdir -p`、`phase0_approval.sh` 的 `read -p`、`rddf feedback add` 都排在守卫之后，否则「零写入」与 rc=3 都不成立。
- **harness 假绿**：`tests/test_helper.bash:16` 全局 `export PROJECT_ROOT=$REPO_ROOT` ⇒ 忘了 `env -u` 的用例会「恰好不触发」而假绿；`test_worktree_cwd_scripts.bats:27` 只断言 `--show-toplevel == WT`，**没有**断言 `--git-dir != --git-common-dir`（夹具是真 worktree ≠ 守卫判据能看见它）。
- **静态门**：`bash tests/scripts/check_test_isolation.sh` 的 check 5 扫描根**包含** `skills/rdd-builder/scripts` 与 `skills/rdd-planner/scripts` ⇒ 守卫消息里若出现引号包裹的 `.rddf/…` / `openspec/changes/…` 字面量会被判未锚定路径（改写或 `# isolation-ok:`）。
- **并发**：`planner_handoff.py` 明写「无 FileLock、无 atomic write」。守卫**不改变写者数量与落点** ⇒ 不新增该风险。
- **语料快照**：本稿与旧稿 addendum 都是 tracked 且被 sha 冻结（`tests/fixtures/proposals_corpus_snapshot.json`）⇒ 同 commit 必须刷新，否则 `test_generate_full_proposal_corpus.py` 红。
- **范围外同族残留**（只登记，不修）：`scripts/approve_proposal.sh:24`（`RDDF_PROJECT_ROOT` 变体）、`skills/rddf-session/scripts/rddf_session_hooks.sh:56/90`（自带 state 解析）、`skills/rdd-arch/scripts/arch_env_check.sh:137`（函数参数默认）、`_lib/archive.sh:656`（末位 fallback）。

## 关键场景

- **G1（守卫触发 · 5 入口）** **GIVEN** cwd 在 linked worktree、`PROJECT_ROOT` 未设；**WHEN** 跑 `phase0_approval.sh <c>`（其余 4 个入口同理）；**THEN** rc = 3，stderr 含 `<main>` 的 realpath 与 `PROJECT_ROOT` 字样。
- **G2（零写入 · 双向逐路径）** 同 G1；**THEN** worktree 侧 `.rddf/state/` 与 `.rddf/plans/` 均未创建；主仓 `.rddf/state/` 文件数不变；主仓 `openspec/changes/<c>/**` 与 `.rddf/plans/<c>.md` 逐文件 `cmp -s` 不变；worktree 侧新增文件集 ⊆ {`.smoke.out`, `.smoke.err`}。
- **G3（主仓正向对照）** **GIVEN** cwd = 主仓、`PROJECT_ROOT` 未设；**WHEN** 跑同一入口；**THEN** 无守卫行，且 `phase1_plan.sh` 仍写主仓 `.rddf/plans/<c>.md`、`phase1_5_deps.sh` 仍写主仓 builder handoff。
- **G4（不触发 · 两类）** cwd 在非 git 目录 ⇒ 无守卫行；git 二进制不可用 ⇒ 无守卫行且按原行为继续。
- **G5（`.rddf/plans/` 响亮失败 · 守卫移除后的基线条）** plan 只存在于 worktree A 时，主仓跑 `phase2_execute.sh` ⇒ `plan file missing` + exit 3（本稿据此刻画「不修则响亮」）。
- **G6（守卫先于写/交互）** stdin 关闭 + 只读夹具下跑入口 ⇒ rc = 3（若守卫排在 `mkdir -p` / `read -p` / `feedback add` 之后，rc 会是 2 / 挂起 / 主仓多一条 feedback 记录）。

## 技术约束

- 判据只由 helper 实现，**不得**在 5 个脚本里内联 `git rev-parse` 探测；**不得**用 `--show-toplevel` 单独判 worktree（会与 submodule / 子目录语义冲突）。
- 守卫块必须位于 `PROJECT_ROOT=` 默认化行**之前**，判定用 `${PROJECT_ROOT:-}`。
- 消息文本单一真源（helper 内），5 个脚本不复制文案；消息为**单行**，含 realpath 主仓根，且点名 `PROJECT_ROOT`。
- 退出码 `3` 是本组脚本的**新增**语义（今日无 `exit 3`），与 P2/P3 的前置拒绝同码；不改各脚本其它既有码（`phase0` 的 1/2、`phase1_plan` 的 2、`phase1_5_deps` 的 6、planner 的 2）。
- helper 的所有探测必须 fail-open 且不触发 `set -e`。
- 断言只认 rc + stderr 模式 + 文件事实，不认其它措辞。

## 验收标准

- [ ] **AC-1（判据单元锁 · 三态 + submodule）** helper 用例：主仓 cwd ⇒ 0；linked worktree ⇒ 3；非 git ⇒ 0；submodule（git 支持时，否则 skip-not-fail）⇒ 0。要求**先红后绿**（先写用例、见其失败，再实现 helper）。
- [ ] **AC-2（触发 · 5 入口）** 5 个入口各 1 条用例：cwd=worktree + `PROJECT_ROOT` 未设 ⇒ rc = 3 且 stderr 同时含 main_root realpath 与 `PROJECT_ROOT`。
- [ ] **AC-3（主仓正向对照）** 主仓 cwd + `PROJECT_ROOT` unset ⇒ 无守卫行；且仍写主仓 `.rddf/plans/<c>.md` 与 builder handoff（防「守卫恒触发」）。
- [ ] **AC-4（守卫先于写/交互）** stdin 关闭 + 只读夹具 ⇒ rc = 3，主仓无新增 feedback 记录（防守卫排 `read -p` / `feedback add` 之后）。
- [ ] **AC-5（零写入 · 双向逐路径）** 按 G2 的三组断言（worktree 未创建 state/plans；主仓文件数与字节不变；worktree 新增集 ⊆ `.smoke.*`）。
- [ ] **AC-6（覆盖优先）** 显式 `PROJECT_ROOT`（含指向 worktree）⇒ 不触发；`tests/integration/test_root_anchoring_residue.bats` 的 **6 条**一字不改且全绿。
- [ ] **AC-7（fail-open）** `PATH` 无可执行 git ⇒ 无守卫行；`_lib/worktree.sh` 不可得 ⇒ 无守卫行、按原行为继续。
- [ ] **AC-8（反向演练）** 判据恒 false ⇒ AC-2 必红；判据恒 true ⇒ AC-3 / AC-7 必红（结果记入 change 的验证段）。
- [ ] **AC-9（既有钉死不回归）** `tests/integration/test_phase_root_anchoring.bats`、`test_root_anchoring_residue.bats`（6 条）、`test_planner_stage_exit_awaiting.bats`、`test_planner_stage_graceful_degradation.bats`、`test_planner_stage_no_inline_python.bats`、`test_rdd_builder_phase0_{auto_pick,llm,missing_source,source_resolution}.bats`、`tests/e2e/script/test_worktree_cwd_scripts.bats` 全绿。
- [ ] **AC-10（静态门）** `bash tests/scripts/check_test_isolation.sh` 全绿；守卫消息内的任何相对路径字面量已锚定或标 `# isolation-ok:`。
- [ ] **AC-11（清单闭合）** `grep -rn 'PROJECT_ROOT:-$(pwd)' skills/ scripts/` 的每条命中都已分类（guarded 5 条 / hooks 自带 state 解析 / `arch_env_check.sh` 函数参数默认 / `approve_proposal.sh:24` 同族登记 backlog / `_lib/archive.sh:656` 末位 fallback），无未分类命中。
- [ ] **AC-12（文档 + 语料 + 结构）** builder/planner 两个 `SKILL.md` 与 `docs/architecture/workflow-phases.md` 共 3 处写入执行位置与 rc=3 语义；`python3 tests/fixtures/refresh_proposals_corpus_snapshot.py` 已刷新且 `tests/unit/test_generate_full_proposal_corpus.py` 绿；`rdd doctor --gate structural` 无新增 WARNING。

## delta 需求

**载体已由代码裁决**（原稿「载体形态未决」注记作废）：`generate_full_proposal.py::_head_field` 只读**粗体头行**（整行形态 `**<键>**: <值>`），不读 YAML frontmatter ⇒ 用粗体头行，且必须**独立成行**（不能包在列表项或反引号里）。

**delta**: added consolidate-resolve-project-root-helpers

**语义要求**: upstream-stage-scripts-fail-loud-in-worktree | 上游阶段脚本（P0 / P1 / P1.5 / planner entry / planner exit）在 cwd 位于 linked worktree 且未显式设置 PROJECT_ROOT 时 SHALL 以 rc=3 拒绝执行，并在 stderr 给出可执行的 main repo 根路径；显式 PROJECT_ROOT 覆盖优先；本要求不改变任何写点落点，artifact 仍以 worktree 为权威副本 | worktree-cwd-rejected-loudly | cwd 是 linked worktree 且 PROJECT_ROOT 未设置时运行任一上游阶段脚本 | 脚本以 rc=3 退出并在 stderr 打印 main repo 根路径与「请 cd 后重跑」指引，且不写入任何 state 或 artifact 文件

约束：requirement 正文 < 500 字符；`**语义要求**` 必须是**单行**（字段以 `|` 分隔、多条以 `;;` 分隔）；不得新增 invariant（`contract-file-defines-4-invariants` 的语义与标题保持不变）。

## 实施建议

体量 = helper ~20 行 + 5 脚本各 3 行 + 文档 3 处 + 旧稿 1 行 addendum + bats 3 类（含 5 入口触发）+ 语料快照刷新 ⇒ 多文件、非纯文档 ⇒ 走 **rdd-builder 完整流程**（不满足 rdd-quick 的 ≤2 files & ≤3 tasks）。

顺序：先落 AC-1 判据单元锁（先红）→ helper → 5 入口 → 文档 → 旧稿 addendum → 快照刷新 → `./test.sh --full --regression`。
