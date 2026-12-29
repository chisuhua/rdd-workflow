---
优先级: P1
来源: backlog (ADR-0070 关联 change)
阶段: 反馈闭环
分类: feature
类型: feature
状态: "✅ **已完成并归档**（2026-12-30 归档） · 原记录：已批准（2026-12-29 · 用户指令「批 close-issue-label-consumption-contract 立项」· planner 起草 + metis 1 轮）"
---
# close-issue-label-consumption-contract

**优先级**: P1 | **来源**: backlog (ADR-0070 关联 change)
**阶段**: 反馈闭环 | **分类**: feature
**类型**: feature
**主题**: [完整多会话支持, 定时循环与事件触发, 提案生成阶段 — 自动跨仓分析]
**关联 ADR**: ADR-0070（issue 入队标签契约 —— 入队票据与来源标签分离）

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-29）

metis 1 轮给出 6 节共 **27 条**（隐藏意图 4 / 歧义 11 / AI slop 6 / 缺失的验收标准 13 / 边界情况 14 / 建议修改 13）⇒ **逐条核实后应答**：核实依据 = 本仓代码只读复核（每条附定位），处置表见本节末。

⚠ **本段的边界（请评审者先读）**：metis 是在**本稿初版**（AC-1..AC-12）上运行的；本轮委托允许改稿正文（planner 阶段），故 metis 指出的**判据缺陷**已**直接改正文**（AC 重编为 AC-1..AC-14，新增 AC-8/AC-9/AC-12，技术约束增 2 条，Impact 增 3 条风险，范围增 4 条实施项）⇒ **AC 编号已重排**，下方处置表中的旧编号以「→ 现 AC-x」标注对应关系。

### 隐藏意图（4 条）

- **H-1** 真正要交付的是「已能闭环的**人工 issue 入口**」，但本稿**不关闭任何 issue** ⇒ 若把 D1–D8 落完就宣称「闭环修好了」，用户感知仍是 issue 永远挂 open（只多了个正确标签）。**复核属实** ⇒ 已写入 **Out Scope #7**（明示「关闭半边在 i16 稿」，非遗漏）。
- **H-2** 隐含前置是 **ADR-0070 已签批**（当前 `Draft`）⇒ 若签批时 D1/D2 改动，AC 整体漂移。**复核属实** ⇒ 已在「架构依据」末尾加**硬前置门**（转 P0 前须转已决；改动则须同步修订 AC）。**〔现状同步 2026-12-29〕** ADR-0070 已签批为 `Accepted`，且签批时 D1–D8 未变 ⇒ 本稿 AC 无需修订
- **H-3** 跨仓改动（`~/.config/opencode`）**无法随本仓 commit 交付** ⇒ 真实意图是「把半边改动变成可审计证据」；但原稿没把 M-2 完成态落进任何本仓载体。**复核属实** ⇒ 已加 **AC-10..AC-12 的证据落库要求**（`openspec/changes/<name>/migration-evidence.md`：命令 + 输出 + 时间戳）。
- **H-4** in-repo reporter 仍打 `auto-reported`（Out Scope 已豁免）⇒ 「来源视图 100% 失真」只**修一半**；且原稿的 Out Scope 只写「另案」无 `backlog:` id（与 i16 稿风格不一致）。**复核属实** ⇒ Out Scope 1/3/4 已挂 backlog id（issue-reporter-stop-auto-reported-on-manual-category / manual-category-semantic-purity / check-dedup-recursive-glob-parity）。

### 歧义（11 条）

- **A-1** AC-1 的集合 S 自相矛盾（一边给字面量、一边要求不硬编码），且 ADR D1 表 3 行**无机器可读列**区分「票据/兼容」与「排除项」⇒ 「从 D1 表解析 S」不可实现。**复核属实** ⇒ 已改为**代码侧单一真源常量** `_ENQUEUE_LABELS` + 结构断言（常量 ⊆ D1 表全部标签 且 `triage-in-progress` ∉ 常量），并删掉「改 D1 表即改 S」的含糊承诺 ⇒ 落 **技术约束** + **AC-1**。
- **A-2** 「分页取全」形态未定：`gh issue list` **无 `--page`**（实测 `--help` 只有 `--limit`）；两种形态的 fake 契约完全不同；`gh api issues` **会返回 PR**（实测 `has("pull_request")` 为 false 的项存在 ⇒ 需过滤）。**复核属实** ⇒ 已写死**形态 ①**（抬高 `--limit`，保持 `gh issue list` ⇒ 天然不混 PR），并注明形态 ② 的额外成本 ⇒ 落 **In Scope #3**。
- **A-3** **消费步骤的输入从哪来**（本稿最大未定义）：`processed` 只到 stdout，`.rddf/state/` 被 gitignore，workflow 未接 step output ⇒ 「哪些 issue 的 scaffold 真 push 了」**无输入面**。**复核属实** ⇒ 已在 **In Scope #4** 显式二选一（`$GITHUB_OUTPUT` 或「按已落地 `issue_ref` frontmatter 反查」⇒ 幂等自愈），并在 **AC-3 ④** 断言「不接受无输入面的实现」。
- **A-4** 消费**触发条件**未定义（push 失败摘不摘？dedup 跳过的摘不摘？）。**复核属实** ⇒ 已定义四条（push 失败不摘 / dedup 跳过**也**摘（否则永远挂队列）/ 消费步骤自身失败不崩不写 processed / 零命中不炸）⇒ 落 **In Scope #4**。
- **A-5** AC-5 的 URL 口径**不在 ADR D6**（现实现 `:134` 本就没 URL）⇒ AC 与契约漂移。**复核属实** ⇒ AC-5 已改为「含中性来源 `owner/repo#N`」且删掉 URL 要求；同时把「不含 `auto-reported` 字面量」扩为**任意形态**（不只 `(auto-reported)`）。
- **A-6** AC-4 的「`if: always()` 或等价条件」边界未定（无求值口径）。**复核属实** ⇒ 已给可求值白名单（`always()` / `!cancelled()` / `success() || failure()` 三者之一）且要求断言 commit 步骤**不是** `if: success()` ⇒ 落 **AC-4 ②**。
- **A-7** AC-6 的「四类溯源指针」**只有 2 类本仓可测**（`roadmap-meta.yaml` 顶层两键属 i16 写侧、bot 评论回链需真实 `gh`）⇒ 「断言四类均在」写不出来。**复核属实** ⇒ AC-6 已拆为「本仓可判两项（frontmatter + suggestions 来源列）」+「显式标注不在本 AC 机判的两项」⇒ **已闭合**。
- **A-8** AC-9 的 `--dry-run` 缺夹具（`--md` 缺文件会 `NO_MD` 退 2）⇒ 命令口径缺失。**复核属实** ⇒ AC-11 已给完整命令（先构造含候选行的 md，再 `python3 … --md <file> --date … --since … --dry-run`）。
- **A-9** AC-10 的 `Old_open ∩ C_open_now ⊆ C` 是数学重述（没说快照存哪、怎么复算、比较脚本是什么）。**复核属实** ⇒ 已要求**把两份快照存成文件**并由实施期给出**比较命令**，否则该式不可执行 ⇒ 落 **AC-12**。
- **A-10** What Changes #6 用「V-1..V-7」给本稿测试用例编号（V-* 是 ADR 的前瞻判据编号）⇒ 两套编号必漂。**复核属实** ⇒ 已改为「AC-1..AC-9 对应用例（AC 编号即用例编号）」。
- **A-11** `_DEFAULT_LABEL` / CLI `--label` 的去留未定义 ⇒ 本地手工跑与 CI 行为可能分叉。**复核属实** ⇒ 已加 **In Scope #12**（`_DEFAULT_LABEL` 不再作过滤默认值；`--label` 保留或废弃须有明确口径）+ **AC-9**（断言 CLI 传入集合 == `_ENQUEUE_LABELS`，不接受两端分叉）。

### AI slop 风险（6 条）

- **S-1** AC-6 是「把 ADR D6 的话复述一遍」⇒ 断言既不可跑也无判别力。**复核属实** ⇒ 已按 A-7 拆分为本仓可判两项。
- **S-2** AC-3 只断言 YAML 步骤顺序，不涉消费动作的触发条件与输入 ⇒ 「形式可判、语义为空」，无法区分「push 成功才摘票」与「无脑在 push 之后摘票」。**复核属实** ⇒ AC-3 已扩为 ④ 项（顺序 / 无 push 前消费 / 永不移除来源标签 / **输入面存在**），触发条件落 In Scope #4。
- **S-3** AC-10 复述数学公式、无执行步骤 ⇒ 等同不可判。**复核属实** ⇒ 同 A-9 已修。
- **S-4** AC-12 用黑名单（不含两个路径）防越界 ⇒ i16 In Scope 还含 `phase3_archive.sh`（漏了），且黑名单无法发现「顺手改到别的 i16 共享文件」。**复核属实** ⇒ 已改为**白名单 + 上界排除 i16 三个实现面**（`propose_change.py` / `generate_full_proposal.py` / `phase3_archive.sh`），并注明**共享快照 fixture 不在排除清单内**（后合入者须重跑刷新）⇒ 落 **AC-14**。
- **S-5** Impact 里的「15/17 存量 issue」是易漂数字 ⇒ 半年后成假陈述。**复核属实** ⇒ 已改为「普遍存在〔采集于 2026-12-29，15/17〕」并对 issue 量级同样标注采集时间。
- **S-6** 「调度器覆盖项人工审计」与机判项混写于同一 AC 清单 ⇒ 清单会被当「全可机判门」。**复核属实** ⇒ 已把 AC 清单**分层**（本仓机判 / verify 阶段核对 / 回归门 / 边界），并在 AC-11 明标该子项「**不计入 CI 门**」。

### 缺失的验收标准（13 条）

- **M-1** 缺「push/commit 失败 ⇒ 不摘票」「dedup 跳过也要摘票（幂等自愈）」。**复核属实** ⇒ 已入 In Scope #4 的触发条件四条 + AC-3/AC-4。
- **M-2** 缺**零命中分支**（M-1 刚落、无人打 `needs-proposal` ⇒ 该分支零结果）⇒ 且 `_run_gh`（`:69-79`）对**非 0 退出码直接抛 `RuntimeError`** ⇒ label 不存在时**整个 run 炸掉**。**复核属实（已复核 `_run_gh` 实现）** ⇒ 已加 **AC-8**（零命中不抛错 + 另一分支照常处理 + label 不存在语义为「空集 + 可读诊断」+ 两分支皆空空跑退 0）。
- **M-3** 缺「消费步骤自身失败（`gh edit` 失败）」的期望。**复核属实** ⇒ 已入 In Scope #4 触发条件第 ④ 条。
- **M-4** 缺 `subprocess.TimeoutExpired` 捕获的**显式断言目标**。**复核属实** ⇒ AC-4 ③ 已写全（`run()` 不崩溃逃逸 / `result.failed` 含该 issue 号 / `state["processed"]` 不含它 / 后续 issue 仍 processed / scaffold 文件仍在）。
- **M-5** 缺「禁止逗号串」的**可判断言**。**复核属实** ⇒ AC-1 已改为 `assert all("," not in v for v in label_args)`。
- **M-6** 缺「每日配额只作用于未处理子集」的断言（101 条 dedup 跳过不应消耗 G3 cap；且 CI 无 state ⇒ 实为**每 run**上限）。**复核属实** ⇒ AC-2 已加该断言并写明口径。
- **M-7** 缺「新稿自身的语料不变量」的显式命令。**复核属实** ⇒ AC-13 已把 `test_generate_full_proposal_corpus.py` + `test_generate_full_proposal_why_length.py` 单列为显式命令 + 注明刷新脚本必跑。
- **M-8** 缺 ADR-0027 §3 L2 邻近注记（ADR「后续待办」第 2 条）。**复核属实** ⇒ 已加 **In Scope #9**，并注明该注记**已随 ADR-0070 提交**（上游 commit `9d72a5da`）⇒ 实施期核对即可。
- **M-9** 缺「回填 ADR-0070 的关联 change 路径与 AC 映射」。**复核属实** ⇒ 已加 **In Scope #10**。
- **M-10** 缺「已消化但仍带 `auto-reported` 是预期常态」的文档/UI 落点 AC。**复核属实** ⇒ 已加 **In Scope #11**（落点由实施期定位到本仓 issue 提交流程说明）。
- **M-11** 缺 M-0..M-3 的**证据落库形态**。**复核属实** ⇒ 已并入 AC-10..AC-12 的 `migration-evidence.md` 要求。
- **M-12** 缺「ADR-0070 转 Accepted 后才能实现」的前置声明。**复核属实** ⇒ 已在「架构依据」加硬前置门。
- **M-13** 缺**回滚顺序**的可检查项。**复核属实** ⇒ 已加「回滚必须按『先回滚写入方、再回滚 CI』」到技术约束（MUST），并在 Impact 风险章说明「顺序颠倒即复现 C 场景」。

### 边界情况（14 条）

- **E-1** 两分支皆空 / 单分支空（M-1 期必然出现）/ label 不存在（M-0 未做）/ `gh issue list` 空结果非 0 退出码。**复核属实** ⇒ AC-8 已逐条覆盖。
- **E-2** `gh api` 分页面：返回体含 PR（须滤 `pull_request`）/ `--paginate` 与 `per_page` 交互 / 超 1000 条 GraphQL 上限。**复核属实** ⇒ 已写死形态 ①（`gh issue list`，不混 PR）并注明形态 ② 的额外成本（In Scope #3）。
- **E-3** 性能面：拉全量后逐条 `check_dedup`（每次扫一遍 improvements 目录）⇒ 105 × 目录扫描放大。**复核属实** ⇒ 已在 Impact 记为性能观察项（正确性由 D5 保证，不阻塞判据）。
- **E-4** 消费竞态：摘 `needs-proposal` 触发 `unlabeled`（不在 `on.types` 里）⇒ 不引发新 run（**须写进说明防后人加 `unlabeled` 造环**）；但 `_add_triage_label`（`:198`）的 `labeled` 仍触发新 run（串行化下无害但空转一轮）。**复核属实** ⇒ 已加 **MUST NOT 不得把 `unlabeled` 加进 `on.types`**（Impact）+ Impact 记「labeled 触发空转一轮」。
- **E-5** `cancel-in-progress: false` 仍会取消 **pending 队列**里的旧 run（只保留最新 pending）⇒ 别承诺「所有 run 串行不丢」。**复核属实** ⇒ 已在 Impact 加「GitHub concurrency 语义边界」条（兜底仍是 6h cron）。
- **E-6** `if: always()` 副作用：checkout/setup 失败或 run 被 cancel 时 commit 步骤也执行 ⇒ 会掩盖/放大失败面。**复核属实** ⇒ AC-4 ② 的白名单含 `!cancelled()`，实现期可择其一（判据要求「属可求值白名单」而非特指 `always()`）。
- **E-7** 半失败重复评论：`_post_comment` 成功 + `_add_triage_label` 失败 ⇒ 下一轮重跑会再发一条评论（`:128` 无判重）。**复核属实** ⇒ AC-4 ③ 已要求区分这条路径。
- **E-8** 人工误删标签 ⇒ 静默失联（与备选 C 失败面同构）⇒ 本稿无自愈判据。**复核属实** ⇒ 已在 Impact 记为风险（自愈另议）。
- **E-9** `Old_open` 快照窗口内 issue 被 close ⇒ 判据假红。**复核属实** ⇒ AC-12 已用「同刻快照口径」+ 要求快照存文件。
- **E-10** 本地 vs CI 行为差：本地有 `.rddf/state/.issue-auto-handler.json`（跨 run 去重），CI 无。**复核属实** ⇒ 已在 AC 段前置说明加「断言必须固定 `tmp_path` 作 `project_root`，不得复用真实仓」。
- **E-11** `check_dedup` 非递归 glob（`from_issue.py:137`）vs Step 2.5 递归 grep（`issue-to-improvement.md:54`）口径不一致。**复核属实** ⇒ 已登记 **backlog：check-dedup-recursive-glob-parity**（Out Scope 4）。
- **E-12** 半失败丢整批（commit 步骤无 `if: always()`）⇒ 本批已建稿全不提交。**复核属实** ⇒ 已在 In Scope #4 与 AC-4 覆盖。
- **E-13** `check_dedup` 对**无 `issue_ref` frontmatter** 的人工稿不可见 ⇒ 双稿（人审 A 稿、机器填 B 稿）。**复核属实** ⇒ 已登记 backlog（同 E-11）。
- **E-14** 分页最后一页不满 / fake 返回同一页导致死循环。**复核属实（形态 ① 下由 `--limit` 单次调用规避）** ⇒ 已随 A-2 写死形态 ① 规避。

### 建议修改（13 条 → 逐条处置见下表）

| # | metis 建议 | 核实 | 处置 |
|---|---|---|---|
| P0-1 | 补「数据交接 + 消费条件」并改写 AC-3 / What Changes #2 | 属实（见 A-3 / A-4） | **已改稿** —— In Scope #4 增「输入面二选一」+「触发条件四条」+「零命中/异常态」；AC-3 扩为 ④ 项 ⇒ **已闭合** |
| P0-2 | 拆开「本仓可机判」与「跨仓/外部手动」；AC-8..AC-10 改证据落库 | 属实（见 A-8 / A-9 / M-11） | **已改稿** —— AC 段前置说明分层；AC-10..AC-12 标「verify 阶段核对 + 证据落 `migration-evidence.md`」 ⇒ **已闭合** |
| P0-3 | 修 AC-1 的 S 矛盾（代码侧单一真源常量） | 属实（见 A-1） | **已改稿** —— 技术约束增「单一真源常量 + 结构断言」；AC-1 改从常量取值 + 逗号串断言 ⇒ **已闭合** |
| P0-4 | 定「分页取全」形态并写进技术约束 + AC-2 契约 | 属实（见 A-2 / E-2） | **已改稿** —— In Scope #3 写死形态 ①（`gh issue list` + 抬高 `--limit`）；形态 ② 的 PR 过滤成本已注明 ⇒ **已闭合** |
| P0-5 | 补零命中/异常态 AC；修 `_run_gh` 对空结果的容忍 | 属实（见 M-2 / E-1，已复核 `_run_gh:69-79`） | **已改稿** —— 新增 **AC-8**（零命中不抛错 / label 不存在 = 空集 + 诊断 / 两分支皆空退 0）⇒ **已闭合** |
| P1-6 | AC-12 改白名单 + 排除 i16 **三个**实现面 + 共享快照说明 | 属实（见 S-4） | **已改稿** —— 改为 **AC-14**（白名单式 + 三个实现面 + 共享 fixture 不在排除清单内）⇒ **已闭合** |
| P1-7 | AC-6 改写为可测两项 + 降级两项 | 属实（见 A-7） | **已改稿** —— AC-6 已拆 ⇒ **已闭合** |
| P1-8 | AC-4 精确化（可求值白名单 + 断言目标写全 + 确认不是 `if: success()`） | 属实（见 A-6 / M-4 / E-7） | **已改稿** ⇒ **已闭合** |
| P1-9 | AC-5 对齐 ADR D6（去掉 URL、字面量任意形态、两模板固定） | 属实（见 A-5） | **已改稿** ⇒ **已闭合** |
| P2-10 | 补缺失实施项到 In/Out Scope 与 AC（注记 / ADR 回填 / 常态文档 / backlog 指针） | 属实（见 M-8..M-11 / H-4） | **已改稿** —— In Scope 增 #9..#12；Out Scope 1/3/4 挂 backlog id ⇒ **已闭合** |
| P2-11 | 补 Draft ADR 前置声明 | 属实（见 H-2 / M-12） | **已改稿** —— 「架构依据」末尾加硬前置门 ⇒ **已闭合** |
| P2-12 | 统一编号（What Changes 改 AC 编号；删/标注易漂计数） | 属实（见 A-10 / S-5） | **已改稿** ⇒ **已闭合** |
| P2-13 | 定义 `--label` 参数去留 + 一条 AC | 属实（见 A-11） | **已改稿** —— In Scope #12 + **AC-9** ⇒ **已闭合** |

**处置汇总**：metis 13 条建议（5 P0 / 4 P1 / 4 P2）**全部逐条改稿落地，无一条遗留**。⚠ **本轮改稿的连带影响**：AC 编号已重排（初版 AC-1..AC-12 → 现 AC-1..AC-14，新增 AC-8「零命中/异常态」、AC-9「`--label` 去留」、AC-12「存量判据」），原 AC-8/9/10 → 现 AC-10/11/12、原 AC-11 → 现 AC-13、原 AC-12 → 现 AC-14 ⇒ 引用本稿 AC 编号的外部载体（ADR-0070 的「AC 映射」元数据、立项后回填）须按新编号对齐。**无一条需要推翻本提案的立项判断** —— 但 **ADR-0070 的签批是硬前置**（见「架构依据」末段）。

## 架构依据

**契约真源 = [ADR-0070](../../docs/adr/ADR-0070-issue-queue-label-contract.md)**（状态 Accepted，2026-12-29 签批；用户已批准其实施载体立项）。本稿是该 ADR 的**实施载体**：把契约的 D1–D8 落成可机判的 AC。契约本身不重复论证，只引用其判定。

契约要解决的问题（ADR-0070 §Context 已详述，此处只列**落地必需**的四条事实链）：

1. `auto-reported` 一标签承担**队列过滤**（`tools/issue_auto_handler.py:43 _DEFAULT_LABEL` + `:143 _fetch_open_reported` 用 `--label auto-reported`；上游 CI `.github/workflows/issue-auto-handler.yml` 的 `on: issues: [opened, reopened, labeled]` + 6h cron 据此建占位稿）**与来源注记**（`:134` 的 issue 评论正文 `_Source issue: … (auto-reported)_`，**写死字面量**、不读 `issue["labels"]`）两种互不相容的语义 ⇒ 人工撰写的 issue **必须打上 `auto-reported`** 才能被自动建稿（实测 `#16` 即如此；`#13` 只打 `needs-triage` 则被 G1 门拒绝建稿）⇒ 没有任何 label 组合能区分「机器自动告警」与「真人反馈」。
2. `_fetch_open_reported` 用 `--limit 100` 单标签拉取，`check_dedup` 在**拉取之后**才跑（`:233`）⇒ 已建稿但未关闭的 issue 累计到 100 个后，第 101 个新 issue **永远不进候选集**，而 CI 仍输出全绿（`daily_remaining` 仍为 10、`no proposal changes to commit`）。
3. `.rddf/state/` 被 `.gitignore:10` 忽略 ⇒ CI **跨 run 无状态**；跨 run 防重只剩 `check_dedup`（只认 `issue_ref:` frontmatter 与 `roadmap-meta.yaml` 顶层 `issue_refs`，后者当前 181 份中命中 **0** 份）⇒ 人工用非 `--from-issue` 路径建的稿对 CI 不可见 ⇒ **双稿**（人审 A 稿、机器填 B 稿）。
4. **摘除入队标签在 push 前做会永久丢稿**：`_handle_issue` 先本地写稿（`:188`）→ 再做远端可见写（评论 `:197`、加 `triage-in-progress` `:198`）→ Python 退出后 workflow 才 commit/push（`:40-48`）。加 `triage-in-progress` 触发 `on: issues: [labeled]` ⇒ 同 concurrency group 且 `cancel-in-progress: true`（`:16`）⇒ **新 run 取消仍在跑的旧 run** ⇒ 若在 push 前摘掉入队标签 ⇒ **已摘票但稿未 push** ⇒ master 上无稿、issue 上却留着建稿评论与标签，后续 cron 永不回头。

⚠ **本稿与 i16 稿的关系**：`close-hook-恒-no-op-...-i16`（已批准）的 AC-6（摘 `auto-reported` 以免 6h cron 反复扫到）**与 ADR-0070 的 D1 互斥**（D1 要求 handler 永不移除 `auto-reported`），且其原技术前提（metis D-9：「标签动作留在 `_handle_issue` 内 ⇒ 天然被 dry-run 跳过」）**在 CI 下不成立**（见上第 4 条）⇒ i16 的 AC-6 已改写为「本 change 不做标签动作」，标签消费项由**本稿**承接（backlog 指针：`backlog: close-issue-label-consumption-contract`）。

⚠ **前置门（硬）**：本稿以 **ADR-0070** 为契约真源（状态 **Accepted**，2026-12-29 签批；用户已批准本稿立项 ⇒ 契约与实施面同步推进）。**签批时 D1–D8 与本稿立稿所依据的最终正文逐字一致**（`git diff 9d72a5da..HEAD -- docs/adr/ADR-0070-issue-queue-label-contract.md` 仅 3 行元数据：Status / 关联 change / AC 映射）⇒ 本稿 AC **无需修订**即可实施（AC 直接编码了 D2/D4/D5/D6 的判据）。若实施期间 ADR-0070 的 D1–D8 发生任何改动 ⇒ 本稿的 AC 须**同步修订**后方可继续实施。

## 范围

- **In Scope**:
  1. **上游仓标签预创建**（契约 M-0）—— 在 `chisuhua/rdd-workflow` 创建 label `needs-proposal`（GitHub 要求 label 先存在，否则 `gh issue create` 直接报 label not found ⇒ 易被误判为权限问题）。**这是其余步骤的硬前置**。
  2. **上游仓候选集改并集**（契约 D2）—— `tools/issue_auto_handler.py` 的候选集 = `open ∧ ("needs-proposal" ∈ L(i) ∨ "auto-reported" ∈ L(i))`；实现须**两次查询后按 `number` 去重并全局升序**。⚠ **禁止**把 `"auto-reported,needs-proposal"` 传给单个 `--label` —— gh CLI 的 `--label` 是 **AND** 语义 ⇒ 会让存量与新 issue **全都不建稿**且 CI 退出码 0（纯假象）。
  3. **上游仓防配额饥饿**（契约 D5）—— 拉取须覆盖 open 候选全集后再 `check_dedup`，再对未处理子集应用 G3 每日上限；`--limit 100` 的截断**不得**发生在去重之前而把新 issue 挤出候选集。
     - **「取全」的调用形态（二选一，本稿写死第一种）**：`gh issue list` **只有 `--limit`、无 `--page`**（实测 `gh issue list --help`）⇒ 形态 ① = 抬高 `--limit`（如 `--limit 1000`）；形态 ② = 换 `gh api repos/{repo}/issues?per_page=100&page=N` 循环。**本稿采用形态 ①**（保持 `gh issue list` ⇒ 天然只返回 issue、**不会**混入 PR；`gh api issues` 会返回 PR，须额外过滤 `pull_request` 字段 ⇒ 形态 ② 的额外成本更高）。⇒ 若实施期改走形态 ②，须同步补 PR 过滤与分页空页终止条件。
  4. **上游仓消费后置 + 并发不抢占**（契约 D4）—— 移除 `needs-proposal` 的动作**必须**发生在 scaffold 成功 push 到远端默认分支**之后**（workflow 独立收尾阶段或等效后置点），**不得**放在 push 前的 `_handle_issue` 内；workflow 的 `concurrency.cancel-in-progress` 改为 `false`（在途写实例不被抢占）；workflow 的 commit 步骤**必须**带 `if: always()`（或等价条件）⇒ 单个 issue 失败（`_handle_issue` 的 `except` 只捕 `RuntimeError`/`OSError`/`ValueError`（`:248`）⇒ `subprocess.TimeoutExpired` 会炸穿整批）**不得**阻断已生成 scaffold 的 commit/push。
     - **消费步骤的输入面（必须定义，不得悬空）**：handler 的 `processed` 当前只打到 stdout（`--json`），而 `.rddf/state/` 被 `.gitignore:10` 忽略 ⇒ workflow 未把 `--json` 输出接成 step output ⇒ **「哪些 issue 的 scaffold 真的 push 了」无输入面**。⇒ 实现须显式选定其一：① handler 把成功处理的 issue 号写入 `$GITHUB_OUTPUT`（或 workflow 的 step output），消费步骤读之；② 消费步骤**不依赖内存/state**，改为在 push 成功后**按仓库中已落地的 `issue_ref` frontmatter 反查**「仍带 `needs-proposal` 的 open issue」并摘票（幂等 ⇒ dedup 跳过的 issue 也能被消费）。② 的额外好处：不依赖跨 run 丢失的 state ⇒ 摘票步骤失败后，下一轮仍能补摘（**幂等自愈**）。
     - **消费步骤的触发条件（必须定义）**：① push **失败** ⇒ **不摘票**（票保留 ⇒ 下一轮重跑）；② commit 失败但 push 成功（无 commit 可推）⇒ 按实际 push 结果判定，不摘未推送成功的票；③ **被 `check_dedup` 跳过的 issue**（已有 `issue_ref` 稿）⇒ **也要摘票**（否则上一轮摘票失败后永远挂队列反复被扫）；④ 消费步骤**自身失败**（`gh issue edit` 非 0）⇒ 记失败、**不崩 job**、**不写** `state["processed"]`、不重复建稿（下一轮由「已建稿」判定挡）。
     - ⚠ **零命中/异常态（当前会炸整轮）**：`_run_gh`（`:69-79`）对**非 0 退出码直接抛 `RuntimeError`** ⇒ 若 label `needs-proposal` **尚未创建**（M-0 未做）或某分支**零结果**导致 gh 非 0 ⇒ 整个 run 炸掉、另一分支的 issue 也得不到处理。⇒ 须显式定义：单分支零命中 ⇒ **不抛错**、返回空集、另一分支照常处理；label 不存在 ⇒ 明确语义为「空集 + 记一条可读诊断」（**不得**炸整轮）。
  5. **上游仓来源注记真实化**（契约 D6）—— `_handle_issue` 的评论正文**不得**硬编码 `(auto-reported)`；只写中性来源（`Source issue: owner/repo#N`）或按 `issue["labels"]` 实有标签渲染 ⇒ 纯 `needs-proposal` 入队的人工 issue 不会在公开评论里被声明为「自动产生」。⚠ `auto-reported` **永不移除**（D1）⇒ A-6 的「摘掉会丢溯源」冲突消解：溯源靠四类独立指针（improvement frontmatter `issue_ref`/`gh_repo`（`from_issue.py:196-197`）、`roadmap-meta.yaml` 顶层 `issue_refs`/`gh_repo`（ADR-0027 §6.3）、bot 评论回链、`improvement-suggestions.md` 来源列），**不依赖**标签存活。
  6. **配置仓写入方切换**（契约 M-2）—— `~/.config/opencode/scripts/lesson-mining-submit-issue.py` 的 `DEFAULT_LABELS`（`:31`，当前 `"auto-reported,manual,needs-triage"`）与 `~/.config/opencode/commands/issue-to-improvement.md` 的 `gh issue create --label`（`:215`）改为含 `needs-proposal`、**不含** `auto-reported`。⚠ 顺序硬门：M-1（上游）**先**落地并合入 `master`，M-2 **后**切（顺序颠倒 ⇒ 新 issue 全部 #13 化，CI 静默不理）。
  7. **测试基线补强** —— `tests/unit/test_issue_auto_handler.py:213-215` 的 fake gh 对非 `issue list` 调用**静默返回 `"{}"`** ⇒ 假绿（测不出 D4 的远端写与 D6 的注记）⇒ 须改为 strict mock（`issue list` 之外的调用直接 `raise AssertionError`），否则本稿的判据全绿而线上仍丢稿。
  8. **调度器覆盖项审计**（契约 M-2 子项）—— automation 注册态**无仓内文件载体**（不可机判）⇒ 显式列为**人工审计项**：列出实际调度命令清单并确认无 `--labels auto-reported` 覆盖；或先把调度命令清单版本化再纳入机判。
  9. **ADR-0027 §3 L2 邻近注记**（契约 D8）—— 加指向 ADR-0070 的注记，措辞须按 D8 的**两层口径**（in-repo reporter 仍打 `auto-reported`；**配置仓写入方**打 `needs-proposal`）⇒ 漏写会让后人拿 §3 L2 判新写入方「违反契约」。⚠ 该注记**已随 ADR-0070 一并提交**（上游仓 commit `9d72a5da`）⇒ 本稿实施时**核对现状即可**，不重复改写。
  10. **回填 ADR-0070 的元数据**—— 「关联 change」路径（`backlog: close-issue-label-consumption-contract` → 实际 change 名）与「AC 映射」（ADR 的 V-1..V-9 → 本稿的 AC 编号）⇒ 立项后回填。
  11. **「已消化但仍带 `auto-reported` 是预期常态」的文档落点**（契约 Consequences 正面最后一条）—— 须在面向用户的接入手册 / 文档中写明，否则后来者会误判「还没消化」而重复补稿。落点：本仓 `docs/` 下的 issue 提交流程说明（具体文件由实施期定位）。
  12. **`--label` CLI 参数的去留**（见 In Scope #1 与 AC-9）—— `_DEFAULT_LABEL`（`:43`）不再作为过滤默认值；`--label`（`:279`）保留或废弃须有明确口径，避免本地手工跑与 CI 行为分叉。
- **Out Scope**:
  1. **不改** `_lib/issue_reporter.py` 的 `auto-reported` 写入（ADR-0027 §3 L2 的 in-repo reporter 兼容面，本稿**保留**该标签）⇒ 其「`category == "manual"` 时停打 `auto-reported`」另案（需同步修订 ADR-0027 §3 L2 + 设老客户端兼容期）（backlog：issue-reporter-stop-auto-reported-on-manual-category）。
  2. **不退役** `auto-reported` 的入队兼容分支 —— 收紧为单 `needs-proposal` 的前置条件是「in-repo reporter 已写 `needs-proposal` **且** 存量未建稿 legacy issue 已按 `issue_ref` 判据回填」，本稿不满足该前置 ⇒ 兼容分支**保留**。
  3. **不改** `manual` 类别标签的语义（它被机器日摘要复用，属另一案）（backlog：manual-category-semantic-purity）。
  4. **不修** `check_dedup` 对无 `issue_ref` frontmatter 的人工稿不可见 / 非递归 glob 与 Step 2.5 递归 grep 口径不一致（另案）（backlog：check-dedup-recursive-glob-parity）。
  5. **不改** `roadmap-meta.yaml` 的 `issue_refs` 传播链（那是 i16 稿的范围）。
  6. **不改** `triage-in-progress` 的加标签行为（现状保留），但**不得**把它用作 CI 的过滤**排除**条件（D1）。
  7. **不关闭任何 issue** —— 本稿只解决「入队 + 来源真实 + 不丢稿」；「归档即关闭 issue」的**关闭半边在 i16 稿**（`close-hook-恒-no-op-...-i16`，已批准）⇒ 本稿落地后 issue 仍会挂着 open（只是标签正确了）。⚠ 这是**有意的作用域切分**，不是遗漏。

## 关键场景

- GIVEN 一个**人工撰写**的 issue（作者非机器、正文是手写技术分析），只打了 `needs-proposal`（无 `auto-reported`）
  WHEN 上游 CI 的 issue-auto-handler 扫描该仓
  THEN 该 issue **进入候选集**并被建稿（占位稿落到 `.rddf/improvements/<name>.md`），且其 issue 评论正文**不含** `(auto-reported)` 字样（来源注记真实化，D6）⇒ 人工 issue 不必再声称「自动产生」
- GIVEN 一个仅带 `auto-reported` 的**存量** issue（未升级的老本地客户端 `rdff report-issue` 产出，ADR-0027 §3 L2 兼容面）
  WHEN 上游 CI 扫描该仓
  THEN 该 issue **仍在候选集内**（并集分支，D2）⇒ 老客户端零破坏、自动上报不漏接
- GIVEN 一个 issue 同时带 `needs-proposal` 与 `auto-reported`
  WHEN CI 扫描
  THEN 它**只被处理一次**（两次查询后按 `number` 去重）⇒ 不重复建稿
- GIVEN 105 个 open 候选 issue（#1–#101 已有 `issue_ref` 稿，#102 仅 `needs-proposal`，#103 仅 `auto-reported` 未建稿），fake `issue list` **严格执行 `--limit 100` 截断语义**
  WHEN CI 扫描
  THEN `#102` 与 `#103` **都进入处理**（拉取覆盖 open 候选全集，D5）⇒ 新 issue 不被已建稿 issue 的配额挤掉
- GIVEN CI 正在处理某 issue 并**尚未 push** 占位稿
  WHEN 另一个 run 因 `on: issues: [labeled]` 事件触发
  THEN 新 run **不取消**在途 run（`cancel-in-progress: false`）⇒ 在途稿能正常 push；且即使发生中断，占位稿也**不会**因「已摘票」而永久丢失（消费动作后置到 push 之后，D4）
- GIVEN 某 issue 的建稿流程中 `_post_comment` 抛 `RuntimeError`（或 `subprocess.TimeoutExpired`）
  WHEN workflow 走到 commit 步骤
  THEN commit 步骤**仍然执行**（`if: always()`）⇒ 本批**已建**的其他占位稿被提交；失败的那个被记入 `result.failed` 且**不写** `state["processed"]`（下一轮由「已建稿」判定挡重复建稿）

## 技术约束

- MUST: 候选集 = `open ∧ ("needs-proposal" ∈ L(i) ∨ "auto-reported" ∈ L(i))`，**两次查询 + 按 `number` 去重 + 全局升序**（D2）。
- MUST: 过滤标签集合的**单一真源**在代码侧 —— `tools/issue_auto_handler.py` 定义常量（如 `_ENQUEUE_LABELS = ("needs-proposal", "auto-reported")`）⇒ 单测**从该常量取值**做断言（**不在测试里硬编码字面量**），且该常量 **MUST** 恰为 ADR-0070 D1 表中「票据 + 兼容分支」两行（`triage-in-progress` 是排除项，**不在**集合内）⇒ 结构断言 = 「常量 ⊆ D1 表全部标签」且「`triage-in-progress` ∉ 常量」。
- MUST NOT: 不得把多个标签用逗号串传给单个 `--label` 来实现 OR —— gh CLI 的 `--label` 是 AND 语义 ⇒ 会团灭队列且退出码 0（D2）。
- MUST: 移除 `needs-proposal` 的动作**必须**后置到 scaffold 成功 push 之后；**不得**在 `_handle_issue` 内（push 前）执行（D4）。
- MUST: `auto-reported` **永不移除**（handler 不发 `--remove-label auto-reported`）；`triage-in-progress` **不得**用作 CI 的过滤排除条件（D1）。
- MUST NOT: 不得让单个 issue 的失败阻断本批已生成 scaffold 的 commit/push；`subprocess.TimeoutExpired` **必须**被纳入捕获范围（当前 `except (RuntimeError, OSError, ValueError)` 不含它 ⇒ 炸穿整批）（D4）。
- MUST: `concurrency.cancel-in-progress` 必须是 `false`（D4）—— 否则在途写实例被抢占 ⇒ 与「消费后置」叠加时仍会丢稿。
- MUST: 评论正文不得硬编码 `(auto-reported)`；来源注记写中性来源或按实有标签渲染（D6）。
- MUST: 溯源指针**独立于标签** —— improvement frontmatter `issue_ref` / `gh_repo`、`roadmap-meta.yaml` 顶层 `issue_refs` / `gh_repo`、bot 评论回链、`improvement-suggestions.md` 来源列四类指针**均须保留**（D6）。
- MUST NOT: 不得**按 `needs-triage` 批量回填**任何队列标签 —— 会把 `#13` 这类**刻意不进 CI** 的对照组卷进来（契约 M-3）。
- MUST: 迁移顺序硬门 —— M-0（预创建 label）→ M-1（上游改造合入 `master`）→ M-2（配置仓写入方切换）；**顺序颠倒即静默漏接**（契约 D3）。
- MUST: 回滚**必须**按「先回滚写入方（M-2 逆向）、再回滚 CI（M-1 逆向）」的顺序 —— 顺序颠倒 ⇒ 新人工 issue 静默掉队（与备选 C 被拒理由同构）（契约 Consequences 风险章）。
- SHOULD: fake gh 的 strict mock 覆盖 `issue list` 之外的调用（`issue view` / `issue edit` / `issue comment`）⇒ 否则本稿的判据假绿。

## Why

「issue → 改进提案 → 立项 → 归档 → 自动关闭 issue」这条闭环（ADR-0027 §6）的前提是**自动建稿这一段能接到人工 issue**。今天它接不到：CI 只认 `auto-reported`，而人工撰写的 issue 打这个标签等于**声明自己是机器产出的**（实测 `#16`）。结果是：

1. **来源视图 100% 失真** —— 没有任何 label 组合能区分「机器自动告警」与「真人反馈」⇒ ADR-0027 §3 L2 定的「自动来源 + 类别 + 待 triage」三元组在实践中不可用；`manual` 类别也被机器日摘要复用（`lesson-mining-submit-issue.py:31`）⇒ 类别语义同样污染。
2. **新 issue 静默饥饿** —— 已建稿未关闭的 issue 累计到 `--limit 100` 后，第 101 个新 issue 永远不进候选集，而 CI 仍全绿 ⇒ 用户报「我提了 issue 没人理」却查不出任何报错。
3. **摘标签即丢稿** —— 一旦按「摘掉 `auto-reported` 以免反复扫到」来收敛噪音，正好撞上 CI 的 `cancel-in-progress` 竞态 ⇒ **已摘票但稿未 push** ⇒ 稿永久丢失（且 mock 单测测不出 ⇒ 判据全绿而线上丢稿）。这正是 i16 稿 AC-6 被拆出的原因。

⇒ 用户可感知的终态：**人工 issue 有一个语义正确的入队方式；已消化的 issue 不再反复占用扫描预算；任何标签动作都不会让已建的稿丢失。** 这三条恰好对应 ADR-0070 的 D1 / D5 / D4。

## What Changes

- **In Scope**:
  1. `tools/issue_auto_handler.py` —— 候选集改并集（D2）+ 拉取覆盖 open 候选全集（D5）+ 评论注记不硬编码（D6）+ `except` 捕获范围补 `subprocess.TimeoutExpired`（D4）。
  2. `.github/workflows/issue-auto-handler.yml` —— `concurrency.cancel-in-progress: false`（D4）+ commit 步骤加 `if: always()`（D4）+ 消费 `needs-proposal` 的后置步骤（在 push 之后，D4）。
  3. 上游仓 GitHub label —— 预创建 `needs-proposal`（M-0）。
  4. `~/.config/opencode/scripts/lesson-mining-submit-issue.py` —— `DEFAULT_LABELS` 切到 `needs-proposal`（M-2）。
  5. `~/.config/opencode/commands/issue-to-improvement.md` —— `gh issue create --label` 切到 `needs-proposal`（M-2）。
  6. `tests/unit/test_issue_auto_handler.py` —— fake gh 改 strict mock + 新增 AC-1..AC-9 对应用例（**AC 编号即用例编号**，不与 ADR 的 V-* 混用）。
  7. `tests/fixtures/proposals_corpus_snapshot.json`（刷新，因本稿新增 ⇒ 进语料）。
- **Out Scope**:
  1. `_lib/issue_reporter.py` 的 `auto-reported` 写入（ADR-0027 §3 L2 in-repo reporter 兼容面，保留）—— 另案（backlog：issue-reporter-stop-auto-reported-on-manual-category）。
  2. `auto-reported` 入队兼容分支的退役（前置条件未满足）。
  3. `manual` 类别标签语义纯化 —— 另案（backlog：manual-category-semantic-purity）。
  4. `check_dedup` 的口径不一致（另案）（backlog：check-dedup-recursive-glob-parity）。
  5. `roadmap-meta.yaml` 的 `issue_refs` 传播链（i16 稿范围）。

## Capabilities

- MUST: **人工撰写的 issue 有一个语义正确的入队方式** —— 打 `needs-proposal` 即进自动建稿队列，且其公开评论不声称它是「自动产生」。
- MUST: **老客户端与存量 issue 零破坏** —— 仅带 `auto-reported` 的 issue 仍在候选集内（并集分支）。
- MUST: **新 issue 不被已建稿 issue 挤掉** —— 拉取覆盖 open 候选全集（防配额饥饿）。
- MUST: **任何标签动作都不会让已建的稿丢失** —— 消费动作后置到 push 之后 + 在途 run 不被抢占 + 单点失败不丢整批。
- MUST: **来源溯源不依赖标签存活** —— `auto-reported` 永不移除，且四类溯源指针均保留。

## Impact

- MUST NOT: 不得让 `auto-reported` 的移除出现在任何 handler 路径上（I-1 契约）⇒ 摘除它会同时抹掉来源注记。
- MUST NOT: 不得让「逗号串 `--label`」的实现进入代码（AND 语义 ⇒ 队列团灭且退出码 0）。
- MUST NOT: 不得在 push 之前消费入队票据（`cancel-in-progress` 竞态 ⇒ 稿永久丢失）。
- MUST NOT: 不得把 `triage-in-progress` 用作 CI 的过滤排除条件（该标签在存量 issue 中普遍存在〔采集于 2026-12-29，15/17〕，且 push 前就会打上 ⇒ 既误伤人工标记、又在 run 取消时让 issue 查不到）。
- MUST NOT: 不得按 `needs-triage` 批量回填队列标签（会把 `#13` 这类对照组卷进来）。
- MUST NOT: 不得把 `unlabeled` 加进 workflow 的 `on.types` —— 摘除 `needs-proposal` 会触发 `unlabeled` 事件 ⇒ 若监听它即自造触发环（本稿**不**监听；实施期亦不得添加）。
- 改动面：上游 `tools/issue_auto_handler.py` + `.github/workflows/issue-auto-handler.yml` + `tests/unit/**`；配置仓 `scripts/lesson-mining-submit-issue.py` + `commands/issue-to-improvement.md` ⇒ **跨两仓**，**无新增依赖**、无 schema 变更、无 CLI 参数变化（仅 label 取值变化）。
- 兼容性：迁移期两个入队标签并存 ⇒ 过滤器必须显式实现并集；存量 issue **不摘** `auto-reported` ⇒ 「已消化但仍带来源标签」是**预期常态**（须在文档/UI 提示中写明，否则后来者会误判「还没消化」而重复补稿）。
- 风险：M-2 的调度器覆盖项无仓内文件载体 ⇒ 该子判据为**人工审计项**（或先把调度命令清单版本化）。
- 风险：**人工误删标签** —— 存量 issue 的 `auto-reported` 被人工误删、且无 `needs-proposal` ⇒ 该 issue 静默失联（与备选 C 的失败面同构）⇒ 本稿**无自愈判据**（自愈需 issue 侧状态回读，成本另议）。
- 风险：**GitHub concurrency 语义边界** —— `cancel-in-progress: false` 只保证**在途** run 不被取消；**pending 队列**里旧的 run 仍会被最新 run 取代 ⇒ **不得**承诺「所有 run 严格串行不丢」；兜底仍是 6h cron。
- 风险：**性能**（非正确性）—— D5 的全量拉取 + `auto-reported` 永不移除 + handler 自身不 close issue ⇒ open 候选集单调增长，6h cron 每轮全量扫描**无上界**；当前 issue 量级（17，采集于 2026-12-29）无碍，量级上升后需评估拉取成本（正确性由 D5 保证）。⚠ 另注：`check_dedup`（`from_issue.py:128-160`）每次调用都扫一遍 `improvements` 目录 ⇒ 105 条候选 × 目录扫描有明显放大 ⇒ 实施期宜考虑一次性建索引（性能项，**不阻塞**正确性判据）。

## Acceptance

> **判据分层说明**：AC-1..AC-9 是**本仓可机判**（hermetic 单测 / 静态断言，CI 门内）；AC-10..AC-12 依赖**真实 `gh` 访问**或**配置仓工作树**（本仓 CI 跑不了 ⇒ 属 verify 阶段人工/半自动核对，证据落 `openspec/changes/<name>/migration-evidence.md`：**命令 + 输出 + 时间戳**）；AC-13 是回归门；AC-14 是与 i16 的边界断言。
>
> ⚠ **本仓单测的隔离要求**：CI 无 `.rddf/state/`（被 `.gitignore:10` 忽略）⇒ 「每日上限」实为**每 run**上限；本地有 `.rddf/state/.issue-auto-handler.json`（跨 run processed 去重）⇒ **断言必须固定 `tmp_path` 作 `project_root`**，**不得**复用真实仓（否则本地绿、CI 红或反之）。

- [ ] **AC-1**（并集正确 · 本仓机判）fixture：#1 仅 `auto-reported`、#2 仅 `needs-proposal`、#3 双标签 ⇒ 三个都进候选集且 `processed == [1,2,3]`（**按 number 全局升序**，非分组顺序）；断言每次 `issue list` 的 `--label` 值 ∈ **代码侧常量 `_ENQUEUE_LABELS`**（单测从常量取值，**不在测试里硬编码字面量**）；**逗号串断言** = `assert all("," not in v for v in label_args)`（逐个断言值内无逗号）；结构断言 = 常量 ⊆ ADR-0070 D1 表全部标签 且 `triage-in-progress` ∉ 常量
- [ ] **AC-2**（防饥饿 · 本仓机判）fixture 造 105 个 open 候选（#1–#101 已有 `issue_ref` 稿，#102 仅 `needs-proposal`，#103 仅 `auto-reported` 未建稿），fake `issue list` **严格执行 `--limit` 截断语义**（形态 ①：`--limit N` 取前 N 条）⇒ `processed` 必须含 102 与 103。⚠ 须补**对称 case**：「单分支 105 个 + 另一分支 1 个」（否则两分支合算 105 可能各未触顶而漏检截断）；⚠ **每日配额只作用于未处理子集** ⇒ 断言 101 条 dedup 跳过**不消耗** G3 cap（CI 的 `.rddf/state/` 被忽略 ⇒ 「每日上限」实为**每 run**上限，判据按此口径）
- [ ] **AC-3**（消费后置 · 本仓机判）① **顺序**：断言移除 `needs-proposal` 的步骤位于 workflow 的 commit/push 步骤**之后**；② **无 push 前消费**：断言 `write_scaffold` 与 `_handle_issue` 阶段**不发** `--remove-label needs-proposal`；③ **永不移除来源标签**：断言全程**从不**出现 `--remove-label auto-reported`；④ **输入面存在**：断言消费步骤的输入来源被显式定义（`$GITHUB_OUTPUT`/step output **或**「按已落地 `issue_ref` frontmatter 反查」）⇒ **不接受**「无输入面」的实现
- [ ] **AC-4**（并发与整批 · 本仓机判）① 解析 `.github/workflows/issue-auto-handler.yml` YAML ⇒ 断言 `concurrency.cancel-in-progress is False`；② 断言 commit 步骤的条件**不是** `if: success()`，且属可求值白名单（`always()` / `!cancelled()` / `success() || failure()` 三者之一）；③ 令 `_post_comment` 与 label edit 各抛 `RuntimeError` 与 `subprocess.TimeoutExpired` ⇒ 断言：`run()` **不崩溃逃逸**、`result.failed` **含该 issue 号**、`state["processed"]` **不含**它、**后续 issue 仍被 processed**、**已写 scaffold 文件仍在**（区分「`_post_comment` 成功 + 加标签失败」这条半失败路径 ⇒ 下一轮会重跑，评论无判重）
- [ ] **AC-5**（注记真实 · 本仓机判）构造 labels 仅 `["needs-proposal"]` 的 issue 跑非 dry-run ⇒ 断言评论正文含**中性来源标识** `owner/repo#N`（对齐 ADR-0070 D6；⚠ **不要求** URL 形式 —— 现实现 `:134` 本就没有 URL，不得凭空新增断言）；且断言正文**不含** `auto-reported` 字面量（**任意形态**，不只 `(auto-reported)`）
- [ ] **AC-6**（溯源独立 · 本仓机判部分）本仓可判的两项：① scaffold 文本匹配 `^issue_ref: <N>$` 与 `^gh_repo: <owner/repo>$`（`from_issue.py:196-197`）；② `improvement-suggestions.md` 的**来源列**含 issue 号。⚠ **不在本 AC 机判**的两项（显式标注，避免假绿）：③ `roadmap-meta.yaml` 顶层两键属 **i16 的写侧**（当前全仓 0 份、本 change 不实现）；④ bot 评论回链需真实 `gh`
- [ ] **AC-7**（strict mock · 本仓机判）fake gh 对 `issue list` 之外的任何调用**直接 raise**（不得静默返回 `"{}"`）；dry-run 下断言**零** `gh issue edit` / `gh issue comment` 调用、**零** state 落盘
- [ ] **AC-8**（零命中 / 异常态 · 本仓机判）① 单分支零命中 ⇒ **不抛错**、返回空集、**另一分支的 issue 仍被 processed**；② label 不存在（`gh` 非 0）⇒ 明确语义为「空集 + 一条可读诊断」，**不得**炸整轮（当前 `_run_gh:69-79` 对非 0 直接抛 `RuntimeError` ⇒ 本条要求其被显式处理）；③ 两分支皆空 ⇒ 空跑且退出码 0
- [ ] **AC-9**（`--label` 参数去留 · 本仓机判）`_DEFAULT_LABEL` **不再**作为过滤默认值；`--label` CLI 参数（或改 `--labels` 多值）须有**明确的去留口径**（保留则默认值须等于 `_ENQUEUE_LABELS` 并支持多值；废弃则本地手工运行与 CI 行为须一致）⇒ 断言「CLI 传入的标签集合 == `_ENQUEUE_LABELS`」或「CLI 参数被显式拒绝并给出可读提示」，**不接受**「本地手工跑与 CI 过滤集不同」的形态
- [ ] **AC-10**（迁移判据 · 上游 · **verify 阶段核对**，证据落 `openspec/changes/<name>/migration-evidence.md`）M-0：`gh api repos/chisuhua/rdd-workflow/labels --paginate` 含 `needs-proposal`；M-1：`git show origin/master:tools/issue_auto_handler.py` 与 `…/.github/workflows/issue-auto-handler.yml` 满足 AC-1..AC-9
- [ ] **AC-11**（迁移判据 · 配置仓 · **verify 阶段核对**，证据同上落盘）M-2：先构造含候选行的 md（`--md` 缺文件会 `NO_MD` 退 2），再 `python3 ~/.config/opencode/scripts/lesson-mining-submit-issue.py --md <file> --date <YYYY-MM-DD> --since <YYYY-MM-DD> --dry-run` ⇒ 输出的 `labels:` 含 `needs-proposal` 不含 `auto-reported`；`commands/issue-to-improvement.md` 的 `gh issue create --label` 同口径。⚠ **调度器覆盖项为人工审计项**（automation 注册态无仓内文件载体 ⇒ 不可机判，**不计入 CI 门**）：列出实际调度命令清单并确认无 `--labels auto-reported` 覆盖，或先将清单版本化
- [ ] **AC-12**（迁移判据 · 存量 · **verify 阶段核对**）M-3：`Old_open ∩ C_open_now ⊆ C`（**同刻快照口径** —— 两次快照间若有 issue 被 close（人工 triage / not-actionable 路径会 close）则不在切换后的 open 候选集里 ⇒ 判据假红）。⇒ 须把两份快照**存成文件**（切换前 `Old_open`、切换后 `C_open_now`）并给出**比较命令**（本稿实施期提供），否则该式只是数学重述、不可执行
- [ ] **AC-13**（回归门）上游侧 `./test.sh --gates` 绿 + `./test.sh --full --regression` 新增失败 0；配置仓侧 `bun test tests/` 全绿 + `check-upstream-anchors.sh` OK（配置仓**无**与上游等价的 `--full --regression` 入口 ⇒ 不要求等价物）；本仓**语料相关用例显式单列**：`python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py tests/unit/test_generate_full_proposal_why_length.py -q` 全绿，且 `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py` 已跑（**本稿新增 improvement ⇒ 进语料 ⇒ 快照必刷**）
- [ ] **AC-14**（与 i16 的边界）本 change 的变更文件集合**不含** i16 的三个实现面：`skills/propose/scripts/propose_change.py`、`skills/rdd-builder/scripts/generate_full_proposal.py`、`skills/rdd-builder/scripts/phase3_archive.sh`；⚠ 两稿**共享** `tests/fixtures/proposals_corpus_snapshot.json` ⇒ 该 fixture **不在**排除清单内（后合入者必须重跑刷新脚本，否则语料守卫红）

## 上游契约指针

- ADR-0070（`docs/adr/ADR-0070-issue-queue-label-contract.md`）—— 本稿的契约真源；D1 三标签职责 / D2 并集候选集 / D3 迁移顺序 / D4 消费后置与并发 / D5 防饥饿 / D6 注记真实与溯源独立 / D8 与 ADR-0027 §3 L2 的划界
- ADR-0027 §3 L2（in-repo reporter 的三重 label，**本稿不改**）+ §6.3（`roadmap-meta.yaml` 顶层键读法）
- ADR-0070 的关联 change：`openspec/changes/close-issue-label-consumption-contract/`（**即本稿**；2026-12-29 已立项并回填路径）

**delta**: added issue-queue-contract
**语义要求**: Enqueue label set SHALL be the single source | The handler SHALL derive the candidate label set from one code-side constant and SHALL NOT hardcode label literals in tests or duplicate the set across call sites. The triage-in-progress label MUST NOT be a member of the enqueue set. | Code-side constant is the sole label source | the handler builds issue-list queries and the test suite inspects the queried --label values | every --label value is a member of the code-side enqueue constant and no --label value contains a comma and triage-in-progress is never queried as an enqueue label
**语义要求**: Candidate set SHALL be the deduped union of enqueue labels | The issue auto-handler SHALL build the candidate set as the deduped union of open issues carrying any enqueue label, queried as separate gh issue list --label <one> calls (number-ascending, no comma-joined --label AND). | Union is deduped and globally number-ascending | issue #1 carries only auto-reported, issue #2 carries only needs-proposal, and issue #3 carries both labels | the processed set equals [1, 2, 3] in number-ascending order and no single gh issue list call receives a comma-joined label value
**语义要求**: Candidate fetch SHALL cover the full open set before applying the daily cap | The handler SHALL fetch the full open candidate set (not capped at 100 before dedup) before applying check_dedup and the daily cap, and a single-branch zero-result MUST be treated as an empty set (not a fatal run error). | A new issue past the 100-item window is not starved | 105 open candidates exist where #1-#101 already have an issue_ref scaffold and #102 carries only needs-proposal and #103 carries only auto-reported and the fake issue list enforces a strict --limit truncation | the processed result contains 102 and 103 and dedup-skipped items do not consume the daily cap and a zero-result branch does not raise
**语义要求**: Enqueue ticket SHALL be consumed only after a successful push | The handler SHALL NOT remove needs-proposal before the scaffold is successfully pushed, SHALL NOT remove auto-reported ever, and SHALL only consume needs-proposal in a post-push step with a defined input source (step output or re-scan by landed issue_ref frontmatter). | No pre-push consumption and no auto-reported removal | the handler runs write_scaffold and posts the issue comment and then the workflow completes commit/push | no --remove-label needs-proposal call occurs inside the handler or before the push step and no --remove-label auto-reported call occurs anywhere in the run
**语义要求**: Workflow SHALL not cancel in-flight runs and SHALL not drop built scaffolds | The workflow MUST set concurrency.cancel-in-progress: false and the commit step MUST use an always()/!cancelled()-class condition so a single-issue failure does not drop scaffolds already built in the same run. | Single-issue failure does not abort the batch | _post_comment or a label edit raises RuntimeError or subprocess.TimeoutExpired for one issue while other issues are ready | run() does not crash and the failed issue is recorded in result.failed and is absent from state["processed"] and the other issues are processed and their scaffold files still exist
**语义要求**: Provenance comment SHALL be neutral | The handler SHALL NOT hardcode the (auto-reported) provenance string in issue comments and SHALL record neutral provenance that contains owner/repo#N. | Needs-proposal-only issue gets a neutral comment | an issue whose labels are only ["needs-proposal"] is handled in a non-dry-run | the posted comment body contains owner/repo#N for that issue and does not contain the literal string auto-reported in any form
