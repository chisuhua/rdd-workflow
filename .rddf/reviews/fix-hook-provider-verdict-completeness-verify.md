# 验收报告 — fix-hook-provider-verdict-completeness

> 实现分支：`openspec/fix-hook-provider-verdict-completeness`（tip `2603c335`）
> worktree：`.rddf/wt/fix-hook-provider-verdict-completeness`
> 执行模式：worktree（`files=3>2 AND tasks=5>3`）
> 已用轮次：**1**（预算 3）
> 判定文件：`.rddf/state/verifier/.ac-verdict-fix-hook-provider-verdict-completeness.json`（`codebase_commit = 2603c33522d3369ac0d7834fdbce50a040b28a09`）
> 审查记录：metis 1 轮（planner 批准阶段，见 improvement `## metis 结论`）

## 1. 判据来源

`openspec/changes/fix-hook-provider-verdict-completeness/proposal.md` 的 `## Acceptance` 段 —— **11 条**（AC-1 … AC-11）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（hook 成功路径逐 AC verdict）** | **pass** | `bats tests/integration/test_rdd_verifier_hook_provider.bats` ok 1（exit 0 → rc 0、cache 落盘、`ac_id == ['AC-1','AC-2']`、全 pass）；`pytest tests/unit/test_rdd_verify_cmd.py::test_hook_runner_exit_0_maps_to_passed` passed（`failed_acs == []`） |
| **AC-2（hook 失败路径）** | **pass** | bats ok 2（exit 1 → rc 1、cache 落盘、`failed_acs == ['AC-1','AC-2']`）；`test_hook_runner_exit_1_maps_to_failed` passed（`validate_verdict_items` 无 problems ⇒ reasoning 含 `GAP_KEYWORDS` `missing`） |
| **AC-3（hook error 路径）** | **pass** | bats ok 3（exit 2 → rc 3、cache 文件不存在）；`test_hook_runner_timeout_maps_to_error` passed（monkeypatch `subprocess.run` 抛 `TimeoutExpired` → exit_code 3 / verdict []） |
| **AC-4（verdict 满足既有契约 · 单测级）** | **pass** | `test_hook_runner_exit_0_maps_to_passed` 断言 `validate_verdict_items(...)[1] == []` 与 `validate_verdict_completeness(verdict, parse_acs(proposal))[1] == []`；`test_hook_runner_table_style_ac_ids_preserved` 断言 table 跳号 `['AC-2','AC-4']`；`grep -rn 'hook-ch-test\|hook-<change>' _lib/ tests/` 0 行 |
| **AC-5（0-AC 不回归 D7）** | **pass** | bats ok 5（0-AC → rc 0、无 cache）；`test_run_one_change_hook_zero_ac_exit1_is_pending` passed（0-AC + exit 1 → state pending、无 cache） |
| **AC-6（skipped 不误判）** | **pass** | bats ok 4（missing hook + AC → rc 0、无 cache）；`test_hook_runner_missing_script_returns_skipped`（exit_code 2）+ `test_run_one_change_hook_skipped_with_ac_is_pending`（state pending、archive_ready False）passed |
| **AC-7（spec delta 与 docstring 同步）** | **pass** | `grep -c '^#### Scenario:' <delta> == 7`（7 个既有场景名全保留）；`openspec validate fix-hook-provider-verdict-completeness --strict` valid；归档后主 spec `openspec/specs/complete-project-yaml-config-gaps/spec.md` 已更新（commit `5a50f4e2`）；`_hook_runner` docstring 已改（`_lib/cli/rdd_verify_cmd.py:76-90`） |
| **AC-8（测试矩阵）** | **pass** | bats 8/8（带 AC exit 0/1/2 + 0-AC pending + skipped + path 白名单 + cache_key + default）；`pytest tests/unit/test_rdd_verify_cmd.py -q` 37 passed（含 timeout monkeypatch / proposal 缺失 / 0-AC+exit1 / table 跳号 / 第二次命中 cache 不重跑 hook） |
| **AC-9（hook 既有语义不回归）** | **pass** | bats ok 6/7/8（`HookPathError` 白名单 / `cache_key` 差异 / default-provider）；`test_hook_runner_path_outside_tools_raises` passed |
| **AC-10（默认 llm 路径无 diff）** | **pass** | `pytest tests/unit/test_rdd_verify_cmd.py tests/unit/test_rdd_verifier_protocol.py tests/unit/test_hook_runner.py -q` 104 passed；`git show --stat a1ddf03e` 只改 `_hook_runner` + 两个测试文件 |
| **AC-11（门）** | **pass** | bats 8/8；`pytest ... -q` 104 passed（含 `test_generate_full_proposal_corpus.py`）；worktree `./test.sh --gates` ⇒ ALL PASSED（openspec validate --all 182 passed） |

## 3. 全量验证（worktree `./test.sh --full --regression`）

- 结果：`❌ FAILURES DETECTED (2 step(s) failed)`，两项**均为环境/既有问题，非本 change 回归**：
  1. `tests/unit/test_event_log.py::test_query_10k_events_within_cpu_budget`（CPU 320.4ms > 250ms 预算）
     —— 根因：`test.sh::_coverage_args` 在进程替换子壳里 `export COVERAGE_FILE`，导出**不回流**到
     `run_pytest_unit` 进程 ⇒ 带 `--cov` 时 `COVERAGE_FILE` 为空 ⇒ 预算仍取 0.250s 而覆盖插桩额外 CPU。
     **主仓 master 同命令复现**（`python3 -m pytest tests/unit/test_event_log.py --cov=_lib` ⇒ 331.7ms 红；无 `--cov` ⇒ 9 passed）⇒ 既有缺陷，与本 change 无关。
  2. `coverage baseline gate` 11 个文件 below floor —— 根因：worktree 内 `.rddf/state/` 被 gitignore
     ⇒ `tests/unit/test_planner_feedback_kind_checks.py::test_repo_level_properties_hold` 被 skip
     （`real repo state absent (gitignored in a worktree)`）⇒ 该文件覆盖度在 worktree 下偏低。
     **主仓跑 `check_coverage_baseline.py` ⇒ `310 files OK`** ⇒ worktree 模式产物，非本 change 回归。
- 结论：**新增失败 0**（相对于 master 同口径），全量门的两项红均为既有/环境问题，不阻塞归档（已如实登记）。

## 4. 实施期注记

- 实现改动仅 `_lib/cli/rdd_verify_cmd.py::_hook_runner`（+ docstring）与两个测试文件；`run_one_change` / 归档门判据 / `provider: llm` 路径未动。
- P2.5 用户显式选择 `1) merge`（HARD pause 未被代拍板）。
- 归档期（`openspec_tracked=false`）：先 merge 分支（`5169e38e`）再 `phase3_archive.sh`；主仓未跟踪的 `.rddf/plans/fix-hook-provider-verdict-completeness.md`（P1 写的主仓副本，与 worktree 内已提交版本有 checkbox 差异）按 merge 预检提示删除后合并。
- 全量门两项既有红（`test_event_log` COVERAGE_FILE 不回流 / worktree coverage skip）未在本次修复 → 见「遗留清扫」。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 | 无（`review-debt: found=0`） |
| 临时调试日志 / print | 无新增 |
| 被 skip 的测试 / 未替换的 mock | 无新增 skip/mock（既有 `test_repo_level_properties_hold` skip 属 worktree 常态） |
| 临时 fallback | 无 |
| 范围外 | 未修 `test.sh` COVERAGE_FILE 导出缺陷、未修 worktree coverage 基线问题（属既有环境缺陷，不在本 change scope） |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 11/11 AC pass
