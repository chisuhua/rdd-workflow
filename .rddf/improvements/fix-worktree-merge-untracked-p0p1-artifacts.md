---
优先级: P2
来源: 2026-12-17 OpenCode 会话调用史复盘（HydraForge ses_d81f85e0）—— 主仓未跟踪 P0/P1 产物与 worktree 合并归档冲突
阶段: phase-2
分类: bugfix
类型: fix
状态: "draft"
主题: 阶段步骤化执行
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**优先级**: P2 | **来源**: 2026-12-17 OpenCode 会话调用史复盘（HydraForge ses_d81f85e0） | **阶段**: phase-2 | **分类**: bugfix | **类型**: fix

**主题**: 阶段步骤化执行

## 架构依据

worktree 模式下 P0/P1 产物（proposal/design/tasks/spec delta 等）可能先在主仓以未跟踪文件存在；P3 归档时将 worktree 分支合并回主仓，若同名未跟踪文件与分支内容冲突，git merge 会因“untracked working tree file would be overwritten”失败。现有 `fix-worktree-archive-artifact-integrity` 处理了归档前 artifact 同步/门根问题，`fix-carry-artifacts-overwrites-worktree-edits` 处理了 carry 覆盖，不覆盖该 merge 冲突形态。

## 范围

### In Scope
- 识别并处理 P3 合并前“主仓未跟踪 P0/P1 产物与 worktree 分支同名冲突”的场景。
- 提供可诊断的失败信息与安全处理策略（避免静默覆盖用户未跟踪文件）。
- 增加集成回归测试（openspec_tracked=false / untracked artifacts 场景）。

### Out of Scope
- 不改变 worktree 模式的基本执行模型。
- 不自动删除用户无关未跟踪文件。

## Why

该冲突会阻断归档并把用户留在半合并状态风险边缘；在真实会话中已出现。需要确定性、可恢复的处理。

## What Changes

- 在 merge 前增加冲突预检（针对 change 相关未跟踪产物路径）。
- 定义处理策略：同内容跳过/可安全采纳；不同内容 fail-closed 并给出明确处置指引。
- 补测试覆盖“主仓有未跟踪 P0/P1 产物 + worktree 分支携带同名产物”的归档路径。

## Acceptance

- [ ] 复现 untracked P0/P1 产物与 worktree 同名产物冲突时，归档流程不再静默失败于不可诊断 merge 错误。
- [ ] 同内容/可安全场景可继续归档；不同内容场景 fail-closed 并输出冲突文件清单与处理建议。
- [ ] 不影响已有 worktree 归档成功路径与 artifact-integrity 用例。

## Capabilities

- `worktree-archive-merge-safety`: 归档前检测并安全处理主仓未跟踪 P0/P1 产物与分支合并冲突。

## Impact

- 正面：减少真实 worktree 归档阻断。
- 风险：预检范围过宽会误伤；需限定在 change 相关路径。
- 兼容：保持现有成功路径行为。

## 验收标准

- [ ] 新增回归测试覆盖冲突与非冲突两种情形。
- [ ] 冲突情形错误信息包含文件路径与下一步指引。
