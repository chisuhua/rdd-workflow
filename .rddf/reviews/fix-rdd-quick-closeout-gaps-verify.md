# fix-rdd-quick-closeout-gaps — 验收报告（verifier，第 2 轮）

- **判据来源**：`openspec/changes/fix-rdd-quick-closeout-gaps/proposal.md` 的 `## Acceptance`（`parse_acs` 实数 21）
- **被验对象**：分支 `openspec/fix-rdd-quick-closeout-gaps` tip `2f99a705`（verdict cache 的 `codebase_commit` 即此 sha）
- **判定**：**21 pass / 0 fail / 0 partial** ⇒ 可归档
- **已用轮次**：2（上限 3）
- **第 1 轮报告**（18 pass / 3 fail）已被本文件取代，原文保留在提交 `2f99a705` 之前的版本里

## 第 1 轮三条 fail 的复验

| AC | 第 1 轮问题 | 本轮取证 | 判定 |
|---|---|---|---|
| AC-3 | 升级路径无写入方（全仓无代码写 `dispatch_quick_outcome=escalated`） | probe C：`--outcome escalated` ⇒ exit 0、handoff=`escalated`、`iteration.json` sha256 前后一致、status 仍 `in_progress`、无归档目录；`--outcome completed` ⇒ exit 2（拒绝伪造）。第 25/26/27 条用例同时锁定「无 handoff 不建文件」 | pass |
| AC-12 | 索引迁移成功但 improvement 文件 `状态:` 未更新 | probe A：`.rddf/improvements/demo.md` 变为 `状态: "✅ **已完成并归档**（2026-12-09 归档） · 原记录：待审查"`，索引行同时进「已实施」段；第 28 条用例锁定 | pass |
| AC-17 | 「已归档 + 账本无条目 + 无 handoff」时 exit 0 并写入 | probe 17：exit 2，`iteration.json` sha256 前后一致，未创建 `.rddf/state/builder/`；第 29 条用例锁定 | pass |

## 逐条判决（21 条）

| AC | 判定 | 证据 |
|---|---|---|
| AC-1 | pass | `test_quick_closeout.bats:10`（false 态不写 `archive_commit_sha`）+ `:22`（true 态 = 归档提交） |
| AC-2 | pass | `:10` —— `awaiting_builder` / `proposals_ready` 均无 demo |
| AC-3 | pass | probe C + `:25`/`:26`/`:27` |
| AC-4 | pass | `pytest tests/unit/test_iteration_plan_path_param.py → 5 passed`；`:10` 端到端 |
| AC-5 | pass | `:11`（mode (b) 零写）；`grep roadmap-state\|.rddf/wt\|sessions.json _lib/quick_closeout.sh → 0` |
| AC-6 | pass | `bats test_rdd_quick_isolation.bats → 2 ok`（两个 sha256 锁） |
| AC-7 | pass | `:6`（handoff 来源）+ `:7`（磁盘事实来源） |
| AC-8 | pass | `:15`（archive 调用计数 / iteration mtime / 目录数） |
| AC-9 | pass | `:13`/`:14` + `:1`/`:2`（cleanup 的 `unverified` 值） |
| AC-10 | pass | `grep -rn 'iteration.json\|planner-handoff\|update_builder_handoff\|sync_iteration' skills/rdd-quick/ → 0` |
| AC-11 | pass | 调用点 2/3/5/2/2 与第 1 轮一致；新步骤 `improvement-status` 只调 `apply_terminal_status`（`:176`/`:188`），不引入第二套账本写盘 |
| AC-12 | pass | probe A + `:28` |
| AC-13 | pass | probe A（false 态 HEAD 未动）+ `:22`（true 态前进） |
| AC-14 | pass | probe B（重名 Scenario ⇒ exit 2、`openspec` 未被调用、无归档目录）+ `:12`/`:13` |
| AC-15 | pass | `bats test_rdd_quick.bats → 29 ok`；`SKILL.md` 的 escalation 口径已改为「只写回执、不跑 finalize」 |
| AC-16 | pass | `:16`/`:17`（两个断点重跑收敛）+ `:14`（失败审计恰好一行） |
| AC-17 | pass | probe 17 + `:9`/`:20`/`:29` |
| AC-18 | pass | `:18` |
| AC-19 | pass | `:19`（SKIP_* 不继承）、`:23`（`RDDF_QUICK_CLOSEOUT_SKIP=cleanup` + 审计）、`:24`（拼错 ⇒ 2 零写） |
| AC-20 | pass | `:21` |
| AC-21 | pass | 本轮独立复跑：`./test.sh --gates → ALL PASSED`、`./test.sh --quick → ALL PASSED`、`check_test_isolation.sh → 无违规` |

## 实现期额外发现（本轮新增，供后续参考）

- **`_rewrite_front_matter` 的多行 plain scalar 缺陷**：旧实现只替换 `状态:` 的首个物理行，
  续行（`  阻塞已解）`）会悬空，front matter 随即解析失败。本轮在 `apply_terminal_status`
  落地前修掉了，并加了一条专门的多行回归用例；批量命令 `rddf migrate-improvement-status`
  走同一条路径，一并受益。
- **`rddf feedback add` 会重排 front matter**：追加 `revision_count` / `last_feedback_*` 时
  会把长值（`来源:`）重新折行。这是工具既有行为，不影响 YAML 语义。

## 遗留清扫（本次范围）

- 新增/改动文件内无 TODO / FIXME / 注释掉的代码 / 调试日志。
- `RDDF_QUICK_CLOSEOUT_FAULT` 是显式声明的测试钩子（AC-16 要求断点可测），保留合理。
- 无 skip 的测试：新增 bats 29 条 + 相关单测全部在跑。
- **仍不在本稿**：`cleanup_context.sh:63-64` 的非 schema 审计行（Out of Scope）；`_lib/archive.sh:1526-1529` 在 iteration 缺失时静默 return 0 的既有行为（收口侧用前置守卫绕开，未改库）；loop 双根（已拆 `fix-loop-arch-handoff-state-root`）。

## 复现命令

```bash
bats tests/integration/test_quick_closeout.bats
bats tests/integration/test_rdd_quick.bats tests/integration/test_rdd_quick_isolation.bats
python3 -m pytest tests/unit/test_cli_migrate_improvement_status.py tests/unit/test_iteration_plan_path_param.py -q
bash /tmp/opencode/qc_probeC.sh     # AC-3 升级路径
bash /tmp/opencode/qc_probeA.sh     # AC-12 状态写回
bash /tmp/opencode/qc_probe17.sh    # AC-17 第三守卫
bash /tmp/opencode/qc_probeB.sh     # AC-14 重名 scenario
./test.sh --gates && ./test.sh --quick
rddf rdd-verify                      # 期望 state=passed
```
