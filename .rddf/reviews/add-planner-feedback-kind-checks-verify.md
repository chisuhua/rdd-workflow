# 验收报告 — add-planner-feedback-kind-checks

> 角色：build agent（主会话 general，门控按 general 执行；P2/P3 走 `rdd-builder` skill 增强层）
> 实现分支：`openspec/add-planner-feedback-kind-checks`（tip `74b8f038`）
> worktree：`.rddf/wt/add-planner-feedback-kind-checks`
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/add-planner-feedback-kind-checks/proposal.md` 的 `## Acceptance` 段 —— **9 条**（AC-1 … AC-9）。用户本轮未追加验收条件；`design.md` §5 的 Verification 是对这 9 条的判据说明，不含新判据。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（三种 kind 真的产出）** | **pass** | `tests/unit/test_planner_feedback_kind_checks.py::test_all_four_kinds_are_emitted`：fixture（2 active Theme + 1 悬空 project + handoff 与磁盘 ADR 不一致 + 1 条无 theme 的 improvement）⇒ `_kinds(data)` **恰为** `{unmapped_proposal, roadmap_staleness, coverage_gap, adr_drift}`。**先红后绿**：实现前同一文件跑出 **10 failed / 10 passed**（缺检测器） |
| **AC-2（id 归一 + 模板排除）** | **pass** | `test_three_digit_adr_ids_do_not_produce_false_positives`（3 位仓 + project.yaml pattern + handoff `["001"]` ⇒ 无 drift）+ `test_template_adr_is_excluded`（磁盘 `0000`+`0001`、handoff `0001` ⇒ 0 条——模板不计）+ `test_template_only_repo_produces_no_drift`（磁盘只有 0000 ⇒ 不产 adr_drift）+ `test_three_digit_missing_adr_is_critical`（缺 999 ⇒ 1 条 critical）。`_normalize_adr_id` 去前导零 ⇒ 3/4 位仓同构 |
| **AC-3（方向二分 + pending 子集）** | **pass** | ① `test_pending_ids_count_as_recorded`（pending 在磁盘 ⇒ 无 critical）；② `test_disk_ahead_of_handoff_is_warning`（severity=warning；message 含 `2026-08-15`；不含 `ADR-0000`；不含差额数字）；③ `test_handoff_referencing_missing_adr_is_critical`；④ `test_both_directions_produce_two_entries_with_different_severity`（2 条，severity 集合 == {critical, warning}） |
| **AC-4（哨兵）** | **pass** | `test_no_roadmap_produces_no_roadmap_kinds`（无 roadmap ⇒ 两类 roadmap kind 均 0）+ `test_empty_skeleton_table_produces_no_roadmap_kinds`（有 roadmap 无 Phase Skeleton 段 ⇒ 均 0）+ `test_no_handoff_produces_no_adr_drift` |
| **AC-5（别名等价类）** | **pass** | `test_attaching_to_fragment_alias_clears_the_gap`（skeleton `提案生成阶段 — 自动跨仓分析 (A1/A2/A3)` + 提案 attach 到 fragment 别名 `提案生成阶段 — 自动跨仓分析` ⇒ 不报 coverage_gap）+ `test_removing_the_alias_project_restores_the_gap`（拿掉 ⇒ 1 条）。见 §4 发现 1（等价类的正确归一不是 phase_id 归组） |
| **AC-6（本仓性质断言）** | **pass** | **主仓 `--recompute` 后实测**：`python3 -m skills._lib.cli planner feedback --recompute` ⇒ 221 → **227** 条 = 221 `unmapped_proposal` + 1 `roadmap_staleness`(warning) + 4 `coverage_gap`(info) + 1 `adr_drift`(warning)；summary = `{open_critical: 150, open_warning: 73, open_info: 4}`。性质断言逐条 PASS：① 每条 `roadmap_staleness` 的 theme ∉ `list_valid_projects()`；② 无条目含 `多方对称与回归`；③ `coverage_gap` 全 `severity == info` 且每条主题的等价类内 0 提案；④ `adr_drift` warning 的 message 含 `arch_complete_at`（`2026-08-15T16:40:59.312736+00:00`）且无差额数字。另 `test_repo_level_properties_hold` 在 worktree 内 **skip**（无 gitignored state） |
| **AC-7（computed_from / stale）** | **pass** | `test_new_entries_carry_computed_from_and_are_not_stale`：连续两次 compute，新 kind 条目 `computed_from` ⊇ `{state_revision, arch_handoff_revision}` 且 `stale is False` |
| **AC-8（幂等与 id 稳定）** | **pass** | `test_feedback_ids_are_stable_across_computes`：两次 compute 的 `feedback_id` 集合与 kind 集合均相等 |
| **AC-9（既有检测不回归）** | **pass** | `test_unmapped_proposal_detection_is_unchanged`（1 条 critical，severity 规则未变）+ 本仓实测：`--recompute` 前后 `unmapped_proposal` 均 **221** 条 |

## 3. 全量验证

| 检查 | 结果 |
|---|---|
| `python3 -m pytest tests/unit/ -q` | **4157 passed · 5 skipped · 0 failed**（实施前基线 4108 / 4 ⇒ +21 条用例，+1 skip 是 AC-6 的本仓用例） |
| `python3 -m pytest tests/unit/test_*planner* tests/unit/test_*feedback*` | 282 passed · 2 skipped（改名 `_theme_key` 归组后复跑） |
| `./test.sh --gates` | **ALL PASSED**（隔离门 / ruff / mypy strict / doctor structural / markdown drift / ADR shape / openspec validate 175 项） |

## 4. 实施期发现与处置

1. **等价类不能按 `phase_id` 归组（design D-2 的措辞与数据不符）** —— 按 `phase_id` 归组时首次在主仓实测得到 **0 条 `coverage_gap`**（与 design「Phase Skeleton 中 4 个 active 主题的等价类内 0 条 proposal」矛盾），因为一个 phase 有**多个并列主题**（phase-1 有 3 个、phase-2 有 3 个）：任一主题有 active 提案就把整组判为 covered。处置：`_theme_key()` 把 theme 归一到「去掉**尾部**括号备注」的键（`提案生成阶段 — 自动跨仓分析 (A1/A2/A3)` 与 fragment 别名 `提案生成阶段 — 自动跨仓分析` 同键；`定时循环与事件触发` 与 `完整多会话支持` 不同键）⇒ 实测恰 **4 条** coverage_gap，与 design 一致；AC-5 的两条用例仍通过。
2. **空集哨兵必须显式**：无 roadmap ⇒ `list_valid_projects()` 为空 ⇒ 每条 `active_projects` 都会「悬空」⇒ `roadmap_staleness` 会批量假报。处置：`skeleton` 为空时两类 roadmap kind **均不产出**（AC-4 的 2 条用例覆盖）。
3. **`adr_drift` 两方向同时出现时不得互斥**：初版写成 `if extra and not missing`（critical 优先）⇒ 被 `test_both_directions_produce_two_entries_with_different_severity` 抓出（AC-3 ④ 要求 2 条）。处置：两段独立 `if`。
4. **fragment 的 `主题` 列表 yaml 解析会切坏**：`主题: [多方对称与回归, 多方对称 + 回归 (P1-P3, 后续)]` 里的 `(P1-P3, 后续)` 被 yaml 切成 `多方对称 + 回归 (P1-P3` + `后续)`（既有 `planner_attach._fragment_themes` 同行为）。不影响本实现：等价类以 `_theme_key` 归组，多出来的碎拼写只是额外别名项；`list_valid_projects` 合法集照旧由既有函数给出。
5. **`list_valid_projects` / `_resolve_adr_pattern_for_caller` 要 `Path` 而不是 `str`**（传 str 会 `TypeError`）—— 实现里统一 `Path(project_root)`。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / FIXME / 半截实现 | 无 |
| 调试日志 | 无（新增代码无 print） |
| 被 skip 的测试 | 1 条：`test_repo_level_properties_hold`（worktree 无 gitignored state ⇒ skip；主仓会跑）—— 条件 skip，不是遗留 |
| 未替换的 mock | 无（全部真实数据/fixture） |
| 临时 fallback | 无；`skeleton` 空哨兵与 `ImportError` 兜底（`_parse_phase_skeleton` / `_valid_project_ids` / `adr_catalog`）是有意 fail-closed 降级，不产生条目 |
| 范围外未处理 | ADR 状态解析（backlog `adr-catalog-adr-status-parse`）、roadmap Status 词表（`roadmap-theme-status-vocabulary`）、阻断门（`planner-feedback-gating-policy`）、`VALID_KINDS` 不变（仍 4 种）—— 均按边界明写「不做」 |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 9/9 AC 通过，无返工。
- 判定文件：`.rddf/state/verifier/.ac-verdict-add-planner-feedback-kind-checks.json`（`codebase_commit = 74b8f038`，verdict 9 条全 pass，`validate_verdict_completeness` ⇒ complete；已写 worktree（gate root）与主仓（state root）两处）。

## 7. 下一步

P3 归档（`phase3_archive.sh`）：合入 `openspec/add-planner-feedback-kind-checks` ⇒ `openspec archive` ⇒ 分支/worktree 清理 ⇒ `rddf migrate-improvement-status --apply` ⇒ 提交归档产物。
