---
优先级: P2
来源: 2026-11-30 用户直接指令（`fix-worktree-archive-artifact-integrity` 归档后实测）—— `.planner-handoff.json::awaiting_builder` 在归档后从不清理
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已落地（2026-11-30 · 用户直接指令执行 · 未走 openspec change）
主题: 归档成功后不剪 `.planner-handoff.json::awaiting_builder` ⇒ 已归档的 change 仍显示「等待 builder」，而 rdd-builder SKILL.md 正是用这个数组判定「change 在列」⇒ 诱导对已归档的 change 重跑 P0
---

**优先级**: P2 | **来源**: 用户直接指令 | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: 归档成功后不剪 `awaiting_builder` ⇒ 已归档的 change 仍显示「等待 builder」

## 架构依据

`.planner-handoff.json::awaiting_builder` 是 **builder P0 的入队名单**：
`skills/rdd-builder/SKILL.md:114` 明确让 agent「查 `awaiting_builder` 数组确认 change 在列」。

而归档路径（`_lib/archive.sh` 的两个分支 + `skills/rdd-builder/scripts/phase3_archive.sh`
的 lightweight 路径）**从不**回收这个名单 ⇒ 已归档的 change 仍列在其中。

**实测（2026-11-30，本仓）**：`.rddf/state/.planner-handoff.json` 的
`awaiting_builder` = `["fix-canonical-root-contract-spec", "fix-canonical-root-wrapper-spec"]`
—— 两个 change **都已归档**（2026-11-29/30），名单却原封不动。

后果：
1. agent 读到「change 在列」⇒ 可能对**已归档**的 change 重跑 P0（重跑已归档 change 的
   proposal/delta 生成与实现）；
2. `rddf guide` 读的是 handoff 的存在与 `recommended_route`，过期名单让「已完成的事」
   看起来像「待办」；
3. 名单与磁盘事实不一致 ⇒ 任何以它为输入的自动决策都基于过期状态。

> 附注：`rddf guide` 那句「planner-handoff 已完成 → 进入变更生成」本身是 **v4 的设计语义**
> （planner 完成 ⇒ 该产出 change），**不是**误路由；真正误导的是这份没剪的名单。

## 范围

**In Scope**：

- 新增 `_lib/planner_handoff.py::prune_awaiting_builder(project_root, change_name)`：
  **幂等 / 原子写（`os.replace`）/ 缺文件或损坏时静默 no-op / 绝不抛异常**
  （记账失败绝不能让归档失败）；
- 归档**成功**后调用它：`_lib/archive.sh` 的 tracked=false 与 tracked=true 两个分支，
  以及 `phase3_archive.sh` 的 lightweight 路径；
- 单元测试（幂等 / 缺文件 / 损坏 / 字段缺失 / 空名）+ 集成测试（归档后名单被剪、其它条目保留）。

**Out of Scope**：

- 不动 `write_planner_handoff` 的写入路径（本次只加剪枝，不改 planner 的写面）；
- 不改 `recommended_route` / `proposals_ready` 等其它字段的过期语义
  （它们的过期**不影响**「change 是否在列」的判定）；
- 不改 `rddf guide` 的推荐算法（它读的是 handoff 的**存在性**与 `recommended_route`）。

## 关键场景

1. 归档一个 change ⇒ 该 change 从 `awaiting_builder` 消失，其它条目**原样保留**；
2. 重复剪同一 change ⇒ 第二次 no-op，文件**字节不变**；
3. handoff 文件缺失 / JSON 损坏 ⇒ 静默跳过，**归档照常成功**。

## 技术约束

- 剪枝**只在归档成功后**发生（失败归档的 change 仍应在名单里）；
- 原子写：并发读者不会看到半截 JSON；
- best-effort：任何异常都不得让归档失败。

## 验收标准

- [ ] **AC1（单元）** `python3 -m pytest tests/unit/test_planner_handoff_prune.py` ⇒ 6/6 绿
      （剪枝生效 / 幂等 / 缺文件 / 损坏 / 字段缺失 / 空名）；
- [ ] **AC2（集成）** 归档成功后该 change 被剪、其它条目保留
      （`tests/integration/test_lightweight_branch_and_archive.bats` 的
      「the archived change is pruned from planner-handoff.awaiting_builder」）；
- [ ] **AC3（变异）** 禁用剪枝调用 ⇒ AC2 的用例变红（证明它真的盯这条路径）；
- [ ] **AC4（门）** `./test.sh --full --regression` 全绿。

## Capabilities

- MUST: `awaiting_builder` 只包含**尚未归档**的 change。
- MUST: 剪枝失败不得影响归档结果。
- MUST NOT: 手改 `.planner-handoff.json`（保持单一写面：本仓的 planner stage exit + 本剪枝函数）。

## Impact

| 面 | 影响 |
|---|---|
| `_lib/planner_handoff.py` | 新增 `prune_awaiting_builder` |
| `_lib/archive.sh` | 新增 helper + 两个归档分支各调用一次 |
| `skills/rdd-builder/scripts/phase3_archive.sh` | lightweight 路径调用一次 |
| `.rddf/state/.planner-handoff.json` | 归档后名单与磁盘事实一致 |
| `docs/architecture/skills-and-handoff.md` | **未同步**（见下「遗留」） |

## 遗留

- ~~**主题文档未同步**~~ ⇒ **已同步（2026-11-30，architect 角色，另走一轮 oracle 审稿）**：
  `docs/architecture/skills-and-handoff.md` 的 `.planner-handoff.json` 段已补「归档后的剪枝」
  （时机 / 触发者 / 契约 / 三条调用点），并显式排除「绕过归档路径直接跑 `openspec archive`」
  的手工路径（rdd-quick 完成后那条）。审稿报告：
  `.rddf/reviews/skills-and-handoff-awaiting-builder-prune-sync.md`（oracle 判定 `APPROVE`）。
- **同源漂移另案（已登记：fix-schema-version-label-drift-in-theme-docs）**（oracle 在审 `workflow-phases.md` 时发现）：仓内还有 **8 处**同类「把 schema 文件的
  散文版本名当成载荷字段值」的写法 + 同文档 `:128` 一处 ⇒ 登记为
  `fix-schema-version-label-drift-in-theme-docs`（本次只修了 `workflow-phases.md:145-146` 两行）。
