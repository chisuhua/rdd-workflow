# 验收报告 — fix-verifier-staged-context-anchor

> 实现：rdd-quick 旁路（2026-12-08，commit `0be0cff4`）；本报告为 2026-12-15 收口补记。
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`.rddf/improvements/fix-verifier-staged-context-anchor.md` 的 `## 验收标准` 段 —— 6 条（AC-1 … AC-6）。
（quick 路径的 AC 同源于 `.rddf/plans/quick-fix-verifier-staged-context-anchor.md` 的 `## Acceptance` 段，P3 verdict 已记录在 plan 尾段。）

## 2. 逐条判定（2026-12-08 quick P3 已判 + 2026-12-15 复核）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（两入口取分支 tip）** | **pass** | `tests/unit/test_rdd_verify_cmd.py::test_run_one_change_stages_branch_tip_as_codebase_commit` + `tests/integration/test_verifier_context_anchor.bats` 用例 2 + `tests/unit/test_rdd_verifier_protocol.py` 5 例；本次复核 `pytest tests/unit/test_rdd_verifier_protocol.py tests/unit/test_rdd_verify_cmd.py -q` ⇒ **86 passed** |
| **AC-2（不回落 + 可见）** | **pass** | bats 用例 1（null + 「不存在」告警）、用例 2（有分支无告警）、用例 4（proposal 缺失 ⇒ exit 2 且无告警） |
| **AC-3（端到端闭环）** | **pass** | bats 用例 3：context 值写 cache ⇒ `archive_gate_check` 输出 `Reusing verifier verdict cache`；同 fixture 换 HEAD 值 ⇒ `stale` |
| **AC-4（非 git 目录）** | **pass** | `test_build_context_codebase_commit_is_none_outside_git_repo` |
| **AC-5（HEAD≠tip ⇒ tip；无分支 ⇒ null）** | **pass** | 同上 protocol 用例 1/2 + bats 用例 1/2 |
| **AC-6（显式传值 / instruction / 回归 / SKILL.md 零改动）** | **pass** | protocol 用例 3 + `test_build_context_instruction_states_the_null_rule`；2026-12-08 回归 4028 passed；本次复核 86 passed |

## 3. 本次收口动作

- `openspec/changes/fix-verifier-staged-context-anchor/` 由 P0 生成 proposal.md；`generate_tasks_md.py` 生成最小 tasks.md（7/7 `[x]`）；`.openspec.yaml` 记 `skip_specs: true`
- `_lib/quick_closeout.sh::quick_closeout --assume-mode-a` ⇒ 归档 `2026-12-15-fix-verifier-staged-context-anchor`；iteration 记 `archived`（tasks 7/7）；planner-handoff 已剪
- improvement 状态：`✅ **已完成并归档**（2026-12-15 归档）`

## 4. 已知残留

| 项 | 处置 |
|---|---|
| spec delta（MODIFIED `inline-ac-verifier-into-rdd-verifier`：`codebase_commit` SHALL = 实现分支 tip，分支缺失 SHALL 为 null） | 2026-12-08 quick 阶段已裁决延后（quick 硬约束不带 delta）⇒ **另案（backlog：inline-ac-verifier-codebase-commit-branch-tip）**；`openspec/specs/inline-ac-verifier-into-rdd-verifier/spec.md:75/79/87` 仍写 `current HEAD`（与本次代码行为不一致） |
| 遗留清扫 | 无 TODO / 调试日志 / 新增 skip / mock |

## 5. 全量验证（本次复核）

- `openspec validate fix-verifier-staged-context-anchor` ⇒ valid
- `python3 -m pytest tests/unit/test_rdd_verifier_protocol.py tests/unit/test_rdd_verify_cmd.py -q` ⇒ 86 passed
