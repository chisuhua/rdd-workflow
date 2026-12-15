# 验收报告 — fix-layout-class-mismatch-missing-entry

> 实现分支：`openspec/fix-layout-class-mismatch-missing-entry`（tip `4c411502`）
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/fix-layout-class-mismatch-missing-entry/proposal.md` 的 `## 验收标准` 段 —— 5 条（AC-1 … AC-5）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（不存在即跳过）** | **pass** | `tests/unit/test_doctor_layout_checker.py::test_class_mismatch_skips_absent_entries`（`.rddf/` 存在、无 4 条目录、`.gitignore` 无对应条目 ⇒ 无 class-mismatch）；`pytest ... -q` ⇒ 7 passed |
| **AC-2（存在且违规仍报）** | **pass** | `test_class_mismatch_still_reports_present_violation`：建 `.rddf/state/` + 不忽略 ⇒ 恰 1 条、`state` 在 snippet |
| **AC-3（上游自身不回归）** | **pass** | `bash skills/rdd-doctor/scripts/doctor.sh --category layout` ⇒ `0 CRITICAL · 0 WARNING · 2 INFO`（2 条为既有 `layout.unregistered`，改动前逐条相同）；`test_this_repo_has_no_class_mismatch` 通过 |
| **AC-4（双报变单报）** | **pass** | `test_missing_state_is_single_finding_not_class_mismatch`：category 集合恰为 `{layout.missing-required}` |
| **AC-5（判别力自证）** | **pass** | 临时移除 `present` 门（还原 `targets = [e.path]`）⇒ 3 failed；恢复后 7 passed |

## 3. 全量验证

| 检查 | 结果 |
|---|---|
| `python3 -m pytest tests/unit/test_doctor_layout_checker.py -q` | 7 passed |
| `./test.sh --gates` | ALL PASSED |
| commit gate (`--gates` + `--quick`) | 通过（commit `4c411502`） |
| `bats tests/integration/test_doctor_layout.bats` | ⚠️ 1 条**既有**失败（「usage 行漏列 category: planner-feedback」）—— 与本改动无关（`git stash` 后同样红），未在本 change 修 |

## 4. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 | 无 |
| 调试日志 | 无 |
| 被 skip 的测试 | 无 |
| 未替换 mock | 无 |
| 范围外已知 | `bats test_doctor_layout.bats` 的 `planner-feedback` 漏列（既有漂移，另案）；`layout.missing-required` / `layout.unregistered` 族不在本提案内 |
