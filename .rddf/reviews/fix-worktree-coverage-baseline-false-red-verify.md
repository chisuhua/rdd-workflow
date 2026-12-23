# 验收报告 — fix-worktree-coverage-baseline-false-red

> 实现分支：`openspec/fix-worktree-coverage-baseline-false-red`（tip `4e7a52c7`）
> worktree：`.rddf/wt/fix-worktree-coverage-baseline-false-red`
> 执行模式：worktree
> 已用轮次：**1**（预算 3）
> 判定文件：`.rddf/state/verifier/.ac-verdict-fix-worktree-coverage-baseline-false-red.json`（`codebase_commit = 4e7a52c72a4065a1680a4917c722fe1f0e9f1f7f`）
> 审查记录：metis 1 轮（planner 批准阶段，见 improvement `## metis 结论`）

## 1. 判据来源

`openspec/changes/fix-worktree-coverage-baseline-false-red/proposal.md` 的 `## Acceptance` 段 —— **6 条**（AC-1 … AC-6）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（worktree 不假红）** | **pass** | 真 `git init` + `git worktree add` 夹具（`test_real_git_worktree_is_advisory`，worktree 内 below-floor `coverage.json`、`CI` 未设）⇒ exit 0 + stderr 含 `linked worktree` / `ratchet not verified here`；worktree 内 `./test.sh --full --regression` ⇒ ✅ ALL PASSED（unit 4362 passed / 6 skipped、integration 184 passed），coverage step 输出 `⚠️ coverage baseline gate: linked worktree — ratchet not verified here (run ./test.sh --python in the main repo)` + `✅ coverage baseline gate OK` |
| **AC-2（fail-closed / 主仓与 CI 仍严格）** | **pass** | ① `test_main_repo_below_floor_still_strict`（判据 False ⇒ exit 1）；② `test_main_repo_missing_coverage_still_strict`（缺 `coverage.json` ⇒ exit 1）；③ `test_linked_worktree_ci_still_strict`（判据 True + `CI=1` ⇒ exit 1）；④ `test_git_unavailable_is_strict` / `test_git_timeout_is_strict` / `test_submodule_short_circuit_is_strict` ⇒ `_is_linked_worktree` 返回 False（严格） |
| **AC-3（不靠降阈值）** | **pass** | `git diff --stat master -- tests/KNOWN_COVERAGE.txt` 空；`4e7a52c7` 提交只含 `AGENTS.md` / `tests/scripts/check_coverage_baseline.py` / `tests/unit/test_coverage_baseline_gate.py` / `tests/unit/test_event_log.py` / `.rddf/plans/…` |
| **AC-4（守卫测试）** | **pass** | `pytest tests/unit/test_coverage_baseline_gate.py -q` ⇒ 18 passed（新增 8 例）；临时删掉 `main()` advisory 分支 ⇒ 2 failed（`test_linked_worktree_advisory_exits_0_with_notice` / `test_real_git_worktree_is_advisory`）、14 passed，恢复后 18 passed |
| **AC-5（文档同步）** | **pass** | `AGENTS.md:85` 含「`- **worktree 模式**：linked worktree 下 \`coverage baseline gate\` 为 advisory（stderr 提示 \`linked worktree\` / \`ratchet not verified here\`）；棘轮由主仓 / CI 验证（\`CI\` 存在时 worktree 也严格）`」；`4e7a52c7` 中 AGENTS.md +1 行 |
| **AC-6（门）** | **pass** | `pytest tests/unit/test_coverage_baseline_gate.py tests/unit/test_generate_full_proposal_corpus.py -q` ⇒ 20 passed（master 合并后）；`./test.sh --gates` ⇒ ALL PASSED（worktree 与 master）；主仓 `python3 tests/scripts/check_coverage_baseline.py` ⇒ `310 files OK`；improvement 正文未改 ⇒ 快照无需刷新 |

## 3. 全量验证（worktree `./test.sh --full --regression`，归档前门）

- ✅ ALL PASSED（最终轮）：pytest unit 4362 passed / 6 skipped；pytest integration 184 passed；bats recursive + 回归基线对比无新增失败；coverage step 为 advisory（exit 0）。
- 首轮曾 1 failed：`tests/unit/test_event_log.py::test_perf_budget_still_catches_a_slow_query`（`DID NOT RAISE`）—— **由 change 1 的语义生效暴露的既有韧性缺陷**（非 change 2 改动引入）：`COVERAGE_FILE` 现在真正生效 ⇒ `_QUERY_CPU_BUDGET_S` 从 0.25s 变 1.0s，而该测试固定 10× `json.loads` 注入（实测 ~0.4s）低于 1.0s。处置：注入倍数随预算缩放（`extra_loads = 10 if _QUERY_CPU_BUDGET_S < 0.5 else 40`）。

## 4. 实施期注记

- 改动：`tests/scripts/check_coverage_baseline.py`（`_is_linked_worktree` + `WORKTREE_NOTICE` + `main()` advisory 分支）、`tests/unit/test_coverage_baseline_gate.py`（+8 用例）、`AGENTS.md`（+1 句）；**额外** `tests/unit/test_event_log.py`（慢查询注入倍数随预算缩放，让全量回归门绿）；`.openspec.yaml`（`skip_specs: true`）。
- 判据与 `_lib/cli/__main__.py::_is_in_worktree` 同口径：先 `--show-superproject-working-tree`（非空 ⇒ False / 子模块短路 ADR-0033），再比 `--git-common-dir` 与 `--git-dir`（相对路径按 `root` 归一，避免依赖进程 cwd）；git 不可用 / 超时 / 非零退出 ⇒ False。
- 不写 `.bypass-audit.jsonl`（advisory 是常态模式），改 stderr 可见提示 + AGENTS.md + 单测断言 token。
- P2.5 用户显式选择 `1) merge`（HARD pause 未被代拍板）。
- 归档期（`openspec_tracked=false`）：先删主仓未跟踪 `.rddf/plans/fix-worktree-coverage-baseline-false-red.md`（worktree 副本已随分支提交），再 `git merge --no-ff openspec/fix-worktree-coverage-baseline-false-red` 合入 master，然后重跑 `phase3_archive.sh`。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 | 无（`review-debt: found=0`） |
| 临时调试日志 / print | 无新增 |
| 被 skip 的测试 / 未替换的 mock | 无新增 skip/mock |
| 临时 fallback | 无 |
| 范围外 | 未改 `KNOWN_COVERAGE.txt`、未改 CI workflow、未改 `test_planner_feedback_kind_checks.py` / `test_planner_feedback_schema.py` 的 skip 条件、未改 `_lib/cli/__main__.py::_is_in_worktree`（仅复用其口径） |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 6/6 AC pass
