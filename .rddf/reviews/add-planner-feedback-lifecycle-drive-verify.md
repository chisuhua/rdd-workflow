# 验收报告 — add-planner-feedback-lifecycle-drive

> 角色：build agent（主会话 general，门控按 general 执行；P2/P3 走 `rdd-builder` skill 增强层）
> 实现分支：`openspec/add-planner-feedback-lifecycle-drive`（tip `cda0beeb`）
> worktree：`.rddf/wt/add-planner-feedback-lifecycle-drive`
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/add-planner-feedback-lifecycle-drive/proposal.md` 的 `## Acceptance` 段 —— **3 条**（AC-1 … AC-3）。用户本轮未追加验收条件；`design.md` §5 的 Verification 章与之一一对应（不含新判据）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（arch 环境检查必然可见，且真的跑到了）** | **pass** | 端到端两条（`test_env_check_prints_the_open_count` / `test_env_check_stays_silent_about_feedback_when_there_is_none`）：fixture 里复制真实 `arch_env_check.sh` + `env_checks.sh` + helper，PATH 放 `openspec` 桩（否则 `_check_openspec` 提前 return 1）与 `rddf` 桩（转发真实 CLI），**真跑 `run_arch_env_check`** ⇒ 2 条 open 时 stdout 含 `Planner:` 与 **`2 critical`**（且不含 `0 critical`）；删掉 `.planner-feedback.json` ⇒ stdout 含 `No planner feedback`、退出码未变。另 3 条 helper 层（`test_summary_reports_the_real_open_count` / `test_summary_reads_the_disk_state_at_call_time` / `test_without_the_state_file_the_summary_says_no_planner_feedback`）用**真实 CLI**（非桩）验证数字与「执行时刻读盘、不缓存」 |
| **AC-2（stage exit 可见且不改 handoff）** | **pass** | `test_stage_exit_prints_the_open_count`：fixture（`roadmap.md` + `recommended_route=complex` + `openspec/changes/chg-1`）真跑 `planner_stage_exit.sh` ⇒ stderr 含 `Planner feedback:` 与 `2 critical`，退出码 0。`test_stage_exit_keeps_the_handoff_keys_equal_to_the_schema`：产出 `.planner-handoff.json` 的**键集合 == `_lib/schemas/planner_handoff_schema.json` 的 properties 集合**（显式相等断言，11 键）。`test_stage_exit_prints_to_stderr_only`：调用行带 `>&2` |
| **AC-3（判别力自证）** | **pass** | **真实回退实验**：把 `arch_env_check.sh` 与 `planner_stage_exit.sh` 的两处 helper 调用块删除后重跑本文件 ⇒ 恰 **7 条**变红（`test_arch_env_check_calls_the_summary_helper` / `test_arch_env_check_helper_call_is_advisory_only` / `test_stage_exit_calls_the_summary_helper` / `test_stage_exit_prints_to_stderr_only` / `test_stage_exit_prints_the_open_count` / `test_env_check_prints_the_open_count` / `test_env_check_stays_silent_about_feedback_when_there_is_none`）；恢复后 17/17 绿 |

## 3. 全量验证

| 检查 | 结果 |
|---|---|
| `python3 -m pytest tests/unit/ -q` | **4108 passed · 4 skipped · 0 failed**（实施前基线 4091 / 4 ⇒ +17 条用例） |
| `./test.sh --gates` | **ALL PASSED**（隔离门 / ruff / mypy strict / doctor structural / markdown drift / ADR shape / openspec validate 175 项） |
| `openspec validate add-planner-feedback-lifecycle-drive --strict` | valid（随 `--gates` 的 `openspec validate --all` 一同验证：175 passed / 0 failed） |
| `shellcheck` 视角 | 新增 helper 里 `$CMD` 的不加引号展开已带 `# shellcheck disable=SC2086` 与理由注释 |

## 4. 实施期发现与处置

1. **`<<<` 与 `local` 的陷阱（未踩但绕开）**：`planner_stage_exit.sh` 是 `set -euo pipefail` ⇒ 若把「取 package root」写成 `[ -n "$_pkg" ] && _summary=...`，`_pkg` 为空时该行返回 1 会成为最后一条命令 ⇒ 整个脚本退出。实现里改成 `if [ -n "$_pkg" ]; then ... fi`。
2. **helper 的可达性（设计 D-1 的同一条病）**：`arch_env_check.sh` 里其它 `_lib` 脚本都是「项目内优先 + `resolve_rdd_lib_dir` 回退」，所以 helper 也走同一解析；只写 `$PROJECT_ROOT/_lib/...` 在全局安装（spoke）场景会恒静默 —— 与 design 否决「直接 import `_lib`」的理由同形。
3. **AC-1 的端到端测试需要两个桩**：`_check_openspec` 在缺 openspec CLI 时 `return 1` ⇒ 摘要行根本到不了；故 fixture 里放 `openspec` 桩（只为 `--version`）与 `rddf` 桩（转发真实 CLI，保证数字真实）。这不是 mock 掉被测逻辑 —— 被测的两处（env check 与 helper）都是真跑的。
4. **`RDDF_ARCH_STATUS_CMD` 用字符串命令**：默认 `rddf arch status` 是两个词 ⇒ 必须不加引号展开（`SC2086`），否则整串被当成一个可执行文件名。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / FIXME / 半截实现 | 无（新增 helper 与测试内无 TODO；两处接线的注释写明边界） |
| 调试日志 | 无（`echo` 到 stderr 的双根 skip 消息是**契约行为**，由 `test_helper_skips_in_dual_root_repo` 断言） |
| 被 skip 的测试 | 无（17 条全部实际执行；端到端用例不依赖真实仓库状态） |
| 未替换的 mock | 两个桩只替代**环境依赖**（openspec CLI / rddf 入口），被断言的逻辑链全为真实代码 |
| 临时 fallback | 无。`|| true` 是 fail-open 契约（AC-1 的「退出码不变」），不是遗留 |
| 范围外未处理 | 双根仓支持（backlog `planner-feedback-state-root-dual-root`）· 阻断门（`planner-feedback-gating-policy`）· handoff 里带上计数（`planner-feedback-in-handoff`）—— 均按 proposal 的边界明写「不做」 |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 3/3 AC 通过，无返工。
- 判定文件：`.rddf/state/verifier/.ac-verdict-add-planner-feedback-lifecycle-drive.json`（`codebase_commit = cda0beeb`，verdict 3 条全 pass，`validate_verdict_completeness` ⇒ complete；已写入 **worktree（gate root）与主仓（state root）** 两处）。

## 7. 下一步

P3 归档（`phase3_archive.sh`）：先主仓 `git merge --no-ff openspec/<change>` ⇒ `openspec archive` ⇒ 分支/worktree 清理 ⇒ `rddf migrate-improvement-status --apply`。
