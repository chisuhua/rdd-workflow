# 验收报告 — fix-cli-dispatcher-env-project-root

> 实现分支：`openspec/fix-cli-dispatcher-env-project-root`（tip `a8516c2e`）
> worktree：`.rddf/wt/fix-cli-dispatcher-env-project-root`
> 已用轮次：**1**（预算 3）
> 审查记录：metis 1 轮（2026-12-16，见 improvement `## metis 结论`）

## 1. 判据来源

`openspec/changes/fix-cli-dispatcher-env-project-root/proposal.md` 的 `## Acceptance` 段 —— **7 条**（AC-1 … AC-7），与 improvement `## Acceptance` 同文本。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（复现转绿）** | **pass** | 非 git cwd（`/tmp/opencode/probe`）执行 `RDDF_PROJECT_ROOT=<repo> rddf guide` ⇒ 输出项目状态扫描（建议 rdd-builder）、**无** `not a rdd-workflow project`、rc=0；`test_env_root_wins_over_cwd` 断言同结果 |
| **AC-2（单一解析 + 归一化）** | **pass** | `_lib/cli/__main__.py:209-223`：`raw=(env or '').strip()` → 非空 `abspath(expanduser(raw))`，否则 `resolve_project_root()`；同一 `project_root` 用于 `state_dir` 检查与 `os.environ["RDDF_PROJECT_ROOT"]=project_root`；`grep setdefault` 0 命中；8 用例覆盖 `""`/空白/`.`/尾斜杠/`~` + handler 同 env |
| **AC-3（优先级与回归）** | **pass** | 新测试 8 passed（env A + cwd B 用 A；unset → resolver；归一化矩阵）；六个既有测试文件 281 passed（含 `test_resolve_project_root_contract_python.py`） |
| **AC-4（测试隔离 + 回归门）** | **pass** | `tests/conftest.py` 加 autouse fixture `_restore_rddf_project_root`（快照/恢复 env）；`./test.sh --gates` ALL PASSED；指定五测试文件全绿 |
| **AC-5（非目标不变）** | **pass** | `git show a8516c2e -- _lib/cli/__main__.py`：`_NO_STATE_CHECK` 集合未改；`test_cli_all_subcommands.py` / `test_cli_routing.py` 全绿 |
| **AC-6（契约/文档同步）** | **pass** | YAML `schema_version: 2` + `last_updated: 2026-12-16` + `layer_specific.python_cli` 重写；两处测试 docstring 的 `:203` 引用 0 命中 |
| **AC-7（邻项文档化）** | **pass** | improvement Out of Scope「邻项已知、不动 + 理由」表在位（4 邻项 + spec/ADR 处置） |

## 3. 全量验证

- `./test.sh --gates`（worktree）⇒ ALL PASSED
- pytest 相关集（6 文件）⇒ 281 passed；新测试文件 8 passed
- `RDDF_PROJECT_ROOT=<real> rddf guide`（非 git cwd）⇒ 正常输出

## 4. 实施期注记

- env 归一化定案：`strip` → 空/空白视同未设 → `os.path.abspath(os.path.expanduser(raw))`；**不做** git/worktree 归一化（显式覆盖原样采用）。
- `os.environ["RDDF_PROJECT_ROOT"] = project_root` 取代 `setdefault`；外部非空 env 时新解析值就等于外部值 ⇒ 赋值 no-op，`test_main_setdefault` 语义仍成立。
- `_is_in_worktree()` 仍按 cwd（已知偏差，已在 improvement 写明）；spec 未改（resolver 语义未动，其 requirement 仍真）。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 调试日志 / skip / mock | 无 |
| 范围外 | `rdd_arch_cmd` / `planner_cmd` 的 `--project-root`、`<sub> --help` 截断、`version` 静默 exit 0、`init` 不在 `_NO_STATE_CHECK`、ADR-0066:49 措辞 —— 已记 Out of Scope / follow-up |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 7/7 AC pass
- 判定文件：`.rddf/state/verifier/.ac-verdict-fix-cli-dispatcher-env-project-root.json`（`codebase_commit = a8516c2e`）
