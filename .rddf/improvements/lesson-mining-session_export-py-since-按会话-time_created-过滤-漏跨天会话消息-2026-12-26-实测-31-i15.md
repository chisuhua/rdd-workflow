---
issue_ref: 15
gh_repo: chisuhua/rdd-workflow
状态: "✅ **已完成并归档**（2026-12-31 归档）"
---
# lesson-mining-session_export-py-since-按会话-time_created-过滤-漏跨天会话消息-2026-12-26-实测-31-i15

**优先级**: P1 | **来源**: from-issue (chisuhua/rdd-workflow#15)
**issue_ref**: 15
**gh_repo**: chisuhua/rdd-workflow
**类型**: bugfix
**主题**: 编排能力完善
**状态**: 已批准（2026-12-30 · planner 审查：metis 1 轮已并入，AC/范围/组合语义可执行；待按 rdd-builder 立项/实施）

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-28）

metis 1 轮给出 6 节共 40 条（隐藏意图 3 / 歧义 7 / AI slop 8 / 缺失的验收标准 11 / 边界情况 10 / 建议修改 18，
其中大量交叉）⇒ **全部逐条核实后应答**（表见本节末）。核实依据 = 本仓代码 + 真库只读复核。

### 隐藏意图

- 用户真正的验收场景是「daily 那条命令（仍带 `--since`）下次跑时那 1560 条不再丢」，不是「多了一个新选项」。
- 「静默漏数据」这层被方案 A 消解了一半：旧 `--since` 路径仍然静默漏，而它是唯一被 automation 调用的路径。
- `SKILL.md` 的 P0 流程教用户先 `--list` 再选，但 `--list` 按创建时间截断 ⇒ 加了新选项后，用户用 `--list` 永远看不到活动候选。

### 歧义

- 日期 → epoch ms 的**时区**口径未定义（现有 `iso()` 用本地时区渲染，`--since` 走字符串比较）。
- 判据自相矛盾：定义处写「或」（并集），技术约束却断言「两个信号口径给出**同一**会话集合」。
- 缺 `time_updated` 列时，「活动时间」作为**排序键**的定义未给。
- `--since-activity` 是「选会话」还是「裁消息」没讲死。
- `--since` / `--since-activity` / `--last` / `--max-sessions` 四者组合语义重叠未定义。
- AC-2 的会话集合定义与 `list_sessions` 的 `turns>0` 过滤冲突。
- **V1-only** 会话在活动口径下的判据完全空白。

### AI slop 风险

- 「两个信号口径给出同一会话集合」是无判据断言（真库实测：窗口内 `time_updated` 被更新但 0 消息的会话 **0** 个 ⇒ 该断言目前无反例，但**逻辑上不成立**）。
- AC-4 的「等价库」夹具若由实现自填 `time_updated` ⇒ 等式由构造保证 ⇒ 假绿（违反本 skill 硬约束 #5）。
- 「改动面 = 1 脚本 + 1 夹具 + 1 bats」与 Impact 的 5 文件清单自相矛盾。
- 「风险：低」不成立：`list_sessions()` 是 `--list` / `--last` / `--since` 三路共用入口。
- AC-5 用快照绝对值（159 / 158）而稿子自己又写「判据以关系式为准」⇒ 自相矛盾。
- 5093 / 3533 / 69.4% / 31% / 159 全部**不可复算**（稿中无 SQL / 命令）。
- 「与本仓 objective 同类」是类比修辞，不是论据。
- 「与上游 issue 的 31% 一致」是同一批数据的两次观测，**不是**多源互证。

### 缺失的验收标准

组合语义、`--since-activity` 早于会话创建、`time_updated` 值为 0/NULL、`turns>0` 影响、
`--list`/`--last` 不回归、截断告警的确切数字与退出码、非法日期、无匹配文案、
非消息活动 bump `time_updated`、以及「AC-2 在 CI 里恒 skip ⇒ 不构成判别力」的自陈。

### 边界情况

非消息活动 bump `time_updated`；`time_updated` = 0 / NULL；V1-only 会话；
`--session` 显式指定却落在窗口外；`--since` 与 `--since-activity` 同给；
`--last` 与 `--max-sessions` 重叠；真库并发写入导致判据 flaky；归档会话（`time_archived`）；
空窗口的文案与退出码；`--max-sessions 0` 的语义。

### 建议修改（逐条处置）

| # | metis 发现 | 核实 | 处置 |
|---|---|---|---|
| P0-1 | 「两信号同集合」MUST 与「或」定义自相矛盾 | **属实** | **采纳**：改为单一定义 `activity_ts = max(session_v2.time_updated, max(session_message.time_created))`（V1 回落 `max(message.time_created)`）；筛选 = `activity_ts >= since`，排序键同为 `activity_ts`；删掉「同集合」那条 MUST |
| P0-2 | 缺时区口径；非法日期不报错 | **属实** | **采纳**：技术约束加「窗口下界 = 本地时区当日 00:00:00 的 epoch ms（与 `iso()` 同口径）」；AC-9 要求非法日期 argparse 显式报错 + 非零退出 |
| P0-3 | V1-only 会话在活动口径下判据空白 | **属实** | **采纳**：入选判据对 V1 用 `message.time_created >= since`；AC-1 增加 V1-only 会话断言 |
| P0-4 | AC-2 的会话集合与 `turns>0` 过滤冲突 | **属实** | **采纳**：S 改定义为「`turns>0` 且窗口内有消息的会话」；并在稿中标注 5093 / 3533 / 159 是 **SQL 口径**（`turns>0` 已过滤），`turns==0` 的会话被 `list_sessions`（`:89-90` / `:104`）排除，属现状 |
| P0-5 | 四个选项的组合语义未定义 | **属实** | **采纳**：新增「组合语义」小节 + 优先级表，AC-6 逐条钉死 |
| P0-6 | 「先筛后截 + 排序键一致」MUST 与「不改 `--since` 路径」MUST 互斥 | **属实** | **采纳**：把该 MUST 收窄到 `--since-activity` 路径；`--since` 路径的候选顺序 / 截断 / 排序**保持现状** |
| P1-7 | 缺 `--list` / `--last` 不回归判据（共用面被改） | **属实** | **采纳**：AC-5 增加「基线脚本逐字节对照」 |
| P1-8 | AC-3「与修前一致」在真库上不可跑 | **属实** | **采纳**：改为固定夹具 + `git show <base>:.../session_export.py` 基线脚本 `cmp` 逐字节一致；真库那半句降级为「包含关系」 |
| P1-9 | AC-5 用快照绝对值；退出码未钉死 | **属实** | **采纳**：改为关系式；退出码钉为 **0**（截断是上限生效的正常结果，非错误），stderr 句式含确切丢弃数 |
| P1-10 | 缺 `time_updated` = 0/NULL、缺「窗口早于创建」、缺非法日期/空匹配三条 AC | **属实** | **采纳**：并入 AC-6 / AC-9 / AC-10 |
| P1-11 | AC-4 的「等价库」会被实现自填 ⇒ 假绿 | **属实** | **采纳**：AC-3 要求「有列库的 `time_updated` 取**与消息时间不同**的人为值」，且缺列库须打回落提示 |
| P1-12 | 非消息活动 bump `time_updated` ⇒ false positive | **属实**（真库当前 0 例，但风险真实） | **采纳**：入选判据只认「窗口内**存在** `session_message`」；`time_updated` 降为**排序键**，不作入选唯一依据；AC-2 用夹具钉死 |
| P1-13 | 截断告警缺可机判形式 | **属实** | **采纳**：AC-7 钉死句式「候选 N 个，按上限 M 截断，丢弃 K 个」+ 退出码 0 |
| P2-14 | 「daily 切到 `--since-activity`」无登记落点 | **属实** | **部分采纳**：本稿在 Impact 增设「下游依赖（待立项）」条目并写明立项条件与登记位置；**不在本稿另建第二篇**（提案池不出现幽灵行），交主会话决定是否单独立项 |
| P2-15 | 旧 `--since` 路径仍静默漏 ⇒ 用户体感为零 | **属实** | **采纳**：纳入 In Scope —— `--since` 路径在「窗口内有消息但被创建时间筛掉」时打 stderr 提示（不改输出、不改退出码）；AC-8 钉死 |
| P2-16 | `--list` 是否支持活动口径未表态 | **属实** | **采纳**：明确写进 Out of Scope（`--list` 仍按创建时间），并在 SKILL.md 提示用户不要用 `--list` 找活动候选 |
| P2-17 | 改动面清单自相矛盾；风险「低」不成立 | **属实** | **采纳**：统一用 Impact 的 5 文件清单；风险改「中低」并写清波及 `--list` / `--last` |
| P2-18 | 数字不可复算；缺 `time_archived` 结论；metis 自陈无法独立复核 | **属实** | **采纳**：复核数据表下附**可跑的一行 SQL**（两条）+ 标注「2026-12-28 取证记录，非 CI 判据」；补 `session_v2` 列清单结论（**有** `time_archived`，已归档会话 429 个，归档态不参与本稿口径，Out of Scope） |
| 隐藏意图-1 | daily 体感为零 | **属实** | 同 P2-14 + P2-15：加 stderr 止血 + 登记下游依赖 |
| 隐藏意图-3 | `--list` 看不到活动候选 | **属实** | 同 P2-16 |
| 歧义-3 | 回落路径下排序键未定义 | **属实** | **采纳**：排序键定义写成 `activity_ts = max(可用信号)`，缺列时即 `max(msg.time_created)` |
| 歧义-4 | 选会话 vs 裁消息没讲死 | **属实** | **采纳**：In Scope 明写「**选会话、不裁行**；窗口外的旧消息照旧导出（`mine_lessons.py` 的整会话前提）」；Why 里的「导出内容 = 当天发生的事」改为近似表述 |
| 边界-7 | 真库并发写入 ⇒ flaky | **属实** | **采纳**：AC-4 改为关系式 + 导出前后各算一次 S 取交集断言 |
| 边界-8 | 归档会话 / `time_archived` | **属实** | **采纳**：写进 Out of Scope（保持现状：不按归档态过滤） |
| 边界-9 | 空窗口文案与退出码 | **属实** | **采纳**：AC-9（沿用现有 `sys.exit("没有选中会话…")` 的非零退出风格，文案须含 `--since-activity`） |
| 边界-10 | `--max-sessions 0` 语义未定义 | **属实** | **采纳**：AC-6 钉「`--max-sessions 0` ≡ 不截断」（与 `--max-text 0` 同款约定） |
| 缺失-11 | AC-2 判别力被高估（CI 恒 skip） | **属实** | **采纳**：AC-4 自陈「本条在 CI 中恒 skip，判别力在 AC-1 / AC-2 夹具上」 |
| slop-7 / slop-8 | objective 类比是修辞；「与 issue 一致」不是多源互证 | **属实** | **采纳**：Why 中类比降为叙事（不进论证链）；复核数据标题改为「本仓复核（2026-12-28 取证）」，并注明与 issue 同源同数据 |

## 架构依据

`skills/session-lesson-mining/`（v0.1，2026-11-19 建）是本仓「从真实会话历史挖教训」的**唯一入口**：
会话库 sqlite → `session_export.py`（归一化 JSONL）→ `mine_lessons.py`（7 个检测器）→ 候选清单
→ 人工复核 → bats 判据 → 判别力反证 → 接线进 `rdd-workflow-e2e`。
`session_export.py` 选错会话 ⇒ 下游**整条链**看见的世界就是错的，而导出器**不报错、不告警、退出码 0**。

### 缺陷 1 — `--since` 筛的是**会话创建时间**，不是活动时间

`skills/session-lesson-mining/scripts/session_export.py` 的三处实现串起来就是这条口径：

| 位置 | 代码 | 含义 |
|---|---|---|
| `:315` | `ap.add_argument("--since", default="", help="只导出该日期之后的会话（YYYY-MM-DD）")` | 选项语义写的是「**会话**」 |
| `:330` | `cand = list_sessions(con, args.last or 500)` | 候选集 = 最近 **500** 个会话（按创建时间倒序） |
| `:332` | `cand = [s for s in cand if s["time"][:10] >= args.since]` | `s["time"]` 由 `list_sessions` 的 `iso(s["time_created"])` 生成（`:93` V2 / `:109` V1）⇒ **筛的是创建时间** |

⇒ 一个「2026-12-15 创建、2026-12-26 仍在活动」的会话，在 `--since 2026-12-26` 下**整会话被丢弃**，
它当天的消息一条都进不了导出。

### 缺陷 2 — 截断发生在筛选**之前**，且排序键与筛选键不同

`:330` 先取「最近 500 个（按**创建时间**倒序）」，`:332` 才按创建时间筛 ⇒ 上限截断的是一个
**与目标窗口无关**的集合。实测（真库，2026-12-28 复核）：

| 观测 | 数值 |
|---|---|
| 库中 `turns>0`（含 user 消息）的会话总数 | **5307** |
| `list_sessions(con, 500)` 按创建时间倒序的前 500 个，最早创建于 | **2026-12-22 06:03:45** |
| ⇒ 2026-12-15 创建的会话 | **根本不在候选集里**（与 `--since` 无关） |

⇒ issue 里「把 `--since` 窗口调到 2 天前」这条规避路**注定漏掉 12-15 那 1 例**（13 条消息）：
它既被创建时间筛掉，也在 500 上限之外。

### 复核数据（本仓复核 · 2026-12-28 取证记录，**非 CI 判据**）

窗口 = 2026-12-26 当日 `session_message`（本地时区）：

| 口径 | 数值 |
|---|---|
| 当日 `session_message` 行数 | **5093** |
| 现行 `--since 2026-12-26` 覆盖 | **3533 条（69.4%）**，会话 147 个 |
| 漏掉（更早创建、当天仍活动） | **1560 条（30.6%）**，会话 **12** 个（11 个 2026-12-25 创建 + 1 个 2026-12-15 创建 `ses_d88b5c859ffeND2h5rh9CYMtDe`，13 条） |
| 按**活动**口径（`session_v2.time_updated >= since`）选出的会话 | 159 个 ⇒ 覆盖 **5093 / 5093（100%）** |
| 当天活动的会话中能通过现行 500 上限的 | **158 / 159**（缺的 1 个就是 12-15 那个） |

复算用 SQL（真库 `opencode.db`，只读）：

```sql
-- 当日消息数（1798214400000 = 2026-12-26 00:00:00 本地时区；下一日 = 1798300800000）
select count(*) from session_message
 where time_created >= 1798214400000 and time_created < 1798300800000;
-- 现行 --since 覆盖不到的那部分（创建早于窗口、但窗口内有消息）
select count(*) from session_message m join session_v2 s on s.id = m.session_id
 where m.time_created >= 1798214400000 and m.time_created < 1798300800000
   and s.time_created < 1798214400000;
```

> 与上游 issue 的 31% 是**同一批数据的两次观测**（同源），**不是**多源互证。
> 真库在持续写入 ⇒ 绝对值会缓慢漂移 ⇒ **判据一律以关系式为准**（覆盖率 100% / 跨天会话不再丢）。

### 活动信号在库里的真实形态

2026-12-28 从真库 `sqlite_master` 读出的真实列（`sqlite_master` 全文见下）：

```
session_v2(..., time_created integer NOT NULL, time_updated integer NOT NULL,
              time_compacting integer, time_archived integer, time_suspended integer, ...)
session_message(..., time_created integer NOT NULL, time_updated integer NOT NULL, ...)
session_part(..., time_created integer NOT NULL, time_updated integer NOT NULL, ...)
```

- `session_v2` **有** `time_archived` 列（可空）⇒ 已归档会话 **429** 个；归档态**不参与**本稿口径（Out of Scope，保持现状）。
- 真库 `time_updated` 无 0 值、无 NULL（实测各 0 行）⇒ 「列存在但值为 0」是**理论**边界，仍须覆盖（AC-6）。
- 真库中「`time_updated` 落在窗口内、但窗口内 0 消息」的会话实测 **0** 个 ⇒ 该风险当前无反例，但**逻辑上成立**（改名 / 归档等非消息活动会 bump `time_updated`）⇒ 入选判据不采信 `time_updated`（见下）。
- 索引支持：`session_message(session_id, time_created, id)` 唯一索引 + `session_message(time_created)` 索引
  + V1 侧 `message(session_id, time_created, id)` 索引 ⇒ 「每会话最大消息时间」与「窗口内消息集合」都可走索引。

### 单一定义（本稿全部口径以此为准）

```
activity_ts(session) = max(session_v2.time_updated, max(session_message.time_created))
                        # V1 会话 / 缺 time_updated 列时 = max(message.time_created)

入选（--since-activity W）= 该会话存在消息 m，m.time_created >= W 的本地零点
                            # V1 会话用 message.time_created >= W
排序 / 截断键             = activity_ts（倒序）
```

`time_updated` 只作**排序键**，不作入选唯一依据 ⇒ 非消息活动（改名 / 归档）不会把「窗口内 0 消息」的会话选进来。

### 主题归属

`**主题**: 编排能力完善` —— 取自 `.rddf/roadmap/phases/phase-2.md` 行首 `主题:` 的值
（`主题: [审批交互阶段 — 引导式 RFC 内容确认, 编排能力完善, 阶段步骤化执行]`）。
本 skill 的引入稿 `add-workflow-process-lesson-mining.md` 用的是同一个主题值。

## 范围

- **In Scope**:
  - `session_export.py` 新增 `--since-activity YYYY-MM-DD`：**选会话、不裁行**（窗口外的旧消息照旧导出 ——
    `mine_lessons.py` 的前提是「整会话上下文」，裁行会破坏它）。
    入选判据 = 该会话**存在** `session_message.time_created >= 窗口下界` 的消息（V1 用 `message.time_created`）。
  - **候选选取顺序修正（仅限 `--since-activity` 路径）**：先按活动口径筛选，**再**按 `activity_ts` 倒序截断；
    上限由 `--max-sessions` 控制（默认沿用 500），`--max-sessions 0` ≡ 不截断。
  - **静默漏数据止血**：`--since` 路径在「窗口内有消息、但被创建时间筛掉」的会话存在时，打一条 stderr 提示
    （含被漏会话数与消息数）⇒ **不改输出内容、不改退出码**。
  - **组合语义**钉死（见下节）+ 空窗口 / 非法日期的报错文案（须含 `--since-activity` 字样）。
  - 缺 `time_updated` 列的库不得崩：按 `PRAGMA table_info` 探测可用信号并回落，且回落时 stderr 有提示。
  - 新增夹具 + bats 用例：跨天会话、缺列会话、非消息活动 bump 会话、V1-only 会话（见 AC-1 / AC-2 / AC-3）。
  - 同步 `skills/session-lesson-mining/SKILL.md`（P0 / P1 段落）与 `README.md`（导出器能力表）。
- **Out Scope**:
  - 不改 `--since` 的既有语义（仍按创建时间）—— 破坏性变更须另立提案（backlog：session-export-since-semantics-change；见 What Changes 的方案 B）。
  - 不改 `--list` 的口径（仍按创建时间倒序取最近 30 个）⇒ 在 SKILL.md 提示「不要用 `--list` 找活动候选」。
  - 不按 `time_archived` 过滤会话（保持现状）。
  - 不改 `mine_lessons.py` 的检测器语义与聚合口径。
  - 不改 `~/.config/opencode` 侧的 `lesson-mining-daily` automation（不在本仓；见 Impact 的「下游依赖」）。
  - 不引入 opencode 官方导出 CLI（本稿不依赖任何未验证接口）。
  - 不改会话库（导出器保持只读）。

### 组合语义（优先级表）

| 组合 | 语义 |
|---|---|
| `--session <id>`（显式指定） | **不过任何窗口**（保持现状 `:333-335`）—— 显式指定优先 |
| `--since W1` + `--since-activity W2` | 取**交集**（AND）：候选 = 窗口 W1 与 W2 的公共部分 |
| `--last N` 单独给 | 保持现状：按创建时间倒序取最近 N 个 |
| `--last N` + `--since-activity W` | 先按活动口径筛，再取 `activity_ts` 最大的 N 个 |
| `--max-sessions M` | 候选上限（截断）；`M = 0` ≡ 不截断 |
| `--last N` + `--max-sessions M` | 上限 = `min(N, M)`（两者都是上限，取更严的） |

## 关键场景

- GIVEN 一个 2026-12-15 创建、2026-12-26 仍在活动的会话（当天 13 条消息）
  WHEN 执行 `--since-activity 2026-12-26`
  THEN 该会话出现在导出结果里（现行 `--since 2026-12-26` 选不到 ⇒ 这 13 条当天消息全部丢失）
- GIVEN 一个 2026-12-25 创建、2026-12-26 活动的会话（当天 404 条消息）
  WHEN 执行 `--since-activity 2026-12-26`
  THEN 其当天的消息全部出现在导出结果（现行 `--since` 一条都拿不到）
- GIVEN 真库与窗口 2026-12-26
  WHEN 统计导出结果里 `ts` 落在该日的消息
  THEN 覆盖真库该日 `session_message` 的**全部**（现行口径只覆盖 69.4%）
- GIVEN 一个 `time_updated` 被改名/归档类活动 bump、但窗口内没有任何消息的会话
  WHEN 执行 `--since-activity`
  THEN 该会话**不被选中**（`time_updated` 只作排序键）
- GIVEN 库中 `session_v2` 缺 `time_updated` 列（既有 bats 夹具即如此）
  WHEN 执行 `--since-activity`
  THEN 退出码 0、不出现「会话库读取失败」，并用消息时间判活动 + stderr 提示回落
- GIVEN 一个 V1-only 会话（只有 `session` / `message` / `part` 表）
  WHEN 执行 `--since-activity <窗口>`
  THEN 该会话在窗口内有消息时同样被选中（不得打回上一稿刚修好的 V1 发现性）
- GIVEN `--since <窗口>` 且存在「窗口内有消息但被创建时间筛掉」的会话
  WHEN 执行导出
  THEN stderr 出现漏数据提示（含数量），输出与退出码不变
- GIVEN 满足「窗口内活动」的会话数超过上限
  WHEN 执行导出
  THEN 按 `activity_ts` 截断（不是按创建时间），并在 stderr 告警丢了几个候选会话

## 技术约束

- MUST 入选判据 = 「该会话**存在**窗口内的消息」（V1 用 `message.time_created`）；MUST NOT 用创建时间口径冒充活动时间口径。
- MUST `time_updated` 只作**排序键**，不得作为入选的唯一依据（非消息活动 bump 不构成入选）。
- MUST `--since-activity` 路径：先筛后截，排序键 = `activity_ts`（倒序）；`--since` 路径的候选顺序 / 截断 / 排序**保持现状**。
- MUST 窗口下界 = **本地时区**当日 00:00:00 的 epoch ms（与 `iso()`（`:73-76`，`datetime.fromtimestamp`）同口径）。
- MUST 非法 `--since-activity` 值（`2026-13-99` / `2026/12/26` / 空串）由 argparse 显式报错 + **非零退出**（不静默得空集）。
- MUST 缺 `time_updated` 列（或其值为 0 / NULL）时不得崩：按可用信号回落（`max(message.time_created)`）并在 stderr 提示。
- MUST 截断发生时 stderr 打印固定句式「候选 N 个，按上限 M 截断，丢弃 K 个」（三个数字齐全），**退出码 0**（截断是上限生效的正常结果，不是错误）。
- MUST `--since` 路径的漏数据提示**不改输出内容、不改退出码**。
- MUST 保持导出器**只读**（不写会话库）且**幂等**（同输入两次输出逐字节一致）。
- MUST NOT 改 `--since` 的既有语义（按创建时间）—— 破坏性变更须另立提案（backlog：session-export-since-semantics-change）。
- MUST NOT 让 `--session` 显式指定的会话被任何窗口过滤掉。
- SHOULD 活动判定用一次性聚合查询（`group by session_id` 取 `max(time_created)`）⇒ 走
  `session_message(session_id, time_created, id)` 索引，避免逐会话相关子查询。

## Why

这是**静默漏数据**：导出器不报错、不告警、退出码 0，只是少了当天三成的消息。

下游全部以「导出内容 ≈ 当天发生的事」为前提（近似 —— 整会话导出意味着窗口前的旧消息也在里面，
这是 `mine_lessons.py`「整会话上下文」前提的代价）—— 7 个检测器扫的是导出结果，候选来自检测器，
判据来自候选。于是那三成消息里的错误**根本进不了候选池，也进不了 bats 判据**，
真实事故被系统性地排除在复盘之外，而**没有任何红灯提示**。
姊妹稿 `fix-session-lesson-mining-export-schema-drift` 修的是同一条流水线的上一处口径缺陷
（形状按「库」判而非按「会话」判），本稿修的是下一处（时间窗按「创建」判而非按「活动」判）。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| A（推荐）新增 `--since-activity` + 修正截断顺序 + `--since` 路径漏数据提示 | 活动口径选会话；先筛后截；`--max-sessions` 可配；截断告警；旧 `--since` 路径在漏数据时打提示 | **推荐**：不动既有 `--since` 的**筛选语义**（`SKILL.md` P1 示例与既有 automation 都不回归），却同时做到「新口径可选」与「旧口径不再静默」；会话级活动筛选已覆盖 issue 的全部诉求（31% 的漏检全部来自「当天仍活动的旧会话」）；改动面 = 1 个只读脚本 + 夹具 + 1 条 bats + 2 份文档 |
| B 直接改 `--since` 语义为活动时间 | `--since` 一律按活动时间筛 | 拒绝：破坏性。`--since` 的文档语义就是「该日期之后的**会话**」，`SKILL.md` P1 段落与既有调用方都按创建时间理解；改语义须同步改文档与所有调用方，风险与收益不匹配 |
| C 消息级时间窗（导出后按行 `ts` 裁剪） | 导出会话后，再按行时间裁窗口 | 拒绝：会把「一次导出 = 一批会话」的语义变成「一批消息片段」，跨天会话的前半段上下文被裁掉，反而伤害 `mine_lessons.py` 的「整会话上下文」前提；且需二次扫描导出结果 |

**推荐 A。**

### 具体动作

1. `session_export.py`：
   - 新增 `--since-activity`（YYYY-MM-DD，argparse 校验格式）；新增 `--max-sessions`（默认 500，`0` = 不截断）；
   - 活动口径：一次性聚合 `max(session_message.time_created) group by session_id`（V1 同理），
     与 `session_v2.time_updated` 合成 `activity_ts`（缺列 / 值为 0 / NULL 时回落）；
   - 候选选取：`--since-activity` 路径 = **先按「窗口内有消息」筛 → 按 `activity_ts` 倒序 → 截断**；
     `--since` 路径的顺序 / 截断**保持现状**；
   - 截断时 stderr 打印「候选 N 个，按上限 M 截断，丢弃 K 个」，退出码不变；
   - `--since` 路径：若候选集合中存在「窗口内有消息、但创建时间早于窗口」的会话 ⇒ stderr 打印漏数据提示（含数量），
     **输出与退出码不变**；
   - 空选会话 / 非法日期 ⇒ 文案含 `--since-activity`，非零退出（沿用 `:337` 的 `sys.exit` 风格）。
2. 夹具 + bats：新增 4 类夹具 —— 跨天会话（含缺 `time_updated` 列的变体）、非消息活动 bump 会话、
   V1-only 会话、有列但值人为不同于消息时间的会话 ⇒ 覆盖 AC-1 / AC-2 / AC-3。
3. 真库冒烟用例：经 `--db` / `OPENCODE_DB` 定位真库（不硬编码路径），断言「窗口内有消息的会话全部被选中」
   （关系式，导出前后各算一次取交集）；真库缺失时显式 skip + 原因（硬约束 #4：skip ≠ pass）。
4. `SKILL.md` / `README.md`：写明两个 `--since*` 的口径差异、组合语义表、截断告警含义、
   `--list` 仍按创建时间（并提示不要用 `--list` 找活动候选）；`SKILL.md` P1 段落给出 `--since-activity` 用法示例。

## Capabilities

- **MUST**：导出器提供按**会话活动时间**筛选会话的选项（`--since-activity`），能选到「窗口之前创建、
  窗口内仍在活动」的会话（含 V1-only 会话）。
- **MUST**：入选判据只认「窗口内有消息」；`time_updated` 仅作排序键。
- **MUST**：候选截断发生在筛选之后（`--since-activity` 路径），排序键 = `activity_ts`；上限可配置，`0` = 不截断。
- **MUST**：缺 `time_updated` 列 / 值为 0 / NULL 的库不崩，按可用信号回落并提示。
- **MUST**：截断发生时 stderr 告警（含确切数量），不静默丢候选会话。
- **MUST**：旧 `--since` 路径在漏数据时给出 stderr 提示（输出与退出码不变）。
- **MUST**：导出器保持只读且幂等（同输入两次输出逐字节一致）。
- **MUST NOT**：以创建时间口径冒充活动时间口径（那正是本稿要修的缺陷）。
- **MUST NOT**：在未告知的情况下截断候选会话集合。
- **MUST NOT**：用 `--session` 显式指定的会话被窗口过滤掉。
- **MUST NOT**：修改会话库。

## Impact

- **触及**：`skills/session-lesson-mining/scripts/session_export.py`、
  `skills/session-lesson-mining/scripts/selftest.sh`（夹具）、`tests/integration/test_session_lesson_mining.bats`、
  `skills/session-lesson-mining/SKILL.md`、`skills/session-lesson-mining/README.md`（共 5 个文件）。
- **风险**：中低 —— 纯只读导出器 + 夹具 + 一条 bats；但 `list_sessions()` 是 `--list` / `--last` / `--since`
  **三路共用入口**（`:324` / `:330`），新增字段与候选排序会波及 `--list` 输出与 `--last N` 的选取顺序
  ⇒ AC-5 用基线脚本做逐字节对照把住回归。
- **下游（待立项）**：`lesson-mining-daily` automation（在 `~/.config/opencode` 侧，不在本仓）只有切到
  `--since-activity` 才吃得到完整修复 ⇒ **登记位置**：本稿 Impact 本节（立项条件 = 本稿落地 + 用户在
  `~/.config/opencode` 侧改 automation）；**本稿不另建第二篇提案**（提案池不出现幽灵行），是否单独立项由主会话裁决。
  在此之前，AC-8 的 stderr 提示保证旧路径**至少不再静默**。
- **关联**：`skills/session-lesson-mining/SKILL.md` 五条硬约束（尤其 #4「skip ≠ pass」、
  #5「判据不得自我满足」）—— 真库冒烟用例必须 skip + 写原因，不得把「没跑」记成「通过」；
  夹具的 `time_updated` 必须取**人为给定值**，不得由实现自填成 `max(msg.time_created)`（否则等式由构造保证 ⇒ 假绿）。

## Acceptance

- [ ] **AC-1**（夹具：跨天会话 + V1-only）构造夹具：会话 A 创建于窗口前、消息落在窗口内；会话 B 创建于窗口内、消息落在窗口内；会话 V 为 V1-only（只有 `session`/`message`/`part`）且窗口内有消息 ⇒ `--since-activity <窗口>` 退出码 0，导出结果**包含 A、B、V**；同一夹具下 `--since <窗口>` 的输出**只含 B**（A 被创建时间筛掉）⇒ 两个选项给出不同会话集合。
- [ ] **AC-2**（入选判据）夹具内加会话 C：`session_v2.time_updated` 被更新到窗口内、但窗口内**没有任何** `session_message`（模拟改名 / 归档 bump）⇒ `--since-activity <窗口>` **不选** C。
- [ ] **AC-3**（缺列回落 + 排序键不自我满足）在「有 `time_updated` 列」的等价夹具里，该列取值**人为设为与消息时间不同的值**（不得由实现自填成 `max(msg.time_created)`）⇒ 有列库与缺列库选中的会话集合**一致**；缺列库的 stderr 出现「回落」提示；且排序键取 `activity_ts` 而非创建时间。
- [ ] **AC-4**（真库复现 · 关系式）对着真 `opencode.db`（经 `--db` / `OPENCODE_DB`，**不硬编码路径**）执行 `--since-activity <窗口>`：导出前后各算一次 S = {`turns>0` 且窗口内有 `session_message` 的会话}，取两次 S 的交集 ⇒ 导出选中的会话集合 **⊇** 交集中的 S（现行 `--since <窗口>` 会漏掉其中全部跨天会话）。真库缺失 ⇒ 显式 skip + 原因，**不**记为 pass。**本条在 CI 中恒 skip ⇒ 判别力在 AC-1 / AC-2 / AC-3 的夹具上。**
- [ ] **AC-5**（不回归 · 可跑）在固定夹具上取基线脚本 `git show <base>:skills/session-lesson-mining/scripts/session_export.py`，对同一夹具执行 `--since` / `--list` / `--last N`，输出与基线脚本**逐字节一致**（`cmp`）；既有 bats 用例（含 `--since 1970-01-01` 的 V1-only 会话用例、`session_part` 分离表用例、只读 / 幂等用例）全部仍绿。
- [ ] **AC-6**（组合语义）① `--session <id>` 显式指定 ⇒ **不过窗**（与修前一致）；② `--since W1` + `--since-activity W2` 同给 ⇒ 取**交集**；③ `--last N` + `--max-sessions M` 同给 ⇒ 上限 = `min(N, M)`；④ `--last N --since-activity W` ⇒ 先按活动口径筛、再取 `activity_ts` 最大的 N 个；⑤ `--max-sessions 0` ≡ **不截断**；⑥ `--since-activity 1970-01-01` ≡ **不限窗口**（全量等价）。
- [ ] **AC-7**（截断告警可机判）候选数 > 上限时 stderr 含固定句式「候选 N 个，按上限 M 截断，丢弃 K 个」（N / M / K 三个数字齐全）且**退出码 0**；候选数 ≤ 上限时 stderr **不含**该句式。
- [ ] **AC-8**（静默漏数据止血）`--since <窗口>` 路径下，存在「窗口内有消息但被创建时间筛掉」的会话时 ⇒ stderr 出现漏数据提示（含被漏会话数与消息数），且**导出输出逐字节不变、退出码不变**；不存在时不打印该提示。
- [ ] **AC-9**（坏输入不静默）`--since-activity 2026-13-99` / `2026/12/26` / 空串 ⇒ argparse 显式报错 + **非零退出**（不得静默得空集）；窗口内无任何会话 ⇒ stderr 文案含 `--since-activity` 字样 + **非零退出**（对齐现有 `:337` 风格）。
- [ ] **AC-10**（时区 + 只读 + 幂等）窗口下界 = **本地时区**当日 00:00:00（与 `iso()` 同口径 ⇒ 跨时区机器上不得偏移 8 小时）；导出前后会话库文件**字节不变**；同输入两次导出输出**逐字节一致**。
- [ ] **AC-11**（文档）`SKILL.md` 与 `README.md` 写明 `--since`（按创建时间）与 `--since-activity`（按活动时间）的口径差异、组合语义表、截断告警含义，以及「`--list` 仍按创建时间，不要用 `--list` 找活动候选」；`SKILL.md` 的 P1 导出段落给出 `--since-activity` 的用法示例。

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
