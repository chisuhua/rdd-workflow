---
优先级: P3
来源: 2026-12-16 change `cleanup-rddf-session-residue` Out Scope 登记（ADR-0064「后果/代价」段 + change-1 proposal 后续挂点表）
阶段: phase-4
分类: ux
类型: feat
状态: "draft"
主题: delegate 会话生命周期
roadmap_ref:
  project_id: delegate 会话生命周期
  phase: phase-4
---

**优先级**: P3 | **来源**: 2026-12-16 cleanup-rddf-session-residue Out Scope / ADR-0064 | **阶段**: phase-4 | **分类**: ux | **类型**: feat

**主题**: delegate 会话生命周期

## Why

`cleanup-rddf-session-residue` 收敛了 sessions.json / handoff / worktree / plan 等残留的可见性与清理，但明确不覆盖“delegate 记录被 `kill -9` 后如何在 `rddf sessions list` / gc 中被发现”。当前这类异常终止的 delegate 会话可能既不活跃也不可恢复，却缺少明确的可见状态与回收入口，给排障留下盲区。

## What Changes

- 为被异常终止（如 `kill -9`）的 delegate session 定义可观测状态（例如 orphaned/stale/dead 的判定口径），并在 `rddf sessions list` 中可见。
- 为 gc/清理路径提供安全的识别与处理策略（只标记/可清理的边界需明确）。
- 补充相应测试与文档（sessions 状态语义）。

## Acceptance

- [ ] AC-1：被 `kill -9`（或等价异常终止）的 delegate session 在 `rddf sessions list` 中有可识别状态，不会静默消失也不会伪装为正常活跃。
- [ ] AC-2：gc/清理命令对该类记录有明确行为（跳过/标记/清理之一），且不误删仍可恢复或仍活跃的 delegate session。
- [ ] AC-3：新增回归测试覆盖异常终止 delegate 的 list/gc 行为；既有 sessions 清理测试不回归。

## Capabilities

- `delegate-session-leak-visibility`: 异常终止的 delegate session 可被发现、可被安全处理。

## Impact

- 正面：降低“幽灵 delegate 会话”排障成本，补齐 ADR-0064 后续挂点。
- 风险：误判活跃/可恢复会话；需与现有 sessions 状态机与 gc 语义对齐。
- 兼容：不改变正常 delegate 生命周期；仅增强异常场景可见性/清理。

## 范围

### In Scope
- delegate session 异常终止后的状态判定与 list/gc 可见性。
- 最小必要的状态字段/展示/文档更新。

### Out of Scope
- 不重做 delegate 执行模型。
- 不扩展到非 delegate 的通用进程监管。
- 不引入新的后台守护进程。

## 验收标准

- [ ] 以可复现方式模拟 delegate 异常终止后，`rddf sessions list` 可见且状态可判定。
- [ ] gc 对该记录行为符合 AC-2，且不影响正常会话。
