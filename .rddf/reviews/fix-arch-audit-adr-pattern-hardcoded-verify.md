# 验收报告 — fix-arch-audit-adr-pattern-hardcoded

> 实现分支：`openspec/fix-arch-audit-adr-pattern-hardcoded`（tip `e60d694f`）
> worktree：`.rddf/wt/fix-arch-audit-adr-pattern-hardcoded`
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/fix-arch-audit-adr-pattern-hardcoded/proposal.md` 的 `## 验收标准` 段 —— 5 条（AC-1 … AC-5）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（小写仓）** | **pass** | `tests/unit/test_arch_audit_check.py::test_adr_inventory_lowercase_repo_honors_handoff_pattern`（`adr-0001-x.md` + handoff `adr_pattern: adr-*.md` ⇒ `1 ADRs` / `latest: ADR-0001`）+ `test_adr_catalog.py::test_discover_adr_files_lowercase_handoff` |
| **AC-2（大写仓不回归）** | **pass** | `test_adr_inventory_uppercase_repo_unchanged` + 既有 `test_adr_inventory_with_adrs_returns_summary`（3 ADRs / latest ADR-0003 / superseded 1）全绿 |
| **AC-3（回退三场景）** | **pass** | `test_discover_adr_files_fallback_missing_handoff`、`test_discover_adr_files_fallback_empty_and_invalid_pattern`、`test_adr_inventory_handoff_fallbacks`（handoff 缺失 / 空串 / `^adr-\d{4}` 均回退候选探测并命中 1） |
| **AC-4（混存仓 + 跨消费者一致）** | **pass** | `test_adr_inventory_mixed_candidates_and_catalog_agree`：无 handoff 时取大写那类 = 2 且 `len(scan_adr_catalog)==2`；handoff `adr_pattern=adr-*.md` 时两侧都为 1（latest ADR-0003） |
| **AC-5（判别力自证）** | **pass** | 临时把 `_check_adr_inventory` 的发现还原成 `glob("ADR-*.md")` ⇒ 3 failed（lowercase / fallbacks / mixed_and_catalog_agree）；恢复后 39 passed |

## 3. 全量验证

| 检查 | 结果 |
|---|---|
| `python3 -m pytest tests/unit/test_adr_catalog.py tests/unit/test_arch_audit_check.py -q`（worktree） | 39 passed |
| `./test.sh --gates`（commit gate 在 commit 时跑） | 通过（commit `e60d694f`） |
| `./test.sh --quick`（commit gate 在 commit 时跑） | 通过（commit `e60d694f`） |

## 4. 实施期发现与处置

1. **`discover_adr_files` 的 `adr_pattern` 是 glob，而 `scan_adr_catalog(adr_pattern=)` 是 regex**（同名不同语义）—— 新增函数只接受 glob（无通配符即跳过回落候选），`scan_adr_catalog` 的显式/w`project.yaml` regex 路径原样保留，仅在两者皆无时走 discovery（同时把默认 ID 正则改为 `re.IGNORECASE` 以容纳小写文件名）。
2. **AC-4 的初版用例在旧行为下也绿**（大写候选 glob 恰好一致）⇒ 把「handoff `adr_pattern: adr-*.md` ⇒ 双方均 1」补进同一条用例，使 AC-5 的回退实验能真实变红。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 | 无 |
| 调试日志 | 无 |
| 被 skip 的测试 | 无本次新增 skip |
| 未替换 mock | 无 |
| 范围外未动 | `arch_done_gate.sh`（门控已正确）、`adr_catalog` 对模板 `ADR-0000` 的计数口径（与本提案无关） |
