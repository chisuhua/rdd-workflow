# 验收报告 — fix-proposal-generator-acceptance-criteria-alias

> 实现分支：`openspec/fix-proposal-generator-acceptance-criteria-alias`（tip `d0f2307a`）
> 执行模式：lightweight（`files=2<=2 AND tasks=2<=3`）
> 已用轮次：**1**（预算 3）
> 判定文件：`.rddf/state/verifier/.ac-verdict-fix-proposal-generator-acceptance-criteria-alias.json`（`codebase_commit = d0f2307a`）
> 审查记录：metis 1 轮（planner 批准阶段，见 improvement `## metis 结论`）

## 1. 判据来源

`openspec/changes/fix-proposal-generator-acceptance-criteria-alias/proposal.md` 的 `## Acceptance` 段 —— **4 条**（AC-1 … AC-4）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（两处候选表同改 · 判别性）** | **pass** | 修复前：`pytest tests/unit/test_generate_full_proposal.py -q -k "acceptance_criteria_alias or four_acceptance or candidate_priority or both_acceptance"` ⇒ **3 failed / 4 passed（RED）**；修复后 ⇒ 36 passed；`test_both_acceptance_candidate_lists_include_alias` 断言源码两处 `_extract_section` / `_extract_section_raw` 候选表均含 `"Acceptance Criteria"` |
| **AC-2（逐字节一致）** | **pass** | `test_acceptance_criteria_alias_extracts_ac_and_is_byte_identical`：输出无 `TBD`；`## Acceptance` 段正文 == 源段正文（逐字节） |
| **AC-3（四标题逐例不回归 + 候选序）** | **pass** | `test_all_four_acceptance_headings_are_recognized`（`验收` / `验收标准` / `Acceptance` / `Acceptance Criteria` 4/4）；`test_acceptance_candidate_priority_first_match_wins`（同时有 `## Acceptance` 与 `## 验收标准` ⇒ 取 `验收标准`；候选序 `["验收","验收标准","Acceptance","Acceptance Criteria"]`） |
| **AC-4（门）** | **pass** | `./test.sh --gates` ALL PASSED（openspec validate 175/175）；`./test.sh --full --regression` ALL PASSED（未评估 0 / 已知失败 4 / **新增失败 0**；unit 4273 passed / 2 skipped；integration 201 passed） |

## 3. 全量验证

- `./test.sh --gates --no-color` ⇒ ALL PASSED
- `BATS_TIMEOUT=300 BATS_TIMEOUT_RETRY=300 ./test.sh --full --regression --no-color` ⇒ ALL PASSED（0 新增失败）
- `pytest tests/unit/test_generate_full_proposal.py tests/unit/test_generate_full_proposal_corpus.py -q` ⇒ 36 passed

## 4. 实施期注记

- 两处候选表同改（`:370` `acceptance` 与 `:375` `_acceptance_raw`）；候选序定案 `["验收","验收标准","Acceptance","Acceptance Criteria"]`；`_extract_section` 精确匹配语义未动。
- improvement 未声明 `**delta**` ⇒ 新增 `.openspec.yaml` 设 `skip_specs: true`（`openspec validate` 否则报「Change must have at least one delta」）。
- 括号后缀形态（`## 验收标准（Acceptance Criteria）`）与别名单一真源不在本 change（`另案（backlog：ac-section-heading-alias-single-source）`）。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 | 无（diff 仅 2 个文件 + plan/.openspec.yaml） |
| 临时调试日志 / print | 无新增 |
| 被 skip 的测试 / 未替换的 mock | 无新增 skip；新测试无 mock |
| 临时 fallback | 无 |
| 范围外 | verifier 解析语义 / 生成器整体重构 / 括号后缀 / 精确匹配语义改动 —— 均按 Out of Scope 未动 |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 4/4 AC pass
