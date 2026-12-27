# add-commit-gate-cmake-ctest-candidate — 验收报告

> 验收角色：verifier（主会话，role `general`）
> 验收对象：分支 `openspec/add-commit-gate-cmake-ctest-candidate` 的 tip
> `88822c28`（已合入 master `4992ea24`）
> 已用轮次：**1 / 3**（`RDDF_VERIFIER_MAX_LOOPS`）
> 记账落点：`.rddf/state/verifier/.ac-verdict-add-commit-gate-cmake-ctest-candidate.json`
> （`schema_version: 3`、`verification_state: passed`、`failed_acs: []`）
> 判据取自 `openspec/changes/add-commit-gate-cmake-ctest-candidate/proposal.md` 的 `## Acceptance` 14 条。

## 一、判据来源

- 优先级 2：`openspec/changes/add-commit-gate-cmake-ctest-candidate/proposal.md`（与
  `.rddf/improvements/add-commit-gate-cmake-ctest-candidate.md` AC 一致）。
- 优先级 1（用户口头）：自主推进直到归档；`git push` 仍需用户确认。

## 二、逐条判定

| AC | 判定 | 关键证据（工具可复核） |
|---|---|---|
| AC-1 精确 ctest argv + 混合仓优先 ctest | **pass** | `CANDIDATES[0]['argv'] == ['ctest','--test-dir','build','--output-on-failure']`；`test_cmake_only_repo_derives_exact_ctest_argv`（精确 `==`）与 `test_mixed_repo_prefers_ctest_over_pyproject` 通过；`pytest tests/unit/test_commit_gate_declaration.py tests/unit/test_commit_gate_doctor.py -q` ⇒ 64 passed |
| AC-2 无证据 CMake 仓 rc=3 + 不写盘 + 模板 + ctest 提示 | **pass** | `test_cli_cmake_without_add_test_is_rc3`（rc==3、无文件、stderr 含 `手工模板` 与 `ctest`）；`test_cmake_requires_non_comment_add_test`（仅 `enable_testing()` / 注释 / 0 字节 / 非 UTF-8 均无证据） |
| AC-3 判别力（精确断言 + 变异记录） | **pass** | 变异测试记录：临时从 `CANDIDATES` 移除 cmake 候选 ⇒ `pytest -k "cmake_only or mixed_repo"` ⇒ **3 failed**（`test_cmake_only_repo_derives_exact_ctest_argv` / `test_mixed_repo_prefers_ctest_over_pyproject` / `test_cli_cmake_only_end_to_end`）；恢复后 **3 passed** |
| AC-4 `--timeout-ms` 写入 / 缺省无键 / 非法 rc=2 不写盘 | **pass** | `test_cli_timeout_ms_written_and_absent`（300000 写入；不带参无 `timeout_ms` 键）；`test_cli_timeout_ms_invalid_is_rc2_and_no_write`（`abc` / `0` / `-5` / 缺值 / `=0` 五形态均 rc==2 且不写盘） |
| AC-5 doctor 面 ⑤ + 互斥 + 不误报 | **pass** | `test_mismatch_face_reports_auto_derived_pytest_with_cmake_evidence`（1 条 WARNING，`file=.rddf/commit-gate.json`，`fix_hint` 含 `ctest --test-dir build --output-on-failure`）；`test_mismatch_face_does_not_fire_for_explicit_argv` / `..._when_ctest_declared` / `..._without_cmake_evidence` 均 `[]`；`test_mismatch_face_respects_earlier_face_priority`（untracked ⇒ 仅面 ③） |
| AC-6 既有 pytest/go/cargo 回归全绿 | **pass** | 既有 bats `test_commit_gate_bootstrap.bats` + `_noop.bats` 12/12 绿；既有 unit 用例全绿（64 passed）；全量回归 `EXIT=0` / `新增失败: 0` |
| AC-7 顶层键集合断言 | **pass** | `render_declaration` 输出 `json.loads` 后 `set(plain)=={'verify_commands'}`、带 timeout `=={'verify_commands','timeout_ms'}`；`test_render_declaration_top_level_keys` 断言无 `version` / `project_type` / `notes`（落在输出而非源码 grep） |
| AC-8 面 ⑤ 建议命令 + `cmake -B build` 提示 | **pass** | `fix_hint` 含 `ctest --test-dir build --output-on-failure`（`argv[0]==ctest`）与 `cmake -B build`；不声称仓内已存在 build 目录；见 `test_mismatch_face_reports_auto_derived_pytest_with_cmake_evidence` |
| AC-9 init 成功输出含 `cmake -B build` | **pass** | `test_cli_cmake_only_end_to_end`：rc==0、声明 `{"verify_commands":[ctest...]}`、stdout 含 `cmake -B build` |
| AC-10 `detect_unresolved_entries` cmake 提示 | **pass** | `test_detect_unresolved_cmake_hint`：仅 `enable_testing()` 时含 `ctest --test-dir build --output-on-failure（未找到 cmake 测试件）`；有 `add_test(` 时不含该提示 |
| AC-11 文档/CLI 同步可机判 | **pass** | `test_help_text_mentions_ctest_and_timeout_ms`（`--help` 含 `ctest` 与 `--timeout-ms`）；`test_skill_docs_and_usage_mention_new_faces_and_ctest`（`skills/rdd-doctor/SKILL.md` commit-gate 行含 `五面` / `裸脚本入口` / `形态不匹配` 且不含 `三面`；`USAGE.md` 含 `ctest --test-dir build --output-on-failure` 与 `--timeout-ms`）；`_lib/cli/__init__.py` 摘要含 `ctest` 与 `--timeout-ms` |
| AC-12 既有声明交互不变 | **pass** | `test_cli_existing_declaration_untouched_even_with_timeout`：已存在未 `--force` ⇒ rc==0 字节不变且输出 `未覆盖`；`--force` 沿用 ⇒ 字节不变且输出 `沿用` |
| AC-13 边界（注释/非 UTF-8/子目录/忽略目录） | **pass** | `test_cmake_requires_non_comment_add_test`（注释 / 非 UTF-8 / 0 字节）；`test_cmake_nested_cmakelists_counts`（`tests/CMakeLists.txt` 算证据）；`test_cmake_skips_git_and_build_dirs`（`.git` / `build` 不算） |
| AC-14 端到端 + 门 | **pass** | `test_cli_cmake_only_end_to_end`（CMake-only 仓写盘可解析）；`pytest tests/unit/test_commit_gate_*.py` ⇒ 64 passed；`./test.sh --gates` 全绿（worktree 实测）；`./test.sh --quick` 4665 passed；`./test.sh --full --regression` ⇒ `EXIT=0` / `✅ ALL PASSED` |

## 三、失败项与路由建议

无失败项（14/14 pass）。

## 四、遗留清扫复核（验证顺序第 5 步）

- 新增/改动源码 grep `TODO|FIXME|XXX|HACK|breakpoint(|pdb` ⇒ 无。
- 无注释掉的代码 / 被 skip 的测试 / 临时调试日志 / 未替换 mock。
- `tasks.md` 8/8 勾选；plan 39 checkbox 全勾；`phase2_5_review.sh` 报 `tasks 8/8（已完成）`、`review-debt: found=0`。
- 验证顺序 1–3：`./test.sh --gates` 全绿；`./test.sh --quick` 全绿（4665 passed, 6 skipped）；
  全量回归 `./test.sh --full --regression` ⇒ `新增失败: 0` / `✅ ALL PASSED` / `EXIT=0`。
- 范围外观察：`_lib/post_flow_wrap.sh` 被测试脏写（已知）⇒ `git checkout --` 还原（未随 commit）。

## 五、已用轮次

1 / 3。
