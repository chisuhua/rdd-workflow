---
优先级: P3
来源: 2026-12-17 OpenCode 会话调用史复盘（rdd-workflow 调用链）—— iteration tasks_done 在 P2.5/执行中途陈旧
阶段: phase-2
分类: quality-gate
类型: fix
状态: "draft"
主题: 阶段步骤化执行
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**优先级**: P3 | **来源**: 2026-12-17 OpenCode 会话调用史复盘 | **阶段**: phase-2 | **分类**: quality-gate | **类型**: fix

**主题**: 阶段步骤化执行

## 架构依据

`record_tasks_snapshot()` 目前仅在 `skills/rdd-builder/scripts/phase1_plan.sh` 与 `phase2_execute.sh` 调用（`_lib/iteration/writer.py` 定义）。已落地 fix 解决了“归档后 stale/total 缺失”，但 P2.5 或执行中途的 tasks_done 仍可能陈旧，导致状态展示与门控观察不一致。

## 范围

### In Scope
- 明确中途刷新点（至少 P2.5 前/后或 review/verify 读取前）并补齐 snapshot 调用。
- 保持单调不回退契约（不破坏既有 writer 语义）。
- 增加回归测试覆盖中途状态刷新。

### Out of Scope
- 不改变 tasks.md 格式与完成判定规则。
- 不重做 iteration 状态模型。

## Why

执行中途的 tasks_done 是 agent/用户判断进度与 gate 风险的信号；陈旧值会误导“是否可进入下一阶段/是否已完成”。

## What Changes

- 在 phase2_5_review（或等价中途检查点）调用 tasks snapshot 刷新。
- 为调用失败设置可诊断但不误导的行为（遵循现有容错策略）。
- 补测试：中途勾选任务后 snapshot 更新。

## Acceptance

- [ ] 在 P2 执行后、P2.5/review 前更新 tasks 勾选，iteration 快照能反映最新 tasks_done/tasks_total。
- [ ] 不破坏既有 post-archive 与 phase1/phase2 snapshot 行为。
- [ ] 新增回归测试通过。

## Capabilities

- `iteration-progress-freshness`: 执行中途 tasks 进度快照保持新鲜。

## Impact

- 正面：状态面更可信，减少误判。
- 风险：额外写盘点；需保持幂等与单调。
- 兼容：不改变 gate 判据。

## 验收标准

- [ ] 复现“P2 勾选后进入 P2.5”场景，tasks_done 不再停留在旧值。
- [ ] 现有 iteration tasks_total / stale-after-archive 测试不回归。
