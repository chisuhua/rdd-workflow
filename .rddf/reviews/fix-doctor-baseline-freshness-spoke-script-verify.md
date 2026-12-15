# 验收报告 — fix-doctor-baseline-freshness-spoke-script

> 实现分支：`openspec/fix-doctor-baseline-freshness-spoke-script`（tip `63a86640`）
> worktree：`.rddf/wt/fix-doctor-baseline-freshness-spoke-script`
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/fix-doctor-baseline-freshness-spoke-script/proposal.md` 的 `## Acceptance` 段 —— 5 条（AC-1 … AC-5）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（未采纳 ⇒ 无 missing-file，有 INFO）** | **pass** | `tests/unit/test_baseline_freshness_check.py::test_not_adopted_spoke_gets_disabled_info_not_missing_file` |
| **AC-2（采纳后行为不变）** | **pass** | `test_adopted_spoke_keeps_original_behaviour`（60 天 ⇒ WARNING）+ 既有 `test_very_stale_refresh_critical`（120 天 ⇒ CRITICAL） |
| **AC-3（本仓不回归）** | **pass** | `doctor.sh --category baseline-freshness` ⇒ `1 INFO baseline-freshness.healthy baseline fresh (last refresh 2026-11-24)`，改动前后一致（本仓 `project.yaml` 显式开启） |
| **AC-4（可选工件不推高退出码）** | **pass** | `test_not_adopted_spoke_never_gets_critical`（120 天仍无 CRITICAL） |
| **AC-5（判别力）** | **pass** | `test_adopted_spoke_never_stale_warns`（45 天 ⇒ stale WARNING）；回退探测：`_baseline_enabled` 恒 True ⇒ AC-1 两例红 |

## 3. 全量验证

- worktree 内 `pytest tests/unit/test_baseline_freshness_check.py -q` ⇒ 12 passed
- `./test.sh --gates` ⇒ ALL PASSED
- commit gate（`--gates` + `--quick`）在 commit 时通过（`63a86640`）

## 4. 实施期发现与处置

1. 语义改为 opt-in 后，既有 8 条单测（不带 project.yaml 开关）全部落入 disabled ⇒ 在 fixture 中补 `_enable_switch(tmp_path)`（enabled: true）；新增 4 条覆盖 AC-1/2/4/5。
2. 本仓 `project.yaml` 追加 `doctor.baseline_freshness.enabled: true`（AC-3 的前置）。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 调试日志 / 新增 skip / mock | 无 |
| 边界（不改判据） | 空文件 / 仅 placeholder reason / `_latest_refresh_date` 解析失败 ⇒ 原判据；spoke 自建 baseline 但无消费者 ⇒ 靠显式开关而非「文件存在」区分 |
