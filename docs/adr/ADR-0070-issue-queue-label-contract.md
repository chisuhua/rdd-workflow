# ADR-0070: issue 入队标签契约 —— 入队票据与来源标签分离

> **状态**: Accepted（2026-12-29；oracle/critic 审查链已闭合，处置见审稿报告）
> **日期**: 2026-12-29
> **决策者**: architect
> **关联 change**: `openspec/changes/close-issue-label-consumption-contract/`（已批准的实施载体：`.rddf/improvements/close-issue-label-consumption-contract.md`；metis 1 轮 13 条建议全落地）
> **AC 映射**: 本篇 V-* → 实施载体 AC-* —— V-1 → AC-1、V-2 → AC-2、V-3 → AC-3、V-4 → AC-4、V-5 → AC-5、V-6 → AC-6（**本仓可判部分**；`roadmap-meta.yaml` 顶层两键属 i16 写侧、bot 评论回链需真实 `gh`）、V-7 → AC-6（frontmatter 部分）、V-8 → AC-10 / AC-11 / AC-12（M-0/M-1 → AC-10；M-2 → AC-11；M-3 → AC-12）、V-9 → AC-13。⚠ 实施载体在 metis 轮中把 AC 重排为 AC-1..AC-14（新增 AC-8 零命中/异常态、AC-9 `--label` 去留、AC-12 存量判据；原 AC-8/9/10 → 现 AC-10/11/12、原 AC-11 → 现 AC-13、原 AC-12 → 现 AC-14）⇒ 以实施载体的 AC 编号为准。**实施载体另增 AC-3 ④（消费输入面存在）、AC-9（`--label` 去留）两条本篇未单列的判据**。
> **审稿报告**: `.rddf/reviews/adr-0070-issue-queue-label-contract.md`（审查链与逐条处置见该报告）
> **关联**: ADR-0027 §3 L2（三重 label 规则）、§5（triage 查询）、§6（close 契约）；本篇**不改** ADR-0027 正文，只在其边界外补充「人工/agent 接入」侧的标签契约

## Context

上游 rdd-workflow 用 GitHub label `auto-reported` 同时承担两个互不相容的语义：

| 语义 | 承担者 | 现实后果 |
|------|--------|---------|
| **队列过滤**（机器语义） | `tools/issue_auto_handler.py:48 _ENQUEUE_LABELS` + `:206 _fetch_candidates`（`gh issue list --label auto-reported`）；立稿时（2026-12-29）的上游 CI（`.github/workflows/issue-auto-handler.yml`，`on: issues: [opened, reopened, labeled]` + 6h cron）据此建占位稿（2026-12-31 起的运行载体见下方修订注记） | 决定「谁进队列」 |
| **来源注记**（人类语义） | `tools/issue_auto_handler.py:134` 的 issue 评论正文 `_Source issue: {gh_repo}#{issue_num} (auto-reported)_`（**写死字面量**，不读 `issue["labels"]`）；ADR-0027 §3 L2 的 `gh issue create --label auto-reported,<category>,needs-triage`（明写「三重 label: 自动来源 + 类别 + 待 triage」） | 决定「这条 issue 从哪来」 |

**矛盾已实际发生**（实测 `gh issue list --repo chisuhua/rdd-workflow --state all --limit 50`，17 个 issue）：

- `#16` 是**人工撰写**的技术分析 issue（正文是完整的字段链与复现口径），但因 CI 只认 `auto-reported` 标签，**必须打上 `auto-reported` 才能被自动建稿** ⇒ 标签语义与事实相反。
- `#13` 是对照组：人工 issue，只打 `needs-triage` ⇒ CI 的 G1 门**拒绝**建稿（issue 正文自陈「Handler G1 should reject (no auto-reported label)」）⇒ 证明过滤确实按 `auto-reported` 生效。
- `manual`（ADR-0027 §1.1 的**类别**标签，含义 = 「用户显式 `rdff report-issue`」）被 `scripts/lesson-mining-submit-issue.py` 的机器日摘要复用（`DEFAULT_LABELS = "auto-reported,manual,needs-triage"`）⇒ 类别语义同样被污染。
- ⇒ **没有任何 label 组合能区分「机器自动告警」与「真人反馈」**。

**下游连带失效**（同一根因的另一面）：

- `_fetch_open_reported` 用 `--limit 100` 单标签拉取，`check_dedup` 在**拉取之后**才跑（`:233`）⇒ 已建稿但未关闭的 issue 累计到 100 个后，第 101 个新 issue **永远不进候选集**，而 CI 仍输出全绿（`daily_remaining` 仍为 10、`no proposal changes to commit`）。
- `.rddf/state/` 被 `.gitignore:10` 忽略 ⇒ CI **跨 run 无状态**；跨 run 防重只剩 `check_dedup`（只认 `issue_ref:` frontmatter 与 `roadmap-meta.yaml` 顶层 `issue_refs`，后者当前 181 份中命中 **0** 份）⇒ 人工用非 `--from-issue` 路径建的稿对 CI 不可见 ⇒ **双稿**（人审 A 稿、机器填 B 稿）。

**候选集的另一半真相**：`auto-reported` **不是**「自动产生」的可靠标记 —— `_lib/cli/report_issue_cmd.py:30,40-41` 的 `rdff report-issue` 是**人工/agent 显式触发**的通道（默认 `--category manual`）却仍打 `auto-reported` ⇒ 「自动产生」语义从一开始就不精确。

**已签批 ADR-0027 §3 L2 的边界**：它规定的是**自动上报通道**（`rdff report-issue` / lesson-mining 脚本）该打什么 label，**未规定**「人工撰写 issue 想被自动建稿时该打什么 label」⇒ 补这一条**不与 ADR-0027 冲突**，但需显式点明二者关系（否则后人会拿 §3 L2 判新写入方「违反契约」）。

**2026-12-31 修订（用户决议 A：停 GitHub 自动触发，改本地 automation；决策 D1–D8 不变）**：

- **触发**：`.github/workflows/issue-auto-handler.yml` 的 `issues` 事件（opened/reopened/labeled）与 `schedule`（`cron 0 */6 * * *`）自动触发已停，仅保留 `workflow_dispatch`（手动触发仍走 workflow 的 commit/push 与后置消费步骤，`:44-71`）。
- **调度**：本机 OpenCode automation `issue-auto-handler-local`（`cron 0 */6 * * *`，`tz: Asia/Shanghai`；注册态为本机运行态、未版本化），shell 命令（在仓库根目录下）为 `ISSUE_HANDLER_ALLOWLIST=chisuhua/rdd-workflow python3 tools/issue_auto_handler.py --repo chisuhua/rdd-workflow --json`（`ISSUE_HANDLER_ALLOWLIST` 缺省时 G2 拒绝 ⇒ 零处理、退出码 1，`tools/issue_auto_handler.py:229-231`）；未传 `--label` ⇒ 走 D2 默认并集。
- **停用理由**：① lesson-mining 的完整候选只在本机会话库（CI 拿到的只是 issue 摘要）；② CI 无 `.rddf/state/` 去重状态（本地有持久 `.rddf/state/`，当日跨 run 去重与配额计数在本地生效）；③ **周期自动** commit/push 到 master 与本地开发抢分支（手动 `workflow_dispatch` 仍会 commit/push，该问题未消除，只是不再周期触发）。
- **D4 口径（本地路径）**：当前本地 automation **只执行 handler 建稿阶段，不自动 commit/push、不自动消费票据**。D4「远端 push 成功后才摘 `needs-proposal`」规范不变；本地路径须由人工/外层脚本作为「等效后置点」执行：确认本地在 master 且与 `origin/master` 同步 → 提交并 push 成功 → 再跑 `python3 tools/issue_auto_handler.py --repo chisuhua/rdd-workflow --consume-tickets`（该命令只反查本地工作树的 `issue_ref` frontmatter，`tools/issue_auto_handler.py:331-368` ⇒ 严禁在确认 push 前执行）。在此之前 issue 保留票据，bot 评论所指 scaffold 可能尚未上远端 master。
- **判据范围**：V-1/V-2/V-5/V-6/V-7 与运行载体无关；V-3/V-4 及 V-8 M-1 的 workflow 断言仍有效且通过，但只约束手动 `workflow_dispatch` 路径，不证明本地 automation 路径已自动完成 push/消费或跨运行串行；V-8 M-2 的调度器人工审计自 2026-12-31 起包含 `issue-auto-handler-local`（已审计：未传 `--label`）。
- **历史时态**：D4 理由段（「理由（实测可核）」及随后两条）所述 `on: issues: [labeled]` 自触发 + `cancel-in-progress: true` 取消在途、`if: always()` 缺失与 `TimeoutExpired` 未捕获，均为**立稿时旧机制**的问题链（已在 `575acd7e` 及本次停用中消除），保留用于说明 D4 为何如此设计。
- **风险（已知并接受）**：GH 6h cron 兜底已撤 ⇒ 本机离线 / OpenCode 未运行 / automation 被删时队列**静默停止**；本地 automation 直接写开发者主工作区（仓库根目录）的 `.rddf/improvements/` 与索引文件（未提交），且命令无分支/同步守卫 ⇒ 开发者在非 master 分支时 scaffold 会写入该工作区（**手动运行**前应确认 checkout 在 master 且与 `origin/master` 同步；cron 路径下这是已知并接受的风险）。

## Decision

**D1 — 三标签各司其职。**

| 标签 | 语义 | 写入方 | 消费方 | handler 可否移除 |
|------|------|--------|--------|------------------|
| `needs-proposal` | **唯一对外入队票据**（「请自动建提案」） | 人工 UI / `/issue-to-improvement --candidates` / 配置仓建 issue 脚本 | handler 建稿过滤 | **可**（且**必须**在 scaffold 成功持久化之后，见 D4） |
| `auto-reported` | **来源/历史标签 + legacy 兼容入队分支** | ADR-0027 §3 L2 的自动上报通道（**不改**） | handler 建稿过滤（兼容分支） | **永不移除** |
| `triage-in-progress` | 「已进人工/自动处理流程」 | handler 现状（`:169`） | 人工 triage（ADR-0027 §5） | **不得**被 handler 用作过滤**排除**条件 |

⇒ 人工撰写 issue 只需打 `needs-proposal`，**不必**再声称「自动产生」⇒ 消除 `#16` 的语义矛盾。

**D2 — 候选集为并集，且按 number 全局升序。**

```
C = { i | i.state == "open" ∧ ("needs-proposal" ∈ L(i) ∨ "auto-reported" ∈ L(i)) }
```

实现约束：
- **禁止**把 `"auto-reported,needs-proposal"` 传给单个 `--label` —— GitHub/gh 的 `--label` 是 **AND** 语义（gh CLI 事实：多值逗号串 = 同时具备全部标签）⇒ 会让存量与新 issue **全都不建稿**且 handler 退出码 0（纯假象）。必须**两次查询后按 number 去重并全局升序**。
- `auto-reported` 分支**保留**给 ADR-0027 §3 L2 的自动上报通道与未升级的老本地客户端（`_lib/issue_reporter.py:261` 本次**不改**）⇒ 老客户端零破坏。
- 「人工/agent 新接入只打 `needs-proposal`」与「`auto-reported` 仅作来源及老 reporter 兼容」**同时**写进契约。

**D3 — 迁移顺序硬门（顺序颠倒即静默漏接）。**

| 阶段 | 动作 | 判据 |
|------|------|------|
| **M-0** | 在上游仓**预创建** label `needs-proposal`（GitHub 要求 label 先存在，否则 `gh issue create` 直接报 label not found） | `gh api repos/chisuhua/rdd-workflow/labels --paginate` 返回集含 `name == "needs-proposal"` |
| **M-1** | **上游仓先落地**：CI 过滤改并集（D2）+ 防配额饥饿 + `cancel-in-progress: false` + 消费动作后置到 push 之后（D4）+ commit 步骤失败仍提交 scaffold + 评论注记不再硬编码 `(auto-reported)`；**合入 `master`** | D2/D4 的判据在 `origin/master` 上成立（`git show origin/master:tools/issue_auto_handler.py`） |
| **M-2** | **配置仓后切**：`commands/issue-to-improvement.md` 的 `gh issue create --label` 与 `scripts/lesson-mining-submit-issue.py` 的 `DEFAULT_LABELS`（**含** cron/automation 显式 `--labels` 覆盖）改为含 `needs-proposal`、不含 `auto-reported` | 可机判部分：`lesson-mining-submit-issue.py --dry-run` 输出的 `labels:` 串含 `needs-proposal` 不含 `auto-reported`；**调度器覆盖项无仓内文件载体**（automation 注册态不在版本化文件内）⇒ 该子项须显式**降级为人工审计**（列出实际调度命令清单并人工确认无 `--labels auto-reported` 覆盖），或先把调度命令清单**版本化**再纳入机判 |
| **M-3** | **存量零漏接**：`Old_open` = 切换前 open 且带 `auto-reported` 的 issue 号集合；切换后候选集 `C` 必须满足 `Old_open ⊆ C` | 集合包含判据。⚠ **测量前提**：两次快照之间若有 issue 被 close（人工 triage / not-actionable 路径会 close），该 issue 不在切换后的 open 候选集里 ⇒ 判据假红。⇒ 判据须写成 **`Old_open ∩ C_open_now ⊆ C`**（`C_open_now` = 测量时刻的 open 候选集），或明示「测量窗口内无状态变化」前提 |

⚠ **禁止**按 `needs-triage` 批量回填任何队列标签 —— 会把 `#13` 这类**刻意不进 CI** 的对照组卷进来。

**D4 — 消费（出队）必须后置到持久化之后，且不得靠取消在途实例来防重。**

- 移除 `needs-proposal` 必须发生在 scaffold **成功 push 到远端默认分支之后**（workflow 独立收尾阶段或等效后置点），**不得**放在 push 前的 `_handle_issue` 内。
- 理由（实测可核）：`_handle_issue` 先本地写稿（`:188`）→ 再做远端可见写（评论 `:197`、加 `triage-in-progress` `:198`）→ Python 退出后 workflow 才 commit/push（`:40-48`）。加 `triage-in-progress` 触发 `on: issues: [labeled]` ⇒ 同 concurrency group 且 `cancel-in-progress: true`（`:16`）⇒ **新 run 取消仍在跑的旧 run**。若在 push 前摘掉入队标签 ⇒ **已摘票但稿未 push** ⇒ master 上无稿、issue 上却留着建稿评论与标签，后续 cron 永不回头。
- ⇒ 并发策略须为 `cancel-in-progress: false`（在途写实例不被抢占）；push 前防重由「串行 + 下一轮 fresh checkout 上的 `check_dedup`」承担。
- 标签动作失败**不得**阻断已生成 scaffold 的 commit/push：workflow 的 commit 步骤须带 `if: always()`（或等价条件）—— 当前**没有**（`:40`）⇒ 单个 issue 失败（`_handle_issue` 的 `except` 只捕 `RuntimeError`/`OSError`/`ValueError`（`:248`）⇒ `subprocess.TimeoutExpired` 会炸穿整批）⇒ **本批已建的全部稿不提交**，下一轮全部重跑并重复发 bot 评论（`_post_comment` 无判重）。

**D5 — 防配额饥饿：拉取须覆盖 open 候选全集。**

`--limit 100` 的截断**不得**发生在去重之前而把新 issue 挤出候选集。须分页取全（或按 `number` 升序拉取并显式覆盖全集）后再 `check_dedup`，再对未处理子集应用 G3 每日上限。

**D6 — 来源注记必须真实且不依赖标签。**

- `_handle_issue` 的评论正文**不得**硬编码 `(auto-reported)`；只写中性来源（`Source issue: owner/repo#N`）或按 `issue["labels"]` 实有标签渲染 ⇒ 纯 `needs-proposal` 入队的人工 issue 不会在公开评论里被声明为「自动产生」。
- 溯源指针**独立于标签**：improvement frontmatter `issue_ref` / `gh_repo`（`from_issue.py:196-197`）、`roadmap-meta.yaml` 顶层 `issue_refs` / `gh_repo`（ADR-0027 §6.3）、bot 评论回链、`improvement-suggestions.md` 来源列 —— 四类指针**均不依赖** `auto-reported` 是否存在 ⇒ 摘除它不丢溯源。
- 契约明示：`needs-proposal` **不是重放按钮** —— 已有 `issue_ref` 稿的 issue（或被 reopen 的 issue）由 `check_dedup` 跳过；重打票据不产生新稿。

**D7 — 标签消费项与 i16 解耦。**

正在评审的改进稿 `close-hook-恒-no-op-...-i16` 的 AC-6（摘除 `auto-reported` 以免 6h cron 反复扫到）**与 D1 互斥**（D1 要求 handler 永不移除 `auto-reported`），且其原技术前提（metis D-9：「标签动作留在 `_handle_issue` 内 ⇒ 天然被 dry-run 跳过」）**在 CI 下不成立**（D4）⇒ AC-6 已改写为「本 change 不做标签动作」，标签消费项由本篇关联的 change 承接。

### 影响范围

- **In Scope**（本篇只定契约，不含实现）：上游 `tools/issue_auto_handler.py`（候选集并集 + 防饥饿 + 评论注记）、上游 `.github/workflows/issue-auto-handler.yml`（`cancel-in-progress` + commit 步骤失败仍提交）、上游 label 预创建；配置仓 `commands/issue-to-improvement.md` + `scripts/lesson-mining-submit-issue.py`（写入方切换，M-2）。
- **Out Scope**：`_lib/issue_reporter.py` 的 `auto-reported` 写入（ADR-0027 §3 L2 兼容面，本篇不改）；`manual` 类别标签的语义纯化（另案）；`check_dedup` 对无 `issue_ref` frontmatter 的人工稿不可见 / 非递归 glob 与 Step 2.5 递归 grep 口径不一致（另案）；ADR-0027 §3 L2 正文改写（见 D8）。

### 备选方案

| 备选 | 结论 | 理由 |
|---|---|---|
| A. 三标签分层 + 并集候选集 + 兼容窗口（D1–D6 选中） | **接受** | 人工 issue 不必再撒谎；老客户端与存量 17 个 issue 零破坏；`auto-reported` 永不移除 ⇒ A-6 的溯源冲突消解；迁移判据可机判 |
| B. 保持过滤只认 `auto-reported`，仅在文档上正名为「请自动建稿」 | **拒绝** | GitHub UI 里操作者看的是标签名而非 ADR ⇒ 语义债永续；「好心清理误标」会把未建稿人工 issue 掉出队列；且 AC-6（摘标签）在 B 下与「无独立来源标签承接」绑死 ⇒ 不丢溯源不成立 |
| C. 替换式：CI 只认 `needs-proposal`，`auto-reported` 立即退化为纯来源注记 | **拒绝** | 未升级的老本地客户端持续提交 `auto-reported` ⇒ 真实自动上报**静默漏接、零报错**；存量 open 且仅带旧标签的 issue 立即失联；任何旧脚本或照旧标签打标都退化为 `#13`，而下游 Step 2.5 只报「`git pull` 重试」⇒ 把配置错误伪装成同步问题 |
| D. 不引入新标签，直接改 CI 为按 `manual` / `needs-triage` 过滤 | **拒绝** | `manual` 已被机器日摘要复用（`lesson-mining-submit-issue.py` 的 `DEFAULT_LABELS`）⇒ 机器摘要也命中；且 `#13` 证明有 `needs-triage` 的人工 issue 并不都想自动建稿 ⇒ 会把只想人工处理的 issue 全部铸成占位稿 |

**D8 — 与 ADR-0027 的关系**：本篇**不改** ADR-0027 §3 L2 正文（**ADR-0027 §3 L2 管辖的 in-repo reporter**（`_lib/issue_reporter.py`）仍打 `auto-reported`）。但需在 ADR-0027 §3 L2 邻近处**加一条指向本篇的注记**，且该注记**必须区分两层**（否则会与 M-2 冲突）：

- **in-repo reporter**（`_lib/issue_reporter.py`，即 ADR-0027 §3 L2 本体）：**仍打** `auto-reported`（兼容面，本篇不改）。
- **配置仓的自动写入方**（`scripts/lesson-mining-submit-issue.py` / `commands/issue-to-improvement.md`）：M-2 之后**打** `needs-proposal`（**不含** `auto-reported`）—— 它们**不在** ADR-0027 §3 L2 的管辖范围内（本篇把「仓外写入方」纳入契约）。

⚠ 若注记只写「`auto-reported` 保留给自动上报通道」而不区分上述两层，后人拿它审 M-2 后的 lesson-mining 写入方会判「违反契约」—— **恰是本条自己警告的失败模式**。该注记属**文字性同步**，不改其决策内容，随本篇一起评审。

## Consequences

### 正面

- 人工撰写 issue 可用**语义正确**的方式进入自动建稿流程（`needs-proposal`），不再被迫声明「自动产生」。
- `auto-reported` 保留为来源注记且**永不移除** ⇒ A-6 的「摘掉会丢溯源」冲突消解：摘除入队票据不再等于抹掉来源。
- 候选集并集 + 防饥饿 ⇒ 消除「已建稿 issue 占满 100 个额度 ⇒ 新 issue 静默饥饿」的静默失效。
- 迁移判据（M-0..M-3）**除 M-2 的「调度器覆盖项」子项外**均可机判（M-2 该子项无仓内文件载体 ⇒ 降级为人工审计，或先把调度命令清单版本化）⇒ 实现期不会「以为改了其实没改」。

### 负面 / 风险

- 迁移期**同时存在**两个入队标签 ⇒ 过滤器必须显式实现并集；用 `--label "a,b"` 逗号串会团灭队列（GitHub 的 AND 语义）⇒ 实现须按 D2 两次查询 + 去重。
- `needs-proposal` 须在远端仓**预创建**（M-0）⇒ 顺序错了写入方直接报 label not found，易被误判为权限问题。
- 存量 issue 不摘 `auto-reported` ⇒ 「已消化但仍带来源标签」是**预期常态**，须在文档与 UI 提示中写明，否则后来者会误判「还没消化」而重复补稿。
- 并发策略由 `cancel-in-progress: true` 改为 `false` ⇒ 在途 run 不被抢占 ⇒ 同一 issue 可能在两轮中被处理（由 `check_dedup` + 「已建稿」判定挡住，**但**须配合 D4 的 push 后消费）。
- D4/D5/D6 需要改上游 CI 与 handler 的**测试基线**（当前 `tests/unit/test_issue_auto_handler.py:213-215` 对非 `issue list` 调用静默返回 `"{}"` ⇒ 假绿，测不出这类写）。
- **回滚路径（顺序敏感）**：若 CI 并集被 revert 而写入方已切至 `needs-proposal`（M-2 已落地），新人工 issue 会**静默掉队**（CI 只认 `auto-reported` ⇒ 永不建稿且退出码 0）——**与备选 C 被拒绝的理由同构**。⇒ 回滚**必须**按「先回滚写入方（M-2 逆向）、再回滚 CI（M-1 逆向）」的顺序；`auto-reported` 分支永久保留正是这条降级路径的依托。**顺序颠倒即复现 C 场景。**
- **性能观察（非正确性）**：D5 的全量分页 + `auto-reported` 永不移除 + handler 自身不 close issue ⇒ open 候选集单调增长，6h cron 每轮全量扫描**无上界**。当前 issue 量级（17）无碍；量级上升后需评估分页成本（正确性由 D5 保证，**性能另议**）。

### 后续待办

- [x] 立项 change 并回填本篇「关联 change」与「AC 映射」
- [x] ADR-0027 §3 L2 邻近加指向本篇的注记（随本篇一起评审）
- [ ] 另案：`_lib/issue_reporter.py` 在 `category == "manual"` 时停打 `auto-reported`（须同步修订 ADR-0027 §3 L2 并设老客户端兼容期）
- [ ] 另案：`check_dedup` 对无 `issue_ref` frontmatter 的人工稿不可见 + 非递归 glob 与 Step 2.5 递归 grep 口径不一致
- [ ] 另案：`manual` 类别标签被机器日摘要复用的语义纯化

## Verification

- [ ] **V-1**（并集正确）fixture：#1 仅 `auto-reported`、#2 仅 `needs-proposal`、#3 双标签 ⇒ 三个都进候选集且 `processed == [1,2,3]`（**按 number 全局升序**，非分组顺序）；断言每次 `issue list` 的 `--label` 值 ∈ **D1 声明的票据/兼容标签集合 S**（本版 S = `{"auto-reported","needs-proposal"}`，未来新增票据时**改 D1 表即改 S**，断言不硬编码字面量）；**拒绝**逗号串
- [ ] **V-2**（防饥饿）fixture 造 105 个 open 候选（#1–#101 已有 `issue_ref` 稿，#102 仅 `needs-proposal`，#103 仅 `auto-reported` 未建稿），fake `issue list` **严格执行 `--limit 100` 截断语义** ⇒ `processed` 必须含 102 与 103。⚠ 并集是**两次**独立 limit-100 查询 ⇒ fixture 须补**对称 case**：「单分支 105 个 + 另一分支 1 个」（当前 fixture 是两分支合算 105 ⇒ 可能两分支各未触顶而漏检截断）
- [ ] **V-3**（后置消费）断言移除 `needs-proposal` 的步骤位于 workflow 的 commit/push 步骤**之后**；单测断言 `write_scaffold` 与 `_handle_issue` 阶段**不发** `--remove-label needs-proposal`；断言全程**从不**出现 `--remove-label auto-reported`
- [ ] **V-4**（不取消在途）解析 `.github/workflows/issue-auto-handler.yml` YAML ⇒ 断言 `concurrency.cancel-in-progress is False`；断言 commit 步骤含 `if: always()`（或等价条件）
- [ ] **V-5**（单点失败不丢整批）令 `_post_comment` / label edit 抛 `RuntimeError` 与 `subprocess.TimeoutExpired` 各一次 ⇒ 断言 `run()` 不崩溃逃逸、其他 issue 继续处理、已写 scaffold 文件存在、`result.failed` 记录准确
- [ ] **V-6**（注记真实）构造 labels 仅 `["needs-proposal"]` 的 issue 跑非 dry-run ⇒ 断言评论正文含 `https://github.com/<owner>/<repo>/issues/<N>` 且**不含** `(auto-reported)`
- [ ] **V-7**（溯源独立）断言 scaffold 文本匹配 `^issue_ref: <N>$` 与 `^gh_repo: <owner/repo>$`（`from_issue.py:196-197`）；断言摘除 `needs-proposal` 后四类溯源指针仍在
- [ ] **V-8**（迁移判据）M-0：`gh api repos/chisuhua/rdd-workflow/labels --paginate` 含 `needs-proposal`；M-1：`git show origin/master:tools/issue_auto_handler.py` 与 `…/.github/workflows/issue-auto-handler.yml` 满足 V-1..V-6；M-2：`lesson-mining-submit-issue.py --dry-run` 的 `labels:` 含 `needs-proposal` 不含 `auto-reported`（**调度器覆盖项为人工审计项**，见 M-2）；M-3：`Old_open ∩ C_open_now ⊆ C`（**按同刻快照口径**，见 M-3 的测量前提）
- [ ] **V-9**（回归门）上游侧：`./test.sh --gates` 绿 + `./test.sh --full --regression` 新增失败 0；配置仓侧：`bun test tests/` 全绿 + `check-upstream-anchors.sh` OK（**注**：配置仓无与上游等价的 `./test.sh --full --regression` 入口 ⇒ 该侧以「bun test + 上游锚点检查」为准，不要求对上游 KNOWN_FAILURES baseline 的等价物）

## References

- ADR-0027 §3 L2（三重 label 规则，**现行**）、§6.3（`roadmap-meta.yaml` 顶层键读法，**现行**）、§7（双向追溯矩阵，**现行**）
- ADR-0027 §5（Triage 查询 `auto-reported,needs-triage`）—— ⚠ **已 superseded by ADR-0029（2026-08-24）**，仅作设计史保留；本篇引用其 `--label` AND 语义时以 gh CLI 事实为准，**不**以该条为现行依据
- ADR-0029（Issue-Driven Proposal Creation，**现行** triage 路径 —— 人触发 `add-improve --from-issue`，不走 label 过滤；故现行正文中无与本篇打架的活条文）
- `tools/issue_auto_handler.py`（`:48` `_ENQUEUE_LABELS`、`:141` `_post_comment` 来源注记、`:206` `_fetch_candidates`、`:250`/`:259`/`:260` 写序（write_scaffold → 评论 → 加 triage 标签）、`:120`/`:122` `check_dedup`、`:301-304` dry-run、`:311` 捕获范围）
- `.github/workflows/issue-auto-handler.yml`（`workflow_dispatch` 手动触发；`:15-20` concurrency（`cancel-in-progress: false` 在 `:20`）、`:44-59` commit/push（push 在 `:56`）、`:61-71` push 后消费 —— 自动触发已于 2026-12-31 停，见 Context 修订注记）；本机 OpenCode automation `issue-auto-handler-local`（cron `0 */6 * * *` / tz `Asia/Shanghai`；注册态未版本化、纳入 V-8 M-2 人工审计）
- `_lib/issue_reporter.py:261`（`--label auto-reported,{category},needs-triage`）
- `_lib/cli/report_issue_cmd.py:30,40-41`（人工/agent 显式触发仍打 `auto-reported`）
- `skills/add-improve/scripts/from_issue.py:99,128-160,196-197`（dedup 扫描 / frontmatter 写入）
- `.gitignore:10`（`.rddf/state/` 被忽略 ⇒ CI 跨 run 无状态）
- 对应改进项：`.rddf/improvements/close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16.md`（AC-6 已改写 + 拆出）
- 配置仓侧（`~/.config/opencode`）：`commands/issue-to-improvement.md`、`scripts/lesson-mining-submit-issue.py`
