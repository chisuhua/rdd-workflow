---
优先级: P3
来源: 2026-12-01 第 7 项（fix-planner-feedback-theme-ref-key-compat）修复后对 329 份提案做的全量数据核算
阶段: phase-3
分类: governance
类型: fix
状态: 已落地（2026-12-02 · `suggested_action` 改为 "reference a roadmap theme, or write `不适用（reason）` if this proposal belongs to no roadmap theme"；判据逻辑未动。判别力已验证：回退旧文案 ⇒ 3 个测试红。7 份「不适用」仍不被命中（回归），且 `不适用` 不带理由也接受 —— 强制理由属新增判据，本稿明确不做）
主题: 流程定制层
---

**优先级**: P3 | **来源**: 第 7 项修复后的全量数据核算 | **阶段**: phase-3 | **分类**: governance | **类型**: fix

**主题**: 流程定制层

> 本稿的具体议题 = `unmapped_proposal` 判据的**提示文案**误导作者去造假映射（不是判据逻辑，也不是 theme 集合的定义）。

## Why

`planner_feedback` 对「缺 theme_ref」的提案报 `unmapped_proposal`，其 `suggested_action` 是：

```
add theme_ref to frontmatter or add matching Phase Skeleton theme
```

**这句话是误导的**（2026-12-01 全量核算实证）：

| 事实 | 数据 |
|---|---|
| 判据**只判空**（`if not imp["theme_ref"]`），**不校验**是否匹配任何 theme | `planner_feedback.py:472` |
| 所以写 `不适用` 的 7 份提案**本来就不会被报** | 实测 0/7 命中 |
| 但 roadmap 只有 **19 个 theme**（10 phase + 9 feature 长描述），而提案有 **329 份** | theme 集合实测 |
| 有主题的 108 份里，能归属这 19 个 theme 的只有 **39 份（36.1%）** | 归一化匹配实测 |
| 其余 69 份不可归属：14 份是**提案自建短主题**（`死代码清理` / `架构收敛` / `架构退役` / `静态检查口径` / `events 类型接入` / `历史回放命令` / `平台层 session 注入` / `跨项目 CLI 契约一致性`）、48 份是**自由散文**、7 份是「不适用」 | 实测分类 |
| 另有 **221 份完全没有主题**（其中 **150 份是 P0/P1** ⇒ 持续报 critical） | 实测 |

⇒ 一个维护者看到 221 份报警，读到的指令是「add matching Phase Skeleton theme」，
而他的提案（bug 修复 / 工具改进 / 清理）**确实不属于任何 roadmap theme**。

**他会怎么做？** 从 19 个里挑一个最接近的挂上去 —— 这是**假映射**。
假映射比留空**更坏**：留空会被判据如实报出，假映射会**骗过判据**。

**而实际上他可以写 `不适用`** —— 7 份现存提案就是这么做的，判据也确实接受。
**只是文案没说。**

## What Changes

改 `suggested_action` 的文案，把**显式出口**说出来：

```
reference a roadmap theme, or write `不适用（reason）` if this proposal
belongs to no roadmap theme
```

并在提案模板/文档里写明「不适用」是**合法写法**，要求带括号理由（与现存 3 份的写法一致：
`不适用（roadmap 操作原语补全，非 roadmap 主题机制）`）。

**不改判据逻辑**（仍只判空），**不定义** theme 集合的权威来源，**不批量补**任何 theme。

## 架构依据

**判据现状**（`_lib/planner_feedback.py:472-493`）：

```python
if not imp["theme_ref"]:                     # 只判空
    severity = "critical" if imp["priority"] in ("P0","P1") else "warning"
    ...
    suggested_action="add theme_ref to frontmatter or add matching Phase Skeleton theme"
```

**判据与文案不一致**：文案说「matching Phase Skeleton theme」（暗示要匹配），
代码只判「非空」。这个不一致正是 221 份被误导的根源。

**theme 集合本身有两套且不同步**（本稿**不**解决，仅记录为前置背景）：

| 来源 | 数量 | 形态 |
|---|---|---|
| `.rddf/roadmap.md` 的 `## Phase Skeleton` | 10 | 干净单值 |
| `{phases,features}/*.md` 的 `主题:` 行（HARD-GATE 校验器用这套） | 13 项 | phases 的是 **YAML 列表原样**（`[a, b, c]`），features 的是 93–107 字符长描述 |

两套交集仅 1 个。⇒「哪个是权威」是独立议题，见 Out of Scope。

## 范围

**In Scope**：

- 改 `suggested_action` 文案：给出 `不适用（理由）` 这个显式出口；
- 加测试钉住这条文案（防未来改回只提 theme）；
- 在 `.rddf/improvements/` 的既有文档处说明「不适用」的合法形态（带括号理由）。

**Out of Scope**：

- **不改判据逻辑**（仍只判空 —— 这是既有语义，改它需要先裁决别的）；
- **不定义 theme 集合的权威来源**（两套不同步是独立议题）；
- **不加「theme_ref 必须匹配集合」的校验** —— ⚠ 数据已证这不可行：
  ＊88% 的提案无合规 theme，且 221 份无主题的只有 **8%（18/221）** 的 `阶段` 字段
  能定位到 phase（其余是 `v2.1` / `v2.2` / `default` 等版本号或空值），
  而每个 phase 有 2–4 个 theme ⇒ **自动推断必然造假映射**；
- 不批量给 221 份补主题；不强制给 5 份纯 `不适用` 补理由（示范即可，不靠判据逼数据）；
- 不改 `rddf status` / dashboard 的展示逻辑。

## 关键场景

1. 一份属于 bug 修复的提案（不属于任何 roadmap theme）⇒ 作者读到新文案
   ⇒ 写 `不适用（本提案为清理，非 roadmap 主题机制）` ⇒ 判据不报 ⇒ **没有造假映射**；
2. 一份确实属于 `流程定制层` 的提案 ⇒ 照常写 theme ⇒ 判据不报；
3. 一份什么都不写 ⇒ 照常报警（判据不变）⇒ 提示里现在多了出口选项；
4. 已有的 7 份「不适用」⇒ 行为不变（现状本就不报），无需迁移。

## 技术约束

- **只改文案**：`suggested_action` 是提示字符串，改它不改变任何判定结果 ⇒ 零行为风险；
- **必须与判据实际行为一致**：文案不得再暗示「必须匹配」（代码不校验匹配）；
- 「不适用」的推荐形态 = `不适用（理由）`（与现存 3 份一致），但判据**不强制**校验理由
  —— 强制它需要一条新判据，属防复发另案；
- 文案用英文（与 `suggested_action` 现有语言一致）。

## 验收标准

- [x] **AC1（出口说出来了）** `suggested_action` 文案含「不适用」出口，
      且不再出现「matching Phase Skeleton theme」这种暗示必须匹配的表述；
- [x] **AC2（防回退）** 有一条测试钉住 AC1（把文案改回只提 theme ⇒ 测试红）；
- [x] **AC3（判据不变）** 7 份「不适用」的提案仍**不被** `unmapped_proposal` 命中
      （回归断言，证明本稿没动判据）；
- [x] **AC4（真正的空仍报）** 无主题的提案仍报（其中 P0/P1 ⇒ critical），
      且提示文案含新出口；
- [x] **AC5（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）。

## Acceptance

> 与上方 `## 验收标准` 同内容（`add-improve` 的 7 段结构要求 `## Acceptance` 一段）。
> 生成器优先取 `验收标准` ⇒ 上面那份是**生效版本**，本段仅为满足结构校验器。

- [x] **AC1（出口说出来了）** 文案含「不适用」出口，不再暗示必须匹配集合。
- [x] **AC2（防回退）** 测试钉住文案。
- [x] **AC3（判据不变）** 7 份「不适用」仍不被命中。
- [x] **AC4（真正的空仍报）** 无主题仍报，提示含新出口。
- [x] **AC5（门）** `--full --regression` 全绿。

## Capabilities

- MUST: 提示文案与实际判据行为一致（不得暗示代码并未实施的校验）。
- MUST: 明确给出「本提案不属于任何 roadmap theme」时的合法写法。
- MUST NOT: 改判据的判定逻辑；批量补 theme；强制校验「不适用」的理由。
- MUST NOT: 引入「theme_ref 必须匹配集合」的校验（88% 无合规 theme + 无法自动推断）。

## Impact

| 面 | 影响 |
|---|---|
| `_lib/planner_feedback.py` 的 `suggested_action` | 文案改写（不影响判定结果） |
| `planner-feedback` 的报警数量 | **不变**（仍 221 份报） |
| 221 份无主题提案的维护者 | 从「被迫造假映射」变为「知道可以写不适用」 |
| 7 份「不适用」的提案 | 行为不变 |
| 判据逻辑 / theme 集合 / 批量数据 | **全部不改** |

## 数据附录（2026-12-01 实测，供后续议题复用）

| 口径 | 数值 |
|---|---|
| 提案总数 | 329 |
| 有主题 | 108（32.8%） |
| ├ 能归属 19 个 roadmap theme | 39（36.1%） |
| └ 不可归属 | 69（7 不适用 / 14 自建短主题 / 48 自由散文） |
| 无主题 | 221（67.2%），其中 P0/P1 = 150 |
| `阶段` 字段能定位到 phase 的无主题提案 | **18 / 221 = 8.2%**（其余是 v2.1/v2.2/default 等版本号） |

⇒ 这些数字是「不能要求归入 roadmap theme」的**直接依据**：
无论「严格引用」还是「自动推断」，都会对一个 88% 无合规归处的池子造假。
