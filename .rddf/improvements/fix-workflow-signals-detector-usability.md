---
优先级: P1
来源: lesson-mining 流程信号线实测（2027-01-02，3.8 GB 会话库）
阶段: phase-2
分类: core-impl
类型: functional
状态: "✅ **已完成并归档**（2027-01-02 归档） · 原记录：已批准（2027-01-02 · planner 审查通过 + 修订（metis 1 轮 18 条逐条应答全采纳）· metis 真审查 1 轮）"
roadmap_ref:
  project_id: 编排能力完善
  phase: phase-2
---

# fix-workflow-signals-detector-usability

**优先级**: P1 | **来源**: lesson-mining 流程信号线实测（2027-01-02，3.8 GB 会库）
**阶段**: phase-2 | **分类**: core-impl
**类型**: functional
**主题**: 编排能力完善
**副题**: P6 流程信号在真实会话库上恒超时 —— 入口没有规模维度，判定逻辑毫秒级却被一个全表扫描拖死

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2027-01-02）

> 本轮为 3 份草稿合并的 1 轮 metis（覆盖草稿清单见文末）。metis 输出是**材料**不是判据；
> 以下逐条核实后应答，核实依据 = 本仓代码只读复核（行号以本仓当前 HEAD 为准）。

### 本草稿的 findings（18 条）逐条应答

| # | finding | 应答 | 处置 |
|---|---|---|---|
| A1-1 | 真正要的是「能力可用性成为独立验收面」；selftest/单测/bats 夹具**都已存在** | **采纳**（我原草稿的事实断言错误） | 「架构依据」改写：夹具是 KB 级小库，缺**规模/耗时维度**；新增「可用性作为独立验收面」的 Why 段 |
| A1-2 | `--detector` 应是**可交互的诊断快路径**（选 `stage_dangling` 时连 sqlite 都不该打开） | **采纳** | In Scope 增「未选中 `handoff_churn` 时不打开 DB、不追加 `session db missing` skipped」；新增 AC |
| A1-3 | 剪枝后 JSON `hits`/`counts` 键语义未定；既有 bats 逐 key 断言依赖 4 键全在 | **采纳** | 钉死：**4 个 key 恒在**，未选中者为 `[]`（保持既有断言） |
| A1-4 | 「selftest（或等价入口）」与已有 `selftest.sh` / `test_mine_workflow_signals.py` 的关系未说明 | **采纳** | 范围里明确：**不新建 selftest 入口**，复用既有 selftest + 单测 + bats，新增的是**规模维度**用例 |
| A1-5 | 耗时上界 N 未定义；超时与缺证的退出码差异未定义；既有 bats 5 处「缺证也 exit 0」 | **采纳** | 钉死：缺证 skip = **0**（既有断言不得翻转）；超时/扫描截断 = **非 0** + `skipped` 原因；N 取实测余量的保守值并写进 AC |
| A1-6 | 「命中行数上界」会改判定语义（与 Out Scope 冲突） | **采纳** | 删除「命中行数上界」；改为「**扫描行**上界 + 早停」，禁止截断族内命中行 |
| A1-7 | 「窗口过滤前置」与 Impact 段自相矛盾；现行窗口语义是「最后一条命中前推 window」，无 `now-window` 下界 | **采纳**（我的方案有语义漏洞） | **删除「窗口前置」**；保留现行 last-hit 相对窗口语义不变；性能上界改由 deadline + 早停达成 |
| A1-8 | AC-2/AC-3 现在**已经是绿的**（恒绿条款） | **采纳** | 重写 AC：旧 AC-2/AC-3 作废，改为规模级 AC + 语义等价 AC |
| A1-9 | 「md 表仍 4 行」恒真（`_render_md` 恒打印 4 行） | **采纳** | 从 AC 删除 |
| A1-10 | 「可观测手段」空洞 | **采纳** | 具体化为：monkeypatch `sqlite3.connect` / `Connection.execute` 捕获 SQL 形状 |
| A1-11 | 缺规模级耗时 AC | **采纳** | 新增 AC-1（200k tool 行生成库 + wall clock 上界 + 超时显式失败） |
| A1-12 | 缺「窗口口径不变」的判据 | **采纳** | 新增 AC-2（同一小夹具上命中集合逐条相等 + 族内相对窗口反例） |
| A1-13 | 缺「只在选中 handoff_churn 时才连 DB」的断言 | **采纳** | 纳入 AC-3 |
| A1-14 | 缺「超时 vs 缺证」退出码区分 AC | **采纳** | 新增 AC-5 |
| A1-15 | 30 天窗口可能覆盖全表（库里只有 153 个会话）⇒ 时间谓词筛不掉 | **采纳** | 与 A1-7 合并处置：性能靠 deadline + 早停，不靠时间谓词 |
| A1-16 | `time_created` NULL/0 的行会被时间谓词静默丢掉；上溯外提后一次 `sqlite3.Error` 会清零整批 | **采纳** | 明确不引入时间谓词；DB 错误必须逐条计入 `skipped`（不得清零静默） |
| A1-17 | DB 只读/锁/损坏被 `except sqlite3.Error: rows=[]` 吞掉 ⇒ 假绿 | **采纳** | 纳入 AC-3 / AC-5（DB 不可用 ⇒ skipped + 原因 + 非 0） |
| A1-18 | `--detector` 传未知名静默空表 exit 0 | **采纳** | 改为 argparse `choices=DETECTORS` 显式报错（退出码非 0 + 用法提示） |

### 本草稿的边界与影响（metis 结论已并入正文相应章节）

- 窗口语义、判定语义、JSON 键集合、既有 selftest/单测/bats 断言**一律不动** —— 本稿只加规模维度与失败可见性。
- 唯一的**行为变化**是「超时时显式失败」与「未选中检测器时不碰 DB」；两者都是把当前的静默失败变成显式失败。

## 架构依据

`add-workflow-process-lesson-mining`（2026-12-28 归档）新增了 4 个**流程信号**检测器
（`stage_dangling` / `verifier_without_builder` / `phase_retry` / `handoff_churn`），
入口 `skills/session-lesson-mining/scripts/mine_workflow_signals.py`（SKILL.md P6 节）。
该 change 的立论是「文本检测器只能看到『工具报错了』，看不到『工作流没收敛』」。

**判定逻辑本身是毫秒级的**（2027-01-02 在真实 3.8 GB 会话库上实测）：

| 检测器 | 命中 | 耗时 |
|---|---|---|
| `stage_dangling` | 33 条 | 0.00 s |
| `verifier_without_builder` | 10 条 | 0.00 s |
| `phase_retry` | 13 条 | 0.00 s |
| `handoff_churn` | —— | **>240 s 未返回**（timeout 124） |

整体入口 `--window-hours 720` ⇒ **exit 124、stdout 0 字节**；
`--detector stage_dangling`（0.00 s 的检测器）⇒ 同样 **exit 124、stdout 0 字节**
⇒ `scan()` **无视 `--detector`**（过滤发生在 4 个检测器全跑完之后）。

根因在 `detect_handoff_churn`：对 `session_part`（419,991 行，其中 `type='tool'` 237,175 行）
执行 `data LIKE '%"handoff_resume"%' OR data LIKE '%"handoff_dispatch"%'` 的**全表扫描**
（`data` 是无索引的 JSON blob 列），再对命中行逐条上溯 `session.parent_id`（N+1）。

**但「没有判别力护栏」这个说法是不准确的** —— 护栏是有的，只是**维度不对**：

- `skills/session-lesson-mining/scripts/selftest.sh:316-362` 已断言 4 个检测器各自命中
  （`stage_dangling: 4` / `verifier_without_builder: 1` / `phase_retry: 1` / `handoff_churn` 的会话库夹具 1 条）；
- `tests/unit/test_mine_workflow_signals.py`（11 个 test）已逐检测器断言；
- `tests/integration/test_session_lesson_mining.bats:293-326` 已覆盖流程信号段。

问题在于：**这些夹具全是 KB 级的小库**（几条 tool 行）。它们能证明「判定逻辑对」，
不能证明「**在真实规模下跑得完**」。于是「恒超时 ⇒ 恒 0 命中 ⇒ 输出空表 ⇒ exit 0」
这条形态在全部既有护栏下**完全不可见** —— 空输出与「无信号」在下游读起来一模一样。

顺带一个纪律层面的教训：**「加能力」与「能力可用」是两个不同的验收面**。
本仓对前者有完整机制（spec delta + AC + 验收报告），对后者只有一句「跑一下看看」；
而「跑一下」在 KB 级夹具上永远是绿的。

## 范围

- **In Scope**：
  1. **规模维度**：给 `detect_handoff_churn` 的扫描加**行迭代 + deadline（`time.monotonic()`）+ 早停**；
     超限时**显式失败**（非 0 退出码 + `skipped` 说明「扫描超时/已截断」），**不得**静默输出空表。
     ⚠ 禁止用「按时间谓词预筛」换性能（现行窗口语义是「最后一条命中前推 window」，
     无 `now-window` 绝对下界 ⇒ 引入绝对下界会改变命中集合）。
  2. **`--detector` 剪枝**：`scan()` 只调用被选中的检测器；未选中 `handoff_churn` 时
     **不打开 sqlite**，也不追加 `session db missing` 的 skipped 行。
  3. **DB 故障显式化**：`sqlite3.Error`（锁 / 只读失败 / 缺表 / 损坏）不再被 `rows = []` 吞掉，
     改为进 `skipped` + 原因，并按「取不到证」口径给出**可见**结果（非 0 或显式 skip 说明，由 AC 钉死）。
  4. **`--detector` 未知值**：argparse `choices=DETECTORS` ⇒ 显式报错 + 用法提示（退出码非 0），
     不再静默空表。
  5. **JSON 形状不变**：剪枝后 `hits` / `counts` 仍为 **4 个 key 全在**，未选中者 `[]`。
  6. **规模级用例**：新增**生成库**（约 200k tool 行、命中小集合、720 h 窗口）的 bats/单测，
     断言 wall clock 上界与超时显式失败。
  7. **文档同形**：SKILL.md P6 节补「规模维度 / 超时显式失败 / `--detector` 剪枝 / skipped 口径」。
- **Out Scope**：
  - 改 4 个检测器的**判定语义**（命中条件 / 聚合键 / 排序 / 窗口口径一律不动）。
  - 改 JSON 输出的键集合与既有字段。
  - 改既有 `selftest.sh` / `tests/unit/test_mine_workflow_signals.py` /
    `tests/integration/test_session_lesson_mining.bats` 的**既有断言**（只允许新增规模维度用例）。
  - 新建第二个 selftest 入口（避免双实现漂移）。
  - 换数据源、DB 索引迁移、会话库 schema 变更。
  - 改 `mine_lessons.py` 的文本检测器与判定口径。
  - 每日流程的接线与候选清单入库（属 `fix-lesson-mining-candidate-handoff`）。

## 关键场景

- GIVEN 生成的 200k tool 行会话库 WHEN 跑 `--detector handoff_churn --window-hours 720`
  THEN 在 wall clock 上界内返回；若上界先到 ⇒ **非 0 退出码 + `skipped` 含「超时/截断」**
- GIVEN 同一库 WHEN 跑 `--detector stage_dangling`
  THEN 秒级返回且**未打开 sqlite**（无 `session db missing` skipped 行）
- GIVEN 同一小夹具 WHEN 新旧实现各跑一次
  THEN `handoff_churn` 的命中集合**逐条相等**（含族内相对窗口语义不变）
- GIVEN DB 被锁 / 缺表 / 损坏 WHEN 跑任一检测器
  THEN 报「取不到证」并给出原因（不得静默 0 条）
- GIVEN `--detector 不存在的名字` WHEN 运行
  THEN 显式报错 + 用法提示（退出码非 0），不再静默空表

## 技术约束

- MUST NOT 改 `DETECTORS` 词表（仍 4 个）。
- MUST NOT 改 JSON 输出的键集合（`state_dir` / `hits` / `counts` / `skipped`，且 `hits`/`counts` 恒含 4 个 key）。
- MUST NOT 改判定语义（命中条件 / 聚合键 / 排序 / 窗口口径：族内以**最后一条命中**为基准前推 window）。
- MUST NOT 引入 `now - window` 绝对下界或任何会改变命中集合的时间谓词。
- MUST NOT 截断族内命中行（那会改判定语义）；只允许对**扫描行**早停，且早停必须显式报告。
- MUST 保持「缺证 skip ≠ pass」：既有 bats 的 5 处「缺证也 exit 0」断言**不得翻转**；
  与之相对，**超时/扫描截断必须非 0**（两者语义不同，不可混用）。
- MUST 未选中 `handoff_churn` 时不打开 DB、不追加该 skipped 行。
- MUST `--detector` 未知值显式报错。
- SHOULD deadline 用 `time.monotonic()` 逐行检查（不依赖线程中断去打断 sqlite 的阻塞 `execute`）。
- SHOULD 复用 `_lib/core` 既有原子写与锁口径，不新造并发原语。

## Why

「流程信号检测器」在 2026-12-28 被当作已交付能力写进 SKILL.md，但它的**规模可用性从未被验证**：
判定逻辑毫秒级，掩盖它的是入口里一个跑不完的扫描。典型的**「加了一整条线，但那条线没通电」**。

这类缺陷与本 skill 反复挖到的教训同型（`guard_selfhit`：判据自身的缺陷），区别只在于
这次出问题的是**判据的生产者**，所以现有反例/正例/真实仓三件套覆盖不到它 ——
三件套证明的是「判定对不对」，本缺陷是「跑不跑得完」。

更一般的教训：**验收面必须与风险面匹配**。这条线真正的风险是「在真实规模下退化为空输出」，
而既有护栏全部押在「判定正确」上。补一条规模维度的验收面，比再加十个功能点更有价值。

现在改的时机也合适：这条线还没接进每日产出（见 `fix-lesson-mining-candidate-handoff`），
**先通电再接线**，比接完发现不通再回滚便宜。

## What Changes

1. `skills/session-lesson-mining/scripts/mine_workflow_signals.py`
   - `scan()` 接受检测器集合（来自 `--detector`），**只调用被选中的检测器**；
     未选中 `handoff_churn` 时**不打开 DB**、不追加 `session db missing` skipped 行。
   - `detect_handoff_churn`：
     - 以**行迭代 + deadline** 取代当前的全量 `fetchall` + LIKE 扫描；逐批检查 `time.monotonic()`，
       超时即**早停**并记「扫描超时/已截断」；
     - `_session_root` 的上溯结果 memoize（一次读 `session` 表 + dict 查表；表仅 153 行）；
     - `sqlite3.Error` 不再被 `rows = []` 吞掉：转成 `skipped` 原因 + 显式非 0。
   - `--detector` 改为 argparse `choices=DETECTORS`（未知值显式报错）。
   - JSON 输出形状不变（4 key 恒在，未选中者 `[]`）。
2. `skills/session-lesson-mining/SKILL.md`
   - P6 节同步：规模维度（真实库上单检测器秒级）、超时的显式失败语义、
     `--detector` 的剪枝语义与未知值报错、`skipped` 的两类语义（缺证 vs 超时）。
3. `tests/unit/test_mine_workflow_signals.py`（**只增不改**）
   - 新增：monkeypatch `sqlite3.connect` / `Connection.execute` 捕获 SQL 形状 ⇒
     断言未选中 `handoff_churn` 时**未打开 DB**、扫描 SQL 带边界条件；
   - 新增：DB 不可用（缺表 / 锁）⇒ `skipped` 含原因。
4. `tests/integration/test_session_lesson_mining.bats`（**只增不改**）
   - 新增：**生成库**规模用例（约 200k tool 行）⇒ wall clock 上界 + 超时显式失败；
   - 新增：小夹具上**新旧命中集合逐条相等**（语义等价）。
5. `tests/fixtures/` 新增生成库构造器（有界、可复现、体积可控）。

## Capabilities

- **规模可用性可判**：真实规模下的耗时与失败形态成为可机判事实（不再靠 KB 级夹具）。
- **诊断快路径**：`--detector` 选单个检测器时不碰 DB ⇒ 秒级得到该类信号。
- **显式失败语义**：超时/扫描截断/DB 不可用 ⇒ 可见错误或 `skipped` 原因，杜绝「空输出 = 无信号」。
- **文档与实现同形**：SKILL.md P6 的每条描述都有对应断言。

## Impact

- **影响面**：仅 `skills/session-lesson-mining/` 的脚本与其文档 + 该 skill 的测试。
  流程信号**尚未**接入每日产出 ⇒ 改动不改变任何既有产出物的内容，只让这条线从「不可用」变「可用」。
- **兼容性**：JSON 键集合、检测器词表、判定语义、既有断言**全部不动** ⇒ 既有消费方不破。
  `--detector` 的语义从「跑完再过滤」变成「只跑选中的」⇒ **观测行为**变化（更快、结果一致）。
- **风险**：
  - 早停会在超大库上产生**不完整**的命中集合 ⇒ 必须显式报告（AC-1），
    否则「不完整」会被读成「无 churn」—— 这正是当前缺陷的形态，不得重犯。
  - `sqlite3.Error` 改为显式失败后，原本「DB 缺失 ⇒ skip ⇒ exit 0」的既有断言需要**分情况**：
    缺证仍 0，DB 损坏/锁定非 0 ⇒ 实现须逐条对齐 AC-5 列出的既有断言位置。
  - memoize 上溯结果在 `session` 表被并发写入时可能读到快照 ⇒ 只影响窗口边界，
    且 `session` 表仅 153 行、写入极低频 ⇒ 可接受（须在 AC-2 的等价断言中覆盖该边界）。
- **不做**：不碰会话库 schema、不碰 `mine_lessons.py` 的判定口径、不新增检测器、不改既有断言。

## Acceptance

- [ ] **AC-1（规模级耗时 + 超时显式）**：用生成库（约 200k tool 行、命中小集合、`--window-hours 720`）
      跑 `--detector handoff_churn` ⇒ wall clock ≤ 上界（上限值由实测定档，写进用例）；
      若上界先到 ⇒ 退出码**非 0** 且 `skipped` 含「超时/截断」字样（**不得**输出空表 + 0）。
- [ ] **AC-2（语义等价）**：在既有小夹具上，新实现与旧实现的 `handoff_churn` 命中集合**逐条相等**
      （含族内「以最后一条命中为基准前推 window」的相对语义反例：族内首条早于窗口、末条在窗口内）。
- [ ] **AC-3（DB 形状与短路）**：单元测试 monkeypatch `sqlite3.connect` / `Connection.execute` ⇒
      ① 选 `stage_dangling` 时**未打开 DB**、输出 `skipped` 不含 `session db missing`；
      ② 选 `handoff_churn` 时扫描 SQL **带边界条件**（无无界全表 `LIKE`）。
- [ ] **AC-4（输出形状不变）**：`--format json` 的顶层键仍为 `state_dir` / `hits` / `counts` / `skipped`，
      `hits` 与 `counts` 恒含 **4 个 key**（未选中者 `[]`）；既有 bats 的逐 key 断言**逐字未改且仍绿**。
- [ ] **AC-5（两类跳过 + 未知值）**：缺证（无 DB / 无事件文件）⇒ 退出码仍 **0** 且既有 5 处
      「缺证也 exit 0」断言逐字未改；超时/扫描截断/DB 损坏 ⇒ 退出码**非 0** + `skipped` 含原因；
      `--detector 未知值` ⇒ 显式报错 + 用法提示 + 退出码非 0。
- [ ] **AC-6（既有护栏不被削弱）**：`skills/session-lesson-mining/scripts/selftest.sh`、
      `tests/unit/test_mine_workflow_signals.py`、`tests/integration/test_session_lesson_mining.bats`
      的**既有断言逐字未改**且全绿（新增用例只增不改）。
- [ ] **AC-7（文档同形）**：SKILL.md P6 的每条行为描述都有对应断言；doctor 的 drift 检查不报该项。
