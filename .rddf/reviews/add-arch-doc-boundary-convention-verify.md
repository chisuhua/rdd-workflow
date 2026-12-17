# 验收报告 — add-arch-doc-boundary-convention

> 实现分支：`openspec/add-arch-doc-boundary-convention`（tip `869cfaa0`，已合入 master `8e35cd44`）
> 归档：`2026-12-17-add-arch-doc-boundary-convention`
> 已用轮次：**1**（预算 3）
> 判定文件：`.rddf/state/verifier/.ac-verdict-add-arch-doc-boundary-convention.json`（`codebase_commit = 869cfaa0`）

## 1. 判据来源

`openspec/changes/add-arch-doc-boundary-convention/proposal.md` 的 `## Acceptance` 段 —— **5 条**（AC-1 … AC-5）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（边界表结构化落盘）** | **pass** | `pytest tests/unit/test_arch_doc_boundary_convention.py` ⇒ 6 passed；`test_boundary_table_has_required_types_and_nonempty_cells` 结构化解析表：表头 `[Type, Location, Write, Do not write]`、3 个必需 type 键（`ADR` / `theme doc` / `implementation / process artifacts`）、每行 4 格非空、`Do not write` 锚点（`implementation steps` + `process`/`ledger`、`decision rationale`、`decision record`）逐行命中；缺键时断言消息指名缺哪个 type 键 |
| **AC-2（theme doc 定位改写）** | **pass** | `test_theme_doc_intro_rewritten`：intro block（首个 `## ` 之前）不含 `intent + trade-offs`，含 `Decision rationale and alternatives belong to the ADRs`；负向断言仅作用该 block（不碰 `docs/superpowers/**` 历史残留） |
| **AC-3（同步口径统一 + 无悬空引用）** | **pass** | `test_update_convention_sync_strength_and_triggers` / `test_skill_sync_sections_use_must_and_no_dangling_reference` / `test_update_convention_anchor_resolves`：SKILL 两段无 `建议`、含 `必须`/`must`；README 保留 `must` + 5 触发词（new adr / status / supersede / skill / handoff）+ one-way + `adr_index_generator.py`；`grep -rn "ADR-0057 §Update Convention" docs skills` 零命中；锚点 `update-convention` 解析到真实标题；SKILL 指向 `docs/architecture/README.md#update-convention` |
| **AC-4（Primary ADRs 归属三处一致）** | **pass** | `test_primary_adrs_ownership_three_way_consistent`：README Doc Map 表头含 `Primary ADRs` 列 + rdd-arch SKILL 模板不含 `## Primary ADRs` 段 + rdd-planner SKILL 保留「theme doc 不含 `## Primary ADRs`」断言 —— 同一测试内三者同时断言 |
| **AC-5（链接 + 门 + 回归）** | **pass** | `check_md_links.py --all` / `--adr-refs docs/architecture` / `--versions docs/architecture` 三条 rc=0（397 / 19 / 19 files）；新增测试 6 passed；`./test.sh --gates` ALL PASSED（`openspec validate --all` 175 passed / 0 failed）；`./test.sh --full --regression`：pytest unit **4263 passed / 5 skipped**、integration **201 passed**、未评估 0、已知失败 4、新增失败 8（见下方 caveat —— 8 条均在主仓 HEAD `969682b1` 无本次改动时复现，本 change 引入的回归 = 0） |

### AC-5 caveat（归档前回归）

修复后全量回归（`BATS_TIMEOUT=300 BATS_TIMEOUT_RETRY=300 ./test.sh --full --regression`）报 **新增失败 8**，逐条在主仓 HEAD `969682b1`（无本次改动）复现：

| 条数 | 失败 |
|---|---|
| 2 | doctor SKILL 缺 `planner-feedback` 文档（行数 / 文档齐全） |
| 1 | layout: rdd-doctor usage 行漏列 `planner-feedback` |
| 3 | `arch-done` 反馈 recompute（`state root is not canonical`） |
| 1 | `phase2_no_broken_refs: all SKILL.md source lines resolve to existing files`（rdd-quick SKILL 的 source 行） |
| 1 | `v4 E2E 8/10`（feedback routing 断言） |

- 均**非本 change 引入**（主仓复现相同）；沿用既有先例 `fix-worktree-root-resolver-contract-verify.md`：不刷新 `KNOWN_FAILURES.txt` 吸收失败。
- 首轮回归暴露的 **1 条真实回归**：`skill-layer1: no SKILL.md references ../docs/ or ../../docs/` —— 本 change 在 `skills/rdd-arch/SKILL.md:454` 引入 `../../docs/architecture/README.md#update-convention` 链接。已改为行内代码 `` `docs/architecture/README.md#update-convention` ``（worktree commit `869cfaa0`），AC-3 断言仍通过；修复后该 bats 3/3 ok、首轮回归中的它已消失。
- 首轮 bounce 另有 1 个未评估慢文件（`test_lightweight_branch_and_archive.bats` rc=124，120s 超时）—— 提高预算到 300s 后 28/28 ok，修复后回归未评估 = 0。

## 3. 全量验证

- worktree `./test.sh --gates --no-color` ⇒ ALL PASSED（openspec validate --all 175/175）
- worktree `./test.sh --full --regression` ⇒ unit 4263 passed / 5 skipped、integration 201 passed；bats 已评估 260/260
- `pytest tests/unit/test_arch_doc_boundary_convention.py -q` ⇒ 6 passed
- `bats tests/integration/test_skill_layer1_self_contained.bats` ⇒ 3/3 ok
- `check_md_links.py --all / --adr-refs / --versions` ⇒ 全 rc=0

## 4. 实施期注记

- `openspec_tracked=false` ⇒ 归档前需手工 `git merge --no-ff openspec/add-arch-doc-boundary-convention`（`archive_premerge_check` 要求分支已合入 master）。
- `skills/rdd-arch/SKILL.md` 对 README 的指向改为行内代码路径（非 Markdown 相对链接），满足 skill 层自包含约束（`test_skill_layer1_self_contained.bats`）同时不失 AC-3 锚点指向。
- 语料快照刷新至 372 份（`tests/fixtures/proposals_corpus_snapshot.json`）。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 | 无（本次 diff 仅 `docs/architecture/README.md`、`skills/rdd-arch/SKILL.md`、新增单测、语料快照、plan/improvement 文本） |
| 临时调试日志 / print | 无；SKILL 内既有 print 片段为改动前内容（不在本 change diff） |
| 被 skip 的测试 / 未替换的 mock | 新增测试无 skip/xfail，无 mock |
| 临时 fallback 分支 | 无 |
| 范围外遗留 | 8 条主仓既有红 + 慢文件超时已在 caveat 记录，不属本 change 范围 |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 5/5 AC pass（AC-5 带上述 caveat）
