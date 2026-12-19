---
优先级: P1
来源: 2026-12-17 OpenCode 会话调用史复盘（HydraForge ses_d81f85e0）—— P0 生成 proposal 时 AC 落为 TBD
阶段: phase-2
分类: bugfix
类型: fix
主题: 阶段步骤化执行
状态: "✅ **已完成并归档**（2026-12-17 归档） · 原记录：已批准（2026-12-17 · planner 审查通过 + 修订（metis 1 轮 11 条全采纳：双 AC 段合并 / 两处候选表同改 / 候选序定案 / 逐例回归 / 快照刷新 / 括号后缀与单源别名移出 Out of Scope）· metis 真审查 1 轮）"
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**优先级**: P1 | **来源**: 2026-12-17 OpenCode 会话调用史复盘（HydraForge ses_d81f85e0） | **阶段**: phase-2 | **分类**: bugfix | **类型**: fix

**主题**: 阶段步骤化执行

## metis 结论（planner 阶段固定审查者 · 1 轮）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **两处候选表** | `generate_full_proposal.py:370`（`acceptance`）与 `:375`（`_acceptance_raw`，ADR-0065 AC-2 逐字节一致路径）是**两套提取**；只改一处会让字节一致路径回退 | **采纳**：In Scope 写明两处同改；AC-1 同时断言两处都覆盖 `Acceptance Criteria` |
| M-2 **双 AC 段自身违规** | 草稿同时写 `## Acceptance` 与 `## 验收标准`；按候选项序 `["验收","验收标准","Acceptance"]` 只取到后者 ⇒ 本 bug 的核心 AC 被静默丢弃 | **采纳**：合并为单一 `## Acceptance` 段（本文件已修） |
| M-3 候选序位置未定 | 候选表有序（先命中者胜），`Acceptance Criteria` 插在哪未写 | **采纳**：定案插在 `Acceptance` 之后（`["验收","验收标准","Acceptance","Acceptance Criteria"]`），并在测试固定优先级 |
| M-4 括号后缀形态 | 仓内存在 `## 验收标准（Acceptance Criteria）`（`deps-driven-execution-mode.md:381`）；`protocol.py:39` / `quick_closeout.sh:213` 的正则允许 `(?:\s*\([^)]*\))?` 后缀 | **采纳（另案）**：本次只补精确别名 `Acceptance Criteria`；括号后缀对齐 verifier 宽松语义列入 Out of Scope，登记 `另案（backlog：ac-section-heading-alias-single-source）` |
| M-5 别名多份枚举 | AC 段头别名现至少有 4 份（`protocol.py:39`、`quick_closeout.sh:213`、`generate_full_proposal.py:370`、`:375`） | **采纳（另案）**：合并为单一真源列入 Out of Scope（`另案（backlog：ac-section-heading-alias-single-source）`），本项不顺手大改 |
| M-6 “核对/同步相关文案或注释”不可执行 | “仅限受影响范围”无法判定完成 | **采纳**：从 In Scope 删除该条 |
| M-7 “既有别名不回归”太笼统 | 无判别力 | **采纳**：AC-3 改为四种标题逐例断言（`## 验收` / `## 验收标准` / `## Acceptance` / `## Acceptance Criteria`），并写明“修复前新增用例必须红”（无该别名时产出 `TBD — 验收标准…`） |
| M-8 语料快照 | 当前 3 份新 improvement 已入库；语料快照 `tests/fixtures/proposals_corpus_snapshot.json` 需随同 PR 刷新 | **采纳**：AC 增加 `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py` 且说明草稿先 `git add`（本项自身改动已刷新快照，见批准提交） |
| M-9 测试夹具只刷 golden = 零判别力 | `test_generate_full_proposal.py` 无 `## Acceptance Criteria` 用例 | **采纳**：AC 写明须新增行为测试（非仅刷新快照）；判别力 = 修复前红 |
| M-10 Out of Scope 糊 | 草稿用 “仅限受影响范围” / “保持行为兼容” 不可判定 | **采纳**：逐条写成可判定的排除项（见 Out of Scope） |
| M-11 同一文档同时出现 `Acceptance Criteria` 与 `Acceptance` 的优先级 | 未固定 | **采纳**：由 M-3 的候选序定案固定，并在测试里断言该优先级 |

## 架构依据

`skills/rdd-builder/scripts/generate_full_proposal.py` 的 AC 抽取候选项仅为
`["验收", "验收标准", "Acceptance"]`（`:346` 注释 / `:370` 与 `:375` 两处实际调用），不包含
`Acceptance Criteria`。已归档 `fix-proposal-ac-section-mapping` 仅补了 `验收/验收标准`，
`fix-flow-drift-batch-1` 仅修了 verifier/doc 侧 regex；generator 侧仍漏匹配英文
`## Acceptance Criteria`，导致 improvement 含该标题时 P0 生成的 proposal AC 段落落为 TBD
（`generate_full_proposal.py:438-439` 的 TBD 占位）。

`_extract_section`（`:94-123`）与 `_extract_section_raw`（`:77-91`）都是**精确**匹配
`^## {escape(t)}\s*$`（不做后缀/变体匹配）。对比 verifier 侧 `_lib/verifier/protocol.py:39`
与 `_lib/quick_closeout.sh:213` 均为
`^##\s+(?:验收标准|Acceptance Criteria|Acceptance)(?:\s*\([^)]*\))?\s*$` ——
即英文 `Acceptance Criteria` 在 verifier 是合法段头、在 generator 却不是。

## 范围

### In Scope

- 在 `skills/rdd-builder/scripts/generate_full_proposal.py` 的**两处**候选表追加别名
  `Acceptance Criteria`：`:370` `acceptance = _extract_section(...)` 与 `:375`
  `_extract_section_raw(...)`（以及 `:346` 的候选项文档注释同步）。
- 候选序定案：`["验收", "验收标准", "Acceptance", "Acceptance Criteria"]`（新别名在 `Acceptance` 之后）。
- 新增回归测试：improvement 用 `## Acceptance Criteria` 时，生成的 proposal AC 段落**不是** TBD 占位，
  且内容与源段逐字节一致（ADR-0065 AC-2）；四种标题逐例断言；并断言两处候选表都覆盖。
- 若本次改动影响语料快照（`tests/fixtures/proposals_corpus_snapshot.json`），随提交刷新
  （`python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`）。

### Out of Scope

- 不改变 verifier 的 AC 解析语义（`_lib/verifier/protocol.py:39` 已覆盖该标题）。
- 不重构 proposal 生成器整体结构。
- **不处理括号后缀形态**（`## 验收标准（Acceptance Criteria）` 等）—— 与 verifier 的宽松正则对齐属
  `另案（backlog：ac-section-heading-alias-single-source）`。
- **不把别名表收敛为单一真源**（4 份枚举合并）—— 同上 `另案（backlog：ac-section-heading-alias-single-source）`。
- 不改 `_extract_section` / `_extract_section_raw` 的精确匹配语义（不加后缀正则）。

## Why

P0 自动生成 proposal 是 builder 阶段入口；AC 被误降级为 TBD 会把真实验收标准丢失到生成物之外，
迫使人工补写并破坏“立项产物一次成型”的契约。

## What Changes

- `skills/rdd-builder/scripts/generate_full_proposal.py`：`:370` 与 `:375` 的 AC 候选项均追加
  `Acceptance Criteria`（候选序 `["验收", "验收标准", "Acceptance", "Acceptance Criteria"]`）；
  同步 `:346` 注释。
- `tests/unit/test_generate_full_proposal.py`：新增 `## Acceptance Criteria` 行为用例 + 四种标题逐例回归；
  断言 `_extract_section_raw` 路径同样命中（逐字节一致）。
- 如有必要，刷新 `tests/fixtures/proposals_corpus_snapshot.json`。

## Acceptance

- [ ] **AC-1（两处候选表同改 · 判别性）** `generate_full_proposal.py` 的 `:370` 与 `:375` **两处**调用都包含 `Acceptance Criteria`（测试断言两处都覆盖，缺任一即红）。修复前（加别名前）新增用例必须 RED：产出 `TBD — 验收标准…` 占位。
- [ ] **AC-2（逐字节一致）** improvement 用 `## Acceptance Criteria` 时，生成的 proposal `## Acceptance` 段与源段逐字节相同（`_extract_section_raw` 路径命中，不是 TBD）。
- [ ] **AC-3（四种标题逐例不回归）** `## 验收` / `## 验收标准` / `## Acceptance` / `## Acceptance Criteria` 四种标题逐例断言：都能正确抽取，且候选序固定为 `["验收","验收标准","Acceptance","Acceptance Criteria"]`（同一文档同时有两段时按该序取前者）。
- [ ] **AC-4（快照 + 门）** 新增行为测试通过（`python3 -m pytest tests/unit/test_generate_full_proposal.py -q` 与 `tests/unit/test_generate_full_proposal_corpus.py -q`）；若语料受影响则 `proposals_corpus_snapshot.json` 已随同提交刷新（`python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`）；`./test.sh --gates` 全绿。

## Capabilities

- `proposal-generation`: 正确识别 `Acceptance Criteria` 标题并生成非 TBD、与源段逐字节一致的 AC 段落。

## Impact

- 正面：消除英文 AC 标题导致的 proposal TBD 丢失，减少人工补写。
- 风险：候选序追加在末尾、保持既有优先级 ⇒ 既有输入行为不变；已按 M-3 固定序并加逐例测试。
- 兼容：仅扩展别名，不移除现有别名。
- 回滚：单文件（+测试）单点可回退。
