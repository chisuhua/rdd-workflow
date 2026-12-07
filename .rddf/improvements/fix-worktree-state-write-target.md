---
优先级: P1
来源: 2026-12-05 `add-worktree-script-smoke-matrix` 的具名 gap —— 6 个候选入口用 `PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}"`；2026-12-07 逐个核实后收敛为 **4 个真 gap**（排除 `phase1_5_deps.sh`（写 artifacts）、`rddf_session_hooks.sh`（已 canonical 区分 work_root/state_root））
阶段: phase-4
分类: core-impl
类型: fix
状态: 待审查
主题: 多方对称与回归
依赖: add-worktree-script-smoke-matrix（per-root 规则已于 2026-12-05 裁决并实施）
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

**优先级**: P1 | **来源**: 2026-12-05 具名 gap 登记 + 2026-12-07 逐个核实收敛 | **阶段**: phase-4 | **分类**: core-impl | **类型**: fix

## metis 审查结论

**未审**（新建立项）。其事实来源（候选入口与行号）已在 `add-worktree-script-smoke-matrix` 那一轮真 metis 审查（模型 `opencode-go/deepseek-v4.1-flash`）中核实；per-root 规则已由该 change 于 2026-12-05 裁决并实施（artifacts → worktree，state → canonical 主仓根），本稿**直接沿用该规则**，不再需要 architect 裁决。审查重点应放在「触发路径是否真实」与「4 个 gap 的判定是否站得住」。

## 架构依据

已落地的 per-root 规则（`openspec/changes/archive/2026-12-05-add-worktree-script-smoke-matrix/design.md`，实现提交 `d4e89fbf`）：

- **artifacts → 权威副本（worktree）**：`openspec/changes/<name>/*`；
- **state / registry → canonical 主仓根**（`_lib/worktree.sh::main_repo_root()`，含 submodule 特判），保留 `PROJECT_ROOT` 显式覆盖点。

按此规则复查 6 个候选入口（初筛依据：脚本用 `PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}"`），结论如下。

### 4 个真 gap（写 state 或产物到 `$PROJECT_ROOT`，未按 per-root 分治）

| 入口 | 解析行 | 写/读点 | 未分治的后果 |
|---|---|---|---|
| `skills/rdd-builder/scripts/phase0_approval.sh` | :14 | :71 `.rddf/state/builder/<change>.json`、:552 `.rddf/state/rdd-quick-context.json` | 在 worktree cwd 下批准 ⇒ handoff 落在 gitignored 的 worktree 副本 ⇒ 主仓读不到 `approval_status` |
| `skills/rdd-planner/scripts/planner_stage_entry.sh` | :6 | 读 `.rddf/state/.planner-state.json`（:22）；写 `.planner-handoff.json` | planner 阶段状态落 worktree 副本 ⇒ builder P0 按名单查不到自己的 change |
| `skills/rdd-planner/scripts/planner_stage_exit.sh` | :6 | 读 `.planner-state.json`（:22、:58）；写 `.planner-handoff.json`（awaiting_builder 名单） | 同上（awaiting_builder 名单丢失 ⇒ builder 阶段不被推荐/派发） |
| `skills/rdd-builder/scripts/phase1_plan.sh` | :7 | 写 `.rddf/plans/`（:30） | ⚠ 形态不同：`.rddf/plans/` 是 **tracked** 路径（`.gitignore:9` 注释：`.rddf/plans/ is tracked`）⇒ 不是「gitignored 静默丢失」，而是「plan 写在 worktree 副本、未提交 ⇒ 主仓看不到；P2 的 `_carry_artifacts` 搬的是主仓旧副本 ⇒ 计划漂移」 |

### 2 个已排除（附理由，避免以后重犯）

| 入口 | 排除理由 |
|---|---|
| `skills/rdd-builder/scripts/phase1_5_deps.sh`（:7） | 它写的是 **artifacts**（`openspec/changes/<name>/roadmap-meta.yaml`，:78），按 per-root 规则应落权威副本（worktree）⇒ **不是 gap**；`.plan-handoff.json`（:29、:32）是 legacy **读**（脚本注释 :24 明写「v4 无 writer」） |
| `skills/rddf-session/scripts/rddf_session_hooks.sh`（:56、:90） | **已显式分治**：`_rddf_resolve_state_root()`（:55）给 state 落点（`pair.json` :93、`ledger.jsonl` :502 走 state_root），`PROJECT_ROOT` 作 **work_root**（:90）；`:53` 注释明写「PROJECT_ROOT 是 worktree 根（sessions.json 落点），与 stateRoot 必然不同 ⇒ 不得复用」⇒ 符合规则，**不是 gap** |

### 触发路径（决定优先级的事实）

这 4 个入口都在 **P0/P1/planner 阶段、建树之前**运行，正常流程下 cwd 是主仓 ⇒ **当前不是活跃 bug**。风险窗口：

- agent 在 worktree 内**重跑**上游阶段（P2 失败后回上游是常见动作）；
- 以 worktree 为工作目录走阶段脚本（`rdd-builder/SKILL.md:494` 已把「worktree 内 commit」写成常规动作 ⇒ cwd=worktree 是常态）。

⇒ 一旦命中**没有任何报错**：state 写进 `.rddf/state/`（gitignored），worktree 清理时随目录消失 ⇒ 表现为「批准 / 计划 / 名单凭空消失」，排查成本高。

## 范围

**In Scope**

1. 按**已落地的 per-root 规则**统一这 4 个入口的落点：
   - state 类（`phase0_approval.sh` 的 builder handoff / rdd-quick-context、planner 的 `.planner-handoff.json` 与 `.planner-state.json` 读写）→ **canonical 主仓根**；
   - 产物类（`phase1_plan.sh` 的 `.rddf/plans/`）→ 按规则**不属 state**，但需明确「worktree 里写的 plan 未提交 ⇒ 主仓看不到」这一形态的处理（要么落主仓、要么显式提示必须提交后再进 P2）。
2. 每个入口 1 条冒烟：cwd=linked worktree 下运行 → 断言 state 落主仓（或按裁决明确拒绝），且 worktree 的 `.rddf/state/` 无新文件。
3. 与 `add-worktree-script-smoke-matrix` 的场景 harness / 判据 helper 共用（不另造框架）。

**Out Scope**

- 不改已在提案 2 覆盖的 6 个入口（`phase2_execute.sh` / `phase2_5_review.sh` / `phase3_archive.sh` / `scan_queue.sh` / `run_verification.sh` / `doctor.sh`）。
- 不改 `phase1_5_deps.sh` / `rddf_session_hooks.sh`（已按规则分治，见上表）。
- 不改 `.rddf/plans/` 的 tracked 属性与 P2 的 `_carry_artifacts` 机制。
- 不做并发 / 多 change 矩阵；不做全部入口的全矩阵。

## 关键场景

- **G1（P0 写侧）** **GIVEN** cwd 在 linked worktree；**WHEN** 跑 `phase0_approval.sh <change>`；**THEN** 主仓 `.rddf/state/builder/<change>.json` 出现且 `approval_status` 正确、worktree 的 `.rddf/state/` 无新文件。
- **G2（planner 写侧）** **GIVEN** 同上；**WHEN** 跑 `planner_stage_exit.sh <change>`；**THEN** 主仓 `.rddf/state/.planner-handoff.json` 的 `awaiting_builder` 含该 change、worktree 的 `.rddf/state/` 无新文件。
- **G3（P1 产物）** **GIVEN** 同上；**WHEN** 跑 `phase1_plan.sh <change>`；**THEN** plan 的落点符合裁决（要么在主仓、要么明确报错要求先提交），不得出现「主仓无 plan 且无任何提示」。
- **G4（回归）** 主仓 cwd 下 4 个入口的既有行为不变（既有测试全绿）。

## 技术约束

- 运行前置沿用提案 2：`env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT` + cwd=真实 linked worktree + `timeout` + `</dev/null` + isolation snapshot。
- 修复必须复用 `_lib/worktree.sh::main_repo_root`（含 submodule 特判），**不得**新造根解析。
- state 写点改动要同步检查「谁读它」：读侧不得因此读到 worktree 副本（`fix-worktree-task-authority-readside` 已把 artifacts 读侧钉在权威副本上，state 侧同理须指向主仓）。
- 断言用 post-state（文件落点 + 内容），不用 stdout 措辞。

## 验收标准

- [ ] **AC-1（4 入口各一条）** 4 个入口在 cwd=linked worktree 下各有一条用例，断言「state 落主仓 / 产物落点符合裁决」，且 worktree 的 `.rddf/state/` 无新文件。
- [ ] **AC-2（不静默）** 任一入口在 worktree cwd 下不得出现「rc=0 且状态/产物写进 worktree 副本且无任何提示」的组合。
- [ ] **AC-3（回归）** 4 个入口的主仓 cwd 既有行为不变，既有测试全绿；canonical-root / submodule 测试全绿。
- [ ] **AC-4（依赖闭合）** 本稿引用的 per-root 规则来源可追溯：`openspec/changes/archive/2026-12-05-add-worktree-script-smoke-matrix/design.md`（实现提交 `d4e89fbf`）。

> 依赖提示：本稿与 `add-worktree-script-smoke-matrix` 是**同一修复机制的两批入口**。若决定同批实施，可作为该 change 的范围扩展合并，无需独立立项。
