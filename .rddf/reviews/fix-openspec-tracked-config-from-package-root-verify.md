# 验收报告 — fix-openspec-tracked-config-from-package-root

> 实现分支：`openspec/fix-openspec-tracked-config-from-package-root`（tip `7d36270a`）
> worktree：`.rddf/wt/fix-openspec-tracked-config-from-package-root`
> 执行模式：worktree（`files=6>2`）
> 已用轮次：**1**（预算 3）
> 判定文件：`.rddf/state/verifier/.ac-verdict-fix-openspec-tracked-config-from-package-root.json`（`codebase_commit = 7d36270a`）
> 审查记录：metis 1 轮（planner 批准阶段，见 improvement `## metis 结论`）

## 1. 判据来源

`openspec/changes/fix-openspec-tracked-config-from-package-root/proposal.md` 的 `## Acceptance` 段 —— **5 条**（AC-1 … AC-5）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（6 点位逐点 · 判别性）** | **pass** | 修复前 `bats tests/integration/test_project_config_from_package_root.bats` ⇒ 6 用例 RED（`_check_gitignore` 报「反向不一致」、`parse_wave_mode` 输出 parallel、`discover_adr_pattern` 输出 `ADR-*.md`、`commit_archive_moves` 未 SKIPPED）；修复后 8/8 ok（负前置 `[ ! -f "$PROJ/_lib/project_config.sh" ]` 下各点位按 yaml 生效）；`phase3_archive.sh` 点位由 AC-3 source 断言 |
| **AC-2（固定 PROJECT_ROOT = 目标根）** | **pass** | `PROJECT_ROOT` 指向 other（yaml true）而 `main_root` 为 proj（yaml false）⇒ `commit_archive_moves` 仍按 main_root 读得 false 并 SKIPPED（HEAD 不变） |
| **AC-3（负前置 + 6 点位断言）** | **pass** | fixture 显式断言目标项目无 `_lib/`（文件与目录均无）；source 断言 5 文件含 `project_config.sh` 引用，且 `_lib/**` + `skills/rdd-builder/scripts` 无目标根 `_lib` 守卫残留 |
| **AC-4（形态 + 仓库自身不回归 + 默认值）** | **pass** | YAML bool `false` 与字符串 `"false"` 均 PROTECTED=yes；无 yaml ⇒ 默认 true（反向不一致 warning）；`test_archive_gate_tracked_false` / `test_archive_with_openspec_tracked_false` / `test_arch_env_check_extraction` 26/26；`pytest test_discover_arch_artifacts.py` 10 passed |
| **AC-5（门）** | **pass** | `./test.sh --gates` ALL PASSED（openspec validate 175/175）；`./test.sh --full --regression`（worktree）ALL PASSED（未评估 0 / 已知失败 4 / **新增失败 0**；unit 4270 passed / 5 skipped；integration 201 passed） |

## 3. 全量验证

- worktree `./test.sh --gates` ⇒ ALL PASSED
- worktree `BATS_TIMEOUT=300 BATS_TIMEOUT_RETRY=300 ./test.sh --full --regression` ⇒ ALL PASSED（首轮 1 条新增失败已修，见下）
- `bats tests/integration/test_project_config_from_package_root.bats` ⇒ 8/8 ok

## 4. 实施期注记

- 首轮全量回归暴露 1 条新增失败：`rdd-quick: _lib/archive.sh sha256 unchanged`（rdd-quick 隔离不变量锁）—— 本 change 改了 `_lib/archive.sh` 的配置读取定位，按先例重拍 `LOCKED_ARCHIVE_SH`（`53f6e6bb…`）+ 变更注记（门逻辑未动、rdd-quick 仍不直接调用该库），commit `7d36270a`；复验 + 重跑全量回归 0 新增失败。
- 6 点位定位方式：`_lib/*.sh` 用库自身目录 `dirname "${BASH_SOURCE[0]:-$0}"`（先例 `quick_closeout.sh:238`）；`phase3_archive.sh` 用 `$PKG_ROOT/_lib/project_config.sh`。
- `PROJECT_ROOT` 逐点固定（`$project_root` / `$_project_root` / `$main_root` / `$PROJECT_ROOT`）。
- `另案（backlog：project-config-cache-and-pyyaml-failure-semantics）` 与 `另案（backlog：resolve-rdd-lib-dir-tier-audit）` 未动，按 Out of Scope。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 | 无 |
| 临时调试日志 / print | 无新增 |
| 被 skip 的测试 / 未替换的 mock | 无新增 skip/mock |
| 临时 fallback | 无（既有默认值语义保留） |
| 范围外 | schema / 默认值语义 / 缓存与 PyYAML 失败语义 / `resolve_rdd_lib_dir` tier 顺序 / `quick_closeout.sh` 均未动 |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 5/5 AC pass
