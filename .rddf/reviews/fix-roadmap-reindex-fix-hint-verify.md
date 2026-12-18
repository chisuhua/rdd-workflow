# 验收报告 — fix-roadmap-reindex-fix-hint

> 实现分支：`openspec/fix-roadmap-reindex-fix-hint`（tip `039996e2`）
> worktree：`.rddf/wt/fix-roadmap-reindex-fix-hint`
> 执行模式：worktree（`files=6>2`）
> 已用轮次：**1**（预算 3）
> 判定文件：`.rddf/state/verifier/.ac-verdict-fix-roadmap-reindex-fix-hint.json`（`codebase_commit = 039996e2`）
> 审查记录：metis 1 轮（planner 批准阶段，见 improvement `## metis 结论`）

## 1. 判据来源

`openspec/changes/fix-roadmap-reindex-fix-hint/proposal.md` 的 `## Acceptance` 段 —— **5 条**（AC-1 … AC-5）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（CLI 接线可执行）** | **pass** | 修复前 `bats tests/integration/test_roadmap_refresh_fragments_cli.bats` ⇒ 6 RED；修复后 6/6 ok：`--help` 列出 `refresh-fragments`、`refresh-fragments --help` exit 0、`--refresh-fragments --help` exit 0；脚本头 usage 与真实命令一致（两种形式均可） |
| **AC-2（4 处 fix_hint 指向真实命令）** | **pass** | `roadmap_feature_check.py`（2 处）、`roadmap_phases_check.py`、`_lib/roadmap_md_integrity.py` 均含 `rddf roadmap refresh-fragments`；无 `--reindex` / `re-fragment-index` |
| **AC-3（grep 口径）** | **pass** | `grep -rn 'rddf roadmap --reindex' _lib skills/rdd-doctor/scripts/checks` ⇒ 0 行；白名单与 improvement 一致 |
| **AC-4（回环）** | **pass** | drift 夹具 → `rddf roadmap refresh-fragments` → `roadmap_feature_check` / `roadmap_phases_check` 的 index-drift findings 为空 |
| **AC-5（门）** | **pass** | `./test.sh --gates` ALL PASSED（openspec validate 175/175）；`./test.sh --full --regression`（worktree）ALL PASSED（未评估 0 / 已知失败 4 / **新增失败 0**；unit 4270 passed / 5 skipped；integration 201 passed）；相关既有测试 22+37 passed、bats 16/16 |

## 3. 全量验证

- worktree `./test.sh --gates` ⇒ ALL PASSED
- worktree `BATS_TIMEOUT=300 BATS_TIMEOUT_RETRY=300 ./test.sh --full --regression` ⇒ ALL PASSED（0 新增失败）
- `bats tests/integration/test_roadmap_refresh_fragments_cli.bats` ⇒ 6/6 ok

## 4. 实施期注记

- CLI 接线在 `_lib/cli/roadmap_cmd.py`：`_SUBCOMMAND_MAP["refresh-fragments"]`、`--refresh-fragments` 顶层 flag（同 `--update-agent-md` 先例）、`_help_text()`。
- 实施期首次 commit 被 commit-gate 拒于已知 flaky 性能断言（`test_detectors.py:143` 3043ms > 3000ms，机器负载抖动），重试后通过；非本 change 引入。
- 范围外未动：`rddf roadmap init` / `advance`（`另案（backlog：roadmap-subcommand-surface-drift）`）；`_lib/roadmap_state_wrapper.py` 死代码（`另案（backlog：roadmap-state-wrapper-dead-duplicate-code）`）。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 | 无 |
| 临时调试日志 / print | 无新增 |
| 被 skip 的测试 / 未替换的 mock | 无新增 skip/mock |
| 临时 fallback | 无 |
| 范围外 | 检测逻辑 / 其它 hint / `init`/`advance` 接线 / 死代码清理均未动 |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 5/5 AC pass
