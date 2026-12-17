---
优先级: P1
来源: 2026-12-17 OpenCode 会话调用史复盘（HydraForge ses_d81f85e0）—— P0 生成 proposal 时 AC 落为 TBD
阶段: phase-2
分类: bugfix
类型: fix
状态: "draft"
主题: 阶段步骤化执行
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**优先级**: P1 | **来源**: 2026-12-17 OpenCode 会话调用史复盘（HydraForge ses_d81f85e0） | **阶段**: phase-2 | **分类**: bugfix | **类型**: fix

**主题**: 阶段步骤化执行

## 架构依据

`skills/rdd-builder/scripts/generate_full_proposal.py` 的 AC 抽取候选仅为 `["验收","验收标准","Acceptance"]`，不包含 `Acceptance Criteria`。已归档 `fix-proposal-ac-section-mapping` 仅补了 `验收/验收标准`，`fix-flow-drift-batch-1` 仅修了 verifier/doc 侧 regex；generator 侧仍漏匹配英文 `## Acceptance Criteria`，导致 improvement 含该标题时 P0 生成的 proposal AC 段落落为 TBD（实测）。

## 范围

### In Scope
- 为 generator 的 acceptance heading 别名补齐 `Acceptance Criteria`（与现有 `Acceptance`/`验收*` 并存）。
- 补回归测试：improvement 使用 `## Acceptance Criteria` 时，生成的 proposal 不产生 TBD AC 占位。
- 核对/同步相关文案或注释（仅限受影响范围）。

### Out of Scope
- 不改变 verifier 的 AC 解析语义（已由历史 fix 覆盖）。
- 不重构 proposal 生成器整体结构。

## Why

P0 自动生成 proposal 是 builder 阶段入口；AC 被误降级为 TBD 会把真实验收标准丢失到生成物之外，迫使人工补写并破坏“立项产物一次成型”的契约。

## What Changes

- 在 `skills/rdd-builder/scripts/generate_full_proposal.py` 增加 `Acceptance Criteria` heading 候选（保持现有优先级/行为兼容）。
- 新增/更新单测覆盖 `## Acceptance Criteria` 输入。
- （如有必要）在 generator 相关测试夹具中补充该标题形态。

## Acceptance

- [ ] improvement 使用 `## Acceptance Criteria` 时，`generate_full_proposal.py` 提取到 AC 条目而非空/TBD。
- [ ] 既有 `## 验收` / `## 验收标准` / `## Acceptance` 输入行为不回归。
- [ ] 新增回归测试覆盖该标题并通过。

## Capabilities

- `proposal-generation`: 正确识别 `Acceptance Criteria` 标题并生成非 TBD 的 AC 段落。

## Impact

- 正面：消除英文 AC 标题导致的 proposal TBD 丢失，减少人工补写。
- 风险：heading 匹配过宽可能误匹配；需限制为明确标题别名。
- 兼容：仅扩展别名，不移除现有别名。

## 验收标准

- [ ] 复现样本（含 `## Acceptance Criteria`）经 generator 产出 proposal，AC 段落含原始条目。
- [ ] 现有 generator 相关测试通过，新增测试通过。
