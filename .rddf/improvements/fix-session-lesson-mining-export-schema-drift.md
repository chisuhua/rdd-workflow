---
优先级: P0
priority: P0
来源: 2026-12-27 会话记录复盘（opencode 会话库 sqlite 实测）：session-lesson-mining 的导出器自 2026-11-24
  会话库换形状起，导出全部近期会话均为 0 候选
阶段: phase-4
分类: 质量门
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-27 归档） · 原记录：已批准（2026-12-27 · planner 审查通过 + 修订（metis 1 轮：P1-7/P1-8/P1-9/P1-10/P1-11 及 2 条缺失判据全采纳，AC 由 6 条扩到 12 条）· metis 真审查 1 轮）"
生成时间: 2026-12-27
主题: 断言硬编码
依赖: 无
roadmap_ref:
  project_id: 断言硬编码
  phase: phase-4
revision_count: 1
last_feedback_id: feedback-20261227-001
last_feedback_at: '2026-12-27T13:14:09+00:00'
feedback_status: needs-revision
---

# fix-session-lesson-mining-export-schema-drift

**主题**: 断言硬编码
**副题**: 会话导出器适配当前库形状，判据不许靠同形夹具自证

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-27）

metis 提 18 条（与稿 2 / 稿 3 同批），针对本稿的 7 条**全部核实后逐条应答**：

| # | metis 发现 | 核实 | 处置 |
|---|---|---|---|
| P1-7 | `list_sessions()`（`:62-107`）按库判定 ⇒ V1-only 会话不可发现；`:304` 全局单一 `gen` ⇒ 单次命令混形状无 AC | **属实**（已读代码） | **采纳**：范围新增「发现性」与「混批次」两条 In Scope；AC-4（发现性）、AC-5（混批次） |
| P1-8 | AC-1「任一近期」未定义、AC-2「与修前一致」无数字、缺 `session_part` 真实列名与去重键 | 属实 | **采纳**：AC-1 改可执行选择规则（最新含 `session_part` 行的会话）；AC-2 钉 `ses_df1a2ace3ffeT461zmSDEt8mxf` = 95 行；架构依据补「分离表形状的真实 schema」小节（列名 + 定序键 + 去重键 + 「两者兼有 message 数 = 0」实测） |
| P1-9 | AC-4 硬编码 `~/.local/share/opencode/opencode.db`（与脚本自带的 `--db` / `OPENCODE_DB` 不一致）、选「最近一个会话」可能空 ⇒ flaky | 属实 | **采纳**：AC-7 改用 `--db` / `OPENCODE_DB` + 「最新含 `session_part` 行的会话」选择规则；CI 无真库 ⇒ 预期 skip 并写原因 |
| P1-10 | 缺「静默空转不得通过」的 AC（`session_export.py:306-316` 对空 `buf` 不告警） | 属实 | **采纳**：新增 AC-6；范围新增「静默空转不得通过」；技术约束加 MUST |
| P1-11 | 缺只读 + 幂等 AC；AC-5 只断言 `exit`，而 `mine_lessons.py:111-118` 的 `tool_error` 同时吃 `status=='error'` 与 `exit!=0` | 属实 | **采纳**：新增 AC-9（只读 + 幂等）；AC-8 补 `status` / `error` 文本断言 |
| 缺失判据 | 缺「坏输入不静默」（DB 打不开 / 缺列 / 畸形 JSON）与「同一 message 双形状去重」的 AC | 属实 | **采纳**：新增 AC-10（去重）与 AC-11（坏输入） |
| P2-17 | 主题「断言硬编码」挂在已 done 的 feature 上 ⇒ roadmap 视图无法追踪本缺陷 | 属实（全部 roadmap feature 均为 done） | **不修**：属 roadmap 自身陈旧，非本稿范围；已在交付汇报中记录 |
| 隐藏意图 | 「不要让假绿再发生」—— 导出 0 行仍静默成功 | —— | **采纳**：AC-6 + 范围 In Scope「静默空转不得通过」 |

## 架构依据

`skills/session-lesson-mining/`（v0.1，2026-11-19 建）是本仓「从真实会话历史挖教训」的**唯一入口**：
`session_export.py`（会话库 sqlite → 归一化 JSONL）→ `mine_lessons.py`（7 个检测器 → 候选清单）
→ 人工复核 → bats 判据 → 判别力反证 → 接线进 `rdd-workflow-e2e`。

2026-12-27 在本机实测该流水线**已死**，且 CI 全程为绿。根因有两条，各自独立：

### 根因 1 — 会话库在 2026-11-24 换了形状，导出器没跟

opencode 会话库把 assistant 正文从 `session_message.data.content[]`（内联）挪进了独立表
`session_part`。按天统计切换点（`session_message` 中 `type='assistant'` 的行）：

| 日期 | assistant 消息数 | 内联 `content[]` 非空 | 有 `session_part` 行 |
|---|---|---|---|
| 2026-11-23 | 5668 | 5663 | 0 |
| 2026-11-24 | 4528 | 1063 | 3456 |
| 2026-11-25 | 2439 | 0 | 2437 |
| 2026-12-27 | 643 | 0 | 642 |

`session_export.py` 的 V2 分支（`export_v2`）只遍历 `data.get("content", [])` ⇒ 切换后**全部**
assistant 正文、reasoning、工具调用一律丢失。实测：

| 会话 | 导出器输出行数 | 实际内容 |
|---|---|---|
| `ses_df1a2ace3ffeT461zmSDEt8mxf`（2026-11-24 切换窗口内，**混合形状**：60 条内联 + 553 条仅 `session_part`） | 95（仅内联部分） | 丢了 `session_part` 的 1295 行（text 272 / reasoning 406 / tool 617） |
| `ses_d4c524f75ffeoRUmj6xbLk8fGP`（2026-12-27，分离表形状） | **4** | 只剩 user 消息 |
| `ses_d4c8faef4ffexZBIFVQzPHsjYS`（2026-12-27，154 条消息） | **4** | 只剩 user 消息 |

> 勘误（2026-12-27 实施阶段，feedback-20261227-001）：本表原把 `ses_df1a2ace…` 标为「内联形状 / 完整」有误 ——
> 该会话 `session_message` 690 行（assistant 614 = 内联 60 + 仅 `session_part` 553 + 既无 1），修前 95 行 =
> 14 user + 81 内联 part；修后 984 行 = 95 + `session_part` 新增 889 行（旧 95 行全部保留）。

对后者跑 `mine_lessons.py` ⇒ **候选 0 条**。而本机库里 260+ 次 rdd-* skill 调用
（rdd-builder 88 / rdd-verifier 72 / rdd-workflow-writing-plans 52 / rdd-planner 27 /
rdd-workflow-brainstorm 14 / rdd-arch 4 / rdd-quick 3）**全部**落在 2026-11-24 之后
⇒ 可挖面为 0。

#### 分离表形状的真实 schema（本稿的事实基线）

`session_part` 表的实际列（2026-12-27 从 `opencode.db` 的 `sqlite_master` 读出）：

```
session_part(message_id, session_id, ordinal, type, call_id, time_created, time_updated, data)
```

⇒ 正文来源 = `session_part.data`（JSON，含 `type` / `text` / `name` / `state` / `input` / `content` /
`error` / `metadata`），定序键 = **(`session_message`.`seq`, `session_part`.`ordinal`)**，
去重键 = **(`message_id`, `ordinal`)**。

实测「同一 message 同时有内联 `content[]` 与 `session_part` 行」的 message 数 = **0**
（2026-11-24 切换窗口内 12 232 条 assistant 消息：内联 1 321 / 有 part 行 10 898 / **两者兼有 0**）
⇒ 迁移是**改写**而非**复制**，当前语料无需去重；但仍须把去重做成**防御性 MUST**，
以防将来再次出现混合形态。

### 根因 2 —— 形态按「库」判定，不按「会话」判定

`session_export.py` 的分派是 `gen = export_v2 if has_table(con, "session_message") else export_v1`
⇒ 只要库里存在 `session_message` 表就恒选 V2。这带来**两个**缺口：

- **发现性缺口**：`list_sessions()`（`:62-107`）同样按 `has_table(con, "session_v2")` 决定整批
  ⇒ V1-only 会话**永远不会被 `--list` / `--last` / `--since` 列出**。
- **回落缺口**：V1 会话永远不会被导出。实测 `ses_ecfeb00c2ffeywHOIh4m0G1N3f`
  在 `part` 表里有 5 行，导出结果 **0 行**。
- **混批次缺口**：`:304` 是**全局单一 `gen`** ⇒ 单次命令传入不同形状的会话（`--session A --session B`）
  时，只能按其中一种形状导出另一种形状的会话。

⇒ README 与 SKILL.md 宣称的「支持 V1 与 V2 两套 schema」在本机不成立。

### 为什么没人发现 —— 夹具与被测代码同形

`scripts/selftest.sh` 第 2 节的假库只造了**内联**形状：

```
create table session_message (... data text);
insert into session_message values ('m2','ses_a','assistant',2,...,
  '{"agent":"build","content":[{"type":"tool",...}]}');
```

夹具形状 = 被测代码唯一认识的形状 ⇒ 断言必然绿。这正是本 skill 自己的 SKILL.md 硬约束 #5
「判据不得自我满足 / 扫描根为空 ⇒ 全判据空转（假绿）」的同类：判据的夹具含了被判的假设 ⇒
自己满足自己。CI（`tests/integration/test_session_lesson_mining.bats`）只跑 `selftest.sh`
⇒ 全链路绿，但真库产出 0。

## 范围

- **In Scope**:
  - `session_export.py` 适配**分离表形状**（`session_part` 行）与**内联形状**并存，按**会话**而非
    按**表**决定形态；V1 会话可回落。
  - **发现性**：`list_sessions()` 对 V1-only 会话可见（`--list` / `--last` / `--since` 都能选到）。
  - **混批次**：单次命令传入不同形状的会话时，各按自身形状导出（全局单一 `gen` 改为 per-session 分派）。
  - **静默空转不得通过**：某会话在 `session_message` 有行却只导出 user 行（或导出 0 行）时，
    导出器**非零退出**或向 stderr 打明确告警（对齐硬约束 #5「扫描根为空 ⇒ 全判据空转」）。
  - `selftest.sh` 增**第三种形状**夹具（`session_part` 分离表），并保留既有内联夹具 ⇒ 双形状都在自测里；
    夹具须同时断言 `status` 与 `error` 文本映射（`mine_lessons.py:111-118` 的 `tool_error` 同时吃
    `status=='error'` 与 `exit!=0` 两路信号）。
  - 新增**真库冒烟断言**（bats）：对着真 `opencode.db`（经 `--db` / `OPENCODE_DB`，不硬编码路径）
    断言「导出行数 > 该会话 user 消息数」；真库不存在时**显式 skip 并写原因**
    （按本 skill 硬约束 #4「skip ≠ pass」）。
  - 同步 `SKILL.md`「已知边界 #4 会话库 schema 会变」与 `README.md`「数据来源（实测）」的形态描述。
- **Out Scope**:
  - 不改 `mine_lessons.py` 的检测器语义与聚合口径（检测器扩展归 `add-workflow-process-lesson-mining`）。
  - 不改 2026-11-24 之前会话的内容语义（那批会话的内联形状照旧支持，见 AC-2）。
  - 不引入 opencode 官方导出 CLI（本稿不依赖任何未验证接口）。
  - 不动 `rddf-session` 阶段生命周期（归 `fix-rddf-session-phase-lifecycle-consistency`）。

## 关键场景

- GIVEN 本机 opencode 会话库（`session_part` 分离表形状，且存在更早的 V1 `part`/`message` 表）
  WHEN 对**最新含 `session_part` 行的**会话执行 `session_export.py --session <id> --max-text 0`
  THEN 导出结果的 `kind=="tool"` 行数等于该会话 `session_part` 中 `type=="tool"` 的行数
  （当前实测 0）
- GIVEN 一个无 `session_part` 行的内联形状会话（如 `ses_e00cbde33ffe8vDRD6XSllTF4p`）
  WHEN 执行同一导出命令
  THEN 导出输出与修前逐字节一致（不回归，实测 58 行）
- GIVEN 一个 2026-11-24 切换窗口内的混合形状会话（`ses_df1a2ace3ffeT461zmSDEt8mxf`）
  WHEN 执行同一导出命令
  THEN 修前 95 行全部保留，且行数增至 984（含 `session_part` 新增 889 行）
- GIVEN 一个只存在于 V1 `part`/`message` 表的旧会话
  WHEN 执行同一导出命令
  THEN 导出行数 > 0（当前实测 0）
- GIVEN 一个只存在于 V1 表的旧会话
  WHEN 执行 `--list` / `--last` / `--since`
  THEN 该会话**出现在结果里**（当前完全不出现）
- GIVEN 一次命令同时传入内联形状会话、分离表形状会话、V1 会话三个 id
  WHEN 执行导出
  THEN 三者各自按自身形状导出，行数之和 == 三者各自预期行数之和
- GIVEN 一个在 `session_message` 有行、但正文全在 `session_part` 的会话
  WHEN 导出器只拿到 user 行（形状探测失败）
  THEN 导出器**非零退出或 stderr 明确告警**（不得静默产出 0 行）
- GIVEN 真库中一个含工具错误输出的近期会话
  WHEN 对其导出结果执行 `mine_lessons.py`
  THEN 产出 ≥ 1 条 `tool_error` 候选（当前实测 0 条候选）

## 技术约束

- MUST 以 `session_part` 行与内联 `content[]` **并集**作为 V2 正文来源，按
  **(`session_message`.`seq`, `session_part`.`ordinal`)** 定序，去重键 **(`message_id`, `ordinal`)**。
- MUST 按**会话**探测形态（有 `session_message` 行 ⇒ V2；否则回落 V1），不得按**表**存在与否一刀切；
  发现性（`list_sessions`）与导出（per-session `gen`）必须同口径。
- MUST 在「有 `session_message` 行却只导出 user 行 / 0 行」时**显式失败**（非零退出或 stderr 告警）。
- MUST 保留 `--max-text 0` = 不截断 的既有语义（失败行常出现在长输出中段）。
- MUST NOT 让自测夹具与实现共用同一形状假设（夹具必须同时覆盖内联与分离表两种形状）。
- MUST NOT 让真库冒烟断言在真库缺失时记为 pass（必须显式 skip + 原因）。
- MUST 保证导出器**只读**（不写会话库）且**幂等**（同输入两次输出逐字节一致）。
- SHOULD 导出的 JSONL 仍只写 `/tmp/opencode/`（含绝对路径与完整命令，不入库）。

## Why

它是「从会话历史挖教训」这条流水线的**唯一入口**。入口死了 ⇒ 下游 7 个检测器、判别力反证、
e2e 接线全部空转，而 CI 一直是绿的。表面在跑、事实已断 —— 与本仓 objective
`objective-v4-state-surface-consistency` 同类：读到的状态面与真实状态不一致。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| A（推荐）增量适配双形状 | 保留 `export_v1` / `export_v2`，新增 `export_v2_parts`，按会话探测形态并集内联+分离表；真库冒烟进 CI | 推荐：改动面最小（只读脚本 + 自测 + 一条 bats），双形状都覆盖，判别力反证所需的历史会话不丢 |
| B 只读 `session_part` | 放弃内联形状，导出器只支持分离表 | 拒绝：会丢掉 2026-11-19 那批**原始事故会话** —— 它们正是判别力反证（P4「快照上必须红」）的反例来源，丢了就无法证明新判据有判别力 |
| C 改用 opencode 官方导出 CLI | 依赖官方接口导出 | 拒绝：本稿不依赖任何未验证接口；官方导出是否覆盖 `session_part` 未在本机确认 |

**推荐 A。**

### 具体动作

1. `session_export.py`：
   - 新增 `export_v2_parts(con, sessions, max_text, include_reasoning)` —— 读 `session_part` 行
     （按 `session_message.seq` + `session_part.ordinal` 定序），与既有内联 `content[]` **并集**，
     去重键 (`message_id`, `ordinal`)；
   - 会话形态探测改为「该会话在 `session_message` 有行 ⇒ V2，否则回落 V1」，
     `list_sessions()` 同步改为**按会话**探测（V1-only 会话在 `--list` / `--last` / `--since` 可见），
     `:304` 的全局单一 `gen` 改为 per-session 分派（支持一次命令混三形状）；
   - 导出结果为空（某会话 0 行，或只有 user 行而该会话确有 assistant 正文）时**非零退出或 stderr 告警**。
2. `selftest.sh`：新增第 3 种形状夹具（建 `session_part` 表 + 插入 part 行），断言分离表形状下
   user 正文 / 工具 **status 与 error 文本** / 工具 exit 码 / `--max-text 0` 中段内容**全部**被导出
   （现有第 2 节内联夹具保留 ⇒ 双形状各自有断言）。
3. `tests/integration/test_session_lesson_mining.bats`：新增「真库冒烟」用例 —— 经 `--db` /
   `OPENCODE_DB`（**不硬编码路径**）定位真库；选会话规则为「**最新含 `session_part` 行的会话**」
   （避免空会话 flaky）；断言导出行数 > 该会话 user 消息数；真库不存在则
   `skip "no real opencode.db"`（按硬约束 #4，不记 pass）。
4. `SKILL.md` / `README.md`：把「数据来源（实测）」更新为「三种形状 + 切换点 2026-11-24 + 实测列名与去重键」。

## Capabilities

- **MUST**：导出器覆盖内联形状（≤2026-11-24）、分离表形状（≥2026-11-24）、V1 旧表形状三种来源，
  且按会话而非按库决定形态（发现性 `list_sessions` 与导出 `gen` 同口径）。
- **MUST**：一次命令可混三形状会话，各按自身形状导出。
- **MUST**：导出为空或只剩 user 行时**显式失败**（不得静默产出 0 行）。
- **MUST**：导出器**只读**且**幂等**（同输入两次输出逐字节一致）。
- **MUST**：真库冒烟断言在 CI 中存在，且在真库缺失时显式 skip + 原因。
- **MUST NOT**：以「夹具与实现同形」作为导出器正确性的证据。
- **MUST NOT**：修改会话库（导出器保持只读）。

## Impact

- **触及**：`skills/session-lesson-mining/scripts/session_export.py`、
  `skills/session-lesson-mining/scripts/selftest.sh`、
  `tests/integration/test_session_lesson_mining.bats`、
  `skills/session-lesson-mining/SKILL.md`、`skills/session-lesson-mining/README.md`。
- **风险**：低 —— 纯只读导出器 + 自测 + 一条 bats；唯一行为变化是导出内容变多（此前是丢内容）。
- **下游**：本稿是 `add-workflow-process-lesson-mining` 的前置（流程信号检测器需要读会话内的
  skill 调用序列）。
- **关联**：`skills/session-lesson-mining/SKILL.md` 五条硬约束（尤其 #4 skip≠pass、#5 判据不得自我满足）。

## Acceptance

- [ ] **AC-1** 对**最新含 `session_part` 行的**会话（选择规则固定、可执行），`session_export.py --session <id> --max-text 0` 的输出中 `kind=="tool"` 行数 **等于** 该会话在 `session_part` 中 `type=="tool"` 的行数（修前实测 0）
- [ ] **AC-2** 对无 `session_part` 行的内联形状会话（如 `ses_e00cbde33ffe8vDRD6XSllTF4p`），导出输出与修前**逐字节一致**（不回归，实测新旧均 58 行）；对切换窗口内的混合形状会话 `ses_df1a2ace3ffeT461zmSDEt8mxf`，修前 95 行**全部保留**且行数增至 **984**（= 95 + `session_part` 新增 889 行）（修订自 feedback-20261227-001：该会话是混合形状，非「内联形状」，原「= 95」与内联∪`session_part` 的修复目标互斥）
- [ ] **AC-3** 对一个仅存在于 V1 `part`/`message` 表的会话（如 `ses_ecfeb00c2ffeywHOIh4m0G1N3f`，DB 内 5 行），导出行数 **> 0**（修前实测 0）
- [ ] **AC-4** `--list` / `--last` / `--since` 三种发现方式**均能列出**一个仅存在于 V1 表的会话（修前完全不出现）
- [ ] **AC-5** 单次命令同时传入「内联形状会话 + 分离表形状会话 + V1 会话」三个 id ⇒ 三者各自按自身形状导出，输出行数之和 **等于** 三者各自预期行数之和（修前全局单一 `gen` ⇒ 只能按一种形状导出）
- [ ] **AC-6** 某会话在 `session_message` 有行、但导出结果只剩 user 行（或 0 行）时，导出器**非零退出或 stderr 明确告警**（修前静默产出 0 行）
- [ ] **AC-7** `tests/integration/test_session_lesson_mining.bats` 存在**真库冒烟**用例：经 `--db` / `OPENCODE_DB` 定位真库（**不硬编码路径**），选「最新含 `session_part` 行的会话」，断言导出行数 > 该会话 user 消息数；真库缺失时该用例显式 `skip` 并输出原因，**不**记为 pass
- [ ] **AC-8** `selftest.sh` 含**分离表形状**夹具，且断言分离表形状下的 user 正文 / 工具 `status` / 工具 `error` 文本 / 工具 exit 码 / `--max-text 0` 中段内容**全部**被导出；既有内联夹具与 7 检测器断言**全部保留且仍通过**
- [ ] **AC-9** 导出器**只读**：导出前后会话库文件**字节内容不变**；同输入两次导出输出**逐字节一致**
- [ ] **AC-10** 同一 message 同时存在内联 `content[]` 与 `session_part` 行时，导出**不重复**该 message 的 part（去重键 `(`message_id`, `ordinal`)`）；当前语料实测两者兼有的 message 数为 0，本 AC 用夹具覆盖该形态
- [ ] **AC-11** 坏输入不静默：DB 打不开 / `session_message` 缺列 / `session_part.data` JSON 畸形 ⇒ 导出器**非零退出或明确告警**，不产出 0 行当作成功
- [ ] **AC-12** 对一个含工具错误输出的近期会话，导出后跑 `mine_lessons.py` 产出 **≥ 1** 条 `tool_error` 候选（修前实测 0 条候选）

## Feedback

### feedback-20261227-001

- **source**: rdd-builder
- **kind**: needs-revision
- **created_at**: 2026-12-27T13:14:09+00:00
- **ref_change**: fix-session-lesson-mining-export-schema-drift
- **resolution**: resolved

#### Body

AC-2 锚点事实错误（实施阶段发现）：`ses_df1a2ace3ffeT461zmSDEt8mxf` 不是「内联形状」，而是 2026-11-24 切换窗口内的**混合形状** —— 实测 session_message 690 行（assistant 614 = 内联 60 + 仅 session_part 553 + 既无 1），session_part 1295 行（text 272 / reasoning 406 / tool 617）。修前导出 95 行 = 14 user + 81 内联 part；修后 984 行 = 95 + session_part 新增 889 行（旧 95 行全保留，missing 0）。故 AC-2 的「= 95」与修复目标（内联 ∪ session_part）互斥，需改写为：① 无 session_part 行的内联形状会话（如 ses_e00cbde33ffe8vDRD6XSllTF4p）导出输出与修前逐字节一致（实测新旧均 58 行、byte-identical）；② 混合形状会话 ses_df1a2ace 旧 95 行全部保留且行数增至 984。
- **resolved_at**: 2026-12-27T13:14:37+00:00
- **resolved_by**: human