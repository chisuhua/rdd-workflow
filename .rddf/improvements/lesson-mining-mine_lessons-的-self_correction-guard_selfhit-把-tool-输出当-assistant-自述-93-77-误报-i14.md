---
issue_ref: 14
gh_repo: chisuhua/rdd-workflow
---
# lesson-mining-mine_lessons-的-self_correction-guard_selfhit-把-tool-输出当-assistant-自述-93-77-误报-i14

**优先级**: TBD | **来源**: from-issue (chisuhua/rdd-workflow#14)
**issue_ref**: 14
**gh_repo**: chisuhua/rdd-workflow
**类型**: feature
**主题**: [完整多会话支持, 定时循环与事件触发, 提案生成阶段 — 自动跨仓分析]

## 架构依据

_待 brainstorm 填写 (上游 issue: https://github.com/chisuhua/rdd-workflow/issues/14)_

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

**title**: [lesson-mining] mine_lessons 的 self_correction/guard_selfhit 把 tool 输出当 assistant 自述 ⇒ 93%/77% 误报

<!-- 引用自 https://github.com/chisuhua/rdd-workflow/issues/14 (2026-12-28) -->

**来源**：`lesson-mining-daily` 首次产出的候选复核（2026-12-28，`~/.config/opencode`）。候选 ≠ 结论；本 issue 给出可复算的实测数据。

### 现象

`mine_lessons.py` 的 `scan()` 中 `self_correction` / `guard_selfhit` 的判定条件只有 `rec.get("role") == "assistant" and text` —— 而 **tool 结果行的 role 也是 assistant**（`kind=tool`）⇒ 读到的文件内容 / 命令输出里的词（如「误报」「假绿」「我漏了」）被当成模型自述。

### 实测（2026-12-28；`--since 2026-12-26 --max-text 0 --include-reasoning`，导出 22887 行；mine 2629 候选 / 180 类）

| 检测器 | 命中 | 其中 `kind=tool` | 占比 |
|---|---:|---:|---:|
| `guard_selfhit` | 1043 | 968 | 93% |
| `self_correction` | 137 | 105 | 77% |
| `user_correction` | 8 | 0 | 0%（8 条里 7 条是子代理任务 prompt） |

- 最大一类 `guard_selfhit` 356 次 = 读 `.rddf/reviews/front-switch-governance-review.md` 的 tool 输出命中「误报」。
- `user_correction` 的 8 条命中里 7 条是子代理任务 prompt（含「重新」「不对」等指令词），仅 1 条是真实用户消息。

### 建议

1. `self_correction` / `guard_selfhit` 的扫描面限定为 `kind in ("text", "reasoning")`（跳过 `kind=tool` 的输出）。
2. `user_correction` 排除子代理任务 prompt（如以 `You are a subagent spawned` 开头的 user 消息 / `session_v2.parent_id` 非空的会话）。

复算入口：本地 `/tmp/opencode/lesson-mining/2026-12-28.jsonl`（对同一 JSONL 重跑 `mine_lessons.py` 即可）。

<!-- lesson-mining-candidate-C2 -->

