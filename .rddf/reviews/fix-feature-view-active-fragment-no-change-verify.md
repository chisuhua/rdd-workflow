# 验收报告 — fix-feature-view-active-fragment-no-change

> 实现分支：`openspec/fix-feature-view-active-fragment-no-change`（tip `bcf88d55`）
> worktree：`.rddf/wt/fix-feature-view-active-fragment-no-change`
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/fix-feature-view-active-fragment-no-change/proposal.md` 的 `## Acceptance` 段 —— 5 条（AC-1 … AC-5）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（分级，可判别）** | **pass** | `tests/unit/test_roadmap_feature_check.py::test_active_feature_with_zero_changes_reports_info`（INFO、同 category）+ 改名后的 `..._missing_active_feature_with_zero_changes_reports_info` |
| **AC-2（真 drift 不降级）** | **pass** | `test_active_feature_with_changes_but_missing_view_reports_critical`（有 change 但 feature_view 缺 ⇒ CRITICAL） |
| **AC-3（`feat-` 前缀 + 两处一致）** | **pass** | `tests/unit/test_feature_view.py::test_feat_prefix_groups_under_its_own_name` + `test_feat_prefix_two_copies_agree`（`store.derive_feature_name` 与 `group_changes_by_feature` 同 key） |
| **AC-4（收敛路径）** | **pass** | `test_old_feature_view_converges_after_feature_recompute`：旧 view ⇒ 仍 CRITICAL；`rddf feature summary` 重算后无 CRITICAL |
| **AC-5（全 archived + active）** | **pass** | `test_all_archived_active_mixed_state_has_no_warning`：无 WARNING、INFO 带可执行处置文案 |

## 3. 判别力自证

临时把 Check 1 的 `if not _changes_for_feature(feat_id):` 改成 `if False:`（恒走 CRITICAL 分支）⇒ 2 failed（AC-1 两条用例）；恢复后 17 passed。

## 4. 全量验证

- worktree 内 `pytest tests/unit/test_roadmap_feature_check.py tests/unit/test_feature_view.py -q` ⇒ 62 passed
- `pytest tests/unit -k 'feature or iteration or roadmap'`（主仓，改动前）⇒ 573 passed
- commit gate（`--gates` + `--quick`）在 commit 时通过（`bcf88d55`）

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 调试日志 / 新增 skip / mock | 无 |
| 实现期发现 | `from _lib.iteration.store import ...` 会触发 `_lib` / `skills._lib` 双路径下的循环导入 ⇒ 改为函数内 `from skills._lib.iteration import derive_feature_name` |
| 已知边界 | iteration.json 缺失/无 feature_view ⇒ `return []`（保持现状）；fragment 状态非 active/done/archived（如 paused）不在 Check 1 范围 |
