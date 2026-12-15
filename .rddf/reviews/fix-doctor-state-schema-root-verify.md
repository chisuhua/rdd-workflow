# 验收报告 — fix-doctor-state-schema-root

> 实现分支：`openspec/fix-doctor-state-schema-root`（tip `978294c8`）
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/fix-doctor-state-schema-root/proposal.md` 的 `## 验收标准` 段 —— 5 条（AC-1 … AC-5）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（误报归零）** | **pass** | `tests/unit/test_state_schema_check.py:304` `test_no_lib_project_no_schema_not_found`：无 `_lib/` 临时项目写 3 个已知 state 文件 ⇒ 断言无 `not found` finding；`pytest tests/unit/test_state_schema_check.py -q` ⇒ 16 passed |
| **AC-2（校验真的执行）** | **pass** | `:314` `test_no_lib_project_validation_actually_runs`：`changes: "not-a-list"` ⇒ CRITICAL；另 `doctor.sh --category state` on diseased fixture ⇒ `1 CRITICAL: 'current_phase' is a required property`（改前是 `schema iteration_schema.json not found`） |
| **AC-3（override 与去重）** | **pass** | `:281` no-`_lib` ⇒ 包根；`:287` 项目 `_lib/schemas/iteration_schema.json` ⇒ 返回项目根（override）；`:296` symlink ⇒ `resolve()` 后 == 包根；`:325` `test_project_override_schema_used` 验证 override 真的生效 |
| **AC-4（回归）** | **pass** | `bash skills/rdd-doctor/scripts/doctor.sh --category state` 改前 0 findings / 改后 0 findings（All categories OK） |
| **AC-5（判别力自证）** | **pass** | 临时把 `_resolve_schema_file` 换成 project-root-only 旧行为 ⇒ 2 failed（AC-1 / AC-2 用例）；恢复后 16 passed |

## 3. 全量验证

| 检查 | 结果 |
|---|---|
| `python3 -m pytest tests/unit/test_state_schema_check.py -q` | 16 passed |
| `bats tests/integration/test_rdd_doctor_fixtures.bats` | 4/4 ok（测试断言由旧 `schema ... not found` 更新为新行为 `'current_phase' is a required property`） |
| `python3 -m pytest tests/unit/ -q` | 4181 passed, 2 skipped（1 条既有失败 `test_openspec_validate_any_active_change` 由缺 `.openspec.yaml` 引起，已补 `skip_specs: true` 后 39 passed） |
| `./test.sh --gates` | ALL PASSED |
| commit gate (`./test.sh --gates` + `./test.sh --quick`) | 通过（commit `978294c8`） |

## 4. 实施期发现与处置

1. **`_check_tasks_total_presence` 对非 list `changes` 崩溃**（AttributeError）—— 由 AC-2 的非法 `changes: "not-a-list"` 用例暴露；加 `isinstance(changes, list)` 防御（属于让 AC-2 成立的必要健壮性修复）。
2. **新 change 缺 `.openspec.yaml`** ⇒ `openspec validate --all` 失败（`Change must have at least one delta`）—— 本 change 无既有 capability 可 MODIFIED（grep 过 `openspec/specs/`），按先例落 `.openspec.yaml` 的 `skip_specs: true`。
3. **集成 bats 断言锁旧行为**（`tests/integration/test_rdd_doctor_fixtures.bats:50` 期待 `schema iteration_schema.json not found`）—— 行为已改，断言改为新 finding 文案。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 | 无 |
| 调试日志 | 无 |
| 被 skip 的测试 | 无本次新增 skip |
| 未替换 mock | 无 |
| 范围外已知项 | `_check_schema_version_metadata`（`:78` 恒死子检查）按 improvement 的 metis M1-2 登记保持未动（backlog：doctor-state-schema-version-metadata） |
