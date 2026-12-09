# fix-rdd-quick-closeout-gaps — 验收报告

- **判据来源**：`openspec/changes/fix-rdd-quick-closeout-gaps/proposal.md` 的 `## Acceptance`（21 条，由 ADR-0067 的 V-1..V-12 + 本次补充的 AC-13..AC-21 组成）
- **实现锚点**：本分支 `openspec/fix-rdd-quick-closeout-gaps` 的工作树（提交前）
- **判定**：**21 pass / 0 fail / 0 partial**（AC 条数 21；测试条数 24）
- **已用轮次**：1
- **验收方式**：本地验收（`rdd-verifier` skill 的前置「P3 archive gate 已触发」未满足 ⇒ 走文献 1–5 步）

## 逐条判决

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1** iteration `status=archived`；`archive_commit_sha` 两态 | pass | `test_quick_closeout.bats` 第 10 条（tracked=false ⇒ 不新增该字段）与第 22 条（tracked=true ⇒ 取归档提交 sha）。两态分别断言，非「非空即可」 |
| **AC-2** planner-handoff 两名单均移除 | pass | 第 10 条：`awaiting_builder`/`proposals_ready` 都不含 demo（`prune_change_from_handoff` 的「不允许半剪枝」契约） |
| **AC-3** `dispatch_quick_outcome` 唯一写入方；完成前提是记账成功 | pass | 静态：`grep "dispatch_quick_outcome="` 全仓**只有** `_lib/quick_closeout.sh:163`（`_lib/builder_handoff.py:50` 是形参默认值，不是调用）。动态：第 10 条完成路径写 `completed`；第 14 条记账失败写 `unverified`；第 20 条 escalated 记录阻止 `--assume-mode-a` |
| **AC-4** `plan_path` 指向 `quick-*.md`、覆盖既有值 | pass | `tests/unit/test_iteration_plan_path_param.py` 5 条：不传保持旧约定 / 传参覆盖既有 `.rddf/plans/demo.md` / 传参且字段缺失时写入。第 10 条断言端到端值 |
| **AC-5** mode (b) 零写（含 `builder/*.json`） | pass | 第 11 条：mode (b) 后 `iteration.json` 不存在、`.rddf/state/builder/` 不存在（`update_builder_handoff` 不会凭空建文件） |
| **AC-6** ADR-0047 D8 四个 sha256 不变 | pass | `test_rdd_quick_isolation.bats` 2 条（`_lib/archive.sh` / `rdd-planner/SKILL.md` role 块）—— 两条都绿 |
| **AC-7** 删 context 后仍判 mode (a) | pass | 第 6 条（builder-handoff 来源）与第 7 条（磁盘事实来源）分别在「无 context」前提下判定 mode-a |
| **AC-8** 幂等（不调 archive + 目录数 + mtime） | pass | 第 15 条：第二次运行 `openspec archive` 调用计数不变、`iteration.json` mtime 不变、归档目录数不变。**未**使用「二次归档守卫被复用」当判据（守卫是 warn-only） |
| **AC-9** 失败不静默 | pass | 第 13 条（`iteration.json` 缺失 ⇒ exit 3 + `quick closeout failed:` + 一行 `unverified`）；第 14 条（记账失败 ⇒ `partial` + exit 3 + builder-handoff `unverified` + 一行审计）；`cleanup_context --reason unverified` 两条（第 1、2） |
| **AC-10** 归属判据 | pass | 静态：`grep -rn "iteration.json\|planner-handoff\|update_builder_handoff\|sync_iteration" skills/rdd-quick/` ⇒ **0 命中**；收口入口 `_lib/quick_closeout.sh` 在 `_lib/` 侧；`grep "SKILLS_PARENT\|it_mod.post_archive" _lib/quick_closeout.sh` ⇒ 无桥副本（`mark_iteration_archived` 只在注释里被提及） |
| **AC-11** 步骤复用（逐调用点）+ collect_l2 同批 | pass | 静态：`archive_spec_preflight`(2)、`archive_gate_check`(3)、`post_archive_cleanup`(5)、`collect_l2_count_wrapper`(2)、`commit_archive_moves`(2) 均在脚本内被调用；直调 `sync_iteration_after_archive` / `prune_change_from_handoff` / `update_builder_handoff`（:`94`/`:111`/`:162`）。动态：第 12 条（0 AC 被 preflight 前拒）、第 15 条（二次归档守卫生效）、第 19 条（cleanup 真跑）、第 10 条（记账全链路）。**同批**：`collect_l2` 紧接 iteration 收口（`:8` 步内），不跨阶段 |
| **AC-12** improvement 迁移（fixture 可重复） | pass | 第 10 条 + 第 19 条：fixture 的 `demo` 在收口后被 `sweep_implemented_proposals` 从「已批准提案」移到「已实施」段。**不依赖** `fix-rdd-quick-ac-bridge` 的当前状态 |
| **AC-13** tracked 两态 | pass | 第 10 条（false ⇒ HEAD 不变、归档目录存在、无 `archive_commit_sha`）；第 22 条（true ⇒ HEAD 前进、`archive_commit_sha` 非空、提交不含无关文件） |
| **AC-14** delta 预检 + 0 AC + 文件缺失 | pass | 第 12 条（0 AC ⇒ exit 2 且**归档目录不产生**，不靠 tasks 门顺手拒）；第 13 条（`iteration.json` **文件**缺失 ⇒ exit 3，不是静默 0）；`openspec validate fix-rdd-quick-closeout-gaps --strict` 绿（delta 形态合法） |
| **AC-15** SKILL.md 断言 + isolation 注释 | pass | `test_rdd_quick.bats` 29 条全绿，含新增「delegates to the archive-side closeout entry」；既有两条（`generate_tasks_md.py` / `sync_ac_to_proposal.py`）**保留**未改；`test_rdd_quick_isolation.bats` 的理由注释已改为「skill 层不得直接调用」 |
| **AC-16** 断点恢复 | pass | 第 16 条（`before-cleanup` 中断 → 重跑收敛：status=archived、outcome=completed、归档目录唯一）；第 17 条（`after-cleanup` 同理） |
| **AC-17** `--assume-mode-a` 失败路径 | pass | 第 9 条（change 不存在 ⇒ exit 2 且零写）；第 20 条（有 escalated 记录且未归档 ⇒ exit 2） |
| **AC-18** 脏工作区守卫 | pass | 第 18 条（非白名单 staged ⇒ exit 2、`notes.txt` 被点名、归档目录不产生） |
| **AC-19** 逃生阀不继承 + 唯一逃生口 | pass | 第 19 条：设 `SKIP_POST_ARCHIVE_CLEANUP=yes` + `SKIP_ARCHIVE_AUTO_COMMIT=yes` 后，cleanup **仍执行**（improvement 被迁移），且输出不含 `SKIPPED`。第 23 条：`RDDF_QUICK_CLOSEOUT_SKIP=cleanup` ⇒ 该步被跳过（improvement 留在「已批准提案」）、stderr 与 `.rddf/state/.quick-closeout-audit.jsonl` 各一行审计、其余步骤照跑、exit 0。第 24 条：步骤名拼错 ⇒ exit 2、零写、不产生审计文件 |
| **AC-20** worktree 拒绝 | pass | 第 21 条（root 为子目录 ⇒ exit 2 + `must run at the project root`） |
| **AC-21** 回归 | pass | `./test.sh --gates` ALL PASSED；`./test.sh --quick` **4063 passed / 2 skipped**；`check_test_isolation.sh` 通过 |

## 实现期发现（值得记录，已修）

1. **`archive_gate_check` 有两道验证门**，不是一道。只设 `SKIP_VERIFIER_CONTRACT=yes` 仍被 `verdict-cache AC 验证` 拒绝（`no valid verdict cache`）。mode (a) 的等价物（quick 的 P3）对两者都成立 ⇒ 两个变量都要设。这一点 ADR-0067 Decision 9 只说了「verifier contract 门」，实现时才发现还有第二道。
2. **`iteration.json` schema 非法不能当「记账失败」的注入方式** —— `store.load` 会备份并返回空文档，随后 `force_mark_archived` 从磁盘事实重建条目，收口**成功**。改用显式故障注入（`RDDF_QUICK_CLOSEOUT_FAULT`）。
3. **`archive_change` 的顺序是 `commit_archive_moves` 先于记账**，否则 `archive_commit_sha` 会取到实现提交而不是归档提交。初版写反了，按 `_lib/archive.sh:1376-1381` 的顺序修正。
4. **`sweep_implemented_proposals` 由 `post_archive_cleanup.sh` 自己 source `state.sh`** —— closeout 不必额外 source，但要知道这个依赖存在。
5. **AC-19 的括号不是修饰语**：「`RDDF_QUICK_CLOSEOUT_SKIP=<step>` 是唯一逃生口，且写审计」是 AC 正文的一部分。首版只实现了「不继承」，逃生口留成 `TODO`；遗留清扫时才发现。现已补齐（见第 23/24 条测试），审计落 `.rddf/state/.quick-closeout-audit.jsonl` —— 不用 `.quick-history.jsonl`，因为它的 schema `additionalProperties` 不容纳步骤级记录（`cleanup_context.sh:63-64` 往那里写非 schema 行是既存缺陷，不复制）。
6. **sourced 库不能设 shell 选项**：首版顶层写了 `set -uo pipefail`，会污染 source 它的调用方 shell（`post_archive_cleanup.sh` 同样不设）。已移除，改为对每个外部变量 `${x:-}` 取值。

## 遗留清扫（本次范围内）

- 无 TODO / FIXME / 注释掉的代码 / 临时调试日志。
- **故障注入**（`RDDF_QUICK_CLOSEOUT_FAULT`）保留在实现里 —— 它是**测试用钩子**，三处 case 都在注释里标明「仅测试用」；生产不设该变量即无效。**这是本次的显式决定**（AC-16 要求断点恢复可测，没有注入点就只能靠物理中断）。
- **无 skip 的测试**；新增 bats 24 条 + 单测 5 条全部在跑。
- 未动锁文件（`_lib/archive.sh` / `select_worktree.sh` / `tasks_writeback.sh`）。
- **已知不在本稿**：`cleanup_context.sh:63-64` 写非 schema 审计行（Out of Scope，另案）；`_lib/gate.py:153` 单根调用（Out of Scope）；loop 双根（拆为 `fix-loop-arch-handoff-state-root`）。

## 复现命令

```bash
bats tests/integration/test_quick_closeout.bats
bats tests/integration/test_rdd_quick.bats tests/integration/test_rdd_quick_isolation.bats
python3 -m pytest tests/unit/test_iteration_plan_path_param.py -q
bash tests/scripts/check_test_isolation.sh
openspec validate fix-rdd-quick-closeout-gaps --strict
./test.sh --gates && ./test.sh --quick
```
