---
优先级: P1
来源: 'lesson-mining 每日流程实测（2027-01-02，issue #20 现场复核）'
阶段: phase-1
分类: core-impl
类型: functional
状态: "✅ **已完成并归档**（2027-01-02 归档） · 原记录：已批准（2027-01-02 · planner 审查通过 + 修订（metis 1 轮 17 条逐条应答全采纳）· metis 真审查 1 轮）"
roadmap_ref:
  project_id: 提案生成阶段 — 自动跨仓分析 (A1/A2/A3)
  phase: phase-1
---

# fix-lesson-mining-candidate-handoff

**优先级**: P1 | **来源**: lesson-mining 每日流程实测（2027-01-02，issue #20 现场复核）
**阶段**: phase-1 | **分类**: core-impl
**类型**: functional
**主题**: 提案生成阶段 — 自动跨仓分析
**副题**: 候选教训从未进过 issue 与草稿 —— 每日产出只带一张计数表，候选本体躺在 /tmp

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2027-01-02）

> 本轮为 3 份草稿合并的 1 轮 metis（覆盖草稿清单见文末）。metis 输出是**材料**不是判据；
> 以下逐条核实后应答，核实依据 = 本仓代码只读复核（行号以本仓当前 HEAD 为准）。

### 本草稿的 findings（17 条）逐条应答

| # | finding | 应答 | 处置 |
|---|---|---|---|
| A2-1 | 「每日挖掘 → issue body」由**不在本仓**的 `lesson-mining-daily` automation 生成 ⇒ 若这一层不进仓，本稿所有 AC 都只能在夹具上自证 | **采纳**（我原草稿漏了这一层） | In Scope 增**仓内单点生产者**（新脚本，仓内可测）；仓外 automation 的接线明确写为**人工步骤（非 AC）** 并在 Impact 标注「不在本仓，无法机判」 |
| A2-2 | 评审者的隐藏诉求是「不必开 /tmp 就能作决定」 | **采纳** | Why 段改写：候选进 issue 只是手段，终点是「评审者无需访问 /tmp 即可决定」 |
| A2-3 | 路径命名与 P6 契约（`<topic>-improvement-candidates.md`）自相矛盾 | **采纳** | 统一为 `.rddf/reviews/<date>-lesson-mining-improvement-candidates.md`，并同步改 SKILL.md P6 的 `<topic>` 约定（`<topic>` = `<date>-lesson-mining`）；AC 加 grep 断言 |
| A2-4 | 「追加到既有候选」没说是改昨天的文件（篡改历史）还是当日写指针 | **采纳** | 钉死：**只写当日文件**，以「重复自 `<date>`」指针形式指向既有条目；**不改历史文件** |
| A2-5 | Top-N 的 N 与排序口径被写成「建议」 | **采纳** | 提升为契约：默认 **N = 10**、排序键 = **族内命中数降序**、平手按 **detector 名升序**；AC 用夹具断言顺序 |
| A2-6 | 「沿用既有 4000 字上限」不准确 —— 4000 是 `from_issue.py:30 _BODY_MAX_CHARS`（**读**侧截断） | **采纳** | 更正：写侧自定义上限 **6000 字**，与读侧 4000 无关；两者分别写明 |
| A2-7 | 依赖 A1 未落地（流程信号分区为空）时本稿行为未定义 | **采纳** | 钉死：依赖缺失/DB 不可用/超时 ⇒ 分区渲染为 `skipped` + 原因，**不渲染成「0 条」**；新增 AC |
| A2-8 | AC-3「评审者判断留痕」不可机判 | **采纳** | AC-3 改为机判：每条候选含 `session_id`/`ts`/`detector` 字段（正则断言）+ body 不含 `/tmp/`、`/home/` |
| A2-9 | AC-4 用夹具自证 ≠ 每日链路接通 | **采纳**（部分） | 仓内生产者 + 夹具 ⇒ 分区非空（可机判）；仓外接线写成人工步骤并在报告留痕，不伪装成 AC |
| A2-10 | AC-6「断言占位段存在」恒真 | **采纳** | 改为端到端反例：带候选的 body 走 `from_issue` ⇒ 5 段严格等于占位符哨兵、候选文本**只**出现在「上游 Issue 原文」段 |
| A2-11 | 缺「仓内单点生产者」AC | **采纳** | 新增 AC-1（生产者脚本存在 + 输出可被 bats 断言） |
| A2-12 | 缺去重键的可复现定义与扫描范围 | **采纳** | 键 = `(detector, 归一化证据)`（复用 `mine_lessons.py` 聚合键，SKILL.md:97）；流程信号侧另定；扫描范围写死为 `.rddf/reviews/*-improvement-candidates.md` + `.rddf/improvement-suggestions.md` |
| A2-13 | 缺隐私/体积反例 AC | **采纳** | 新增 AC-4（单条 ≤200 字符、不含绝对路径前缀） |
| A2-14 | 缺「分区 skipped 显式化」AC | **采纳** | 并入 AC-2 |
| A2-15 | `evidence` 是命中行 ±60 字窗口，**天然含路径/命令/正文片段** ⇒ 写进 git 跟踪的 `.rddf/reviews/` 与 SKILL P1「不要入库」冲突 | **采纳** | 新增技术约束：清单**只写指针与片段**（≤200 字符、去绝对路径前缀、命令只留首 60 字符）；并在 Impact 标注与 P1 的张力 |
| A2-16 | 同日重跑是覆盖还是追加？0 候选怎么写？ | **采纳** | 钉死：同日重跑 = **覆盖**（幂等）；0 候选 = 写空清单 + `skipped` 原因，不静默 0 |
| A2-17 | body 截断不能落在候选中间；`|`/换行/反引号会破坏 markdown | **采纳** | 技术约束：按**条目边界**截断 + 显式说明；转义与 `mine_workflow_signals.py:291` 同口径（`|` → `\|`） |

### 本草稿的边界与影响（metis 结论已并入正文相应章节）

- 候选**不自动进草稿**：`from_issue` 的 5 段占位符纪律保留（占位符的作用是逼人把候选想过一遍）。
- 仓外 automation 的接线**不可机判** ⇒ 明确标为人工步骤，不写进 AC。

## 架构依据

`session-lesson-mining` skill 的 P6 节规定：流程信号 / 文本候选**不直写 improvement 草稿**，
产物落 `.rddf/reviews/<topic>-improvement-candidates.md`，每条含「候选改进一句话 + 理由 + 会话定位指针」，
且「候选 ≠ 结论，仍需走 `add-improve` / `rdd-planner` 的人工复核后才可立项」。

实际跑下来的链路（2027-01-02 复核 issue #20）：

```
会话库 → mine_lessons.py → 候选（177 类）
                              ├─→ 本地文件 /tmp/opencode/lesson-mining/2027-01-01.md   ← 不入库
                              └─→ GitHub issue body：只有「检测器 × 候选数」表 + /tmp 路径
                                      ↓
                              from_issue → improvement 草稿：正文全是 _待 brainstorm 填写_
```

- `gh issue view 20` 的 body 全文只有一张 7 行计数表，末尾一句
  「本地完整清单：`/tmp/opencode/lesson-mining/2027-01-01.md`（含证据截断，**不入库**）」。
- `skills/add-improve/scripts/from_issue.py::write_scaffold` 生成的 5 段结构体是
  `_待 brainstorm 填写_` / `_待 brainstorm 确认_`（实测 i20 草稿 83 行几乎全是占位符）。
- 仓库里 `.rddf/reviews/*improvement-candidates*` **一个都没有** ⇒ P6 契约从未被执行过。

后果（可直接数出来）：

| 每日候选 | 结局 |
|---|---|
| i17（2026-12-29） | 已推迟 —— 「占位稿正文仍待 brainstorm，候选教训未复核」 |
| i18（2026-12-30） | 已推迟 —— 同上 |
| i20（2027-01-01） | 仍是占位符（工作树里待评审） |
| i19（2026-12-31） | **唯一走通的** —— 因为有人手工把它补成了真提案 |

⇒ 每轮每日产出都要人**重新去 /tmp 里翻候选**，或者干脆把这一轮推迟掉；
`from_issue` 的占位符把「候选」这一层整个吞掉了 —— issue 里看不到候选，草稿里当然也没有。

## 范围

- **In Scope**：
  1. **仓内单点生产者**（新增脚本，如 `skills/session-lesson-mining/scripts/render_daily_candidates.py`）：
     输入 = 候选 JSON（文本线 + 流程信号线），输出 = ① 候选清单 md（仓内路径）
     ② issue body 文本。**仓内可测**（bats 直接断言其输出）。
  2. **候选清单入库**：落 `.rddf/reviews/<date>-lesson-mining-improvement-candidates.md`
     （同步改 SKILL.md P6 的 `<topic>` 约定：`<topic>` = `<date>-lesson-mining`），
     含文本候选与流程信号候选两个分区。
  3. **issue body 携带候选**：body = Top-N 候选（每条含 `session_id` / `ts` / `detector` /
     候选一句话 + 建议判据形态）+ 清单指针（仓内路径），取代「只有计数表 + /tmp 路径」。
  4. **同型候选去重**：以 `(detector, 归一化证据)` 为键，
     扫描范围 = `.rddf/reviews/*-improvement-candidates.md` + `.rddf/improvement-suggestions.md`；
     命中同型 ⇒ **在当日清单里写「重复自 `<date>`」指针**，不新开条目、**不改历史文件**。
  5. **接线流程信号线**：流程信号分区来自 `mine_workflow_signals.py`（依赖
     `fix-workflow-signals-detector-usability` 先把入口修好）；依赖缺失 / DB 不可用 / 超时
     ⇒ 该分区渲染为 `skipped` + 原因。
- **Out Scope**：
  - 改 `mine_lessons.py` / `mine_workflow_signals.py` 的**判定口径**（属另一份草稿）。
  - `from_issue` 的 5 段**自动预填**（占位符纪律保留 —— 见技术约束）。
  - 自动立项、自动写 improvement 草稿、自动改判据。
  - 把会话正文原文写进 issue / 清单。
  - 仓外 `lesson-mining-daily` automation 的**实现**（不在本仓；见 Impact）。

## 关键场景

- GIVEN 一日的会话窗口与候选 JSON WHEN 跑仓内生产者
  THEN 产出 `.rddf/reviews/<date>-lesson-mining-improvement-candidates.md`（两分区 + 声明）
- GIVEN 该清单 WHEN 生成 issue body
  THEN body 含 **Top-10** 候选，每条带 `session_id`/`ts`/`detector`，并给出清单指针
- GIVEN 流程信号线不可用（依赖未落地 / DB 缺失 / 超时）WHEN 生成清单与 body
  THEN 流程信号分区显示 `skipped` + 原因，**不渲染成「0 条」**
- GIVEN 已有同型候选在册 WHEN 生成当日清单
  THEN 当日清单出现「重复自 `<date>`」指针，**不新开条目**，历史文件不被改写
- GIVEN 候选 evidence 含绝对路径 / 长命令 / 正文片段 WHEN 渲染
  THEN 单条 ≤200 字符、不含 `/home/`、`/Users/` 等绝对路径前缀，markdown 结构不被破坏

## 技术约束

- MUST NOT 把会话正文原文写入 issue body 或清单（体积 + 隐私）⇒ 只带**指针与短片段**。
- MUST NOT 改 `from_issue` 的 5 段占位符纪律 —— 占位符的作用是**逼人把候选想过一遍**，
  自动预填会让「看似可评审、其实没想过」的稿子混进待审池（本仓已有先例：i17 / i18 两次推迟）。
- MUST 每条候选都能追到会话定位指针（无指针的候选不得进入清单与 issue）。
- MUST 候选清单保持 P6 的「候选 ≠ 结论」声明与两分区形状。
- MUST 同型判定用 `(detector, 归一化证据)` 聚合键（与 `mine_lessons.py` 一致），扫描范围写死。
- MUST 同日重跑**覆盖**（幂等），不追加重复条目；0 候选 ⇒ 空清单 + `skipped` 原因。
- MUST 单条候选 ≤200 字符；evidence 中的绝对路径前缀（`/home/`、`/Users/` 等）必须去除；
  命令只留首 60 字符；`|` 转义为 `\|`（与 `mine_workflow_signals.py:291` 同口径），换行折叠。
- MUST issue body 按**条目边界**截断（写侧上限 6000 字；`from_issue.py:30` 的 4000 字是**读**侧截断，
  与本稿无关）+ 显式截断说明。
- MUST 未选中的检测器 / 不可用的数据源在清单与 body 中显式标为 `skipped` + 原因。
- SHOULD 生产者脚本与 `mine_lessons.py` / `mine_workflow_signals.py` 的输出**解耦**（只吃 JSON），
  便于夹具自证。

## Why

这条线每天都在产出「看起来有 177 类候选」的日报，但**没有任何一个候选真正到达过决策点**：
日报进 GitHub issue，草稿进 `.rddf/improvements/`，而候选本体停在 `/tmp`。
结果是三轮自动产出里两轮被推迟，一轮靠人工补全才走通 —— 自动化只自动化了「产生工作」，
没自动化「交到人手上」。

更本质的问题在于：**信息在链路上被降级了**。候选从「带会话定位指针的 177 类」，
经 issue 的计数表、到草稿的占位符，每一跳都丢掉可评审性；到最后评审者看到的是一个空壳，
自然只能「推迟，等有空再说」。推迟又让下一轮的候选继续堆积在 /tmp。

这也解释了 i19 为什么是唯一走通的：有人**手工**把中间那一步补上了。
一个每天都要人手工补的环节，就该被自动化 —— 但要自动化的是「把候选送到位」，
不是「替人做判断」（`from_issue` 的占位符纪律正是这条边界的守卫）。

metis 补的一条更狠：**「每日挖掘 → issue body」这一层根本不在本仓**（是仓外 automation）。
不把「候选 → 清单 + body」做成仓内脚本，本稿的验收就只能在夹具上自证，
而链路照旧不通 —— 这正是本仓反复挖到的「看起来接了，其实没通电」。

## What Changes

1. **新增仓内单点生产者** `skills/session-lesson-mining/scripts/render_daily_candidates.py`
   - 输入：文本候选 JSON（`mine_lessons.py --format json`）+ 流程信号候选 JSON（`mine_workflow_signals.py --format json`）。
   - 输出：① 候选清单 md（`.rddf/reviews/<date>-lesson-mining-improvement-candidates.md`）
     ② issue body 文本（`--format body`）。
   - 纯函数式：只吃 JSON、只写 stdout（由调用方落盘）⇒ bats 可直接断言输出。
2. **候选清单形状**（两分区 + 声明）：
   - 头部：「候选 ≠ 结论」声明 + 日期 + 窗口 + 工具版本；
   - 文本候选分区：每条含 `detector` / `session_id` / `ts` / 候选一句话 / 理由 / 建议判据形态 / 定位指针；
   - 流程信号分区：同上；不可用时写 `skipped: <原因>`。
   - **同日重跑覆盖**；0 候选写空清单 + skipped 原因。
3. **issue body 生成**（仓内生产者的 `--format body`）：
   - Top-N = **10**，排序键 = 族内命中数降序，平手按 detector 名升序；
   - 每条候选一行块，含 `session_id` / `ts` / `detector` / 候选一句话 / 建议判据形态；
   - 末尾给清单指针（仓内路径）与「候选 ≠ 结论」提示；
   - 写侧上限 6000 字，按条目边界截断 + 显式说明。
4. **同型去重**：键 = `(detector, 归一化证据)`；扫描 `.rddf/reviews/*-improvement-candidates.md`
   与 `.rddf/improvement-suggestions.md`；命中 ⇒ 当日清单写「重复自 `<date>`」指针，
   不新开条目、不改历史文件。
5. **SKILL.md 同步**：P6 节的落点路径约定改为 `<topic>-improvement-candidates.md`
   （`<topic>` = `<date>-lesson-mining`），并写明 Top-N/排序契约、隐私约束、skipped 语义。
6. **仓外接线（人工步骤，非 AC）**：`lesson-mining-daily` automation 改为调用仓内生产者
   并把清单与 body 写进 issue —— 该步骤在仓外，**无法机判**，须在验收报告中如实标注。

## Capabilities

- **候选可达**：每日候选进入仓库（`.rddf/reviews/`）与 issue body，评审者不依赖 `/tmp`。
- **候选可追**：每条候选带会话定位指针 ⇒ 从 issue 一路可回到出事那次的现场。
- **可机判的渲染层**：仓内生产者脚本 ⇒ 「body 有没有候选」「格式对不对」成为断言。
- **不重复提案**：同型候选以指针形式合并，不新开同型提案 ⇒ 待审池不再被同型占位稿灌水。
- **双线产出**：文本候选 + 流程信号候选同时进入每日清单（「工具报错了」与「工作流没收敛」都可见）。

## Impact

- **影响面**：新增一个仓内脚本 + `session-lesson-mining` skill 的 P6 口径 + issue 生成侧接线。
  **不改**检测器判定口径、不改 `from_issue` 的 5 段模板 ⇒ 既有消费方不破。
- **依赖**：流程信号线依赖 `fix-workflow-signals-detector-usability` 先落地
  （否则流程信号分区为空 ⇒ 该分区渲染 skipped + 原因）。顺序：**先 A1，后本稿**。
- **不可机判的部分（须在验收报告如实标注）**：仓外 `lesson-mining-daily` automation 的接线
  （本仓无权实现，也不属本仓 AC）。
- **风险**：
  - 清单入库会把会话派生片段（路径 / 命令 / 正文片段）写进 git 跟踪目录
    ⇒ 用「≤200 字符 + 去绝对路径前缀 + 命令截断」收窄；这与 SKILL P1「导出的 JSONL 不要入库」
    存在张力（清单只入库**指针与片段**，不入库原始导出）⇒ 须在验收里用反例夹具钉住。
  - issue body 加候选后体积上升 ⇒ 写侧 6000 字上限 + 条目边界截断（不得截在候选中间）。
  - 同型去重可能误合并 ⇒ 键取 `(detector, 归一化证据)`（与聚合同源），宁可漏合并不可错合并。
  - `|`/换行/反引号会破坏 markdown ⇒ 转义与 `mine_workflow_signals.py:291` 同口径。
- **不做**：不自动立项、不自动写 improvement 草稿、不自动改判据、不预填 5 段。

## Acceptance

- [ ] **AC-1（仓内生产者）**：`render_daily_candidates.py` 存在且可运行；
      `--format body` 与清单输出**均可被 bats 直接断言**（同一夹具输入 ⇒ 确定性输出）。
- [ ] **AC-2（清单形状与 skipped）**：夹具输入 ⇒ 产出 `.rddf/reviews/<date>-lesson-mining-improvement-candidates.md`，
      含两分区 + 「候选 ≠ 结论」声明 + 每条候选带 `detector`/`session_id`/`ts`；
      流程信号输入缺失/DB 不可用/超时时 ⇒ 该分区为 `skipped` + 原因，**不得**渲染成 0 条；
      同日重跑两次 ⇒ 清单内容**逐字相同**（覆盖语义）。
- [ ] **AC-3（body 形状）**：`--format body` 输出含 **Top-10** 候选（夹具断言条数与顺序：
      族内命中数降序、平手按 detector 名升序），每条含 `session_id`/`ts`/`detector`；
      输出**不含** `/tmp/`、`/home/`、`/Users/`；超上限时按条目边界截断 + 含截断说明。
- [ ] **AC-4（隐私与体积）**：构造含绝对路径 / 长命令 / 正文片段的候选 ⇒
      单条候选 ≤200 字符、无绝对路径前缀、命令已截断、`|` 已转义（反例夹具）。
- [ ] **AC-5（同型去重）**：既有清单含同型候选时，当日清单出现「重复自 `<date>`」指针、
      **不新开**同型条目、**历史文件逐字未改**（断言前后哈希）。
- [ ] **AC-6（占位符纪律保留 · 端到端反例）**：把含候选的 body 喂给 `from_issue` ⇒
      生成的 5 段**严格等于**占位符哨兵，候选文本**只**出现在「上游 Issue 原文」段
      （断言 5 段正文不含候选文本）。
- [ ] **AC-7（回归）**：`bats tests/integration/test_session_lesson_mining.bats`、
      `bash skills/session-lesson-mining/scripts/selftest.sh` 与 `./test.sh --gates` 全绿；
      `SKILL.md` P6 的落点路径与实现同形（grep 断言 + doctor drift 不报）。
