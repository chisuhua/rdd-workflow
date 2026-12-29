# ADR-0070 审稿报告 —— issue 入队标签契约（入队票据与来源标签分离）

> 对象：`docs/adr/ADR-0070-issue-queue-label-contract.md`
> 触发来源：交接材料 `governance_tasks`（「确认『人工 issue 加 auto-reported 标签』是否为长期接入契约，还是引入中性标签」）
> 审查链：oracle 第 1 轮（**REJECT**，附推荐契约）→ 起草 ADR-0070 → critic 第 1 轮（**APPROVE_WITH_CONDITIONS**，0 BLOCKER / 6 SHOULD_FIX / 2 NIT）→ 逐条应答
> 预算：architect oracle 1 轮 + critic 1 轮（**未触发复审** —— 0 BLOCKER，按 §评审预算「只有 BLOCKER 触发返工与复审」⇒ SHOULD_FIX 逐条应答后放行）
> 角色：general（本会话 role 分区 = `general`，门控按 general 执行）
> 审查者：oracle / critic 均为只读 subagent，无降级
> 日期：2026-12-29

## 一、意图检查点处置

| 情形判定 | 处置 |
|---|---|
| 意图是否明确且无 ≥2 种合理解读 | **是**。意图 = 裁定「`auto-reported` 是否长期承担人工 issue 的接入契约」；范围边界由 handoff 原话（「属治理/契约决策，不在本次实现内」）+ 用户本轮裁定（「上游 rdd-workflow 新写 ADR」）共同确定 |
| 是否需要问用户 | **是，已问** —— 用户裁定落点为「上游 rdd-workflow 新写 ADR（推荐）」⇒ 避免了在配置仓与上游之间自行择一 |
| 审查域声明 | `审查域: 其他审查`（上游 rdd-workflow 项目根，非 `~/.config/opencode` 治理仓）⇒ 判定行词表用 `判定:` |

## 二、oracle 第 1 轮（`ses_d40a097f8ffexMOcoVoWG6zZmH`，判定 **REJECT**）

### 判定对象（oracle 明示防反向误读）

否决的是 ①「`auto-reported` 继续作为人工 issue 的长期接入契约」（含纯现状与「仅文档正名」方案 a）②「i16 AC-6 按原文保留」；**推荐落地项为方案 (b) 的收敛形态**。

### 关键发现（已独立复核为真）

| 发现 | 复核命令 | 结果 |
|---|---|---|
| CI 跨 run 无 state | `grep -n "rddf" .gitignore` | `.rddf/state/`（`:10`）被忽略 ⇒ 跨 run 防重只剩 `check_dedup` |
| push 在独立步骤 | `grep -n "commit\|push" .github/workflows/issue-auto-handler.yml` | commit/push 在 `:40-48`（Python 退出之后） |
| 在途 run 会被取消 | 同上 `:16` | `cancel-in-progress: true` ⇒ `_handle_issue` 内加标签触发 `labeled` ⇒ 新 run 取消旧 run |
| 半失败丢整批 | 同上 `:40` + `issue_auto_handler.py:248` | commit 步骤**无** `if: always()`；`except` 只捕 `RuntimeError`/`OSError`/`ValueError` ⇒ `TimeoutExpired` 炸穿整批 |
| dedup 口径 | `from_issue.py:128-160` | `improvements_dir.glob("*.md")` **非递归**；`roadmap-meta.yaml` 分支当前 0/181 命中 |

⇒ **metis D-9 的技术前提（「标签动作须留在 `_handle_issue` 内」）在 CI 下不成立** ⇒ i16 的 AC-6 必须改写或拆出。

## 三、critic 第 1 轮（`ses_d40406efcffeUvenJN6rOYX8mv`，判定 **APPROVE_WITH_CONDITIONS**）

`mergeable: yes` / `scope_exceeded: false` / **0 BLOCKER**。

critic 核对了 ADR 引用的全部代码事实（`issue_auto_handler.py:43/134/143/188/197/198/233/248`、workflow `:5/14-16/40-48`、`issue_reporter.py:261`、`report_issue_cmd.py:40-41`、配置仓 `lesson-mining-submit-issue.py:31`、`from_issue.py:196-197`、`test_issue_auto_handler.py:212-215`、`.gitignore:10`）⇒ **全部与实际一致，未发现事实性引用错误**；D1–D8 内部自洽；与 ADR-0027 §3 L2 的划界成立。

### 逐条应答（6 SHOULD_FIX + 2 NIT）

| # | critic finding | 处置 | 落点 |
|---|---|---|---|
| **SF-1** | D8 的注记草案与 M-2 自相矛盾（若注记只写「保留给自动上报通道」，后人会拿它判 M-2 后的 lesson-mining 写入方「违反契约」——恰是 D8 自己警告的失败模式） | **已修**：D8 改写为**显式区分两层** —— in-repo reporter（`_lib/issue_reporter.py`，§3 L2 本体）仍打 `auto-reported`；**配置仓写入方**（仓外）M-2 后打 `needs-proposal` | D8（`:104` 附近） |
| **SF-2** | References 把已被取代的 ADR-0027 §5 当现行证据；§5 的 AND 语义证据链挂在死条文上 | **已修**：AND 语义改标 **gh CLI 事实**（多值逗号串 = 同时具备）；References 对 §5 标注「**已 superseded by ADR-0029（2026-08-24）**，仅作设计史」并补引 ADR-0029（现行 triage 路径不走 label 过滤 ⇒ 无活条文打架） | D2 实现约束 + References |
| **SF-3** | M-3 的「恒成立」过强：两次快照间若有 issue 被 close（人工 triage / not-actionable 会 close）⇒ 判据假红 | **已修**：M-3 判据改为 **`Old_open ∩ C_open_now ⊆ C`**（同刻快照口径），或明示「测量窗口内无状态变化」前提；V-8 同步 | M-3 + V-8 |
| **SF-4** | M-2 的「实际调度器命令行无 `--labels auto-reported` 覆盖」**不可机判**（automation 注册态无仓内文件载体），与 Consequences「迁移判据全部可机判」冲突 | **已修**：M-2 该子项**显式降级为人工审计**（或先把调度命令清单版本化）；Consequences 的「全部可机判」改为「**除 M-2 的调度器覆盖项子项外**均可机判」 | M-2 + Consequences 正面 |
| **SF-5** | V-9「上游与配置仓两侧均绿」未指定命令 | **已修**：上游侧 `./test.sh --gates` + `--full --regression`；配置仓侧 `bun test tests/` + `check-upstream-anchors.sh`（并注明配置仓**无**与上游等价的 `--full --regression` 入口，不要求等价物） | V-9 |
| **SF-6** | 负面/风险章缺回滚路径：CI 并集被 revert 而写入方已切 `needs-proposal` ⇒ 新人工 issue 静默掉队（与备选 C 被拒理由同构） | **已修**：新增「**回滚路径（顺序敏感）**」条 —— 回滚**必须**按「先回滚写入方、再回滚 CI」的顺序；`auto-reported` 分支永久保留即降级路径依托；**顺序颠倒即复现 C 场景** | Consequences 负面/风险 |
| **NIT-1** | V-1 把 `--label` 合法值硬编码 `{"auto-reported","needs-proposal"}` ⇒ 未来加第三种标签会误红 | **已采纳**：改为「∈ **D1 声明的票据/兼容标签集合 S**（本版 S = {...}，未来新增票据时改 D1 表即改 S，断言不硬编码字面量）」 | V-1 |
| **NIT-2** | D5 全量分页 + `auto-reported` 永不移除 + handler 不 close ⇒ open 候选集单调增长，cron 全量扫描无上界 | **已采纳（记录为性能观察，非正确性）**：新增性能观察条 —— 当前 issue 量级（17）无碍，量级上升后评估分页成本 | Consequences 负面/风险 |

### critic 的验证建议（已纳入判据）

- **V-2 对称 case**：并集是**两次**独立 limit-100 查询 ⇒ fixture 须补「单分支 105 + 另一分支 1」的对称 case（当前 fixture 两分支合算 105 可能两分支各未触顶而漏检截断）⇒ **已写入 V-2**。
- M-0/M-3/V-8 需真实 `gh` 访问 ⇒ 属立项后验证，不在本轮实跑（**推断，未验证**）。
- D4 的并发论断（`labeled` 事件与 cron 同 group）建议实现期用真实 labeled 事件复演 ⇒ 属实现期验证项，本篇结论基于 GitHub Actions 对 issues 事件 `github.ref` 同源的行为（**未实测**）。

## 四、ADR 完成的标志核对（architect 产出形态契约）

| 标志 | 状态 |
|---|---|
| 四要素齐（元数据 / 背景与问题 / 决策 / 选项对比表 ≥3 行 / 后果代价 / Verification） | ✅ 六段骨架齐备；备选方案 4 行（A/B/C/D）含「结论 + 理由」 |
| oracle + critic 双审完成 | ✅ oracle 第 1 轮 REJECT（已据此起草）+ critic 第 1 轮 APPROVE_WITH_CONDITIONS（0 BLOCKER ⇒ 无需复审） |
| Status 已转已决状态 | ✅ **Accepted（2026-12-29）** —— 签批判据：critic 第 1 轮 APPROVE_WITH_CONDITIONS 且 **0 BLOCKER** ⇒ 按 §评审预算「只有 BLOCKER 触发返工与复审」，**不触发复审**；oracle → critic 双审链闭合（无豁免，无需用户批准偏离双审要求）；签批时 D1–D8 与本稿立稿所依据的最终正文**逐字一致**（`git diff 9d72a5da..HEAD -- docs/adr/ADR-0070-issue-queue-label-contract.md` 仅 3 行元数据：Status / 关联 change / AC 映射）⇒ **不触发「签批时 D1–D8 变更 ⇒ 同步修订 AC」条款**，实施载体 AC-1..AC-14 无需重编 |
| 「关联 change」已落库或已登记 | ✅ `openspec/changes/close-issue-label-consumption-contract/`（已批准的实施载体，2026-12-29 立项并回填；AC-1..AC-14） |
| 审稿报告已落 `.rddf/reviews/` | ✅ 本文件 |

⚠ **自指审查声明**：本篇由 architect 产出，审查链上的 oracle/critic 跑的是**旧版契约**（`prompts/oracle.md` / `prompts/critic.md` 未因本篇改动）⇒ 对「ADR 形态契约本身」的评估不构成独立证据。

## 五、遗留与后续

- **签批已完成（2026-12-29）**：Status 转 `Accepted`（判据见 §四「Status 已转已决状态」行）；本篇 D1–D8 自评审后未改动，实施载体 AC 无需修订。
- **随本篇一起评审的文字性同步**：ADR-0027 §3 L2 邻近加指向本篇的注记（按 D8 的两层措辞）—— ✅ 已随本篇落地（commit `9d72a5da`）。
- **本篇关联的 change**（`close-issue-label-consumption-contract`）已立项（2026-12-29）⇒ 其实现范围（M-1 上游 CI 改造 + M-2 配置仓写入方切换）不在本篇，由该 change 承接。
- **不在本篇范围**（已登记 backlog）：`_lib/issue_reporter.py` 在 `category == "manual"` 时停打 `auto-reported`（须同步修订 ADR-0027 §3 L2 + 老客户端兼容期）；`check_dedup` 对无 `issue_ref` frontmatter 的人工稿不可见 + 非递归 glob 与 Step 2.5 递归 grep 口径不一致；`manual` 类别标签被机器日摘要复用的语义纯化。
