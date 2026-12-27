# add-workflow-process-lesson-mining — 立项期复盘证据基线（verify 证据段）

> **归属**：`add-workflow-process-lesson-mining` **AC-11** 要求的「本机实时基线证据段」落盘载体
> （AC 原文：本机实时基线（`events.jsonl` 悬空 stage = 33、`stage_verify` 无父 = 8/15、handoff tool 调用 = 94+45）
> 记入 `.rddf/reviews/add-workflow-process-lesson-mining-verify.md` 证据段并注明确认时点；**不**作为 AC，基线随会话变化）。
> 同时承载 2026-12-27 会话记录复盘所产 4 份改进提案（见 `.rddf/improvement-suggestions.md`）引用的全部实测数字。
>
> **不是验收判定**：对应 change 尚未立项 / 实施（improvement 状态「待审」）⇒ 本文件不做 AC pass/fail 判定、不写 verdict cache。
>
> - **确认时点**：2026-12-27 08:08 UTC（本地 +0800，15:08）；本机 state / 会话库的数字为同一时点复测
> - **复核仓库基线**：`master` @ `dc38ace4`
> - **数据面**：`.rddf/state/events.jsonl`（75 行）、`.rddf/state/sessions.json`（47 条）、
>   `.rddf/state/sessions.archive.json`（58 条）、`~/.local/share/opencode/opencode.db`（会话库，约 3.3 GB）
> - **口径提醒**：本机 state 与会话库随使用持续变化 ⇒ 下列「本机实时基线」**只代表确认时点**，不作为 AC 判据。

---

## 0. 结论速览（确认时点 2026-12-27）

| 基线项 | 实测值 | 证据节 |
|---|---|---|
| 会话库形状切换点（`session_message` assistant 消息：内联 `content[]` 非空 / 有 `session_part`） | 11-23：5663/5668；11-24：1063/4528（有 part 3456）；11-25：0/2439（有 part 2437） | §1 |
| skill **调用**（`session_part` `type='tool'` `name='skill'`） | 317 次（其中 rdd-* **262** 次），分布见 §2，全部落在 2026-11-24 之后 | §2 |
| `events.jsonl` 配对（distinct `session_id`） | `phase_started` **52** / `phase_completed` **23** | §3.1 |
| 悬空 stage（started 无 completed，distinct sid） | **33**（builder 21 / verify 6 / quick 5 / design 1） | §3.2 |
| completed 无 started | **4** | §3.3 |
| `stage_verify` 无父（`parent_session_id` 为空） | **8 / 15** | §3.4 |
| 状态面终态 vs 事件面 | **105**（58 completed / 45 orphaned / 2 abandoned）vs **23** ⇒ 缺 **82** | §4 |
| handoff **tool** 调用（`session_part`） | `handoff_dispatch` **95** / `handoff_resume` **46** / `handoff_save` **46**（立项稿录得 94/45/45；活性基线随会话漂移 +1，见 §5） | §5 |
| 改进稿 corpus（409 份） | 缺 `关键场景` **145** / 5 段全缺 **11** / 范围节歧义 **113**；brainstorm 门禁 83 pass / 326 fail | §6 |

---

## 1. 会话库形状切换点（opencode.db）

### 1.1 表结构（2026-12-27 读 `sqlite_master`）

```
session_message(id, session_id, type, seq, time_created, time_updated, data)
session_part(message_id, session_id, ordinal, type, call_id, time_created, time_updated, data)
```

### 1.2 按日统计（`session_message` 中 `type='assistant'`，UTC 日）

命令（python3 sqlite3，`mode=ro`）：

```sql
select date(time_created/1000,'unixepoch') d, count(*),
       sum(case when json_valid(data) and json_type(data,'$.content')='array'
                 and json_array_length(data,'$.content')>0 then 1 else 0 end)
from session_message where type='assistant' group by d order by d;
```

输出（关键日期）：

| 日期 | assistant 消息 | 内联 `content[]` 非空 | 有 `session_part` 行 |
|---|---|---|---|
| 2026-11-23 | 5668 | 5663 | 0 |
| 2026-11-24 | 4528 | 1063 | 3456 |
| 2026-11-25 | 2439 | 0 | 2437 |
| 2026-12-27 | 1617 | 0 | 1615 |

⇒ 切换发生在 **2026-11-24**：当日仍有 1063 条内联正文，同时 3456 条改由 `session_part` 承载；
11-25 起内联正文为 **0**（正文全在 `session_part`）。`session_export.py` 的 V2 分支只读
`session_message.data.content[]` ⇒ 2026-11-24 后导出的 assistant 正文全丢（只剩 user 消息）。

---

## 2. skill 调用分布（`session_part`）

命令（一次扫描 `type='tool'`，取 `substr(data,1,400)` 的 `state.input.id`）：

```python
# 连接 mode=ro；where type='tool' and instr(substr(data,1,300),'"name":"skill"')>0
# 正则 r'"input":\{"id":"([^"]+)"'
```

| skill | 调用次数 |
|---|---|
| rdd-builder | 88 |
| rdd-verifier | 72 |
| rdd-workflow-writing-plans | 52 |
| add-improve | 46 |
| rdd-planner | 28 |
| rdd-workflow-brainstorm | 15 |
| rdd-arch | 4 |
| rdd-quick | 3 |
| guide | 2 |
| opencode | 2 |
| propose | 1 |
| session-lesson-mining | 1 |
| codebase-memory | 1 |
| execute | 1 |
| roadmap | 1 |
| **合计**（全部 skill） | **317** |

- 总计 **317** 次（其中 **rdd-\*** 子集 = 88+72+52+28+15+4+3 = **262** 次）；
  最早 2026-11-25T12:34:59Z / 最晚 2026-12-27T04:01:48Z（UTC）⇒ 全部在 2026-11-24 形状切换之后。
- 同一扫描内 `session_part` 的 `type='tool'` 行共 **195000** 行（确认时点 `count(*)`）。

---

## 3. events.jsonl 配对基线

文件：`.rddf/state/events.jsonl`（75 条事件，`event_type` 仅 `phase_started`(52) / `phase_completed`(23)）。

### 3.1 两面计数（distinct `context.session_id`）

```
phase_started  distinct session_id = 52
phase_completed distinct session_id = 23
```

### 3.2 悬空 stage（started 无 completed）—— **33**

| kind | 数量 |
|---|---|
| stage_builder | 21 |
| stage_verify | 6 |
| stage_quick | 5 |
| stage_design | 1 |
| **合计** | **33** |

明细（按 ts 升序，`session_id` / `kind` / `ts`）：

```
rds_91c75df12c02  stage_builder  2026-09-24T08:33:29.332770+00:00
rds_de2e36432a97  stage_verify   2026-11-05T04:10:59.362447+00:00
rds_d4fe4eccfedb  stage_builder  2026-11-16T10:35:08.384403+00:00
rds_711648221d0b  stage_builder  2026-11-18T07:43:20.012278+00:00
rds_ebcfcfb1d2d3  stage_design   2026-11-18T12:46:11.788235+00:00
rds_b0adea1c39cf  stage_quick    2026-11-18T13:34:25.480182+00:00
rds_f451bbce52e8  stage_quick    2026-11-18T17:11:08.836546+00:00
rds_baf755df80bf  stage_builder  2026-11-26T21:27:33.400901+00:00
rds_88335d0c5bc9  stage_builder  2026-11-28T14:18:02.555458+00:00
rds_dccdcad927e3  stage_builder  2026-12-02T13:57:31.386271+00:00
rds_5a48581f5429  stage_verify   2026-12-03T23:42:51.142213+00:00
rds_f27f0bdba3ae  stage_verify   2026-12-04T07:46:05.069729+00:00
rds_f04123a28887  stage_verify   2026-12-05T00:27:41.181958+00:00
rds_6e4b58989099  stage_builder  2026-12-05T16:10:08.105273+00:00
rds_3101228d0070  stage_verify   2026-12-05T17:34:26.693751+00:00
rds_fcb93ef9af05  stage_quick    2026-12-06T01:16:23.418141+00:00
rds_1486f106491d  stage_quick    2026-12-06T16:06:22.270367+00:00
rds_56e85f9036f7  stage_builder  2026-12-07T03:51:49.749947+00:00
rds_413152a0d154  stage_builder  2026-12-08T03:56:25.640910+00:00
rds_004c19395388  stage_verify   2026-12-08T04:21:53.691062+00:00
rds_2b2402bd3a27  stage_builder  2026-12-08T09:37:20.719333+00:00
rds_cc77b02f21a1  stage_builder  2026-12-08T11:51:06.579507+00:00
rds_41685e4b98da  stage_quick    2026-12-08T16:47:11.262596+00:00
rds_a5225a2fc110  stage_builder  2026-12-17T11:11:03.120983+00:00
rds_fc491d13cf66  stage_builder  2026-12-20T09:45:43.741424+00:00
rds_5a3e3d042982  stage_builder  2026-12-22T12:09:55.032385+00:00
rds_e5e8807e5c0c  stage_builder  2026-12-22T14:33:49.304814+00:00
rds_c9ec25931f67  stage_builder  2026-12-23T00:48:13.481561+00:00
rds_314ec0e24af6  stage_builder  2026-12-23T03:44:57.666564+00:00
rds_640b01b97f25  stage_builder  2026-12-23T06:16:28.229299+00:00
rds_b8b89699db5b  stage_builder  2026-12-24T05:57:35.502104+00:00
rds_55ab143afe0a  stage_builder  2026-12-25T18:24:44.500144+00:00
rds_f9d05c2d7d07  stage_builder  2026-12-26T02:32:34.858803+00:00
```

### 3.3 completed 无 started —— **4**

```
rds_c4340f624ccf  stage_builder  2026-09-24T12:02:04.880409+00:00  owner=my-eci-group-poc_1311842
rds_ce85d419022c  stage_verify   2026-09-24T13:54:40.522637+00:00  owner=my-eci-group-poc_1311842
rds_0bbde69da4f5  stage_verify   2026-09-24T16:16:31.679324+00:00  owner=my-eci-group-poc_1311842
rds_4c69858ff0f9  stage_builder  2026-11-29T05:05:49.442604+00:00  owner=ses_dddc01d58ffedeJD3UYYfyHuRW
```

### 3.4 `stage_verify` 无父 —— **8 / 15**

15 条 `phase_started`（kind=`stage_verify`）中 8 条 `parent_session_id` 为空：

```
rds_de2e36432a97  rds_eb99fb1b32d6  rds_5a48581f5429  rds_f27f0bdba3ae
rds_f04123a28887  rds_49be747e869c  rds_3441a1737587  rds_66a9426e88b2
```

### 3.5 重复起同 kind 阶段（`phase_retry` 基线）

同一 `owner_opencode_session_id` + 同 `kind`：`phase_started` ≥ 2 次共 12 组，其中**在 24h 窗内**触发 `phase_retry` 口径者 **10 组**。示例：

- `ses_d62bbfa6fffe7MqOt7vxiY1B5C` / `stage_builder`：**5 次**（2026-12-22T12:09 ~ 12-23T06:16，约 18 小时），收 0 次
- `ses_d58ef7196ffeDOIemNavY0eGf0` / `stage_builder`：4 次（12-24 08:14~15:59）；`stage_verify`：4 次（12-24 08:55~16:43）
- `ses_dc971980dffeh4G0cPG6KDxDI3` / `stage_verify`：4 次（12-03 15:51 ~ 12-05 00:27）
- `ses_dbbd95646ffeqhUFTadzl1siUG` / `stage_builder`：3 次（12-08 03:56~11:51）；`stage_quick`：2 次（跨 28.9h，**不**满足 24h 窗）
- 另 6 组（24h 窗内）：`ses_e1cb73153ffemaSBABXUurOdqo`/builder、`ses_e1878853bffeLBVB1b9EnT5Uzb`/quick、
  `ses_dddc01d58ffedeJD3UYYfyHuRW`/builder、`ses_dbab14a46ffed7At2MppUN5cE8`/quick、
  `ses_d6f5827ecffeGsCmAfJy9zb1Rb`/verify、`ses_dbbd95646ffeqhUFTadzl1siUG`/builder
  ⇒ 详见 `events.jsonl` 分组复算（口径：同 owner + 同 kind、任两次 `phase_started` 间隔 ≤ 24h）。

### 3.6 事件回放尾部（复核注记）

`python3 -m _lib.cli session show --events`（按 ts 升序）当前输出**最后 8 条**为：

```
2026-12-24T15:59:49  stage_builder  rds_3ff579a3201a  phase_started
2026-12-24T16:43:30  stage_verify   rds_40f39ea2d651  phase_started
2026-12-24T17:25:34  stage_builder  rds_3ff579a3201a  phase_completed
2026-12-24T17:25:35  stage_verify   rds_40f39ea2d651  phase_completed
2026-12-25T14:18:12  stage_verify   rds_66a9426e88b2  phase_started
2026-12-25T16:53:14  stage_verify   rds_66a9426e88b2  phase_completed
2026-12-25T18:24:44  stage_builder  rds_55ab143afe0a  phase_started
2026-12-26T02:32:34  stage_builder  rds_f9d05c2d7d07  phase_started
```

⇒ 「最后 8 条全是未配对 `phase_started`」与实测**不符**（尾部 8 条含 2 条 completed）。
可复核的事实是：**尾部最后 2 条事件确实是没有 `phase_completed` 的 `phase_started`**；
**最新 8 条悬空 started** 为 `rds_f9d05c2d7d07`(12-26) / `rds_55ab143afe0a`(12-25) / `rds_b8b89699db5b`(12-24) /
`rds_640b01b97f25` / `rds_314ec0e24af6` / `rds_c9ec25931f67` / `rds_e5e8807e5c0c`（12-22~12-23）/
`rds_5a3e3d042982`（12-22）。结论方向不变：**33 条 started 无 completed，且状态面记录已终态的 82 条
永远不会有完成事件**（见 §4）。

---

## 4. 状态面终态 vs 事件面 completed（105 vs 23）

文件：`.rddf/state/sessions.json`（`.rddf/state` 活跃面）+ `.rddf/state/sessions.archive.json`（归档面）。

| 面 | 口径 | 值 |
|---|---|---|
| `sessions.json` | 47 条 | completed 10 / orphaned 37（active 0） |
| `sessions.archive.json` | 58 条 | completed 48 / orphaned 8 / abandoned 2 |
| **状态面终态全集** | 47+58 | **105**：completed 58 / orphaned 45 / abandoned 2 |
| 事件面 | `events.jsonl` `phase_completed` distinct sid | **23** |
| **缺口** | 105 − 23 | **82 条终态从未落 `phase_completed` 事件** |

---

## 5. handoff tool 调用（`session_part`）

`type='tool'` 且 `name` 为 `handoff_*`（`session_part` 全表 `type='tool'` 一次扫描，`instr(substr(data,1,300), '"name":"<tool>"')`）：

| tool | 次数（确认时点 2026-12-27） |
|---|---|
| `handoff_dispatch` | **95** |
| `handoff_resume` | **46** |
| `handoff_save` | **46** |

> **漂移说明**：立项稿（2026-12-27 早前）录得 **94 / 45 / 45**（AC-11 原文引用的即这组数）。
> 本文件确认时点复测得 95 / 46 / 46 —— 恰是本会话接手时发生的一次 handoff 往返（dispatch + resume + save 各 +1）。
> 这正是该基线**不能作为 AC** 的直接证据（活性数据随会话继续变化）。

（确认为 **tool 调用**、不是 skill 调用；`add-workflow-process-lesson-mining` 的 `handoff_churn`
检测器数据源据此定为 `session_part` 的 tool 行 + `.rddf/state/handoff/` 目录。）

---

## 6. 改进稿 corpus 基线（409 份，2026-12-27）

`.rddf/improvements/*.md` 共 **409** 份（含本批新增 4 份，4 份均过 brainstorm HARD-GATE）。

### 6.1 生成器（ADR-0065 D2 mapping）输入段缺失

按 `generate_full_proposal.py` 的候选标题逐份检查 `^## <候选>$`：

| 生成器段 | 候选标题 | 缺失份数 | 缺失率 |
|---|---|---|---|
| `why` | `Why` ∪ `架构依据` | 12 | 2.9% |
| `scope` | `范围` ∪ `What Changes` ∪ `Scope` | 15 | 3.7% |
| **`scenarios`** | `关键场景` ∪ `Scenarios` | **145** | **35.5%** |
| `constraints` | `技术约束` ∪ `Capabilities` ∪ `Constraints` | 29 | 7.1% |
| `acceptance` | `验收` ∪ `验收标准` ∪ `Acceptance` ∪ `Acceptance Criteria` | 13 | 3.2% |
| **5 段全缺** | — | **11** | 2.7% |

### 6.2 范围节候选歧义（`warn_ambiguous=True`）

同时存在 `## 范围` 与 `## What Changes` 的稿：**113** 份（27.6%）⇒ 生成器按候选序取 `范围` 并打 stderr 告警。

### 6.3 brainstorm HARD-GATE 校验（pre-create）

逐份实跑 `bash skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh <f>`：

- **pass 83 / fail 326**（合计 409）；本批新增 4 份均 pass。
- 失败原因（按校验器逐条报错计数）：`缺核心章节` 2151 次（多章节合并报）、`主题值不匹配` 312（其中 233 条为空 `**主题**:`，约 79 条为描述句）、`malformed YAML frontmatter` 4、`## Acceptance checkbox < 3` 3。
- 校验器为 pre-create only + CI 只跑合成夹具 ⇒ 存量 326 份落差对 CI 不可见。

---

## 7. 复核方式（可重跑命令）

```bash
# §3（events.jsonl 配对）——无需外部库
python3 - <<'PY'
import json
rows=[json.loads(l) for l in open('.rddf/state/events.jsonl') if l.strip()]
st={r['context']['session_id'] for r in rows if r['event_type']=='phase_started'}
co={r['context']['session_id'] for r in rows if r['event_type']=='phase_completed'}
print('started',len(st),'completed',len(co),'dangling',len(st-co),'completed_only',len(co-st))
PY

# §4（状态面终态）
python3 - <<'PY'
import json; from collections import Counter
for f in ('.rddf/state/sessions.json', '.rddf/state/sessions.archive.json'):
    s = json.load(open(f))['sessions']
    print(f, len(s), Counter(x['state'] for x in s))
PY

# §1 / §2 / §5（opencode.db，mode=ro；会话库约 3.3GB，全表扫描耗时数分钟）
#   §1 用 §1.2 的 SQL；§2 / §5 用 §2 的 Python 片段（数据源 = ~/.local/share/opencode/opencode.db）；
#   §5 SQL：
#     select sum(instr(substr(data,1,300),'"name":"handoff_dispatch"')>0),
#            sum(instr(substr(data,1,300),'"name":"handoff_resume"')>0),
#            sum(instr(substr(data,1,300),'"name":"handoff_save"')>0)
#     from session_part where type='tool';

# §6（corpus）
python3 tests/fixtures/refresh_proposals_corpus_snapshot.py   # 刷新快照（会写盘）
ls .rddf/improvements/*.md | wc -l                            # 409
for f in .rddf/improvements/*.md; do bash skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh "$f" >/dev/null 2>&1 && echo pass || echo fail; done | sort | uniq -c
```

---

## 8. 备注 / 已知口径差异

1. **「尾部 8 条全是 started」的旧表述已更正**：见 §3.6（实测尾部 8 条含 2 条 completed；但最后 2 条确为未配对 started，33 条悬空不变）。
   4 份改进提案中的数字未受影响（33 / 8/15 / 105 vs 23 / 145 等均复核一致）。
2. **corpus 份数**：早前稿写的「408 份」与本文件确认时点 409 份的差异来自本批新增 4 份改进稿入仓
   （刷新快照 `proposals_corpus_snapshot.json` 已随 `dc38ace4` 更新到 409）；缺失口径的绝对数 145/11/113 未变。
3. **基线非 AC**：`events.jsonl` / `sessions.json` / 会话库随时间变化 ⇒ AC-6 只对 `tests/fixtures/` 内联片段断言（按 metis 采纳口径），本文件数字仅作立项期证据。
4. **skill 调用计数漂移**：立项稿录得 rdd-* 合计 **260** 次（planner 27 / brainstorm 14 等）；
   本文件确认时点复测为 **262** 次（rdd-planner 28 / rdd-workflow-brainstorm 15，各 +1），
   全部 skill 合计 **317** 次。属活性数据，不影响「全部落在 2026-11-24 之后」的结论。
5. **本机 state 数据未随本次交付改动**：`.rddf/state/events.jsonl`（75 行，最新事件 2026-12-26T02:32Z）
   与 `sessions*.json` 在本文件确认时点前后不变；§3 / §4 的数字可直接重跑复现。
