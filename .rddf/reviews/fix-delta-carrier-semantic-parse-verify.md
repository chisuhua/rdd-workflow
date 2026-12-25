# 验收报告 — fix-delta-carrier-semantic-parse

> **状态**: 验收未通过 — 7/8 AC pass，**AC-6 fail**（verdict cache: `.rddf/state/verifier/.ac-verdict-fix-delta-carrier-semantic-parse.json`）
> change: `fix-delta-carrier-semantic-parse` · 实施分支 `openspec/fix-delta-carrier-semantic-parse`（tip `8acbd069`）· 基线 `c2fb7766`
> 判据来源：`openspec/changes/fix-delta-carrier-semantic-parse/proposal.md` `## Acceptance`（AC-1..AC-8）+ ADR-0069 Verification
> 已用轮次：**loop 1/3**（`route_loop.sh` → `implementation_gap` → `rdd-builder`）

## AC 逐条判定与证据

| AC | 判定 | 证据（工具） |
|---|---|---|
| AC-1 多行全量收集 | **pass** | `pytest tests/unit/test_generate_full_proposal_delta.py -q` → 13 passed；`test_delta_carrier.py` → 19 passed（多行/单行 `;;`/混排/全角冒号/空 chunk）；`generate_spec_delta` 已委派 `parse_semantic_requirements` |
| AC-2 段数/空字段 fail-loud | **pass** | 同 13 passed（4 段 / 6 段 / 空字段 / 混排整体拒绝 + 文案含「第 N 条」「实际 M 段」「行号」「修复指引」，不含 `缺少 **语义要求** 载体`）；`bats tests/integration/test_p0_delta_carrier_form.bats` 3/3（畸形 carrier ⇒ 无 `spec.md`） |
| AC-3 三态 + 判别性 + 作用域 | **pass** | 同一批 tests 19 passed；`parse_semantic_requirements` 判别性一对（合法+空值头行 vs 仅 `;;`+空值头行 ⇒ `nonempty_chunk_count` 0/1）；fenced/缩进/列表/续行被忽略；BOM 不破 |
| AC-4 doctor 同源门 + 既有 fixture 修正 | **pass** | `pytest tests/unit/test_doctor_improvement_delta_carrier.py -q` → 8 passed；`improvement_delta_carrier_check.run('.')` → **0 findings**（全仓零红）；`invalid` 短路在前，`line` 已填 |
| AC-5 单一真源 | **pass** | `pytest tests/unit/test_delta_carrier_single_source.py -q` → 3 passed；`grep -rn 're.compile' skills/ _lib/ --include=*.py \| grep 语义要求` → 仅 `_lib/delta_carrier.py:94`；`inspect.getsourcefile` 指向该文件；`**delta**` 头行解析未迁移 |
| **AC-6 文档锚点 + 门绿** | **fail** | 文档锚点/`--gates`/bats 0 新增失败/pytest 全绿 均通过；但 **`./test.sh --full --regression` 非零**：`coverage baseline gate failed — skills/rdd-builder/scripts/generate_full_proposal.py (measured 85.1 < floor 85.2)`（另 4 项为 master 既有） |
| AC-7 既有行为不回归 | **pass** | 既有 5 个 unit 文件 74 passed；`test_p0_delta_carrier_form.bats` 3/3；快照 `corpus_count 401` 含规范化 3 份 + 新 improvement |
| AC-8 全语料零 problem | **pass** | `pytest tests/unit/test_delta_carrier_corpus.py -q` → 4 passed；直接扫 `.rddf/improvements/*.md` 含 carrier 22 份 → `bad=0` |

## 失败项与路由建议

**AC-6 fail（implementation_gap → `rdd-builder`）**

- 现象：`./test.sh --full --regression`
  - `pytest unit` 4527 passed / `pytest integration` 184 passed
  - `bats`（`BATS_TIMEOUT=120 BATS_TIMEOUT_RETRY=240`）271/271 评估，`新增失败: 0`
  - **`coverage baseline gate` 失败**：`generate_full_proposal.py` measured **85.1** < floor **85.2**（其他 4 项 master 既有：`archive_debt_gate_cmd` unlisted、`sessions_cmd` 22.6<23.4、`recommender` 86.3<88.3、`review_debt_checker` 87.3<89.4）
- 根因（本次改动引入 2 行未覆盖，statement 数 352→356，covered 303）：
  - `generate_full_proposal.py:499` — `_semantic_requirements` 的 1 行 wrapper 已无调用方（`generate_spec_delta` 直接调 `parse_semantic_requirements`）；
  - `generate_full_proposal.py:635` — `empty_header` detail 分支（`generate_spec_delta` 的 problems 循环里，未由现有 fixture 触发）。
- 建议最小修法（builder，二选一/都做）：
  1. 给 `test_generate_full_proposal_delta.py` 加一条 fixture：合法 chunk + 空值头行 ⇒ 覆盖 635（同时断言 `empty_header` 文案含 `第 L 行`）；
  2. 删掉或让测试使用 line 499 的 `_semantic_requirements` wrapper（现状是死代码）。
  - 修完 `generate_full_proposal.py` 覆盖率转 ≥85.2（304/356=85.39）。
- 复现：`./test.sh --full --regression`（或 `./test.sh --python` 后 `python3 tests/scripts/check_coverage_baseline.py`）。

## 遗留清扫复核

- 本次改动范围（`_lib/delta_carrier.py`、`generate_full_proposal.py`、`improvement_delta_carrier_check.py`、文档、测试）无新增 `TODO` / `FIXME` / 注释掉的代码 / 临时调试日志 / `pytest.mark.skip` / 未替换 mock。
- 新增 2 个死/未覆盖点见上（499/635）——仅源于测试未覆盖，非遗留占位。

## 备注（环境与记录）

- **分支/执行模式补建**：实施提交 `8acbd069` 直接落在 master（未跑 P2），归档门 freshness 锚点 `openspec/<change>` 解析为 `unknown` ⇒ verifier 补建分支 `openspec/fix-delta-carrier-semantic-parse`（指向 `8acbd069`）并在 builder-handoff 记录 `execution_mode_decision={mode: lightweight, branch_base_sha: c2fb7766}`（实现基线）。
- `report_regression.sh` 首次跑 7 个 bats 文件默认超时（`rc=124`）被判未评估；按 AGENTS 抬高预算重跑 → 271/271 评估，`新增失败 0`。
- 4 项 coverage gate 失败（非本 change 文件）来自 master 既有提交（`c2fb7766` / `b247a7b1` 等），已记录待处理；本 change 仅新增 `generate_full_proposal.py` 1 项。
- 本次未 archive（AC-6 fail）；下一轮回 builder 修完后再复验。
