# 验收报告 — add-layout-user-check-handoff-dirs

> 实现分支：`openspec/add-layout-user-check-handoff-dirs`（tip `23ca759c`）
> worktree：`.rddf/wt/add-layout-user-check-handoff-dirs`
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/add-layout-user-check-handoff-dirs/proposal.md` 的 `## Acceptance` 段 —— 5 条（AC-1 … AC-5）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1** | **pass** | `tests/unit/test_doctor_layout_checker.py::test_checks_and_handoffs_not_unregistered`（`layout.unregistered` == []） |
| **AC-2** | **pass** | `test_checks_dir_is_treated_as_committed_not_ignored`：临时仓 `git check-ignore -q --no-index .rddf/checks/.probe` 退出 1，且无 class-mismatch |
| **AC-3** | **pass** | `tests/unit/test_rddf_layout.py::test_layout_json_entries_stay_same_field_set`（8 字段键集合不变）+ `test_user_owned_dirs_are_registered` |
| **AC-4** | **pass** | `test_other_unregistered_top_level_dir_still_reports_info`（`my-custom-notes` 仍 INFO） |
| **AC-5** | **pass** | `test_doc_table_matches_manifest_exactly`（doc 表 21 行 == `as_dicts()`）；`test_non_rdd_entries_name_their_actual_writer` expected 表含 `checks`/`handoffs`；manifest 两条；doc 表含两条（顺带修掉 `commit-gate.json` / `deferral-exemptions.txt` 既有漂移） |

## 3. 全量验证

- worktree 内 `pytest tests/unit/test_rddf_layout.py tests/unit/test_doctor_layout_checker.py -q` ⇒ 24 passed
- `./test.sh --gates` ⇒ ALL PASSED
- commit gate（`--gates` + `--quick`）在 commit 时通过（`23ca759c`）

## 4. 实施期注记

- doc 表重生成时一并补进 `review-debt-exemptions.txt`（前一条 change 新增的 manifest 条目）⇒ 表与 manifest 全等。
- 文档补一句「`handoffs/`（用户交接档）≠ `.builder-handoff.json`（机器 handoff）」（metis M10-6）。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 调试日志 / 新增 skip / mock | 无 |
| 边界 | `.rddf/checks` 为文件形态仍会报 unregistered（预期）；未改动 class-mismatch 判据、未动任何 spoke 的 .gitignore |
