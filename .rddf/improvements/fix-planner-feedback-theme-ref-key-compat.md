---
优先级: P2
来源: 2026-12-01 `rddf status` pending 面审查时发现 —— 328 份 improvement 中 325 份缺 `theme_ref`，planner-feedback 因此持续产出 271 条 `unmapped_proposal` 告警
阶段: phase-3
分类: governance
类型: fix
状态: 已落地（2026-12-01 · 根因不是「字段没填」而是**扫描器读不到键**：`planner_feedback._scan_improvements` 自带一份只认英文键 `priority`/`theme_ref` 的解析，而本仓 frontmatter 用中文键 `优先级`/`主题` ⇒ 218 份真实 P0/P1 全被回落成 P3，severity 规则永不触发；已改为复用单一真源 `_lib.state_reader.read_improvement_entries`（中英归一）⇒ 读到 P0/P1 从 15 升到 219、`主题` 从 2 升到 107）
主题: 流程定制层
---

**优先级**: P2 | **来源**: 2026-12-01 `rddf status` pending 面审查 | **阶段**: phase-3 | **分类**: governance | **类型**: fix

**主题**: 流程定制层

> proposal 的 theme_ref 判据读不到中文键 ⇒ 优先级与主题双双失效
> （本稿的 specific 主题描述；上面那行是 roadmap theme 归属，供判据比对）

## Why

`planner-feedback` 有一条判据：提案缺 `theme_ref` ⇒ 报 `unmapped_proposal`（P0/P1 ⇒ critical），
提示「该提案没有映射到任何 roadmap theme」。

本仓 328 份 improvement 里有 **325 份**缺 `theme_ref` ⇒ 该判据持续产出 **271 条** open 告警，
其中 4 条 critical —— 告警面长期淹没真实信号。

**但根因不是「字段没填」**（2026-12-01 实测）：

`_lib/planner_feedback.py::_scan_improvements` 自己写了一份 front matter 解析，
只读**英文键** `name` / `priority` / `theme_ref`；而本仓的 front matter 用**中文键**
（`优先级` / `状态` / `主题`）—— 328 份里 316 份是中文键、25 份是英文键、7 份两者皆无。

⇒ 两个后果：

| 判据要读的字段 | 实际读到 | 后果 |
|---|---|---|
| `priority` | 默认 `P3`（中文键读不到） | **218 份真实 P0/P1 全被回落成 P3** ⇒ severity 规则（critical if P0/P1）几乎永不触发 |
| `theme_ref` | 空（英文键无人写；中文键是 `主题`） | 判据对几乎所有提案都报「缺 theme_ref」 |

⇒ 这不是「数据没填」，是**两个读取器对同一批文件给出两个答案**：
`_lib/state_reader.read_improvement_entries` 已实现中英归一
（`entry["priority"] = _first_str(meta, "priority", "优先级")`），
dashboard 走它 ⇒ 正常；`planner_feedback` 绕过它自己写 ⇒ 失效。

## What Changes

`_lib/planner_feedback.py::_scan_improvements` 改为复用 `_lib.state_reader.read_improvement_entries`
（单一真源，已实现中英归一），不再自带一份解析。

`theme_ref` 的取值改为 `theme_ref`（英文键）**或** `主题`（中文键）——
本仓的 `主题` 字段实际存的是**提案自己的主题描述**（自由散文），
这与判据原意（「映射到 roadmap theme」）**不完全一致**（见下方「语义遗留」）。

⚠ 本稿**只修读取器**（读得到正确的优先级与主题），
**不改判据语义**、**不批量补 `theme_ref`**（见「为什么不做那两件事」）。

## 架构依据

**front matter 的键归一已有单一真源**：`_lib/state_reader.read_improvement_entries`
用 `_first_str(meta, "priority", "优先级")` 的形式同时接受英文键与中文别名，
覆盖 `priority` / `phase` / `category` / `source` / `effort` / `status` 六组
（`_lib/state_reader.py:455-470`）。`_lib/dashboard/__init__.py` 已依赖它读同一批文件。

**本仓的键约定事实**（2026-12-01 实测 328 份）：

| 键约定 | 份数 |
|---|---|
| 中文键（`优先级` / `状态` / `主题`） | 316 |
| 英文键（`priority` / `status` / `theme_ref`） | 25 |
| 两者皆无 | 7 |

⇒ 「英文键是常态」这个假设在本仓**不成立**。而 `planner_feedback._scan_improvements`
自己写了一份 `re.match(r"^---\n(.*?)\n---")` + `fm.get("priority", "P3")` 的解析，
**只认英文键** ⇒ 对 316 份中文键文件一律回落默认值。

**这是「同一批文件有两个读取器」，不是「数据没填」**：

| 字段 | 真源读到 | `_scan_improvements`（修复前）读到 | 后果 |
|---|---|---|---|
| `priority` | P0/P1（219 份） | 默认 `P3`（仅 15 份英文键读到真值） | severity 规则 `critical if P0/P1` 几乎永不触发 |
| `theme_ref` | — | 空（英文键无人写；中文键是 `主题`） | 判据对 326 份提案都报「缺 theme_ref」 |

⇒ 本稿把第二份解析删掉、改为调用真源，**不是新增约定**，是消除重复实现。

## 范围

**In Scope**：

- `_lib/planner_feedback.py::_scan_improvements` 复用单一真源，不再自带解析；
- 回归用例：中文键 front matter（`优先级: P0`）⇒ 扫描器读到 `P0` ⇒ severity 为 `critical`；
  英文键 front matter ⇒ 同样读到（两套约定都支持）。

**Out of Scope**：

- **不批量补 `theme_ref`**（见「为什么不做那两件事」第 1 条）；
- **不改判据语义**（「缺 theme_ref ⇒ unmapped」这个规则本身不动）；
- 不改 `_lib/state_reader.read_improvement_entries`（它已是正确实现）；
- 不清理已产出的 271 条历史 `unmapped_proposal` 反馈（存量反馈的处置属 planner 侧；
  下次 `planner sync` 重算时按新读取器刷新）。

## 关键场景

1. 一份中文键 front matter（`优先级: P0`）⇒ 扫描器读到 `P0` ⇒ 缺 `theme_ref` 时报 **critical**
   （修复前报 warning —— P0 被当成 P3）；
2. 一份英文键 front matter（`priority: P1`）⇒ 同样读到 `P1`；
3. 一份带 `主题` 的 front matter ⇒ 扫描器读到该主题 ⇒ 不再被报「缺 theme_ref」；
4. front matter 无优先级键 ⇒ 回落 `P3`（既有默认，不变）。

## 技术约束

- **单一真源**：front matter 的键归一只允许一处实现 ⇒ `_scan_improvements` 不得再自带解析
  （两个读取器对同一批文件给两个答案，正是本缺陷本身）；
- 不改 `read_improvement_entries` 的既有语义（它已被 dashboard 依赖，改动面会外溢）；
- 回归用例必须覆盖**两套键约定**（中文 `优先级` / 英文 `priority`）—— 否则下一个人又会写一份只认一种。

## 验收标准

- [ ] **AC1（红→绿）** fixture：中文键 front matter（`优先级: P0`）⇒ `_scan_improvements` 返回 `P0`
      （修复前返回默认 `P3`）；英文键（`priority: P1`）⇒ 返回 `P1`。
- [ ] **AC2（severity 联动）** 上述 P0 fixture 缺 `theme_ref` ⇒ 判据的 severity 为 `critical`
      （修复前为 `warning`）。
- [ ] **AC3（中文主题键）** 带 `主题` 的 front matter ⇒ 扫描器读到该主题 ⇒ 不被报「缺 theme_ref」。
- [ ] **AC4（单一真源）** `_scan_improvements` 不再自带 front matter 解析
      （用例断言其不再直接读 `priority` 英文键路径，或断言其调用了 `read_improvement_entries`）。
- [ ] **AC5（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）。

## Acceptance

> 与上方 `## 验收标准` 同内容（`add-improve` 的 7 段结构要求 `## Acceptance` 一段）。
> 生成器优先取 `验收标准` ⇒ 上面那份是**生效版本**，本段仅为满足结构校验器。

- [ ] **AC1（红→绿）** 中文键 `优先级: P0` ⇒ 读到 `P0`；英文键 `priority: P1` ⇒ 读到 `P1`。
- [ ] **AC2（severity 联动）** 中文键 P0 且缺 `theme_ref` ⇒ severity 为 `critical`（修复前 `warning`）。
- [ ] **AC3（中文主题键）** 带 `主题` 的 front matter ⇒ 扫描器读到该主题 ⇒ 不被报「缺 theme_ref」。
- [ ] **AC4（单一真源）** `_scan_improvements` 不再自带 front matter 解析。
- [ ] **AC5（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）。

## Capabilities

- MUST: 提案的优先级与主题被**正确读取**（两套键约定都支持）。
- MUST: front matter 的键归一只有一个实现（读取器不得自带第二份）。
- MUST NOT: 把「本仓 `主题` 字段存的是自由描述」当作「已映射到 roadmap theme」——
      那是判据**语义**的遗留问题，另案（见下）。

## Impact

| 面 | 影响 |
|---|---|
| `_lib/planner_feedback.py::_scan_improvements` | 改为复用 `read_improvement_entries` |
| `planner-feedback` 的 `unmapped_proposal` 严重度 | P0/P1 提案从 warning 升为 critical（**判据本来的意图**） |
| `planner-feedback` 的 `unmapped_proposal` 条数 | 减少（读到 `主题` 的 107 份不再被报「缺 theme_ref」） |
| `_lib/state_reader.read_improvement_entries` | **不改** |
| 已产出的 271 条历史反馈 | 不动（下次重算时刷新） |

## 为什么不做那两件事（2026-12-01 记录，防后来者重提）

### 1. 不批量补 `theme_ref`

roadmap 的 theme 只有 **13 个**，而本仓有 **328** 份提案。逐份「分配」一个 theme
⇒ 大多数是**假映射**（把不相关的提案挂到不相关的 theme 上），
而 theme_ref 的用途恰恰是「该提案属于哪个 roadmap 主题」——
**假映射比空值更坏**：空值会被判据如实报出，假映射会骗过判据。

真正要做的是**收敛 roadmap 与提案池的关系**（提案归并进 theme，或 theme 细化），
那是 roadmap 层面的工作，不是「补字段」。

### 2. 不改判据语义（「缺 theme_ref ⇒ unmapped」）

修复读取器后，判据会对 **146 份真实的 P0/P1 提案**报 critical。
但这批提案的 `主题` 字段里存的是**自由描述**（如「commit-gate 声明支持 baseline / known_failures」）
而不是 roadmap theme 名 ⇒ 判据把它们报成「没有映射到任何 roadmap theme」
—— **在语义上并不完全成立**（它们有主题，只是那主题不是 roadmap 的 theme）。

⇒ 语义遗留（`主题` 字段该存什么、判据该比什么）是**独立问题**，
需要一次 roadmap ↔ 提案池口径的讨论，**不在本稿**。
本稿只保证：**判据读到的是真实数据**（不再把 P0 当 P3、不再无视中文 `主题` 键）。

**建议登记**：语义遗留另开一稿（议题：「proposal 的 `主题` 字段语义 —— 自由描述 vs roadmap theme 引用；
判据该比对哪个集合」）。
