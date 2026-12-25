# fix-delta-carrier-semantic-parse

> 依据：ADR-0069（已采纳）+ `.rddf/improvements/fix-delta-carrier-semantic-parse.md`（AC 唯一来源）
> 复杂度：P1（oracle 3 轮 + metis 1 轮已审）

**Goal**: 消除 `**语义要求**` 载体解析的沉默丢数据 / 误导报错 / 发现太晚 —— 多行重复头行全量收集、每 chunk 恰好 5 段且非空、三态诊断、单一真源、doctor 校验、3 份存量 6 段规范化。

**Architecture**: 解析集中到 `_lib/delta_carrier.py::parse_semantic_requirements`（返回 `SemanticRequirementsResult`），生成器与 doctor 共用；生成器错误分三态；doctor 对 `added/modified` 校验语义要求；`**delta**` 头行解析不动。

**Tech Stack**: Python 3.12（stdlib）、pytest、bats。

---

### Task 1: `_lib/delta_carrier.py` 新增 `parse_semantic_requirements`（AC-1/AC-2/AC-3）

**Files:**
- Modify: `_lib/delta_carrier.py`
- Test: `tests/unit/test_delta_carrier.py`（追加）

- [x] **Step 1: Write the failing test** —— 多行重复头行 5 条全收集；5 段且非空；4 段/6 段/空字段 ⇒ problem（含 index/found/line/field_index）；空值头行（`empty_header`, `index=None`）；围栏内忽略；缩进/列表前缀/续行不解析；BOM；`nonempty_chunk_count` 判别性一对（合法+空值头行 → 有 nonempty；仅 `;;`+空值头行 → 0）。
- [x] **Step 2: Run test to verify it fails** —— `python3 -m pytest tests/unit/test_delta_carrier.py -q` ⇒ 红。
- [x] **Step 3: Write minimal implementation** —— `SemanticRequirementsResult` / `Problem` 数据结构 + `parse_semantic_requirements(text)`。
- [x] **Step 4: Run test to verify it passes** —— 目标绿。
- [x] **Step 5: Defer commit**

### Task 2: 生成器委派 + 三态报错（AC-1/AC-2/AC-3/AC-5/AC-7）

**Files:**
- Modify: `skills/rdd-builder/scripts/generate_full_proposal.py`
- Test: `tests/unit/test_generate_full_proposal_delta.py`（追加）/ `tests/unit/test_spec_delta_generator_shape.py`

- [x] **Step 1: Write the failing test** —— 5 行重复头行 ⇒ 产出 5 条 Requirement；4 段/6 段/空字段/空值头行 ⇒ 各自文案（含「第 N 条」「实际 M 段」「字段 #k 为空」「载体为空」「期望 5 段」+ 行号；不含前缀 `缺少 **语义要求** 载体`）；混排 ⇒ 整体拒绝不产部分；单行 `;;` 输出逐字不变；无头行 ⇒ 仍含精确前缀；BOM；大写 ADDED；全角冒号。
- [x] **Step 2: Run test to verify it fails** —— 目标红。
- [x] **Step 3: Write minimal implementation** —— `_semantic_requirements` 改走 `parse_semantic_requirements`；`generate_spec_delta` 三态分支；不迁移 `**delta**` 解析。
- [x] **Step 4: Run test to verify it passes** —— 目标绿 + 既有 delta 测试族绿（`test_generate_full_proposal_delta.py` / `test_spec_delta_generator_shape.py` / `test_spec_delta_generator_modified.py` / `test_generate_full_proposal.py`）。
- [x] **Step 5: Defer commit**

### Task 3: doctor 校验 + 既有测试修正（AC-4）

**Files:**
- Modify: `skills/rdd-doctor/scripts/checks/improvement_delta_carrier_check.py`
- Test: `tests/unit/test_doctor_improvement_delta_carrier.py`

- [x] **Step 1: Write the failing test** —— `delta: added/modified` 缺/空/段数错/空字段 ⇒ CRITICAL 且 `Finding.line` 非空；`delta: none`/缺省（含带 `**语义要求**`）⇒ 静默；`invalid` 取值短路（不叠加语义报错）；合法 carrier ⇒ 静默。
- [x] **Step 2: Run test to verify it fails** —— 目标红（含 `test_legal_values_are_silent` fixture 冲突需改）。
- [x] **Step 3: Write minimal implementation** —— `invalid` 短路在前；`added/modified` 用 `parse_semantic_requirements` 校验；module docstring 同步。
- [x] **Step 4: Run test to verify it passes** —— 目标绿 + 全仓 `improvement-delta-carrier` 零红。
- [x] **Step 5: Defer commit**

### Task 4: 文档同步（AC-6）

**Files:**
- Modify: `skills/rdd-builder/SKILL.md`（D3 节）
- Modify: `skills/rdd-doctor/SKILL.md`（:71 category 描述）
- Modify: `skills/add-improve/SKILL.md`
- Modify: `skills/rdd-planner/SKILL.md`（role block 之外）

- [x] **Step 1: Write the failing test** —— skill contract 断言（含「多行示例」锚点 / add-improve 提 carrier / planner 提 carrier 且 role block sha 不变）。
- [x] **Step 2: Run test to verify it fails** —— 红。
- [x] **Step 3: Write minimal implementation** —— 文档补齐。
- [x] **Step 4: Run test to verify it passes** —— `test_rdd_builder_skill_contract.py` + `test_rdd_quick_isolation.bats` 绿。
- [x] **Step 5: Defer commit**

### Task 5: 存量 3 份 / 4 条 6 段规范化 + 快照刷新（AC-7/AC-8）

**Files:**
- Modify: `.rddf/improvements/add-deferral-registration-guard.md`
- Modify: `.rddf/improvements/align-arch-state-root-diagnostics.md`
- Modify: `.rddf/improvements/improve-worktree-build-hint.md`
- Modify: `tests/fixtures/proposals_corpus_snapshot.json`

- [x] **Step 1: Write the failing test** —— 全语料 `parse_semantic_requirements` 零 problem + 逐条 when/then 期望值断言。
- [x] **Step 2: Run test to verify it fails** —— 红（4 条 6 段 chunk）。
- [x] **Step 3: Write minimal implementation** —— 字段边界修正（动作段并入 WHEN/THEN，语义不变）+ `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`。
- [x] **Step 4: Run test to verify it passes** —— AC-8 断言绿 + 快照一致。
- [x] **Step 5: Defer commit**

### Task 6: 收口门 + 验收报告（AC-6/AC-7）

**Files:**
- Test: 全量

- [x] **Step 1: Write the failing test** —— 无（收口任务）。
- [x] **Step 2: Run test to verify it fails** —— 无。
- [x] **Step 3: Write minimal implementation** —— 跑 `./test.sh --gates` + `./test.sh --full --regression`（新增失败 0）。
- [x] **Step 4: Run test to verify it passes** —— 全绿。
- [x] **Step 5: Defer commit** —— 写验收报告 `.rddf/reviews/fix-delta-carrier-semantic-parse-verify.md`。
