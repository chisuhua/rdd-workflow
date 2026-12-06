---
优先级: P1
来源: 2026-12-05 `add-worktree-script-smoke-matrix` 的具名 gap —— 另有 6 个入口用 `PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}"` 且**写** `$PROJECT_ROOT/.rddf/`，在 cwd=linked worktree 时状态写进 gitignored 的 worktree 副本 ⇒ 静默丢失（比 P2 的嵌套建树更难发现）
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

**优先级**: P1 | **来源**: 2026-12-05 具名 gap 登记 | **阶段**: phase-4 | **分类**: core-impl | **类型**: fix

## metis 审查结论

**未审**（新建立项）。其事实来源（6 个入口的行号与写点）已在 `add-worktree-script-smoke-matrix` 那一轮真 metis 审查（模型 `opencode-go/deepseek-v4.1-flash`）中核实；per-root 规则已由该 change 于 2026-12-05 裁决并实施（artifacts → worktree，state → canonical 主仓根），本稿**直接沿用该规则**，不再需要 architect 裁决；审查重点应放在「触发路径是否真实」与「是否应并入既有 change 的实施范围」。

## 架构依据

`add-worktree-script-smoke-matrix` 的 per-root 规则要求：

- **state / registry → 主仓**（`main_repo_root`）：`.rddf/state/**`、handoff、sessions、role、verdict cache；
- **artifacts → 权威副本（worktree）**：`openspec/changes/<name>/tasks.md`、proposal、delta。

本稿覆盖**同一规则在另外 6 个入口上的延伸**。这些入口都用 `PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}"`，且把产物写进 `$PROJECT_ROOT/.rddf/`：

| 入口 | 行 | 写点 | 丢失形态 |
|---|---|---|---|
| `skills/rdd-builder/scripts/phase0_approval.sh` | :14 | `:71` `BUILDER_HANDOFF_FILE="$PROJECT_ROOT/.rddf/state/builder/$CHANGE_NAME.json"` | handoff 落在 worktree 副本（gitignored）⇒ 主仓读不到 `approval_status` |
| `skills/rdd-builder/scripts/phase1_plan.sh` | :7 | `.rddf/plans/<name>.md`（**tracked** 路径，但建树前未提交 ⇒ worktree 从 HEAD 建时看不到） | plan 与主仓不一致 |
| `skills/rdd-builder/scripts/phase1_5_deps.sh` | :7 | deps 决策（`.rddf/state/deps-analysis.json` 一类） | 决策落 worktree 副本 |
| `skills/rdd-planner/scripts/planner_stage_entry.sh` | :6 | `.planner-state.json` | planner 状态落 worktree 副本 |
| `skills/rdd-planner/scripts/planner_stage_exit.sh` | :6 | `.planner-state.json`（`:22,54` 读写） | 同上 |
| `skills/rddf-session/scripts/rddf_session_hooks.sh` | :56,90 | session / 事件落点 | session 状态落 worktree 副本 |

**触发路径要如实说清（这决定优先级）**：这 6 个入口都在 **P0/P1、建树之前**运行，正常流程下 cwd 是主仓 ⇒ **当前不构成活跃 bug**。风险窗口是：

- agent 在 worktree 内**重跑** P0/P1（P2 失败后回到上游阶段是常见动作）；
- agent 用 worktree 作为工作目录、以主仓为「上游」继续走阶段脚本（`SKILL.md:494` 已把「worktree 内 commit」写成常规动作 ⇒ cwd=worktree 是常态）。

⇒ 一旦命中，**没有任何报错**：状态写进 `.rddf/state/`（`.gitignore:9-10` ⇒ gitignored），worktree 清理时随目录一起消失 ⇒ 下游读不到 ⇒ 表现为「决策/批准凭空消失」，排查成本高。

## 范围

**In Scope**

1. 按 **已落地的 per-root 规则**（2026-12-05 归档 change 的 design.md：artifacts → worktree，state → canonical 主仓根）统一这 6 个入口的 state 写点：
   - 方案 α：state 类写点一律落**主仓**（`main_repo_root`，含 submodule 特判）；
   - 方案 β：对「运行于建树之前、cwd 在 linked worktree」的入口**显式拒绝**并提示「请从主仓运行」。
   （两者都已在提案 2 的 per-root 规则下讨论过；本稿不重复裁决。）
2. 每个入口 1 条冒烟：cwd=linked worktree 下运行 → 断言 state 落主仓（α）或明确拒绝（β），且 worktree 的 `.rddf/state/` 无新文件。
3. 与 `add-worktree-script-smoke-matrix` 的判据 helper 共用（不另造框架）。

**Out Scope**

- 不改已在提案 2 覆盖的 6 个入口（`phase2_execute.sh` / `phase2_5_review.sh` / `phase3_archive.sh` / `scan_queue.sh` / `run_verification.sh` / `doctor.sh`）。
- 不改 `.rddf/plans/` 的 tracked 属性与 carry 机制（那是 P2 的 `_carry_artifacts` 职责）。
- 不做并发 / 多 change 矩阵。
- 不做全部入口的全矩阵（提案 2 已定范围）。

## 关键场景

- **G1（α 形态）** **GIVEN** cwd 在 linked worktree；**WHEN** 跑 `phase0_approval.sh <change>`；**THEN** 主仓 `.rddf/state/builder/<change>.json` 出现且 `approval_status` 正确、worktree 的 `.rddf/state/` 无新文件。
- **G2（β 形态）** **GIVEN** 同上；**WHEN** 跑 `phase1_plan.sh <change>`；**THEN** 明确拒绝（非 0 且 stderr 指名「从主仓运行」）、**无**任何 `.rddf/` 新文件。
- **G3（回归）** 主仓 cwd 下 6 个入口的既有行为不变（既有测试全绿）。

## 技术约束

- 运行前置沿用提案 2：`env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT` + cwd=真实 linked worktree + `timeout` + `</dev/null` + isolation snapshot。
- 修复必须复用 `_lib/worktree.sh::main_repo_root`（含 submodule 特判），**不得**新造根解析。
- state 写点改动要同步检查「谁读它」：读侧不得因此读到 worktree 副本（`fix-worktree-task-authority-readside` 已把 artifacts 读侧钉在权威副本上，state 侧同理须指向主仓）。

## 验收标准

- [ ] **AC-1（6 入口各一条）** 6 个入口在 cwd=linked worktree 下各有一条用例，断言「state 落主仓」或「明确拒绝」（按裁决），且 worktree 的 `.rddf/state/` 无新文件。
- [ ] **AC-2（不静默）** 任一入口在 worktree cwd 下不得出现「rc=0 且状态写进 worktree 副本」的组合（用 post-state 断言，不用 stdout 措辞）。
- [ ] **AC-3（回归）** 6 个入口的主仓 cwd 既有行为不变，既有测试全绿；canonical-root / submodule 测试全绿。
- [ ] **AC-4（依赖闭合）** 本稿引用的 per-root 规则来源可追溯：`openspec/changes/archive/2026-12-05-add-worktree-script-smoke-matrix/design.md` 的 per-root 段（实现提交 `d4e89fbf`）。

> 依赖提示：本稿与 `add-worktree-script-smoke-matrix` 是**同一修复机制的两批入口**。若 architect 裁决后决定同批实施，本稿可作为提案 2 的实施范围扩展（合并到同一 change），无需独立立项。
