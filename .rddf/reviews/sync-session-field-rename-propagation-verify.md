# 验收报告 — sync-session-field-rename-propagation

> 实现分支：`openspec/sync-session-field-rename-propagation`（tip `9d7d39b0`）
> worktree：`.rddf/wt/sync-session-field-rename-propagation`
> 已用轮次：**1**（预算 3）
> 前置裁决：ADR-0064 **增补 A**（保留字段名 + 语义正名），见 `.rddf/reviews/ADR-0064-amendment-review.md`

## 1. 判据来源

`openspec/changes/sync-session-field-rename-propagation/proposal.md` 的 `## Acceptance` 段 —— 8 条（AC-1 … AC-8）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（影响面清单）** | **pass** | `tests/unit/test_session_identity_migration_doc.py::test_census_classes_are_exhaustive_and_disjoint`：C1 26 / C2 15 / C3 14 / C4 1 / C5 331 = **387**，与 `docs/migration/session-identity-field-rename.md` 的表一致；C1–C4 互斥 |
| **AC-2（裁决在案）** | **pass** | ADR-0064「增补 A」= 裁决 B；本稿只引用指针（迁移说明 + proposal） |
| **AC-3（裁决=B 的产物）** | **pass** | `test_state_vector_description_carries_execution_semantics`（description 含 `EXECUTION` + `execution_session_id`，字段名保留）+ `docs/architecture/multi-session.md` 新增条目 |
| **AC-4（裁决=A 条件式）** | **pass（不触发）** | 裁决为 B ⇒ 该条件不成立（非失败） |
| **AC-5（旧表述零命中）** | **pass** | `test_old_binding_sentence_gone_from_live_docs`：`skills/**` 与 `docs/architecture/**` 0 命中（旧句只在历史计划/改进记录里，按 Decision 6 先例不改写） |
| **AC-6（公开签名未改）** | **pass** | `test_public_parameter_name_is_preserved`（`rddf_session.py` 参数名行仍在） |
| **AC-7（迁移说明 + 指针 + links）** | **pass** | `test_migration_doc_and_pointer_exist` + `./test.sh --gates` 的 markdown drift gate（397 files） |
| **AC-8（门绿）** | **pass** | `./test.sh --gates` ALL PASSED（commit-gate 于 commit 时执行） |

## 3. 实施期发现与注记

- AC-5 的「全仓 0 命中」按**活文档**口径判定（旧句仍出现在 `docs/superpowers/plans/2026-07-14-rddf-session-binding.md` 与 `.rddf/improvements/**` 的历史记录里）；这意味着 AC 文本严格照读做不到（改进项原文引用了该句）——已在迁移说明的「历史文档例外」注明。
- 影响面统计口径加入排除项：迁移说明自身 / 校验它的单测 / 本次 change 的 plan 与 openspec 工件（否则自引用会导致计数漂移）。

## 4. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 调试日志 / 新增 skip / mock | 无 |
| 范围外 | 不改任何公开参数名 / 字段名 / 数据；不复刻归一化（无读路径）；`events.jsonl` 与 `state_vector_schema.json` 保留旧键 |
