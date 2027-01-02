# 已批准提案（Plan 阶段输入）

> plan 阶段输入。guide-design 批准后直接落盘 `openspec/changes/<name>/proposal.md`，并写入本索引。guide-plan intake 按链接打开对应 `.rddf/improvements/<name>.md`，并通过 `.rddf/state/.design-handoff.json` v2 的 `changes_pre_created` 数组跳过已落盘的 change（Path A）。

> **supersedes** (2026-07-28): 原始设计（propose Phase 4 自动末尾 + 写 `.rddf/state/propose-review.json`）已被后续 commits 修订：
> - `b4ad917` — relocate to arch Phase 5.5 human-in-loop 节点（**历史**：v2.1+ 已迁移至 guide-design Phase 3，详见 ADR-0025）
> - `a99017b` — refine wording `修复` → `修订`（关联提案 add-change-content-review）
> - 当前最终设计（**已更新** v2.1+，ADR-0025）：`guide-design` Phase 3 拥有 suggestions→approved 迁移的 y/n/d/s 决策；批准动作直接落盘 `openspec/changes/<name>/proposal.md`（Path A，详见 move-proposal-creation-to-design 提案）。Oracle 终端展示 3 级报告（pass/warn/block），不持久化。已实现的孤儿 `skills/_lib/propose_content_review.py` 已删除（`311d497`）。

## 已批准提案

| 提案 | 优先级 | 批准时间 | 批准者 |
|------|--------|----------|--------|
| [fix-workflow-signals-detector-usability](improvements/fix-workflow-signals-detector-usability.md) | P1 | 2027-01-02 | 已批准（2027-01-02 · planner 审查通过 + 修订（metis 1 轮 18 条逐条应答全采纳：立论由「缺夹具」改为「缺规模/耗时维度」；窗口 last-hit 语义不变、超时显式失败）· metis 真审查 1 轮） |
| [fix-lesson-mining-candidate-handoff](improvements/fix-lesson-mining-candidate-handoff.md) | P1 | 2027-01-02 | 已批准（2027-01-02 · planner 审查通过 + 修订（metis 1 轮 17 条逐条应答全采纳：仓内单点生产者 + 只写当日文件 + 排序/上限契约化）· metis 真审查 1 轮） |
| [fix-archive-chain-guardrails](improvements/fix-archive-chain-guardrails.md) | P1 | 2027-01-02 | 已批准（2027-01-02 · planner 审查通过 + 修订（metis 1 轮 27 条逐条应答全采纳：撤回 ARCHIVE_AUTO_MERGE（与 ADR-0061 决策冲突）改为 visibility-only；症状按 tracked=false/true 分型）· metis 真审查 1 轮） |

> **批次说明 (2027-01-02 rdd-planner, 第十四批)**: 本批 3 项均来自 2027-01-02 lesson-mining 实测（流程信号线 / 每日流程 / i19 归档实测），用户指令全部批准。`fix-workflow-signals-detector-usability`（P1 · 编排能力完善 phase-2）：P6 流程信号入口 `mine_workflow_signals.py` 在真实 3.8 GB 会话库上恒超时（`--window-hours 720` 与 `--detector stage_dangling` 均 exit 124 / stdout 0 字节）—— 根因是 `detect_handoff_churn` 对 `session_part`（419,991 行）做无索引 `data LIKE` 全表扫描 + 逐行 N+1 上溯，且 `scan()` 无视 `--detector`；立论经 metis 纠正为**缺规模/耗时维度而非缺夹具**（selftest/单测/bats 已存在）；约束：窗口 last-hit 语义不变、JSON 4 键恒在、逐族 AC 以关系式/夹具判据表述、超时显式失败（缺证 skip 仍 exit 0）。`fix-lesson-mining-candidate-handoff`（P1 · 提案生成阶段 — 自动跨仓分析 phase-1）：每日挖掘产物只带计数表、候选本体躺在 /tmp（issue #20 现场复核）—— 新增仓内单点生产者写 `.rddf/reviews/<date>-lesson-mining-improvement-candidates.md`，只写当日文件、Top-N=10 按族内命中数降序、指针去绝对路径；仓外 automation 接线标为人工步骤（不可机判、不写 AC）。`fix-archive-chain-guardrails`（P1 · 阶段步骤化执行 phase-2）：归档链 4 处护栏缺位（未合入无提示 / `tasks_done` 挂可跳过步骤 / cleanup 污染索引 / 归档改主 spec 打破冻结清单）—— metis 复核出原方案的 `ARCHIVE_AUTO_MERGE` 与 ADR-0061 决策原文正面冲突（`docs/adr/ADR-0061-archive-gate-refuses-unmerged-branch.md:107/110`），**已撤回**改成 visibility-only，自动合并移入 Out Scope 并写明升级路径（需 architect 先出 ADR-0061 delta）。**审稿**：metis 1 轮（3 份合并，62 条 findings：A1 18 / A2 17 / A3 27，逐条应答全采纳）已回写各草稿「metis 结论」段。**门禁**：3 份均过 `pre_create_brainstorm_check.sh` HARD-GATE，已 `rddf planner attach` 到对应 phase，已登记 improvement-suggestions（待审）→ 本批移出并登记进 approved。**依赖与实施**：A2 依赖 A1 先把流程信号入口修通（A1 → A2 → B 推荐顺序）；3 份均走 rdd-builder 完整流程（P0 生成 openspec proposal + design/tasks）。**并行产物**：i20（auto-handler 占位稿，正文未 brainstorm）按用户决议**已推迟登记**（口径同 i17/i18），不动正文、不立项。: 本批 1 项 `fix-archive-moves-commit-and-amend-guard`（P0）来自用户报告 2027-01-01 —— `rdd-workflow _lib/archive.sh::commit_archive_moves` 的归档提交缺陷。**证据基线**：本仓 git 2.43.0 隔离沙箱逐段实测复现（四种触发形态：change 目录未被 git 跟踪 ⇒ `fatal: pathspec '…' did not match any files` exit 128 / 项目无 `openspec/specs/` ⇒ 同型 / 路径被 `.gitignore` 覆盖 ⇒ `The following paths are ignored…` exit 1 / change 目录已不在磁盘且从未被跟踪 ⇒ 同 128；整条 `git add` **原子失败** ⇒ 归档移动一个都没进 git）；末尾无条件的 `git commit --amend --no-edit` 随后把 cleanup 的删除折进**上一个无关提交**并重写其 SHA（用户侧观察 2d455313 → 6f5dc9aa）⇒ change 内容从 git 历史删除却从未归档。**审稿**：metis 1 轮真审查 19 条逐条应答落地（采纳 17 / 部分采纳 1 / 不采纳 1）—— 采纳要点：① `git rm -r --ignore-unmatch` 补判别谓词（目录已不在磁盘上 **且** 仍被跟踪；目录在磁盘上时禁止用 `git rm`，否则删工作区文件）；② 存在判据从 `[ -d ]` 改为「有可 stage 内容」（`git status --porcelain -uall`），并新增第 4 种触发形态（`.gitignore` 覆盖，exit 1 异码同型后果）；③ amend 守卫定案为 **SHA 比对**（subject 比对有同名 change 二次归档的假阳性），通道定为 stdout 标记行 `ARCHIVE_COMMIT_SHA=<sha>`（命令替换跨 subshell 有效；`quick_closeout.sh:348` 的调用点须改为捕获后回显）；④ 逃生阀 AC-10/AC-11 —— `SKIP_ARCHIVE_AUTO_COMMIT=yes` 时 helper 早返回不提交但 `:1717` 仍 amend ⇒ **今天就在改写历史**、违反 `archive-auto-commit` spec :33-40，如实标注为既存违规；⑤ 纳入 lightweight 路径（`phase3_archive.sh:318` 之后无 commit ⇒ staged 残留永不落库）；`archive_commit_sha` 悬空改为逐路径 3 个采集点；⑥ step 8（`mark_iteration_archived`）**保留原位**（tasks.md sidecar `:1658-1662` 的顺序约束），改为 amend 后**只回填 SHA**；脏检查改 `git -C` 与保留 `cd` **成对**修改；⑦「容错 ≠ 静默」提升为第三条语义要求（独立 MUST）；⑧ 独立提交 subject 用 `chore(archive-residue)` —— **不得**复用 `chore(post-archive)`（该 message 已被实现弃用且被 10 处 bats 断言约束）。**不采纳 1 条**：metis 的「空目录 ⇒ `git add` fatal」论断经实测**为假**（git 2.43.0 对空目录/纯空子目录返回 0）⇒ 不写入草稿；其结论方向改由「可 stage 内容」判据 + ignore 形态承担。**不拆提案**：两条失效链共用同一前提（「归档提交存在」）与同一代码区域（`archive.sh:1919-1936` + `:1717-1719`），另开出 B 的第二个触发形态（SKIP 跳过）也共用同一守卫 ⇒ 改为在草稿内标注两条链各自的 owner/severity + 每条 AC 标注作用域（helper 级 / 调用方级 / 端到端级）。**门禁**：brainstorm HARD-GATE exit 0、占位符 0、delta carrier 3 requirements / 0 problems、doctor `improvement-frontmatter-consistency` / `improvement-delta-carrier` / `improvement-status` 全绿、`deferral-registration` 0 WARNING、hard-gate baseline 落 pass 桶。**主题**取 `.rddf/roadmap.md` Phase Skeleton phase-4 的 Theme 列（`多方对称 + 回归 (P1-P3, 后续)`）。**依赖与边界**：仓内无前置依赖（纯 `_lib/archive.sh` + `_lib/quick_closeout.sh` + `skills/rdd-builder/scripts/phase3_archive.sh` + `openspec/specs/archive-auto-commit`），可独立实施；**存量漂移另案**（`post-archive-cleanup-hook/spec.md` 仍写「hook MUST commit 1 个 `chore(post-archive)` 提交」而实现自 `reduce-archive-commit-noise` v2.2.4 起早已不 commit ⇒ 登记 另案（backlog：post-archive-cleanup-hook spec 与实现漂移）；doctor「归档目录存在未跟踪内容」检测另案（backlog：doctor 增加「归档目录存在未跟踪内容」的检测）—— 本稿修的是**新发生的**改写，不追溯修复用户仓已被改写的历史（不可逆）。**实施建议**：走 rdd-builder 完整流程（P0 生成 openspec proposal + design/tasks）；改动面跨 3 个归档路径 + 1 份 spec + 既有 bats 断言核对（`test_commit_archive_moves.bats` / `test_archive_sibling_commit_semantics.bats:118-125` / `test_post_archive_cleanup_*.bats` 共 10 处）⇒ 不宜走 rdd-quick。

> **批次说明 (2026-12-31 rdd-planner, 第十二批)**: 本批 1 项 `lesson-mining-2026-12-31-每日会话教训候选-175-类-i19`（P1）来自 issue `chisuhua/rdd-workflow#19` 的 P3 复核（`lesson-mining-daily` 2026-12-31 日报，175 类候选 ⇒ 收敛为 **1 条意图已定的单候选**；证据 = 稿内「复核数据 / 假阳性」两表的 issue 同窗口只读重跑，**绝对值只作背景，AC 一律用关系式 / 夹具判据**）。审稿：metis 1 轮真审查 24 条逐条应答落地（P0 全采纳：判定闭集化 / 治理边界**不新增 detector** 而用独立 `why` 标签 + 独立聚合键 / 证据口径统一 / 截断可见化 / 跨仓 `DET_ROW` 契约守护 / `count`·`first`·`last` 变化属预期）—— ⚠ **该轮 metis 在 issue 补全阶段已跑**，planner 评审**复用**该轮，**不重复消耗预算**。本轮 planner 另补 **5 处 deferral 登记**（`rddf doctor --category deferral-registration` 5 WARNING → 0；登记形式 `另案（已登记：subagent-shell-prompt-permission-alignment）` / `另案（backlog：…）`）。门禁：brainstorm HARD-GATE exit 0、占位符 0、`## Acceptance` 11 条机判 AC、doctor `improvement-frontmatter-consistency` / `improvement-status` / `improvement-delta-carrier` 全绿；主题取 `.rddf/roadmap/phases/phase-1.md:6` 行首 `主题:` 值。依赖与边界：治理门 fail-closed 拒绝的**根因**在治理仓专稿 `subagent-shell-prompt-permission-alignment`（**跨仓，不在本仓实施**，本稿只做分型与可观测）⇒ 仓内无前置依赖，可独立实施。实施建议：走 rdd-builder 完整流程（P0 生成 openspec proposal + design/tasks）；改动面 = `skills/session-lesson-mining/` 1 个脚本 + 夹具 + 文档 + bats，**不改**检测器清单 / md 表行数 / 跨仓解析面；因 JSON 输出新增 `_meta` 键且既有 bats 精确断言可能同批翻转 ⇒ 不宜走 rdd-quick。
> **批次说明 (2026-12-28 rdd-planner, 第十一批)**: 本批 3 项来自 `dd7ec410`（另一会话 2026-12-28 起草的 CppTLM spoke 设施可达性审查后续）：`add-commit-gate-cmake-ctest-candidate` / `add-worktree-context-parity-check` / `make-adr-namespace-and-pointer-gate-configurable`。三份均先补齐 `## 关键场景` 过 brainstorm HARD-GATE，再经 metis 1 轮真审查（每份 1 轮，在预算内）并逐条应答（P0/P1 全采纳：cmake 提案 Requirement 名对齐 main spec 标题 + 候选优先级/混合仓 + `add_test(` 证据口径 + 面 ⑤ 互斥；worktree parity 提案 3×3 真值表 + carry 语义纠正 + `_carry_artifacts` 单一入口 + 路径校验/schema/symlink 政策；ADR 命名空间提案 事实更正（≥10 处硬编码）+ 配置落点收敛 `adr.namespaces` + canonical id/跨树兼容 + 失明探针独立 + 基线三 guard）。三份相互独立，均改公共契约/多模块 ⇒ 走 rdd-builder 完整流程；证据基线见 `.rddf/reviews/rdd-workflow-feasibility-review-2026-12-28.md`（别仓实测数只作立项期证据，非 AC）。

> **批次说明 (2026-12-27 rdd-planner, 第十批)**: 本批 1 项 `add-improvement-hardgate-legacy-baseline` 承接第九批 `fix-improvement-generator-input-completeness` 明确「不批量改写存量」后留下的问题：存量 409 份中 326 份不过 brainstorm HARD-GATE（终态 323）、145 份缺 `## 关键场景`（终态 144）；门禁 pre-create only ⇒ 落差不可见、无「历史存量豁免 vs 新增违规」基线。方案：不追溯 + 冻结基线 + 真棘轮（`--refresh` 增长须显式 `--accept-new-entries <N>`）+ 活跃池例外（复用 `collect_pending`）。审稿：metis 1 轮 14 条全采纳（数字口径更正：checkbox<3 门禁自报 3 份而实际 0-checkbox 154 份因 `count_checkboxes` bug 漏判；主题不匹配 312 = 无主题行 233 + 有主题不匹配 79；终态口径用 `classify_improvement_status` 得 323/144）。依赖：必须在 `fix-improvement-generator-input-completeness` 之后实施（门禁增补 `关键场景` 后 fail ≈390/410 即初始基线）。门禁 bug 登记 `另案（backlog：brainstorm-hgate-checkbox-count-bug）`。

> **批次说明 (2026-12-27 rdd-planner, 第九批)**: 本批 4 项来自 2026-12-27 会话记录复盘（opencode 会话库 sqlite 实测 + 本机 `.rddf/state` 实测）；可复核证据基线落 `.rddf/reviews/add-workflow-process-lesson-mining-verify.md`（确认时点 2026-12-27）。四项均过 brainstorm HARD-GATE；证据基线中的绝对数（悬空 stage 33、终态 105 vs 23 等）按「基线非 AC」只作立项期证据。

> **审稿记录**: metis 1 轮覆盖本批（每份 1 轮，在预算内）。前 3 份在立项时已并入 metis 1 轮结论；本次 `fix-improvement-generator-input-completeness` 补审 metis 1 轮 22 条，21 条采纳 + 1 条数字口径更正（metis 数 `^## 关键场景` 前缀 265 含 1 份带副标题的 `## 关键场景（Key Scenarios）` 文件；生成器候选为精确标题 `^## 关键场景\s*$` ⇒ 精确命中 264、缺 **145** 不是 144）。逐条处置见该提案「## metis 结论」表。planner 未开第二轮（预算 1 轮/improvement）。

> **依赖说明**: `add-workflow-process-lesson-mining` 依赖本批前两份 —— `fix-session-lesson-mining-export-schema-drift`（导出器修好才有会话内 skill/tool 调用序列）与 `fix-rddf-session-phase-lifecycle-consistency`（事件面两面一致 + 判别力载体）。其余相互独立。

> **实施建议**: 建议顺序 `fix-session-lesson-mining-export-schema-drift` (P0) → `fix-rddf-session-phase-lifecycle-consistency` (P1) → `add-workflow-process-lesson-mining` (P1) → `fix-improvement-generator-input-completeness` (P1，可并行)。四项均走 rdd-builder 完整流程（均改公共契约/多模块，> rdd-quick 阈值 per ADR-0047）。`fix-improvement-generator-input-completeness` 起手须先落 `**delta**` 的 `generate-proposal-empty-section-fallback` MODIFIED delta。

> 2026-12-18：`fix-phase2-5-review-noninteractive`、`fix-iteration-tasks-snapshot-midflow` 已审查批准并于 commit `ca31daaa` 落地（未走 openspec change 归档流程）；条目自本表移出。

> **批次说明 (2026-11-16 rdd-planner, 第八批)**: 本批 5 项为 `rddf-layout-manifest`（第七批，同日归档）验收/归档过程暴露的产品侧缺陷（原 9 条 follow-up，合并同类 + 撤回 1 条误报）：
> 1. **`fix-p3-verifier-gate`** (P1) — `phase3_archive.sh:26-32` 检查不存在的 `verifier_run.sh` ⇒ 预调用恒跳过，`VERIFIER_EXIT` 初值 0 被当作「验收通过」；且 `run_verification.sh` 是 staging 脚本（`Exit 0 = agent 待验证`），改名也修不好。改为调用既有 `_lib/archive.sh:360-556 archive_gate_check`，并修 `openspec_tracked=false` 分支（`:612-620` 提前 `return 0`，早于 `:629` 的 gate ⇒ 本仓归档路径没有 AC 门）
> 2. **`fix-phase3-cleanup-wiring`** (P1) — `post_archive_cleanup.sh` 155 行只有函数定义、无脚本入口；`phase3_archive.sh:101` 用 `bash` 执行它 ⇒ 函数从未运行（实测零输出 exit 0），`2>/dev/null` 再吞掉一切。原判「参数顺序反」不是症状来源；库被直接执行时改为 fail loud
> 3. **`fix-worktree-archive-path`** (P1) — phase3 在 worktree 里跑 `openspec archive`；本仓 `openspec_tracked=false` 且 `openspec/` 整树 gitignored，worktree 里是普通拷贝 ⇒ 记录与 spec 合流随 worktree 清理丢失。`archive_change` 的 false 分支（回主仓归档）本就正确但被绕过。附 worktree/lightweight × tracked 四格矩阵 + lightweight 已知缺口
> 4. **`register-change-in-iteration`** (P2) — `sync_iteration_after_archive` / `force_mark_archived` 只更新已存在条目，全仓无创建时注册路径；实测未注册 change 的 `rddf status` 返回 `not found`、归档 iteration 回写被跳过。`store.set_status` 本就支持创建 ⇒ 只补调用者，不新建模块
> 5. **`fix-flow-drift-batch-1`** (P2) — `SKILL.md:155` 段头正则缺 `Acceptance`（实现 `protocol.py:34` 已有 ⇒ doc drift，非运行时缺陷）；`layout_check.py:126` 给 file 条目也加尾斜杠（实测 `create .rddf/roadmap.md/`）；`rdd_verify_cmd.py:410` 的 `_migrate_legacy_state` 在 dry-run 判断前无条件执行（fixture 实测真移动文件）
>
> **撤回记录**: 原 F-1「`rdd-verifier` 不认 `## Acceptance` ⇒ 假阴性跳过验收」撤回 —— 实测 staged context `ac_count: 18`，`protocol.py:34` 已支持该段头；原判断读取了错误的 dict key（`acceptance_criteria`，实际为 `acs`）。其残余（SKILL.md 文档正则漂移）并入第 5 项
>
> **审稿记录**: metis 1 轮（2026-11-16，5 份合并一次调用，每份 1 轮在预算内）。4 处 P0 全部采纳并重写草案：① F-9 根因纠偏（库无脚本入口被 `bash` 执行，非参数顺序）；② 删除 D1 的重复实现、改调既有 `archive_gate_check`；③ D3 补模式矩阵 + lightweight 出口（`archive_change` 要求 worktree 存在）；④ D4 的 AC 口径纠偏（`roadmap-feature` CRITICAL 判据与 `changes[]` 无关，实测不受影响）。其余 P1/P2 finding 的逐条处置见各提案「## 审稿记录」段。planner 未开第二轮（预算 1 轮/improvement）
>
> **依赖说明**: `fix-worktree-archive-path` 必须在 `fix-p3-verifier-gate` **之后**实施 —— 前者把归档交给 `archive_change`，后者的 `openspec_tracked=false` 分支补门若未落地，门会被 `archive_change` 的提前 `return 0` 绕过。其余三项相互独立
>
> **实施建议**: 三项 P1 均走 rdd-builder 完整流程（每项 > rdd-quick 阈值 per ADR-0047）。建议顺序：`fix-p3-verifier-gate` → `fix-worktree-archive-path` → `fix-phase3-cleanup-wiring` → `register-change-in-iteration` → `fix-flow-drift-batch-1`（前两项改同一段代码，先 gate 后路径；cleanup 项与归档路径无硬顺序，但合并验证更省）
>
> **重叠检查**: 与 `archive-iteration-sync` / `fix-archive-iteration-sync` / `harden-archive-iteration-sync` 不重叠 —— 本批只补「创建时注册」与「归档 sync 可达性」，不改 sync 本体；与 `post-archive-cleanup-hook` 不重叠 —— 本批只修「库被当脚本执行」与 source 静默，不改 cleanup 清单

> **批次说明 (2026-11-16 rdd-planner, 第七批)**: 本批 1 项 rddf-layout-manifest 为 `.rddf/` 布局建立单一机读真源（消费方提问触发）：
> 1. **`rddf-layout-manifest`** (P1) — `.rddf/` 的「有哪些条目、谁读谁写、是否入库」无单点真源：ADR-0026 已定义 `runtime-only`/`committed` 二分但无机器可执行形态；路径常量仅 `_lib/core/defaults.py:24-32` 的 2 条 DEFAULTS + `:67-71` 的 5 个模块常量；散文只覆盖 handoff 三文件与 `detectors/`/`actions/`；doctor 24 个 category 无布局类（`SKILL.md:4` 仍写「13 file categories」）。修复策略：新增 `_lib/core/rddf_layout.py` 单一清单（`path`/`kind`/`read_by`/`write_by`/`required_when`/`transient`/`class`/`severity`）+ 只读子命令 `rddf layout --json`（清单出口，带 `schema_version`/`tool_version`，无时间戳 ⇒ 字节确定）+ doctor `layout` category（诊断出口，三支判据，只扫一层，永不 CRITICAL）+ `docs/architecture/rddf-layout.md`（表格 + 新增条目三步 + 文件级一节，以代码为源）
>
> **审稿记录**: metis 1 轮（`.rddf/reviews/rddf-layout-manifest-planner-review.md`，13 条 finding 全部采纳）+ build 侧证据核对 1 轮（`.rddf/reviews/rddf-layout-manifest-builder-review.md`，4 BLOCKER + 9 SHOULD_FIX 全部处置）。BLOCKER 处置要点：① 清单出口独立为 `rddf layout --json`，不改共享 `doctor_render.py`（其 `timestamp` 与 24 个 category 的 JSON 契约保持不变）；② 目录条目 ignore 判定改用 `<path>/.probe` 探针（目录含 tracked 文件时 `git check-ignore <dir>/` 假红）；③「文件级」一节改以代码为源，并本次一并修 `state-and-events.md` 的 v3 遗留 handoff 表
>
> **依赖说明**: 无。消费方（opencode-config 的 `workspace.json`）属外部工具私有，不进本清单
>
> **实施建议**: 走 rdd-builder P0-P3 完整流程（7 新增文件 + 7 改动文件 > rdd-quick 阈值 per ADR-0047）。轻量模式（无 worktree，直接 master commit）。`openspec/changes/<name>/proposal.md` 由 rdd-builder P0 生成
>
> **重叠检查**: 与 `add-skills-lib-api-doc`（P2，`skills/_lib/` API 文档化）不重叠 —— 本项只覆盖 `.rddf/` 布局面，不涉及 `skills/_lib/` helper 目录；与 `fix-skill-manifest-drift`（done）不重叠 —— 后者治 skill 清单漂移，本项治 `.rddf/` 布局漂移，机制同源但对象不同
>
> **立项期已知状态（非本项缺陷，rdd-builder P0 后自愈）**: `rddf doctor --category roadmap-feature` 报 1 条 CRITICAL —— `iteration.json feature_view missing active feature 'feat-rddf-layout-manifest'`。根因：`feature_view.features` 由 `iteration.json::changes[]` 按 `parent_feature` 派生（`skills/feature/scripts/feature_view.py:294-330`），而 `feat-rddf-layout-manifest` 名下尚无 change（change 由 rdd-builder P0 创建并注册）。feature fragment 的合法状态只有 `active`/`done`/`archived`（`_lib/roadmap_state.py:610,971`），无 `proposed` 可用 ⇒ 「active 且零 change」必然触发该 CRITICAL。**处置**：保持 `status: active`，待 rdd-builder P0 注册 change 后由 `rddf feature` 自动补齐。已记为待立项的 follow-up（checker 未容忍「active feature 尚无 change」这一过渡态）

> **批次说明 (2026-09-28 rdd-planner, 第六批)**: 本批 1 项 consolidate-resolve-project-root-helpers 为 fix-skill-layer-resolution-bash (P3, 已 ship commit 1bcb8a0) 实施审计时识别的跨语言漂移风险:
> 1. **`consolidate-resolve-project-root-helpers`** (P3) — bash + Python 双语言 helper 现为独立实现,无共享 contract → 行为可能漂移 (如 bash helper 未来支持 RDDF_PROJECT_ROOT override 而 Python 不知道)。修复策略: 单一 contract YAML 文件 (`skills/_lib/_resolve_project_root_contract.yaml`) 定义 4 个 invariant (env override / git probe / cwd fallback / function signature),双语言 helper 都从 contract 推导。比 codegen 更轻量 (不引入 build step),用约束 test (3 impl × 4 invariant = 12 cases) 确保未来修改不破坏 invariant
>
> **依赖说明**: skills/_lib/orchestrator_entry.sh::_resolve_project_root (shipped), skills/_lib/_python_resolve_project_root.py::resolve_project_root (shipped commit 281423d), _lib/cli/__main__.resolve_project_root (per ADR-0033)
>
> **实施建议**: 走 rdd-builder P0-P3 完整流程 (4 files > rdd-quick 阈值 ≤ 2 files per ADR-0047: 1 contract + 2 test files)。轻量模式 (无 worktree,直接 master commit)
>
> **重叠检查**: 无 (新 contract 文件 + 2 新 test files)。3 个 impl 不重写 (per MN-CRP-1,只加约束 test)。与 add-skills-lib-api-doc (P2 proposal) 互补 — 前者是 contract,后者是 docs

> **批次说明 (2026-09-27 rdd-planner, 第五批)**: 本批 1 项 fix-skill-layer-resolution-bash 为 add-skill-layer-resolve-project-root-helper (P2, 已 ship commit 281423d) 实施审计时识别的 bash-side counterpart:
> 1. **`fix-skill-layer-resolution-bash`** (P3) — `skills/rdd-arch/scripts/roadmap_incremental_update.sh:25-33` 手动重新实现 `RDDF_PROJECT_ROOT` env check + git probe fallback,而不调用 `skills/_lib/orchestrator_entry.sh:33` 的现有 bash helper `_resolve_project_root`。修复策略:让该 script 用现有 bash helper,与 Python wrapper 形成双语言对称(5 Python + 3 bash scripts 共用 source of truth)。**澄清 user 描述**: `RDDF_HUB_REPO` 等只在 Python scripts 用,bash 0 hits (grep 验证)
>
> **依赖说明**: skills/_lib/orchestrator_entry.sh::_resolve_project_root (existing), add-skill-layer-resolve-project-root-helper (shipped commit 281423d)
>
> **实施建议**: 走 rdd-quick 旁路 (2 files + 3 tasks 符合 ADR-0047 ≤ 2 + ≤ 3 阈值)。轻量模式 (无 worktree,直接 master commit)
>
> **重叠检查**: 无 (单一 file refactor + 3-case bash test)

> **批次说明 (2026-09-27 rdd-planner, 第四批)**: 本批 1 项 add-skill-layer-resolve-project-root-helper 为 fix-skill-layer-project-root-anti-pattern (P2, 已 ship commit c217cde) 实施审计时识别的 layering violation:
> 1. **`add-skill-layer-resolve-project-root-helper`** (P2) — 5 个 skill scripts 在 fix-skill-layer 实施后都 `from _lib.cli.__main__ import resolve_project_root`(绕开 skills/_lib/),违反 skill layer 自包含约定 (per `skills/_lib/iteration/__init__.py:3-10`)。修复:在 `skills/_lib/_python_resolve_project_root.py` 加 Python wrapper(行为 parity delegate 到 `_lib.cli.__main__.resolve_project_root`),5 个 scripts 改 import 路径。**与 bash 对齐**:bash `_resolve_project_root` 已在 `skills/_lib/orchestrator_entry.sh:33`,Python 端补对应 wrapper 实现双语言对称
>
> **依赖说明**: fix-skill-layer-project-root-anti-pattern (shipped commit c217cde), bash `_resolve_project_root` (existing), `_lib.cli.__main__.resolve_project_root` (per ADR-0033)
>
> **实施建议**: 走 rdd-builder P0-P3 完整流程 (6 files > rdd-quick 阈值 ≤ 2 files per ADR-0047)。机械化 sed 替换 + 新单元测试覆盖 submodule/worktree/非-git edge cases + bash parity test
>
> **重叠检查**: 无 (新 wrapper module + 5 import path 改 + 新 test file)。不修改 `_lib.cli.__main__.resolve_project_root()` (per MN-SLP-3), 不重命名函数 (per MN-SLP-1), 不修改 bash `_resolve_project_root` (per MN-SLP-4)

> **批次说明 (2026-09-26 rdd-planner, 第三批)**: 本批 1 项 fix-skill-layer-project-root-anti-pattern 为 fix-33-handlers-project-root-anti-pattern (P2, 已 ship commit ab5ded7) 显式 scope-out 的 follow-up:
> 1. **`fix-skill-layer-project-root-anti-pattern`** (P2) — 5 个 `skills/*/scripts/*.py` skill scripts 仍用 `os.getcwd()` 作为 project_root fallback (`propose_quality_check.py` + `propose_quality_hook.py` 用 `PROJECT_ROOT` env var; `report_issue_rfc.py` + `sync_hub.py` + `watch_hub.py` 用 `RDDF_PROJECT_ROOT`)。Skill layer 完全不用 `_lib.cli.__main__.resolve_project_root()` (0 hits grep)。关键发现:skill layer 用 env var 双轨制(`PROJECT_ROOT` 来自 bash scripts,`RDDF_PROJECT_ROOT` 来自 Python `__main__.py:203` setdefault)。修复策略保留双轨制 (不重命名 env var),只把 `os.getcwd()` 替换为 `resolve_project_root()` (env var override 优先)
>
> **依赖说明**: fix-33-handlers-project-root-anti-pattern (shipped)
>
> **实施建议**: 走 rdd-builder P0-P3 完整流程 (6 files > rdd-quick 阈值 ≤ 2 files per ADR-0047)。机械化 sed 替换 + 新单元测试覆盖 submodule/worktree/非-git edge cases。轻量模式 (无 worktree,直接 master commit)。Bash scripts 已正确 (`skills/_lib/orchestrator_entry.sh:33` 已有 `_resolve_project_root` helper),不需要改
>
> **重叠检查**: 无 (refactor + 新 test file)。不改 env var 名 (per MN-SL-1 双轨制向后兼容), 不改 bash scripts (per MN-SL-2), 不改 `resolve_project_root()` 本身 (per MN-SL-3)

> **批次说明 (2026-09-25 rdd-planner, 第二批)**: 本批 1 项 fix-33-handlers-project-root-anti-pattern 为 fix-cmd-help-handling (P1, 已 ship commit 200efdd) 实施审计时识别的 follow-up architectural debt:
> 1. **`fix-33-handlers-project-root-anti-pattern`** (P2) — 32 个 `_lib/cli/*.py` handler 文件重复使用 `os.environ.get("RDDF_PROJECT_ROOT") or os.getcwd()` 反模式 (~36 处 occurrences),而 `_lib/cli/__main__.py::resolve_project_root()` (per ADR-0033 submodule-aware git 探测) 已实现但**无 handler 使用**。这是 fix-cmd-help-handling 的根因层修复 (dispatcher-level 拦截只解决了 e2e test 6 symptom,32 handler 业务逻辑仍用 anti-pattern:在 git submodule / worktree 内执行时 cwd 解析错误)。修复策略: `_lib/cli/__init__.py` re-export `resolve_project_root` 单点引用 + 32 handler 把 `RDDF_PROJECT_ROOT or os.getcwd()` 改为 `RDDF_PROJECT_ROOT or resolve_project_root()` (保留 env override 向后兼容)
>
> **依赖说明**: fix-cmd-help-handling (shipped)
>
> **实施建议**: 走 rdd-builder P0-P3 完整流程（32 文件 > rdd-quick 阈值 ≤ 2 文件 per ADR-0047）。机械化 sed 替换 + 单点 re-export + 新单元测试覆盖 submodule/worktree/非-git edge cases。轻量模式（无 worktree,直接 master commit）
>
> **重叠检查**: 无 (refactor + 新 test file)。不修改 `resolve_project_root()` 本身 (per MN-PR-1), 不改 `__main__.py:203` 的 `setdefault` (per MN-PR-2 backward compat)

> **批次说明 (2026-09-25 rdd-planner)**: 本批 1 项 fix-cmd-help-handling 为 rdd-workflow-e2e PR #1 merge (commit 6628bb1) 后 CI regression audit (2026-09-25) 暴露的主仓 CLI 契约 bug:
> 1. **`fix-cmd-help-handling`** (P1) — 36 个 `rddf <sub>` 中 2 个 `--help` 违反 argparse 标准契约 (`rddf contract-check --help` EXIT=2 因 handler 自定义 store_true 覆盖 argparse 自动 help; `rddf archive-sync --help` 把 `--help` 当 change name EXIT=1)。修复策略选项 B (推荐): 在 `_lib/cli/__init__.py::route()` 入口统一拦截 `--help`/`-h` + 打印 subcommand-specific usage + EXIT 0,与 argparse 默认行为一致,消除整个类 bug 的可能性
>
> **依赖说明**: 无；后续 follow-up 建议 `fix-33-handlers-project-root-anti-pattern` (33 handler 用 `RDDF_PROJECT_ROOT or os.getcwd()` 反模式,应统一用 `__main__.resolve_project_root()`)
>
> **实施建议**: 走 rdd-builder P0-P3 完整流程。Scope ≤ 2 文件 (`_lib/cli/__init__.py` + `tests/unit/test_route_help_handling.py`)，可能触发 rdd-quick 旁路 per ADR-0048 §Decision 3 (因 scope ≤ 2 + ≤ 3 tasks)
>
> **重叠检查**: 无. fix-cmd-help-handling 仅触及 `_lib/cli/__init__.py::route()` 入口 + 新 test file, 不影响具体 handler 业务逻辑 (34 个 subcommand 已正确)。不修改 33 文件的 `RDDF_PROJECT_ROOT or os.getcwd()` 反模式 (那是 follow-up improvement)

> **批次说明 (2026-09-24 rdd-planner)**: 本批 3 项 Wave 3 提案 (本次批准) 为 `complete-guide-orchestrator-flow` (Wave 2, 已 ship 2026-09-24) 之后的剩余 gap:
> 1. **`wave3-opencode-session-injection`** (P1) — Step A.6 多窗口 owner 区分依赖 OpenCode 平台层 `$OPENCODE_SESSION_ID` 真值注入 (依赖 OpenCode 外部项目, R1 高风险; 方案 B 作为 fallback)
> 2. **`wave3-phase-heartbeat-progressing`** (P2) — Step A.5 `phase_heartbeat` 接入生产路径 + schema context 携带 `tasks_total`/`tasks_completed`, 让 synthesizer 渲染真任务进度 (解决 AC-G3 "0/1" 语义贫弱)
> 3. **`wave3-rddf-session-show-events`** (P2) — Step A.6 `rddf session show --events` 历史回放 CLI (按 owner/session/kind/time-range 过滤 events.jsonl)
>
> **依赖说明**:
> - P1 (opencode-session-injection) **依赖 OpenCode 平台层 API 改动** — 跟踪 OpenCode 排期, 短期不可 ship 时实施方案 B (rdd-workflow-side fallback)
> - P2 (phase-heartbeat) 独立可 ship — schema 扩展在 `context` 子键加 optional 字段, 不改 ADR-0055 7 类 event_type 白名单 (MN-HB1)
> - P2 (rddf-session-show-events) 独立可 ship — 与 P2 heartbeat 软协同 (hard dep on events.jsonl 数据层, 已 ship)
>
> **实施建议**:
> - P2 heartbeat **先 ship** (依赖最少, 独立可测; 提升 AC-G3 体验)
> - P2 show-events **并行 ship** (与 heartbeat 互补; 共享事件 schema)
> - P1 opencode 跟踪 OpenCode 排期 — 不可 ship 时实施方案 B (避免长期 blocking)
>
> **重叠检查**: 无. 3 项触及不同文件 (`rddf_session_hooks.sh` heartbeat heredoc / `_lib/cli/session_show_cmd.py` 新增 / OpenCode 平台层). P2 心跳 schema 扩展不影响 P2 show-events 读取 (向后兼容 optional 字段).

> **批次说明 (2026-09-10 design-done)**: 本批 4 项提案 (本次批准) 为 KNOWN_FAILURES baseline 衍生, 全部为 test-fix / docs-fix 小修, 低风险独立可并行. 计划按下列顺序实施 (合并到 single feature: feat-fix-audit-findings):
> 1. **`fix-parametrize-planner-feedback-id-date`** (P2) — first: 重构 5 个 hardcode 日期测试为 tmp_path fixture, 解决时间炸弹
> 2. **`fix-rebuild-adr-index-for-0049-0050`** (P2) — independent: 重生成 docs/adr/README.md 索引 (缺 ADR-0049/0050)
> 3. **`fix-update-doctor-main-category-count`** (P2) — independent: 测试断言 10→11 (新 gitignore category), 提取 _CATEGORY_NAMES 常量
> 4. **`fix-remove-stale-filled-at-regression-test`** (P3) — independent: 改 TestFilledAtRegression 用 tmp_path fixture (推荐选项 B, 保留意图)
>
> **依赖说明**: 4 项之间**无依赖**, 可并行实施. 唯一共享上下文: 同属 `feat-fix-audit-findings` feature (refs phase-1~4), 实施后合并 KNOWN_FAILURES baseline 减 10 项 (5+2+2+1).
>
> **重叠检查**: 无. 每个 proposal 触及不同测试文件 (`test_planner_feedback_id_uniqueness.py` / `test_adr_index_gate.py` / `test_doctor_main.py` / `test_cli_all_subcommands.py`), 无 file conflict.

> **依赖声明 (2026-08-05 design-done)**: 本批 7 项提案 (本次批准) 形成强依赖链, 计划按下列顺序实施:
> 1. **`fix-archive-iteration-sync`** (P0) — first: 定义 `sync_iteration_after_archive` helper, 装到 `archive.sh::archive_change()` + `archive_on_main.sh` + `rddf status --archive` 3 个入口
> 2. **`fix-archive-on-main-flow`** (P0) — after #1: 给 `archive_on_main.sh` 加 `--confirm-main` 必填 + 失败回滚 (在 #1 的 helper 之上加固)
> 3. **`add-archive-post-commit-hook-and-force-flag`** (P0) — after #1: 凭 #1 的 helper 拦截裸 `git mv` 路径 + `--force` 消除绕过动机 (AC-16 硬约束)
> 4. **`fix-rddf-status-corrupt-message`** (P1) + **`rddf-iteration-strict-schema`** (P1) — 并行: 共修 `status_cmd.py` + `state_reader.py`, 建议合 PR 避免 collision (前者修 read-side 消息折叠, 后者加 `rddf iteration lint` + `allowed-fields` 写前预检)
> 5. **`fix-tasks-md-archive-residue`** (P1) — independent, 推荐与 #1 同 PR (共享 `archive_change()` 末尾 hook 触发点)
> 6. **`collect-l2-violation-count-on-archive`** (P2) — last: 依赖 #4 的 schema 演进策略 (自身需 schema bump, 等 #4 明确 schema 治理流程后实施)
>
> **重叠修正 (2026-08-05 design-done)**:
> - `fix-archive-iteration-sync` 与 `fix-archive-on-main-flow` 在 `archive_on_main.sh` 路径上重叠. 实施时 **#1 先** (helper + 3 个入口), **#2 后** (在该文件加 `--confirm-main` 必填 + 失败回滚 — 不重写 #1 的 sync 调用)
> - `fix-rddf-status-corrupt-message` 与 `rddf-iteration-strict-schema` 在 `status_cmd.py` 上重叠. 前者修 read-side 错误消息折叠, 后者加 write-side `lint` / `allowed-fields` 子命令. 两者都改 `status_cmd.py`, 建议 **同 PR 合并**避免 file conflict
> - `fix-archive-iteration-sync` 与 `fix-tasks-md-archive-residue` 在 `archive_change()` 末尾 hook 上重叠. 推荐 **同 PR 合并实施** (sidecar 生成 + tasks_done 派生都在同一 hook 点)
>
> **bump 合并声明 (2026-08-05 design-done)**: `fix-rddf-status-corrupt-message` (本次批准) 与 `rddf-iteration-strict-schema` (本次批准) **合并为单一 CLI 消息治理 PR** (`unify-status-cmd-iteration-messages`), 一次同时支持 read-side 缺失/损坏区分 + write-side 预检工具. **禁止拆为两次独立 PR**. Plan 阶段必须先实施 #1 (`fix-archive-iteration-sync`) 再启动本 PR.

> **supersedes** (2026-08-02 design-done): `add-rddf-session-status-cmd` (本次批准) **supersedes** 已批准 `add-session-progress-view` (P1, 2026-07-28) — 后者范围是前者的子集 (本提案更广: 表格 + BINDING_LINES + guide 推荐器整合)。Plan 阶段实施时跳过 `add-session-progress-view`, 仅实施 `add-rddf-session-status-cmd`。
>
> **bump 合并声明** (2026-08-02 design-done): `add-rddf-session-sub-phase-heartbeat` (本次批准) 与 `add-rddf-session-workflow-group` (本次批准) **合并为单一 schema v1→v2 bump PR** (`bump-sessions-schema-v2`), 一次同时支持 `sub_phase: str | null` + `workflow_group: str | null` 两个 optional 字段。**禁止拆为两次独立 bump**。Plan 阶段必须先实施 P0 (`fix-rddf-session-owner-stability`) 再启动本 PR。


























































































































































## 已实施
| [fix-phase2-worktree-fallback-runs-in-main-repo](improvements/fix-phase2-worktree-fallback-runs-in-main-repo.md) | P1 | 2026-11-30 | 已实施 |
| [fix-planner-handoff-awaiting-builder-prune](improvements/fix-planner-handoff-awaiting-builder-prune.md) | P2 | 2026-11-30 | 已实施 |
| [fix-verifier-discovery-stale-assertions](improvements/fix-verifier-discovery-stale-assertions.md) | P1 | 2026-11-30 | 已实施 |
| [fix-rdd-planner-skill-external-docs-ref](improvements/fix-rdd-planner-skill-external-docs-ref.md) | P2 | 2026-11-30 | 已实施 |
| [adr-index-auto-sync](improvements/adr-index-auto-sync.md) | P1 | 2026-09-10 | 已实施 |
| [changelog-usage-sync](improvements/changelog-usage-sync.md) | P1 | 2026-09-10 | 已实施 |
| [add-e2e-test-plan-phase5](improvements/add-e2e-test-plan-phase5.md) | P1 | 2026-09-08 | 已实施 |
| [add-e2e-test-plan-phase4](improvements/add-e2e-test-plan-phase4.md) | P1 | 2026-09-08 | 已实施 |
| [add-e2e-test-plan-phase3](improvements/add-e2e-test-plan-phase3.md) | P1 | 2026-09-08 | 已实施 |
| [add-e2e-test-plan-phase2](improvements/add-e2e-test-plan-phase2.md) | P1 | 2026-09-08 | 已实施 |
| [add-e2e-test-plan-phase1](improvements/add-e2e-test-plan-phase1.md) | P1 | 2026-09-08 | 已实施 |
| [add-rdd-quick-skill](improvements/add-rdd-quick-skill.md) | P1 | 2026-09-07 | 已实施 |
| [rfc-rddf-project-yaml-config-i10](improvements/rfc-rddf-project-yaml-config-i10.md) | P1 | 2026-09-02 | 已实施 |
| [complete-project-yaml-config-gaps](improvements/complete-project-yaml-config-gaps.md) | P1 | 2026-09-02 | 已实施 |
| [worktree-context-persistence](improvements/worktree-context-persistence.md) | P1 | 2026-09-01 | 已实施 |
| [reduce-rdd-workflow-tool-call-friction](improvements/reduce-rdd-workflow-tool-call-friction.md) | P1 | 2026-09-01 | 已实施 |
| [verifier-archive-gate-clarification](improvements/verifier-archive-gate-clarification.md) | P1 | 2026-08-28 | guide-arch |
| [submodule-aware-project-root](improvements/submodule-aware-project-root.md) | P0 | 2026-08-25 | 已实施 |
| [clean-stale-plan-handoff-on-ship-done](improvements/clean-stale-plan-handoff-on-ship-done.md) | P1 | 2026-08-25 | 已实施 |
| [clean-adr-0027-section-5-supersede](improvements/clean-adr-0027-section-5-supersede.md) | P2 | 2026-08-25 | 已实施 |
| [fix-review-debt-recorded-gate](improvements/fix-review-debt-recorded-gate.md) | P2 | 2026-08-25 | 已实施 |
| [fix-post-flow-classifier-ordering](improvements/fix-post-flow-classifier-ordering.md) | P2 | 2026-08-25 | 已实施 |
| [fix-adr-0027-issue-file-frontmatter](improvements/fix-adr-0027-issue-file-frontmatter.md) | P1 | 2026-08-24 | 已实施 |
| [fix-adr-0027-close-hook-dead-code](improvements/fix-adr-0027-close-hook-dead-code.md) | P1 | 2026-08-24 | 已实施 |
| [fix-adr-0027-cli-optin-gate](improvements/fix-adr-0027-cli-optin-gate.md) | P0 | 2026-08-24 | 已实施 |
| [add-cli-coverage-rdd-doctor-roadmap-rdd-hub](improvements/add-cli-coverage-rdd-doctor-roadmap-rdd-hub.md) | P1 | 2026-08-20 | 已实施 |
| [add-hierarchical-roadmap-structure](improvements/add-hierarchical-roadmap-structure.md) | P1 | 2026-08-20 | 已实施 |
> **状态订正 (2026-11-19)**: `fix-generator-scope-extraction` 的「完成时间 2026-08-15」指的是归档 change
> `2026-08-14-fix-generator-scope-extraction` 合流的时间，**不是**需求全部兑现的时间。核对结论：AC 1.3/1.4
> （空段 fallback、Capabilities/Impact 拆分）在 2026-08-14 确实兑现；**AC 1.1/1.2（`## 范围` 段的 numbered
> 列表与子项归并）直到 2026-11-19（commit `68623a4`）才真正兑现** —— 2026-08-14 的实现把 numbered 支持加到了
> `_extract_bullet_items`（技术约束段）而不是 spec/task 指名的 `_extract_scope_items`（范围段），而当次新增的
> 6 个用例也断言的是同一个错误函数 ⇒ 门一直绿、需求一直未满足；那批用例还在 2026-09-06 被删除。
> 已合并的 spec `generator-scope-extraction` 的 Requirement 1/2 从 2026-08-15 到 2026-11-19 一直是未满足状态。
> 逐条核对、根因与残留偏差见该 improvement 文件末尾的「实施状态核对（2026-11-19 补记）」段。
> 顺带记下一个系统性缺口：本仓没有「spec Requirement ⇒ 代码兑现」的交叉检查，这类假绿只能靠人记。

| 提案 | 优先级 | 完成时间 | 状态 |
|------|--------|----------|------|
| [lesson-mining-2026-12-31-每日会话教训候选-175-类-i19](improvements/lesson-mining-2026-12-31-每日会话教训候选-175-类-i19.md) | P1 | 2027-01-01 | 已实施 |
| [fix-archive-moves-commit-and-amend-guard](improvements/fix-archive-moves-commit-and-amend-guard.md) | P0 | 2027-01-01 | 已实施 |
| [lesson-mining-mine_lessons-的-self_correction-guard_selfhit-把-tool-输出当-assistant-自述-93-77-误报-i14](improvements/lesson-mining-mine_lessons-的-self_correction-guard_selfhit-把-tool-输出当-assistant-自述-93-77-误报-i14.md) | P1 | 2026-12-31 | 已实施 |
| [lesson-mining-session_export-py-since-按会话-time_created-过滤-漏跨天会话消息-2026-12-26-实测-31-i15](improvements/lesson-mining-session_export-py-since-按会话-time_created-过滤-漏跨天会话消息-2026-12-26-实测-31-i15.md) | P1 | 2026-12-31 | 已实施 |
| [close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16](improvements/close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16.md) | P1 | 2026-12-30 | 已实施 |
| [close-issue-label-consumption-contract](improvements/close-issue-label-consumption-contract.md) | P1 | 2026-12-29 | 已实施 |
| [make-adr-namespace-and-pointer-gate-configurable](improvements/make-adr-namespace-and-pointer-gate-configurable.md) | P1 | 2026-12-27 | 已实施 |
| [add-worktree-context-parity-check](improvements/add-worktree-context-parity-check.md) | P1 | 2026-12-27 | 已实施 |
| [add-commit-gate-cmake-ctest-candidate](improvements/add-commit-gate-cmake-ctest-candidate.md) | P1 | 2026-12-27 | 已实施 |
| [add-improvement-hardgate-legacy-baseline](improvements/add-improvement-hardgate-legacy-baseline.md) | P1 | 2026-12-27 | 已实施 |
| [fix-improvement-generator-input-completeness](improvements/fix-improvement-generator-input-completeness.md) | P1 | 2026-12-27 | 已实施 |
| [add-workflow-process-lesson-mining](improvements/add-workflow-process-lesson-mining.md) | P1 | 2026-12-27 | 已实施 |
| [fix-rddf-session-phase-lifecycle-consistency](improvements/fix-rddf-session-phase-lifecycle-consistency.md) | P1 | 2026-12-27 | 已实施 |
| [fix-session-lesson-mining-export-schema-drift](improvements/fix-session-lesson-mining-export-schema-drift.md) | P0 | 2026-12-27 | 已实施 |
| [fix-live-spec-arch-handoff-cross-tree-then](improvements/fix-live-spec-arch-handoff-cross-tree-then.md) | P2 | 2026-12-27 | 已实施 |
| [fix-live-spec-worktree-build-hint-then](improvements/fix-live-spec-worktree-build-hint-then.md) | P2 | 2026-12-27 | 已实施 |
| [fix-live-spec-deferral-registration-then](improvements/fix-live-spec-deferral-registration-then.md) | P2 | 2026-12-27 | 已实施 |
| [fix-proposal-why-length-warning](improvements/fix-proposal-why-length-warning.md) | P2 | 2026-12-26 | 已实施 |
| [fix-delta-carrier-semantic-parse](improvements/fix-delta-carrier-semantic-parse.md) | P1 | 2026-12-26 | 已实施 |
| [fix-deferral-census-project-scope](improvements/fix-deferral-census-project-scope.md) | P1 | 2026-12-26 | 已实施 |
| [fix-archive-warning-signal-truth](improvements/fix-archive-warning-signal-truth.md) | P1 | 2026-12-24 | 已实施 |
| [fix-planner-handoff-objective-drift](improvements/fix-planner-handoff-objective-drift.md) | P1 | 2026-12-24 | 已实施 |
| [fix-deferral-registration-noise](improvements/fix-deferral-registration-noise.md) | P1 | 2026-12-24 | 已实施 |
| [fix-v4-phase-status-handoff-read](improvements/fix-v4-phase-status-handoff-read.md) | P0 | 2026-12-24 | 已实施 |
| [fix-v4-recommender-ladder-routing](improvements/fix-v4-recommender-ladder-routing.md) | P0 | 2026-12-24 | 已实施 |
| [add-delegate-session-leak-visibility](improvements/add-delegate-session-leak-visibility.md) | P3 | 2026-12-23 | 已实施 |
| [fix-worktree-coverage-baseline-false-red](improvements/fix-worktree-coverage-baseline-false-red.md) | P2 | 2026-12-23 | 已实施 |
| [fix-coverage-file-env-export-lost](improvements/fix-coverage-file-env-export-lost.md) | P1 | 2026-12-23 | 已实施 |
| [ac-verdict-cache-schema-v3-drift](improvements/ac-verdict-cache-schema-v3-drift.md) | P2 | 2026-12-22 | 已实施 |
| [fix-hook-provider-verdict-completeness](improvements/fix-hook-provider-verdict-completeness.md) | P2 | 2026-12-22 | 已实施 |
| [fix-verifier-ac-source-adr-gap](improvements/fix-verifier-ac-source-adr-gap.md) | P1 | 2026-12-22 | 已实施 |
| [add-test-coverage-baseline-gate](improvements/add-test-coverage-baseline-gate.md) | P2 | 2026-12-22 | 已实施 |
| [share-review-debt-exemption-policy](improvements/share-review-debt-exemption-policy.md) | P1 | 2026-12-22 | 已实施 |
| [debt-record-path-corpus-collision](improvements/debt-record-path-corpus-collision.md) | P2 | 2026-12-22 | 已实施 |
| [wire-gate-mechanism-transitions](improvements/wire-gate-mechanism-transitions.md) | P1 | 2026-12-22 | 已实施 |
| [verdict-cache-ac-text-fingerprint](improvements/verdict-cache-ac-text-fingerprint.md) | P1 | 2026-12-22 | 已实施 |
| [p3-archive-status-writeback-gap](improvements/p3-archive-status-writeback-gap.md) | P2 | 2026-12-22 | 已实施 |
| [wire-review-debt-gate-phase25](improvements/wire-review-debt-gate-phase25.md) | P1 | 2026-12-21 | 已实施 |
| [fix-phase2-5-review-noninteractive](improvements/fix-phase2-5-review-noninteractive.md) | P3 | 2026-12-18 | 已实施 |
| [fix-iteration-tasks-snapshot-midflow](improvements/fix-iteration-tasks-snapshot-midflow.md) | P3 | 2026-12-18 | 已实施 |
| [fix-worktree-merge-untracked-p0p1-artifacts](improvements/fix-worktree-merge-untracked-p0p1-artifacts.md) | P2 | 2026-12-18 | 已实施 |
| [fix-archive-gate-role-switch-guidance](improvements/fix-archive-gate-role-switch-guidance.md) | P2 | 2026-12-18 | 已实施 |
| [fix-roadmap-reindex-fix-hint](improvements/fix-roadmap-reindex-fix-hint.md) | P2 | 2026-12-18 | 已实施 |
| [fix-openspec-tracked-config-from-package-root](improvements/fix-openspec-tracked-config-from-package-root.md) | P1 | 2026-12-17 | 已实施 |
| [fix-phase2-scripts-pkg-root-global-install](improvements/fix-phase2-scripts-pkg-root-global-install.md) | P1 | 2026-12-17 | 已实施 |
| [fix-proposal-generator-acceptance-criteria-alias](improvements/fix-proposal-generator-acceptance-criteria-alias.md) | P1 | 2026-12-17 | 已实施 |
| [add-arch-doc-boundary-convention](improvements/add-arch-doc-boundary-convention.md) | P2 | 2026-12-17 | 已实施 |
| [fix-cli-skill-script-path-installed-root](improvements/fix-cli-skill-script-path-installed-root.md) | P0 | 2026-12-16 | 已实施 |
| [fix-cli-dispatcher-env-project-root](improvements/fix-cli-dispatcher-env-project-root.md) | P0 | 2026-12-16 | 已实施 |
| [cleanup-rddf-session-residue](improvements/cleanup-rddf-session-residue.md) | P3 | 2026-12-15 | 已实施 |
| [sync-session-field-rename-propagation](improvements/sync-session-field-rename-propagation.md) | P2 | 2026-12-15 | 已实施 |
| [add-layout-user-check-handoff-dirs](improvements/add-layout-user-check-handoff-dirs.md) | P3 | 2026-12-15 | 已实施 |
| [fix-doctor-baseline-freshness-spoke-script](improvements/fix-doctor-baseline-freshness-spoke-script.md) | P3 | 2026-12-15 | 已实施 |
| [fix-theme-doc-p0-source-contract-drift](improvements/fix-theme-doc-p0-source-contract-drift.md) | P2 | 2026-12-15 | 已实施 |
| [fix-feature-view-active-fragment-no-change](improvements/fix-feature-view-active-fragment-no-change.md) | P2 | 2026-12-15 | 已实施 |
| [fix-doctor-review-debt-vendor-skip](improvements/fix-doctor-review-debt-vendor-skip.md) | P2 | 2026-12-15 | 已实施 |
| [add-ai-context-bootstrap-exclusion](improvements/add-ai-context-bootstrap-exclusion.md) | P2 | 2026-12-15 | 已实施 |
| [add-review-debt-vocabulary-config](improvements/add-review-debt-vocabulary-config.md) | P2 | 2026-12-15 | 已实施 |
| [fix-plan-tdd-archive-name-and-recency](improvements/fix-plan-tdd-archive-name-and-recency.md) | P2 | 2026-12-15 | 已实施 |
| [fix-layout-class-mismatch-missing-entry](improvements/fix-layout-class-mismatch-missing-entry.md) | P2 | 2026-12-15 | 已实施 |
| [fix-verifier-staged-context-anchor](improvements/fix-verifier-staged-context-anchor.md) | P2 | 2026-12-15 | 已实施 |
| [fix-arch-audit-adr-pattern-hardcoded](improvements/fix-arch-audit-adr-pattern-hardcoded.md) | P1 | 2026-12-15 | 已实施 |
| [fix-doctor-state-schema-root](improvements/fix-doctor-state-schema-root.md) | P1 | 2026-12-15 | 已实施 |
| [wire-builder-acfail-routing-to-planner-feedback](improvements/wire-builder-acfail-routing-to-planner-feedback.md) | P2 | 2026-12-15 | 已实施 |
| [add-planner-feedback-kind-checks](improvements/add-planner-feedback-kind-checks.md) | P2 | 2026-12-15 | 已实施 |
| [add-planner-feedback-lifecycle-drive](improvements/add-planner-feedback-lifecycle-drive.md) | P2 | 2026-12-15 | 已实施 |
| [add-planner-feedback-schema-and-doctor](improvements/add-planner-feedback-schema-and-doctor.md) | P2 | 2026-12-15 | 已实施 |
| [fix-rdd-quick-closeout-gaps](improvements/fix-rdd-quick-closeout-gaps.md) | P2 | 2026-12-09 | 已实施 |
| [fix-rdd-quick-ac-bridge](improvements/fix-rdd-quick-ac-bridge.md) | P1 | 2026-12-09 | 已实施 |
| [fix-arch-version-consumer-drift](improvements/fix-arch-version-consumer-drift.md) | P2 | 2026-12-09 | 已实施 |
| [align-arch-state-root-diagnostics](improvements/align-arch-state-root-diagnostics.md) | P1 | 2026-12-08 | 已实施 |
| [align-arch-state-root-in-worktree](improvements/align-arch-state-root-in-worktree.md) | P1 | 2026-12-08 | 已实施 |
| [fix-stage-entry-root-alignment](improvements/fix-stage-entry-root-alignment.md) | P2 | 2026-12-08 | 已实施 |
| [fix-worktree-state-write-target](improvements/fix-worktree-state-write-target.md) | P2 | 2026-12-07 | 已实施 |
| [fix-wallclock-perf-assertion-residue](improvements/fix-wallclock-perf-assertion-residue.md) | P2 | 2026-12-07 | 已实施 |
| [add-skill-onboarding](improvements/add-skill-onboarding.md) | P1 | 2026-12-07 | 已实施 |
| [own-planner-handoff-archive-prune](improvements/own-planner-handoff-archive-prune.md) | P2 | 2026-12-06 | 已实施 |
| [fix-archive-prune-log-escape](improvements/fix-archive-prune-log-escape.md) | P3 | 2026-12-06 | 已实施 |
| [add-worktree-mode-chain-e2e](improvements/add-worktree-mode-chain-e2e.md) | P1 | 2026-12-05 | 已实施 |
| [add-worktree-script-smoke-matrix](improvements/add-worktree-script-smoke-matrix.md) | P1 | 2026-12-05 | 已实施 |
| [fix-archive-sibling-commit-semantics](improvements/fix-archive-sibling-commit-semantics.md) | P2 | 2026-12-05 | 已实施 |
| [fix-p0-delta-carrier-form-classifier](improvements/fix-p0-delta-carrier-form-classifier.md) | P2 | 2026-12-04 | 已实施 |
| [fix-worktree-task-authority-readside](improvements/fix-worktree-task-authority-readside.md) | P1 | 2026-12-04 | 已实施 |
| [fix-archive-artifact-sync-false-conflict](improvements/fix-archive-artifact-sync-false-conflict.md) | P1 | 2026-12-04 | 已实施 |
| [split-missing-status-diagnostic](improvements/split-missing-status-diagnostic.md) | P2 | 2026-11-30 | 已实施 |
| [retire-guide-orchestrator](improvements/retire-guide-orchestrator.md) | P1 | 2026-11-19 | 已实施 |
| [fix-spec-residue-guard](improvements/fix-spec-residue-guard.md) | P2 | 2026-11-20 | 已实施 |
| [fix-schema-version-label-drift-in-theme-docs](improvements/fix-schema-version-label-drift-in-theme-docs.md) | P3 | 2026-12-01 | 已实施 |
| [fix-planner-feedback-theme-ref-key-compat](improvements/fix-planner-feedback-theme-ref-key-compat.md) | P2 | 2026-12-01 | 已实施 |
| [fix-planner-feedback-theme-ref-escape-hatch](improvements/fix-planner-feedback-theme-ref-escape-hatch.md) | P3 | 2026-12-02 | 已实施 |
| [fix-iteration-tasks-done-stale-after-archive](improvements/fix-iteration-tasks-done-stale-after-archive.md) | P3 | 2026-12-01 | 已实施 |
| [fix-improvement-frontmatter-field-pollution](improvements/fix-improvement-frontmatter-field-pollution.md) | P3 | 2026-12-01 | 已实施 |
| [fix-flaky-perf-assertion-blocks-commit-gate](improvements/fix-flaky-perf-assertion-blocks-commit-gate.md) | P2 | 2026-12-01 | 已实施 |
| [fix-commit-gate-existing-vacuous-declarations](improvements/fix-commit-gate-existing-vacuous-declarations.md) | P2 | 2026-12-01 | 已实施 |
| [fix-carry-artifacts-overwrites-worktree-edits](improvements/fix-carry-artifacts-overwrites-worktree-edits.md) | P2 | 2026-11-30 | 已实施 |
| [fix-adr-shape-debt-convergence](improvements/fix-adr-shape-debt-convergence.md) | P2 | 2026-11-24 | 已实施 |
| [feat-roadmap-discovery-completion](improvements/feat-roadmap-discovery-completion.md) | P1 | 2026-09-22 | 已实施 |
| [feat-guide-orchestrator-session-event-bus](improvements/feat-guide-orchestrator-session-event-bus.md) | P1 | 2026-09-23 | 已实施 |
| [consolidate-recommender-implementation](improvements/consolidate-recommender-implementation.md) | P2 | 2026-11-19 | 已实施 |
| [complete-guide-orchestrator-flow](improvements/complete-guide-orchestrator-flow.md) | P0 | 2026-09-24 | 已实施 |
| [cleanup-guide-star-residue](improvements/cleanup-guide-star-residue.md) | P3 | 2026-11-19 | 已实施 |
| [add-stage-guide-e2e-cross-process-coverage](improvements/add-stage-guide-e2e-cross-process-coverage.md) | P1 | 2026-09-23 | 已实施 |
| [add-roadmap-phases-and-md-integrity-category](improvements/add-roadmap-phases-and-md-integrity-category.md) | P1 | 2026-10-07 | 已实施 |
| [add-improvement-status-migration](improvements/add-improvement-status-migration.md) | P2 | 2026-11-30 | 已实施 |
| [add-guide-polling-loop-implementation](improvements/add-guide-polling-loop-implementation.md) | P0 | 2026-09-23 | 已实施 |
| [add-commit-gate-baseline-known-failures](improvements/add-commit-gate-baseline-known-failures.md) | P1 | 2026-11-27 | 已实施 |
| [add-commit-gate-baseline-doctor-carrier](improvements/add-commit-gate-baseline-doctor-carrier.md) | P1 | 2026-12-01 | 已实施 |
| [fix-doc-drift-residual](improvements/fix-doc-drift-residual.md) | P2 | 2026-11-24 | 已实施 |
| [adr-0060-shape-contract-implementation](improvements/adr-0060-shape-contract-implementation.md) | P2 | 2026-11-24 | 已实施 |
| [fix-spec-v3-naming-sync](improvements/fix-spec-v3-naming-sync.md) | P2 | 2026-11-24 | 已实施 |
| [add-skills-lib-api-doc](improvements/add-skills-lib-api-doc.md) | P2 | 2026-11-24 | 已实施 |
| [fix-agents-md-worktree-commit-flow](improvements/fix-agents-md-worktree-commit-flow.md) | P1 | 2026-11-24 | 已实施 |
| [fix-bats-per-file-timeout](improvements/fix-bats-per-file-timeout.md) | P2 | 2026-11-18 | 已实施 |
| [bypass-audit-mechanism](improvements/bypass-audit-mechanism.md) | P2 | 2026-09-11 | 已实施 |
| [fix-script-project-root-anchoring](improvements/fix-script-project-root-anchoring.md) | P2 | 2026-11-18 | 已实施 |
| [fix-lightweight-branch-and-archive](improvements/fix-lightweight-branch-and-archive.md) | P1 | 2026-11-18 | 已实施 |
| [fix-worktree-archive-branch-merge](improvements/fix-worktree-archive-branch-merge.md) | P1 | 2026-11-18 | 已实施 |
| [fix-adr-index-generator-dup](improvements/fix-adr-index-generator-dup.md) | P1 | 2026-11-17 | 已实施 |
| [fix-execution-mode-decision](improvements/fix-execution-mode-decision.md) | P1 | 2026-11-17 | 已实施 |
| [fix-iteration-tasks-total](improvements/fix-iteration-tasks-total.md) | P1 | 2026-11-17 | 已实施 |
| [fix-regression-baseline-integrity](improvements/fix-regression-baseline-integrity.md) | P1 | 2026-11-17 | 已实施 |
| [fix-verifier-gate-cache-root](improvements/fix-verifier-gate-cache-root.md) | P1 | 2026-11-17 | 已实施 |
| [fix-flow-drift-batch-1](improvements/fix-flow-drift-batch-1.md) | P2 | 2026-11-16 | 已实施 |
| [register-change-in-iteration](improvements/register-change-in-iteration.md) | P2 | 2026-11-16 | 已实施 |
| [fix-phase3-cleanup-wiring](improvements/fix-phase3-cleanup-wiring.md) | P1 | 2026-11-16 | 已实施 |
| [fix-worktree-archive-path](improvements/fix-worktree-archive-path.md) | P1 | 2026-11-16 | 已实施 |
| [fix-p3-verifier-gate](improvements/fix-p3-verifier-gate.md) | P1 | 2026-11-16 | 已实施 |
| [rddf-layout-manifest](improvements/rddf-layout-manifest.md) | P1 | 2026-11-16 | 已实施 |
| [fix-rdd-doctor-hardcoded-paths-and-skills-md-drift](improvements/fix-rdd-doctor-hardcoded-paths-and-skills-md-drift.md) | P1 | 2026-10-07 | 已实施 |
| [consolidate-resolve-project-root-helpers](improvements/consolidate-resolve-project-root-helpers.md) | P3 | 2026-09-28 | 已实施 |
| [fix-skill-layer-resolution-bash](improvements/fix-skill-layer-resolution-bash.md) | P3 | 2026-09-28 | 已实施 |
| [v2.1-fix-rdd-quick-archive-verifier-gaps](improvements/v2.1-fix-rdd-quick-archive-verifier-gaps.md) | P0 | 2026-09-28 | 已实施 |
| [add-skill-layer-resolve-project-root-helper](improvements/add-skill-layer-resolve-project-root-helper.md) | P2 | 2026-09-27 | 已实施 |
| [fix-skill-layer-project-root-anti-pattern](improvements/fix-skill-layer-project-root-anti-pattern.md) | P2 | 2026-09-26 | 已实施 |
| [fix-33-handlers-project-root-anti-pattern](improvements/fix-33-handlers-project-root-anti-pattern.md) | P2 | 2026-09-26 | 已实施 |
| [fix-33-handlers-project-root-anti-pattern](improvements/fix-33-handlers-project-root-anti-pattern.md) | P2 | 2026-09-26 | 已实施 |
| [fix-cmd-help-handling](improvements/fix-cmd-help-handling.md) | P1 | 2026-09-25 | 已实施 |
| [wave3-rddf-session-show-events](improvements/wave3-rddf-session-show-events.md) | P2 | 2026-09-24 | 已实施 |
| [wave3-phase-heartbeat-progressing](improvements/wave3-phase-heartbeat-progressing.md) | P2 | 2026-09-24 | 已实施 |
| [wave3-opencode-session-injection](improvements/wave3-opencode-session-injection.md) | P1 | 2026-09-24 | 已实施 |
| [fix-guide-close-owner-resolution](improvements/fix-guide-close-owner-resolution.md) | P1 | 2026-09-24 | 已实施 |
| [fix-events-log-blocking-lock](improvements/fix-events-log-blocking-lock.md) | P0 | 2026-09-23 | 已实施 |
| [add-objective-tracking](improvements/add-objective-tracking.md) | P1 | 2026-09-22 | 已实施 |
| [phase-1-general-20260829063800-2](improvements/phase-1-general-20260829063800-2.md) | P1 | 2026-09-22 | 已实施 |
| [add-feature-fragment-command](improvements/add-feature-fragment-command.md) | P1 | 2026-09-22 | 已实施 |
| [fix-skill-post-install-discoverability](improvements/fix-skill-post-install-discoverability.md) | P1 | 2026-09-22 | 已实施 |
| [add-plan-done-reflect-hook](improvements/add-plan-done-reflect-hook.md) | P1 | 2026-09-22 | 已实施 |
| [apply-adr-0051-skill-description-convention-bulk-rewrite](improvements/apply-adr-0051-skill-description-convention-bulk-rewrite.md) | P0 | 2026-09-22 | 已实施 |
| [add-env-bootstrap-skill](improvements/add-env-bootstrap-skill.md) | P1 | 2026-09-22 | 已实施 |
| [fix-remove-stale-filled-at-regression-test](improvements/fix-remove-stale-filled-at-regression-test.md) | P3 | 2026-09-10 | 已实施 |
| [fix-update-doctor-main-category-count](improvements/fix-update-doctor-main-category-count.md) | P2 | 2026-09-10 | 已实施 |
| [fix-rebuild-adr-index-for-0049-0050](improvements/fix-rebuild-adr-index-for-0049-0050.md) | P2 | 2026-09-10 | 已实施 |
| [fix-parametrize-planner-feedback-id-date](improvements/fix-parametrize-planner-feedback-id-date.md) | P2 | 2026-09-10 | 已实施 |
| [fix-doc-drift-followup-3](improvements/fix-doc-drift-followup-3.md) | P1 | 2026-09-09 | 已实施 |
| [fix-plan-intake-stale-pre-created-changes](improvements/fix-plan-intake-stale-pre-created-changes.md) | P1 | 2026-09-01 | 已实施 |
| [add-regression-gate-timeout-protection](improvements/add-regression-gate-timeout-protection.md) | P2 | 2026-09-01 | 已实施 |
| [add-session-metrics-collection](improvements/add-session-metrics-collection.md) | P2 | 2026-09-01 | 已实施 |
| [add-e2e-test-skip-on-missing-hub-auth](improvements/add-e2e-test-skip-on-missing-hub-auth.md) | P1 | 2026-09-01 | 已实施 |
| [fix-cli-all-subcommands-dynamic-sync](improvements/fix-cli-all-subcommands-dynamic-sync.md) | P1 | 2026-09-01 | 已实施 |
| [fix-design-done-gate-status-prefix-match](improvements/fix-design-done-gate-status-prefix-match.md) | P0 | 2026-09-01 | 已实施 |
| [fix-report-regression-sed-double-hash-strip](improvements/fix-report-regression-sed-double-hash-strip.md) | P0 | 2026-09-01 | 已实施 |
| [fix-specs-auto-generate-in-design-precreated](improvements/fix-specs-auto-generate-in-design-precreated.md) | P0 | 2026-09-01 | 已实施 |
| [phase-4-general-20260829063814](improvements/phase-4-general-20260829063814.md) | P1 | 2026-08-30 | 已实施 |
| [phase-3-general-20260829063801](improvements/phase-3-general-20260829063801.md) | P1 | 2026-08-30 | 已实施 |
| [phase-3-general-20260829063814](improvements/phase-3-general-20260829063814.md) | P1 | 2026-08-30 | 已实施 |
| [phase-2-general-20260829063801-2](improvements/phase-2-general-20260829063801-2.md) | P1 | 2026-08-30 | 已实施 |
| [phase-2-general-20260829063801](improvements/phase-2-general-20260829063801.md) | P1 | 2026-08-30 | 已实施 |
| [phase-2-general-20260829063814](improvements/phase-2-general-20260829063814.md) | P1 | 2026-08-30 | 已实施 |
| [phase-1-general-20260829063814](improvements/phase-1-general-20260829063814.md) | P1 | 2026-08-30 | 已实施 |
| [phase-1-general-20260829063800](improvements/phase-1-general-20260829063800.md) | P1 | 2026-08-30 | 已实施 |
| [improve-roadmap-feature-discovery](improvements/improve-roadmap-feature-discovery.md) | P1 | 2026-08-28 | 已实施 |
| [improve-from-roadmap-naming-flexibility](improvements/improve-from-roadmap-naming-flexibility.md) | P1 | 2026-08-28 | 已实施 |
| [add-proposal-source-tracking](improvements/add-proposal-source-tracking.md) | P1 | 2026-08-28 | 已实施 |
| [add-pre-commit-proposal-quality-check](improvements/add-pre-commit-proposal-quality-check.md) | P1 | 2026-08-28 | 已实施 |
| [add-brainstorm-hardgate-enforcement](improvements/add-brainstorm-hardgate-enforcement.md) | P1 | 2026-08-28 | 已实施 |
| [verifier-re-verify-archived-flag](improvements/verifier-re-verify-archived-flag.md) | P1 | 2026-08-28 | 已实施 |
| [design-approve-batch-tool](improvements/design-approve-batch-tool.md) | P1 | 2026-08-28 | 已实施 |
| [plan-batch-fill-tool](improvements/plan-batch-fill-tool.md) | P1 | 2026-08-28 | 已实施 |
| [auto-archive-iteration-and-commit](improvements/auto-archive-iteration-and-commit.md) | P1 | 2026-08-28 | 已实施 |
| [improve-commit-scope-discipline](improvements/improve-commit-scope-discipline.md) | P1 | 2026-08-28 | 已实施 |
| [improve-change-splitting-strategy](improvements/improve-change-splitting-strategy.md) | P1 | 2026-08-28 | 已实施 |
| [improve-execution-mode-per-change](improvements/improve-execution-mode-per-change.md) | P1 | 2026-08-28 | 已实施 |
| [fix-proposal-ac-section-mapping](improvements/fix-proposal-ac-section-mapping.md) | P1 | 2026-08-28 | 已实施 |
| [fix-disk-count-semantic-conflict](improvements/fix-disk-count-semantic-conflict.md) | P1 | 2026-08-28 | 已实施 |
| [fix-ship-plan-untracked-gate](improvements/fix-ship-plan-untracked-gate.md) | P1 | 2026-08-28 | 已实施 |
| [fix-design-preflight-roadmap-format](improvements/fix-design-preflight-roadmap-format.md) | P1 | 2026-08-28 | 已实施 |
| [fix-iteration-archive-sync](improvements/fix-iteration-archive-sync.md) | P1 | 2026-08-28 | 已实施 |
| [reconcile-iteration-after-archive](improvements/reconcile-iteration-after-archive.md) | P1 | 2026-08-28 | 已实施 |
| [rdd-doctor-docs-consistency](improvements/rdd-doctor-docs-consistency.md) | P1 | 2026-08-27 | 已实施 |
| [sync-agents-md-five-stage](improvements/sync-agents-md-five-stage.md) | P1 | 2026-08-27 | 已实施 |
| [sync-package-skills-to-disk](improvements/sync-package-skills-to-disk.md) | P1 | 2026-08-27 | 已实施 |
| [fix-discover-ship-changes-needs-planning-fallback](improvements/fix-discover-ship-changes-needs-planning-fallback.md) | P1 | 2026-08-21 | 已实施 |
| [move-populate-roadmap-into-guide-arch](improvements/move-populate-roadmap-into-guide-arch.md) | P2 | 2026-08-21 | 已实施 |
| [extend-populate-roadmap-with-code-verification](improvements/extend-populate-roadmap-with-code-verification.md) | P1 | 2026-08-21 | 已实施 |
| [add-auto-rfc-from-approve](improvements/add-auto-rfc-from-approve.md) | P0 | 2026-08-19 | 已实施 |
| [add-rfc-interview-flow](improvements/add-rfc-interview-flow.md) | P0 | 2026-08-19 | 已实施 |
| [add-rfc-draft-template](improvements/add-rfc-draft-template.md) | P0 | 2026-08-19 | 已实施 |
| [add-cross-repo-impact-detection](improvements/add-cross-repo-impact-detection.md) | P0 | 2026-08-19 | 已实施 |
| [fix-adr-0031-safety-gate-substantiation](improvements/fix-adr-0031-safety-gate-substantiation.md) | P0 | 2026-08-18 | 已实施 |
| [fix-orphan-hub-gates-wiring](improvements/fix-orphan-hub-gates-wiring.md) | P1 | 2026-08-18 | 已实施 |
| [fix-cli-routing-cross-repo-commands](improvements/fix-cli-routing-cross-repo-commands.md) | P1 | 2026-08-18 | 已实施 |
| [fix-schema-version-field](improvements/fix-schema-version-field.md) | P1 | 2026-08-18 | 已实施 |
| [enforce-tasks-completion-before-archive](improvements/enforce-tasks-completion-before-archive.md) | P2 | 2026-08-18 | 已实施 |
| [complete-add-cross-repo-deps-orchestration](improvements/complete-add-cross-repo-deps-orchestration.md) | P1 | 2026-08-18 | 已实施 |
| [complete-add-contract-lint-ci-gate](improvements/complete-add-contract-lint-ci-gate.md) | P1 | 2026-08-18 | 已实施 |
| [enforce-plan-tdd-5step-new](improvements/enforce-plan-tdd-5step-new.md) | P2 | 2026-08-16 | 已实施 |
| [backfill-proposal-approved-col4](improvements/backfill-proposal-approved-col4.md) | P2 | 2026-08-16 | 已实施 |
| [add-cross-repo-deps-orchestration](improvements/add-cross-repo-deps-orchestration.md) | P1 | 2026-08-16 | 已实施 |
| [add-strict-human-approval-for-cross-repo-changes](improvements/add-strict-human-approval-for-cross-repo-changes.md) | P1 | 2026-08-16 | 已实施 |
| [add-spoke-system-prompt-injection](improvements/add-spoke-system-prompt-injection.md) | P1 | 2026-08-16 | 已实施 |
| [add-mcp-cross-repo-protocol](improvements/add-mcp-cross-repo-protocol.md) | P1 | 2026-08-16 | 已实施 |
| [add-rdd-hub-cross-repo-federation](improvements/add-rdd-hub-cross-repo-federation.md) | P1 | 2026-08-16 | 已实施 |
| [add-rdd-hub-bootstrap](improvements/add-rdd-hub-bootstrap.md) | P0 | 2026-08-16 | 已实施 |
| [issue-driven-proposal-creation](improvements/issue-driven-proposal-creation.md) | P1 | 2026-08-15 | 已实施 |
| [add-phase-role-model](improvements/add-phase-role-model.md) | P1 | 2026-08-14 | 已实施 |
| [preserve-orchestrator-command-stdout](improvements/preserve-orchestrator-command-stdout.md) | P1 | 2026-08-14 | 已实施 |
| [harden-plan-intake-bootstrap-and-design-gate-tests](improvements/harden-plan-intake-bootstrap-and-design-gate-tests.md) | P1 | 2026-08-13 | 已实施 |
| [validate-feature-name](improvements/validate-feature-name.md) | P1 | 2026-08-12 | 已实施 |
| [fix-feature-decision-design-phase](improvements/fix-feature-decision-design-phase.md) | P1 | 2026-08-10 | 已实施 |
| [fix-proposal-approved-missing-after-archive](improvements/fix-proposal-approved-missing-after-archive.md) | P1 | 2026-08-09 | 已实施 |
| [add-rdd-doctor-skill](improvements/add-rdd-doctor-skill.md) | P1 | 2026-08-09 | 已实施 |
| [archive-cleanup-plan-files-extension](improvements/archive-cleanup-plan-files-extension.md) | P2 | 2026-08-08 | 已实施 |
| [fix-design-proposal-review-approved-parsing](improvements/fix-design-proposal-review-approved-parsing.md) | P0 | 2026-08-07 | 已实施 |
| [post-archive-cleanup-hook](improvements/post-archive-cleanup-hook.md) | P0 | 2026-08-06 | 已实施 |
| [fix-rddf-init-broken-layout](improvements/fix-rddf-init-broken-layout.md) | P1 | 2026-08-06 | 已实施 |
| [collect-l2-violation-count-on-archive](improvements/collect-l2-violation-count-on-archive.md) | P2 | 2026-08-06 | 已实施 |
| [fix-tasks-md-archive-residue](improvements/fix-tasks-md-archive-residue.md) | P1 | 2026-08-06 | 已实施 |
| [rddf-iteration-strict-schema](improvements/rddf-iteration-strict-schema.md) | P1 | 2026-08-06 | 已实施 |
| [fix-rddf-status-corrupt-message](improvements/fix-rddf-status-corrupt-message.md) | P1 | 2026-08-06 | 已实施 |
| [add-archive-post-commit-hook-and-force-flag](improvements/add-archive-post-commit-hook-and-force-flag.md) | P0 | 2026-08-06 | 已实施 |
| [fix-archive-on-main-flow](improvements/fix-archive-on-main-flow.md) | P0 | 2026-08-06 | 已实施 |
| [fix-archive-iteration-sync](improvements/fix-archive-iteration-sync.md) | P0 | 2026-08-06 | 已实施 |
| [guide-ship-default-serial-execution](improvements/guide-ship-default-serial-execution.md) | P1 | 2026-08-05 | 已实施 |
| [plan-quality-and-validation](improvements/plan-quality-and-validation.md) | P0 | 2026-08-05 | 已实施 |
| [developer-experience-observability](improvements/developer-experience-observability.md) | P2 | 2026-08-05 | 已实施 |
| [subagent-orchestrator-execution-strategy](improvements/subagent-orchestrator-execution-strategy.md) | P0 | 2026-08-05 | 已实施 |
| [worktree-archive-workflow](improvements/worktree-archive-workflow.md) | P0 | 2026-08-05 | 已实施 |
| [plan-execute-commit-policy-consistency](improvements/plan-execute-commit-policy-consistency.md) | P1 | 2026-08-04 | 已实施 |
| [python-failures-baseline](improvements/python-failures-baseline.md) | P3 | 2026-08-04 | 已实施 |
| [test-isolation-from-repo-state](improvements/test-isolation-from-repo-state.md) | P2 | 2026-08-04 | 已实施 |
| [execute-gate-unified-regression](improvements/execute-gate-unified-regression.md) | P2 | 2026-08-04 | 已实施 |
| [archive-history-keep-semantics](improvements/archive-history-keep-semantics.md) | P2 | 2026-08-04 | 已实施 |
| [extract-rdd-env-check-from-guide-arch](improvements/extract-rdd-env-check-from-guide-arch.md) | P1 | 2026-08-03 | 已实施 |
| [adr-create-interactive-drafting](improvements/adr-create-interactive-drafting.md) | P1 | 2026-08-03 | 已实施 |
| [add-rddf-session-workflow-group](improvements/add-rddf-session-workflow-group.md) | P2 | 2026-08-03 | 已实施 |
| [add-rddf-session-sub-phase-heartbeat](improvements/add-rddf-session-sub-phase-heartbeat.md) | P1 | 2026-08-03 | 已实施 |
| [add-rddf-session-status-cmd](improvements/add-rddf-session-status-cmd.md) | P2 | 2026-08-03 | 已实施 |
| [add-rddf-session-auto-archive-on-entry](improvements/add-rddf-session-auto-archive-on-entry.md) | P1 | 2026-08-03 | 已实施 |
| [refine-plan-openspec-integration](improvements/refine-plan-openspec-integration.md) | P1 | 2026-08-02 | 已实施 |
| [move-proposal-creation-to-design](improvements/move-proposal-creation-to-design.md) | P1 | 2026-08-02 | 已实施 |
| [fix-wt-scanner-strip-bug-and-untracked-coverage](improvements/fix-wt-scanner-strip-bug-and-untracked-coverage.md) | P1 | 2026-08-01 | 已实施 |
| [improve-ship-done-cleanup-orphan-sessions](improvements/improve-ship-done-cleanup-orphan-sessions.md) | P2 | 2026-08-01 | 已实施 |
| [fix-scanner-fallback-and-orphan-archival](improvements/fix-scanner-fallback-and-orphan-archival.md) | P1 | 2026-08-01 | 已实施 |
| [check-project-setup](improvements/check-project-setup.md) | P1 | 2026-08-01 | 已实施 |
| [fix-mark-approved-completed-date-drift](improvements/fix-mark-approved-completed-date-drift.md) | P2 | 2026-08-01 | 已实施 |
| [fix-ship-plan-skill-use-fallback](improvements/fix-ship-plan-skill-use-fallback.md) | P1 | 2026-08-01 | 已实施 |
| [fix-deps-render-report-multi-candidate](improvements/fix-deps-render-report-multi-candidate.md) | P1 | 2026-08-01 | 已实施 |
| [fix-update-proposal-status-data-loss](improvements/fix-update-proposal-status-data-loss.md) | P0 | 2026-08-01 | 已实施 |

| 提案 | 优先级 | 完成时间 | 状态 |
|------|--------|---------- |------|
| [harden-archive-iteration-sync](improvements/harden-archive-iteration-sync.md) | P1 | 2026-08-17 | 已实施 |
| [add-contract-lint-ci-gate](improvements/add-contract-lint-ci-gate.md) | P1 | 2026-08-16 | 已实施 |
| [add-cross-repo-state-schemas](improvements/add-cross-repo-state-schemas.md) | P1 | 2026-08-16 | 已实施 |
| [fix-generator-scope-extraction](improvements/fix-generator-scope-extraction.md) | P1 | 2026-08-15 | 已实施（范围段 2026-11-19 补齐） |
| [complete-third-party-replay-and-upstream-reporting](improvements/complete-third-party-replay-and-upstream-reporting.md) | P0 | 2026-08-13 | 已实施 |
| [sync-changelog-unreleased](improvements/sync-changelog-unreleased.md) | P1 | 2026-08-13 | 已实施 |
| [add-roadmap-proposal-guidance](improvements/add-roadmap-proposal-guidance.md) | P1 | 2026-08-13 | 已实施 |
| [migrate-improvements-to-rddf-namespace](improvements/migrate-improvements-to-rddf-namespace.md) | P0 | 2026-08-12 | 已实施 |
| [add-proposal-how-leakage-warning](improvements/add-proposal-how-leakage-warning.md) | P1 | 2026-08-12 | 已实施 |
| [wire-design-content-review-gate](improvements/wire-design-content-review-gate.md) | P1 | 2026-08-12 | 已实施 |
| [wire-plan-done-quality-gates](improvements/wire-plan-done-quality-gates.md) | P0 | 2026-08-12 | 已实施 |
| [fix-ship-archive-resolve-lib-path](improvements/fix-ship-archive-resolve-lib-path.md) | P1 | 2026-08-07 | 已实施 |
| [fix-bootstrap-fallback-paths](improvements/fix-bootstrap-fallback-paths.md) | P1 | 2026-08-07 | 已实施 |
| [add-env-cache-arch-discovery](improvements/add-env-cache-arch-discovery.md) | P2 | 2026-08-07 | 已实施 |
| [add-known-failures-baseline](improvements/add-known-failures-baseline.md) | P3 | 2026-08-04 | 已实施 |
| [add-skill-registration-checklist](improvements/add-skill-registration-checklist.md) | P2 | 2026-08-04 | 已实施 |
| [fix-execute-change-name-persistence](improvements/fix-execute-change-name-persistence.md) | P1 | 2026-08-04 | 已实施 |
| [fix-rddf-session-owner-stability](improvements/fix-rddf-session-owner-stability.md) | P0 | 2026-08-03 | 已实施 |
| [fix-add-improve-initial-prompt-ux](improvements/fix-add-improve-initial-prompt-ux.md) | P1 | 2026-07-31 | 已实施 |
| [fix-plan-deps-candidates-import-guard](improvements/fix-plan-deps-candidates-import-guard.md) | P0 | 2026-07-31 | 已实施 |
| [fix-rddf-session-lifecycle-binding](improvements/fix-rddf-session-lifecycle-binding.md) | P1 | 2026-07-31 | 已实施 |
| [fix-test-infrastructure-and-skill-registration](improvements/fix-test-infrastructure-and-skill-registration.md) | P2 | 2026-07-31 | 已实施 |
| [deps-driven-execution-mode](improvements/deps-driven-execution-mode.md) | P2 | 2026-07-30 | 已实施 |
| [guide-ship-quick-finish](improvements/guide-ship-quick-finish.md) | P2 | 2026-07-29 | 已实施 |
| [fix-plan-done-gate-zero-stale-count](improvements/fix-plan-done-gate-zero-stale-count.md) | P2 | 2026-07-29 | 已实施 |
| [fix-guide-ship-archive-bats](improvements/fix-guide-ship-archive-bats.md) | P2 | 2026-07-29 | 已实施 |
| [fix-doc-truth-sync](improvements/fix-doc-truth-sync.md) | P2 | 2026-07-29 | 已实施 |
| [archive-cleanup-plan-files](improvements/archive-cleanup-plan-files.md) | P2 | 2026-07-29 | 已实施 |
| [add-proposal-defer-support](improvements/add-proposal-defer-support.md) | P2 | 2026-07-29 | 已实施 |
| [prompt-worktree-cleanup-before-stage](improvements/prompt-worktree-cleanup-before-stage.md) | P3 | 2026-07-29 | 已实施 |
| [detect-suggestions-approved-inconsistency](improvements/detect-suggestions-approved-inconsistency.md) | P3 | 2026-07-29 | 已实施 |
| [filter-guide-ship-when-no-changes](improvements/filter-guide-ship-when-no-changes.md) | P2 | 2026-07-29 | 已实施 |
| [fix-scan-state-integer-comparison](improvements/fix-scan-state-integer-comparison.md) | P2 | 2026-07-29 | 已实施 |
| [pre-checkout-warning](improvements/pre-checkout-warning.md) | P2 | 2026-07-29 | 已实施 |
| [archive-cleanup-plan-handoff](improvements/archive-cleanup-plan-handoff.md) | P1 | 2026-07-29 | 已实施 |
| [add-proposal-deps-and-features](improvements/add-proposal-deps-and-features.md) | P1 | 2026-07-29 | 已实施 |
| [add-change-content-review](improvements/add-change-content-review.md) | P1 | 2026-07-29 | 已实施 |
| [guide-plan-fallback-direct-create](improvements/guide-plan-fallback-direct-create.md) | P1 | 2026-07-29 | 已实施 |
| [fix-arch-handoff-stale-detection](improvements/fix-arch-handoff-stale-detection.md) | P1 | 2026-07-29 | 已实施 |
| [adr-creation-architecture-gate](improvements/adr-creation-architecture-gate.md) | P1 | 2026-07-29 | 已实施 |
| [sync-approved-to-suggestions](improvements/sync-approved-to-suggestions.md) | P1 | 2026-07-29 | 已实施 |
| [fix-skill-tool-cache](improvements/fix-skill-tool-cache.md) | P1 | 2026-07-29 | 已实施 |
| [archive-gate-incomplete-tasks](improvements/archive-gate-incomplete-tasks.md) | P1 | 2026-07-29 | 已实施 |
| [ship-incomplete-archive-change-fallback](improvements/ship-incomplete-archive-change-fallback.md) | P1 | 2026-07-29 | 已实施 |
| [ship-delete-branch-safety](improvements/ship-delete-branch-safety.md) | P1 | 2026-07-29 | 已实施 |
| [fix-rddf-session-owner-cross-call](improvements/fix-rddf-session-owner-cross-call.md) | P1 | 2026-07-29 | 已实施 |
| [RDDF-0001-fix-rddf-session-import-path](improvements/RDDF-0001-fix-rddf-session-import-path.md) | P1 | 2026-07-29 | 已实施 |
| [add-config-validation](improvements/add-config-validation.md) | P0 | 2026-07-28 | 已实施 |
| [add-file-size-quality-gate](improvements/add-file-size-quality-gate.md) | P2 | 2026-07-28 | 已实施 |
| [add-full-regression-gate](improvements/add-full-regression-gate.md) | P0 | 2026-07-28 | 已实施 |
| [add-heartbeat-config](improvements/add-heartbeat-config.md) | P1 | 2026-07-28 | 已实施 |
| [add-openspec-gate](improvements/add-openspec-gate.md) | P0 | 2026-07-28 | 已实施 |
| [add-parent-feature-param](improvements/add-parent-feature-param.md) | P0 | 2026-07-28 | 已实施 |
| [add-plugin-loader-tests](improvements/add-plugin-loader-tests.md) | P2 | 2026-07-28 | 已实施 |
| [add-progressive-linting](improvements/add-progressive-linting.md) | P2 | 2026-07-28 | 已实施 |
| [add-propose-content-review](improvements/add-propose-content-review.md) | P1 | 2026-07-28 | 已实施 |
| [add-rddf-concurrency-tests](improvements/add-rddf-concurrency-tests.md) | P1 | 2026-07-28 | 已实施 |
| [add-session-progress-view](improvements/add-session-progress-view.md) | P1 | 2026-07-28 | 已实施 |
| [add-workflow-reflect-engine](improvements/add-workflow-reflect-engine.md) | P1 | 2026-07-28 | 已实施 |
| [add-workflow-synthesizer](improvements/add-workflow-synthesizer.md) | P0 | 2026-07-28 | 已实施 |
| [agent-completion-contract](improvements/agent-completion-contract.md) | P1 | 2026-07-28 | 已实施 |
| [archive-cleanup-working-tree](improvements/archive-cleanup-working-tree.md) | P1 | 2026-07-28 | 已实施 |
| [archive-iteration-sync](improvements/archive-iteration-sync.md) | P0 | 2026-07-28 | 已实施 |
| [archive-update-proposal-status](improvements/archive-update-proposal-status.md) | P1 | 2026-07-28 | 已实施 |
| [audit-attach-detach-calls](improvements/audit-attach-detach-calls.md) | P0 | 2026-07-28 | 已实施 |
| [auto-skip-archived-proposals](improvements/auto-skip-archived-proposals.md) | P0 | 2026-07-28 | 已实施 |
| [auto-sync-adr-index](improvements/auto-sync-adr-index.md) | P2 | 2026-07-28 | 已实施 |
| [auto-wave-scheduler](improvements/auto-wave-scheduler.md) | P0 | 2026-07-28 | 已实施 |
| [enforce-hook-symmetry](improvements/enforce-hook-symmetry.md) | P2 | 2026-07-28 | 已实施 |
| [fix-append-approved-output](improvements/fix-append-approved-output.md) | P2 | 2026-07-28 | 已实施 |
| [fix-arch-env-check-adr-count-bug](improvements/fix-arch-env-check-adr-count-bug.md) | P2 | 2026-07-28 | 已实施 |
| [fix-attach-detach-symmetry](improvements/fix-attach-detach-symmetry.md) | P1 | 2026-07-28 | 已实施 |
| [fix-deps-render-empty-candidates](improvements/fix-deps-render-empty-candidates.md) | P2 | 2026-07-28 | 已实施 |
| [fix-lsp-dash-bridge](improvements/fix-lsp-dash-bridge.md) | P0 | 2026-07-28 | 已实施 |
| [fix-mark-approved-completed](improvements/fix-mark-approved-completed.md) | P1 | 2026-07-28 | 已实施 |
| [fix-rddf-schema-validation](improvements/fix-rddf-schema-validation.md) | P0 | 2026-07-28 | 已实施 |
| [fix-scan-state-binding](improvements/fix-scan-state-binding.md) | P0 | 2026-07-28 | 已实施 |
| [fix-ship-lightweight-wt-path-pollution](improvements/fix-ship-lightweight-wt-path-pollution.md) | P2 | 2026-07-28 | 已实施 |
| [fix-silent-exception](improvements/fix-silent-exception.md) | P0 | 2026-07-28 | 已实施 |
| [fix-stale-suggestions-warning](improvements/fix-stale-suggestions-warning.md) | P2 | 2026-07-28 | 已实施 |
| [guide-cross-validate](improvements/guide-cross-validate.md) | P1 | 2026-07-28 | 已实施 |
| [guide-plan-noninteractive](improvements/guide-plan-noninteractive.md) | P0 | 2026-07-28 | 已实施 |
| [improve-openspec-test-change-support](improvements/improve-openspec-test-change-support.md) | P0 | 2026-07-28 | 已实施 |
| [parallel-oracle-review](improvements/parallel-oracle-review.md) | P1 | 2026-07-28 | 已实施 |
| [parallel-wave-execution](improvements/parallel-wave-execution.md) | P1 | 2026-07-28 | 已实施 |
| [preship-dirty-check](improvements/preship-dirty-check.md) | P2 | 2026-07-28 | 已实施 |
| [proposal-approval-pipeline](improvements/proposal-approval-pipeline.md) | P0 | 2026-07-28 | 已实施 |
| [propose-quality-autohook](improvements/propose-quality-autohook.md) | P0 | 2026-07-28 | 已实施 |
| [rddf-sessions-gc](improvements/rddf-sessions-gc.md) | P2 | 2026-07-28 | 已实施 |
| [relocate-loop-engine](improvements/relocate-loop-engine.md) | P2 | 2026-07-28 | 已实施 |
| [remove-ci-redundant-bats](improvements/remove-ci-redundant-bats.md) | P1 | 2026-07-28 | 已实施 |
| [skill-name-auto-resolve](improvements/skill-name-auto-resolve.md) | P2 | 2026-07-28 | 已实施 |
| [split-iteration-module](improvements/split-iteration-module.md) | P1 | 2026-07-28 | 已实施 |
| [split-rddf-god-class](improvements/split-rddf-god-class.md) | P2 | 2026-07-28 | 已实施 |
| [task-parallel-throttle](improvements/task-parallel-throttle.md) | P1 | 2026-07-28 | 已实施 |
| [unify-session-kind-naming](improvements/unify-session-kind-naming.md) | P0 | 2026-07-28 | 已实施 |
| [unify-test-entry-points](improvements/unify-test-entry-points.md) | P1 | 2026-07-28 | 已实施 |
| [update-adr-index](improvements/update-adr-index.md) | P2 | 2026-07-28 | 已实施 |
| [update-agents-module-map](improvements/update-agents-module-map.md) | P1 | 2026-07-28 | 已实施 |
| [update-guide-plan-format](improvements/update-guide-plan-format.md) | P1 | 2026-07-28 | 已实施 |
| [fix-scan-state-bats](improvements/fix-scan-state-bats.md) | P2 | 2026-07-23 | 已实施 |
| [complete-third-party-replay-and-upstream-reporting](improvements/complete-third-party-replay-and-upstream-reporting.md) | P0 | 2026-08-13 | 已实施 |
| [reduce-archive-commit-noise](improvements/reduce-archive-commit-noise.md) | P2 | 2026-09-01 | guide-arch |
| [fix-v4-rdd-planner-scope-over-assignment](improvements/fix-v4-rdd-planner-scope-over-assignment.md) | P1 | 2026-09-09 | 已实施 |
| [adr-0048-v4-stage-merge-revision](improvements/adr-0048-v4-stage-merge-revision.md) | P0 | 2026-09-09 | 已实施 |
| [rdd-builder-phase0-llm-integration](improvements/rdd-builder-phase0-llm-integration.md) | P2 | 2026-09-10 | 已实施 |
| [rdd-builder-auto-pick-mode](improvements/rdd-builder-auto-pick-mode.md) | P1 | 2026-09-10 | 已实施 |
| [add-scope-bootstrap-agent](improvements/add-scope-bootstrap-agent.md) | P2 | 2026-11-05 | 已批准（planner 2026-11-05；范围已收窄为 Soft 组 C+D） |
| [fix-proposal-generator-output-fidelity](improvements/fix-proposal-generator-output-fidelity.md) | P0 | 2026-11-27 | 已批准（planner 2026-11-27；U1+U2 合并立项；14→15 条 AC 含 TDD 三段；4 项载体/落点裁决留 design.md） |
| [fix-verifier-discovery-disk-derive](improvements/fix-verifier-discovery-disk-derive.md) | P1 | 2026-11-27 | 已批准（planner 2026-11-27；U3 独立立项 —— 与 U4 代码面不相交，不合并；7 条 AC 含 TDD 三段；写回侧落点留 design.md 裁决） |
| [fix-rddf-status-terminal-markers](improvements/fix-rddf-status-terminal-markers.md) | P1 | 2026-11-27 | 已批准（planner 2026-11-27；U4 独立立项；7 条 AC 含 TDD 三段；stale 告警落点已钉 = snap.errors） |
| [fix-status-issue-list-truncation](improvements/fix-status-issue-list-truncation.md) | P1 | 2026-11-27 | 已批准（planner 2026-11-27；W3=U10 独立立项 —— U4 上线后第一次真实使用即暴露的截断缺陷；7 条 AC 含 TDD 三段；新 capability `status-issue-visibility`） |
| [fix-builder-handoff-p2-lifecycle-truth](improvements/fix-builder-handoff-p2-lifecycle-truth.md) | P1 | 2026-11-27 | 已批准（planner 2026-11-27；W4=U5 独立立项 —— 消费方裁决 = **P2.5 review（合并决策点）**；写侧不再写假值；新 capability `builder-lifecycle-truth`） |
| [add-deferral-registration-guard](improvements/add-deferral-registration-guard.md) | P1 | 2026-11-27 | 已批准（planner 2026-11-27；W4=U6 独立立项 —— 约定先行（可 grep 锚点）+ doctor category `deferral-registration`；新 capability `deferral-registration`） |
| [improve-worktree-build-hint](improvements/improve-worktree-build-hint.md) | P2 | 2026-11-27 | 已批准（planner 2026-11-27；W5=U9 独立立项 —— worktree 无 build 目录时一行可机判提示；新 capability `worktree-build-hint`） |
| [add-commit-gate-declaration-bootstrap](improvements/add-commit-gate-declaration-bootstrap.md) | P0 | 2026-11-27 | 已批准（planner 2026-11-27；W6=U7a —— **拆两仓两 change**：本 change 只做 rdd-workflow 半边（生成入口 + doctor 三面检测）；「未声明留痕」移出为 U7b（治理仓 architect 轨）；新 capability `commit-gate-declaration-bootstrap`） |
| [fix-commit-gate-generator-fake-green](improvements/fix-commit-gate-generator-fake-green.md) | P1 | 2026-11-28 | 已批准（planner 2026-11-28；U7a 的缺陷补正 —— 生成器把「入口存在」当「验证会执行」⇒ 恒绿声明；改为**减法**：脚本类入口（`test.sh` / `package.json::scripts.test` / `Makefile::test:`）不再自动推导 + 工具链类（pytest/go/cargo）加测试件前置 + 显式来源只认既有合法声明 + 拒绝契约 rc=3；**改既有 capability `commit-gate-declaration-bootstrap`（MODIFIED，须替代其「写 ./test.sh」Scenario）**；metis 1 轮 P0 6 / P1 4 全采纳） |
| [fix-worktree-mode-integrity](improvements/fix-worktree-mode-integrity.md) | P1 | 2026-11-29 | 已批准（planner 2026-11-29；合并稿 —— 面 A 提交门恒红 / 面 B 归档陈旧 artifacts / 面 C gate root 不一致；**执行拆两个 change**：A 先落（SSOT + 6 条判据，hotfix）／B 后落（权威副本 ADR + 同步 + 跨副本场景守卫 + 备份）；metis 1 轮 P0 4 / P1 3 全采纳；改既有 `commit-gate-declaration-bootstrap` 之外的既有契约 —— 面 A 动的是 `_resolve_project_root_contract.yaml` + ADR-0033 行为矩阵） |
| [fix-worktree-root-resolver-contract](improvements/fix-worktree-root-resolver-contract.md) | P1 | 2026-11-29 | 已批准（planner 2026-11-29 · r3）—— 面 A 段 1（**无 delta**，P0 需 `skip_specs: true`）：SSOT 按上下文改写 + **两份 `orchestrator_entry.sh` 副本对齐并加逐字节一致断言** + 三处用例改造（python ×2 + bats 期望值来源与 `/tmp`）+ worktree 守卫 + 跨仓行为快照 AC6；段 2（两份 capability 的 MODIFIED delta）另开 change，前置 = `fix-spec-delta-modified-body-duplication` |
| [fix-worktree-archive-artifact-integrity](improvements/fix-worktree-archive-artifact-integrity.md) | P1 | 2026-11-29 | 已批准（2026-11-29 · 用户指令「对 B/C 立项」· 拆自父稿面 B + 面 C）—— 面 B：P2 carry 单向 ⇒ 归档读陈旧 artifacts（权威副本 = worktree；基线 = P2 记录的 per-file sha256；四格真值表冲突 fail-closed 指名）；面 C：`archive.sh` 的 tasks_root 在 tracked=false/true 两分支不一致 ⇒ worktree 内勾完 tasks 仍被拒。含跨副本场景交集守卫 + 归档前备份 + gate root 统一 |
| [fix-spec-delta-modified-body-duplication](improvements/fix-spec-delta-modified-body-duplication.md) | P1 | 2026-11-29 | 已批准（2026-11-29 · 用户指令「启动下一个 change」）—— `_compose_modified` 把**旧 requirement 正文与作者正文拼接**（`_split_scenarios` 的 `header` 含旧正文）⇒ MODIFIED delta 产出「旧正文 + 新正文」⇒ 归档后 requirement 自相矛盾而 `openspec validate` 仍绿。回归证据：归档产物（只含作者正文）与当前生成器（同输入产出两段）对比。修法 = header 只取 requirement 标题行 + 补「旧正文不得残留」断言；语料只用**已归档** improvement（避免双向依赖） |
| [fix-canonical-root-contract-spec](improvements/fix-canonical-root-contract-spec.md) | P1 | 2026-11-29 | 已批准（2026-11-29 · 用户指令「选择1」· 段 2 之一）—— capability = `consolidate-resolve-project-root-helpers`（4 处旧表述）。只改 spec（代码已由 `fix-worktree-root-resolver-contract` 对齐）；AC = token 级 allowlist（常驻漂移守卫）+ 场景守恒有序列表 + 归档前 fail-fast（`validate_delta_targets.py` exit 0）+ very-long 冻结清单 -1 + 归档后收口 commit |
| [fix-canonical-root-wrapper-spec](improvements/fix-canonical-root-wrapper-spec.md) | P1 | 2026-11-29 | 已批准（2026-11-29 · 用户指令「选择1」· 段 2 之二）—— capability = `add-skill-layer-resolve-project-root-helper`（2 处旧表述）。与上一稿同一判据、各自独立 change（失败隔离 + 各自的 very-long -1） |
| [align-rddf-session-delegate-identity](improvements/align-rddf-session-delegate-identity.md) | P1 | 2026-12-03 | 部分实施（change-1 已归档 60752bd6；change-2 待立项）｜原批准说明：已批准（2026-12-02 · ADR-0064 双审通过：oracle 第 1 轮 BLOCK → 修订 → critic 第 1 轮 REJECT → 修订 → 复审 APPROVE_WITH_CONDITIONS，0 BLOCKER · 用户指令「architect→planner→builder」三段推进）—— capability = `align-session-identity-layering`（会话四层分离：执行身份归治理仓 `pair.json` 只读消费、工作流状态归项目侧 `sessions.json`、并发让位收敛为会话级、schema 字段正名 + 读时归一化、四类会话术语契约）。**拆 2 个 change**：change-1 `align-rddf-session-delegate-identity`（执行身份对齐，共享同一数据面 ⇒ 原子落地）+ change-2 `rename-rdd-session-bootstrap-to-boot-brief`（改名 + 术语，零代码耦合、可独立回滚）⇒ `recommended_route=complex`。⚠ 关键约束：doctor 与 6 处 `_lib` 直读消费者不同步 ⇒ 静默失效 + 本地门必红（本仓存量 23 条记录仍用旧字段名） |
| [fix-p0-improvement-change-name-coupling](improvements/fix-p0-improvement-change-name-coupling.md) | P2 | 2026-12-03 | 已批准（2026-12-03 · 用户指令「现在就立项实施」；决策源 = ADR-0065（已采纳，未实施）；本稿为其实施载体，capability = `p0-improvement-source-resolution`；⚠ 关键约束：fail-loud 必须早于 auto-pick，豁免只认工件存在性，否则「proposal 与 improvement 都缺」会静默 auto-pick case 5 绕过 P1-P3） |

> **附注 (verifier-v2-hardening Phase 7 / oracle Q3)**: 跨阶段外部-LLM/hook 耦合审计建议（advisory, 不实施）：
> 1. **审计 `propose_quality_check.py`** —— 检查是否埋了外部 LLM/hook 假设，按 ADR-0045 模式内联（如有）
> 2. **审计 `arch_quality_gate.py`** —— 同上
> 3. **首个跨阶段协议模板落地** —— 见 `docs/superpowers/specs/verifier-protocol-template.md`，建议首个应用为 `rdd-arch` 的 gap analysis（oracle Q3 建议）
>
> 以上三项不纳入本 change 实施，作为下个 release 决策输入。
