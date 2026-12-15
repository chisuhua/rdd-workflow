# 验收报告 — fix-doctor-review-debt-vendor-skip

> 实现分支：`openspec/fix-doctor-review-debt-vendor-skip`（tip `a5bba9f9`）
> worktree：`.rddf/wt/fix-doctor-review-debt-vendor-skip`
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/fix-doctor-review-debt-vendor-skip/proposal.md` 的 `## 验收标准（Acceptance）` 段 —— 5 条（AC-1 … AC-5）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（vendor 不再计入）** | **pass** | `tests/unit/test_doctor_review_debt_check.py::test_vendor_top_level_dirs_are_skipped`：`third_party`/`vendor`/`external` 顶层均不报 |
| **AC-2（只对顶层生效）** | **pass** | `test_vendor_skip_only_applies_to_top_level`：`src/third_party/a.py` 仍报 |
| **AC-3（反向对照）** | **pass** | 既有 `test_production_marker_is_reported` 仍绿 |
| **AC-4（两条正向对照）** | **pass** | 同上：`third_party/x/a.py` 不报（AC-4①），`src/a.py` 报（AC-4②，断言 `files == {'src/a.py'}`） |
| **AC-5（顺序契约）** | **pass** | `test_builtin_vendor_skip_beats_allowlist`：vendor 同时进 `vendor_dirs` 与 allowlist ⇒ 无 unticketed-marker（内置跳过优先），allowlist 条目变 stale |

## 3. 全量验证

- worktree 内 `pytest tests/unit/test_doctor_review_debt_check.py -q` ⇒ 16 passed
- commit gate（`--gates` + `--quick`）在 commit 时通过（`a5bba9f9`）

## 4. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 调试日志 / 新增 skip / mock | 无 |
| 已知边界 | 大小写不敏感匹配不做；`build/`/`.venv`/`dist` 同族噪声（backlog：review-debt-build-artifact-noise）；被 patch 的 vendor 需 opt-in（backlog：review-debt-vendor-scan-opt-in） |
