---
优先级: P1
priority: P1
来源: "2026-12-27 改进稿普查实测：新建 brainstorm HARD-GATE 与 P0 proposal 生成器（ADR-0065）要求两套不同章节契约，无跨契约机器断言；409 份存量 improvement 中 145 份（35.5%）缺生成器唯一输入源「关键场景」，生成器缺段时静默返回空串 ⇒ 可产出全空 proposal"
阶段: phase-4
分类: 质量门
类型: bugfix
状态: "已批准（2026-12-27 · planner 审查通过 + 修订（metis 1 轮 22 条逐条应答：21 采纳 + 数字口径更正 1）· metis 真审查 1 轮）"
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

**delta**: modified generator-scope-extraction
**语义要求**: generate-proposal-empty-section-fallback | A missing top-level generator input section (架构依据 / 范围 / 关键场景 / 技术约束 / 验收标准) SHALL make generate_full_proposal refuse with a non-zero exit naming the missing section and its accepted titles, while a missing In Scope / Out Scope sub-block inside a present 范围 section MUST still render as `- (no items specified)` (never `- (TBD)`) and a scope section that is present but yields no parseable items MUST still be preserved verbatim with a stderr diagnostic | missing top-level generator input is refused | an improvements file lacks one of the five top-level generator input sections (for example `## 关键场景`) | generate_full_proposal refuses with non-zero exit, names the missing section and accepted titles, and writes no proposal.md content; a present 范围 with a missing `### Out Scope` block still renders `- (no items specified)`

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-27）

metis 1 轮产出 22 条建议（另有隐藏意图/歧义/边界观察并入其下），**逐条核实后应答**：

| # | metis finding | 核实 | 处置 |
|---|---|---|---|
| 1 | P0 缺 `**delta**` 头行：本 change 改了 `generator-scope-extraction` spec 固化的行为（空段回退 / 候选序优先） | 属实（`openspec/specs/generator-scope-extraction/spec.md:41,123`） | **采纳**：加 `**delta**: modified generator-scope-extraction` + `**语义要求**`（MODIFIED `generate-proposal-empty-section-fallback`：顶层 5 段输入缺失 ⇒ 拒绝生成；`范围` 内缺 In/Out 子块仍渲染 `- (no items specified)`） |
| 2 | P0「选项 i / ii 二选一」与 AC-3 互斥（选 ii 时「过门禁缺关键场景」不会失败） | 属实 | **采纳**：**锁定选项 i**（gate 增补 `关键场景`/`Scenarios`）；ii 移 Out Scope；AC 重写为「缺关键场景 ⇒ gate 退出 1」「过 gate ⇒ 生成器 5 段非空」两条 |
| 3 | P0 无单一真源：5 段候选 = 生成器 5 处字面量 + gate bash 数组，只加单测会成第 3/4 份副本 | 属实（`generate_full_proposal.py:553-567`、`pre_create_brainstorm_check.sh:105`） | **采纳**：新增 `_lib/improvement_section_contract.py` 作为 5 段候选标题单一真源；gate（通过 python 读常量）/doctor/单测共用；加三向一致断言 AC |
| 4 | P0 既有测试/fixture 被打破面未列（40 处 `generate_full_proposal(` 调用 = 23+3+14；3 个 bats 夹具；`test_generate_full_proposal.py:132-138` 断言空输入返回骨架）；快照 schema 无 AC | 属实（复算 23/3/14；3 个单测文件 `关键场景` 出现 0 次） | **采纳**：Impact 逐条列；新增 AC「测试面迁移」；快照 schema 记「拒绝集」`expected: refused` 并允许刷新 |
| 5 | P0 P0 失败路径留半成品：`phase0_approval.sh:307` 先 `mkdir -p` 后生成，`:393-400` 失败只删 tmp 并 exit 1 ⇒ 留空 `openspec/changes/<name>/` | 属实（已读代码） | **采纳**：In Scope + AC（端到端断言失败后目录不存在） |
| 6 | P0 AC-5 把活数据（145/12/15/29/13/11）写进判据，与 review §8.3「基线非 AC」口径冲突 | 属实 | **采纳**：AC 只断结构（分段计数 + 名单 + 确认时点 + `scenarios` 缺失 > 0）；绝对数移「立项期基线（非 AC）」段 |
| 7 | P0 数字口径打架：实测 409 份；metis 数 `^## 关键场景` 前缀 265 ⇒ 缺 144；稿件写 82/326 vs review 83/326 | **部分属实**：409、83/326 属实；但「缺 144」不成立 —— 265 含 1 份 `## 关键场景（Key Scenarios）`（`deps-driven-execution-mode.md:329`），生成器候选是精确标题 `^## 关键场景\s*$` ⇒ 精确命中 264、缺 **145** | **采纳（更正 metis 一点）**：全文统一到 **409 份 / 缺 145 / 83 pass · 326 fail**（确认时点 2026-12-27） |
| 8 | P1 风险 2 定性有误（`generate-proposal-section-precedence` 是已采纳 spec 强制候选序，不是无契约），且稿中未处置该风险 | 属实（`spec.md:123-133`） | **采纳**：改写定性为「有契约但契约可疑」；移入 Out Scope 并登记 `另案（backlog：generator-scope-precedence-contract）` |
| 9 | P1 新 doctor category 三处同步面未进 Impact（`rdd-doctor/SKILL.md` usage+概览表、`test_rdd_doctor.bats`、`test_doctor_layout.bats`、`test_rdd_doctor_skills_md_sync.bats`） | 属实（`SKILL.md:26` 为列举式 usage） | **采纳**：Impact + AC 点名四处 |
| 10 | P1 advisory 有两种落法（WARNING+`_GATES["advisory"]` vs 不注册）；只有前者 CI 可见 | 属实（`doctor_main.py:90`） | **采纳**：锁死 `Severity.WARNING` + `_GATES["advisory"]`（`blocking=False`）；AC 断言 `structural` 不含它 |
| 11 | P1「缺段」判据未定义（标题缺失 vs 正文空白；`范围` 解析 0 条目） | 属实（`_extract_section:119-127` 同返 `""`） | **采纳**：两种病因分开报；`范围` 0 条目维持既有逐字保留 + stderr（排除在该判据外） |
| 12 | P1 API/退出码契约未定（新失败路径应 exit 1；2=env/file、3=delta opt-in 已占） | 属实（`generate_full_proposal.py:890-904`） | **采纳**：`MissingGeneratorInputError(ValueError)` + `__main__` 转 exit 1；AC 断言消息含段名 + 候选标题 + 不写盘 |
| 13 | P1 acceptance 候选抢占：模板产 `## 验收标准`（占位）+ `## Acceptance`（3 checkbox）；候选序 `验收标准` 先 ⇒ 取到占位符，AC-2/AC-4「非空」全绿 | 属实（`from_roadmap.py:114/134`、`generate_full_proposal.py:567`；语料 `验收标准` 282 / `Acceptance` 139） | **采纳**：AC-2/AC-4 升级为「生成物 `## Acceptance` 含 ≥3 个 `- [ ]`」；模板双契约单测同断言 |
| 14 | P1 AC-9/动作 6 不可机判（落点/文案未定；「活动提案池」未定义） | 属实 | **采纳**：落点 = `add-improve` 提示（文案含缺失段名）、可 grep 断言；「活动提案池」= `improvement-suggestions.md` **状态列 `待审`**；MUST NOT 写文件 |
| 15 | P1 strict 判据读 `_extract_section` 还是 `_extract_section_raw`（`:571-579` 以 raw 覆盖 acceptance） | 属实 | **采纳**：判据 = 组装时实际采用的值；acceptance 以 `_extract_section_raw(...).strip()` 为准 |
| 16 | P1 AC-8 自相矛盾（`theme_matches` 与 Check 1 不是同一处；Why/What Changes 在 `:105` 与 `:112` 重复检查） | 属实 | **采纳**：AC-8 改写为「`theme_matches`(:81-91) 函数体不变；章节清单增补在 Check 1(:105)；重复检查保持原样并注明双计」 |
| 17 | P1 文档同步面未进 Impact：`add-improve/SKILL.md:96,102,117,124`、brainstorm `SKILL.md:33`、check 注释头 `:10-16` | 属实 | **采纳**：Impact 点名 + AC |
| 18 | P1 doctor 输出粒度：每份 improvement 一条 Finding（snippet 列缺段），摘要给分段计数；无 `.rddf/improvements` ⇒ 0 finding | 属实 | **采纳**：AC + 实现约束 |
| 19 | P2 AC-7 无 base ref/未点名；未允许快照刷新 | 属实 | **采纳**：AC-7 改为「不产生既有 `.rddf/improvements/*.md` 的 M/D 行（本提案 + 同批 3 份除外），允许 `tests/fixtures/proposals_corpus_snapshot.json` 刷新」 |
| 20 | P2 Check 1/2 重复（`:105` 与 `:112`）与「缺核心章节 2151 次」双计 | 属实 | **采纳**：文档注明双计；行为不变 |
| 21 | P2 Out Scope 缺存量补救路径（严格化后 P0 对存量报错） | 属实 | **采纳**：Out Scope 补「被选中的存量稿由 AC-1 报错文案指引作者手补，不自动补」 |
| 22 | P2 `:68` 的「`openspec validate` 对空场景不报错」未复核 | 复跑：无 spec delta 且 `skip_specs: true` 的最小 change（proposal 无 关键场景）`openspec validate` **rc=0**；但 Requirement 缺 Scenario 会被拒（`must include at least one scenario`） | **采纳（改写）**：原句改为「`openspec validate` 不校验 proposal 的 `关键场景` 段；spec delta 的 Scenario 另由 `**语义要求**` 载体提供 ⇒ 缺 关键场景 仍假绿」 |
| 隐藏意图 | 「判据不得自证」「CI 必须能看见落差」「存量被选中时怎么办」 | —— | **采纳**：单一真源常量化 + advisory 接入 CI 可见 + 合成夹具不自证 + Out Scope 存量补救路径 |

## 架构依据

本仓有**两套**对 improvement 章节的要求，分属不同机制、不同年代，**彼此之间没有任何机器断言**：

| 契约 | 载体 | 要求 | 引入 |
|---|---|---|---|
| **A：新建门禁** | `skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh` | YAML frontmatter + 7 个核心章节（`架构依据` / `范围` / `Why` / `What Changes` / `Acceptance` / `Capabilities` / `Impact`）+ 正文 `**主题**:` 行 + `## Acceptance` ≥3 个 `- [ ]` + 主题值匹配 roadmap 主题（**双向子串**） | 2026-08-28（`f3355881`） |
| **B：P0 生成器输入** | `skills/rdd-builder/scripts/generate_full_proposal.py`（ADR-0065 D2 mapping） | 5 段：`why` ← `Why`∪`架构依据`；`scope` ← `范围`∪`What Changes`∪`Scope`；`scenarios` ← `关键场景`∪`Scenarios`；`constraints` ← `技术约束`∪`Capabilities`∪`Constraints`；`acceptance` ← `验收`∪`验收标准`∪`Acceptance`∪`Acceptance Criteria` | ADR-0025 / ADR-0065 |

`skills/add-improve/scripts/from_roadmap.py` 的模板**同时**产出 10 个章节 ⇒ **新建**稿同时满足两契约。
但「同时满足」没有任何机器保证 —— 模板改一半、门禁改一半，都会静默失衡。
另外：模板同时产出 `## 验收标准`（占位）与 `## Acceptance`（3 个 checkbox），而生成器的 `acceptance` 候选序
把 `验收标准` 排在 `Acceptance` 之前 ⇒ **按官方模板新建的稿，生成物 `## Acceptance` 段会取到占位符**
（「非空」判据抓不到这个退化）。

### 存量语料与两契约的落差（2026-12-27 确认时点，409 份）

**契约 A（新建门禁）**：校验器逐份实跑 ⇒ **326 份判失败 / 83 份通过**。失败原因（校验器自报）：

| 原因 | 份数 |
|---|---|
| 缺 `**主题**:` 行 | 233 |
| 主题值不匹配（其中 233 条为空值同因；另约 60 条写成描述句，如 `不适用`、`阶段步骤化执行 —— <副题>`） | 79 |
| 缺核心章节（校验器逐章节报，合计 2 151 次 ⇒ 约 307 份至少缺一个；含 `Why`/`What Changes` 在 Check 1 与 Check 2 的重复计数） | ≈307 |
| `## Acceptance` checkbox < 3 | 3 |
| frontmatter 畸形（无闭合 `---`） | 4 |

章节存在率：`## 架构依据` 366 / `## 范围` 366 / `## Why` **145** / `## What Changes` 141 /
`## Acceptance` **139** / `## Capabilities` 177 / `## Impact` 180（总数 409）。

**契约 B（生成器输入）** —— 缺失率（这才是**有功能后果**的一面）：

| 生成器段 | 候选标题 | 缺失份数 | 缺失率 |
|---|---|---|---|
| `why` | `Why` ∪ `架构依据` | 12 | 2.9% |
| `scope` | `范围` ∪ `What Changes` ∪ `Scope` | 15 | 3.7% |
| **`scenarios`** | **`关键场景` ∪ `Scenarios`** | **145** | **35.5%** |
| `constraints` | `技术约束` ∪ `Capabilities` ∪ `Constraints` | 29 | 7.1% |
| `acceptance` | `验收` ∪ `验收标准` ∪ `Acceptance` ∪ `Acceptance Criteria` | 13 | 3.2% |
| **5 段全缺** | —— | **11** | 2.7% |

> **立项期基线（非 AC，口径提醒）**：以上绝对数来自 2026-12-27 确认时点的本机语料（409 份），
> 会随语料增长而漂移，**不作为 AC 判据**（AC 只断结构）。

### 真实风险 1：缺段 ⇒ 静默产出残缺 proposal

`generate_full_proposal.py` 的 `_extract_section`（`:98-101`）文档写明
「Extract content under '## \<title\>' up to next '## '. **Returns '' if missing.**」
⇒ **段缺失时不报错、不告警，直接产出空段**。

⇒ 对那 **145 份缺 `## 关键场景`** 的 improvement 跑 P0 生成器，会得到**关键场景段为空**的
proposal.md，且**一切正常退出**；对 **11 份 5 段全缺**的，会得到一份全空的 proposal。
`openspec validate` 不校验 proposal 的 `关键场景` 段（无 spec delta 且 `skip_specs: true` 的最小
change 实测 rc=0；Requirement 缺 Scenario 才被拒）⇒ **假绿**。

而 `scenarios` 段的候选标题只有 `关键场景` / `Scenarios` —— 契约 A 的 7 个核心章节里
**没有**它 ⇒ **过得了新建门禁的稿，仍可能缺生成器的 `scenarios` 输入**。
这正是「两契约之间无跨契约断言」的具体后果。

### 真实风险 2：两契约的章节名**语义重叠**，靠候选序任取其一

契约 A 与契约 B 都含「范围」语义的章节：`from_roadmap.py` / `from_issue.py` 的模板**同时**产出
`## 范围` 与 `## What Changes`，而生成器的 `scope` 候选标题是 `["范围", "What Changes", "Scope"]`
⇒ 命中 2 个 ⇒ 触发 `warn_ambiguous=True` 路径，按**候选序**取 `范围`。

2026-12-27 实测：对全 corpus（409 份）跑生成器，**113 份（27.6%）触发**
「proposal: 范围节候选歧义（`['范围', 'What Changes']`）⇒ 取候选序靠前者（范围）」告警。

⇒ 也就是说：**连「按官方模板新建」的稿，也在生成时走一条有歧义的解析路径**。
该行为**并非无契约** —— `openspec/specs/generator-scope-extraction/spec.md:123-133` 的
`generate-proposal-section-precedence` 正是强制「候选序优先 + stderr 诊断」的已采纳条款；
问题在于该契约本身可疑。**本 change 不改它**（见 Out Scope 的 backlog 登记：`generator-scope-precedence-contract`）。

### 为什么至今无人发现

- 校验器是 **pre-create only**（只在新建时跑），存量从不被检查 ⇒ 326/409 长期不被看见；
- CI 里 `tests/integration/test_brainstorm_hardgate.bats` 只跑**合成夹具**
  （`write_complete` 造的 10 段样例），**从不跑真实 corpus** ⇒ 门禁与语料的落差对 CI 不可见；
- 「语料有多少不满足新建门禁」这件事，本次是**人工跑 409 次校验器**才得到的
  —— 这本身就是「只能靠人肉复盘才发现」的实例。

## 范围

- **In Scope**:
  - **单一真源**：新增 `_lib/improvement_section_contract.py`（5 段候选标题常量 + 必需章节映射）；
    `pre_create_brainstorm_check.sh`（通过 python 读常量，**删除另写的 bash 数组**）、
    doctor 巡检面、生成器与单测**都引用同一份**。原 Check 1 的 7 章节清单改由该常量派生
    （**增补 `关键场景`**；`Why`/`What Changes` 在 Check 1/2 的重复检查保持原样并注明双计）。
  - **生成器缺段不得静默**：`generate_full_proposal.py` 在 5 段输入任一缺失时抛
    `MissingGeneratorInputError(ValueError)`，CLI `__main__` 转 **exit 1**；错误文案点名缺失段
    与「可接受来源标题」；**不**写 proposal.md。**判据**：标题缺失 与 标题存在但正文空白 **两种病因分开报**；
    `## 范围` 存在但解析不出条目（现状逐字保留 + stderr）**排除**在该判据之外；
    acceptance 以 `_extract_section_raw(...).strip()`（组装实际采用值）为准。
  - **契约对齐（锁定选项 i）**：brainstorm HARD-GATE 的必需章节集增补 `关键场景`（候选 `关键场景` / `Scenarios`）；
    「过 gate ⇒ 生成器 5 段输入齐全」变成两处机器断言：① 缺 `关键场景` 的稿 ⇒ gate 退出 1；
    ② 过 gate 的稿（含模板产物）⇒ 生成器 5 段非空。
  - **模板双契约保证**：`from_roadmap.py` / `from_issue.py` 的模板产出**必然**同时满足两契约；
    单测额外断言生成物 `## Acceptance` 含 ≥3 个 `- [ ]`（防 `验收标准` 占位抢占）。
  - **P0 失败路径不留半成品**：`phase0_approval.sh` 在生成失败时不得留下空的
    `openspec/changes/<name>/` 目录（`mkdir` 延后或失败回滚）。
  - **巡检面**：新增 `rddf doctor --category improvement-generator-input`（`Severity.WARNING` +
    注册进 `_GATES["advisory"]`，`blocking=False`）；每份缺段 improvement **一条** Finding
    （snippet 列缺段），摘要输出**分段计数 + 名单 + 确认时点**；无 `.rddf/improvements/` ⇒ 0 finding。
  - **对活动提案池的前置提醒**：`add-improve` 对 `.rddf/improvement-suggestions.md` **状态列 `待审`**
    的稿，若缺生成器输入段则给出可见提醒（文案点名缺失段）；**只提示、不写文件**。
  - 存量语料**不批量改写**（见 Out Scope），但**缺口在巡检面上可见**。
- **Out Scope**:
  - **不批量改写存量**（大 diff、违反「历史记述不回改」、且多数已归档无实施价值）。
  - **不做选项 ii**（生成器为 `scenarios` 增补 `Capabilities`/`Impact` 等等价来源）—— 已锁定选项 i。
  - 不改 `generate-proposal-section-precedence` 的既有行为（`spec.md:123-133` 候选序优先）；
    契约本身可疑一事登记 `另案（backlog：generator-scope-precedence-contract）`。
  - 不改 `opencode` 会话库、不改 skill 的检测器语义（归另两份提案）。
  - 不把 `**主题**:` 行的匹配语义放宽（前缀/子串）—— 233 份**根本没有**该行，
    放宽只覆盖约 24 份「带副题」写法，且会让「从未通过过门禁的存量」突然变绿 ⇒ 判据被稀释。
  - 不要求存量补 `## Why` / `## Acceptance` 等**非生成器输入**的章节（它们对生成器有 fallback）。
  - 不改 `rddf doctor` 的门禁分级（新增巡检面仅 advisory）。
  - **存量补救路径**：严格化后被选中的存量稿由 AC-1 的报错文案指引作者手补 `## 关键场景`，
    本 change **不自动补**。

## 关键场景

- GIVEN 一个缺 `## 关键场景` 的 improvement
  WHEN 执行 `generate_full_proposal.py`
  THEN **exit 1** 并点名「缺少生成器输入段 `scenarios`（可接受标题：`关键场景` / `Scenarios`）」，
  **不**产出空段的 proposal
- GIVEN 一个 `## 关键场景` 标题存在但正文空白的 improvement
  WHEN 执行 `generate_full_proposal.py`
  THEN exit 1 且文案为「段 `scenarios` 存在但为空」（与「标题缺失」可区分）
- GIVEN 一份同时满足契约 A 与契约 B 的 improvement
  WHEN 执行 `generate_full_proposal.py`
  THEN 正常产出，5 段均非空，且 `## Acceptance` 段含 ≥3 个 `- [ ]`
- GIVEN 一个**过得了 brainstorm HARD-GATE** 的稿
  WHEN 跑跨契约断言
  THEN 生成器 5 段输入齐全（门禁已含 `关键场景`）；反例「缺 `## 关键场景`」⇒ gate 退出 1
- GIVEN `from_roadmap.py` / `from_issue.py` 生成的模板稿
  WHEN 跑门禁 + 生成器 5 段检查
  THEN **两者同时通过**，且生成物 `## Acceptance` 含 ≥3 个 `- [ ]`
- GIVEN 本仓真实 corpus（409 份）
  WHEN 跑 `rddf doctor --category improvement-generator-input`
  THEN 输出**可数**的分段缺失计数 + 名单 + 确认时点（当前基线：`scenarios` 缺 145 份、5 段全缺 11 份），
  严重度为 advisory（**不** fail CI）
- GIVEN 一个缺生成器输入段的稿在 `improvement-suggestions.md` 状态列为 `待审`
  WHEN 走 `add-improve` 流程
  THEN 输出点名缺失段的提醒，**且不写任何文件**

## 技术约束

- MUST 生成器在 5 段输入任一缺失时抛 `MissingGeneratorInputError(ValueError)`、CLI exit **1**，
  错误文案含缺失段名 + 可接受来源标题，且**不**产出 proposal.md 内容。
- MUST 「标题缺失」与「标题存在但正文空白」两种情况报不同文案；`范围` 0 条目走既有逐字保留 + stderr。
- MUST 5 段候选标题存在**单一真源**（`_lib/improvement_section_contract.py`）；gate / doctor / 生成器 / 单测
  引用同一常量，且有机器断言防漂移。
- MUST 存在**跨契约两条断言**（缺关键场景 ⇒ gate exit 1；过 gate ⇒ 生成器 5 段非空）。
- MUST `from_roadmap.py` / `from_issue.py` 模板产出**必然**同时满足两契约（单测覆盖），
  且生成物 `## Acceptance` 含 ≥3 个 `- [ ]`。
- MUST 新增 doctor 巡检面 `improvement-generator-input`：`Severity.WARNING` + 注册 `_GATES["advisory"]`；
  每份 improvement 一条 Finding；无 `.rddf/improvements/` ⇒ 0 finding。
- MUST 巡检面**不自证**：在合成夹具上必须报出漏段；在真实仓上给出可数清单与确认时点。
- MUST P0 生成失败后不留下空 `openspec/changes/<name>/` 目录。
- MUST `add-improve` 只提示不写文件（对 `待审` 池内缺段稿）。
- MUST NOT 批量改写存量 improvement；MUST NOT 放宽 `**主题**:` 匹配语义。
- MUST NOT 把新增巡检面接入 `structural` 等 fail-on-CRITICAL 门。
- MUST NOT 改动 `generate-proposal-section-precedence` 既有候选序行为（另案（backlog：generator-scope-precedence-contract））。
- SHOULD 巡检面摘要按段给出缺失计数，而非只给总数。

## 验收标准

见 `## Acceptance`（可勾选验收判据，14 条）。

## Why

用户最初以为这只是一条「写法不统一」的排版问题。实测后发现它是**静默残缺产出**：
145 份（35.5%）的存量 improvement 缺 P0 生成器唯一的「关键场景」输入源，
生成器对缺失段返回空串且**一切正常退出** ⇒ 可产出关键场景为空的 proposal，
而 `openspec validate` 不校验 proposal 的该段（实测无 spec delta 且 `skip_specs: true` 的最小
change 返回 valid）⇒ **假绿**。

更关键的是：**过得了新建门禁的稿，仍可能缺生成器输入**（门禁的 7 个核心章节里没有 `关键场景`），
两套契约之间没有任何机器断言。这与本仓已记录的「判据不得自我满足」「假绿」是同一类问题：
CI 只跑合成夹具，真实 corpus 的落差对 CI 永远不可见。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| A（推荐）单一真源 + 生成器缺段显式失败 + 契约对齐（选项 i）+ 模板双契约保证 + advisory 巡检面 | 5 处改动：候选标题常量化、生成器失败语义、门禁增补 `关键场景`、模板单测、新 doctor 巡检面（可见但不 fail CI） | 推荐：把「假绿」堵在生成器入口，存量不批量改写而**变可见**，改动面可控 |
| B 批量改写 326 份存量 | 把存量补齐到新建门禁格式 | 拒绝：大 diff（326 份）、违反「历史记述不回改」、且多数存量已归档，补写后无人复核、价值极低 |
| C 放宽 `**主题**:` 匹配语义（前缀匹配） | 让 24 份「带副题」写法通过门禁 | 拒绝：只覆盖 326 份里的约 24 份（233 份**根本没有**该行）；且会让从未通过过门禁的存量突然变绿 ⇒ 判据被稀释 |
| D（= 选项 ii）生成器为 `scenarios` 加等价 fallback 来源 | 不增补门禁章节，改生成器候选 | 拒绝：与「跨契约断言」目标相反（断言在 ii 下不成立），且稀释生成器语义；已锁选项 i |

**推荐 A。**

### 具体动作

1. 新增 `_lib/improvement_section_contract.py`：`GENERATOR_INPUT_CANDIDATES`（5 段 → 候选标题列表）
   + 派生必需章节集；`generate_full_proposal.py` / `pre_create_brainstorm_check.sh` / doctor 检查 /
   单测全部引用它（gate 通过 python 读常量，删掉 bash 数组）。
2. `generate_full_proposal.py`：`_extract_section` 缺失结果不再直接返回 `''` —— 收集 5 段缺失清单
   （分「标题缺失」/「标题存在但空白」两种文案，含可接受标题）；非空则抛
   `MissingGeneratorInputError(ValueError)`，`__main__` 转 **exit 1**；acceptance 判据以
   `_extract_section_raw(...).strip()` 为准。
3. 契约对齐（**选项 i**）：gate 必需章节集增补 `关键场景`/`Scenarios`（由单一真源派生）；
   `Why`/`What Changes` 的 Check 1/2 重复检查保持原样并注明双计。
4. 跨契约单测（两条）：缺 `## 关键场景` 的夹具 ⇒ gate 退出 1；过 gate 的夹具（含模板产物）⇒
   生成器 5 段非空 + `## Acceptance` ≥3 checkbox。
5. 模板双契约单测：直接调用 `from_roadmap.py` / `from_issue.py` 生成模板稿 ⇒ 跑门禁 + 跑生成器
   5 段检查 ⇒ 两者同时通过（含 `## Acceptance` ≥3 checkbox 断言）。
6. `phase0_approval.sh`：生成失败时回滚/不留下空 `openspec/changes/<name>/` 目录；端到端用例断言。
7. 新增 `skills/rdd-doctor/scripts/checks/improvement_generator_input_check.py`
   （category `improvement-generator-input`）：扫 `.rddf/improvements/*.md`，按单一真源候选标题
   统计缺失；每份缺段稿**一条** Finding（snippet 列缺段）；摘要 = 分段计数 + 名单 + 确认时点；
   `Severity.WARNING` 并注册 `_GATES["advisory"]`；无目录 ⇒ 0 finding。
8. `add-improve`：对 `improvement-suggestions.md` 状态列 `待审` 的稿给缺段提醒（点名缺失段），
   只提示不写文件；文案可 grep 断言。
9. 测试与文档迁移面：既有 3 个生成器单测（40 处调用）与 3 个 bats 夹具、`test_phase0_partial_artifact.py`；
   `proposals_corpus_snapshot.json` 增「拒绝集」字段并刷新；`add-improve/SKILL.md`、brainstorm `SKILL.md`、
   `pre_create_brainstorm_check.sh` 注释头、`rdd-doctor/SKILL.md` usage/概览表、4 个 doctor bats。

## Capabilities

- **MUST**：生成器在输入段缺失时 exit 1 并点名缺失段（分「标题缺失/正文空白」），不产出空段。
- **MUST**：5 段候选标题为单一真源，gate/doctor/生成器/单测引用同一常量。
- **MUST**：存在「过新建门禁 ⇒ 生成器 5 段输入齐全」的**跨契约机器断言**（两条，选项 i）。
- **MUST**：`from_roadmap.py` / `from_issue.py` 模板产出必然同时满足两契约（单测覆盖）。
- **MUST**：存在 advisory 巡检面 `improvement-generator-input`，输出**可数**清单（分段计数+名单+确认时点）。
- **MUST**：P0 生成失败后不留下空 `openspec/changes/<name>/` 目录。
- **MUST**：`add-improve` 只提示不写文件。
- **MUST NOT**：批量改写存量 improvement。
- **MUST NOT**：放宽 `**主题**:` 匹配语义来「让存量变绿」。
- **MUST NOT**：把新增巡检面接入 `structural` 等 fail-on-CRITICAL 门。
- **MUST NOT**：改动 `generate-proposal-section-precedence` 既有行为。
- **MUST**：巡检面不得自证（合成夹具上必须红、真实仓上必须给出可数清单）。
- **SHOULD**：巡检面按段给出缺失计数，而非只给总数。

## Impact

- **触及**：
  - `skills/rdd-builder/scripts/generate_full_proposal.py`（失败语义 + acceptance raw 判据 + 引用单一真源）
  - 新增 `_lib/improvement_section_contract.py`（单一真源）
  - `skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh`（Check 1 改读单一真源 + 增补 `关键场景`；注释头）
  - `skills/rdd-workflow-brainstorm/SKILL.md:33`（「固定 5 段」口径同步）
  - `skills/add-improve/scripts/from_roadmap.py` / `from_issue.py`（模板，保证不回归）+ `skills/add-improve/SKILL.md:96,102,117,124`（7 段/章节清单口径）
  - 新增 `skills/rdd-doctor/scripts/checks/improvement_generator_input_check.py`；`skills/rdd-doctor/scripts/doctor_main.py`（注册 category + `_GATES["advisory"]`）；`skills/rdd-doctor/SKILL.md`（usage 行 + 概览表）
  - 测试面：`tests/unit/test_generate_full_proposal.py`（23 处调用）、`test_generate_full_proposal_scope_table.py`（3 处）、`test_generate_full_proposal_why_length.py`（14 处）、`test_generate_full_proposal_corpus.py`（快照「拒绝集」）、`tests/integration/test_brainstorm_hardgate.bats`（`write_complete` 夹具）、`tests/integration/test_phase0_partial_artifact.py`、`tests/integration/test_rdd_doctor.bats`、`tests/integration/test_doctor_layout.bats`、`tests/integration/test_rdd_doctor_skills_md_sync.bats`
  - `tests/fixtures/proposals_corpus_snapshot.json`（刷新 + schema 增「拒绝集」）
  - `skills/rdd-builder/scripts/phase0_approval.sh`（失败路径不留空目录）
- **风险**：中 —— 生成器的失败语义变更会影响 P0 流程（缺段从「产出空段」变为「报错」）。
  须确认新建稿模板保证 5 段齐全，使正常路径不受影响（由第 5 条单测兜底）。
  严格化后约 145 份存量稿被选中时会报错 —— 按 Out Scope 的补救路径（作者按报错文案手补）。
- **关联**：`objective-v4-state-surface-consistency`；ADR-0025（D2 mapping）、
  ADR-0065（P0 生成器从 improvement 5 段生成完整 proposal）；
  `.rddf/improvements/fix-session-lesson-mining-export-schema-drift.md`（同批「假绿」族）；
  `.rddf/reviews/add-workflow-process-lesson-mining-verify.md`（立项期基线证据）。

## Acceptance

- [ ] **AC-1** `generate_full_proposal.py` 在 5 段输入任一缺失时抛 `MissingGeneratorInputError`（`ValueError` 子类）、CLI `__main__` **exit 1**（不占 2/3），错误文案**点名缺失段名**与「可接受来源标题」；**不**产出 proposal.md 内容；「标题缺失」与「标题存在但正文空白」文案可区分；`## 范围` 0 条目维持既有逐字保留 + stderr（不触发该失败）
- [ ] **AC-2** 一个**同时满足**契约 A 与契约 B 的 improvement ⇒ 生成器正常退出且 5 段输出**均非空**，生成物 `## Acceptance` 段含 **≥3 个 `- [ ]`**（防 `验收标准` 占位抢占）
- [ ] **AC-3** 5 段候选标题存在**单一真源**（`_lib/improvement_section_contract.py::GENERATOR_INPUT_CANDIDATES`）；`pre_create_brainstorm_check.sh` 通过 python 读该常量（无另写 bash 数组）；doctor 检查与单测引用同一常量；有机器断言防漂移
- [ ] **AC-4** 跨契约两条断言通过：① 缺 `## 关键场景` 的夹具 ⇒ `pre_create_brainstorm_check.sh` 退出 1；② 所有过 gate 的夹具（含模板产物）⇒ 生成器 5 段非空 + `## Acceptance` ≥3 checkbox
- [ ] **AC-5** `from_roadmap.py` 与 `from_issue.py` 的模板产出**必然**同时满足两契约（单测：跑模板生成 → 跑门禁 → 跑生成器 5 段检查 ⇒ 全通过，且含 `## Acceptance` ≥3 checkbox 断言）
- [ ] **AC-6** `rddf doctor --category improvement-generator-input` 存在：输出**分段**缺失计数 + 名单 + 确认时点（结构性断言；`scenarios` 缺失份数 > 0）；每份缺段 improvement **一条** Finding（snippet 列缺段）；无 `.rddf/improvements/` ⇒ 0 finding、不抛异常
- [ ] **AC-7** 该巡检面在**合成夹具**上**必须报出**漏段（不自证）；`Severity.WARNING` 且注册在 `_GATES["advisory"]`（`blocking=False`）；`doctor --category` 退出码 1、`doctor.sh --gate advisory` 仍绿；`structural` gate 不含该 category
- [ ] **AC-8** `**主题**:` 行的匹配语义**未被放宽**：`theme_matches`（`pre_create_brainstorm_check.sh:81-91`）函数体不变；章节清单增补发生在 Check 1（`:105`）；`Why`/`What Changes` 的 Check 1/2 重复检查保持原样（并注明双计）
- [ ] **AC-9** 文档同步：`add-improve/SKILL.md:96,102,117,124`、brainstorm `SKILL.md:33`、`pre_create_brainstorm_check.sh:10-16` 注释头、`rdd-doctor/SKILL.md`（usage 行 + 概览表）与「7 段/5 段/章节清单」口径一致；`test_rdd_doctor.bats` / `test_doctor_layout.bats` / `test_rdd_doctor_skills_md_sync.bats` 适配通过
- [ ] **AC-10** 测试面迁移：3 个生成器单测（40 处 `generate_full_proposal(` 调用 = 23+3+14）、3 个 bats 夹具、`test_phase0_partial_artifact.py` 全部适配；`test_generate_full_proposal.py:132-138` 的空输入断言改为「断言拒绝」；`proposals_corpus_snapshot.json` 增「拒绝集」字段（`expected: refused`）并同 PR 刷新
- [ ] **AC-11** P0 失败路径：`phase0_approval.sh` 在 proposal 生成失败后**不留下**空的 `openspec/changes/<name>/` 目录（端到端断言，不只 `is_file()`）
- [ ] **AC-12** `.rddf/improvements/` 下**不产生**既有稿件的 `M`/`D` 行（本提案自身与同批 3 份提案除外）；`tests/fixtures/proposals_corpus_snapshot.json` 的刷新属允许改动
- [ ] **AC-13** `add-improve` 对活动提案池内（`improvement-suggestions.md` 状态列 `待审`）缺生成器输入段的稿给出**可见提醒**（文案点名缺失段，可 grep 断言），且**不写任何文件**
- [ ] **AC-14** 本稿的 `**delta**: modified generator-scope-extraction` 与 `**语义要求**` 通过 `rddf doctor --category improvement-delta-carrier`（0 CRITICAL）
