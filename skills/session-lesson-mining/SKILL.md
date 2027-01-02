---
name: session-lesson-mining
description: |
  从**真实会话历史**里挖教训，并把它们固化成 `rdd-workflow-e2e` 的机械判据，或整理为改进提案候选清单。

  Invoke when BOTH:
    1. 需要复盘一次（或一批）真实会话 —— 出过错、或要防止同类错误重犯
    2. 产物落点是**可机判的测试**（bats 用例）**或**改进提案候选清单（`.rddf/reviews/<topic>-improvement-candidates.md`），不是"总结感想"

  Default: 只产出「候选教训 → 判据 → 判别力证据」或「流程信号候选 → 改进提案候选清单」；不改产品代码、不改既有判据口径、不直写 improvement 草稿。

  Boundary ownership: see role.boundaries.owns / not_owns.
license: MIT
compatibility: Requires python3 (stdlib only), sqlite3, git, bats
metadata:
  version: "0.1"
  author: sisyphus
  evolved-from: "2026-11-19 收口会话：7 类错误全部发生在记录/判据层，遂把'从会话里挖教训→立判据→用历史快照证明判别力'固化成流程"
  user-invocable: true
---

# 会话教训挖掘 → e2e 判据

## 用途

一次真实会话里，**模型犯的错通常不是"想错了"，而是"记录与判据不自洽"**：AC 里写"逐字"
但字面量不存在、勾了 AC 却没有任何证据指针、勘误只说"此处有误"、观察报告里 pending 与
已确认并存、"门槛已到"没有任何取数指针、用混装 commit 当归因证据……

这些东西**能被机械判据抓住**，但前提是先把它们从会话里**逐条挖出来**。本 skill 就是这条流水线：

```
会话库(sqlite) → 归一化 JSONL → 候选清单 → 候选 → 判据(bats) → 判别力反证 → 接线
```

## 先读：五条硬约束

| # | 约束 | 为什么 |
|---|---|---|
| 1 | **候选 ≠ 结论** | 检测器只认"现象"（命令失败 / 测试红 / 用户纠正）；"这暴露了什么教训"必须人工/AI 复核后判定 |
| 2 | **判据必须在出错当时的状态上变红** | 只在当前 HEAD 绿的判据是"事后诸葛"；用 `git archive` 导出修复前的快照跑一遍，必须红 |
| 3 | **每条判据三件套：反例（必报）+ 正例（不误报）+ 真实仓（干净）** | 缺反例 = 判据恒绿；缺正例 = 到处假红 |
| 4 | **`skip` ≠ `pass`** | 取不到证就明确 skip 并写原因，不许把"没跑"记成"通过" |
| 5 | **判据不得自我满足** | 守卫自己的夹具/文档里含有被判的字面量 ⇒ 自己满足自己；扫描根为空 ⇒ 全判据空转（假绿） |

## 流程

### P0 定位会话

```bash
S=~/.agents/skills/rdd-workflow/skills/session-lesson-mining/scripts
python3 $S/session_export.py --list | head -20          # id / 时间 / 轮数 / 目录 / 标题
```

按 **目录 + 时间窗 + 标题**选，不要"最近一个"就上 —— 复盘对象是**出过错的那次**。
`--list` 仍按**创建时间**倒序取最近 30 个 —— **不要用 `--list` 找活动候选**（跨天会话不在前面），用下面的 `--since-activity`。

### P1 导出为归一化 JSONL

```bash
python3 $S/session_export.py --since 2026-11-19 --max-text 0 --out /tmp/opencode/s.jsonl
python3 $S/session_export.py --since-activity 2026-11-19 --max-text 0 --out /tmp/opencode/s.jsonl
# 或指定会话：--session ses_xxx（可重复）
```

- **`--max-text 0`（不截断）用于挖掘**：失败行常出现在长输出的中段；截断会漏。
- 默认 `--max-text 2000` 保留"头 + 尾"，适合给人看。
- 导出的 JSONL 含绝对路径与命令 ⇒ 写到 `/tmp/opencode/`，**不要入库**。
- **`--since`（按会话创建时间）** vs **`--since-activity`（按活动时间）**：`--since` 筛「该日期之后**创建**的会话」；
  `--since-activity` 筛「窗口内**仍有消息**的会话」（`session_message.time_created >= 窗口下界`，V1 用 `message.time_created`），
  跨天会话不再漏。窗口下界 = **本地时区**当日 00:00:00（与导出器 `iso()` 同口径）。
- `--since-activity` 的排序 / 截断键是 `activity_ts = max(session_v2.time_updated, max(message.time_created))`；
  `time_updated` 只作排序键（非消息活动 bump 不会把窗口内无消息的会话选进来）；缺 `time_updated` 列或值为 0/NULL 时回落到消息时间（stderr 提示）。
- **`--max-sessions M`**：候选会话上限（默认 500；`0` = 不截断）；截断发生时 stderr 打印
  「候选 N 个，按上限 M 截断，丢弃 K 个」且退出码 0。
- **`--since` 路径漏数据提示**：窗口内有消息但被创建时间筛掉的会话存在时，stderr 提示漏掉会话数 / 消息数（不改输出、不改退出码）。
- **组合语义**：

| 组合 | 语义 |
|---|---|
| `--session <id>`（显式指定） | 不过任何窗口 |
| `--since W1` + `--since-activity W2` | 取交集（AND） |
| `--last N` 单独给 | 按创建时间倒序取最近 N 个 |
| `--last N` + `--since-activity W` | 先按活动口径筛，再取 `activity_ts` 最大的 N 个 |
| `--max-sessions M` | 候选上限（截断）；`M = 0` ≡ 不截断 |
| `--last N` + `--max-sessions M` | 上限 = `min(N, M)` |
| `--since-activity 1970-01-01` | 不限窗口（全量等价） |

### P2 挖候选

```bash
python3 $S/mine_lessons.py --in /tmp/opencode/s.jsonl --out /tmp/opencode/lessons.md
# 只看某类：--detector self_correction --detector guard_selfhit
# 只看高频：--min-count 2 --top 20
```

输出按 `(检测器, 归一化证据)` **聚合**（不聚合时一次 red-green 循环就能灌进几百条同类）。

检测器 → 常见教训类型：

| 检测器 | 现象 | 通常对应什么教训 |
|---|---|---|
| `tool_error` | 工具 error / 退出码非 0 | 路径假设、权限假设、命令形态 |
| `failure_signature` | 输出含 `command not found` / `No such file` / `invalid format character` / `Traceback` … | 脚本/夹具本身的 bug（尤其"判据自己的 bug"） |
| `test_failure` | `not ok` / `FAILED` / `AssertionError` / `N fail`（须 `fail > 0`） | 实现缺口 或 **判据过宽/过窄** |
| `retry_loop` | 同一命令重复 ≥3 次 | "改了没生效"（patch 没打上 / 路径不对 / 判据假绿） |
| `user_correction` | 用户纠正语 | **最有价值**：说明前面的结论站不住 |
| `self_correction` | assistant 自述"我错了/我漏了/又踩了" | 已自知的错误 ⇒ 直接可转判据 |
| `guard_selfhit` | 自匹配 / 空转 / 假绿 / 被求值 / 误报 | 判据自身的缺陷 ⇒ 与主教训同型 |

**判定口径**（i14）：

- `self_correction` / `guard_selfhit` 只扫 `role == "assistant"` 且 `kind ∈ {"text", "reasoning"}` 的行
  （`kind` 缺键按 `text` 处理）；`kind=tool` 的行（读到的文件内容 / 命令输出）**不计入**。
- `user_correction` 排除**子代理会话**的 user 消息：记录带 `parent_session_id` 且非空时不命中；
  无该字段的旧导出按文本前缀 `You are a subagent spawned` 兜底（`lstrip()` 后比较）。
- 导出 JSONL 每条记录含 `parent_session_id` 字段（V2 `session_v2.parent_id` / V1 `session.parent_id`；
  根会话 / 缺列 / NULL ⇒ `""`）。

**判定口径**（i19，`mine_lessons.py`）：

- `test_failure` 的 bun 计数**看数值**：`^\s*(\d+)\s+fail\b`（行首锚定，取最大计数），须
  `fail > 0` 才算命中 —— `0 fail` 是绿跑，不命中。
- `failure_signature` 的「脚本语法/类型错误」须带**闭集错误上下文**：
  `Traceback (most recent call last):` 行，或行首异常行（`^\s*(?:[A-Za-z_][\w.+-]*:\s*)?[A-Za-z_][\w.]*(Error|Exception)\b`）。
  纯源码文本里的类型名（`except (ValueError, TypeError):`）不判。
- 治理边界分型（`failure_signature` 与 `tool_error` 共用）：闭集常量
  `GOVERNANCE_BOUNDARY_MARKERS = ("Permission denied: shell", "external_directory")`。
  - **真权限故障优先**：`EACCES` / `chmod:` / 闭集外的 `Permission denied` ⇒ 判「权限拒绝」；
  - 闭集内且非真故障 ⇒ 打标签 `治理边界拒绝`（**不新增 detector**：`DETECTORS` 仍 7 个、
    md 检测器表仍 7 行、`--detector` 合法值不变）；治理边界候选的聚合键含该标签；
  - 未识别的新 `Permission denied` 变体 ⇒ 仍走「权限拒绝」（宁可多报，不静默吞）。
- evidence 口径：取**命中行** ±60 字窗口（折叠空白 + `one_line(180)`）；`tool_error` 取**失败输出**
  的命中行，`text` 为空时回退 `one_line(inp)` 并在 `why` 标注「无输出，回退输入」。
- 截断可见化：`--top` 截断时
  - md 检测器表**外**每个被截断的检测器一行说明：
    `> 截断说明：\`<det>\` 真实 N 类，已截断为 M 类（\`--top M\`）。`
    （不以 `|` 开头 ⇒ 不进 DET_ROW；不含 `候选总数：` ⇒ 该串仍只出现 1 次）；
  - json 只**追加** `_meta` 键（保留既有候选键）：
    `{"top": <int>, "min_count": <int>, "pre_truncation_classes": {7 检测器全列}, "truncated": {7 检测器全列, bool}}`；
    `pre_truncation_classes` 取 `min_count` 过滤后 / `top` 截断前的类数，`_meta` 恒为 `--detector` 过滤前全量统计。

### P3 候选 → 判据（**复核在这里**）

对每条候选问四问（答不上来就丢弃，不许硬凑）：

1. **可机械判定吗？** 判据要能表达成"扫描产物 + 正则/结构断言"。表达不了 ⇒ 记为**人工纪律**，不进测试。
2. **反例来自真实会话吗？** 反例必须能引用真实片段（会话/文件/提交）。**不许编**。
3. **有正例吗？** 描述同一概念的**正确写法**必须不被报（否则判据会咬正常文档）。
4. **触发面够窄吗？** 例如"含 `未改` + 路径"还要**同时**含提交语境；否则性质句会被误判。

判据草图（bats，三态）：

```bash
@test "CN 反例：<坏形态> ⇒ 必须报违规" { ... [ -n "$out" ] || fail }
@test "CN 正例：<好形态> ⇒ 不报"      { ... [ -z "$out" ] || fail }
@test "CN 真实仓：<当前仓> 干净"       { ... [ -z "$out" ] || fail }
```

**判据写成纯函数**（`cn_xxx() { local root="$1"; ... }`），这样反例/正例可以喂假树，真实仓喂真树。

### P4 判别力反证（本 skill 的核心，不许省）

```bash
# 1) 找到"出错当时"的提交（修复前）
git -C <repo> log --oneline -20

# 2) 导出快照（不碰工作树）
rm -rf /tmp/opencode/prefix && mkdir -p /tmp/opencode/prefix
git -C <repo> archive <pre-fix-sha> | tar -x -C /tmp/opencode/prefix

# 3) 用同一套判据跑快照：必须红，并应点名具体文件/行
TARGET_REPO=/tmp/opencode/prefix EVIDENCE_EPOCH=1970-01-01 bats tests/integration/<new>.bats
```

- **红要红得准**：只报"有违规"不够，要能指出是哪个文件哪条断言 —— 否则分不清是判据有效还是到处乱咬。
- **快照红了、当前仓绿** ⇒ 判据有判别力。
- 某些类别的错误形态发生在会话**之后**（无快照）⇒ 用反例证明判别力，并在报告里**如实写"无快照回归"**。
- **流程状态类判据**（`.rddf/state/` 的 events/sessions 面）：`.rddf/state/` 不入库 ⇒ 判别力反例走
  `tests/fixtures/` 下的**有界片段**（只含结构字段），**不**依赖 `git archive` 快照。

### P5 接线与记录

- e2e 侧：把用例并入 `rdd-workflow-e2e/tests/integration/`，跑**全仓** `bats -r tests/`（不许只看新文件）。
- 如果同类判据也进本仓提交门（`bun test tests/`），**只做薄包装**（照 `tests/arch-docs-scope.test.ts` 的先例），避免双份实现漂移。
- 报告落 `.rddf/reviews/<topic>-session-lessons.md`，必含：
  1. 判据 ↔ 真实事故对照表（每条给会话定位或文件行）
  2. **判别力证据**（快照 SHA + 红在哪几条 + 当前仓绿）
  3. 写判据时**自己又犯的错**（几乎必然有，如实记 —— 它们与主教训同型）
  4. 已知边界（判据覆盖不到什么，为什么）
- 历史记述不回改：已归档的 proposal/报告里的旧数字**只追加勘误**（权威源 + 原文位置）。

### P6 候选 → 改进提案候选清单

流程信号（`scripts/mine_workflow_signals.py`）或文本候选里挑出的**候选改进**，**不直接写 improvement 草稿**：

- 产物落 `.rddf/reviews/<topic>-improvement-candidates.md`，每条含：
  - 候选改进一句话 + 理由；
  - **会话定位指针**（`session_id` / `kind` / ts / owner，或 tool 名 + 会话 id）；
  - 「候选 ≠ 结论」：仍需走 `add-improve` / `rdd-planner` 的人工复核后才可立项。
- **不直写** `.rddf/improvements/**`（improvement 草稿是 `add-improve` 的产物；机器只出候选清单）。

#### P6 落点契约（2027-01-02）

- **`<topic>` = `<date>-lesson-mining`** ⇒ 清单落
  `.rddf/reviews/<date>-lesson-mining-improvement-candidates.md`（`<date>` = `YYYY-MM-DD`）。
  同日重跑 = **覆盖**（清单内不含运行时戳）⇒ 同一输入 ⇒ 清单逐字相同。
- **仓内单点生产者**：`scripts/render_daily_candidates.py`（**仓内可测**；仓外每日 automation 的接线
  是**人工步骤**，不在本仓、不可机判）。

  ```bash
  # ① 候选清单（入库）
  python3 scripts/render_daily_candidates.py --lessons-json lessons.json \
      --signals-json signals.json --date 2027-01-02 --format list
  # ② issue body（带候选，供 from_issue 消费）
  python3 scripts/render_daily_candidates.py --lessons-json lessons.json \
      --date 2027-01-02 --format body
  ```

  - **输入只吃 JSON**：`--lessons-json`（`mine_lessons.py --format json`）、
    `--signals-json`（`mine_workflow_signals.py --format json`）；
    `--lessons-src`（会话导出 JSONL）**可选**，仅用于补齐文本候选的 `ts`
    （聚合输出本身不含 ts ⇒ 不可得时显式写 `unknown`，不猜）。
  - **每条候选带** `detector` / `session_id` / `ts`；单条 ≤200 字符；证据片段 ≤60 字符；
    绝对路径前缀去除；`|` 转义。
  - **issue body**：Top-10（族内命中数降序，平手按 detector 名升序）+ 清单指针；
    写侧上限 **6000** 字符（`from_issue.py` 的 4000 是**读**侧截断，与此无关），
    超限按**条目边界**截断 + 显式截断说明。
  - **两类 skip**：输入缺失 / DB 不可用 / 超时 ⇒ 该分区渲染为 `skipped` + 原因，
    **不得**渲染成「0 条候选」。
  - **同型去重**：键 = `(detector, 归一化证据)`；扫描面 =
    `.rddf/reviews/*-lesson-mining-improvement-candidates.md` + `.rddf/improvement-suggestions.md`；
    命中 ⇒ 当日清单写「重复自 `<date>`」指针，**不新开条目**、**不改历史文件**
    （⚠ 扫描**排除当日文件**，否则同日重跑会自指 ⇒ 破坏幂等）。

流程信号检测器（`scripts/mine_workflow_signals.py`，输入 `.rddf/state/` + 会话库 `session_part`）：

| 检测器 | 数据源 | 判定 | 输出定位 |
|---|---|---|---|
| `stage_dangling` | `events.jsonl` | `phase_started` 的 distinct `session_id` 中，**无**同 sid 的 `phase_completed` 者 | `session_id` + `kind` + `ts` + owner |
| `verifier_without_builder` | `events.jsonl` | `kind=='stage_verify'` 且 `context.parent_session_id` 为空 | `session_id` + `ts` + owner |
| `phase_retry` | `events.jsonl` | 同 `owner_opencode_session_id` + 同 `kind`，在 `--window-hours`（默认 24）窗口内 `phase_started` 次数 **≥ 2** | `owner` + `kind` + 各次 `session_id`/`ts` + 次数 |
| `handoff_churn` | 会话库 `session_part`（`type=='tool'` 且 `name IN ('handoff_resume','handoff_dispatch')`）+ `.rddf/state/handoff/` 目录 | 同一会话族在窗口内 handoff 往返次数 **≥ 3** | 会话 id + tool 名 + ts |

> 缺 `events.jsonl`/`sessions.json`、文件为空、末行截断、行内 JSON 畸形 ⇒ 不崩溃、退出码固定、
> `skipped` 列出原因（**skip ≠ pass**，不得把「取不到证」读成「无问题」）。
> 流程类判据的判别力反例走 `tests/fixtures/` 下的**有界片段**（只含结构字段）——见 P4。

#### P6 规模维度与失败语义（2027-01-02）

判定逻辑是毫秒级；瓶颈在 `handoff_churn` 对会话库 `session_part` 的扫描（真实会话库
3.8 GB / 421,446 行 / 238,013 tool 行，无 `type`/`data` 索引 ⇒ 一条无界 `data LIKE`
全表扫描实测需数分钟）。本入口的三条硬约定：

- **规模维度**：扫描按 `rowid` 区间**分块**（每块 SQL 带 `rowid` 边界条件）+
  `--scan-timeout-seconds` deadline（默认 600s）+ 早停；`session.parent_id` 上溯一次读完
  `session` 表后内存查表（不再逐行 N+1 查询）。
- **超时 / 截断 ⇒ 显式失败**：扫描超时或被截断时**退出码非 0**，`skipped` 写明
  「扫描超时/已截断（命中集合不完整）」——**不得**把它读成「无 churn」。
- **`--detector` 剪枝**：只跑被选中的检测器；未选中 `handoff_churn` ⇒ **不打开 sqlite**
  （秒级返回），也不追加 `session db missing` 这条 skip。

`skipped` 的两类语义（别混）：

| 类别 | 形态 | `skipped` | 退出码 |
|---|---|---|---|
| **缺证** | DB 文件不存在 / 事件文件缺失 | 写原因 | **0**（skip ≠ pass，但缺证不是失败） |
| **取不到证且已尝试** | DB 锁 / 损坏 / 缺表 / 扫描超时 | 写原因（含「不完整」标注） | **非 0** |

其余形状约定：`--detector` 合法值 = `stage_dangling` / `verifier_without_builder` /
`phase_retry` / `handoff_churn`，未知值**显式报错**（用法提示 + 非 0 退出码），不再静默空表；
JSON 顶层键仍是 `state_dir` / `hits` / `counts` / `skipped`，且 `hits` / `counts`
**恒含 4 个 key**（未选中者 `[]`）。

## 验收清单

- [ ] 每条判据都有反例（必报）+ 正例（不误报）+ 真实仓（干净）
- [ ] 判别力反证跑过，快照上**点名**报红；当前仓绿
- [ ] 无快照回归的类别已在报告里写明
- [ ] `--selftest`/反例用例是真跑，不是 `skip`
- [ ] 判据不自我匹配（守卫自身文件被排除 / 扫描根非空）
- [ ] 全仓测试跑过（不只新文件），失败数为 0
- [ ] 报告含"写判据时自己犯的错"

## 已知边界

1. **只覆盖产物层**：会话里"agent 是否真的会这样做"要真实模型 + 额度；本 skill 不跑模型。
2. **推理可能被截断**：自述式教训常在 `reasoning` 里，导出默认包含；但模型未写出的判断挖不到。
3. **文本启发式**：检测器靠正则，会漏（换一种说法）也会多报（引用了错误原文）。**多报由 P3 人工收敛**。
4. **会话库 schema 会变**：脚本按**会话**探测 — 有 `session_message` 行 ⇒ V2（正文 = 内联 `content[]` ∪ `session_part` 分离表行），否则回落 V1（`message`+`part`）；2026-11-24 起正文挪进 `session_part` ⇒ 新增表结构需同步。
5. **不可用于"追责"**：候选清单是**工程输入**，不是对人或模型的评价。
