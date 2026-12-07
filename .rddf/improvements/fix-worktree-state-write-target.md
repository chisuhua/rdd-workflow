---
优先级: P2
来源: 2026-12-05 `add-worktree-script-smoke-matrix` 的具名 gap（design.md 登记为 `backlog：P0/P1 入口的 worktree 根解析修复`）—— 2026-12-07 逐入口逐写点核实后：5 个上游阶段入口在 cwd=linked worktree 时把 state 写进 gitignored 的 worktree 副本 ⇒ 静默丢失、无报错
阶段: phase-4
分类: core-impl
类型: fix
状态: 已批准（2026-12-07 · planner 批准 · metis 真审查 P0 已闭合 · 方案取「fail-loud 守卫」）
主题: 多方对称与回归
依赖: add-worktree-script-smoke-matrix（per-root 规则已于 2026-12-05 裁决并实施；本稿只加**守卫**，不做根解析分治）
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

**优先级**: P2 | **来源**: 2026-12-05 具名 gap + 2026-12-07 逐写点核实 | **阶段**: phase-4 | **分类**: core-impl | **类型**: fix

## metis 审查结论（2026-12-07 · 真审查 · 模型 `opencode-go/deepseek-v4.1-flash`）

**判定：不通过**。原方案的「4 个真 gap + 统一 `PROJECT_ROOT` 到主仓根」被推翻；已按下列 P0 逐条修订（方案、清单、AC、优先级全部重写）。复审只验 P0 闭合。

| # | finding | 处置 |
|---|---|---|
| P0-1 | **清单事实错误**：`phase1_5_deps.sh` 的排除理由反了 —— `:78` 是 `roadmap-meta.yaml` 的**读**，而 `:139 update_builder_handoff(PROJECT_ROOT, …)` 是真 state 写点（丢失后 P2 的 `execution_mode_decision` 静默回退） | 已纳入；逐写点表已按代码重列（见下） |
| P0-2 | `phase1_plan.sh` 的「计划漂移」**失败链复现不出来**（P2 carry 对缺失源 `continue`、对已存在 dst 不覆盖、判的是 `EXEC_DIR`）⇒ 不是真 gap | `.rddf/plans/` 部分**移出 In Scope**；但该脚本的 `:71 record_tasks_snapshot` 与 `:84 update_builder_handoff` 是真 state 写点 ⇒ **以 state 写点身份保留** |
| P0-3 | 5 个入口都是**混合根**脚本（既有 state 写、又有 artifact 读写）⇒ 「统一 `PROJECT_ROOT` 到主仓根」会把 artifact 写/读也迁到主仓（陈旧副本）⇒ 正是 design.md:31 已否决的形态 | **方案改为 fail-loud 守卫**：不做根分治、不迁任何落点 |
| P0-4 | 守卫比根分治更便宜且更安全：~5 行/入口 + 每条 1 个用例，把「静默」变「响亮」，零 artifact 误迁风险，不新增胶水副本 | 已采纳为**主方案**；根分治留给 `backlog：入口脚本根解析胶水抽取` |
| P0-5 | 优先级 P1 偏高：触发路径**无文档依据**、影响可恢复（主仓重跑该阶段即可重建）、state 可再生 | 已降 **P2**；并改写触发路径表述（原「cwd=worktree 是常态」是误读 `SKILL.md:494`） |
| P0-6 | 「合并为已归档 change 的范围扩展」不成立（`openspec/changes/archive/` 是终态） | 改为**独立小 change**；并写明与两个既有 backlog 的边界 |
| P0-7 | AC-2 是全域否定命题（有限测试证不了）；AC-4 是依赖登记不是 AC | AC 重写（见下）；依赖登记移出 AC（保留在 frontmatter `依赖`） |
| P1-8 | 缺「artifact 不被误迁」判据（最大回归面）；缺「显式 `PROJECT_ROOT` 优先级」判据（`test_root_anchoring_residue.bats` 的 4 条钉死「跟随显式 PROJECT_ROOT」）；缺「失败可见性」量化定义 | 新增 AC-2 / AC-3 / AC-4 |
| P1-9 | 边界遗漏：仅设 `RDDF_PROJECT_ROOT`、submodule 语义分歧（`worktree.sh:76-81` 返回 submodule 自身 vs `hooks:64` 返回 superproject）、`planner_handoff` 无 FileLock/无 atomic write（把更多写者指到 canonical 根 ⇒ 并发写概率上升）、harness 自身写 `.smoke.out/.smoke.err`、`write_builder_handoff \|\| echo deferred` 吞失败 | 已补入「边界与不做的事」；并发风险写明「守卫方案不改变写者数量 ⇒ 不新增该风险」 |
| P1-10 | 「worktree 里没有 `.rddf/state/` ⇒ 『worktree 无新文件』恒真」的空断言 | AC-2 改为「目录不存在**或**文件数不变」，并同时断言「未写到 cwd 相对路径 / 包目录」 |

## 架构依据

已落地的 per-root 规则（`openspec/changes/archive/2026-12-05-add-worktree-script-smoke-matrix/design.md`，实现 `d4e89fbf`）：**artifacts → 权威副本（worktree）**、**state/registry → canonical 主仓根**（`_lib/worktree.sh::main_repo_root`）。该 change 覆盖了 P2/P2.5/P3/scan_queue/doctor/run_verification 六个入口，**明确把 P0/P1/planner 的入口留作另案**（design.md:50 `backlog：P0/P1 入口的 worktree 根解析修复`；design.md:53-55 另记 `backlog：入口脚本根解析胶水抽取`）。

### 逐入口逐写点核实表（2026-12-07，读代码得出）

| 入口（解析行） | state 写点（落 `.rddf/state/**`） | artifact / 其他读写点 | cwd=worktree 时的丢失形态 |
|---|---|---|---|
| `skills/rdd-builder/scripts/phase0_approval.sh`（:14） | `:400` `write_builder_handoff`（整写，含 `approval_status`）、`:565` `update_builder_handoff`、`:552` `rdd-quick-context.json` | 读 `:70` `proposal.md`、`:141` AC 计数；写 `:313` `specs/<cap>/` delta、`:389` `proposal.md` | 主仓读不到 `approval_status` ⇒ builder P0 查不到批准态 |
| `skills/rdd-builder/scripts/phase1_plan.sh`（:7） | `:71` `record_tasks_snapshot`（`iteration.json::tasks_total`）、`:84` `update_builder_handoff` | 写 `:32` `.rddf/plans/<c>.md`（**tracked**）、`:45` `openspec/changes/<c>/tasks.md` | 任务计数与 handoff 落 worktree 副本 |
| `skills/rdd-builder/scripts/phase1_5_deps.sh`（:7） | `:139` `update_builder_handoff`（`execution_mode_decision` + `deps_status`） | 读 `:78` `roadmap-meta.yaml`、`:29` legacy `.plan-handoff.json`（无 writer） | **执行模式决定丢失 ⇒ P2 静默回退到默认模式** |
| `skills/rdd-planner/scripts/planner_stage_entry.sh`（:6） | `:57` `python3 -m _lib.planner_handoff` ⇒ 写 `.rddf/state/.planner-handoff.json`（`planner_handoff.py:86-88`） | 读 `:22` `.planner-state.json` | builder P0 按名单查不到自己的 change |
| `skills/rdd-planner/scripts/planner_stage_exit.sh`（:6） | `:91` `python3 -m _lib.planner_handoff` | 读 `:22`/`:58` `.planner-state.json`、`:79` `.rddf/roadmap.md`；写 `:97-98` `update_objectives_sentinel`（AGENTS.md 哨兵段） | awaiting_builder 名单丢失 ⇒ builder 阶段不被推荐/派发 |

### 触发路径（据实改写，不夸大）

这 5 个入口都在**建树之前**运行；全仓**没有任何文档**指示在 worktree 里跑 P0/P1/planner 脚本（`skills/rdd-builder/SKILL.md:494` 讲的是「归档前先把 worktree 内未提交改动 commit 掉」，**不是**「阶段脚本以 worktree 为 cwd 运行」；`skills/rdd-planner/SKILL.md:125,131` 给的是从仓根相对路径调用）。

⇒ 触发路径属**未文档化的 agent 行为，未实测**；影响可恢复（回主仓重跑该阶段即可重建 state）。这决定优先级为 **P2**（不是 P1，也不到 P3：命中时是**静默**状态丢失，排查成本高）。

## 范围

**In Scope**

1. **fail-loud 守卫**（5 个入口各约 5 行，方案取自 metis 的建议）：
   - 判定：`PROJECT_ROOT` **未被显式设置** 且 cwd 位于 linked worktree（`git rev-parse --git-common-dir` 命中 `*/.git/worktrees/*`）；
   - 行为：打印一行明确错误（含 **main_root 路径** 与「请 cd 后重跑」指引）到 stderr，并以**既有退出码** `3`（前置条件不满足；与 `phase2_execute.sh` 的 worktree 前置失败同码）退出；
   - **不改任何落点**：不迁 state、不迁 artifact、不改各脚本既有退出码语义。
2. 复用既有 harness `tests/e2e/_lib/worktree_cwd.bash`（归档 change 已建）写 5 条用例：cwd=worktree + `PROJECT_ROOT` 未设 ⇒ 触发守卫；显式 `PROJECT_ROOT` ⇒ 不触发。

**Out Scope**

- **不做根解析分治**（不引入 `state_root`/`work_root` 两套根、不改任何写点落点）⇒ 避免 design.md:31 已否决的「artifact 误迁到主仓」形态，也避免新增 4 份 `_rddf_state_root()` 胶水副本。
- **不做胶水抽取**（既有 `backlog：入口脚本根解析胶水抽取` 保持未动；本稿与之无重叠）。
- 不并入已归档 change（`openspec/changes/archive/` 是终态）⇒ 走**独立小 change**。
- 不改 `.rddf/plans/` 的 tracked 属性、不改 P2 的 `_carry_artifacts` 机制。
- 不做并发 / 多 change 矩阵；不做全部入口的全矩阵。
- 不改 `_lib/verifier/protocol.py` 等其它默认值语义（那属 `fix-verifier-staged-context-anchor`）。

## 边界与不做的事

- **显式 `PROJECT_ROOT` 指向 worktree**：覆盖优先 ⇒ 守卫**不触发**（bug 原样保留，但这是调用方的明确选择；`test_root_anchoring_residue.bats` 的 4 条正是钉死这个语义）。
- **只设 `RDDF_PROJECT_ROOT`**：这 5 个脚本**只认 `PROJECT_ROOT`** ⇒ 守卫会触发（cwd 确实是 worktree）⇒ 正确行为；且守卫消息里应点明「本脚本用 `PROJECT_ROOT`」。
- **非 git 目录**：`git rev-parse --git-common-dir` 不可得 ⇒ 守卫不触发（`main_repo_root` 同样回落 `pwd`，语义一致）。
- **submodule**：`main_repo_root`（`worktree.sh:76-81`）在 submodule 里返回 **submodule 自身** toplevel，而 `rddf_session_hooks.sh:64` 返回 **superproject** 根 —— 两者语义本来就不一致；守卫判定用 `--git-common-dir` 是否命中 `.git/worktrees/*`（submodule 命中 `.git/modules/…` ⇒ 不触发）⇒ 本稿不触碰这处分歧，只登记。
- **并发写**：`planner_handoff.py:22-25` 明写「无 FileLock、无 atomic write」。守卫**不改变写者数量与落点** ⇒ 不新增该风险（若将来做根分治，把更多写者指到 canonical 根会抬高撞同一文件的概率 —— 那是那个 backlog 的账）。
- **harness 自身写入**：`worktree_cwd.bash` 会把 `.smoke.out/.smoke.err` 落在 worktree 根 ⇒ 断言不能写成「worktree 无新文件」。
- **`write_builder_handoff` 吞失败**：`phase0_approval.sh` 的写失败路径是 `|| echo "(deferred)"` ⇒ 只断言「主仓出现该文件」会在写失败时假绿；守卫的用例要断言**stderr 的守卫行**（rc≠0 时守卫先于任何写发生）。
- **worktree 内重跑上游阶段**是本稿认定的风险路径；守卫的代价是**拒绝**该未文档化流程（合理的 UX：状态写在 worktree 里本来就无法被主仓消费）。

## 关键场景

- **G1（守卫触发）** **GIVEN** cwd 在 linked worktree、`PROJECT_ROOT` 未设；**WHEN** 跑 `phase0_approval.sh <c>`（其余 4 个入口同理）；**THEN** rc = 3，stderr 含 **main_root 路径** 与「worktree」字样。
- **G2（不写任何东西）** 同上；**THEN** 主仓与 worktree 的 `.rddf/state/` 均无本次运行产生的新文件（或目录不存在），且主仓 `openspec/changes/<c>/` 与 `.rddf/plans/` 的字节不变。
- **G3（覆盖优先）** **GIVEN** 显式 `PROJECT_ROOT=<worktree>`；**WHEN** 跑同一入口；**THEN** 守卫**不触发**（脚本按显式 PROJECT_ROOT 行为，与 `test_root_anchoring_residue.bats` 现有语义一致）。
- **G4（非 git 不触发）** **GIVEN** cwd 在非 git 目录；**WHEN** 跑同一入口；**THEN** 不出现守卫行。

## 技术约束

- 守卫判定用 `git rev-parse --git-common-dir`（**不得**改用 `--show-toplevel`，那会破坏 submodule 语义）。
- 显式 `PROJECT_ROOT` 优先于守卫判定；检测逻辑必须是「先看是否显式设置，再看 cwd」。
- 守卫消息必须含**可执行的 main_root 路径**（用户能直接 `cd` 过去），不得只写「请从主仓运行」。
- 退出码用既有的 `3`；不改各脚本其它既有码。
- 守卫代码放在各脚本顶部**共用的一段**（每份约 5 行）；**本稿不做胶水抽取**（那是另一个 backlog），但要保证 5 份写法一致（同一段文本，便于将来抽取）。
- 断言只认 rc + stderr 模式 + 文件事实，不认其它措辞。

## 验收标准

- [ ] **AC-1（守卫触发 · 5 入口）** 5 个入口各 1 条用例：cwd=worktree + `PROJECT_ROOT` 未设 ⇒ rc = 3 且 stderr 同时含 main_root 路径与「worktree」。
- [ ] **AC-2（不写任何东西）** 同场景下：主仓与 worktree 的 `.rddf/state/` 文件数不变**或**目录不存在；主仓 `openspec/changes/<c>/` 与 `.rddf/plans/` 的字节不变（`cmp -s`）；**不得**断言「worktree 目录无任何新文件」（harness 自己会写 `.smoke.*`）。
- [ ] **AC-3（覆盖优先）** 显式 `PROJECT_ROOT`（含指向 worktree 的情形）⇒ 守卫不触发；且 `tests/integration/test_root_anchoring_residue.bats` 的 4 条**一字不改且全绿**（planner_stage_entry ×2、planner_stage_exit ×2）。
- [ ] **AC-4（非 git 不触发）** cwd 在非 git 目录 ⇒ 无守卫行（`main_repo_root` 同样回落 `pwd`，语义一致）。
- [ ] **AC-5（backlog 边界）** 本 change 的 diff **不含**任何根解析分治或胶水抽取（`state_root`/`work_root` 两套根、`_rddf_state_root` 抽取）⇒ 既有 `backlog：入口脚本根解析胶水抽取` 保持未动；`backlog：P0/P1 入口的 worktree 根解析修复` 由本 change 结清。

## delta 需求（载体形态待 rdd-builder P0 裁决）

需要的规范变更：**ADDED** 一条 requirement —— 「上游阶段脚本（P0 / P1 / P1.5 / planner）在 cwd 位于 linked worktree 且**未显式设置** `PROJECT_ROOT` 时 SHALL **fail-loud 拒绝**，并给出可执行的 main_root 路径」。

- 目标 capability 候选：`consolidate-resolve-project-root-helpers`（既有 4 invariants 的 SSOT；本条是它在「阶段脚本执行位置」上的应用）。
- 语义要求：拒绝必须**响亮**（非 0 退出 + stderr 含 main_root 路径）；显式 `PROJECT_ROOT` 覆盖优先（与 `invariant_env_override` 一致）；**不得改变任何写点落点**（artifact 仍在权威副本）。
- ⚠ **载体形态在本仓尚未裁决**：`delta:` 头部字段用 YAML frontmatter 还是粗体头行（`fix-proposal-generator-output-fidelity` 的 B3 未决）⇒ 本稿**不写 delta 头行**（误写会被生成器判为「已声明但缺语义要求」），由 rdd-builder P0 按裁决后的载体落盘。

## 实施建议

变更体量 = 5 个脚本各约 5 行 + 5 条 bats 用例（复用既有 harness）⇒ 接近 rdd-quick 阈值上限（≤2 files & ≤3 tasks 不满足 ⇒ 走 **rdd-builder 完整流程**，但仍是小 change）。
