# 验收报告 — wire-builder-acfail-routing-to-planner-feedback

> 角色：build agent（主会话 general，门控按 general 执行；P2/P3 走 `rdd-builder` skill 增强层）
> 实现分支：`openspec/wire-builder-acfail-routing-to-planner-feedback`（tip `a9a56604`）
> worktree：`.rddf/wt/wire-builder-acfail-routing-to-planner-feedback`
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/wire-builder-acfail-routing-to-planner-feedback/proposal.md` 的 `## Acceptance` 段 —— **9 条**（AC-1 … AC-9）。用户本轮未追加验收条件；`design.md` §5 是对这 9 条的判据说明，不含新判据。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（flag 存在且落盘且存活）** | **pass** | `test_cli_accept_builder_source_flag_exists`（`python3 -m skills._lib.cli planner feedback --help` 含 `--accept-builder-source`）+ `test_cli_accept_builder_source_no_persists_across_recompute`（`--accept-builder-source no` ⇒ 文件顶层 `False`；再跑 `--recompute` ⇒ 仍 `False`）+ `test_accept_builder_source_survives_recompute`（`compute_planner_feedback` 透传键） |
| **AC-2（条目合法，D1 = 扩展词表已定）** | **pass** | `test_ac_fail_entry_is_routed`：fixture 跑 `rddf feedback add demo --from rdd-builder --kind ac-fail --body boom --ref-change chg-1` ⇒ `.planner-feedback.json` 新增 **1 条**，`FeedbackEntry(**e)` 构造成功；`summary.open_critical == 1` 且 `open_info == 0`；`--kind ac-fail` 查询 rc 0。另 `test_valid_kinds_contains_ac_fail` / `test_cli_kind_choices_derive_from_valid_kinds` / `test_routed_entry_is_a_constructible_feedback_entry`（`from_builder` 键不存在、fingerprint 存在、message 以 `[from_builder:chg-1]` 开头） |
| **AC-3（存活）** | **pass** | `test_routed_entry_survives_a_recompute`：路由后跑 **`rddf planner sync --apply`**（触发 recompute）⇒ 条目仍在、`status` 仍 `open`、`feedback_id` 不变 |
| **AC-4（不崩）** | **pass** | `test_entry_does_not_break_arch_feedback_or_recompute_or_ack`：`rddf arch feedback` / `rddf planner feedback --recompute` / `rddf planner feedback --acknowledge <id>` 三条路径均 **rc 0**（不再 traceback） |
| **AC-5（真实 current_change，定义写死）** | **pass** | `test_ref_change_mismatch_is_not_routed`（活跃 change `chg-a` + `chg-b` 并存，`--ref-change chg-b` ⇒ 接线点取 `chg-a` ⇒ 不路由）+ `test_single_active_change_is_routed`（只有一个活跃 change `chg-1` 且 `--ref-change chg-1` ⇒ 路由）+ `test_archive_directory_is_not_an_active_change`（`archive/` 不计）。`_active_change(project_root, ref_change)` 的多活跃分支**取 `ref_change` 之外的那一个**，绝不传 `ref_change` 自身 |
| **AC-6（opt-out 且不影响另一通道）** | **pass** | `test_opt_out_skips_routing_but_still_writes_feedback_section`：`accept_builder_source=false` ⇒ `.planner-feedback.json` feedbacks 仍 0；但 `.rddf/improvements/demo.md` 的 `## Feedback` 段仍写入（含 body） |
| **AC-7（去重）** | **pass** | `test_same_entry_is_deduplicated`：同 proposal + kind + ref_change 连续两次 ⇒ 1 条（fingerprint 命中只更新 `last_seen_at`） |
| **AC-8（一致性对账，相对断言）** | **pass** | `test_arch_status_count_matches_arch_feedback_rows`：路由前 `build_arch_status` 的 `open_total`（无文件 ⇒ 0）→ 路由后 **+1**；且该计数 == `rddf arch feedback` 输出表格的行数（无硬编码数字） |
| **AC-9（判别力自证）** | **pass** | **真实回退实验**：把 `_append_to_planner_feedback` 还原成裸 append ⇒ 恰 **6 条**变红（`test_routed_entry_is_a_constructible_feedback_entry` / `test_ac_fail_entry_is_routed` / `test_routed_entry_survives_a_recompute` / `test_entry_does_not_break_arch_feedback_or_recompute_or_ack` / `test_same_entry_is_deduplicated` / `test_arch_status_count_matches_arch_feedback_rows`）；恢复后 15/15 绿 |

## 3. 全量验证

| 检查 | 结果 |
|---|---|
| `python3 -m pytest tests/unit/ -q` | **4173 passed · 5 skipped · 0 failed**（实施前基线 4157 / 5 ⇒ +16 条用例） |
| `python3 -m pytest`（planner / feedback / schema 相关） | 470 passed · 3 skipped |
| `./test.sh --gates` | **ALL PASSED**（隔离门 / ruff / mypy strict / doctor structural / markdown drift / ADR shape / openspec validate 175 项） |
| schema 一致性 | `tests/unit/test_planner_feedback_schema.py::test_enums_match_code_constants` 通过（`kind.enum` 与 `VALID_KINDS` 同批扩为 5 种） |

## 4. 实施期发现与处置

1. **schema `kind.enum` 必须同批扩**（交接文档 §3.1 预先提醒）：`VALID_KINDS` 加 `ac-fail` 后，`test_enums_match_code_constants` 断言 `set(schema enum) == set(VALID_KINDS)` ⇒ 同批更新 `_lib/schemas/planner_feedback_schema.json`。
2. **fingerprint 必须含 `ref_change`**：AC-7 的去重键是「proposal + kind + ref_change」⇒ 把 ref_change 放进 `compute_fingerprint(..., reason=f"builder_source:{ref_change}")`（否则不同 ref_change 的条目会被误并；而既有测试 `test_route_appends_multiple_entries` 正是两个不同 ref_change）。既有测试里两个**相同** ref_change 的用例按新语义改为不同 ref_change。
3. **`_active_change` 多活跃时的取值**：直接按 plan 的 `return names[0] if len(names) == 1 else None` 会在多活跃时返回 `None` ⇒ `route_feedback` 的 `current_change is None` 分支**放行** ⇒ AC-5 的不匹配用例会路由（与 AC 矛盾）。按 AC-5 原文改为「多活跃时取 `ref_change` 之外的那一个」。
4. **既有 router 测试 5 处锁旧形态**（`from_builder` 键 ×3、summary open_info 计数、同 ref_change 双条目）—— 按 design D-2 的「按新形态微调」更新；其中 `test_route_appends_to_existing_file` 的既有 fixture 含一条不合法的 `{"feedback_id": "existing-fb", "kind": "info", ...}` 条目 —— router 用 `_safe_summary`（① 引入的宽容汇总）跳过它并保留在文件里，不崩。
5. **summary 全量重算用 `_safe_summary` 而非裸 `compute_summary([FeedbackEntry(**e) ...])`**：既有文件里若混入一条畸形条目，裸compute 会抛异常 ⇒ 路由失败；`_safe_summary` 返回 `(summary, skipped)` 并跳过畸形项（与 ① 的 `acknowledge` 路径同一处置）。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / FIXME / 半截实现 | 无 |
| 调试日志 | 无（路由失败的 stderr 一行是 contract：best-effort 不改退出码） |
| 被 skip 的测试 | 1 条既有 skip（非本次新增）；本次新增 16 条全执行 |
| 未替换的 mock | 无 |
| 临时 fallback | 无。`route_feedback` 失败被 `except Exception` 捕为 stderr 警告 —— design D-4 明写 best-effort |
| 范围外未处理 | 双根仓支持（backlog `planner-feedback-state-root-dual-root`）· 清账（`lifecycle-drive` 的 scope）· ADR-0043 文本回写（architect）· `feedback_appender.VALID_KINDS` 另一命名空间（backlog `planner-feedback-kind-vocabulary-single-source`）· design §4 提到的 critic（arch 档）建议未执行（用户未要求；已在交接文档 §2.B 登记） |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 9/9 AC 通过，无返工。
- 判定文件：`.rddf/state/verifier/.ac-verdict-wire-builder-acfail-routing-to-planner-feedback.json`（`codebase_commit = a9a56604`，verdict 9 条全 pass；`validate_verdict_completeness` ⇒ complete；已写 worktree（gate root）与主仓（state root）两处）。

## 7. 下一步

P3 归档（`phase3_archive.sh`）：合入 `openspec/wire-builder-acfail-routing-to-planner-feedback` ⇒ `openspec archive` ⇒ 分支/worktree 清理 ⇒ `rddf migrate-improvement-status --apply` ⇒ 提交归档产物。
