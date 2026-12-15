# 验收报告 — fix-plan-tdd-archive-name-and-recency

> 实现分支：`openspec/fix-plan-tdd-archive-name-and-recency`（tip `85b7f78c`）
> worktree：`.rddf/wt/fix-plan-tdd-archive-name-and-recency`
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/fix-plan-tdd-archive-name-and-recency/proposal.md` 的 `## 验收标准` 段 —— 6 条（AC-1 … AC-6）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（日期后缀）** | **pass** | `tests/unit/test_doctor_plan_tdd_scope.py::test_archive_dir_with_date_suffix_is_skipped`：`<change>-2026-09-23` 归档名 ⇒ `_archived_change_names` 归一化命中 + `run` 不报 |
| **AC-2（边界门）** | **pass** | `test_archive_prefix_boundary`：`foo` + `foo-phase1` ⇒ 跳过；`bar-amend` vs `bar-amendments-x` ⇒ 仍报 1 条 |
| **AC-3（creation 时间）** | **pass** | `test_creation_time_used_for_recency`：plan A（90 天前 1 笔）out；plan B（90 天前 + 1 天前再改）仍 out；plan C（1 天前）in ⇒ 仅 plan-c 被报 |
| **AC-4（真在用的 plan 仍报）** | **pass** | `test_active_plan_is_flagged` / `test_recent_unregistered_plan_is_flagged` 通过 |
| **AC-5（保守方向）** | **pass** | `test_untracked_plan_stays_in_scope` + `test_archived_change_plan_is_checked_when_git_age_unavailable`（非 git ⇒ stamps None ⇒ 全部 in scope） |
| **AC-6（active 优先 + 确定性）** | **pass** | `test_active_prefix_takes_priority_over_archived_prefix` + `test_archive_match_is_deterministic_sorted_first`（`_matched_archive("foo", {"foo-b","foo-a"}) == "foo-a"`） |

## 3. 判别力自证（AC-5 的实验）

临时把 `_matches_change_prefix` 还原为相等判定、`_strip_archive_date` 后缀剥离去掉、min→max ⇒ 4 failed（AC-1 / AC-2 / AC-3 / AC-6②）；恢复后 19 passed。

## 4. 全量验证

- worktree 内 `pytest tests/unit/test_doctor_plan_tdd_scope.py tests/unit/test_plan_tdd_check.py -q` ⇒ 19 passed
- commit gate（`./test.sh --gates` + `--quick`）在 commit 时通过（commit `85b7f78c`）

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 调试日志 / 新增 skip / mock | 无 |
| 已知边界（不改判据） | shallow clone、`git mv` 改名 plan（记在提案 design 语义内） |
| 范围外 | plan↔change 命名契约对齐（backlog）；`_STEP_MARKERS` 定义与其它 category 未动 |
