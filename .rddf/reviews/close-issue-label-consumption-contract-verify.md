# 验收报告 — close-issue-label-consumption-contract

> 实现分支：`openspec/close-issue-label-consumption-contract`（tip `575acd7e`）
> worktree：`.rddf/wt/close-issue-label-consumption-contract`（**归档时已随 P3 清理删除**）
> 执行模式：worktree（本仓 `git.openspec_tracked=false` ⇒ 归档路径不重复 merge，分支已在 `master` 内）
> 已用轮次：**1**（预算 3）
> 判定文件：`.rddf/state/verifier/.ac-verdict-close-issue-label-consumption-contract.json`
> （`codebase_commit = 575acd7e5a262679ab05dbe99b2f81b6ac7be315` = 实现分支 tip；`ac_fingerprint = 94ac6971…`）
> 审查记录：planner 阶段 metis 1 轮（见 improvement `## metis 结论`）；P2.5 review 门由用户裁决 = **merge**
> 归档结果：`openspec/changes/archive/2026-12-30-close-issue-label-consumption-contract/`；新 capability spec
> `openspec/specs/issue-queue-contract/spec.md`（+6 requirements）

## 1. 判据来源

`openspec/changes/close-issue-label-consumption-contract/proposal.md` 的 `## Acceptance` 段 —— **14 条**（AC-1 … AC-14）。

分层（proposal 自述）：AC-1..AC-9 本仓机判；AC-10..AC-12 verify 阶段人工/半自动核对（证据落
`migration-evidence.md`）；AC-13 回归门；AC-14 与 i16 的边界。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（并集正确）** | **pass** | `pytest -k TestEnqueueLabelSet` ⇒ 3 passed；`tools/issue_auto_handler.py:48` `_ENQUEUE_LABELS = ("needs-proposal","auto-reported")`；测试 `:202-221` 四条断言（常量 ⊆ ADR-0070 D1 表 / `triage-in-progress` ∉ 常量 / 每次 `--label` 值 ∈ 常量 / 值内无逗号） |
| **AC-2（防饥饿）** | **pass** | `pytest -k TestFetchFullBeforeDedup` ⇒ 2 passed；`:52` `_ENQUEUE_FETCH_LIMIT = 1000`；`:192` 以 `--limit 1000` 下发；测试 `:259-304` 含「单分支 105 + 另一分支 1」对称 case，fake 严格执行 `--limit` 截断语义 |
| **AC-3（消费后置）** | **pass** | `pytest -k "TestWorkflowContract or TestConsumeTickets"` ⇒ 8 passed；workflow `:60,66,70` 消费步骤在 Commit/push 之后且调 `--consume-tickets`；`tools/issue_auto_handler.py:373` `--remove-label needs-proposal` 只出现在 `consume_tickets` 内（handler 阶段零摘票） |
| **AC-4（并发与整批）** | **pass** | `pytest -k "TestWorkflowContract or TestFailureIsolation"` ⇒ 8 passed；workflow `:19` `cancel-in-progress: false`、`:47` commit 步骤 `if: always()`（断言**拒绝** `success()`）；`:311` `except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired)`（`TimeoutExpired` 继承 `SubprocessError` ⇒ 必须显式列入） |
| **AC-5（注记真实）** | **pass** | `pytest -k TestNeutralProvenance` ⇒ 1 passed；测试 `:427` `assert "auto-reported" not in body`（任意形态）；实现 `:157` 来源取自 issue 实有标签而非硬编码 |
| **AC-6（溯源独立）** | **pass** | `pytest -k TestProvenanceIndependence` ⇒ 1 passed；测试 `:550` `^issue_ref: 77$` + `gh_repo` + `improvement-suggestions.md` 来源列含 issue 号；AC 明示不可机判的两项（`roadmap-meta` 写侧 / bot 评论回链）不在本 change 实现面 |
| **AC-7（strict mock）** | **pass** | `pytest -k TestStrictMock` ⇒ 2 passed；测试 `:478-492` fake gh 对 `issue list` 之外直接 raise；`:514` dry-run 零 `edit`/`comment` 调用 + 零 state 落盘 |
| **AC-8（零命中 / 异常态）** | **pass** | `pytest -k TestZeroResultAndMissingLabel` ⇒ 3 passed；实现 `:195` 分支失败 ⇒ 空集 + `_DIAGNOSTICS`、`:222` `handler_diagnostics()` 公开可读；测试 `:354` 两分支皆空退出码 0 |
| **AC-9（`--label` 去留）** | **pass** | `pytest -k TestLabelCliContract` ⇒ 3 passed；测试 `:389` `not hasattr(handler,"_DEFAULT_LABEL")`；实现 `:408` `--label` 改 `action=append`、`:425` `--consume-tickets` 独立模式 ⇒ CLI 缺省集合 == `_ENQUEUE_LABELS` |
| **AC-10（上游 M-0/M-1）** | **pass** | M-0：`gh api …/labels` ⇒ `needs-proposal \| 1d76db \| Request automatic proposal scaffold…`；M-1：`git show origin/master:tools/issue_auto_handler.py \| grep -c _ENQUEUE_LABELS` ⇒ `4`，workflow `:19/:47/:60/:66` 四处契约齐备。证据落 `migration-evidence.md` §M-0/§M-1 + §复核 1/§复核 2 |
| **AC-11（配置仓 M-2）** | **pass** | `DEFAULT_LABELS = "needs-proposal,manual,needs-triage"`（配置仓 `:31`）；dry-run 输出 `--- labels: needs-proposal,manual,needs-triage repo: chisuhua/rdd-workflow`（无 `auto-reported`）；`commands/issue-to-improvement.md:215` 同口径；调度器覆盖项人工审计：opencode `automation` 表 13 行，唯一相关项 `lesson-mining-daily` **未传 `--labels`**；全盘 `grep -RIn -- "--labels auto-reported"` 仅命中文档正文、零可执行调用 |
| **AC-12（存量 M-3）** | **pass** | 同刻快照口径：`Old_open=[17,16,15,14,11]`、`C_open_now=[]`、`Old_open ∩ C_open_now ⊆ C` ⇒ `violations=[]`，无漏接；两份快照与比较命令落 `migration-evidence.md` §M-3。复核**不重取快照**（事后重取 = 不同时刻 ⇒ 制造假红） |
| **AC-13（回归门）** | **pass** | worktree `./test.sh --full --regression` ⇒ **ALL PASSED（exit 0）**：bats baseline-aware **新增失败 0**、pytest unit 4767 passed/6 skipped、pytest integration 185 passed；主仓 `./test.sh --gates` + `./test.sh --quick` ⇒ ALL PASSED（pytest unit 4771 passed/2 skipped）；语料两用例 22 passed；快照刷新 `corpus_count` 前后均 418（仅 `generated_at` churn，已还原）；配置仓 `bun test tests/` 2331 pass/1 skip（唯一失败 = 宿主重启窗的**活体插件用例**瞬态，单独重跑 13 pass/0 fail）+ `check-upstream-anchors.sh` 31/31 OK |
| **AC-14（与 i16 的边界）** | **pass** | `git diff --name-only af95f9dd..575acd7e` ⇒ 本 change 仅触及 4 文件（workflow yml / plan md / 单测 / handler），**不含** i16 三个实现面；共享快照 fixture `tests/fixtures/proposals_corpus_snapshot.json` **不在**排除清单内（已按后合入者义务重跑刷新并确认 `corpus_count` 418 一致） |

**汇总**：14/14 pass，`failed_acs = []`，`verification_state = passed`（verdict cache schema v3，
`archive_gate_check` 读侧自检 ⇒ **READY**、`is_cache_fresh` ⇒ True）。

## 3. 全量验证（归档前强制门）

- `./test.sh --full --regression`（worktree，`BATS_TIMEOUT=120 BATS_TIMEOUT_RETRY=240`）⇒ **ALL PASSED**，
  **新增失败 0**；bats 2112s / pytest unit 537s / pytest integration 76s。
- `./test.sh --gates` + `./test.sh --quick`（主仓）⇒ ALL PASSED。
- `coverage baseline gate` 在 linked worktree 下为 **advisory**（棘轮由主仓 / CI 验证，见 AGENTS.md）——非本 change 回归。

## 4. 归档核对（handoff 第 7 条）

| 项 | 结果 |
|---|---|
| `.rddf/state/iteration.json` | `status = archived`、`tasks_done/tasks_total = 12/12`、`archived_at = 2026-12-29T23:10:38Z`、`implementation_commit_sha = 575acd7e` ✅ |
| `.rddf/improvement-approved.md` | 本提案行已从 `## 已批准提案` 迁到 `## 已实施`（`P1 \| 2026-12-29 \| 已实施`）✅ |
| improvement 文件自身「状态」 | `✅ **已完成并归档**（2026-12-30 归档） · 原记录：已批准（2026-12-29 …）` ✅（见 §5 补记） |
| 归档目录 | `openspec/changes/archive/2026-12-30-close-issue-label-consumption-contract/`（proposal / design / tasks / specs / **migration-evidence.md**）✅ |
| capability spec | `openspec/specs/issue-queue-contract/spec.md` 新建（+6 requirements；`openspec validate --all` ⇒ 184 passed / 0 failed）✅ |
| worktree / 分支 | 已随 P3 清理删除（`.rddf/wt/close-issue-label-consumption-contract` + `openspec/close-issue-label-consumption-contract`）✅ |

## 5. 实施期注记（含两处产品侧观察）

- **归档前 worktree 洁净门**：`.rddf/plans/<name>.md` 复选框同步（Task 10/11/12 勾选）会触发
  `archive_premerge_check` 的 dirty 门 —— 该门的排除正则 `^(\?\? )?(openspec/changes/<name>/|\.rddf/plans/)`
  只匹配**未跟踪**形态（`?? path`），**匹配不到已跟踪文件的修改形态**（` M path`）⇒ 被排除的 `.rddf/plans/`
  仅在未跟踪时生效。因该 plan 文件在归档时由 `post_archive_cleanup` 统一 `git rm` 删除（不入最终仓），
  本次选择**回退**该瞬时改动而非绕过洁净门（绕过需 `ARCHIVE_ALLOW_UNMERGED=yes` + 理由 + 审计行），
  复选框的持久记录改落本报告与 `migration-evidence.md`。⇒ **产品侧观察**：该排除正则宜补 ` M ` 前缀形态。
- **测试污染（既有）**：`./test.sh --full` 会把 `_lib/post_flow_wrap.sh` 的 docstring
  （`guide-plan` → `rdd-builder`）改脏 ⇒ 每次全量回归后 worktree 不洁净（本次两轮回归各复现一次，
  均已 `git checkout --` 还原）。该文件不在本 change 的改动集合内 ⇒ **不在本 change 范围**，
  记为 backlog 单独立项（测试卫生）。
- **improvement front matter 为空块**：本 change 的 improvement 文件是 418 份中**唯一** front matter 为空的
  （planner 把元数据写进了正文粗体行）⇒ 归档的 improvement 状态写回报 `failed`（`yaml.safe_load("")` → None
  → 非 mapping），且 `doctor --category improvement-frontmatter-consistency` 报 WARNING。
  按仓内其余 417 份的规范补上前置元数据（**取值全部取自 planner 自己的正文行，未新增内容**）后重跑
  `post_archive_cleanup` ⇒ 状态写回成功，doctor 两个相关 category 均 **OK**。
  ⇒ **产品侧观察**：`migrate_improvement_frontmatter` 把空 front matter 判为「Already OK（had frontmatter）」
  （只看 `startswith("---")`），与 doctor's 判据不一致 ⇒ 该 CLI 漏判空块。
- **plan 复选框的归宿**：`post_archive_cleanup` 在归档时删除 `.rddf/plans/<name>.md`（per-change scratch），
  故本 change 的 plan 文件最终**不入库**（`git rm` 后的 staged deletion）；`tasks.md` 与
  `migration-evidence.md` 随 change 目录归档（`openspec/changes/` 在本仓被 gitignore ⇒ 运行时产物）。

## 6. 失败项与路由建议

**无失败 AC** ⇒ 无需回环（`implementation_gap` / `proposal_drift` 均不触发），归档链一次通过。
上述三处产品侧观察已登记为 backlog 候选（不随本 change 修）。
