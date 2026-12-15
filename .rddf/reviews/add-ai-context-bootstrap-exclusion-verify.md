# 验收报告 — add-ai-context-bootstrap-exclusion

> 实现分支：`openspec/add-ai-context-bootstrap-exclusion`（tip `142184b7`）
> worktree：`.rddf/wt/add-ai-context-bootstrap-exclusion`
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/add-ai-context-bootstrap-exclusion/proposal.md` 的 `## 验收标准` 段 —— 6 条（AC-1 … AC-6）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（disabled 模式）** | **pass** | `tests/unit/test_ai_context_bootstrap_check.py::test_disabled_with_reason_suppresses_no_block_warning`（run == []）+ `test_disabled_does_not_affect_no_config_files_branch`（无配置文件仍 WARNING） |
| **AC-2（reason 必填）** | **pass** | `test_disabled_without_reason_still_warns`：`""` / `"   "` / 缺键三种情形均仍报，category 仍 `ai-context-bootstrap` |
| **AC-3（默认不变 + 双关键词）** | **pass** | `test_default_unchanged_and_fix_hint_lists_both_paths`：无配置 1 条 WARNING + fix_hint 含 `rddf setup ai-context` 与 `doctor.ai_context` |
| **AC-4（fail-closed）** | **pass** | `test_invalid_config_fails_closed`：坏 yaml 与 `layer0: external` 均产出「配置非法」WARNING，且不抑制原 warning |
| **AC-5（roadmap 同族不被夹带）** | **pass** | diff 仅 `ai_context_bootstrap_check.py` + 新测试 + plan；未触碰 `layout_check.py` |
| **AC-6（判别力自证）** | **pass** | 临时把 `cfg_state` 恒置 `default` ⇒ 2 failed（AC-1 / AC-4）；恢复后 5 passed |

## 3. 全量验证

- worktree 内 `pytest tests/unit/test_ai_context_bootstrap_check.py -q` ⇒ 5 passed
- `bats tests/integration/test_doctor_ai_context_bootstrap.bats` ⇒ 4/4 ok
- commit gate（`--gates` + `--quick`）在 commit 时通过（`142184b7`）

## 4. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 调试日志 / 新增 skip / mock | 无 |
| 范围外（backlog） | 写侧与诊断的分叉（`ai-context-check-vs-setup-writer-divergence`）；`layout.missing-required` 同族开关（`layout-missing-required 同族开关`） |
