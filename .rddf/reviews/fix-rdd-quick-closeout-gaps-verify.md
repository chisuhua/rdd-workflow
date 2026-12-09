# fix-rdd-quick-closeout-gaps — 验收报告（verifier）

- **判据来源**：`openspec/changes/fix-rdd-quick-closeout-gaps/proposal.md` 的 `## Acceptance`（21 条，`parse_acs` 实数 21）
- **被验对象**：分支 `openspec/fix-rdd-quick-closeout-gaps` tip `b9b0e4ef`（verdict cache 的 `codebase_commit` 即此 sha）
- **判定**：**18 pass / 3 fail / 0 partial** ⇒ `ac-fail`（实现缺口，回 builder）
- **已用轮次**：1（预算 3）
- **验收方式**：`rdd-verifier` LLM Verification Protocol（`rddf rdd-verify` 暂存上下文 → 本会话取证 → 写 verdict cache v2 → 复跑 `rddf rdd-verify` 得 state=failed）
- **前置**：`.rddf/reviews/fix-rdd-quick-closeout-gaps-verify.md` 早前由 builder 写的自检版已被本文件取代（历史保留在提交 `b9b0e4ef` 中）；builder 自检不能当独立验收。

## 失败项（3 条）

### AC-3 — 升级路径写 `escalated` 未实现

- **AC 原文（第 3 分句）**：「升级路径写 `escalated` 且**不改** `iteration.json` 的 status」。
- **实测**：`dispatch_quick_outcome` 的全仓唯一写入点是 `_lib/quick_closeout.sh:163`，只传 `completed` / `unverified`；grep `escalated` 在 `_lib/` `skills/` 内只命中值域校验、`cleanup_context.sh` 的 `--reason` 白名单、以及 `--assume-mode-a` 守卫的读取 —— **没有任何代码写 `escalated`**。
- **原因**：ADR-0067 Decision 8 要求「升级路径 ⇒ `escalated`」，但收口入口没有 escalation-only 模式（Decision 5 又规定升级路径不跑 finalize）。两者需要同时满足：升级时**只写 outcome、不跑归档/记账**。
- **复现**：`grep -rn 'dispatch_quick_outcome=' _lib/ skills/`

### AC-12 — improvement 文件自身的 `状态:` 未更新

- **AC 原文（末句）**：「同时该 improvement 文件自身的 `状态:` 字段被更新为已实施」。
- **实测**（probe A，fixture：`状态: 待审查` + `improvement-approved.md` 已批准段一行）：
  - ✅ 索引迁移成立 —— 收口后该行进入「已实施」段；
  - ❌ `.rddf/improvements/demo.md` 的 front-matter 仍是 `状态: 待审查`。
- **原因**：`sweep_implemented_proposals` 只改索引（`_lib/state.sh:508-`），`状态:` 的写回只在独立 CLI `_lib/cli/migrate_improvement_status_cmd.py`，收口路径未调用。
- **复现**：`sed -n 1,6p /tmp/opencode/qc_probeA/.rddf/improvements/demo.md`（probe 脚本 `/tmp/opencode/qc_probeA.sh`）

### AC-17 — 第三个子情形未 fail-fast（且主动写入）

- **AC 原文（第 3 子情形）**：「已有 archive 目录但 iteration 无条目且无 builder-handoff ⇒ fail-fast（exit 2）且零写」。
- **实测**（probe 17，`/tmp/opencode/qc_probe17.sh`）：`quick_closeout demo --assume-mode-a` **exit 0**，并且：
  - `iteration.json` 由 `changes: []` 变成含 `demo`（`status: archived`）—— 从磁盘事实重建条目；
  - `git status` 出现 `.rddf/state/builder/demo.json` —— `update_builder_handoff` 凭空建文件（AC-5 明令防的形态）。
- **原因**：`--assume-mode-a` 只守「change 目录 / archive 目录是否存在」与「escalated 记录」，没有「archive 已存在但账本无条目且无 handoff」这条拒绝条件。
- **复现**：`bash /tmp/opencode/qc_probe17.sh`

## 逐条判决

| AC | 判定 | 证据（工具调用） |
|---|---|---|
| AC-1 | pass | `test_quick_closeout.bats:10`（false 态不新增）+ `:22`（true 态 = 归档提交 sha）；代码里 commit 只在 `tracked=true` 分支 |
| AC-2 | pass | `:10` 读 `.planner-handoff.json`，`awaiting_builder` / `proposals_ready` 均无 demo |
| AC-3 | **fail** | 见上 |
| AC-4 | pass | `pytest tests/unit/test_iteration_plan_path_param.py → 5 passed`；`:10` 端到端值；quick 侧 grep 0 命中 |
| AC-5 | pass | `:11`（mode (b) 零写）；`grep roadmap-state\|.rddf/wt\|sessions.json _lib/quick_closeout.sh → 0` |
| AC-6 | pass | `bats test_rdd_quick_isolation.bats → 2 ok`（两个 sha256 锁） |
| AC-7 | pass | `:6`（handoff 来源）+ `:7`（磁盘事实来源），均无 context |
| AC-8 | pass | `:15`（archive 调用计数、iteration mtime、归档目录数三项不变） |
| AC-9 | pass | `:13`（缺 iteration ⇒ 3）、`:14`（partial + 3 + 恰好一行 unverified）、`:1`/`:2`（cleanup 的 unverified 值） |
| AC-10 | pass | `grep -rn 'iteration.json\|planner-handoff\|update_builder_handoff\|sync_iteration' skills/rdd-quick/ → 0`；`grep 'SKILLS_PARENT\|it_mod.post_archive' _lib/quick_closeout.sh → 0` |
| AC-11 | pass | 调用点计数：preflight 2 / gate 3 / cleanup 5 / l2 2 / commit 2；python 入口在 `:94`/`:111`/`:162`；`mark_iteration_archived` 未列作判据 |
| AC-12 | **fail** | 见上 |
| AC-13 | pass | probe A：`git log --oneline \| wc -l → 1`（false 态 HEAD 未动，归档目录 untracked）；`:22`（true 态 HEAD 前进） |
| AC-14 | pass | probe B（同 requirement 内重名 Scenario ⇒ exit 2、`openspec` 调用记录为空、无归档目录、iteration 仍 proposed）；`:12`（0 AC ⇒ 2）；`:13`（iteration 缺失 ⇒ 3） |
| AC-15 | pass | `bats test_rdd_quick.bats → 29 ok`（含保留的两条 + 新增 `quick_closeout` 断言）；`SKILL.md:277`/`:376` 的 mode 分治 |
| AC-16 | pass | `:16`（before-cleanup 中断→重跑收敛）、`:17`（after-cleanup 同理）；`:14` 断言失败审计恰好一行 |
| AC-17 | **fail** | 见上（另 `:9`/`:20` 覆盖前两个子情形） |
| AC-18 | pass | `:18`（非白名单 staged ⇒ 2、点名文件、无归档目录） |
| AC-19 | pass | `:19`（SKIP_* 不被继承）、`:23`（SKIP=cleanup 跳过 + 审计两处）、`:24`（拼错 ⇒ 2、零写） |
| AC-20 | pass | `:21`（子目录 root ⇒ 2 + `must run at the project root`） |
| AC-21 | pass | 本轮独立复跑：`./test.sh --gates → ALL PASSED`、`./test.sh --quick → ALL PASSED`、`check_test_isolation.sh → 无违规` |

## 遗留清扫复核（本次范围内）

- 无 TODO / FIXME / 注释掉的代码 / 调试日志残留在 `_lib/quick_closeout.sh` 与新增测试里。
- `RDDF_QUICK_CLOSEOUT_FAULT` 是**显式声明的测试钩子**（三处 case 都注明「仅测试用」），AC-16 要求断点可测 ⇒ 保留合理，不算遗留。
- **未修复的既有缺陷**（Out of Scope，另案）：`skills/rdd-quick/scripts/cleanup_context.sh:63-64` 往审计日志写非 schema 行。本次只加了第三值 `unverified`，未改该行为。
- `_lib/archive.sh:1526-1529` 在 iteration 缺失时静默 return 0 的既有行为仍在（收口侧用「文件存在性前置」绕开，未改该库）。

## 路由建议

- **分类**：`implementation_gap`（三条都是「代码没写」，不是 AC 写错）⇒ 回 **builder**。
- **返工清单**：
  1. `_lib/quick_closeout.sh` 增 escalation-only 路径（写 `dispatch_quick_outcome=escalated`，不跑归档与记账，不碰 `iteration.json`）；SKILL.md/架构文档同步该调用点。
  2. 收口收尾调用 improvement `状态:` 写回（复用 `_lib/cli/migrate_improvement_status_cmd.py`，不新造第二套写法）。
  3. `--assume-mode-a` 补第三守卫：archive 目录存在 + iteration 无该条目 + 无 builder-handoff ⇒ exit 2 零写。
- 三条各自需要新增至少一条 bats 用例（现有 24 条都不覆盖它们）。

## 复现命令

```bash
bats tests/integration/test_quick_closeout.bats
bats tests/integration/test_rdd_quick.bats tests/integration/test_rdd_quick_isolation.bats
python3 -m pytest tests/unit/test_iteration_plan_path_param.py -q
bash /tmp/opencode/qc_probe17.sh      # AC-17 第三子情形
bash /tmp/opencode/qc_probeA.sh       # AC-12 状态字段
bash /tmp/opencode/qc_probeB.sh       # AC-14 重名 scenario
./test.sh --gates && ./test.sh --quick
rddf rdd-verify                       # 期望 state=failed
```
