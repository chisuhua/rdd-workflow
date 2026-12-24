# 验收材料 — fix-archive-warning-signal-truth

> **状态**: 验收通过 — 7/7 AC pass（verdict cache: `.rddf/state/verifier/.ac-verdict-fix-archive-warning-signal-truth.json`）
> change: `fix-archive-warning-signal-truth` · 实施分支 `openspec/fix-archive-warning-signal-truth` · 实施提交 `4e94a21d`

## 实施摘要

- `_lib/cli/archive_alignment_cmd.py`：新增 `_MISSING_INPUT_BY_CHECK`（检查名 → 缺失输入：3 个 ADR 映射检查 ⇒ `design.md`；`change_task_traceability` ⇒ `tasks.md`）
  与 `_skipped_notice()` —— skipped 提示改为按缺失输入分组列出检查名（保留「引用为空」前缀 token），**移除**合并文案
  「missing design.md / tasks.md」；不改 `ChangeAlignmentReport.detail` 结构与 4 个 check 的签名。
- `_lib/verifier/archive_gate.py`：新增 `_cache_fallback_readiness(gate_root, state_root, change_name)`；
  `check_archive_readiness` 的 `verification is None` 分支改调它 —— 判据 = `codebase_commit == openspec/<change> 分支 tip`
  + `validate_cache_for_archive(...)["complete"]` + `not cache_has_failed_ac(...)`（**不比对** `ac_fingerprint`；
  复用 `_lib/verifier/cache.py` 与 `_lib/cli/rdd_verify_cmd.py::validate_cache_for_archive`）；fresh 完整 ⇒
  `ready=True`（`READY`）；失败分支 reason 保留 `verification missing:` 稳定 token；`archive.sh:751` 未改。
- spec delta：`openspec/changes/fix-archive-warning-signal-truth/specs/align-gate-at-archive/spec.md`（P0 生成的 MODIFIED）
  + `specs/archive-gate-verification/spec.md`（手写 ADDED：Verifier contract check SHALL accept a fresh complete verdict cache）。
- 测试：更新 `tests/unit/test_align_gate_at_archive.py`（+3 fixture 测试 + 文案断言）、
  `tests/integration/test_archive_alignment_gate.bats`（分列断言）；新增 `tests/unit/test_archive_gate_verifier.py`（+10）、
  `tests/integration/test_archive_gate_cache_fallback.bats`（5 cases，真实 `verifier_contract_check`）。

## AC 逐条证据

| AC（context id） | 证据 |
|---|---|
| AC-1（skipped 文案如实） | `test_align_gate_at_archive.py` 16 passed（fixture B 缺 design.md：含 3 个 skipped 检查名 + `design.md`，**不含** `tasks.md` / 合并文案；fixture C 缺 tasks.md：含 `change_task_traceability` + `tasks.md`；fixture A 无 skipped 行）；`bats test_archive_alignment_gate.bats` 5/5 绿 |
| AC-2（contract 回退 · 正向） | `test_contract_falls_back_to_fresh_complete_cache`（ready True、verdict_sha==sha、reason 无 `rdd-verifier not run`）；bats case 1（fresh 完整 cache ⇒ output 空、exit 0，默认+strict） |
| AC-3（完整性 / failed AC） | `test_contract_fallback_rejects_incomplete_cache` / `..._rejects_failed_cache` / `..._rejects_stale_cache` 全绿；bats case 4（incomplete ⇒ strict 非 0） |
| AC-4（exit code 矩阵） | bats `test_archive_gate_cache_fallback.bats` 四格矩阵全 ok（默认无 cache ⇒ 0+warning；strict 无 cache ⇒ !=0；strict/默认 fresh 完整 ⇒ 0 且无 warning；stale ⇒ strict !=0 / 默认 warning） |
| AC-5（契约同步 + 回归） | 两个 delta 文件落盘；`./test.sh --gates` ⇒ `openspec validate --all` 182 passed 0 failed；点名既有测试 46 passed + bats 11/11；quick closeout 3 个 bats 文件 not ok = 0；`test_missing_input_blocks_under_strict_change_gate` 绿 |
| AC-6（worktree 双路径） | `test_contract_fallback_worktree_dual_root`（cache 只在 state root ⇒ ready True、cache_root==state）；bats case 5（真实 git worktree ⇒ strict exit 0） |
| AC-7（门） | worktree `pytest tests/unit/ -q` ⇒ **4476 passed, 5 skipped**；`./test.sh --gates` ⇒ ALL PASSED；commit-gate 放行 |

## 备注

- 新 bats 测试在 linked worktree 下需 `PROJECT_ROOT=$REPO_ROOT` 传入（`verifier_contract_check` 用它作 `PYTHONPATH`）；
  否则会解析到全局安装（symlink → 主仓 old code）。测试已显式传入，在主仓/CI 下同值无副作用。
- 既有 `tests/unit/test_archive_gate_verifier.py::test_archive_blocked_when_verification_missing` 保持绿
  （无 cache 的 fixture ⇒ fallback 仍返回 `verification missing:`）。
- 未改 `archive.sh` / `quick_closeout.sh` / `iteration.json` schema；未新增 `verification` 写入口。
- 遗留清扫：无新增 TODO/FIXME/临时代码；`design.md` 缺失常态免警（方案 β）仍为 Out of Scope。
- `test_spec_requirement_length`（very long 冻结清单 62 条）：本 change 的两条 requirement 初稿超过 500 字符阈值
  ⇒ 已按既有先例（commit `07310da5`）把 `align-gate-at-archive` 的 requirement 正文与 `archive-gate-verification`
  的新增 requirement 正文**压到阈值内**（语义不变，细节留在 Scenario）⇒ 冻结清单无需改动、测试回到基线 62 条。
