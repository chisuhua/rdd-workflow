# 验收报告 — fix-delta-carrier-semantic-parse

> **状态**: 验收通过 — **8/8 AC pass**（verdict cache: `.rddf/state/verifier/.ac-verdict-fix-delta-carrier-semantic-parse.json`，`verification_state=passed`, `failed_acs=[]`）
> change: `fix-delta-carrier-semantic-parse` · 实现分支 `openspec/fix-delta-carrier-semantic-parse`（tip `5027c503`）· 基线 `c2fb7766`
> 判据来源：`openspec/changes/fix-delta-carrier-semantic-parse/proposal.md` `## Acceptance`（AC-1..AC-8）+ ADR-0069 Verification
> 已用轮次：**loop 2/3**（轮 1：AC-6 fail `implementation_gap` → `rdd-builder` 修于 `5027c503`；轮 2：全 pass）
> loop 状态：`.rddf/state/verifier/fix-delta-carrier-semantic-parse.json` → `route=archive-ready`、`verification_state=passed`

## AC 逐条判定与证据

| AC | 判定 | 证据（工具） |
|---|---|---|
| AC-1 多行全量收集 | **pass** | `pytest tests/unit/test_generate_full_proposal_delta.py tests/unit/test_delta_carrier.py tests/unit/test_doctor_improvement_delta_carrier.py tests/unit/test_delta_carrier_single_source.py tests/unit/test_delta_carrier_corpus.py -q` → 48 passed；`Read generate_full_proposal.py::generate_spec_delta` → 委派 `parse_semantic_requirements`（全头行按文档顺序收集） |
| AC-2 段数/空字段 fail-loud | **pass** | `pytest tests/unit/test_generate_full_proposal_delta.py -q` → 14 passed（4 段 / 6 段 / 空字段 / 混排整体拒绝 + 文案含「第 N 条」「实际 M 段」「行号」「修复指引」，不含 `缺少 **语义要求** 载体`）；`bats tests/integration/test_p0_delta_carrier_form.bats` → 3/3（畸形 carrier ⇒ 无 `spec.md`） |
| AC-3 三态 + 判别性 + 作用域 | **pass** | `pytest tests/unit/test_delta_carrier.py -q` → 19 passed；直接调 `parse_semantic_requirements` 判别性一对：pair-a（合法 chunk + 空值头行）⇒ `problems=[empty_header, index=None, line=2]`, `nonempty=1`；pair-b（仅 `;;` + 空值头行）⇒ `nonempty_chunk_count=0`；空值头行单独 ⇒ `header_count=1`；fenced/缩进/列表/续行被忽略、BOM 不破 |
| AC-4 doctor 同源门 | **pass** | `pytest tests/unit/test_doctor_improvement_delta_carrier.py -q` → 通过（在 48 passed 批次内；合法 fixture 带合法 carrier、added/modified 缺 carrier ⇒ CRITICAL、none/absent 静默、invalid 短路）；`checks.improvement_delta_carrier_check.run('.')` → **0 findings** |
| AC-5 单一真源 | **pass** | `pytest tests/unit/test_delta_carrier_single_source.py -q` → 通过（在 48 passed 批次内）；`grep -rn 're.compile' skills/ _lib/ --include=*.py \| grep 语义要求` → 仅 `_lib/delta_carrier.py:94`；`inspect.getsourcefile(parse_semantic_requirements)` → `_lib/delta_carrier.py`；`_semantic_requirements` wrapper 已删（`hasattr=False`），`**delta**` 头行解析未迁移 |
| **AC-6 文档锚点 + 门绿** | **pass** | 锚点：`skills/rdd-builder/SKILL.md:414`「粗体头行」+ `:422/:430` 多行示例；`skills/add-improve/SKILL.md:109-110`；`skills/rdd-planner/SKILL.md:48`（role block 外）；`skills/rdd-doctor/SKILL.md:71`；`bats tests/integration/test_rdd_quick_isolation.bats` → 2/2；`pytest tests/unit/test_rdd_builder_skill_contract.py` → 通过；**`./test.sh --gates` → ALL PASSED**（openspec validate --all 182 passed）；**`BATS_TIMEOUT=120 BATS_TIMEOUT_RETRY=240 ./test.sh --full --regression` → ALL PASSED**（pytest unit 4537 passed / integration 184 passed；`coverage baseline gate: 311 files OK`；bats 新增失败 0；与 commit `5027c503` 同一代码树，`git status` 干净） |
| AC-7 既有行为不回归 | **pass** | `pytest` 既有 5 个 unit 文件（`test_generate_full_proposal_delta` / `test_spec_delta_generator_shape` / `test_spec_delta_generator_modified` / `test_generate_full_proposal` / `test_doctor_improvement_delta_carrier`）全绿；`bats tests/integration/test_p0_delta_carrier_form.bats` → 3/3；`tests/fixtures/proposals_corpus_snapshot.json` → `corpus_count 401`；`test_delta_carrier_corpus.py` 4 passed（含规范化 3 份 then/when 逐条断言） |
| AC-8 全语料零 problem | **pass** | 扫 `.rddf/improvements/*.md`（`header_count>0` 的 22 份 carrier 文件）⇒ `problems` 全空、`requirements` 全非空（`bad=[]`）；`pytest tests/unit/test_delta_carrier_corpus.py -q` → 4 passed |

## 失败项与路由建议

无。`failed_acs=[]`，`route=archive-ready` ⇒ 可进 archive。

## 遗留清扫复核

- 本次改动范围（`_lib/delta_carrier.py`、`generate_full_proposal.py`、`improvement_delta_carrier_check.py`、文档、测试）：无新增 `TODO` / `FIXME` / 注释掉的代码 / 临时调试日志 / `pytest.mark.skip` / 未替换 mock。
- 轮 1 的两个未覆盖点（`_semantic_requirements` 死 wrapper / `empty_header` detail 分支）已在 `5027c503` 闭合：wrapper 删除 + 新 fixture 覆盖 `empty_header` 分支。
- 顺带修复的 4 项 master 既有 coverage gate：`archive_debt_gate_cmd.py` 登记账本（75.5）；`sessions_cmd` / `recommender` / `review_debt_checker` 补最小单测（未调低下限，保持棘轮）。

## 备注（环境与记录）

- **轮次记录**：轮 1（`* 10:54 UTC`）AC-6 fail —— `coverage baseline gate` 红（`generate_full_proposal.py` 85.1 < 85.2），route `rdd-builder`；修复提交 `5027c503`（`fix(rdd-builder): AC-6 覆盖率门绿 …`）。
- **分支锚点**：`openspec/fix-delta-carrier-semantic-parse` 已随修复提交推进到 `5027c503`；verdict cache `codebase_commit` = 分支 tip。
- **`ac_fingerprint`** 从 `rdd-verify-context-fix-delta-carrier-semantic-parse.json` 逐字照抄 `e8843dcb66de75922d1a441471ea324a87d8fc2f1ddf924bd5b88339693700e8`。
- **`rddf rdd-verify`** 消费 cache（cache hit）→ `aggregate exit 0 (states: ['passed'])`，loop state 落 `route=archive-ready`。
- 未 push（`8acbd069` / `5027c503` 均在本地 master，push 需用户确认）。
