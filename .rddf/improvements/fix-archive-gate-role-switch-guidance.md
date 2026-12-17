---
优先级: P2
来源: 2026-12-17 OpenCode 会话调用史复盘（rdd-builder P3 归档门失败场景）
阶段: phase-2
分类: ux
类型: fix
状态: "draft"
主题: 阶段步骤化执行
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**优先级**: P2 | **来源**: 2026-12-17 OpenCode 会话调用史复盘 | **阶段**: phase-2 | **分类**: ux | **类型**: fix

**主题**: 阶段步骤化执行

## 架构依据

`_lib/archive.sh` 的 archive gate 在缺少有效 verdict cache 时给出三条出路（运行 `rddf rdd-verify` / `SKIP_RDD_VERIFIER`+reason / 检查 cache 路径），但未提示本仓角色矩阵下应切换到 `verifier` 角色执行验收。该缺口增加 agent 在 P3 失败后的决策摩擦。

## 范围

### In Scope
- 在 archive gate 的失败提示中补充 verifier 角色切换指引（与现有三条出路并存）。
- 保持现有退出码、gate 判据与 bypass 机制不变。
- 更新相关测试/快照（如有）。

### Out of Scope
- 不改变 archive gate 的通过/拒绝逻辑。
- 不引入自动角色切换。

## Why

P3 被 gate 拒绝时，agent 需要知道“下一步由谁/以什么角色完成验证”。缺少角色指引会导致在 builder 角色下重复尝试或遗漏验证流程。

## What Changes

- 调整 `_lib/archive.sh` 中 no-valid-verdict-cache 分支文案，增加角色切换建议（`scripts/role-switch.sh verifier ...` 或等价项目约定）。
- 必要时同步 phase3 文案/文档。

## Acceptance

- [ ] gate 因缺少有效 verdict cache 失败时，输出包含明确的 verifier 角色切换指引。
- [ ] 原有三条出路文案仍然存在。
- [ ] 现有 archive gate 测试通过或按新文案更新后通过。

## Capabilities

- `archive-gate-ux`: 归档门失败提示可操作地引导到 verifier 角色。

## Impact

- 正面：减少 P3 失败后的角色误用与往返。
- 风险：文案测试易碎；需只断言关键提示。
- 兼容：不改 gate 语义。

## 验收标准

- [ ] 人工/测试触发 no-valid-verdict-cache 分支可看到角色切换提示。
- [ ] 不影响 SKIP_RDD_VERIFIER 与 strict gate 行为。
