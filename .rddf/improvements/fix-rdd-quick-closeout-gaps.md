---
优先级: P2
来源: 2026-12-08 实测（rdd-quick 跑 `fix-arch-version-consumer-drift`）+ metis 第 1 轮 18 条；2026-12-09
  第三次实测（`fix-rdd-quick-ac-bridge` 收口时漏跑 `post_archive_cleanup` ⇒ `improvement-approved.md`
  的「已批准提案」段仍留着已归档条目、「已实施」段 0 条）
阶段: phase-4
分类: core-impl
类型: fix
状态: "✅ **已完成并归档**（2026-12-09 归档） · 原记录：待审查（2026-12-08 · builder 起草 · 2026-12-09 planner 按 ADR-0067 与 metis 第 2 轮重写 · 阻塞已解）"
主题: 多方对称与回归
依赖: ADR-0067（Accepted 2026-12-09，mode (a) 归档收口语义 —— 本稿的架构前提）；ADR-0048 §决策 3b
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
revision_count: 1
last_feedback_id: feedback-20261209-001
last_feedback_at: '2026-12-09T07:18:18+00:00'
feedback_status: needs-revision
---

## Why

rdd-quick 的 mode (a)（从 rdd-builder P0 派发）在 quick 完成后走裸 `openspec archive`，**绕过** `_lib/archive.sh::archive_change`。后果实测三次：

1. `fix-arch-version-consumer-drift`（2026-12-08）：`iteration.json` 停在 `proposed`、`.planner-handoff.json` 的 `awaiting_builder` 残留。
2. `fix-rdd-quick-ac-bridge`（2026-12-08）：同上 + `dispatch_quick_outcome` 无写入方（builder handoff 永远停在 `dispatched_to_quick`）+ `plan_path` 指向 `.rddf/plans/<change>.md` 而实际文件是 `quick-<change>.md`（悬空）。
3. `fix-rdd-quick-ac-bridge` 收口时（2026-12-09）：漏跑 `post_archive_cleanup` ⇒ `improvement-approved.md` 的「已批准提案」段仍留着已归档条目，「已实施」段 0 条。

三次都是**人手补收口**，说明这不是偶发，而是 mode (a) 缺一个定义好的收口动作。

**架构前提已就位**：ADR-0067（Accepted 2026-12-09）定 mode (a) 的收口归**归档侧**（入口落 `_lib/` 侧、不在 `skills/rdd-quick/` 下），完成 = 归档 + 记账收口两段，半完成态写 `unverified` + `verdict_summary.fail ≥ 1`。本稿是它的实施载体。

## What Changes

**1. `_lib/quick_closeout.sh`（新）—— 收口入口**

形态：**纯库**（与同目录 `_lib/post_archive_cleanup.sh` 同型），直接执行时 fail loud（exit 2，提示「source 后调用」）。理由：`post_archive_cleanup.sh` 尾段的先例明写「直接执行曾被当成静默 no-op，这正是 improvement-approved 同步丢失的成因」；「可执行 + 可 source」双形态会让「忘传参 ⇒ 静默成功」成为默认失败模式，与本篇主题直接相悖。入口函数对缺参 `return 2`。

调用形态：`source _lib/quick_closeout.sh && quick_closeout <change> [--assume-mode-a]`

步骤（按 ADR-0067 Decision 9 逐项）：

| 阶段 | 动作 |
|---|---|
| 前置 | 脏工作区守卫（非白名单 staged ⇒ exit 2）；`archive_spec_preflight`（delta 预检）；`archive_gate_check` 的二次归档守卫；0 AC 判失败 |
| 归档 | `openspec archive --yes`（archive 目录已存在则跳过） |
| 记账（同批） | 直调 `sync_iteration_after_archive(..., plan_path=)` 或 `force_mark_archived(..., plan_path=)`；`prune_change_from_handoff`；`collect_l2_count_wrapper`；`update_builder_handoff(dispatch_quick_outcome=…)` |
| 收尾 | `post_archive_cleanup` → **`git commit --amend` 仅当 `git.openspec_tracked=true`** |

**关于 `openspec archive` 的调用者**：由本收口脚本调用（而非 quick 的 prose 直接调）。本条**解释覆盖** ADR-0067 Decision 9 表末行「`openspec archive` … quick 自身调用」的**字面** —— 只有单进程才能把「归档成功但记账失败」判成 `partial` 并返回退出码 3。ADR 的**决策意图**（记账归归档侧）不变。

**关于 `mark_iteration_archived`**：其 shell 包装的 python 桥只传 sha（`_lib/archive.sh:1553-1554`），而本稿需要 `plan_path` ⇒ 收口脚本**直调**其底层 `sync_iteration_after_archive` / `force_mark_archived`，**不复制**任何记账实现。ADR-0067 Decision 9 的「复用 `mark_iteration_archived`」在此读作「复用其底层 python 入口」。

**为什么 amend 只限 tracked=true**：`archive_change` 的 false 分支在 `_lib/archive.sh:1329-1331` 收尾后 `return 0`，**从不 amend**（本仓就是 tracked=false）。无条件 amend 会改写用户上一条提交，并违反 spec `archive-openspec-tracked-skip-commit`「false 分支 SHALL NOT contain a new commit」。

**2. `_lib/iteration/post_archive.py` + `_lib/iteration/repair.py`**

`sync_iteration_after_archive` / `force_mark_archived` 增**可选** `plan_path` 参数。语义定死：

- **不传** ⇒ 保持既有行为（`_lib/iteration/post_archive.py:323-325`：字段缺失才写 `.rddf/plans/<name>.md`）。
- **传了** ⇒ **总是覆盖**该字段（mode (a) 的计划文件只有一个正确答案 `quick-<change>.md`；「既存值正确就不动」会让历史悬空指针永远修不掉）。

**3. `skills/rdd-quick/scripts/cleanup_context.sh`**

`--reason` 增第三值 `unverified`（ADR-0067 Decision 6）。**不修**它追加的 `{"event": "context_cleanup"}` 非 schema 行 —— 见 Out of Scope。

**4. `skills/rdd-quick/SKILL.md`**

P4 改为单入口（指向 `_lib/quick_closeout.sh`）+ 顺序契约；**Hard Constraints 段与 P2 段按 mode 分治**（`:253` / `:343` / `:345` / `:347` 现在与 mode (a) 直接矛盾 —— ADR-0067「待同步的契约面」表已点名）。

**5. delta（MODIFIED `four-stage state files are not written`）**

该 Scenario 有**两个子句**都要改：① `iteration.json` MUST be unchanged；② no file under `openspec/changes/` or `openspec/specs/` MUST be created（mode (a) 必然创建 archive 目录并改 spec）。同 Requirement 下的 `archive script keeps its content hash` **不改**，应在 delta 里明写。

**6. `docs/architecture/v4-pipeline-data-flow.md`**

`:466-468` / `:600` / `:601` 三处互斥口径统一为 ADR-0067 Decision 8。

**7. 测试**

`tests/integration/test_rdd_quick.bats`（保留两条既有断言 + 新增一条）、新增 closeout bats、`tests/unit/` 补 `plan_path` 覆盖语义。

**Out of Scope**

- **拆出**：`fix-loop-arch-handoff-state-root`（待立项）—— `_lib/loop/actions.py:350` / `_lib/loop/detectors.py:184` 单根调用 `_read_arch_handoff_paths`（ADR-0066 段 B 遗留）。**理由**：与 quick 收口不是同一根因（worktree 双根解析 vs 归档记账），文件集不相交，且 `_lib/loop/**` 全仓无 `state_root` 字样 ⇒ 来源本身未调研，塞进本稿会把一个未完成调研项带进实施。
- **登记不修**：`cleanup_context.sh:63-64` 追加的 `{"event": "context_cleanup"}` 行不合审计 schema（缺必填字段 + `additionalProperties:false`）。另案。
- **登记不修**：`_lib/gate.py:153` 的 `_check_adr_exists` 单根调用 —— 同形态但未登记，另案。
- AC 桥接（`sync_ac_to_proposal.py`）—— 已由 `fix-rdd-quick-ac-bridge` 归档。
- Stage 1 Hook 缺失检测 —— 另案（待用户裁决）。
- 手工补跑 `post_archive_cleanup` 把 `fix-rdd-quick-ac-bridge` 移到「已实施」段 —— **不手工做**：那是本稿要修的缺口，用 fixture 复现（AC-12）。

## 关键场景

**场景 1：mode (a) 正常收口**
P0 派发 → quick 执行 → P3 全 pass → 收口脚本：delta 预检 → archive → 记账 → cleanup。期望：`iteration.json` 该条目 `archived`、planner-handoff 两名单清空、`dispatch_quick_outcome=completed`、`plan_path` 指向 `quick-*.md`、improvement 移到「已实施」。

**场景 2：归档成功但记账失败**
archive 返回 0，`sync_iteration_after_archive` 抛错或返回 warning。期望：退出码 3、输出 `partial`、审计写一行 `outcome=unverified`（不是 `completed`、不是零行）。重跑 ⇒ 跳过 archive（目录已存在）只补记账。

**场景 3：mode (b) 误入收口**
无 context、无 builder-handoff 标记、无磁盘事实。期望：按 mode (b) 处理并告警；`iteration.json` 的 `changes[]` 无新增、`roadmap-state.json` 逐字节不变、`.rddf/wt/` 与 `.rddf/state/builder/` 均无新增。

**场景 4：升级路径（escalated / unverified）**
P3 有 fail 且重试耗尽。期望：**不跑收口**；`dispatch_quick_outcome` 写 `escalated`；`iteration.json` 该条目**不被标 archived**（否则一次失败的 quick 会把仍待重做的 change 永久标成已归档）。

**场景 5：tracked 两态**
`git.openspec_tracked=false`（本仓）：收口后 `HEAD` 不变、无新 commit、归档目录以 untracked 呈现。`=true`：`HEAD` 前进，提交只含归档三件套，`archive_commit_sha` 取该提交。

## 技术约束

- **`_lib/archive.sh` 字节不变**（ADR-0047 D8 的四个 sha256 锁：`_lib/archive.sh` / `select_worktree.sh` / `tasks_writeback.sh` / `rdd-planner/SKILL.md::role:` 块）。
- **不引入第二套记账实现**：收口脚本只调既有入口（`archive_spec_preflight` / `archive_gate_check` / `post_archive_cleanup` / `sync_iteration_after_archive` / `force_mark_archived` / `prune_change_from_handoff` / `collect_l2_count_wrapper` / `update_builder_handoff`），不复制其逻辑。
- **逃生阀必须显式表态**：`SKIP_POST_ARCHIVE_CLEANUP` / `SKIP_ARCHIVE_AUTO_COMMIT` / `SKIP_TASKS_GATE` / `FORCE_ARCHIVE_INCOMPLETE` / `SKIP_WORKFLOW_REFLECTION` —— 收口脚本**不继承**这些逃逸阀（否则「必须复用」的步骤可被环境变量绕过而 AC 仍绿）。若需逃生，另设 `RDDF_QUICK_CLOSEOUT_SKIP=<step>` 并写入审计。
- **mode (a) 无 worktree**：收口脚本应断言 `project_root == state_root`（ADR-0066 D1 的 canonical 归一口径），不等则拒绝 —— 本稿不覆盖 worktree 下的 mode (a)（ADR-0067 假设它不存在）。
- **并发**：`force_mark_archived` 直接 `iter_file.write_text`（`_lib/iteration/repair.py:186`）不走 store 锁。本稿不修（改它属 iteration 层另案），但收口脚本须**串行化**：同 change 的收口用文件锁互斥。

## Acceptance

- [ ] **AC-1** mode (a) 收口后 `iteration.json` 该条目 `status=archived`；`archive_commit_sha` 按 `git.openspec_tracked` 两态 —— false → **不新增、不覆盖**该字段（既有条目可能已带历史值），true → 等于归档提交 sha。
- [ ] **AC-2** 收口后 `.planner-handoff.json` 的 `awaiting_builder` 与 `proposals_ready` **均**不含该 change（不允许半剪枝）。
- [ ] **AC-3** `dispatch_quick_outcome` 有唯一写入方（调用点存在 + 写后读回）；完成路径写 `completed` 的前提是记账收口已成功；升级路径写 `escalated` 且**不改** `iteration.json` 的 status（ADR-0067 Decision 5 的「升级路径不跑 finalize」）。
- [ ] **AC-4** `plan_path` 指向 `.rddf/plans/quick-<change>.md` 且文件存在；**既有值为 `.rddf/plans/<change>.md` 时被覆盖**（传参即覆盖语义可判）；该写入由归档侧入口完成（quick 侧无直接写 `iteration.json` 的代码）。
- [ ] **AC-5** mode (b) 收口后 —— `iteration.json` 的 `changes[]` 无新增、`roadmap-state.json` 逐字节不变、`.rddf/wt/` 无新增、**`.rddf/state/builder/*.json` 不新建不修改**（防 mode (b) 误走 closeout 时 `update_builder_handoff` 凭空建文件）；`sessions.json` 豁免（ADR-0067 Decision 10）。
- [ ] **AC-6** ADR-0047 D8 的四个 sha256 不变。
- [ ] **AC-7** 删掉 `rdd-quick-context.json` 后重跑收口 ⇒ 仍按 mode (a) 判定（ADR-0067 Decision 4 的来源 2 或 3 命中）。
- [ ] **AC-8** 幂等：连跑两次 ⇒ 第二次**不调用 `openspec archive`**（测试替身或日志断言）+ 归档目录数量不变 + `iteration.json` 的 mtime 不变。**不**用「二次归档守卫被复用」当幂等判据（该守卫默认 warn-only，`_lib/archive.sh:744-751`）。
- [ ] **AC-9** 记账失败 ⇒ 退出码 **3** 且输出含 `quick closeout failed:`；归档成功但记账失败 ⇒ 输出含 `partial` **且**审计日志写一行 `outcome=unverified`（判据只统计 `append_history.py` 写入的条目，不统计 `cleanup_context.sh` 的非 schema 行）。
- [ ] **AC-10** 归属判据：`skills/rdd-quick/**` 内不存在写 `iteration.json` / `.planner-handoff.json` / `.rddf/state/builder/<change>.json` 的代码；收口入口落点在 `_lib/` 侧；且收口脚本内**不出现** `sync_iteration_after_archive` 的 python 桥副本（否则就是第二套实现）。
- [ ] **AC-11** 步骤复用（逐调用点断言，不列 `mark_iteration_archived` 的 shell 包装 —— 它只传 sha）：`archive_spec_preflight` / `archive_gate_check` 的二次归档守卫 / `post_archive_cleanup` / `sync_iteration_after_archive`（或 `force_mark_archived`）/ `prune_change_from_handoff` / `collect_l2_count_wrapper` / `update_builder_handoff` 均在 mode (a) 路径被调用；`collect_l2_count_wrapper` 与 iteration 收口**同批**（两次写盘不因顺序而异）。
- [ ] **AC-12** improvement 迁移：**fixture 项目**（预置一个已归档 change + 一行停在「已批准提案」段的 improvement）跑收口后，该行移到「已实施」段。**不依赖 `fix-rdd-quick-ac-bridge` 的当前状态**（它被 sweep 之后就复现不出来）。同时该 improvement 文件自身的 `状态:` 字段被更新为已实施。
- [ ] **AC-13** tracked 两态：false ⇒ 收口后 `git rev-parse HEAD` 不变、无新 commit、归档目录以 untracked 呈现；true ⇒ HEAD 前进且提交只含归档三件套（不含无关 staged 改动）。
- [ ] **AC-14** delta 预检 + 0 AC + 缺文件：构造重名 scenario ⇒ 在 `openspec archive` 之前拒绝且归档目录不产生；plan 的 `## Acceptance` 为空 ⇒ **退出码 2**（不是靠 `archive_gate_check` 的 `completed==0` 顺手拒）；`iteration.json` **文件**不存在 ⇒ **退出码 3**（不静默 0 —— `_lib/archive.sh:1526-1529` 现在静默 return 0）。
- [ ] **AC-15** SKILL.md 断言：**保留**既有两条（`generate_tasks_md.py` / `sync_ac_to_proposal.py` 仍在 pre-archive hooks 里），**新增**一条断言 SKILL.md 含 `quick_closeout.sh`；Hard Constraints 段已按 mode 分治（`:253` / `:343` / `:345` / `:347` 不再与 mode (a) 矛盾）；`tests/integration/test_rdd_quick_isolation.bats:144` 的理由注释更新（quick 现在引用归档侧入口，但不得调用 `archive_change`）。
- [ ] **AC-16** 断点恢复：在 `post_archive_cleanup` 前后各注入一次中断（`RDDF_QUICK_CLOSEOUT_FAULT=<step>` 测试用），重跑后收敛到与正常路径一致的状态（无重复归档目录、无重复剪枝、审计不多行）。
- [ ] **AC-17** `--assume-mode-a` 的失败路径：change 不存在 / 该 change 已有 `escalated` 记录（仍待重做）/ 已有 archive 目录但 iteration 无条目且无 builder-handoff ⇒ **fail-fast（exit 2）且零写**，不得把失败的 quick 归档。
- [ ] **AC-18** 脏工作区守卫：`git status --porcelain` 存在非白名单 staged 改动 ⇒ 拒绝（exit 2）。（mode (a) 无 worktree 隔离，amend/sweep 会带走别人的改动。）
- [ ] **AC-19** 逃生阀不继承：设置 `SKIP_POST_ARCHIVE_CLEANUP=yes` / `SKIP_ARCHIVE_AUTO_COMMIT=yes` 后跑收口，`post_archive_cleanup` / `commit_archive_moves` **仍被调用**（`RDDF_QUICK_CLOSEOUT_SKIP=<step>` 是唯一逃生口，且写审计）。
- [ ] **AC-20** `project_root != state_root`（worktree）时收口拒绝（exit 2），不静默按单根处理。
- [ ] **AC-21** 回归：`./test.sh --gates` + `--quick` 全绿；`bash tests/scripts/check_test_isolation.sh` 通过。

## metis 结论（2026-12-09 · 第 2 轮）

metis 针对本次重写给出 6 节材料（无判定行）。14 条建议的处置：

| # | 建议 | 处置 |
|---|---|---|
| 1 | AC 形态不可机读（精确匹配标题 + 只数 checkbox + 表格只认 `AC-N`） | ✅ 采纳：5 段 + `## Acceptance` + 21 条 checkbox；三个消费端实测通过 |
| 2 | `git commit --amend` 无条件有害（tracked=false 从未 amend） | ✅ 采纳：改 tracked=true 专属 + AC-13 判两态 |
| 3 | AC-11 与 AC-4/AC-6 三方矛盾 | ✅ 采纳：改直调 python 入口 + 禁止桥副本（AC-10/AC-11） |
| 4 | ADR-0066 段 B 两条遗留该拆 | ✅ 采纳：拆到 Out of Scope（`fix-loop-arch-handoff-state-root`） |
| 5 | 「本稿修不修由 P0 定」把未决推给审批门 | ✅ 采纳：改「不修」+ Out of Scope 具名 |
| 6 | `openspec archive` 调用者二选一 | ✅ 采纳：写死为收口脚本 + 声明解释覆盖 ADR 表末行字面 |
| 7 | AC-8 用「守卫被复用」判幂等不成立（守卫 warn-only） | ✅ 采纳：改「不调用 archive + 目录数不变 + mtime 不变」 |
| 8 | `quick_closeout.sh` 双形态危险 | ✅ 采纳：纯库 + 直接执行 fail loud |
| 9 | 补 5 条 AC（升级路径 / mode b builder 写面 / 断点 / 文件缺失 / 逃生阀失败路径） | ✅ 采纳：AC-3 / AC-5 / AC-16 / AC-14 / AC-17 |
| 10 | 脏工作区守卫 | ✅ 采纳：AC-18 |
| 11 | 「metis 处置表 + 流程留痕」属 review 内容 | ⚠️ 部分采纳：删了 13 行处置表；「流程留痕」三行保留（跨稿固定约定，3 行，不影响 5 段提取） |
| 12 | AC-14 句内矛盾（替换 vs 新增） | ✅ 采纳：改为「保留原两条 + 新增一条」（AC-15） |
| 13 | delta 只写 Requirement 名会漏后半句 | ✅ 采纳：§What Changes 5 指名两个子句 + 明写「`archive script keeps its content hash` 不改」 |
| 14 | AC-12 依赖现状不可重复 | ✅ 采纳：改 fixture 复现 |

未采纳 1 条（#11 的「流程留痕」移出）：它已是本仓 improvement 的跨稿约定，且只有 3 行。

## 流程留痕

- 起草者：builder（代 planner，用户口令「按你推荐的路径实施」）· 2026-12-08
- 重写：planner · 2026-12-09（按 ADR-0067 对账 + metis 第 2 轮 14 条）
- 批准人：待用户

## Feedback

### feedback-20261209-001

- **source**: rdd-verifier
- **kind**: ac-fail
- **created_at**: 2026-12-09T07:18:18+00:00
- **ref_change**: fix-rdd-quick-closeout-gaps
- **resolution**: open

#### Body

验收第 1 轮：18 pass / 3 fail（AC-3 / AC-12 / AC-17），分类 implementation_gap ⇒ 回 builder。

阻塞点（逐条 file:line / 用例）：
1. AC-3 —— 升级路径写 dispatch_quick_outcome=escalated 未实现。全仓唯一写入点 `_lib/quick_closeout.sh:163` 只传 completed / unverified；grep 'dispatch_quick_outcome=' _lib/ skills/ 无第三值，grep 'escalated' 只命中值域校验与读取。需要 escalation-only 入口（只写 outcome，不跑归档/记账，不改 iteration.json 的 status）。
2. AC-12 —— improvement 文件自身的 `状态:` 未更新。probe A（/tmp/opencode/qc_probeA.sh）实测：索引已迁到「已实施」段，但 `.rddf/improvements/demo.md` 仍是 `状态: 待审查`。`_lib/state.sh::sweep_implemented_proposals` 只改索引，写回只在 `_lib/cli/migrate_improvement_status_cmd.py`，收口未调用。
3. AC-17 —— 第三子情形未 fail-fast。probe 17（/tmp/opencode/qc_probe17.sh）实测 `quick_closeout demo --assume-mode-a` exit 0：iteration.json 由 changes=[] 重建出 demo(status=archived)，并凭空创建 `.rddf/state/builder/demo.json`。缺少「archive 目录存在 + iteration 无该条目 + 无 builder-handoff ⇒ exit 2 零写」的守卫。

已完成 / 未完成：
- 已完成：实现（12 files，分支 tip b9b0e4ef）+ 24 条 closeout bats + 5 条单测；`./test.sh --gates` / `--quick` 全绿；18 条 AC 已取证。
- 未完成：上述 3 条 AC 的实现与对应用例（现有 24 条 bats 均不覆盖）。

建议的下一步指令草案：
`切 builder`，修 3 处并各补一条 bats 用例（escalation-only 写 escalated 且 iteration 不变；收口后 improvement `状态:` 变为已实施；--assume-mode-a 在「archive 存在 + 无 iteration 条目 + 无 handoff」时 exit 2 零写），然后重跑 `./test.sh --gates` 与 `bats tests/integration/test_quick_closeout.bats`，再交 verifier 第 2 轮。

证据：`.rddf/reviews/fix-rdd-quick-closeout-gaps-verify.md`；verdict cache `.rddf/state/verifier/.ac-verdict-fix-rdd-quick-closeout-gaps.json`（failed_acs=AC-3/AC-12/AC-17，codebase_commit=b9b0e4ef）。

