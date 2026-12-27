# add-worktree-context-parity-check — 验收报告

> 验收角色：verifier（主会话，role `general`）
> 验收对象：分支 `openspec/add-worktree-context-parity-check` 的 tip
> `0d019438`（已合入 master `3a809434`）
> 已用轮次：**1 / 3**（`RDDF_VERIFIER_MAX_LOOPS`）
> 记账落点：`.rddf/state/verifier/.ac-verdict-add-worktree-context-parity-check.json`
> （`schema_version: 3`、`verification_state: passed`、`failed_acs: []`）
> 判据取自 `openspec/changes/add-worktree-context-parity-check/proposal.md` 的 `## Acceptance` 14 条。

## 一、判据来源

- 优先级 2：`openspec/changes/add-worktree-context-parity-check/proposal.md`（与
  `.rddf/improvements/add-worktree-context-parity-check.md` AC 一致）。
- 优先级 1（用户口头）：自主推进直到归档；`git push` 仍需用户确认。

## 二、逐条判定

| AC | 判定 | 关键证据（工具可复核） |
|---|---|---|
| AC-1 新建 worktree 常规文件集合与主仓一致 | **pass** | bats `context: declared subtree is carried into a fresh worktree (file set equals main)`（主仓与 worktree `find . -type f \| sort` 逐路径相等）；模块层 `test_carry_copies_missing_and_never_overwrites_or_deletes` |
| AC-2 未配置 `git.context_paths` 时零影响（负前置） | **pass** | bats `context: no declaration => no copy and no context output`（`! -d $WT/openspec/changes/archive`；output 不含 `上下文`/`context`）；`test_cli_no_config_produces_no_output`（stdout/stderr 均空） |
| AC-3 parity 检出（CLI exit 1 + 相对路径） | **pass** | `test_cli_check_exit_codes_and_output`（齐备 exit 0 空输出；删文件后 exit 1 且 stdout 含 `ctx/a.txt`）；`test_missing_context_files_reports_deleted_file_and_symlink_policy` |
| AC-4 判别力 `RDDF_CONTEXT_CARRY=0` | **pass** | bats `context: RDDF_CONTEXT_CARRY=0 skips carry (discrimination / mutation)`：env=0 时文件缺失；默认运行后文件存在 |
| AC-5 doctor `gitignore` 真值表 | **pass** | `test_gitignore_check_subpath.py` 9 passed：untracked + `openspec/changes/archive/` ⇒ WARNING `.gitignore`；false + 仅子路径 ⇒ WARNING 且 fix_hint 含 `git.context_paths`；false + `openspec/changes/` + `openspec/schemas/` ⇒ `[]`；true/未设 + 无排除 ⇒ `[]`；false + 无排除 ⇒ 既有 WARNING；true + 仅子路径 ⇒ `reverse inconsistency`；注释/取反行忽略。主仓实跑 `doctor.sh --category gitignore` ⇒ `All 1 categories OK` |
| AC-6 既有用例全绿 | **pass** | `bats tests/integration/test_gitignore_protection.bats` 20/20；`bats tests/integration/test_phase2_carry_artifacts.bats` 6/6；`bats tests/integration/test_worktree_context_parity.bats` 6/6；全量回归 `EXIT=0` / `新增失败: 0` |
| AC-7 只补缺失、不覆盖、不删除 | **pass** | `test_carry_copies_missing_and_never_overwrites_or_deletes`（已存在不同 ⇒ 保留 `wt-edited` + 进 `skipped`；缺的补齐；worktree 独有 `wt-only.txt` 保留）；bats `P2 re-run keeps worktree edits, restores missing, never overwrites`；`carry_context_paths` 不写 `artifact_baseline`（grep 确认无该符号） |
| AC-8 清单项无效具名提示不 abort | **pass** | `test_validate_context_paths_rejects_six_invalid_kinds`（空 / 绝对 / `..` / `.` / `.rddf/wt` / 不存在 / 非目录 七类逐条 reason）；`test_cli_carry_invalid_entries_named_and_exit_zero`（stderr 含 `无效` 与原文，exit 0）；bats `invalid declared path is named on stderr and does not abort` |
| AC-9 配置 + schema | **pass** | `test_read_context_paths_yaml_list` / `_missing_or_empty`；`test_config_schema_accepts_git_context_paths`（ConfigParser 解析通过）与 `_rejects_non_list_context_paths`（ConfigError）；schema `git.properties.context_paths.type == array`，`additionalProperties == false` |
| AC-10 单一入口 `_carry_artifacts` | **pass** | `test_phase2_execute_single_carry_entry_point`（`_carry_worktree_context() {` 定义唯一、在 `_carry_artifacts` 体内调用、`_carry_artifacts` 两个调用点 = 主路径 + 降级路径） |
| AC-11 输出全走 stderr、stdout 干净 | **pass** | bats `context output goes to stderr only, stdout stays clean`（stdout 无 `上下文`/`context`；stderr 含 `上下文 carry`）；`test_cli_carry_reports_skipped_and_missing_on_stderr`（cap.out == ""） |
| AC-12 symlink / 空目录政策一致 | **pass** | `test_carry_skips_symlinks_and_empty_dirs`（symlink 不复制、空目录不建）；`test_missing_context_files_reports_deleted_file_and_symlink_policy`（symlink 不计入 parity） |
| AC-13 P2 重跑幂等 | **pass** | bats `P2 re-run keeps worktree edits, restores missing, never overwrites`（wt 编辑保留 + 缺失恢复 + stderr 具名）；模块层二次 carry 不重复 `copied` |
| AC-14 文档 + 门 | **pass** | `test_docs_mention_git_context_paths`（`skills/rdd-builder/SKILL.md` 与 `USAGE.md` 含 `git.context_paths`；`skills/rdd-doctor/SKILL.md` 含 `context_paths` + `子路径排除`）；`./test.sh --gates` 全绿；`./test.sh --quick` 全绿；`./test.sh --full --regression` ⇒ `EXIT=0` / `✅ ALL PASSED` |

## 三、失败项与路由建议

无失败项（14/14 pass）。

## 四、遗留清扫复核（验证顺序第 5 步）

- 新增/改动源码 grep `TODO|FIXME|XXX|HACK|breakpoint(|pdb` ⇒ 无。
- 无注释掉的代码 / 被 skip 的测试 / 临时调试日志 / 未替换 mock。
- `tasks.md` 8/8 勾选；plan 40 checkbox 全勾；`phase2_5_review.sh` 报 `tasks 8/8（已完成）`、`review-debt: found=0`。
- 验证顺序 1–3：`./test.sh --gates` 全绿；`./test.sh --quick` 全绿；全量回归 `./test.sh --full --regression`
  ⇒ `新增失败: 0` / `✅ ALL PASSED` / `EXIT=0`。
- 范围外观察：`_lib/post_flow_wrap.sh` 被测试脏写（已知）⇒ `git checkout --` 还原（未随 commit）。
- 已知注册欠账：bash 侧 `_lib/env_checks.sh::_check_gitignore` 未同步子路径识别
  ⇒ `另案（backlog：env-checks-gitignore-subpath-parity）`（Out of Scope 已登记）。

## 五、已用轮次

1 / 3。
