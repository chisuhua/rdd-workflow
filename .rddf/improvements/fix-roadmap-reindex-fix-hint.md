---
优先级: P2
来源: 2026-12-17 OpenCode 会话调用史复盘（rdd-workflow 调用链）—— fix_hint 指向不存在的 `rddf roadmap --reindex`
阶段: phase-1
分类: bugfix
类型: fix
状态: "draft"
主题: 2026-08-26 文档与代码一致性审计后续修复
roadmap_ref:
  project_id: 2026-08-26 文档与代码一致性审计后续修复
  phase: phase-1
---

**优先级**: P2 | **来源**: 2026-12-17 OpenCode 会话调用史复盘 | **阶段**: phase-1 | **分类**: bugfix | **类型**: fix

**主题**: 2026-08-26 文档与代码一致性审计后续修复

## 架构依据

`skills/rdd-doctor/scripts/checks/roadmap_feature_check.py:155`、`skills/rdd-doctor/scripts/checks/roadmap_phases_check.py:92`、`_lib/roadmap_md_integrity.py:118` 的 fix_hint 建议执行 `rddf roadmap --reindex`，但当前 CLI 无该子命令/参数（`rddf roadmap --help` 仅展示现有选项）。这会把用户/agent 引导到不存在的命令。

## 范围

### In Scope
- 修正上述 3 处 fix_hint 为真实存在且等价的修复命令/操作。
- 校对同类 roadmap fix_hint 是否还有同样的假命令。
- 更新相关测试断言。

### Out of Scope
- 不新增 `--reindex` CLI 功能（除非另案决定）。
- 不重构 roadmap 校验逻辑。

## Why

doctor/fix_hint 是自动化引导入口；错误命令会制造二次故障并浪费排障时间。

## What Changes

- 将 `rddf roadmap --reindex` 替换为实际可执行的建议（例如 `rddf roadmap --update-agent-md`/手工修复指引，以代码真实能力为准）。
- 补测试防止回归。

## Acceptance

- [ ] 三处 fix_hint 不再引用不存在的 `rddf roadmap --reindex`。
- [ ] 新 hint 指向仓库中真实存在的命令或明确手工步骤。
- [ ] 相关 doctor/roadmap 测试通过。

## Capabilities

- `doctor-fix-hints`: roadmap 相关诊断给出可执行的修复指引。

## Impact

- 正面：消除误导性修复命令。
- 风险：提示文案变化导致断言更新。
- 兼容：不影响检测逻辑，仅修正文案。

## 验收标准

- [ ] `rg "rddf roadmap --reindex" _lib skills/rdd-doctor/scripts/checks` 无残留（或仅历史记录允许位置）。
- [ ] 受影响检查输出的 fix_hint 可按文档实际执行。
