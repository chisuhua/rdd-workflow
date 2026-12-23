# 验收报告 — fix-coverage-file-env-export-lost

> 实现分支：`openspec/fix-coverage-file-env-export-lost`（tip `263a4b0c`）
> 执行模式：lightweight（主仓分支）
> 已用轮次：**1**（预算 3）
> 判定文件：`.rddf/state/verifier/.ac-verdict-fix-coverage-file-env-export-lost.json`（`codebase_commit = 263a4b0ce9e793d7d43dc8860aaf660abce39b32`）
> 审查记录：metis 1 轮（planner 批准阶段，见 improvement `## metis 结论`）

## 1. 判据来源

`openspec/changes/fix-coverage-file-env-export-lost/proposal.md` 的 `## Acceptance` 段 —— **7 条**（AC-1 … AC-7）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（env 生效 + 落点）** | **pass** | `rm -f .coverage && ./test.sh --python` ⇒ ALL PASSED（unit 4358 passed / 2 skipped、integration 184 passed、coverage gate `310 files OK`）；`.rddf/state/.coverage` 存在（114688 B），仓库根 `.coverage` 不存在 |
| **AC-2（不跨次累积）** | **pass** | 预置根 `.coverage` 与 `.rddf/state/.coverage` 后执行 `_reset_coverage_state` ⇒ 三者（根 `.coverage` / `.rddf/state/.coverage` / `.rddf/state/coverage.json`）均被删（`rm -f` 确切文件名，非通配）；`--cov-append` 不再把上一次数据带进来 |
| **AC-3（event_log 预算口径生效）** | **pass** | `COVERAGE_FILE=.rddf/state/.coverage python3 -m pytest tests/unit/test_event_log.py -q --cov=_lib --cov-append --cov-report=` ⇒ 9 passed；无 `--cov` ⇒ 9 passed；裸带 `--cov` 且无 `COVERAGE_FILE` ⇒ FAILED（复现原缺陷） |
| **AC-4（CI 不变 + env 镜像守卫）** | **pass** | `git diff --stat master...HEAD -- .github/workflows/test.yml` 空（workflow 未改，`COVERAGE_FILE` step env 保留）；`tests/unit/test_ci_local_mirror.py` 18 passed（含第 4 层 `test_coverage_env_mirrors_ci_steps` + `test_coverage_args_has_no_export`） |
| **AC-5（守卫能红）** | **pass** | 临时把 `test.sh` 的 `export COVERAGE_FILE` 行注释 ⇒ `pytest tests/unit/test_ci_local_mirror.py -q` ⇒ 1 failed（`test_coverage_env_mirrors_ci_steps` AssertionError）/ 17 passed；恢复后 18 passed |
| **AC-6（非覆盖率路径不受影响）** | **pass** | `sha256sum .rddf/state/.coverage; ./test.sh --gates; sha256sum .rddf/state/.coverage` ⇒ 前后同 hash `2efa4e2e…`；`--gates` 后根 `.coverage` 仍不存在；`_coverage_begin` 仅在 full/python/unit/integration 4 个分支调用（gates/quick 分支无 `COVERAGE_COLLECT=1`） |
| **AC-7（门）** | **pass** | `python3 -m pytest tests/unit/test_coverage_baseline_gate.py tests/unit/test_ci_local_mirror.py -q` ⇒ 28 passed；`./test.sh --gates` ⇒ ALL PASSED；`python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q` ⇒ 2 passed |

## 3. 全量验证（`./test.sh --full --regression`，归档前门）

- ✅ ALL PASSED：pytest unit 4358 passed / 2 skipped；pytest integration 184 passed；coverage baseline gate `310 files OK`；bats recursive + 回归基线对比无新增失败。

## 4. 实施期注记

- 改动：`test.sh`（新增 `_coverage_begin()` 主 shell export + 4 处分支调用、`_coverage_args` 只打 4 个 flag、`_reset_coverage_state` 删根 `.coverage`）、`tests/unit/test_ci_local_mirror.py`（第 4 层 env 镜像 + `_coverage_args` 无 export 守卫）、`.openspec.yaml`（`skip_specs: true`）。
- **额外新增** `tests/unit/test_objective_lifecycle_check.py`（6 例确定性夹具）：首轮 `./test.sh --python` 时 coverage gate 报 `skills/rdd-doctor/scripts/checks/objective_lifecycle_check.py 69.4 < 72.2`。根因：该 checker 原先无单测、覆盖只靠真实仓库状态（12-22 15:14 结项 `objective-onboard-new-skill` 后 grace-exceeded 分支不再被覆盖），此前靠 `.coverage` 跨次累积假绿。补齐单测后该文件 94%（缺 26 号 `sys.path` 行 + 53 号不可达行）⇒ 满足 AC-1 的 `310 files OK`，属「让门转绿的最小必要修复」，未改 `KNOWN_COVERAGE.txt` 阈值。
- P2.5 用户显式选择 `1) merge`（HARD pause 未被代拍板）。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 | 无（`review-debt: found=0`） |
| 临时调试日志 / print | 无新增 |
| 被 skip 的测试 / 未替换的 mock | 无新增 skip/mock |
| 临时 fallback | 无 |
| 范围外 | 未改 CI workflow、未改 `KNOWN_COVERAGE.txt`、未修 worktree coverage 基线假红（另案 `fix-worktree-coverage-baseline-false-red`）、未修 `objective_lifecycle_check.py` 本身的覆盖口径（只补单测） |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 7/7 AC pass
