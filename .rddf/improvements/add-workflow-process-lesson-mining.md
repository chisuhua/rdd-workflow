---
优先级: P1
priority: P1
来源: "2026-12-27 会话记录复盘实测：session-lesson-mining 的 7 个检测器全为文本/报错类，零流程信号检测器；本机 events.jsonl 精确配对得 33 悬空 stage / 8/15 stage_verify 无父，均非文本可挖；且 skill 终点无通向改进提案的路径"
阶段: phase-2
分类: 功能增强
类型: functional
状态: "已批准（2026-12-27 · planner 审查通过 + 修订（metis 1 轮全采纳：P0-5 / P1-13 及 6 条缺失判据，检测器由 5 个收敛为 4 个）· metis 真审查 1 轮）"
生成时间: 2026-12-27
主题: 编排能力完善
依赖: fix-session-lesson-mining-export-schema-drift（导出器修好才有会话内 skill/tool 调用序列）；fix-rddf-session-phase-lifecycle-consistency（事件面两面一致 + 判别力载体）
roadmap_ref:
  project_id: 编排能力完善
  phase: phase-2
---

# add-workflow-process-lesson-mining

**主题**: 编排能力完善
**副题**: 挖掘对象从「文本报错」扩到「工作流过程信号」，产物从「判据」扩到「改进提案候选」

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-27）

metis 提 18 条（与稿 1/稿 3 同批），针对本稿的 5 条**全部核实后逐条应答**：

| # | metis 发现 | 核实 | 处置 |
|---|---|---|---|
| P0-5 | 5 个检测器定义不闭合：`skill_precondition_miss` 的「canonical 前置条件」只存在于各 SKILL.md 的自然语言（`Invoke when BOTH`），**无机读规则表**；`handoff_churn` 的数据源写错（`handoff_dispatch` / `handoff_resume` / `handoff_save` 是 **tool** 不是 skill，本机实测 94 / 45 / 45 次）；`phase_retry` 的「时间窗」无窗口值与触发阈值；`stage_dangling` 计数口径（distinct session_id 还是事件数）不明 | **全部属实**（会话库 `session_part` 实测 handoff_* 均为 tool 行） | **全部采纳**：① **砍掉 `skill_precondition_miss`**（无机读前置条件表 ⇒ 不可判），检测器收敛为 **4 个**；② `handoff_churn` 数据源改为 `session_part` 中 `type=='tool'` 且 `name IN ('handoff_resume','handoff_dispatch')` 的行，另可并读 `.rddf/state/handoff/` 目录；③ `phase_retry` 给 `--window-hours`（默认 24）与阈值（同 owner + 同 kind，窗内 started ≥ 2 次）；④ `stage_dangling` 计数口径固定为 **distinct `session_id` 且该 sid 无 `phase_completed`** |
| P1-13 | AC-4 的「全仓 grep 确认未直写 `.rddf/improvements/**`」是**假阳性**（SKILL.md 自身的禁止文案会被 grep 命中），且「不写」是缺席证据，grep 证不了 | **属实** | **采纳**：AC-4 改为「**源码断言** `scripts/*.py` 无 `improvements` 写路径」+「运行 P6 前后对比 `.rddf/improvements/` 目录清单**未新增文件**」（前后快照法） |
| 缺失判据 | 缺 `.rddf/state/events.jsonl` / `sessions.json` 缺失、空文件、末行截断、畸形行时的行为判据 | 属实 | **采纳**：新增 AC-5（缺/空/畸形 ⇒ 不崩溃 + 不误报 + 退出码与 stderr 文案固定） |
| 缺失判据 | 缺「脚本只读」约束的测试（不修改 `.rddf/state/`）与输出确定性/幂等 | 属实 | **采纳**：新增 AC-6（只读：运行前后 state 目录字节不变；幂等：同输入两次输出逐字节一致） |
| 缺失判据 | 缺「纯函数」的机判方式；「当前仓跑出绿」在 CI 无 `events.jsonl` 时定义缺失 | 属实 | **采纳**：AC-7 明确「判据 = 单一 Python 函数，签名固定 `(state_dir: Path) -> list[Finding]`」+ 单测**直接调用该函数**（不依赖 bats/CLI）；「当前仓绿」的定义写为「CI 无 state 时该判据按 skip 处理（带原因），不以『缺文件=绿』充数」（对齐本 skill 硬约束 #4） |
| 缺失判据 | 缺 SKILL.md `description` 是否随 P6 更新的声明（现描述「产物落点是可机判的测试（bats 用例）」与 P6 产物不符） | 属实（`skills/session-lesson-mining/SKILL.md:3-10`） | **采纳**：新增 AC-8（`description` 与 P6 产物一致；且 `Invoke when` 条件仍要求「产物落点是可机判的测试或改进提案候选」） |
| 缺失判据 | 缺每条候选都必须带定位指针的统一要求 | 属实 | **采纳**：AC-1 增「4 个检测器的每条候选均带 `session_id` + `kind` + ts（tool 类另带会话 id）定位」 |
| 歧义 | 稿 1/稿 2/稿 3 三稿互抢 `selftest.sh` / `SKILL.md` / `test_session_lesson_mining.bats` / `tests/fixtures/` | 属实 | **采纳**：本稿正文「文件所有权」小节显式声明 —— 本稿对 `selftest.sh` / `SKILL.md` / bats **只追加不覆盖**；`tests/fixtures/` 的**流程片段由本稿唯一拥有**；稿 3 只放其一致性核对专用夹具 |
| 歧义 | 稿 2 AC-6 与稿 3 AC-3 互斥（执行稿 3 后 33 的基线会变） | 属实 | **采纳**：AC-6 改为「对 `tests/fixtures/` **内联**事件片段，`stage_dangling` 精确等于 N 条（计数口径：distinct session_id 且无 phase_completed）」；**本机实时数据不进 AC**，改落 review 证据段（基线 33，注明确认时点） |

## 架构依据

`skills/session-lesson-mining/` 的 7 个检测器（`tool_error` / `failure_signature` / `test_failure` /
`retry_loop` / `user_correction` / `self_correction` / `guard_selfhit`）**全部是文本/报错启发式**：
输入是单行文本，靠正则匹配「现象」。SKILL.md 的「已知边界 #3 文本启发式：换一种说法就漏，
引用了错误原文又会多报」就是这个设计的自陈。

但「rdd-workflow 被怎么调用、执行过程如何」这一类问题**不是文本问题，是结构化数据问题**：
`.rddf/state/events.jsonl` 有固定 schema（`event_type` / `context.kind` / `context.session_id` /
`context.parent_session_id` / `context.owner_opencode_session_id`），
`.rddf/state/sessions.json` 与 `.rddf/state/sessions.archive.json` 有 `state` / `kind` / `end_reason`，
会话库里有 skill 与 tool 的调用序列。这些**不需要正则**，可精确计算。

2026-12-27 对本机 75 条事件做精确配对，得到的正是纯流程信号（文本检测器一条都挖不出）：

| 现象 | 实测值 | 数据来源 |
|---|---|---|
| `phase_started` / `phase_completed` 事件数 | 52 / 23 | `events.jsonl` |
| started 无对应 completed（悬空 stage，distinct session_id 口径） | **33**（stage_builder 21 / stage_verify 6 / stage_quick 5 / stage_design 1） | `events.jsonl` |
| completed 无对应 started | **4** | `events.jsonl` |
| `stage_verify` 中 `parent_session_id` 为空 | **8 / 15**（53%） | `events.jsonl` |
| 同一 owner 会话内重复起同 kind 阶段 | `ses_d62bbfa6fffe7MqOt7vxiY1B5C` 18 小时内起 5 次、收 0 次 | `events.jsonl` |
| 会话库内 rdd-* **skill** 调用 | 260+ 次，全部落在 2026-11-24 后 | 会话库 `session_part`（`name=='skill'`） |
| 会话库内 handoff **tool** 调用 | `handoff_dispatch` 94 / `handoff_resume` 45 / `handoff_save` 45 | 会话库 `session_part`（`name=='tool'`） |

次生缺口：**产物流向断在判据**。skill 的终点是「bats 判据 + `.rddf/reviews/<topic>-session-lessons.md`」
（SKILL.md P5），**没有**通向 `.rddf/improvements/<name>.md` 的路径。仓库里已有
`add-improve`（5 段 improvement 草稿）与 `rdd-workflow-brainstorm`（交互 HARD-GATE），
但两者都以「人给出一段描述」为输入 —— 机器挖出来的候选进不去。

## 范围

- **In Scope**:
  - 新增 **4 个流程信号**检测器：`stage_dangling` / `verifier_without_builder` / `phase_retry` /
    `handoff_churn`（定义见下表，**判定口径全部可机判**）。
  - 新增独立脚本 `scripts/mine_workflow_signals.py`，复用既有归一化行格式与「候选 ≠ 结论」纪律。
  - SKILL.md 增设 **P6「候选 → 改进提案候选清单」**：产物落 `.rddf/reviews/<topic>-improvement-candidates.md`。
  - 流程类判据写成**纯函数**（输入 = 一个 state 目录，输出 = 候选列表），判别力反例以
    **有界片段**入 `tests/fixtures/`（本稿**唯一拥有**流程片段）。
- **Out Scope**:
  - **禁止**直写 `.rddf/improvements/**` —— improvement 草稿是 `add-improve` 的产物，且
    `rdd-workflow-brainstorm` 是人审 HARD-GATE；机器只出候选清单，人确认后再走既有立项路径。
  - 不改 `mine_lessons.py` 现有 7 个检测器的语义与聚合口径。
  - 不做 `skill_precondition_miss`（各 skill 的 canonical 前置条件只有自然语言表述，
    无机读规则表 ⇒ 该检测不可判；要补需先有前置条件表，本稿不引入）。
  - 不改 `rddf-session` 阶段生命周期与事件面一致性（归 `fix-rddf-session-phase-lifecycle-consistency`）。
  - 不把 `.rddf/state/` 整体入库（维持 gitignore）。

### 检测器定义（判定口径固定）

| 检测器 | 数据源 | 判定 | 输出定位 |
|---|---|---|---|
| `stage_dangling` | `events.jsonl` | `phase_started` 的 distinct `session_id` 中，**无**同 sid 的 `phase_completed` 者 | `session_id` + `kind` + `ts` + owner |
| `verifier_without_builder` | `events.jsonl` | `kind=='stage_verify'` 且 `context.parent_session_id` 为空 | `session_id` + `ts` + owner |
| `phase_retry` | `events.jsonl` | 同 `owner_opencode_session_id` + 同 `kind`，在 `--window-hours`（默认 24）窗口内 `phase_started` 次数 **≥ 2** | `owner` + `kind` + 各次 `session_id`/`ts` + 次数 |
| `handoff_churn` | 会话库 `session_part`（`type=='tool'` 且 `name IN ('handoff_resume','handoff_dispatch')`）+ `.rddf/state/handoff/` 目录 | 同一 change / 同一会话族在时间窗内 handoff 往返次数 **≥ 3** | 会话 id + tool 名 + ts |

### 文件所有权（避免与稿 1 / 稿 3 互抢）

| 文件 | 本稿 | 稿 1 | 稿 3 |
|---|---|---|---|
| `skills/session-lesson-mining/scripts/selftest.sh` | **追加**（流程族夹具段） | 追加（形状族夹具段） | 不触及 |
| `skills/session-lesson-mining/SKILL.md` | 追加 P6 | 追加「数据来源」形态更新 | 追加 P4 判别力路径补注 |
| `skills/session-lesson-mining/scripts/session_export.py` | 不触及 | **主责** | 不触及 |
| `skills/session-lesson-mining/scripts/mine_workflow_signals.py` | **主责（新增）** | 不触及 | 不触及 |
| `tests/fixtures/`（流程片段） | **唯一拥有** | 不触及 | 只放其一致性核对专用夹具 |
| `tests/integration/test_session_lesson_mining.bats` | 追加（流程族断言） | 追加（真库冒烟断言） | 不触及 |

## 关键场景

- GIVEN 一份含悬空 stage 的 `events.jsonl`（started 无对应 completed）
  WHEN 执行 `mine_workflow_signals.py`
  THEN 产出 `stage_dangling` 候选，每条带 `session_id` + `kind` + ts 定位，且候选数 == 悬空 distinct session_id 数
- GIVEN 一份 `stage_verify` 的 `parent_session_id` 为空的事件流
  WHEN 执行同一脚本
  THEN 产出 `verifier_without_builder` 候选，**不**把它与 `stage_dangling` 混为一类
- GIVEN 同一 owner 会话在 `--window-hours` 窗口内重复起同 kind 的阶段
  WHEN 执行同一脚本
  THEN 产出 `phase_retry` 候选，含重复次数与各次 ts
- GIVEN 会话库中同一 change 的多次 handoff 往返
  WHEN 执行同一脚本
  THEN 产出 `handoff_churn` 候选，含会话 id、tool 名与 ts
- GIVEN 上述任一候选
  WHEN 走 SKILL.md P6
  THEN 产出 `.rddf/reviews/<topic>-improvement-candidates.md`，含候选改进清单与**会话定位指针**；
  **不**产生 `.rddf/improvements/**` 下的任何文件

## 技术约束

- MUST 流程信号检测器**基于结构化数据计算**，不依赖正文正则（数据源：`events.jsonl` /
  `sessions.json` / `sessions.archive.json` / 会话库 skill 与 tool 调用序列）。
- MUST 4 个检测器的判定口径**按上表固定**，且每条候选**必带定位指针**。
- MUST 保留「候选 ≠ 结论」纪律（SKILL.md 硬约束 #1）：检测器只给现象与定位，不下结论。
- MUST 产出物只落 `.rddf/reviews/**`；**MUST NOT** 直写 `.rddf/improvements/**`。
- MUST NOT 以「与被测代码同形的夹具」自证判别力；反例须来自真实事故片段（脱敏：只含结构字段）。
- MUST 每个流程类判据写成**单一纯函数**，签名固定 `(state_dir: Path) -> list[Finding]`，
  可被单测**直接调用**（不依赖 CLI / bats）。
- MUST 脚本**只读**：不得修改 `.rddf/state/**` 与会话库。
- MUST 缺 `events.jsonl` / `sessions.json`、文件为空、末行截断、行内 JSON 畸形时**不崩溃**，
  且**不把「取不到证」记成「无问题」**（对齐硬约束 #4：skip ≠ pass）。
- SHOULD 沿用既有 `--detector` / `--top` / `--min-count` / `--format md|json` 参数形态，
  并新增 `--window-hours`（默认 24）。
- SHOULD 同输入两次运行输出**逐字节一致**（排序稳定）。
- SHOULD 夹具片段只含结构字段（`session_id` / `kind` / `ts` / `state` / `end_reason`），不含会话正文与绝对路径。

## 验收标准

见 `## Acceptance`（可勾选验收判据，11 条）。

## Why

文本检测器只能看到「工具报错了」，看不到「工作流没收敛」。上表 7 行里最有价值的 4 行
（33 悬空 stage / 53% 的 verifier 无父 / 18 小时 5 次 builder 收 0 次 / 63% 悬空率）
**一条都不是文本报错** —— 现有流水线一条都挖不出来。

没有这条能力，「会话复盘 → 改进提案」这条路是断的：能挖到的只有工具报错，而工作流本身
是否收敛、判据是否自证、状态面是否可信，恰恰是 rdd-workflow 最需要被复盘的东西。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| A（推荐）新增独立脚本 + 独立检测器族（4 个） | `mine_workflow_signals.py`，输入 `events.jsonl` + `sessions*.json` + 会话库 skill/tool 调用序列，复用归一化行格式与候选纪律 | 推荐：流程信号是结构化的，正则不适用；独立脚本让「文本族」与「流程族」边界清晰，且不扰动既有 7 检测器的判别力 |
| B 并入 `mine_lessons.py` 的 7 个检测器 | 把流程信号塞进现有正则检测器 | 拒绝：流程信号没有「文本」可匹配，塞进去要么退化成对 JSON 文本做正则（脆），要么破坏既有检测器的输入契约 |
| C 另起一个独立 skill | 新建 `workflow-process-audit` skill | 拒绝：与「候选≠结论」「判据三件套」纪律分叉，两套流程各维护一份判别力反证 |

**推荐 A。**

### 具体动作

1. 新增 `skills/session-lesson-mining/scripts/mine_workflow_signals.py`：
   - 读 `.rddf/state/events.jsonl`（逐行 JSON，跳过畸形行并计数）、`.rddf/state/sessions.json`、
     `.rddf/state/sessions.archive.json`；从会话库 `session_part` 取 skill 与 tool 调用序列；
   - 实现上表 4 个检测器；输出与 `mine_lessons.py` 同构的候选清单
     （`--detector` / `--top` / `--min-count` / `--format` / `--window-hours`）。
2. `selftest.sh` **追加**流程族夹具段（合成 `events.jsonl` / `sessions.json`）：
   ⇒ 4 个检测器各被触发（反例必报）+ 干净事件流不误报；既有 7 检测器断言全部保留。
3. `SKILL.md` **追加** P6「候选 → 改进提案候选清单」：产物 `.rddf/reviews/<topic>-improvement-candidates.md`，
   含候选改进清单 + 每条候选的**会话定位指针**；显式写明「不直写 `.rddf/improvements/**`」。
   同时更新 frontmatter `description`（现描述「产物落点是可机判的测试」与 P6 产物不符）。
4. 判别力反证：4 个流程族判据各写成一个**单一纯函数** `(state_dir) -> list[Finding]`；
   反例用 `tests/fixtures/` 下的**真实事故片段**（脱敏、有界），正例用合成事件流，
   当前仓（CI 无 state 时按 skip 处理并写原因）须绿。

## Capabilities

- **MUST**：4 个流程信号检测器，判定口径按上表固定，各有反例必报 + 正例不误报 + 当前仓干净三件套。
- **MUST**：每条候选带定位指针（`session_id` / `kind` / ts / owner 或会话 id）。
- **MUST**：产物只落 `.rddf/reviews/**`；**MUST NOT** 直写 `.rddf/improvements/**`。
- **MUST**：判别力反证基于**真实事故片段**（`tests/fixtures/`），不靠同形夹具。
- **MUST**：脚本只读；缺/空/畸形输入不崩溃，且不以「取不到证」充「无问题」。
- **MUST**：既有 7 个文本检测器的行为与自测断言**不回归**。
- **SHOULD**：候选输出可直接进入 SKILL.md P3 的复核四问。

## Impact

- **触及**（新增为主）：`skills/session-lesson-mining/scripts/mine_workflow_signals.py`（新增）、
  `skills/session-lesson-mining/scripts/selftest.sh`（追加）、
  `skills/session-lesson-mining/SKILL.md`（追加 + description 更新）、
  `skills/session-lesson-mining/README.md`、`tests/fixtures/`（新增有界反例片段）、
  `tests/integration/test_session_lesson_mining.bats`（追加）。
- **风险**：低 —— 新增只读脚本 + 自测夹具；不改既有 7 检测器，不改 `session_export.py`。
- **前置依赖**：`fix-session-lesson-mining-export-schema-drift`（导出器修好才有会话内 skill/tool 调用序列）
  与 `fix-rddf-session-phase-lifecycle-consistency`（`events.jsonl` 两面一致 + 判别力载体）。
- **关联**：objective `objective-v4-state-surface-consistency`；
  `.rddf/improvements/fix-session-lesson-mining-export-schema-drift.md`；
  `.rddf/improvements/fix-rddf-session-phase-lifecycle-consistency.md`。

## Acceptance

- [ ] **AC-1** `mine_workflow_signals.py` 存在且实现 **4 个**检测器（`stage_dangling` / `verifier_without_builder` / `phase_retry` / `handoff_churn`），判定口径按「检测器定义」表固定；**每条**候选带 `session_id` + `kind` + ts 定位（tool 类另带会话 id）
- [ ] **AC-2** `selftest.sh` 中 4 个新检测器**各被夹具触发**（反例必报），且既有 7 个文本检测器断言**全部仍通过**
- [ ] **AC-3** 干净 `events.jsonl`（无悬空 stage、无缺父 verify、无重复阶段、无 handoff 往返）跑 `mine_workflow_signals.py` ⇒ 4 个检测器输出均为空（不误报）
- [ ] **AC-4** P6 **不直写** `.rddf/improvements/**` 有两条独立证据：① `scripts/*.py` 源码中**不存在**向 `.rddf/improvements` 的写路径（路径字面量不出现）；② 运行 P6 前后 `.rddf/improvements/` 的**目录文件清单逐项相同**（无新增/删除）
- [ ] **AC-5** 缺 `events.jsonl` / 缺 `sessions.json`、文件为空、末行截断、行内 JSON 畸形四种输入下：进程**不崩溃**、退出码固定、stderr 有明确说明、**且不产出「无问题」的结论**（按 skip 处理并写原因）
- [ ] **AC-6** 脚本**只读**：运行前后 `.rddf/state/` 与会话库的字节内容**均不变**；且同输入两次运行输出**逐字节一致**
- [ ] **AC-7** 4 个流程族判据各为**单一纯函数**，签名 `(state_dir: Path) -> list[Finding]`，且有**单测直接调用该函数**（不经 CLI / bats）；对 `tests/fixtures/` 的真实事故片段跑出红、对合成正例跑出绿
- [ ] **AC-8** `SKILL.md` frontmatter `description` 与 P6 产物一致（不再只提「可机判的测试」），且 `Invoke when` 条件同时接受「可机判的测试」与「改进提案候选清单」两类产物
- [ ] **AC-9** `tests/fixtures/` 的流程片段只含结构字段（`session_id` / `kind` / `ts` / `state` / `end_reason`），**不含**会话正文、命令与绝对路径；文件头注明截取来源与日期
- [ ] **AC-10** `selftest.sh` / `SKILL.md` / `test_session_lesson_mining.bats` 的本稿改动为**追加**（既有断言逐条保留，未被覆盖或改写）
- [ ] **AC-11** 本机实时基线（`events.jsonl` 悬空 stage = 33、`stage_verify` 无父 = 8/15、handoff tool 调用 = 94+45）记入 `.rddf/reviews/add-workflow-process-lesson-mining-verify.md` 证据段并注明确认时点；**不**作为 AC（基线随会话变化）
