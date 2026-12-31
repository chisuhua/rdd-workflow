---
issue_ref: 14
gh_repo: chisuhua/rdd-workflow
状态: "✅ **已完成并归档**（2026-12-31 归档）"
---
# lesson-mining-mine_lessons-的-self_correction-guard_selfhit-把-tool-输出当-assistant-自述-93-77-误报-i14

**优先级**: P1 | **来源**: from-issue (chisuhua/rdd-workflow#14)
**issue_ref**: 14
**gh_repo**: chisuhua/rdd-workflow
**类型**: bugfix
**主题**: 编排能力完善
**状态**: 已批准（2026-12-31 · planner 审查：metis 1 轮已逐条处置并并入；AC/范围/判定口径可执行；待按 rdd-builder 立项/实施）

## 架构依据

`skills/session-lesson-mining/` 是本仓「从真实会话历史挖教训」的唯一流水线：

```
会话库 sqlite → session_export.py（归一化 JSONL）→ mine_lessons.py（7 个检测器）
   → 候选清单 → 人工/AI 复核 → bats 判据 → 接线 rdd-workflow-e2e
```

导出 JSONL 的记录形状（`session_export.py:14-19`）：
`{session, seq, msg, ts, role, agent, kind, tool, input, exit, status, text}`，
`kind ∈ {text, reasoning, tool}`；V2 里 `role` 取自 `session_message.type` ⇒
**tool 结果行的 `role` 也是 `assistant`**（`kind=tool`）。

### 缺陷 1 — `self_correction` / `guard_selfhit` 没按 `kind` 收窄扫描面

`skills/session-lesson-mining/scripts/mine_lessons.py:143`：

```python
if rec.get("role") == "assistant" and text:
    m = SELF_CORRECTION.search(text)   # :144
    ...
    m2 = GUARD_SELFHIT.search(text)    # :150
```

只看 `role == "assistant"`，不区分 `kind` ⇒ 读到的文件内容 / 命令输出（`kind=tool`）里的词
（「误报」「假绿」「我漏了」…）被当成模型自述。上游 issue 实测（2026-12-28，窗口 2026-12-26）：
`guard_selfhit` 命中 1043 条中 968 条为 `kind=tool`（93%）；`self_correction` 137 条中 105 条（77%）。
最大一类 `guard_selfhit` 356 次 = 读 `.rddf/reviews/front-switch-governance-review.md` 的
tool 输出命中「误报」。

### 缺陷 2 — `user_correction` 把机器生成的 user prompt 当用户纠正

`mine_lessons.py:135` 只判 `role == "user" and text`。会话库里 `role == "user"` 的消息不只是真人输入：
子代理任务 prompt（`You are a subagent spawned by another session.` 开头）、delegate 委托简报
（`## 委托简报（来自委托方会话）` 开头）等都会命中 `USER_CORRECTION` 词表（「重新」「不对」…）。

### 复核背景（**非仓内取证**，只作语义背景，不作 AC 判据）

2026-12-31 对本地已导出 JSONL（`/tmp/opencode/lesson-mining/2026-12-{29,30,31}.jsonl`，只读）
重跑同一批正则复核：`guard_selfhit` 的 tool 占比 74.2% / 75.1% / 77.8%，`self_correction` 为
45.5% / 35.3% / 36.4%；`user_correction` 61 条命中中落在 `session_v2.parent_id` 非空会话的 52 条
（85.2%），文本以 `You are a subagent spawned` 开头的 39 条（63.9%）。

> 与上游 issue 的 12-26 窗口（93% / 77%）同源不同窗口；真库持续写入 ⇒ 绝对值漂移。
> **AC 一律用关系式，不用这些百分比。** 复算需要真库（join `parent_id`），不能只靠 JSONL 复现；

```bash
python3 - <<'PY'   # 复现「parent_id 非空会话」分类（只读；需要真库）
import json, os, sqlite3
db = os.path.expanduser(os.environ.get("OPENCODE_DB") or "~/.local/share/opencode/opencode.db")
con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
parent = {r[0]: r[1] for r in con.execute("select id, parent_id from session_v2")}
for line in open("/tmp/opencode/lesson-mining/2026-12-29.jsonl"):
    r = json.loads(line)
    if r.get("role") == "user" and "重新" in (r.get("text") or ""):
        print(r["session"], bool(parent.get(r["session"])))
PY
```

### 前提核实（2026-12-31 只读实测）

| 事实 | 证据 |
|---|---|
| 真库 `session_v2` **有** `parent_id` 列（`session` 表也有） | `PRAGMA table_info(session_v2)` 返回列清单含 `parent_id` |
| **既有夹具全部没有** `parent_id` 列 | `tests/integration/test_session_lesson_mining.bats:108/149/159/177/199/216/250`、`skills/session-lesson-mining/scripts/selftest.sh:72/106/129` 的 `create table session_v2 (id, title, directory, time_created)` |

⇒ 导出侧的 `parent_id` 查询**必须**先经 `_has_column(con, table, "parent_id")` 守卫（该 helper 已存在：
`session_export.py:96`）—— 缺列 ⇒ 该字段为 `""`，**不得**让既有夹具炸 `sqlite3.OperationalError`。

### 主题归属

`**主题**: 编排能力完善` —— 取自 `.rddf/roadmap/phases/phase-2.md` 行首 `主题:` 的值
（同 `skills/session-lesson-mining` 的姊妹稿 i15）。

## 范围

- **In Scope**:
  - `mine_lessons.py`：`self_correction` / `guard_selfhit` 的扫描面限定为
    `role == "assistant"` **且** `kind ∈ {"text", "reasoning"}`（`kind` 缺键时按 `"text"` 处理 —— 见判定口径）。
  - `user_correction`：排除**子代理会话**的 user 消息 —— 两条信号：
    ① 导出记录携带会话级 `parent_session_id` 字段（V2 取 `session_v2.parent_id`，V1 取 `session.parent_id`；
       根会话 / 缺列 / NULL / 空串 ⇒ `""`），非空 ⇒ 该会话的 user 消息不计入 `user_correction`；
    ② 旧导出（**无该键**）用文本前缀兜底：`text.lstrip()` 以 `You are a subagent spawned` 开头 ⇒ 不计入。
  - 导出器 `session_export.py` 记录追加 `parent_session_id` 字段（纯追加、可缺省；不改既有字段名 / 语义），
    并更新头部 JSONL 形状说明（`:14-19`）。
  - 夹具 + bats + `selftest.sh`：覆盖「反例必报 / 正例不误报」两组（见 AC）。
  - 同步文档：`skills/session-lesson-mining/SKILL.md`（检测器表 + JSONL 字段说明）与 `README.md`。
- **Out Scope**:
  - 不改 7 个检测器的词表 / 正则（只改扫描面与排除面）与聚合口径 `aggregate()`。
  - **4 个 tool 侧检测器（`tool_error` / `failure_signature` / `test_failure` / `retry_loop`）本就只在
    `kind == "tool"` 分支扫描（`:111-133`），扫描面不变** —— 只改 3 个检测器的不对称是**有意设计**。
  - 不处理**根会话**内的机器生成 prompt（delegate 委托简报 / handoff prompt / 续接 prompt）——
    它们是 `parent_id` 为空、文本前缀也不在 `You are a subagent spawned` 之列的残留噪音（见 Impact 残留）。
  - 不改导出器的筛选 / 时间窗逻辑（i15 已落地 `--since-activity` 等）；不给 JSONL 加 schema 版本号字段。
  - 不回填历史候选清单 / 不重跑历史 issue（历史 JSONL 用新代码重跑即可，但不是本稿 AC）。
  - 不改 `rdd-workflow-e2e` 判据接线；不改 `~/.config/opencode` 侧的 automation。
  - 不改 user 侧 role 判定（V1 `mdata.role` / V2 `type` 产出的 `"user"` 语义不变）。

### 判定口径（本稿唯一）

```
is_text_kind(rec)   := (rec.get("kind") or "text") in ("text", "reasoning")   # kind 缺键 ⇒ 按 text
self_correction / guard_selfhit 命中
    := role == "assistant" and is_text_kind(rec) and 既有正则命中(text)

_is_subagent_user(rec) -> bool        # 单点函数；SUBAGENT_PREFIX 常量单点
    := if "parent_session_id" in rec: bool(rec.get("parent_session_id"))      # null / "" ⇒ 根
       else: text.lstrip().startswith("You are a subagent spawned")          # 旧导出兜底

user_correction 命中
    := role == "user" and not _is_subagent_user(rec) and 既有正则命中(text)
```

- 混合新旧格式（同一 JSONL 有带 `parent_session_id` 的行也有不带的）⇒ **逐行判定**（接受的迁移行为）。
- 子代理会话**不含真人输入**（前提假设；若将来有，整会话排除会误伤，届时另议）。
- `parent_session_id` 非空判定**只依赖非空**，不 join 父会话是否存在。

## 关键场景

- GIVEN 一条 `role=assistant, kind=tool` 的 tool 输出，文本含「误报」「假绿」「我漏了」（例如读到了审查报告正文）
  WHEN 跑 `mine_lessons.py`
  THEN `guard_selfhit` / `self_correction` **不**命中该行
- GIVEN 一条 `role=assistant, kind=text`（或 `kind=reasoning`）自述含「我漏了」「误报」
  WHEN 跑 `mine_lessons.py`
  THEN `self_correction` / `guard_selfhit` 仍命中（正例不误伤）
- GIVEN 子代理会话（`parent_session_id` 非空）的 user 消息含「重新」「不对」
  WHEN 导出 + mine
  THEN `user_correction` 不命中
- GIVEN 根会话（`parent_session_id` 为 `""`）的真实用户消息含「不对，错了」
  WHEN 导出 + mine
  THEN `user_correction` 命中
- GIVEN 旧导出 JSONL（无 `parent_session_id` 键）的 user 消息以 `You are a subagent spawned` 开头（含前导空白）并含「重新」
  WHEN 跑修复后的 `mine_lessons.py`
  THEN 不命中（前缀兜底）
- GIVEN 库的 `session_v2` / `session` **没有** `parent_id` 列（既有夹具形态）
  WHEN 导出
  THEN 退出码 0，每行 `parent_session_id` 为 `""`（不抛 `OperationalError`）
- GIVEN 新（带 `parent_session_id`）/ 旧（无该键）格式混合的 JSONL
  WHEN 跑 `mine_lessons.py`
  THEN 新行按字段判定、旧行按前缀兜底；`parent_session_id: null` 与 `""` 行为一致（根会话）

## 技术约束

- MUST `self_correction` / `guard_selfhit` 只扫 `kind ∈ {"text", "reasoning"}`（缺键按 `text`）的 assistant 行；
  MUST NOT 把 `kind=tool` 的文本计入（无论 tool 的 status / exit 是什么）。
- MUST `user_correction` 排除 `parent_session_id` 非空会话的 user 消息，并为旧导出保留文本前缀兜底。
- MUST 兜底逻辑单点化：`_is_subagent_user(rec)` + 常量 `SUBAGENT_PREFIX`（`text.lstrip()` 比较，防前导空白）。
- MUST 导出查询 `parent_id` 前经 `_has_column(con, table, "parent_id")` 守卫；缺列 ⇒ `parent_session_id = ""`，退出码 0。
- MUST 导出记录追加 `parent_session_id` 字段（V2: `session_v2.parent_id`；V1: `session.parent_id`；
  NULL / `""` / 根会话 ⇒ `""`），并写入 `session_export.py` 头部的 JSONL 形状说明。
- MUST 无 `parent_session_id` 键的旧 JSONL 仍可被新 `mine_lessons.py` 正常处理（不得 KeyError / 不得整体失效）；
  `parent_session_id` 为非字符串（`None` / 数字）时不得抛异常。
- MUST NOT 改检测器正则、`DETECTORS` 清单、`aggregate()` 聚合口径；MUST NOT 改 `--list` 输出格式。
- MUST NOT 破坏现行正例（`selftest.sh` 里 `kind=text` 的 `self_correction` / `guard_selfhit` 夹具行仍必须命中）。
- MUST 保持 `mine_lessons.py` 只读（不改输入 JSONL）且幂等（同输入两次输出逐字节一致）。
- MUST 保持 `session_export.py` 只读会话库 + 幂等。
- SHOULD 新字段为纯追加（additive）：不改既有字段名，不要求调用方改造；不新增 schema 版本字段。

## Why

`mine_lessons.py` 产出的候选是整条复盘链的**唯一入口**：候选 → 人工/AI 复核 → bats 判据。
两个检测器的绝大多数命中来自 tool 输出时，候选池被噪音灌满（上游实测 `guard_selfhit` 93%、
`self_correction` 77% 来自读到的文件 / 命令输出），真正「模型自述自己漏了」的信号被淹没；
`user_correction`（SKILL.md 称其**最有价值**的检测器）8 条里 7 条是子代理任务 prompt
⇒ 最有价值的信号被机器 prompt 污染。

上游已连续产出每日候选 issue（#17 / #18 等的 body 里明确写着「已知噪音：`guard_selfhit` /
`self_correction` 会把 tool 输出当模型自述」）⇒ 噪音已实际污染每日运营。
姊妹稿 i15 修的是同一条流水线的导出侧（时间窗），本稿修的是挖掘侧（扫描面 + 排除面）。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| A（推荐）kind 收窄 + `parent_session_id` 字段排除 + 前缀兜底 | mine 只扫 `text`/`reasoning`；导出追加 `parent_session_id` 字段（缺列守卫降级 `""`）；旧导出按 `You are a subagent spawned` 前缀兜底 | **推荐**：与 issue 两条建议一一对应；`parent_id` 口径在真库上覆盖 85% 的 user_correction 误命中（前缀只覆盖 64%）；纯追加字段对旧调用方兼容；改动面 = 2 脚本 + 夹具/测试 + 2 文档 |
| B 只做前缀兜底（不动导出器） | `user_correction` 仅按文本前缀排除 | 拒绝：真库复核只覆盖 64% 的子代理 prompt（39/61）；且依赖文案字面量，弱 |
| C 在 mine 里用关键词黑名单过滤 tool 行 | 命中 tool 行时检查「是不是读文件」再丢弃 | 拒绝：启发式误伤正面（tool 输出也可能有真实线索）；`kind` 已是结构化信号，直接按 kind 收窄 |

**推荐 A。**

### 具体动作

1. `mine_lessons.py`：
   - `:143` 的 assistant 分支加 `kind ∈ ("text", "reasoning")` 条件（缺键按 `text`）；
   - `:135` 的 user 分支加 `_is_subagent_user(rec)` 判定（单点函数 + `SUBAGENT_PREFIX` 常量）；
   - 不改任何正则与聚合逻辑。
2. `session_export.py`：
   - `export_v2` / `export_v1` 的每条记录追加 `parent_session_id` 字段（取会话 `parent_id`，
     经 `_has_column` 守卫；缺列 / NULL / `""` ⇒ `""`）；更新头部 `:14` 的 JSONL 形状说明。
3. 夹具 + 测试：
   - `skills/session-lesson-mining/scripts/selftest.sh`：加 tool 行含纠正词不命中 / text+reasoning 正例命中 /
     `parent_session_id` 与前缀排除的用例；
   - `tests/integration/test_session_lesson_mining.bats`：加反例 / 正例 / 兜底 / 缺列降级断言；
   - 修正既有「`--since`/`--list`/`--last` 与基线脚本逐字节一致」用例（见 AC-7）。
4. 文档：`SKILL.md`（检测器表 / 判定口径）+ `README.md`。

## Capabilities

- **MUST**：`self_correction` / `guard_selfhit` 仅从 assistant 的 `text` / `reasoning` 记录产生候选（`kind=tool` 零命中）。
- **MUST**：`user_correction` 不采信子代理会话（`parent_session_id` 非空）的 user 消息；旧格式按前缀兜底。
- **MUST**：导出记录带会话级 `parent_session_id` 字段；根会话 / 缺列 / NULL ⇒ `""`；旧格式仍能正常挖掘。
- **MUST**：既有正例检测不回归（text / reasoning 自述仍命中；根会话真实用户纠正仍命中）。
- **MUST NOT**：改检测器词表 / 正则 / `DETECTORS` 清单 / `aggregate()` 口径；改 `--list` 输出。
- **MUST NOT**：修改输入 JSONL 或会话库（只读）。

## Impact

- **触及**：`skills/session-lesson-mining/scripts/mine_lessons.py`、
  `skills/session-lesson-mining/scripts/session_export.py`、
  `skills/session-lesson-mining/scripts/selftest.sh`、
  `tests/integration/test_session_lesson_mining.bats`、
  `skills/session-lesson-mining/SKILL.md`、`skills/session-lesson-mining/README.md`（共 6 个文件）。
- **风险**：中低 —— 改的是两个脚本的「扫描面 / 新增字段」。两处已知连带改动：
  ① 既有「与基线脚本逐字节一致」bats 用例会因新增 `parent_session_id` 字段而红 ⇒ 须同批改写为
  「解析 dict、pop 该字段后逐行 dict 比较」；② 既有夹具无 `parent_id` 列 ⇒ 必须有 `_has_column` 守卫
  （AC-5 / AC-7 覆盖）。
- **已知残留（本稿不修，另案（backlog：lesson-mining-root-session-machine-prompt-noise））**：根会话内仍有机器生成 prompt（delegate 委托简报
  `## 委托简报（来自委托方会话）`、`[handoff] 你是接手会话` 等）会落入 `user_correction`
  （12-29..31 复核中 61 条里 9 条属此类）。是否立项由主会话裁决（候选名：
  `lesson-mining-root-session-machine-prompt-noise`）；本稿不建第二篇。
- **下游**：`lesson-mining-daily` 产出 issue 的噪音下降依赖本稿落地（automation 侧无改动）。

## Acceptance

- [ ] **AC-1**（kind 收窄 · 反例）夹具含 `role=assistant, kind=tool` 且文本含「误报」「假绿」「我漏了」的行 ⇒ 修复后 `mine_lessons.py --format json --min-count 1 --top 1000` 的 `guard_selfhit` / `self_correction` 计数为 **0**；`--format md` 的检测器表仍列出全部 7 个检测器（防删检测器）。
- [ ] **AC-2**（正例不误伤）另用**不同命中词**的正例夹具（`kind=text` 与 `kind=reasoning` 的 assistant 自述行，含「我漏了」「误报」）⇒ 两类检测器仍命中（因聚合键只有 `why`，正反例不得共用命中词）；断言固定 `--min-count 1 --top 1000`。**夹具直接是 JSONL（绕过导出器）⇒ `kind=reasoning` 的覆盖不依赖 `--include-reasoning`**。
- [ ] **AC-3**（user_correction · parent 排除）夹具：`parent_session_id` 非空（如 `ses_parent`）的 user 记录（含「重新」「不对」）⇒ 不产生 `user_correction`；`parent_session_id` 为 `""` / `null` 的同类记录 ⇒ 产生命中。
- [ ] **AC-4**（旧 JSONL 兜底 + 缺键不退化 + 混合格式）夹具：无 `parent_session_id` 键、文本以 `You are a subagent spawned`（含前导空白变体）开头的 user 记录（含「重新」）⇒ 不命中；无该键、普通文本含「不对」⇒ 命中；无该键的输入不报错（退出码 0）；`parent_session_id` 为数字 / `null` 不抛异常；assistant 行**无 `kind` 键**时按 `text` 处理并仍命中（不得从「误报」退化成「漏报」）；混合新旧格式逐行判定（同文件两种行为并存）。
- [ ] **AC-5**（导出追加字段 · 缺列降级 · V2/V1）夹具（V2 与 V1 各一，**分别**构造带/不带 `parent_id` 列的库）：带列库中 `parent_id` 非空的会话其 `parent_session_id` 等于该 id；`NULL` 与 `""` 均产出 `""`；**不带列库**（既有夹具形态）退出码 0 且每行 `parent_session_id == ""`（不抛 `OperationalError`）；既有字段集合 ⊇ 原字段集合（仅追加）；`session_export.py` 头部 JSONL 形状说明含 `parent_session_id` 字样。
- [ ] **AC-6**（真库复现 · 关系式，可 skip）对真 `opencode.db` 导出窗口（`--since-activity` 或 `--last`），同一次导出内自洽断言：① `guard_selfhit` / `self_correction` 的每个候选 `first`（`session#seq`）对应的 `(session, seq)` 组存在至少一条 `kind ∈ {text, reasoning}` 的记录，且不存在「该组全部为 `kind=tool`」的候选；② 导出记录中 `parent_session_id != ""` 的会话集合 **==** 库中该窗口会话里 `parent_id` 非空的集合，且这些会话的 user 行均不产生 `user_correction`。真库缺失 ⇒ 显式 skip + 原因，**不**记为 pass。**本条在 CI 中恒 skip ⇒ 判别力在 AC-1..AC-5 的夹具上**（且真库并发写 ⇒ 不做跨次导出的绝对集合断言）。
- [ ] **AC-7**（不回归 · 既有用例适配）`skills/session-lesson-mining/scripts/selftest.sh` 全绿（7 检测器 `✓` 齐全）；`mine_lessons.py` 同输入两次输出逐字节一致、输入 JSONL 字节不变；`--list` 与修前**逐字节一致**（`cmp`）；`--since` / `--last` 输出按「逐行 `json.loads` → `pop("parent_session_id", None)` → 与基线逐行 dict 相等」比较（**不得**用 `cmp` 裸比文本）；基线脚本须取自**固定 commit sha**（`git show <sha>:...`）—— 既有用例的 `merge-base HEAD master` 在合入 master 后会自比退化（判据自我满足），须同批改为固定 sha 或加注说明。
- [ ] **AC-8**（文档）`SKILL.md` 的检测器表 + 判定口径段与 `README.md` 写明：`self_correction` / `guard_selfhit` 只认 `text` / `reasoning`；`user_correction` 排除子代理会话（`parent_session_id` / 前缀兜底）；JSONL 形状含 `parent_session_id` 字段。用 `grep` 断言这些**字段名 / 常量名**（`parent_session_id`、`You are a subagent spawned`）与判定口径段标题存在。

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-31）

metis 6 节输出（隐藏意图 4 / 歧义 7 / AI slop 5 / 缺失的验收标准 9 / 边界情况 10 / 建议修改 14）
⇒ **逐条核实后应答**。核实依据 = 本仓代码只读复核 + 真库 PRAGMA 只读实测。

| # | metis 发现 | 核实 | 处置 |
|---|---|---|---|
| H-1 | 只改 3 个检测器、未说明另 4 个为何不动 | 属实（另 4 个本就在 `kind == "tool"` 分支 `:111-133`） | **采纳**：Out Scope 明写「4 个 tool 侧检测器扫描面不变；只改 3 个是有意设计」 |
| H-2 | JSONL 要长期可依赖，稿无版本字段 | 属实（`session_export.py:14-19` 无 schema 版本） | **部分采纳**：不加版本字段（Out Scope 明写）；头部说明标「纯追加、可缺省」 |
| H-3 | 不该打断 i15 的逐字节基线用例 | 属实 | **采纳**：AC-7 改「pop 新字段后逐行 dict 比较」；`--list` 保持 `cmp` |
| H-4 | 弱化 user_correction 噪音（把 85% 说成残留 9 条） | 属实（措辞误导） | **采纳**：Why 明写「user_correction 是最有价值检测器，被机器 prompt 污染」；残留 9 条只为「根会话机器 prompt」单列 follow-up |
| A-1 | `parent` 取自哪列未核实；真库 schema 未确认 | **属实（本仓无代码读 `session_v2.parent_id`；但真库实测有该列）** | **采纳**：新增「前提核实」段（真库 `session_v2` / `session` 有 `parent_id`，实测 2026-12-31）；既有夹具无该列亦列入 |
| A-2 | 缺列处理无规则 ⇒ 既有夹具会炸 `OperationalError` | 属实（全部夹具 `session_v2` 无 `parent_id`） | **采纳**：`_has_column` 守卫（helper 已存在 `:96`）⇒ 缺列 `parent_session_id=""`；MUST + AC-5 |
| A-3 | `kind` 缺键时行为未定义 ⇒ 静默丢行 | 属实 | **采纳**：`rec.get("kind") or "text"`（缺键按 text，保留命中）；AC-4 断言 |
| A-4 | `parent` 三态（`""`/`null`/缺键）未写清 | 属实 | **采纳**：判定口径写死「**有键** ⇒ truthy 才排除；**无键** ⇒ 走前缀兜底；`null`/`""` 同根」 |
| A-5 | `loc` 在 V2 不唯一（同消息多 part 共用 `seq`）⇒ AC-6① 无定义 | 属实（`export_v2` 的 `seq` = `session_message.seq`） | **采纳**：AC-6① 改为 `(session, seq)` 组级自洽断言 |
| A-6 | 「计数为 0」三重歧义（`--top` 截断 / `--min-count` / 聚合键只用 `why`） | 属实（`aggregate()` 聚合键 `why`；`render_md` 表列 7 检测器） | **采纳**：断言固定 `--min-count 1 --top 1000`；正反例用不同命中词；「7 检测器齐全」用 `--format md` 表断言 |
| A-7 | AC-7「去掉新增字段后逐字节一致」不可实现 | 属实（JSON 重序列化不逐字节） | **采纳**：改「逐行 dict 比较（pop 后）」 |
| S-1 | 复核表 + snippet 当论证主体；数据私有不可复现；snippet 不能复现 parent 分类 | 属实 | **采纳**：标题改「复核背景（非仓内取证，只作语义背景）」；百分比移出 AC；snippet 换成含 `parent_id` join 的版本 |
| S-2 | `parent` 命名模糊；仓内约定 `parent_session_id` | 属实（`SKILL.md:176`、`sessions_schema.json:68`） | **采纳**：字段名改 `parent_session_id` |
| S-3 | 两套口径 + 残留不修 ⇒ 前缀黑名单散布 | 属实 | **采纳**：单点 `_is_subagent_user(rec)` + 常量 `SUBAGENT_PREFIX`；写入技术约束 |
| S-4 | AC-8 grep 自然语言词是形式主义 | 属实 | **采纳**：改 grep **字段名 / 常量名**（`parent_session_id`、`You are a subagent spawned`）+ 判定口径段标题 |
| S-5 | AC-6② 是自我满足断言（按构造为 0） | 属实 | **采纳**：改「导出 parent 非空会话集合 == 库 parent_id 非空集合」+ 该集合 user 行不产生 `user_correction` |
| M-1..M-9 | 缺失的 9 条 AC（AC-0 前提核实 / 列缺失降级 / kind 缺键 / 三态归一 / 计数口径 / 聚合不串味 / AC-7 改写 / `--list` 不受影响 / reasoning 对称性） | 属实 | **全部采纳**：分别落入 前提核实 段（M-1）与 AC-1/2/4/5/7（M-2..M-9）；AC-2 明写「夹具绕过导出器，`reasoning` 覆盖不依赖 `--include-reasoning`」 |
| E-1 | 库缺列 | 属实 | 同 A-2 / AC-5 |
| E-2 | 同 `seq` 多 part | 属实 | 同 A-5 / AC-6① |
| E-3 | 截断（`--max-text` / `one_line(180)` 的 evidence 不可反查） | 属实 | **采纳**：判据用 `scan()` 候选的 `loc`（`first`）与 `why` 计数，不用 evidence 反查；前缀兜底针对 `text` 开头，不受 `_clip_tool` 尾部截断影响 |
| E-4 | 空/畸形输入；`parent` 非字符串 | 属实 | **采纳**：AC-4 断言退出码 0、非字符串不抛异常；不改 `mine_lessons.py:242` 空文件退出码 |
| E-5 | 前缀匹配鲁棒性（前导空白 / 措辞微调） | 属实 | **采纳**：`text.lstrip()` + 常量单点；AC-4 含前导空白变体 |
| E-6 | 真库并发写 ⇒ 绝对集合断言 flaky | 属实 | **采纳**：AC-6 同一次导出内自洽断言，不做跨次导出绝对集合 |
| E-7 | 跨会话引用（父会话可能不在窗口内） | 属实 | **采纳**：判定口径写明「只依赖非空，不 join 父会话是否存在」 |
| E-8 | 子代理会话可能含真人消息 | 理论可能 | **采纳**：判定口径写明「子代理会话不含真人输入」为前提假设；将来有则另议 |
| E-9 | 混合新旧格式逐行判定 | 属实 | **采纳**：判定口径 + AC-4 写明 |
| E-10 | i18n / 换行 / V1 role 缺失行 | 无影响 | **记录**：不改 user 侧 role 判定（V1 `mdata.role` / V2 `type`），Out Scope 明写 |
| R-1..R-14 | 建议修改 P0 5 / P1 5 / P2 4 | — | **全部采纳**：已分别落入 前提核实 / 判定口径 / 技术约束 / AC-1..AC-8 / Impact（见上表对应项）；R-14 残留改为命名 follow-up 候选 |

## 上游 Issue 原文

**title**: [lesson-mining] mine_lessons 的 self_correction/guard_selfhit 把 tool 输出当 assistant 自述 ⇒ 93%/77% 误报

<!-- 引用自 https://github.com/chisuhua/rdd-workflow/issues/14 (2026-12-28) -->

**来源**：`lesson-mining-daily` 首次产出的候选复核（2026-12-28，`~/.config/opencode`）。候选 ≠ 结论；本 issue 给出可复算的实测数据。

### 现象

`mine_lessons.py` 的 `scan()` 中 `self_correction` / `guard_selfhit` 的判定条件只有 `rec.get("role") == "assistant" and text` —— 而 **tool 结果行的 role 也是 assistant**（`kind=tool`）⇒ 读到的文件内容 / 命令输出里的词（如「误报」「假绿」「我漏了」）被当成模型自述。

### 实测（2026-12-28；`--since 2026-12-26 --max-text 0 --include-reasoning`，导出 22887 行；mine 2629 候选 / 180 类）

| 检测器 | 命中 | 其中 `kind=tool` | 占比 |
|---|---:|---:|---:|
| `guard_selfhit` | 1043 | 968 | 93% |
| `self_correction` | 137 | 105 | 77% |
| `user_correction` | 8 | 0 | 0%（8 条里 7 条是子代理任务 prompt） |

- 最大一类 `guard_selfhit` 356 次 = 读 `.rddf/reviews/front-switch-governance-review.md` 的 tool 输出命中「误报」。
- `user_correction` 的 8 条命中里 7 条是子代理任务 prompt（含「重新」「不对」等指令词），仅 1 条是真实用户消息。

### 建议

1. `self_correction` / `guard_selfhit` 的扫描面限定为 `kind in ("text", "reasoning")`（跳过 `kind=tool` 的输出）。
2. `user_correction` 排除子代理任务 prompt（如以 `You are a subagent spawned` 开头的 user 消息 / `session_v2.parent_id` 非空的会话）。

<!-- lesson-mining-candidate-C2 -->
