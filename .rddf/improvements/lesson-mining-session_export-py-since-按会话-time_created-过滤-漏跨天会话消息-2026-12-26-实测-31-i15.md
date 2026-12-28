---
issue_ref: 15
gh_repo: chisuhua/rdd-workflow
---
# lesson-mining-session_export-py-since-按会话-time_created-过滤-漏跨天会话消息-2026-12-26-实测-31-i15

**优先级**: TBD | **来源**: from-issue (chisuhua/rdd-workflow#15)
**issue_ref**: 15
**gh_repo**: chisuhua/rdd-workflow
**类型**: feature
**主题**: [完整多会话支持, 定时循环与事件触发, 提案生成阶段 — 自动跨仓分析]

## 架构依据

_待 brainstorm 填写 (上游 issue: https://github.com/chisuhua/rdd-workflow/issues/15)_

## 范围

- **In Scope**: _待 brainstorm 确认_
- **Out Scope**: _待 brainstorm 确认_

## 关键场景

- GIVEN _待 brainstorm 填写_
  WHEN _
  THEN _

## 技术约束

- MUST _
- MUST NOT _
- SHOULD _

## Why

_待 brainstorm 填写_

## What Changes

- **In Scope**: _待 brainstorm 确认_
- **Out Scope**: _待 brainstorm 确认_

## Capabilities

- MUST _

## Impact

- MUST NOT _

## Acceptance

- [ ] _
- [ ] _
- [ ] _

## 上游 Issue 原文

**title**: [lesson-mining] session_export.py --since 按会话 time_created 过滤 ⇒ 漏跨天会话消息（2026-12-26 实测 31%）

<!-- 引用自 https://github.com/chisuhua/rdd-workflow/issues/15 (2026-12-28) -->

**来源**：2026-12-28 候选复核（`lesson-mining-daily` 产出，`~/.config/opencode`；同族背景 issue C2）。

### 现象

`session_export.py --since YYYY-MM-DD` 过滤的是**会话创建时间**（`s["time"][:10] >= args.since`，`list_sessions` 取 `time_created`），不是消息时间 / 会话活动时间。

2026-12-26 当日 `session_message` 共 5093 条，其中 **1560 条（31%）** 来自 12-25 及更早创建、但当天仍在活动的 **12 个会话**（11 个 12-25 创建 + 1 个 12-15 创建）。

### 现状规避

`lesson-mining-daily` automation 用 `--since 2 days ago` 的窗口覆盖多数跨天会话（仍漏 12-15 那 1 例，13 条；再调大窗口会撞 `list_sessions` 的 500 上限）。

### 建议

`--since` 改按会话活动时间过滤（`time_updated` 或存在 `message.time_created >= since`）；或新增 `--since-activity` 选项。

<!-- lesson-mining-candidate-C3 -->

