---
优先级: P1
priority: P1
来源: "2026-12-27 会话记录复盘实测：events.jsonl 与 sessions.json/sessions.archive.json 两面终态漂移（105 终态 vs 23 条 completed 事件，缺 82 条）；stage_verify 53% 无父；.rddf/state/ 入库与判别力快照路径冲突"
阶段: phase-4
分类: 质量门
类型: bugfix
状态: "已批准（2026-12-27 · planner 审查通过 + 修订（metis 1 轮：P0 5 条全采纳、P1 5 条全采纳、P2 2 条采纳 1 条转 backlog）· metis 真审查 1 轮）"
生成时间: 2026-12-27
主题: 状态快照/worktree 垃圾清理
依赖: 无
roadmap_ref:
  project_id: 状态快照/worktree 垃圾清理
  phase: phase-4
---

# fix-rddf-session-phase-lifecycle-consistency

**主题**: 状态快照/worktree 垃圾清理
**副题**: 事件面与状态面讲同一个故事，阶段生命周期要有终态

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-27）

metis 提 18 条（6 P0 / 5 P1 / 7 P2），**全部核实后逐条应答**（核实方式：读代码 + 本机跑数）：

| # | metis 发现 | 核实 | 处置 |
|---|---|---|---|
| P0-1 | 「漂移 2（synthesizer 把已终态阶段显示成进行中）」与代码不符 —— `_active_stage_x_children()`（`_lib/workflow_synthesizer.py:408-432`）只收 `state=="active"`；既有测试 `tests/unit/test_workflow_synthesizer_events.py:133` 断言终态-only ⇒ `child_progress == ()` | **属实**（已读代码与测试） | **采纳**：原漂移 2 与 AC-6 **删除**，不改为「改 `_active_stage_x_children` 语义」。真实影响改写为「事件回放漏记终态」（见漂移 2） |
| P0-2 | 计数漏了 `sessions.archive.json` —— 原稿拿「事件面 23 completed vs 状态面 10 completed」对比是苹果比橘子 | **属实**：`sessions.json` 47（10 completed/37 orphaned）+ `sessions.archive.json` 58（48 completed/8 orphaned/2 abandoned） | **采纳**：数字全部改为「状态面终态全集 105（58 completed/45 orphaned/2 abandoned） vs 事件面 23 completed ⇒ 缺 82 条」，AC-4 的核对范围同时读 archive |
| P0-3 | AC-3「本机重放后差 ≤ 当前在跑会话数」不可满足 —— 本机 `active=0` ⇒ `check_heartbeat_timeouts` 无对象、差仍 29 | **属实**（`sessions.json` active=0 已实测） | **采纳**：**删除该 AC**，改为对 `tests/fixtures/` 夹具的纯函数断言；不重放本机运行态 |
| P0-4 | 终态全集含 `failed`/`abandoned`（`_types.py:70-71`），且 `abandon()`（`_commands.py:527-544`）与 `update_session_status()`（`:352-377`）当前都不落事件 ⇒ 「两面终态一致」口径不自洽 | **属实**（已读 `_types.py` 与两个命令） | **采纳**：Capabilities 与 AC-4 覆盖**四种**终态（completed/failed/abandoned/orphaned）；并把「`abandon()` 不落事件」纳入 In Scope |
| P0-5 | 稿 2 检测器定义不闭合 / `handoff_churn` 数据源错（handoff_* 是 tool 不是 skill）/ `phase_retry` 无窗口阈值 | **属实**（会话库实测 `handoff_dispatch` 94、`handoff_resume` 45、`handoff_save` 45 全是 tool 行） | **采纳**：该条针对稿 2，已在稿 2 修订（砍 `skill_precondition_miss` 至 4 个检测器、改 tool 数据源、给 `--window-hours` 阈值） |
| P1-7 | 稿 1 `list_sessions()` 按库判定 ⇒ V1-only 会话不可发现；`:304` 全局单一 `gen` ⇒ 单次命令混形状无 AC | **属实**（已读 `session_export.py:62-107` / `:304`） | **采纳**：稿 1 新增发现性 AC + 混合批次 AC |
| P1-8 | 稿 1 AC-1/AC-2/AC-5 未钉死（"任一近期"无定义、"与修前一致"无数字、缺去重键） | 属实 | **采纳**：AC-1 改可执行选择规则、AC-2 钉 `ses_df1a2ace3ffeT461zmSDEt8mxf`=95 行、补 `session_part` 真实列名与去重键 |
| P1-9 | 稿 1 AC-4 硬编码路径、选择"最近一个会话" flaky | 属实 | **采纳**：改用 `--db` / `OPENCODE_DB`，选择规则改「最新含 `session_part` 行的会话」，CI 无真库 ⇒ 预期 skip |
| P1-10 | 稿 1 缺「静默空转不得通过」的 AC | 属实 | **采纳**：稿 1 新增 AC（导出 0 行 ⇒ 非零退出/stderr 告警） |
| P1-11 | 稿 1 缺只读+幂等 AC；AC-5 缺 `status`/error 文本断言 | 属实 | **采纳**：稿 1 新增两条 AC，AC-5 补 status/error 断言 |
| P1-12 | 稿 3 缺 `readonly=True` 不写事件 / 事件写失败不阻断 / 幂等构造平凡通过 / 补发事件缺 `owner_opencode_session_id` | 属实（`_commands.py:466-507` 的 `readonly` 分支、`events_log.py:160-168` 的 owner 字段） | **采纳**：新增 4 条 AC，幂等构造改为「预置已有 `phase_completed` ⇒ 再触发超时不得追加第二条」 |
| P1-13 | 稿 2 AC-4 的 grep 会被 SKILL.md 自身文案命中（假阳性） | 属实 | **采纳**：稿 2 AC-4 改为「源码断言无写路径 + 运行前后 `.rddf/improvements/` 目录清单对比」 |
| P2-15 | fixtures 需脱敏声明（只含结构字段，不含正文/绝对路径） | 属实 | **采纳**：新增 AC（片段只含 `session_id`/`kind`/`ts`/`state`/`end_reason`） |
| P2-16 | 「需单独立项」这类措辞没有载体 | 属实 | **采纳**：改写为显式 backlog 登记口径 |
| P2-17 | 稿 1 主题挂在已 done 的 feature 上 | 属实（全部 roadmap feature 均 done） | **不修**：这是 roadmap 自身陈旧，非本稿范围；已在交付汇报中记录 |
| P2-18 | 「两面终态一致」宜做成 doctor 巡检面，否则下次漂移仍靠人肉发现 | 合理 | **采纳（部分）**：本稿新增 AC-7 —— 提供可机判的核对函数与 doctor 巡检面**由稿 2 的流程信号检测器承担**（避免两稿互抢） |
| 隐藏意图 | 「不要让假绿再发生」「下次别再靠人肉复盘」「证据要可复现」 | —— | **采纳**：新增 AC-3（空转必须失败）、AC-8（证据固化到夹具+review）、依赖关系改为显式声明 |

## 架构依据

`rddf-session` 的阶段生命周期在**两个面**各落一份记录：

| 面 | 文件 | 谁写 | 记录什么 |
|---|---|---|---|
| 状态面 | `.rddf/state/sessions.json`（活跃）+ `.rddf/state/sessions.archive.json`（归档） | `RddfSessionCoordinator`（`_commands.py`） | `session_id` / `kind` / `state` / `end_reason` / `parent_session_id` / `owner_opencode_session_id` |
| 事件面 | `.rddf/state/events.jsonl` | `rddf_session_hooks.sh`（entry/close） | `phase_started` / `phase_completed` / `phase_heartbeat` 事件 |

2026-12-27 实测两个面**不一致**，且不一致是系统性的。

### 漂移 1 —— 终态转换只改状态面，不落事件（主因）

`skills/rddf-session/scripts/rddf_session_pkg/_commands.py:466` 的 `check_heartbeat_timeouts()`
把超时会话置为终态时：

```python
s["state"] = "orphaned"
s["ended_at"] = _now()
s["end_reason"] = "heartbeat-timeout"
```

**只改状态面**，不向 `events.jsonl` 补 `phase_completed`。
同样只改状态面、不落事件的还有两条入边：
`abandon()`（`_commands.py:527-544`，置 `abandoned` + `end_reason="user-abandoned"`）与
`update_session_status()`（`:352-377`，置 `failed` 等）。
⇒ **四条终态入边里，只有 close hook（`rddf_session_hooks.sh:553-566`）落事件。**

本机三面实测：

| 面 | 口径 | 值 |
|---|---|---|
| 状态面 | `sessions.json` | 47 条：completed 10 / orphaned 37 |
| 状态面 | `sessions.archive.json` | 58 条：completed 48 / orphaned 8 / abandoned 2 |
| 状态面 | **终态全集** | **105 条：completed 58 / orphaned 45 / abandoned 2** |
| 事件面 | `events.jsonl` `phase_started`（唯一 session_id） | **52** |
| 事件面 | `events.jsonl` `phase_completed`（唯一 session_id） | **23** |
| 缺口 | 状态面终态 − 事件面 completed | **82 条终态从未落事件** |

### 漂移 2 —— 事件回放漏记终态（用户可见）

> ⚠ **原草稿在此处曾断言「已终态阶段在 synthesizer 里显示成进行中 N/M」—— 该断言不成立，已删除。**
> 事实：`_active_stage_x_children()`（`_lib/workflow_synthesizer.py:408-432`）只收 `state=="active"` 的子阶段，
> 既有测试 `tests/unit/test_workflow_synthesizer_events.py:133` 明确断言「终态-only ⇒ `child_progress == ()`」
> ⇒ 孤儿阶段**根本不会**进入 `ChildProgress`，`detail`（`:528`，`f"{kind} 完成 {completed}/{started}"`）
> 也就不会把终态显示成进行中。**本稿不改 `_active_stage_x_children` 的语义。**

真实的用户可见影响在**事件回放**面 —— `events.jsonl` 的消费者：

| 消费者 | 读法 | 受影响 |
|---|---|---|
| `_lib/cli/session_show_cmd.py` | `rddf session show --events` 历史回放 | **受影响**（漏 82 条终态） |
| `_lib/cli/sessions_cmd.py:259` | `rddf session` 历史回放 | 受影响 |
| `_lib/cli/monitor_cmd.py:156` | `rddf monitor` 事件流 | 受影响 |
| `_lib/workflow_synthesizer.py` | child progress（仅 active 子阶段） | **不受影响** |

本机实测 `python3 -m _lib.cli session show --events` 的尾部：最后 8 条事件是**连续的 `phase_started`
且无配对 `phase_completed`**（`rds_e5e8807e5c0c` / `rds_c9ec25931f67` / `rds_314ec0e24af6` /
`rds_640b01b97f25` / `rds_b8b89699db5b` / `rds_55ab143afe0a` / `rds_f9d05c2d7d07` 等）
⇒ 用户看到的历史里，**多数阶段是"开始了但没结束"，而且永远不会被补上完成事件**。

另有 4 条 `phase_completed` **无对应 `phase_started`**（3 条来自 2026-09-24 的
`my-eci-group-poc_1311842`，1 条 2026-11-29）⇒ 事件文件本身被重置/覆盖过，
**缺失的 82 条终态无法从现存数据回溯重建** ⇒ 本稿只保证**今后**两面不再漂移。

### 漂移 3 —— `stage_verify` 静默缺父

`rddf_session_hooks.sh` 的父链路映射是 `stage_verify → stage_builder`，父查找限定
「同 owner + `state=='active'`」。父不存在时 `parent_id = None`，**不报错、不标注**。
实测 15 个 `stage_verify` 里 **8 个 `parent_session_id` 为空**（53%）——
其中 6 个的父 builder 阶段本身就是悬空的（`rds_413152a0d154` / `rds_6e4b58989099` 等）。

### 冲突 4 —— `.rddf/state/` 不入库 ⇒ 流程类判据没有「修复前快照」

`.gitignore:10` 把 `.rddf/state/` 整体排除。而 `session-lesson-mining` 的 SKILL.md P4
「判别力反证」要求：**用 `git archive` 导出修复前的快照跑判据，必须红**。
对**代码**类判据成立，对**流程状态**类判据不成立 —— 事件流根本不在 git 历史里。
⇒ 判别力反例必须以**有界片段**（只含结构字段）入库，而非整份 state。

## 范围

- **In Scope**:
  - 四条终态入边（`check_heartbeat_timeouts` 的 orphaned、`abandon()` 的 abandoned、
    `update_session_status()` 的 failed、以及既有 close hook）在**进入终态时**向 `events.jsonl`
    补一条 `phase_completed`（带 `end_reason` 与 `owner_opencode_session_id`），保证两面终态一致且**幂等**。
  - `stage_verify` 父缺失时**显式记录**（事件上下文 `parent_missing` + 可见输出），不再静默 `parent=None`。
  - 提供**可机判的两面一致性核对函数**（输入 = 一个 state 目录，输出 = 逐 session 的
    「状态面终态 ⇔ 事件面有无 phase_completed」对照），供测试与后续巡检复用。
  - 明确 `.rddf/state/` **维持 gitignore**；流程类判据的判别力反例改走
    `tests/fixtures/` 下的**有界片段**（只含结构字段）。
- **Out Scope**:
  - **不改** `_active_stage_x_children()` 的语义（不存在「终态被显示成进行中」这个问题，见漂移 2 的更正框）。
  - **不改** `events.jsonl` 为 `sessions.json` 的派生视图（会波及全部读点），已登记 backlog：
    `另案（backlog：events-as-derived-view）`。
  - 不把 `.rddf/state/` 整体入库。
  - 不回溯补齐缺失的 82 条历史终态事件（无法重建，见漂移 2）。
  - 不改变 `stage_verify` 的既有语义（父缺失走**标注**，不改成**拒绝**）。
  - 不负责 doctor 巡检面本身（由 `add-workflow-process-lesson-mining` 的流程信号检测器承担）。

## 关键场景

- GIVEN 一个 `state=='active'` 的 stage 会话且心跳超时
  WHEN `check_heartbeat_timeouts()` 执行
  THEN 状态面置 `orphaned` + `end_reason='heartbeat-timeout'`，**且**事件面新增一条
  `phase_completed`（同 `session_id`，context 含 `owner_opencode_session_id`）
- GIVEN 一个已存在 `phase_completed` 事件的 session_id
  WHEN 该会话再次因超时被回收
  THEN 事件面**不**追加第二条 `phase_completed`（幂等）
- GIVEN `check_heartbeat_timeouts(readonly=True)`（`scan-state.sh` 路径）
  WHEN 执行
  THEN **不**写 `events.jsonl`，**不**改 `sessions.json`（只报告）
- GIVEN 一个 `stage_verify` 阶段且同 owner 无 active 的 `stage_builder`
  WHEN 阶段启动
  THEN 事件上下文含 `parent_missing: true`，且有可见输出说明父缺失
- GIVEN 一个 state 目录（`sessions.json` + `sessions.archive.json` + `events.jsonl`）
  WHEN 运行两面一致性核对函数
  THEN 逐 session 输出「状态面终态 ⇔ 事件面有无 `phase_completed`」对照，缺项可数

## 技术约束

- MUST 状态面与事件面对同一 session 的终态**一致**（四种终态：`completed` / `failed` / `abandoned` / `orphaned`）。
- MUST 补发的 `phase_completed` **幂等**（同一 `session_id` 只落一条；重复调用不重复写）。
- MUST 补发事件的 context 含 `session_id` / `kind` / `owner_opencode_session_id` / `end_reason`。
- MUST `readonly=True` 路径不写任何文件。
- MUST 事件写入失败**不阻断**状态面写入（事件面是 best-effort，见 `rddf_session_hooks.sh` 既有约定）。
- MUST NOT 让 `.rddf/state/` 进入 git（维持 `.gitignore` 现状）。
- MUST NOT 用内存态/当前态自证判别力 —— 判别力反证必须落到**有界、可入库**的反例片段。
- MUST NOT 改变 `stage_verify` 的既有语义（父缺失只标注，不拒绝）。
- SHOULD 补发事件写入不得与状态面写入形成锁序死锁（`_store.with_file_lock` 内调用
  `EventsLog.append_event` 会取另一把锁）。
- SHOULD 夹具片段只含结构字段（`session_id` / `kind` / `ts` / `state` / `end_reason`），不含会话正文与绝对路径。

## 验收标准

见 `## Acceptance`（可勾选验收判据，10 条）。

## Why

事件面与状态面讲两个故事，而事件面是**流程信号检测器的唯一数据源** ——
数据源本身不可信，检测器就不可能可信；事件回放漏记 82 条终态，用户看到的历史里
多数阶段「开始了但没结束」，且永远不会补齐。

本仓 objective `objective-v4-state-surface-consistency`（P0 / active）正指向这类漂移：
「状态面可信性续期 —— v4 迁移后的读取面、陈旧数据与巡检信噪比」。
本稿是这个 objective 下**最小可机判**的一步：两面终态一致。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| A（推荐）终态入边补事件 + 显式标注 + 维持 gitignore（反例片段入 fixtures） | 四条终态入边补 `phase_completed`；verify 缺父显式标注；提供两面一致性核对函数；`.rddf/state/` 不入库，判别力走 `tests/fixtures/` 有界片段 | 推荐：改动集中在事件写入点，判别力路径不依赖改 gitignore 契约 |
| B `events.jsonl` 改为 `sessions.json` 的派生视图 | 事件面彻底单源，消除两面漂移的根本 | 拒绝：monitor / session_show / sessions / synthesizer 全部读点都要改，改动面与回归风险远超本稿；已登记 backlog `另案（backlog：events-as-derived-view）` |
| C `.rddf/state/` 入库 | 让 git 历史含事件流，`git archive` 快照路径可用 | 拒绝：与 `.gitignore` 的 runtime-only 契约冲突；state 是并发写的运行态，入库会带来噪声与写冲突 |

**推荐 A。**

### 具体动作

1. `_commands.py`：把「进入终态 ⇒ 落 `phase_completed`」抽成一个共用入口
   （`check_heartbeat_timeouts` / `abandon()` / `update_session_status()` 三条入边都走它），
   事件 context 带 `session_id` / `kind` / `owner_opencode_session_id` / `end_reason`；
   写前检查该 `session_id` 是否已有 `phase_completed`（幂等）；`readonly=True` 路径完全跳过写。
2. `rddf_session_hooks.sh`：父查找为空时，在 `phase_started` 事件上下文加 `parent_missing: true`
   并输出一行可见提示（父 kind 缺失说明）。
3. 新增两面一致性核对函数（建议落 `_lib/rddf_session_consistency.py`）：
   输入 state 目录，输出逐 session 的「状态面终态 ⇔ 事件面有无 `phase_completed`」对照 + 缺项计数。
4. `tests/fixtures/`：新增**有界**的真实事件片段（只含结构字段），含「悬空 stage」「缺父 verify」
   「已终态但无事件」三类最小样本；片段文件头注明截取来源与日期。
5. `skills/session-lesson-mining/SKILL.md` P4 补一句：流程状态类判据的判别力走 `tests/fixtures/`
   片段，**不**依赖 `git archive` 快照（`.rddf/state/` 不入库）。

## Capabilities

- **MUST**：四种终态（`completed` / `failed` / `abandoned` / `orphaned`）在状态面与事件面**一致**。
- **MUST**：补发的 `phase_completed` 幂等（重复执行不重复写）。
- **MUST**：`readonly=True` 路径零写。
- **MUST**：事件写入失败不阻断状态面写入。
- **MUST NOT**：把 `.rddf/state/` 入库。
- **MUST NOT**：让已终态阶段出现在 `ChildProgress` 里（`_active_stage_x_children` 语义不变）。
- **MUST NOT**：静默地把 `stage_verify` 的缺父降级为 `parent=None`（必须可标注）。
- **SHOULD**：`stage_verify` 父缺失走**标注**而非**拒绝**（不改变既有语义）。

## Impact

- **触及**：`skills/rddf-session/scripts/rddf_session_pkg/_commands.py`、
  `skills/rddf-session/scripts/rddf_session_hooks.sh`、
  `_lib/rddf_session_consistency.py`（新增）、
  `tests/fixtures/`（新增有界片段）、`skills/session-lesson-mining/SKILL.md`（P4 判别力路径补注）。
- **风险**：中 —— 改的是状态面写入路径；须保证幂等、`readonly` 零写、事件写失败不阻断状态写入。
- **下游**：`add-workflow-process-lesson-mining` 的流程信号检测器依赖本稿的两面一致与判别力载体；
  本稿**不**拥有 `tests/fixtures/` 的流程片段（唯一所有者是稿 2），本稿只放**本稿专用**的一致性核对夹具。
- **关联**：objective `objective-v4-state-surface-consistency`；ADR-0017（rddf-session）、
  ADR-0064（会话分层契约）。

## Acceptance

- [ ] **AC-1** 四条终态入边（`check_heartbeat_timeouts` → orphaned、`abandon()` → abandoned、`update_session_status()` → failed、close hook → completed）在进入终态时**都**向 `events.jsonl` 落一条 `phase_completed`，context 含 `session_id` / `kind` / `owner_opencode_session_id` / `end_reason`
- [ ] **AC-2** 幂等构造：预置一条该 `session_id` 的 `phase_completed` 事件后触发超时回收 ⇒ `events.jsonl` 中该 `session_id` 的 `phase_completed` **仍为 1 条**（不得追加第二条）
- [ ] **AC-3** `check_heartbeat_timeouts(readonly=True)` 执行后，`events.jsonl` 与 `sessions.json` 的**字节内容均不变**
- [ ] **AC-4** 事件写入失败（如 `events.jsonl` 目录不可写）时，状态面**仍**落 orphaned、命令**不**抛错、退出码为 0
- [ ] **AC-5** 两面一致性核对函数在 `tests/fixtures/` 的一致性夹具上：终态 session 数 == 有 `phase_completed` 的 session 数（夹具构造即满足）；在**历史存量**上跑则如实报告缺项数（本机基线 82），**不**声称已修复历史
- [ ] **AC-6** `stage_verify` 阶段在父 builder 缺失时，`phase_started` 事件 context 含 `parent_missing: true`（字段名固定），且 stdout 有可见提示；不再静默 `parent=None`
- [ ] **AC-7** 存在**可机判**的两面一致性核对入口（函数或 CLI），输入 state 目录、输出逐 session 对照 + 缺项计数，可被单测直接调用
- [ ] **AC-8** `tests/fixtures/` 中的流程片段只含结构字段（`session_id` / `kind` / `ts` / `state` / `end_reason`），**不含**会话正文、命令与绝对路径；文件头注明截取来源与日期
- [ ] **AC-9** `.rddf/state/` 仍在 `.gitignore` 中（`git check-ignore .rddf/state/events.jsonl` 命中）；`skills/session-lesson-mining/SKILL.md` 的 P4 已写明流程状态类判据的判别力走 `tests/fixtures/` 片段而非 `git archive` 快照
- [ ] **AC-10** 本稿**不**引入 `ChildProgress` 语义变更：既有测试 `tests/unit/test_workflow_synthesizer_events.py` **未经修改**仍全绿
