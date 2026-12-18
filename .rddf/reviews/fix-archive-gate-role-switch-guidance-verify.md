# 验收报告 — fix-archive-gate-role-switch-guidance

> 实现分支：`openspec/fix-archive-gate-role-switch-guidance`（tip `573156d4`）
> worktree：`.rddf/wt/fix-archive-gate-role-switch-guidance`
> 执行模式：worktree（`files=3>2`）
> 已用轮次：**1**（预算 3）
> 判定文件：`.rddf/state/verifier/.ac-verdict-fix-archive-gate-role-switch-guidance.json`（`codebase_commit = 573156d49a43203ee47508bc3ad2b04e6e23e758`）
> 审查记录：metis 1 轮（planner 批准阶段，见 improvement `## metis 结论`）

## 1. 判据来源

`openspec/changes/fix-archive-gate-role-switch-guidance/proposal.md` 的 `## Acceptance` 段 —— **5 条**（AC-1 … AC-5）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（真实可执行的下一步）** | **pass** | `_lib/archive.sh:980-982` 含 `Run 'rddf rdd-verify $change_name' first`、`§ LLM Verification Protocol (v2.0 新增 — 核心)`、`.ac-verdict-${change_name}.json`；`bats tests/integration/test_archive_gate_no_cache_hint.bats` 2/2 ok（两条 gate root 均断言 change 名 + 真实节名 + cache 路径） |
| **AC-2（既有 3 条出路保留）** | **pass** | 新 bats 断言输出含 `rddf rdd-verify`、`SKILL.md`、`.ac-verdict-test-change.json`、`SKIP_RDD_VERIFIER=yes`、`RDDF_VERIFIER_BYPASS_REASON`；全量回归既有 archive gate 测试无回归（新增失败 0） |
| **AC-3（不写假命令/不引治理面）** | **pass** | `grep -n 'role-switch' _lib/archive.sh` ⇒ 0 行（rc=1）；commit 仅改提示 2 行 + 新增 bats + 重拍隔离锁 + plan，未引入 opencode/role-switch |
| **AC-4（双 gate root + rc 不变）** | **pass** | `bats test_archive_gate_no_cache_hint.bats test_phase3_return_code_mapping.bats test_rdd_quick_isolation.bats` ⇒ 7/7 ok：tracked=false（main）/ tracked=true（worktree）各一用例；gate refusal → phase3 exit 7；`sha256sum _lib/archive.sh` = `0394d6f3…` 与 `LOCKED_ARCHIVE_SH` 一致 |
| **AC-5（门）** | **pass** | worktree `./test.sh --full --regression --no-color` ⇒ ALL PASSED（未评估 0 / 已知失败 4 / **新增失败 0**；unit 4270 passed / 5 skipped；integration 201 passed；bats regression OK 1183s）；gates 全绿（isolation / ruff / mypy strict / doctor structural 11 类 / markdown drift / ADR shape / openspec validate 175 passed）；未改 improvement 正文 ⇒ 语料快照刷新条件未触发 |

## 3. 全量验证

- worktree `BATS_TIMEOUT=300 BATS_TIMEOUT_RETRY=300 ./test.sh --full --regression --no-color` ⇒ ALL PASSED（0 新增失败）
- worktree 定向 bats：`test_archive_gate_no_cache_hint.bats` + `test_phase3_return_code_mapping.bats` + `test_rdd_quick_isolation.bats` ⇒ 7/7 ok

## 4. 实施期注记

- 改动仅 `_lib/archive.sh` 的 no-valid-verdict-cache 提示 2 行（命令带 change 名 + 真实节名），门逻辑 / 退出码 / bypass 语义未动。
- `tests/integration/test_rdd_quick_isolation.bats::LOCKED_ARCHIVE_SH` 重拍为 `0394d6f36b1d6aac3258f61f40fc503dc17bcae12492ad9af2aef4efc5861fad` + date 注记（仅文案改动）。
- P2.5 用户显式选择 `1) merge`（HARD pause 未被代拍板）。
- 上一 change 已验证：`openspec_tracked=false` ⇒ P3 走 tracked=false 分支，先 `sync_worktree_artifacts` 再 gate。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 | 无 |
| 临时调试日志 / print | 无新增 |
| 被 skip 的测试 / 未替换的 mock | 无新增 skip/mock |
| 临时 fallback | 无 |
| 范围外 | gate 逻辑 / 退出码映射 / stale-cache 等其他分支 / SKILL docs 均未动；`fix-worktree-merge-untracked-p0p1-artifacts` 另案 |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 5/5 AC pass
