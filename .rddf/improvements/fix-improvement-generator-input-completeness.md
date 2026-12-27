---
优先级: P1
priority: P1
来源: "2026-12-27 改进稿普查实测：新建 brainstorm HARD-GATE 与 P0 proposal 生成器（ADR-0065）要求两套不同章节契约，无跨契约机器断言；408 份存量 improvement 中 35% 缺生成器唯一输入源「关键场景」，生成器缺段时静默返回空串 ⇒ 可产出全空 proposal"
阶段: phase-4
分类: 质量门
类型: bugfix
状态: "待审（2026-12-27 立项 · brainstorm 设计已批准）"
生成时间: 2026-12-27
主题: 契约面 v4 残留修复
依赖: 无
roadmap_ref:
  project_id: 契约面 v4 残留修复
  phase: phase-4
---

# fix-improvement-generator-input-completeness

**主题**: 契约面 v4 残留修复
**副题**: 生成器缺输入段不得静默产空；新建门禁与生成器输入之间要有跨契约断言

## 架构依据

本仓有**两套**对 improvement 章节的要求，分属不同机制、不同年代，**彼此之间没有任何机器断言**：

| 契约 | 载体 | 要求 | 引入 |
|---|---|---|---|
| **A：新建门禁** | `skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh` | YAML frontmatter + 7 个核心章节（`架构依据` / `范围` / `Why` / `What Changes` / `Acceptance` / `Capabilities` / `Impact`）+ 正文 `**主题**:` 行 + `## Acceptance` ≥3 个 `- [ ]` + 主题值匹配 roadmap 主题（**双向子串**） | 2026-08-28（`f3355881`） |
| **B：P0 生成器输入** | `skills/rdd-builder/scripts/generate_full_proposal.py`（ADR-0065 D2 mapping） | 5 段：`why` ← `Why`∪`架构依据`；`scope` ← `范围`∪`What Changes`∪`Scope`；`scenarios` ← `关键场景`∪`Scenarios`；`constraints` ← `技术约束`∪`Capabilities`∪`Constraints`；`acceptance` ← `验收`∪`验收标准`∪`Acceptance`∪`Acceptance Criteria` | ADR-0025 / ADR-0065 |

`skills/add-improve/scripts/from_roadmap.py` 的模板**同时**产出 10 个章节 ⇒ **新建**稿同时满足两契约。
但「同时满足」没有任何机器保证 —— 模板改一半、门禁改一半，都会静默失衡。

### 存量语料与两契约的落差（2026-12-27 实测，408 份）

**契约 A（新建门禁）**：校验器逐份实跑 ⇒ **326 份判失败 / 82 份通过**。失败原因（校验器自报）：

| 原因 | 份数 |
|---|---|
| 缺 `**主题**:` 行 | 233 |
| 主题值不匹配（其中 233 条为空值同因；另约 60 条写成描述句，如 `不适用`、`阶段步骤化执行 —— <副题>`） | 79 |
| 缺核心章节（校验器逐章节报，合计 2 151 次 ⇒ 约 307 份至少缺一个） | ≈307 |
| `## Acceptance` checkbox < 3 | 3 |
| frontmatter 畸形（无闭合 `---`） | 4 |

章节存在率：`## 架构依据` 365 / `## 范围` 365 / `## Why` **144** / `## What Changes` 140 /
`## Acceptance` **138** / `## Capabilities` 176 / `## Impact` 179（总数 408）。

**契约 B（生成器输入）** —— 缺失率（这才是**有功能后果**的一面）：

| 生成器段 | 候选标题 | 缺失份数 | 缺失率 |
|---|---|---|---|
| `why` | `Why` ∪ `架构依据` | 12 | 2% |
| `scope` | `范围` ∪ `What Changes` ∪ `Scope` | 15 | 3% |
| **`scenarios`** | **`关键场景` ∪ `Scenarios`** | **145** | **35%** |
| `constraints` | `技术约束` ∪ `Capabilities` ∪ `Constraints` | 29 | 7% |
| `acceptance` | `验收` ∪ `验收标准` ∪ `Acceptance` ∪ `Acceptance Criteria` | 13 | 3% |
| **5 段全缺** | —— | **11** | 3% |

### 真实风险 1：缺段 ⇒ 静默产出残缺 proposal

`generate_full_proposal.py` 的 `_extract_section`（`:98-101`）文档写明
「Extract content under '## \<title\>' up to next '## '. **Returns '' if missing.**」
⇒ **段缺失时不报错、不告警，直接产出空段**。

⇒ 对那 **145 份缺 `## 关键场景`** 的 improvement 跑 P0 生成器，会得到**关键场景段为空**的
proposal.md，且**一切正常退出**；对 **11 份 5 段全缺**的，会得到一份全空的 proposal。
下游 `openspec validate` 对空场景**不报错**（场景数为 0 是合法的）⇒ **假绿**。

而 `scenarios` 段的候选标题只有 `关键场景` / `Scenarios` —— 契约 A 的 7 个核心章节里
**没有**它 ⇒ **过得了新建门禁的稿，仍可能缺生成器的 `scenarios` 输入**。
这正是「两契约之间无跨契约断言」的具体后果。

### 真实风险 2：两契约的章节名**语义重叠**，靠候选序任取其一

契约 A 与契约 B 都含「范围」语义的章节：`from_roadmap.py` / `from_issue.py` 的模板**同时**产出
`## 范围` 与 `## What Changes`，而生成器的 `scope` 候选标题是 `["范围", "What Changes", "Scope"]`
⇒ 命中 2 个 ⇒ 触发 `warn_ambiguous=True` 路径，按**候选序**取 `范围`。

2026-12-27 实测：对全 corpus（409 份）跑生成器，**113 份（28%）触发**
「proposal: 范围节候选歧义（`['范围', 'What Changes']`）⇒ 取候选序靠前者（范围）」告警。

⇒ 也就是说：**连「按官方模板新建」的稿，也在生成时走一条有歧义的解析路径**，
且「取哪个」由候选数组顺序决定，不由任何显式契约决定。
这与风险 1 同源：**两套契约没有一份机器可对照的映射表**。

### 为什么至今无人发现

- 校验器是 **pre-create only**（只在新建时跑），存量从不被检查 ⇒ 326/408 长期不被看见；
- CI 里 `tests/integration/test_brainstorm_hardgate.bats` 只跑**合成夹具**
  （`write_complete` 造的 10 段样例），**从不跑真实 corpus** ⇒ 门禁与语料的落差对 CI 不可见；
- 「语料有多少不满足新建门禁」这件事，本次是**人工跑 408 次校验器**才得到的
  —— 这本身就是「只能靠人肉复盘才发现」的实例。

## 范围

- **In Scope**:
  - **生成器缺段不得静默**：`generate_full_proposal.py` 在任一 5 段输入缺失时
    **非零退出并点名缺哪一段**（不再返回空串）；缺失清单与「可接受来源标题」写进错误文案。
  - **跨契约断言**：加机器断言「**过 brainstorm HARD-GATE ⇒ 生成器 5 段输入齐全**」。
    当前**不成立**（门禁不要求 `## 关键场景`）⇒ 门禁必须补上 `关键场景` / `Scenarios` 一项，
    或生成器接受 `Capabilities`/`Impact` 之外的等价来源 —— 由实施时选其一并加断言。
  - **模板双契约保证**：`from_roadmap.py` / `from_issue.py` 的模板产出**必然**同时满足两契约
    （单测直接跑模板生成 → 跑门禁 → 跑生成器 5 段检查）。
  - **巡检面**：新增 `rddf doctor --category improvement-generator-input`，报告存量中缺失
    生成器输入段的 improvement（计数 + 名单 + 分段缺失率），**advisory**（不 fail CI）。
  - 存量语料**不批量改写**（见 Out Scope），但**缺口在巡检面上可见**，且对**将要立项**的稿
    （活动提案池内）给出前置提醒。
- **Out Scope**:
  - **不批量改写 326 份存量 improvement**（大 diff、违反「历史记述不回改」、且多数已归档无实施价值）。
  - 不改 `opencode` 会话库、不改 skill 的检测器语义（归另两份提案）。
  - 不把 `**主题**:` 行的匹配语义放宽（前缀/子串）—— 233 份**根本没有**该行，
    放宽只覆盖约 24 份「带副题」写法，且会让「从未通过过门禁的存量」突然变绿 ⇒ 判据被稀释。
  - 不要求存量补 `## Why` / `## Acceptance` 等**非生成器输入**的章节（它们对生成器有 fallback）。
  - 不改 `rddf doctor` 的门禁分级（新增巡检面为 advisory）。

## 关键场景

- GIVEN 一个缺 `## 关键场景` 的 improvement
  WHEN 执行 `generate_full_proposal.py`
  THEN **非零退出**并点名「缺少生成器输入段 `scenarios`（可接受标题：`关键场景` / `Scenarios`）」，
  **不**产出空段的 proposal
- GIVEN 一份同时满足契约 A 与契约 B 的 improvement
  WHEN 执行 `generate_full_proposal.py`
  THEN 正常产出，5 段均非空
- GIVEN 一个**过得了 brainstorm HARD-GATE** 但缺 `## 关键场景` 的 improvement
  WHEN 跑跨契约断言
  THEN 断言**失败**（暴露门禁缺口）；修正后「过门禁 ⇒ 5 段齐全」成立
- GIVEN `from_roadmap.py` / `from_issue.py` 生成的模板稿
  WHEN 跑门禁 + 生成器 5 段检查
  THEN **两者同时通过**（模板双契约保证）
- GIVEN 本仓真实 corpus（408 份）
  WHEN 跑 `rddf doctor --category improvement-generator-input`
  THEN 输出**可数**的分段缺失率与名单（当前基线：`scenarios` 缺 145 份、5 段全缺 11 份），
  严重度为 advisory（**不** fail CI）

## 技术约束

- MUST 生成器在 5 段输入任一缺失时**非零退出并点名缺失段**，不得产出空段。
- MUST 缺失清单与「可接受来源标题」出现在错误文案里（便于修复）。
- MUST 存在**跨契约机器断言**：过 brainstorm HARD-GATE ⇒ 生成器 5 段输入齐全（单测直接断言）。
- MUST `from_roadmap.py` / `from_issue.py` 模板产出**必然**同时满足两契约（单测覆盖）。
- MUST 新增 doctor 巡检面 `improvement-generator-input`，报告**可数**清单，且严重度为 advisory。
- MUST 巡检面**不自证**：在合成夹具上必须红（漏段 ⇒ 报出），在真实仓上必须给出可数清单。
- MUST NOT 批量改写存量 326 份 improvement（历史记述不回改）。
- MUST NOT 放宽 `**主题**:` 行的匹配语义来「让存量变绿」。
- MUST NOT 把新增巡检面接入 fail-on-CRITICAL 门（存量必然红 ⇒ 会把 CI 打红）。
- SHOULD 巡检面输出**分段缺失率**（哪一段缺、缺多少），而非只给总数。

## 验收标准

见 `## Acceptance`（可勾选验收判据，9 条）。

## Why

用户最初以为这只是一条「写法不统一」的排版问题。实测后发现它是**静默残缺产出**：
145 份（35%）的存量 improvement 缺 P0 生成器唯一的「关键场景」输入源，
生成器对缺失段返回空串且**一切正常退出** ⇒ 可产出关键场景为空的 proposal，
而 `openspec validate` 对空场景不报错 ⇒ **假绿**。

更关键的是：**过得了新建门禁的稿，仍可能缺生成器输入**（门禁的 7 个核心章节里没有 `关键场景`），
两套契约之间没有任何机器断言。这与本仓已记录的「判据不得自我满足」「假绿」是同一类问题：
CI 只跑合成夹具，真实 corpus 的落差对 CI 永远不可见。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| A（推荐）生成器缺段显式失败 + 跨契约断言 + 模板双契约保证 + advisory 巡检面 | 4 处改动：生成器失败语义、门禁/生成器契约对齐、模板单测、新 doctor 巡检面（可见但不 fail CI） | 推荐：把「假绿」堵在生成器入口，存量不批量改写而**变可见**，改动面可控 |
| B 批量改写 326 份存量 | 把存量补齐到新建门禁格式 | 拒绝：大 diff（326 份）、违反「历史记述不回改」、且多数存量已归档，补写后无人复核、价值极低 |
| C 放宽 `**主题**:` 匹配语义（前缀匹配） | 让 24 份「带副题」写法通过门禁 | 拒绝：只覆盖 326 份里的约 24 份（233 份**根本没有**该行）；且会让从未通过过门禁的存量突然变绿 ⇒ 判据被稀释 |

**推荐 A。**

### 具体动作

1. `generate_full_proposal.py`：`_extract_section` 的缺失结果不再直接返回 `''` ——
   收集 5 段缺失清单（含可接受标题），若非空则**非零退出**并打印清单；同时保留「显式传空段」的合法用法。
2. 契约对齐（实施时二选一，加断言）：
   - **选项 i**：brainstorm HARD-GATE 的核心章节清单增补 `关键场景`（或 `Scenarios`），
     并把 `from_roadmap.py` / `from_issue.py` 模板的 `## 关键场景` 纳入必检；
   - **选项 ii**：生成器的 `scenarios` 候选标题增补 `Capabilities` / `Impact` 之外的等价来源。
   （选项 i 更贴近「5 段契约」的本意，且不稀释生成器语义。）
3. 跨契约单测：合成一份「过门禁但缺 `## 关键场景`」的稿 ⇒ 断言跨契约检查**失败**；
   合成一份两契约都过的稿 ⇒ 断言**通过**。
4. 模板双契约单测：直接调用 `from_roadmap.py` / `from_issue.py` 生成模板稿 ⇒
   跑门禁 + 跑生成器 5 段检查 ⇒ 两者同时通过。
5. 新增 `skills/rdd-doctor/scripts/checks/improvement_generator_input_check.py`
   （category `improvement-generator-input`）：扫 `.rddf/improvements/*.md`，
   按生成器 5 段的候选标题统计缺失率，输出计数 + 名单 + 首个缺失段样例；严重度 advisory。
6. `add-improve` 在**活动提案池**（`improvement-suggestions.md`）内的稿上，给出「生成器输入段缺失」提醒。

## Capabilities

- **MUST**：生成器在输入段缺失时**非零退出并点名缺失段**，不产出空段。
- **MUST**：存在「过新建门禁 ⇒ 生成器 5 段输入齐全」的**跨契约机器断言**。
- **MUST**：`from_roadmap.py` / `from_issue.py` 模板产出必然同时满足两契约（单测覆盖）。
- **MUST**：存在 advisory 巡检面 `improvement-generator-input`，输出**可数**清单。
- **MUST NOT**：批量改写存量 326 份 improvement。
- **MUST NOT**：放宽 `**主题**:` 匹配语义来「让存量变绿」。
- **MUST NOT**：把新增巡检面接入 fail-on-CRITICAL 门。
- **MUST**：巡检面不得自证（合成夹具上必须红、真实仓上必须给出可数清单）。
- **SHOULD**：巡检面按段给出缺失率，而非只给总数。

## Impact

- **触及**：`skills/rdd-builder/scripts/generate_full_proposal.py`、
  `skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh`（契约对齐）、
  `skills/add-improve/scripts/from_roadmap.py` / `from_issue.py`（模板，保证不回归）、
  `skills/rdd-doctor/scripts/checks/improvement_generator_input_check.py`（新增）、
  `skills/rdd-doctor/scripts/doctor_main.py`（注册 category）、
  `tests/integration/`（跨契约 + 模板 + 巡检面三组用例）。
- **风险**：中 —— 生成器的失败语义变更会影响 P0 流程（缺段从「产出空段」变为「报错」）。
  须确认新建稿模板保证 5 段齐全，使正常路径不受影响（由第 4 条单测兜底）。
- **关联**：`objective-v4-state-surface-consistency`；ADR-0025（D2 mapping）、
  ADR-0065（P0 生成器从 improvement 5 段生成完整 proposal）；
  `.rddf/improvements/fix-session-lesson-mining-export-schema-drift.md`（同批「假绿」族）。

## Acceptance

- [ ] **AC-1** `generate_full_proposal.py` 在 5 段输入任一缺失时**非零退出**，错误文案**点名缺失段名**与「可接受来源标题」；且**不**产出 proposal.md 内容
- [ ] **AC-2** 一个**同时满足**契约 A 与契约 B 的 improvement ⇒ 生成器正常退出且 5 段输出**均非空**
- [ ] **AC-3** 跨契约单测存在且通过：合成「过 brainstorm HARD-GATE 但缺 `## 关键场景`」的稿 ⇒ 跨契约检查**失败**（暴露门禁缺口）；合成两契约都过的稿 ⇒ **通过**
- [ ] **AC-4** `from_roadmap.py` 与 `from_issue.py` 的模板产出**必然**同时满足两契约（单测：跑模板生成 → 跑门禁 → 跑生成器 5 段检查 ⇒ 全通过）
- [ ] **AC-5** `rddf doctor --category improvement-generator-input` 存在，输出**分段**缺失率（哪一段、缺多少）+ 名单；本机基线为 `scenarios` 缺 145 份、`why` 缺 12、`scope` 缺 15、`constraints` 缺 29、`acceptance` 缺 13、5 段全缺 11（数值随语料变化，报告须注明确认时点）
- [ ] **AC-6** 该巡检面在**合成夹具**上**必须报出**漏段（不自证），且严重度为 advisory（不阻断 CI）
- [ ] **AC-7** `.rddf/improvements/` 下**不新增**任何批量改写（`git diff --stat .rddf/improvements/` 在本 change 内只含本提案自身与既有 3 份提案的改动）
- [ ] **AC-8** `**主题**:` 行的匹配语义**未被放宽**（`pre_create_brainstorm_check.sh` 的 `theme_matches` 行为不变，除契约对齐所必需的章节清单增补外）
- [ ] **AC-9** `add-improve` 对活动提案池内、缺生成器输入段的稿给出**可见提醒**（文案点名缺失段）
