# 验收报告 — fix-theme-doc-p0-source-contract-drift

> 实现分支：`openspec/fix-theme-doc-p0-source-contract-drift`（tip `d9727db5`）
> worktree：`.rddf/wt/fix-theme-doc-p0-source-contract-drift`
> 已用轮次：**1**（预算 3）

## 1. 判据来源

`openspec/changes/fix-theme-doc-p0-source-contract-drift/proposal.md` 的 `## Acceptance` 段 —— 7 条（AC-1 … AC-7）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（六处逐条改到位）** | **pass** | `tests/integration/test_theme_doc_p0_contract.bats` AC-1 row1..row6 全 ok（按锚点文本断言） |
| **AC-2（守卫判别力）** | **pass** | bats AC-2 ①②③④：注入红（指名 file:line）/ 移除绿 / 白名单不误伤 / 零扫描报红 |
| **AC-3（口径可机读）** | **pass** | bats AC-3 断言 `SUPERSEDED_TERMS` 三项 + `SUPERSEDED_NARRATIVE_MARKERS` + `SUPERSEDED_EXCLUDED_PREFIXES == ("docs/adr/", "openspec/")` + `SUPERSEDED_WHITELIST` |
| **AC-4（已接线）** | **pass** | `test.sh:267` 与 `.github/workflows/test.yml:116` 各含 `check_md_links.py --superseded-citations` |
| **AC-5（集合不腐化）** | **pass** | `_adr_superseded_claims()` 从 docs/adr `**Supersedes**` 行提取 3 三元组 ⊆ `SUPERSEDED_TERMS`（bats AC-5 断言） |
| **AC-6（盲区成文）** | **pass** | `--help` 文本含 `(Decision N)` 与 `docs/adr/**`（bats AC-6） |
| **AC-7（门绿 + 无新增失败）** | **pass** | `./test.sh --gates` ALL PASSED（含新守卫）；openspec validate 175/175 |

## 3. 判别力自证

临时把 `_line_cites_term` 短路为 `return False` ⇒ AC-2① 注入红用例变红；恢复后 14/14 ok。

## 4. 实施期发现与处置

1. 去掉 `(planned)` 后 `--versions` 的 F1 判据把 `v4.0.2` 判为「undefined workflow version」 ⇒ `KNOWN_WORKFLOW_VERSIONS` 追加 `"4.0.2"`（版本已实际落地）。
2. 本 change 需 `.openspec.yaml` `skip_specs: true`（openspec validate 要求至少一个 delta 或 skip_specs）。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 调试日志 / 新增 skip / mock | 无 |
| 已知盲区 | 裸 `(Decision N)` 形态不覆盖（已写入 --help） |
| 范围外 | `docs/adr/**`、`openspec/**` 排除（成文）；不造通用同步器；`phase0_approval.sh` 未动 |
