# 验收报告 — add-review-debt-vocabulary-config

> 实现分支：`openspec/add-review-debt-vocabulary-config`（tip `fd94ddf3`）
> worktree：`.rddf/wt/add-review-debt-vocabulary-config`
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/add-review-debt-vocabulary-config/proposal.md` 的 `## 验收标准` 段 —— 5 条（AC-1 … AC-5）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（豁免生效 + 正向对照）** | **pass** | `tests/unit/test_doctor_review_debt_check.py::test_exemption_list_skips_registered_file_only`：登记 `tools/lint_x.py` ⇒ 不报；未登记 `tools/lint_y.py` 仍报 1 条 |
| **AC-2（默认不变）** | **pass** | `test_no_exemption_file_is_unchanged`：无清单 ⇒ 2 findings（lint_x + lint_y），集合一致 |
| **AC-3（防腐化）** | **pass** | `test_stale_exemptions_missing_file_and_clean_file`：缺失文件 + 无标记文件各 1 条 stale WARNING、`file=.rddf/review-debt-exemptions.txt`、`fix_hint` 含「可清理」 |
| **AC-4（格式约束）** | **pass** | `test_inline_comment_is_not_stripped`：`tools/lint_x.py  # by design` 不排除（仍报）且整串进 stale |
| **AC-5（非法条目 fail-closed）** | **pass** | `test_invalid_entries_fail_closed`：`/abs/...`、`../escape.py`、`tools\win.py` 不放行且 3 条 stale |

## 3. 判别力自证（AC-5 的实验）

临时去掉豁免过滤（`_scan_repo(project_root)` 无 exemptions）⇒ `test_exemption_list_skips_registered_file_only` 变红；恢复后 12 passed。

## 4. 全量验证

- worktree 内 `pytest tests/unit/test_doctor_review_debt_check.py tests/unit/test_rddf_layout.py tests/unit/test_layout_cmd.py tests/unit/test_doctor_layout_checker.py -q` ⇒ **35 passed**
- commit gate（`./test.sh --gates` + `--quick`）在 commit 时通过（`fd94ddf3`）
- `RDFF_LAYOUT` 新增 `review-debt-exemptions.txt`（`rdd` / `agent` / `never` / `committed` / `INFO`），`test_rddf_layout.py` expected 表已同步

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 调试日志 / 新增 skip / mock | 无 |
| 已知边界 | 行尾注释不剥离（既有语义，AC-4 固化）；目录前缀语义不在本提案（backlog：改走 project.yaml `doctor.review_debt.allowlist`） |
| 定序 | 内置跳过（`_SKIP_TOP_DIRS` / `tests/` / `_VOCABULARY_FILES`）> 清单豁免 > 扫描 |
