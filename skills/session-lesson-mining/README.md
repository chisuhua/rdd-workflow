# session-lesson-mining

从**真实会话历史**挖教训，并把它们固化成 `rdd-workflow-e2e` 的机械判据。

流程与硬约束见 `SKILL.md`；这里只记**实现与验证事实**。

## 组成

| 文件 | 作用 |
|---|---|
| `scripts/session_export.py` | opencode 会话库（sqlite）→ 归一化 JSONL。**按会话**探测形状：V2（`session_v2`/`session_message` + `session_part` 分离表）与 V1（`session`/`message`/`part`）可混用；`--list` / `--session` / `--last` / `--since` / `--since-activity` / `--max-sessions` / `--max-text` |
| `scripts/mine_lessons.py` | JSONL → 候选教训清单（7 个检测器，按「同类证据」聚合，`--top` / `--min-count` / `--detector` / `--format md\|json`） |
| `scripts/mine_workflow_signals.py` | `.rddf/state/` + 会话库 `session_part` tool 行 → **流程信号候选**（4 个检测器：`stage_dangling` / `verifier_without_builder` / `phase_retry` / `handoff_churn`；`--state-dir` / `--db` / `--window-hours`（默认 24）/ `--detector` / `--scan-timeout-seconds`（默认 600）/ `--format md\|json`）；只读、幂等、缺/空/畸形输入按 skip 写原因 |
| `scripts/render_daily_candidates.py` | 候选 JSON（文本线 + 流程信号线）→ **仓内候选清单** `.rddf/reviews/<date>-lesson-mining-improvement-candidates.md` + **issue body**（Top-10 / ≤6000 字 / 条目边界截断）；同型去重写「重复自」指针；单条 ≤200 字符、证据 ≤60 字符、无绝对路径；输入缺失/DB 不可用/超时 ⇒ 分区渲染为 `skipped` + 原因 |
| `scripts/selftest.sh` | 判别力自测：7 个文本检测器 + 4 个流程信号检测器各须被夹具触发；干净会话不误报；导出器保留 user 正文 / exit 码 / 中段内容 |

## 数据来源（实测）

- 本机会话库：`~/.local/share/opencode/opencode.db`（可用 `OPENCODE_DB` 覆盖）。
- **V2** 表：`session_v2` + `session_message` + `session_part`（当前在用）。
  - 导出器**按会话探测形状**：该会话在 `session_message` 有行 ⇒ V2，否则回落 V1（`part` 行）；单次命令混入不同形状会话时各按自身形状导出。
  - `session_message.type` = `user` / `assistant`；assistant 正文 = 内联 `data.content[]` ∪ `session_part` 行（`session_part(message_id, session_id, ordinal, type, call_id, time_created, time_updated, data)`，按 `(message_id, ordinal)` 去重）；**2026-11-24 起内联 `content[]` 为空**，正文都在 `session_part`；**user 的正文在 `data.text`**（没有 content 数组）。
  - 工具结果：`data.content[]` / `session_part.data` 的 `state` = `{status, input, content[], metadata{exit,…}}`。
- **V1** 表：`message` / `part`（更早的会话），工具状态在 `state.output` / `state.metadata.exit`。

## 活动时间窗导出（`--since-activity`）

`--since` 按**会话创建时间**筛（保持原语义，`--list` 也仍按创建时间）；`--since-activity YYYY-MM-DD`
按「窗口内仍有消息」选会话（跨天会话不再漏），窗口下界 = 本地时区当日 00:00:00：

```bash
python3 scripts/session_export.py --since-activity 2026-12-26 --max-text 0 --out /tmp/opencode/s.jsonl
```

- 入选判据 = 该会话存在 `session_message.time_created >= 窗口下界` 的消息（V1 用 `message.time_created`）；
  `session_v2.time_updated` 只作排序键（`activity_ts = max(time_updated, max(msg.time_created))`），
  非消息活动（改名 / 归档 bump）不会把窗口内无消息的会话选进来；缺 `time_updated` 列或值为 0/NULL ⇒ 回落消息时间 + stderr 提示。
- 先筛后截：`--max-sessions M`（默认 500；`0` = 不截断）；截断时 stderr 打印
  「候选 N 个，按上限 M 截断，丢弃 K 个」，退出码 0。
- `--since` 路径在存在「窗口内有消息但被创建时间筛掉」的会话时打 stderr 提示（含会话数 / 消息数），不改输出与退出码。
- 组合语义：`--session` 显式指定不过窗；`--since` + `--since-activity` 取交集；`--last N --since-activity W`
  先按活动口径筛再取 `activity_ts` 最大的 N 个；`--last N --max-sessions M` 上限 = `min(N, M)`；
  `--since-activity 1970-01-01` ≡ 不限窗口。

## 流程信号（`mine_workflow_signals.py`）

```bash
# 全量（md 清单；默认读 .rddf/state + ~/.local/share/opencode/opencode.db）
python3 scripts/mine_workflow_signals.py --state-dir .rddf/state --format md
# 只看某检测器（json，便于机读）
python3 scripts/mine_workflow_signals.py --state-dir .rddf/state --detector phase_retry --format json
# 指定会话库与时间窗
python3 scripts/mine_workflow_signals.py --state-dir .rddf/state --db /path/opencode.db --window-hours 24
# 大库上收紧 handoff_churn 扫描 deadline（超时 ⇒ 退出码非 0 + skipped 写「扫描超时/已截断」）
python3 scripts/mine_workflow_signals.py --state-dir .rddf/state --detector handoff_churn --scan-timeout-seconds 120
```

- 4 个检测器判定口径见 `SKILL.md` 的 P6 表；**候选 ≠ 结论**（每条候选带定位指针）。
- `--detector` 只跑被选中的检测器（未选中 `handoff_churn` ⇒ 不打开会话库）；缺证（DB/事件文件缺失）
  ⇒ 退出码 0 + `skipped` 写原因；**取不到证且已尝试**（DB 锁/损坏/缺表、扫描超时）⇒ 退出码**非 0**。
- 产物只落 `.rddf/reviews/<topic>-improvement-candidates.md`；**不**直写 improvement 草稿。
- 缺 `events.jsonl`/`sessions.json`、空文件、截断/畸形行 ⇒ 不崩溃、退出码 0、`skipped` 写原因（**skip ≠ pass**）。

## 验证记录（2026-11-19）

在**产生过错的那次会话**上实跑（`~/.config/opencode`，2026-11-19）：

| 步骤 | 结果 |
|---|---|
| 导出（`--max-text 0`） | **6024 行**（含 136 条 user 消息），JSONL 4.3 MB |
| 挖掘（`--top 15`） | **1718 条候选 → 78 类** |
| 抽检命中 | `printf: 'H': invalid format character`（判据夹具自身的格式串 bug）、`Permission denied: shell`（权限面）、`FileNotFoundError`（路径假设）、「**又踩了同一个坑**：bun 非 TTY 时把失败行写到 stderr」「我漏了一个 requirement」 |

**验证过程中发现并修掉的两个导出器 bug**（都不是"设计问题"，是实跑才暴露的）：

1. **user 正文全丢**：初版只遍历 `data.content[]`，而 V2 的 user 行把正文放在 `data.text` ⇒ 纠正类检测器恒为 0。修后 136 条 user 消息全部导出。
2. **`--max-text 0` 反而截断**：`len(s) <= 0` 为假 ⇒ 走进截断分支，产出「截断 -359 字」并丢掉开头。修后 `n <= 0` 明确表示"不截断"（挖掘默认用它，因为失败行常出现在长输出中段）。

自测：`bash scripts/selftest.sh` ⇒ 7 检测器全触发 + 干净会话零误报 + 导出器三条断言通过。

## 已知限制

- 检测器是**文本启发式**：换一种说法就漏（如把"我漏了"写成"这里少了一处"），引用错误原文又会多报。多报由 P3 人工收敛。
- 只看**产物/现象**，不判"agent 是否真的会这样想"；行为层要真实模型 + 额度。
- `--max-text` 默认 2000 时保留"头 + 尾"；挖掘请用 `0`。
- 导出的 JSONL 含绝对路径与完整命令：只写 `/tmp/opencode/`，**不要入库**。
- 挖掘侧判定口径（i14）：`self_correction` / `guard_selfhit` 只扫 `kind ∈ {"text", "reasoning"}`
  （`kind=tool` 的输出不计入）；`user_correction` 不采信 `parent_session_id` 非空的子代理会话
  user 消息（导出记录含 `parent_session_id` 字段；旧导出无该字段时用文本前缀
  `You are a subagent spawned` 兜底）。

## 判定口径（i19，`mine_lessons.py`）

- `test_failure` bun 计数看数值：`^\s*(\d+)\s+fail\b` 取最大计数，须 `fail > 0` 才命中
  （`0 fail` 是绿跑，不命中）。
- `failure_signature` 的「脚本语法/类型错误」须带闭集错误上下文：`Traceback (most recent call last):`
  行，或行首异常行 `^\s*(?:[A-Za-z_][\w.+-]*:\s*)?[A-Za-z_][\w.]*(Error|Exception)\b`。
- 治理边界分型（`failure_signature` 与 `tool_error` 共用）：闭集常量
  `GOVERNANCE_BOUNDARY_MARKERS = ("Permission denied: shell", "external_directory")` ⇒ 标签
  `治理边界拒绝`；真权限故障（`EACCES` / `chmod:` / 闭集外的 `Permission denied`）优先判「权限拒绝」。
  不新增 detector（仍 7 个）。
- `evidence` 取命中行 ±60 字窗口；`tool_error` 取失败输出命中行，空输出回退 `one_line(inp)` 并在
  `why` 标注「无输出，回退输入」。
- 截断可见化：md 表外说明行 `> 截断说明：\`<det>\` 真实 N 类，已截断为 M 类（\`--top M\`）。`；
  json 只追加 `_meta`（`top` / `min_count` / `pre_truncation_classes` / `truncated`，7 检测器全列，
  恒为 `--detector` 过滤前全量）。
