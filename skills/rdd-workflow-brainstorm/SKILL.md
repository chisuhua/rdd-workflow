---
name: rdd-workflow-brainstorm
description: |
    Structured brainstorm helper for improvement 5-segment format.

    Invoke when BOTH:
      1. Improvement creation in progress
      2. Need 5-segment exploration (Why / What Changes / Acceptance / Capabilities / Impact)

    Default: HARD-GATE enforced (no file write before user approves design).

    Boundary ownership: see role.boundaries.owns / not_owns.
license: MIT
compatibility: Requires rdd-workflow 项目结构（.rddf/improvements/ 目录、improvement-suggestions.md）
metadata:
  version: "1.0"
  author: sisyphus
  evolved-from: "superpowers/brainstorming — 适配 rdd-workflow .rddf/improvements 提案上下文"
  user-invocable: true
---

# RDD Workflow — Brainstorm 改进提案

帮助用户将改进想法转化为格式规范的 <a href=".rddf/improvements/<name>.md` 提案文件，通过自然对话逐步完善设计。

## 与通用 brainstorming 的关键区别

| 维度 | superpowers/brainstorming | rdd-workflow-brainstorm |
|------|--------------------------|-------------------------|
| **输出** | `docs/superpowers/specs/` 设计文档 | <a href=".rddf/improvements/<name>.md` 5 段提案 |
| **额外产出** | 无 | `improvement-suggestions.md` 索引行 |
| **探索范围** | 项目代码、功能需求 | ADR、现有提案、代码问题、工作流改进 |
| **设计结构** | 自由格式 | **固定 5 段生成器输入**（单一真源 `_lib/improvement_section_contract.py::GENERATOR_INPUT_CANDIDATES`）: 架构依据(Why)/范围(What Changes)/关键场景(Scenarios)/技术约束(Capabilities)/验收标准(Acceptance) |
| **最终步骤** | 调用 writing-plans | 创建提案文件 + 注册索引 |
| **用户画像** | 新功能开发 | rdd-workflow 改进提案 |

## HARD-GATE 的存量基线（legacy baseline）

历史存量默认不追溯（机读基线 `.rddf/config/improvement-hard-gate-baseline.json` + 门禁组合指纹；
检查入口 `python3 -m _lib.improvement_hard_gate_baseline`，默认只读）；**改动即须过门禁**
（基线内 sha 变化 ⇒ `modified_failure`）；新增失败只在显式 `--accept-new-entries <N>`
并留 PR diff 时才允许纳入基线；`--refresh` 为显式动作。活跃池（待审 / 已批准未实施）
不得享豁免。

<HARD-GATE>
在用户批准设计之前，不得创建任何文件、写入任何提案、修改 improvement-suggestions.md 或采取任何实施行动。此规则适用于所有提案，无论看起来多么简单。
</HARD-GATE>

## Checklist

必须为以下每一项创建 todo 并按顺序完成：

1. **探索项目上下文** — 检查 ADR、现有 improvement 文件、improvement-suggestions.md、improvement-approved.md、项目当前状态
2. **提出澄清问题** — 一次一个，理解改进意图/范围/成功标准
3. **提出 2-3 种方案** — 含权衡分析和推荐
4. **呈现设计** — 按改进提案的 5 段结构逐段呈现，每段获得用户确认后再继续
5. **创建 <a href=".rddf/improvements/<name>.md`** — 包含完整的 5 段内容，前 5 行元数据准确
6. **注册到 `improvement-suggestions.md`** — 追加一行 Markdown 表格链接
7. **展示成果并建议下一步** — `rdd-planner` 审查提案（approve/reject/defer）

## 流程

```dot
digraph rdd_brainstorm {
    "探索项目上下文" [shape=box];
    "提出澄清问题\n(一次一个)" [shape=box];
    "提出 2-3 种方案" [shape=box];
    "用户选择方案?" [shape=diamond];
    "呈现 5 段设计\n(逐段确认)" [shape=box];
    "用户批准设计?" [shape=diamond];
    "创建 .rddf/improvements/<name>.md" [shape=doublecircle];
    "注册到 improvement-suggestions.md" [shape=box];
    "展示成果 + 建议下一步" [shape=box];

    "探索项目上下文" -> "提出澄清问题";
    "提出澄清问题" -> "提出 2-3 种方案";
    "提出 2-3 种方案" -> "用户选择方案?";
    "用户选择方案?" -> "提出 2-3 种方案" [label="都不满意，再想"];
    "用户选择方案?" -> "呈现 5 段设计\n(逐段确认)" [label="选定"];
    "呈现 5 段设计\n(逐段确认)" -> "用户批准设计?";
    "用户批准设计?" -> "呈现 5 段设计\n(逐段确认)" [label="修改"];
    "用户批准设计?" -> "创建 .rddf/improvements/<name>.md" [label="批准"];
    "创建 .rddf/improvements/<name>.md" -> "注册到 improvement-suggestions.md";
    "注册到 improvement-suggestions.md" -> "展示成果 + 建议下一步";
}
```

**结束状态是创建提案文件并注册索引。** 不需要调用 writing-plans 或其他实施技能。

## 具体步骤

### 1. 探索项目上下文

检查以下内容以理解项目状态：
- `docs/adr/` — 现有架构决策，避免冲突
- <a href=".rddf/improvements/` — 已有提案，避免重复
- `improvement-suggestions.md` — 当前提案池
- `improvement-approved.md` — 已批准提案
- 项目根目录的 `roadmap.md`（如存在）
- 最近 git 提交日志（了解工作流方向）

在探索后给出简明摘要（哪些 ADR 相关、哪些提案已存在）。

### 2. 提出澄清问题

一次一个问题，聚焦：
- 要改进什么（具体问题或痛点）
- 为什么需要改进（业务/技术驱动）
- 范围边界（哪些包含、哪些排除）
- 优先级预期（P0/P1/P2）
- 来源引用（ADR、Oracle 审查、复盘等）

初始描述收集必须开放；后续澄清可选择题。一次只问一个问题。

**OPEN-PROMPT 触发条件**（以下场景必须使用开放 prompt，禁用 question 工具）：
- 无参数调用 skill
- 用户首次表达意图
- 初始需求收集阶段

### 3. 提出 2-3 种方案

用对话方式呈现 2-3 种不同方案，包含权衡分析。先推荐再解释原因。

示例框架：
> **推荐方案：B — 增量式重构**
> - 方案 A：整体重写 — 干净彻底但风险高，影响面大
> - 方案 B：增量重构 — 分 3 步迁移，每步可独立验证
> - 方案 C：最小修改 — 改动最小但遗留技术债

引导用户选择一种方案继续。

### 4. 呈现 5 段设计

按改进提案的固定格式逐段呈现，**每段获得用户确认后再继续**：

1. **架构依据** — 引用 ADR、代码审查结论、复盘总结
2. **范围** — In Scope / Out Scope 明确边界
3. **关键场景** — GIVEN / WHEN / THEN 格式
4. **技术约束** — MUST / MUST NOT / SHOULD
5. **验收标准** — 量化可验证指标

每个 section 完成后问"This section looks right?"，确认后进入下一段。

### 5. 创建 <a href=".rddf/improvements/<name>.md`

用户批准全部设计后，创建提案文件。

**格式要求：**

```markdown
# <kebab-case-name>

**优先级**: <P0|P1|P2> | **来源**: <来源>
**阶段**: <阶段ID 或 default> | **分类**: <分类>
**类型**: <functional|debt|refactor>
**主题**: <theme-name 或 不适用>

## 架构依据
...

## 范围
- **In Scope**: ...
- **Out Scope**: ...

## 关键场景
- GIVEN ... WHEN ... THEN ...

## 技术约束
- MUST ...
- MUST NOT ...
- SHOULD ...

## 验收标准
- ...
```

**命名规则**：kebab-case，如 `fix-silent-exception`、`add-config-validation`

**`主题` 字段语义**：该提案绑定的 roadmap 主题名（来自 `roadmap.md` 第 5 列「预期改进方向」），精确字符串匹配用于覆盖率计算。**约束模式**下由 `add-improve --from-roadmap` 自动填入；**自由模式**下留空或填 `不适用`。

**常用分类参考**（从现有提案中归纳）：
- `arch-design` — 架构设计
- `infra-setup` — 基础设施
- `core-impl` — 核心实现
- `core-test` — 测试改进
- `general` — 通用（fallback）

### 6. 注册到 `improvement-suggestions.md`

在 `improvement-suggestions.md`（`.rddf/` 下；旧项目在项目根目录）的 Markdown 表格中追加一行：

```
| [<name>](improvements/<name>.md) | <优先级> | <来源> | <添加时间 YYYY-MM-DD> |
```

> 行内链接相对于索引文件：索引在 `.rddf/` 时用 `improvements/<name>.md`；索引在项目根目录时用 `.rddf/improvements/<name>.md`。解析规则见 `_lib/core/rddf_paths.py`。

用当前 UTC 日期作为添加时间。插入位置在表格末尾（`| 提案 | ... |` 表头后面任意位置均可）。

### 7. 展示成果并建议下一步

向用户展示最终输出，建议下一步：
- `rdd-planner` 审查提案（approve/reject/defer）
- 批准后 design 阶段直接落盘 `openspec/changes/<name>/{proposal.md, .openspec.yaml, roadmap-meta.yaml}`，然后进入 `rdd-builder` P1 补全 `design.md` / `tasks.md` / specs/ 并跑 deps

## 关键原则

- **一次一个问题** — 不要同时抛出多个问题
- **选择题优先** — 方便用户回答
- **YAGNI 严格** — 去掉所有不必要的范围
- **探索替代方案** — 至少 2 种方案
- **增量确认** — 逐段呈现，确认后再继续
- **灵活回退** — 用户提出修改时，回到对应阶段

## Agent 工具纪律

编辑/写入/读取前参阅 `skills/_lib/AGENT_TOOL_USAGE.md` 决策树。若命中 3 类 stale 模式
(edit oldString 过期 / write 覆盖已存在文件 / read 硬编码行号), 先 Read 再操作。
检测脚本: `skills/rdd-workflow-brainstorm/scripts/pre_tool_use_check.sh` (warn-only, 不阻断)。