---
优先级: P3
来源: 2026-12-16 change `cleanup-rddf-session-residue` Out Scope 登记（ADR-0064「后果/代价」段 + change-1 proposal 后续挂点表）
阶段: phase-4
分类: ux
类型: feat
状态: "✅ **已完成并归档**（2026-12-23 归档） · 原记录：已批准（2026-12-22 · planner 审查通过 + 修订（metis 1 轮全采纳：合并 AC 段 / 只读派生方案 / 可机判 AC；批准时修 AC-1/AC-4 冲突：pair.json 缺失不再算 stale 信号，与 fail-open 一致）· metis 真审查 1 轮）"
主题: delegate 会话生命周期
依赖: ADR-0064
roadmap_ref:
  project_id: delegate 会话生命周期
  phase: phase-4
---

# add-delegate-session-leak-visibility

**主题**: delegate 会话生命周期

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 3 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **双 AC 段**：文件同时有 `## Acceptance`（3 条）与 `## 验收标准`（2 条）且不一致；`parse_acs` 只读第一个匹配 heading（`protocol.py:39-42,102-109`）⇒ 后 2 条对 verifier 不可见 | **采纳**：合并为唯一 `## Acceptance` + AC 全可机判 |
| M-2 **检测信号未选**：delegate 记录按 ADR-0064 D4 / `spec rddf-session:63,77` / V-7 **禁止**用心跳超时判死（`_commands.py:445-446` 直接 `continue`）；可选信号 = pair.json 占槽状态（`_SLOT_OCCUPYING_STATES`，`_commands.py:31`）或 `ledger.jsonl` 终端 outcome（`latest_delegate_outcome`，`_commands.py:127-161`） | **采纳**：选「只读派生」方案 + 钉死信号 + 显式排除心跳 |
| M-3 **AC-2「跳过/标记/清理之一」允许零改动满足**（现状 gc 对 delegate 就是跳过） | **采纳**：钉死一种行为（只报告不改 state）+ 禁止转 orphaned/删除 |
| M-4 **「可识别状态」未落输出契约**；`list` 表当前只有 `SESSION_ID/KIND/STATE/OWNER/CHANGES`（`sessions_cmd.py:158-167`），`show` 不打印 `execution_scope`（`:287-319`） | **采纳**：AC 给具体字段/列与取值（`effective_state: stale-delegate` / STATE 列 `STALE`） |
| M-5 **形态缺陷**：重复元数据行、缺 `依赖`、缺候选方案表 | **采纳**：删除重复行、补 `依赖: ADR-0064` 与方案表 |
| M-6 **「仍可恢复/仍活跃」无口径 + list 只读契约**：`sessions_cmd.py:30-36` 声明 list/show 只读；不得 mutating auto-mark | **采纳**：保持只读派生；AC 断「跑前后 sessions.json 字节不变」 |
| M-7 **缺 fail-open AC**：pair/ledger 缺失或损坏（本仓常态无 pair.json，ADR-0064:66）不得全判 stale | **采纳**：AC-4 补 fail-open |
| M-8 **缺 V-7 不回归 AC** | **采纳**：AC-3 钉 delegate 超时仍不转 orphaned |
| M-9 **缺可复现模拟方法 / 边界用例**：`RDDF_PAIR_FILE` / `RDDF_STATE_ROOT` override（`_commands.py:43-51`）；idle 残留 / pair active 长任务 / 缺失 pair / worktree stateRoot / 旧记录无 execution_scope（归一化默认 local，`_lib/session_normalize.py:30`）/ 坏 JSONL / 多 delegate 匹配 | **采纳**：AC-6 列边界用例 + 夹具路径 |
| M-10 **隐藏真实痛点**：残留 active 会拦 `create_session` / 误作 parent（`_commands.py:230-239,262-274`、`rddf_session_hooks.sh:421-424`）⇒ 本稿只做可见性 | **采纳**：Out of Scope 写明 + `另案（backlog：delegate-residue-session-blocking）` |
| M-11 **AI slop 风险**：新增持久 state 枚举（改 `sessions_schema.json:89` / `_types.py` / 消费方）过度；gc 自动标 orphaned 破 ADR-0064 D4/V-7 | **采纳**：拒绝两者（见候选方案表） |
| M-12 语料快照刷新 AC / 测试命令清单缺失 | **采纳**：AC-7 补全 |

## Why

`cleanup-rddf-session-residue` 收敛了 sessions.json / handoff / worktree / plan 等残留的可见性与清理，但明确不覆盖
「delegate 记录被 `kill -9` 后如何在 `rddf sessions list` / gc 中被发现」。

真实痛点（不只是「list 里少一行」）：

- delegate 记录被异常终止后仍是 `state: "active"`，且 **ADR-0064 D4 规定其**不受心跳超时约束
  （`_commands.py:442-446`：`execution_scope == "delegate"` 直接 `continue`；`openspec/specs/rddf-session/spec.md:63,77`；
  ADR-0064 V-7）⇒ 永不转 orphaned、永不进 `archive_history`（只处理 terminal，`:524-538`）⇒ 幽灵记录长期滞留。
- 它还会真实干扰系统：`create_session` 对同 kind 且不同 owner 的 active 记录直接 `ConflictError`
  （`_commands.py:229-239`），跨 kind 阶段单例检查（`:262-274`）也会被残留 active 拦下；
  entry hook 的 parent 查找按 `state="active"` 取（`rddf_session_hooks.sh:421-424`）可能把幽灵记录当 parent。
- 当前 `rddf sessions list` 看不到 delegate 相关字段（表头只有 `SESSION_ID/KIND/STATE/OWNER/CHANGES`，
  `sessions_cmd.py:158-167`；`show` 也不打印 `execution_scope`）⇒ 排障时盲区。

本稿**只做「可见性」（只读派生）**，不做状态机改造、不做自动回收。

## What Changes

**In Scope**:

- **只读派生** `stale-delegate` 检测（不写 `sessions.json`），判据钉死为两条可观测信号（二选一命中即 stale；对应文件不可读时该信号不成立，见 AC-4）：
  1. `pair.json` 该 `work_root` **无匹配该 `execution_session_id` 的占槽条目**（占槽 = `state ∈ {"dispatching", "active"}`，
     `_commands.py` 的 `_SLOT_OCCUPYING_STATES`，`:31`），**或**
  2. `ledger.jsonl` 存在该 `execution_session_id`（ledger 字段 `backend_session_id`）的**终端 outcome**
     （`outcome` 非空；`latest_delegate_outcome`，`_commands.py:127-161`）。
  **显式排除** `last_heartbeat` 超时（ADR-0064 D4 / `spec:63,77` / V-7）。
- `rddf sessions show <id>` 输出新增固定行 `effective_state: stale-delegate`（正常 delegate 不得出现该值）；
  `rddf sessions list` 对应行 STATE 列显示 `STALE`（或等价固定标记）。
- `rddf sessions gc` 对 stale-delegate **只报告不改 state**（输出计数，不转 orphaned、不删除、不改写 `sessions.json`）。
- 回归测试（版本控制夹具）+ 必要文档一行（stale-delegate 是只读派生语义）。

**Out of Scope**:

- 不新增持久 state 枚举、不改 `sessions_schema.json` / `_types.py::_VALID_STATES` / `_TERMINAL_STATES` / 消费方；
- 不在 list/show 做 mutating auto-mark（保持 `sessions_cmd.py:30-36` 的只读契约）；不新增守护进程 / 定时扫；
- 不做 delegate 自动回收 / 自动删除；
- 不修残留 active 记录对 `create_session` 阻塞与 parent 查找的影响
  （`_commands.py:230-239,262-274`、`rddf_session_hooks.sh:421-424`）→ `另案（backlog：delegate-residue-session-blocking）`；
- 不改心跳判定（delegate 仍 exempt，ADR-0064 D4）；不扩展到非 delegate 通用进程监管；不重做 delegate 执行模型。

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **(A) list/show 只读派生 `stale-delegate`（推荐）** | 检测逻辑为纯只读 helper；不改状态机/schema；输出契约固定在 show 字段 + list 标记 | **推荐**：满足可发现性且零状态迁移；不碰 ADR-0064 D4/V-7 与只读契约 |
| (B) 新增持久 state 枚举（如 `stale` / `dead`） | 改 `sessions_schema.json:89`、`_types.py`、synthesizer 及全部消费方 | **拒绝**：P3 诉求不需状态机改造；改动面/迁移成本大 |
| (C) `rddf sessions gc` 把 stale delegate 自动转 `orphaned` | 复用 orphan 路径 | **拒绝**：破 ADR-0064 D4 / V-7（delegate 不受心跳/超时 orphaning）与 spec:63,77；误伤长任务 |
| (D) 仅文档说明现状 | 不改代码 | **拒绝**：不可机判，不解决「list 里看不到」的痛点 |

**推荐 (A)**。

### 具体动作

1. `skills/rddf-session/scripts/rddf_session_pkg/_commands.py`：新增只读 helper
   （如 `delegate_staleness(session) -> bool`），复刻 AC-1 的两条信号 + 严格 fail-open（异常/缺失 ⇒ False），
   复用 `_slot_pair_file()` / `_slot_occupant_session_id()` / `latest_delegate_outcome()` 既有口径与 stateRoot 解析。
2. `_lib/cli/sessions_cmd.py`：`show` 增固定行 `effective_state: ...`（stale-delegate 时给出该值）；
   `list` 对应行的 STATE 列显示固定标记（`STALE`）；两处保持纯读。
3. `rddf sessions gc`：只读扫描并打印 `stale delegate sessions: N`（不写 state、不删记录）。
4. 测试：`tests/unit/test_rddf_session.py` 新增单测（`RDDF_PAIR_FILE` / `RDDF_STATE_ROOT` 指向临时 fixture）；
   CLI 输出 bats；保留 V-7 既有用例。
5. 文档：`skills/rddf-session/SKILL.md` 状态语义处补一句「stale-delegate = 只读派生，不落 `sessions.json`」。

## Acceptance

- [ ] **AC-1（可机判的可见状态）**：给定 `sessions.json` 含 `execution_scope: "delegate"` 且 `state: "active"` 的记录，且（a）`pair.json` **存在**且该 `work_root` 无匹配该 `execution_session_id` 的占槽条目，**或**（b）`ledger.jsonl` 存在该 `execution_session_id` 的非空 `outcome` ⇒ `rddf sessions show <id>` 输出含 `effective_state: stale-delegate`、`rddf sessions list` 对应行 STATE 显示 `STALE`；对称地，正常 delegate（pair 占槽匹配 且 ledger 无终端 outcome）不得显示 stale 标记
- [ ] **AC-2（gc 行为钉死，不接受「跳过」通配）**：`rddf sessions gc` 对 stale-delegate 记录**只报告不改 state**（输出含计数行 `stale delegate sessions: N`），rc 0；**不得**转 `orphaned`、不得删除、不得改写 `sessions.json`
- [ ] **AC-3（V-7 / ADR-0064 D4 不回归）**：`execution_scope: "delegate"` 记录即使 `last_heartbeat` 超过 kind 阈值，经 `check_heartbeat_timeouts` / `rddf sessions gc` 后仍为 `state == "active"`（`execution_scope == "local"` 照常转 `orphaned`）；既有 V-7 用例不回归
- [ ] **AC-4（fail-open）**：`pair.json` 缺失或损坏 ⇒ 信号 (a) 不成立；`ledger.jsonl` 缺失或损坏（坏行按行跳过）⇒ 信号 (b) 不成立；两信号均不成立时不得把任何 delegate 记录判为 stale-delegate（不得仅因文件缺失判 stale）
- [ ] **AC-5（只读契约）**：`rddf sessions list` / `show` 运行前后 `sessions.json` 字节（sha256）不变
- [ ] **AC-6（回归测试与夹具）**：新增单测覆盖异常终止模拟（sessions.json delegate active + pair.json 非占槽/缺失 + ledger 终端 outcome）→ list/show 派生状态；边界用例：pair 条目 `idle` 残留、pair active 长任务（不得误判）、缺失 pair、旧记录无 `execution_scope`（归一化默认 `local`）、worktree stateRoot（`RDDF_STATE_ROOT`）、坏 JSONL、多 delegate 记录按 `execution_session_id` 匹配；既有 sessions 清理测试不回归
- [ ] **AC-7（门）**：`python3 -m pytest tests/unit/test_rddf_session.py -q`（含新增）、既有 sessions bats、`./test.sh --gates` 全绿；改本 improvement 正文须同 commit 刷新语料快照（`python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`，`python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q` 绿）

## Capabilities

- `delegate-session-leak-visibility`: 异常终止（`kill -9` 等）的 delegate session 可在 `rddf sessions list/show` 以只读派生状态 `stale-delegate` 被发现；`rddf sessions gc` 报告其计数但不改 state。
- **MUST NOT**：不得因新增判据让 delegate 记录被心跳/超时标 `orphaned`（ADR-0064 D4 / V-7 不变）；不得在只读路径改写 `sessions.json`。

## Impact

- 触及：`skills/rddf-session/scripts/rddf_session_pkg/_commands.py`（只读 helper）、`_lib/cli/sessions_cmd.py`（show 字段 / list 标记 / gc 报告）、测试、`skills/rddf-session/SKILL.md` 一句话。
- 不受影响：`sessions_schema.json`、状态机、`create_session` 阻塞语义、`archive_history`。
- **已知残留**：残留 active delegate 记录仍可能阻塞 `create_session` / 被当作 parent —— 本稿只做可见性，
  另案（`另案（backlog：delegate-residue-session-blocking）`）。
- 风险：误判（用 pair/ledger 缺失时的 fail-open 兜底；pair active 时不得判 stale）；兼容：不改正常 delegate 生命周期。
- 回滚：单文件 revert（helper + CLI 展示）。
