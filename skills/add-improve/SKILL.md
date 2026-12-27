---
name: add-improve
description: |
  Improvement (`.rddf/improvements/<name>.md` 5-segment draft) creation entry.

  Invoke when BOTH:
    1. No `.rddf/improvements/<name>.md` exists
    2. 5-segment draft needed (Why / What Changes / Acceptance / Capabilities / Impact)

  Default: HARD-GATE brainstorm enforced via `pre_create_brainstorm_check.sh`.

  Boundary ownership: see role.boundaries.owns / not_owns.
license: MIT
compatibility: Requires rdd-workflow 项目结构（.rddf/improvements/ 目录、improvement-suggestions.md）
metadata:
  version: "1.0"
  author: sisyphus
  evolved-from: "rdd-workflow-brainstorm — 入口包装器"
  user-invocable: true
---

> 📖 **术语澄清**: 本 skill 创建的是 **improvement**(改进提案,`.rddf/improvements/<name>.md` 5 段草稿)和注册到 `improvement-suggestions.md`,**不是 openspec proposal**。`openspec/changes/<name>/` 由 rdd-builder P0 创建。详见 [AGENTS.md 关键术语对照表](../../AGENTS.md)。

# Add Improve — 添加改进提案

创建格式规范的改进提案。流程：

```
add-improve
  └─→ rdd-workflow-brainstorm  — 探索需求、设计方案、输出 5 段内容
  └─→ 创建 .rddf/improvements/<name>.md
  └─→ 注册到 improvement-suggestions.md
  └─→ 引导下一步
```

## 前置条件

确认项目根目录存在以下文件/目录，如缺失则提示创建：
- <a href=".rddf/improvements/` 目录
- `improvement-suggestions.md` —— 位于 `.rddf/`（旧项目在项目根目录，`_lib/core/rddf_paths.py` 解析）；缺失则自动创建索引模版

## 使用方式

```bash
# 直接调用，交互式创建提案
skill_use("add-improve")

# 或直接指定名称（跳过命名环节）：
# skill_use("add-improve fix-login-timeout")
```

## 执行流程

### Phase 0 — 无参数模式

**入口条件**：`skill_use("add-improve")` 无参数调用。

**<HARD-GATE>**：无参数模式下第一轮**不得**使用 `question` 工具弹出多选菜单。

**行为**：

1. AI 必须使用纯文本 prompt 向用户收集改进描述。
2. prompt 模板：
   > "请用自然语言描述你想改进的内容（包含: 症状/痛点/期望效果/优先级/是否引用 ADR）"
3. 禁用清单：
   - 不允许把"描述改进"做成多选题
   - 不允许假设用户会用 `<name>` CLI 参数

**后续澄清**：用户描述改进后，后续的优先级/范围/分类等子项可以使用 `question` 工具选择题。

### Phase 1：加载 rdd-workflow-brainstorm

加载 `rdd-workflow-brainstorm` 技能，按照其 checklist 执行：

1. 探索项目上下文
2. 提出澄清问题（一次一个）
3. 提出 2-3 种方案
4. 呈现 5 段设计（逐段确认）
5. 用户批准设计

**在 Phase 1 完成前，不得进入 Phase 2。**

<HARD-GATE>
在 rdd-workflow-brainstorm 完成且用户批准设计之前，不得创建 improvement-suggestions.md 或 .rddf/improvements/<name>.md。
</HARD-GATE>

### Phase 2：创建提案文件

rdd-workflow-brainstorm 的设计获得批准后：

**<HARD-GATE>**：写入 `.rddf/improvements/<name>.md` 后，先运行
`bash skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh <proposal> --project-root <root>`
校验草案满足 brainstorm HARD-GATE：

1. **YAML frontmatter**(必须以 `---` 开头 + `---` 闭合,per `_lib/planner_attach.py` L158-160 强制)— 缺失则 `rddf planner attach` 必然失败
2. 必需章节（单一真源 `_lib/improvement_section_contract.py::GATE_REQUIRED_SECTION_GROUPS`）：`## 架构依据` / `## 范围` / `## 关键场景`（或 `## Scenarios`）/ `## Why` / `## What Changes` / `## Acceptance`(≥3 复选框) / `## Capabilities` / `## Impact`
3. `**主题**:` 字段精确匹配 `.rddf/roadmap.md` ## Phase Skeleton 表格 Theme 列

校验失败则禁止注册到 `improvement-suggestions.md`,强制先完成 brainstorm。

**存量基线（hard-gate legacy baseline）**: 历史存量默认不追溯（基线 `.rddf/config/improvement-hard-gate-baseline.json` + 门禁组合指纹，见 `python3 -m _lib.improvement_hard_gate_baseline`）；改动即须过门禁（基线内 sha 变化 ⇒ `modified_failure`）；新增失败只在显式 `--accept-new-entries <N>` 并留 PR diff 时才允许纳入基线；`--refresh` 为显式动作（默认模式只读）。活跃池（待审 / 已批准未实施）不得享豁免。

1. 确定提案名称(kebab-case)— 如果用户未提前指定,从上一步的设计内容中提取
2. 用批准的必需章节（含 `## 关键场景`）创建 `.rddf/improvements/<name>.md`(必须含 YAML frontmatter)
3. 在 `improvement-suggestions.md` 表格末尾追加行
4. 展示最终成果
5. **待审池缺段提醒**（只提示不写盘）:运行
   `python3 skills/add-improve/scripts/check_pending_drafts.py --project-root .`
   —— 对 `improvement-suggestions.md` 状态列 `待审` 且缺 P0 生成器输入段的稿给出可见提醒（点名缺失段）。

### spec-delta 载体（若本提案要 spec delta，必读）

若本 improvement 需要 change-local spec delta，必须写两个**粗体头行**（`**delta**: added|modified <capability>`
+ `**语义要求**: ...`）——格式、多行写法与 5 段约束见 `skills/rdd-builder/SKILL.md` 的 D3 spec-delta 契约
（解析单一真源 `_lib/delta_carrier.py`；doctor `improvement-delta-carrier` 会校验）。不写 `**delta**`
⇒ P0 按 opt-in 跳过 delta（不是失败）。

### Phase 3：引导下一步

建议用户后续操作:

1. **审查提案** — 检查 `.rddf/improvements/<name>.md` 内容是否完整准确(YAML frontmatter + 必需章节)
2. **attach 到 phase**:`rddf planner attach <name> --project-id "<Theme 列字符串>" --phase <phase-id>`(per `_lib/planner_attach.py` L136 校验)
3. **批准流程** — 运行 `rdd-planner` 审查该提案
4. **查看项目状态** — 运行 `rddf guide`（推荐器 CLI）

## 输出示例

### `.rddf/improvements/fix-login-timeout.md`(YAML frontmatter + 必需章节)

```markdown
---
name: fix-login-timeout
priority: P1
phase: phase-1
category: core-impl
type: feature
状态: pending
主题: 核心实现                # 必须从 .rddf/roadmap.md ## Phase Skeleton Theme 列精确匹配
依赖: ADR-0010                # 逗号分隔的 ADR 编号列表
来源: 用户反馈
生成时间: 2026-XX-XX
---

# fix-login-timeout

## 架构依据
...                          # 为什么需要修复

## 范围
- In Scope: ...
- Out Scope: ...

## 关键场景
- GIVEN ... WHEN ... THEN ...

## Why
...                          # 与"架构依据"互补的 WHY 视角

## What Changes
...                          # 具体变更范围

## Acceptance
- [ ] 验收项 1
- [ ] 验收项 2
- [ ] 验收项 3                # 至少 3 个 checkbox

## Capabilities
...                          # 新增能力清单

## Impact
...                          # 对系统的影响评估
```

### `improvement-suggestions.md` 新增行

```
| [fix-login-timeout](improvements/fix-login-timeout.md) | P1 | 用户反馈 | 2026-XX-XX |
```

## 错误处理

| 情况 | 处理方式 |
|------|----------|
| <a href=".rddf/improvements/` 目录不存在 | 自动创建 |
| `improvement-suggestions.md` 不存在 | 在 `.rddf/` 下创建带标准表头的索引文件（行内链接用 `improvements/<name>.md`） |
| 提案名称已存在 | 提示用户并用不同的名称、或者确认覆盖 |
| 用户中途放弃 | 不创建任何文件，保持项目状态不变 |

## Env-var 隔离约定

`add-improve` 支持 3 种提案创建模式（free / from-roadmap / from-issue），各模式使用**互不重叠**的 env-var 前缀：

| 模式 | Env-var 前缀 |
|------|-------------|
| free（交互式brainstorm） | `ADD_IMPROVE_` + `BRAINSTORM_` |
| from-roadmap | `ADD_IMPROVE_FROM_ROADMAP_*` + `ADD_IMPROVE_THEME` + `BRAINSTORM_RATIONALE_DRAFT` |
| from-issue | `ADD_IMPROVE_FROM_ISSUE` + `ADD_IMPROVE_GH_REPO` + `ADD_IMPROVE_ISSUE_TITLE` + `ADD_IMPROVE_ISSUE_BODY` + `ADD_IMPROVE_THEME`（可选；默认取 roadmap 首个主题） |

**隔离保证**：
- 每个脚本的 bash wrapper 在 `EXIT` 时 `trap cleanup` 自动 `unset` 仅属于自己的 env-vars。
- 运行 `from-roadmap` 后再运行 `from-issue`（反之亦然），不会产生 env-var 污染。
- 跨模式交叉调用时，被调脚本只读取自己的前缀，不会误读其他模式的变量。

**验证**：见 `tests/integration/test_from_issue_env_isolation.bats`（3 个隔离测试，全部 pass）。

## from-roadmap 模式命名选项 (improve-from-roadmap-naming-flexibility)

`from_roadmap.sh` 支持灵活的 proposal 命名，覆盖单 proposal 与多 proposal batch 创建：

```bash
bash skills/add-improve/scripts/from_roadmap.sh \
  --from-roadmap phase-1/governance \
  --theme "定时循环" \
  [--name-prefix fix-audit-] \
  [--name-suffix -rfc] \
  [--auto-name] \
  [--multi 3] \
  --project-root <path>
```

| 参数 | 效果 | 示例 |
|------|------|------|
| *(默认)* | 向后兼容：`from-roadmap-<phase>-<category>` | `from-roadmap-phase-1-governance.md` |
| `--name-prefix <prefix>` | 名称加前缀 | `fix-audit-phase-1-governance.md` |
| `--name-suffix <suffix>` | 名称加后缀 | `phase-1-governance-rfc.md` |
| `--auto-name` | 追加 timestamp 保证唯一 | `batch-phase-1-governance-20260828T093000.md` |
| `--multi <N>` | 从 1 个主题生成 N 个 sub-proposal | `from-roadmap-phase-1-governance-sub-1.md` … `-sub-3.md` |

**冲突处理**：目标名称已存在时**不覆盖**，自动追加 `-2`、`-3`…（唯一性保证）。
**Oracle C1**：所有命名参数经 env-var（`ADD_IMPROVE_NAME_PREFIX` / `ADD_IMPROVE_NAME_SUFFIX` /
`ADD_IMPROVE_AUTO_NAME` / `ADD_IMPROVE_MULTI`）传递到 `from_roadmap.py`，无 bash 字符串插值。
`from_roadmap.sh --help` 输出上述全部参数说明。