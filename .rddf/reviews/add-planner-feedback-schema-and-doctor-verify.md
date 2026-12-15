# 验收报告 — add-planner-feedback-schema-and-doctor

> 角色：builder（主会话 general，门控按 general 执行；P2/P3 走 `rdd-builder` skill 增强层）
> 实现分支：`openspec/add-planner-feedback-schema-and-doctor`（tip `331afd1f`）
> worktree：`.rddf/wt/add-planner-feedback-schema-and-doctor`
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/add-planner-feedback-schema-and-doctor/proposal.md` 的 `## Acceptance` 段 —— **13 条**（AC-1 … AC-13），逐条对应 improvement 的「## 验收标准」。无其它判据源（用户本轮未追加验收条件；ADR-0042/0043 只提供背景，不含本 change 的 AC）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| AC-1 schema 存在且接受现状文件 | **pass** | `_lib/schemas/planner_feedback_schema.json` 存在；对**真实** `.rddf/state/.planner-feedback.json`（221 条）执行 `jsonschema.validate` ⇒ **零错误**（实测输出「AC-1: 真实文件（221 条）⇒ jsonschema 零错误」） |
| AC-2 schema ↔ dataclass/常量集合相等 | **pass** | `tests/unit/test_planner_feedback_schema.py::test_required_set_equals_dataclass_required_fields`（required 集 == `FeedbackEntry` 无默认字段集）+ `::test_enums_match_code_constants`（三个 enum == `VALID_KINDS`/`VALID_SEVERITIES`/`VALID_STATUSES`）⇒ passed |
| AC-3 S2 判别力 | **pass** | `::test_summary_mismatch_is_reported`：改 status 不改 summary ⇒ 恰 1 条 `S2:` finding（message 含两侧数字）；改回 ⇒ 0 条 ⇒ passed |
| AC-4 S1 判别力（按 check id） | **pass** | `::test_malformed_entry_is_reported_with_its_id`（恰 1 条 `S1:` + 含 `pf-bad-001`）+ `::test_extra_key_is_rejected`（items `additionalProperties:false` ⇒ 多键被 schema 拒）⇒ passed |
| AC-5 结构守卫绿 + CLI 退出码 0 | **pass** | `tests/unit/test_doctor_main.py` 两项结构测试通过（`_CHECKERS` 29→30，与 checks 目录 1:1）；`python3 -m skills._lib.cli doctor --category planner-feedback` ⇒ **rc=0**（输出「All 1 categories OK」） |
| AC-6 本仓零新增且证明真跑到 | **pass** | 对**真实**文件跑 checker ⇒ **0 findings**（实测「AC-6: 真实文件 ⇒ findings = 0 条」）；`::test_category_is_registered_and_reports_checked` 断言 `categories_checked == ["planner-feedback"]`（不靠「category 不存在⇒空匹配」） |
| AC-7 `_safe_summary` 判别力 | **pass** | `::test_acknowledge_survives_one_malformed_entry`（退出码 0、`skipped 1` 出现在 stderr、正常条目状态被改、畸形条目**仍在**文件里）+ `::test_no_skip_warning_when_nothing_is_malformed`（跳过数 0 ⇒ stderr 无 `skipped`）⇒ passed |
| AC-8 S0 + 损坏不覆写 | **pass** | `::test_recompute_refuses_to_overwrite_corrupt_file`（`RuntimeError` + message 含 corrupt + **文件字节不变**）+ `::test_corrupted_file_is_critical`（doctor 报 1 条 **CRITICAL**、`snippet` 以 `S0:` 开头）⇒ passed |
| AC-9 保留规则（外部 open 条目存活） | **pass** | `::test_external_open_entry_survives_recompute`：追加 `kind=unmapped_proposal`/`status=open`/fingerprint 不在本轮产出集合的条目 ⇒ recompute 后**仍在**、`feedback_id` 不变 ⇒ passed |
| AC-10 并发守恒 + 锁纪律 | **pass** | `::test_concurrent_acknowledge_keeps_every_entry`（20 线程并发 ⇒ 无异常、条目总数守恒 20）+ `::test_lifecycle_functions_do_not_nest_public_read_write`（4 个生命周期函数在锁内不得调公共 read/write ⇒ 静态断言）⇒ passed |
| AC-11 不进任何 gate | **pass** | `::test_category_is_not_part_of_any_gate`：遍历 `_GATES`，断言 `"planner-feedback" not in gate["categories"]` ⇒ passed（CI gate 显式列举 ⇒ 新 category 不被跑到） |
| AC-12 `--recompute` 单临界区 | **pass** | `::test_recompute_branch_uses_single_critical_section`：分支内只出现 `recompute_planner_feedback`，不出现 `write_planner_feedback`，也不出现**未被 `re` 前缀**的 `compute_planner_feedback(` ⇒ passed |
| AC-13 判别力自证 | **pass** | **实测回退实验**：`git checkout HEAD~2 -- _lib/planner_feedback.py`（还原改动前文件）⇒ 恰 3 条变红 —— `test_acknowledge_survives_one_malformed_entry`（AC-7）、`test_recompute_refuses_to_overwrite_corrupt_file`（AC-8）、`test_external_open_entry_survives_recompute`（AC-9）；还原后 7 条全绿 |

## 3. 全量验证

| 检查 | 结果 |
|---|---|
| `python3 -m pytest tests/unit/ -q` | **4091 passed · 4 skipped · 0 failed**（实施前基线 4068 passed / 3 skipped ⇒ 新增 23 条用例） |
| `./test.sh --gates` | **ALL PASSED**（隔离门 / ruff / mypy strict / doctor structural / markdown drift / ADR shape / openspec validate 175 items） |
| `openspec validate <change> --strict` | valid（4 个 change 全 valid） |

## 4. 失败项与路由建议

**无失败项。** 实现期发现并当场修掉的两处（已进提交，非遗留）：

1. **`adr_fingerprint` 为 null** —— 实测真实文件 221 条的 `computed_from.adr_fingerprint` **全是 null**（无 arch handoff ADR 指纹时）⇒ schema 原写 `"type": "string"` 会让**真实文件**校验失败 ⇒ 改为 `["string", "null"]`（提交 `331afd1f`）。教训：worktree 里没有真实 state 文件（gitignored），该形态只能靠**对真实文件实测**发现 ⇒ 已把测试 fixture 改成真实的 null 形态，使后续回归能自动抓到。
2. **既有测试锁定旧行为** —— `tests/unit/test_planner_feedback_writer.py::test_compute_planner_feedback_handles_corrupted_feedback_file` 断言「损坏时 compute 从零重建」。调整实现：**compute 保持宽容**（它不写盘），**写路径（recompute）才 fail-closed**（拒绝覆写）⇒ 既有测试保持绿，AC-8 仍然成立。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / FIXME / 半截实现 | 本次新增文件内无 |
| 临时调试日志 | 无（新增代码无 `print` 调试残留；`_warn_skipped` 的 stderr 是**契约的一部分**（AC-7 要求可观察），非调试残留） |
| 被 skip 的测试 | 1 条：`test_schema_accepts_the_real_repo_file_when_present`（worktree 无该 gitignored 文件 ⇒ skip；主仓会跑）—— **是条件 skip，不是遗留** |
| 未替换的 mock | 无 |
| 临时 fallback 分支 | 无 |
| 范围外未处理 | 本 change **不改** `route_feedback` 写入形态（接线 change 的 scope）、不改 handoff schema、不进任何 gate —— 均在 proposal 的边界里写明 |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 13/13 AC 通过，无返工。
- 判定文件：`.rddf/state/verifier/.ac-verdict-add-planner-feedback-schema-and-doctor.json`（`codebase_commit = 331afd1f`，verdict 13 条全 pass，`validate_verdict_completeness` ⇒ complete=True；已写入 **worktree（gate root）与主仓（state root）** 两处）。

## 7. 下一步

P3 归档（`phase3_archive.sh`）：合入 `openspec/<change>` 分支 ⇒ `openspec archive` ⇒ 分支清理 ⇒ `mark_iteration_archived` ⇒ `post_archive_cleanup`。**归档门已备齐**：AC 归档门所需的 verdict cache（SHA 绑定实现分支 tip，完整性校验通过）+ 合入门所需的工作树提交（`893de2a6` / `331afd1f`）。
