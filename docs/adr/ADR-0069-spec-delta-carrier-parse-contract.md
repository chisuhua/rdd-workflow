# ADR-0069: spec-delta 语义要求载体解析契约 —— 多行收集、逐条 fail-loud 与体检面补齐

> **状态**: 已采纳（2026-12-25；oracle 3 轮收敛至 APPROVE，metis 1 轮已采纳）
> **日期**: 2026-12-25
> **决策者**: architect
> **关联 change**: `backlog: fix-delta-carrier-semantic-parse`（待立项；立项后回填 change 路径）
> **AC 映射**: 暂缺 —— change 未立项，AC 编号由立项后回填（本篇 V-* 是决策前瞻判据）
> **审稿报告**: `.rddf/reviews/adr-0069-spec-delta-carrier-parse-contract.md`（metis 1 轮已采纳；oracle 1 轮 REJECT 已修订；复审仅 oracle-2 残留，已按复审规格补齐 `nonempty_chunk_count`/`header_lines`/`field_index` + 判别性 fixture）

## Context

`generate_full_proposal.py` 的 D3 spec-delta 契约从 improvement 的粗体头行
`**delta**` + `**语义要求**` 生成 change-local delta。契约
（`skills/rdd-builder/SKILL.md:410-423`）与活规范
`openspec/specs/spec-delta-generator-fidelity/spec.md`（`spec-delta-semantic-requirement-carrier` 段）
只写了「多条以 `;;` 分隔」，**未** 规定「必须同一行」「字段必须恰好 5 段且非空」「能否多行」「围栏作用域」；
实现取了最窄口径：

| 位置（`skills/rdd-builder/scripts/generate_full_proposal.py`） | 行为 |
|---|---|
| `:456` `_HEAD_FIELD_ANY_RE`（`re.MULTILINE` + value `.+?$`，**不跨行**） | 只匹配行内 value |
| `:469-474` `_head_field`（`finditer` 命中第一条就 `return`） | **多行 `**语义要求**` 只读第一行** |
| `:489-511` `_semantic_requirements`（`len(parts) < 5 …: continue` + `parts[:5]`） | **非法 chunk 静默跳过 / 6 段取前 5 截断** |
| `:629-636` `if not reqs: raise ValueError("缺少 **语义要求** 载体 …")` | 一条文案覆盖「无头行 / 空头行 / 格式错」 |

**实测后果**（2026-12-25，直接调生成器函数复核）：

| 输入 | 实际结果 |
|---|---|
| 5 行重复 `**语义要求**` 头行（各 5 段） | 只解析出 **1 条**（静默丢 4 条，无报错） |
| 1 行 4 段（WHEN/THEN 合并在一段） | `ValueError: 缺少 **语义要求** 载体 …` |
| 完全无 `**语义要求**` 头行 | **同一句** `ValueError: 缺少 **语义要求** 载体 …` |
| 存量 3 份 / 4 条 6 段 chunk | 静默取前 5 段 ⇒ **真 THEN 被丢**（已归档 delta 与活规范均可见） |

**活规范现状（oracle 指出）**：错误 THEN 不仅在归档 delta，也仍在 3 份活规范真源
（`openspec/specs/deferral-registration/spec.md`、`worktree-build-hint/spec.md`、
`arch-handoff-cross-tree-diagnostics/spec.md`）⇒ 不能只归「归档残留」；本决策要求**另案登记**处置（见 D6）。

CppHDL 历史 5 个会话踩到该族；其中 1 次用 ~10 轮排查并给出错误根因（以为生成器第二次改读 `proposal.md`
—— 实测生成器恒读 `IMPROVEMENTS_PATH` = improvement 文件）。
体检面也缺一环：doctor `improvement-delta-carrier` 只校验 `**delta**` 头行**取值**、不校验 `**语义要求**`；
improvement 创建归 `skills/add-improve/SKILL.md`，planner 只写指针（oracle 纠正归属）。

## Decision

**D1 — 载体形态：列首重复 `**语义要求**` 头行；围栏内忽略。**
收集**所有**列首（无缩进、无列表前缀）`**语义要求**` 粗体头行（`[:：]` 都认）；
**fenced code block 内忽略**（防止示例被收成 Requirement）；**续行**（非头行）不参与解析；
每个头行值按 `;;` 切 chunk（兼容既有单行多条的写法；空 chunk 忽略）；每个 chunk 按 `|` 切字段。

**D2 — 每 chunk 必须恰好 5 段且 5 段均非空；逐条 fail-loud。**
段数 ≠ 5、或任一字段为空 ⇒ 拒绝生成并指名「第 N 条（第 L 行）实际 M 段 / 字段 #k 为空，
期望 5 段（requirement | body | scenario | WHEN | THEN）」；不得静默跳过，不得产出部分 delta。
`N` = 文档顺序 → 行内 `;;` 顺序 1-based、只数非空 chunk；**一次列出全部 problems**。
`problem` 稳定结构：`{index, found, expected=5, line, reason, field_index}`
（`reason ∈ {field_count, empty_field, empty_header}`；`index` 对 `empty_header` 为 `None`；
`field_index` 只在 `empty_field` 时给 0..4，其余 `None`）。

**D3 — 解析结果承载三态（含判别性计数）。** 返回
`SemanticRequirementsResult(requirements, problems, header_count, nonempty_chunk_count, header_lines)`：
`nonempty_chunk_count` = 合法性检查**之前**的非空 chunk 数（含合法与非法）；
`header_lines` = 匹配到的头行行号（1-based）。
判定**优先级固定**：① `header_count == 0` ⇒ **保留**精确前缀 `缺少 **语义要求** 载体`；
② `nonempty_chunk_count == 0` ⇒ 新句「载体为空」（行号取 `header_lines[0]`）；
③ `problems` 非空 ⇒ 新句（含「语义要求」+ 第 N 条 + 实际段数/空字段 + 行号 + 修复指引），**不含**该前缀；
④ 否则消费 `requirements`。`problems` 非空（或进入 ②③）时 `requirements` 返回**空列表**（不可消费部分结果）。
`nonempty_chunk_count` 是 ②/③ 可区分的必要条件：**「合法 chunk + 空值头行」⇒ ③**，
**「仅 `;;` 头行 + 空值头行」⇒ ②**（二者 `header_count` / `problems` 可相同，无此计数则无法区分）。

**D4 — 单一真源。** 解析落在 `_lib/delta_carrier.py::parse_semantic_requirements`（含结果/Problem 结构）；
generator 与 doctor 共用。**不**迁移 `**delta**` 头行解析（保持 `_head_field` 行为不变）。

**D5 — 体检面补齐（doctor；不宣称「前移」）。**
doctor `improvement-delta-carrier` 保持 `invalid` 取值**短路在前**；对 `delta ∈ {added, modified}` 用同一解析器校验
（缺 / 空 / 段数或字段错 ⇒ CRITICAL，`Finding.line` 填 problem.line）；`delta ∈ {none, absent}` 不校验
（即使带 `**语义要求**` 也忽略）。planner 阶段**无 improvement 批准门** ⇒ 本决策**不**构成真正前移；
文档指针补到 `skills/add-improve/SKILL.md`（创建归它）+ `rdd-planner` 指针 + `rdd-doctor/SKILL.md`。
「创建期即拦」登记为后续，不挂 `pre_create_brainstorm_check.sh`。

**D6 — 存量与活规范分开处置，不追溯归档。**
- 3 份 improvement / 4 条 6 段 chunk（`add-deferral-registration-guard` 1、`align-arch-state-root-diagnostics` 2、
  `improve-worktree-build-hint` 1）的字段边界修正为恰好 5 段（语义不变，逐条给期望 WHEN/THEN）；
- 3 份**活规范**错误 THEN **另案登记**改善 `fix-live-spec-truncated-then-residue`（需按 capability 分 change，
  本 change 不直接改）；已归档 delta 亦不追溯；
- 本稿自身补 `**delta**: modified spec-delta-generator-fidelity` + `**语义要求**`
  ⇒ 归档时经 MODIFIED delta 更新活规范 `spec-delta-semantic-requirement-carrier`（oracle-6）。

### 影响范围

- **In Scope**: `_lib/delta_carrier.py`、`skills/rdd-builder/scripts/generate_full_proposal.py`、
  `skills/rdd-doctor/scripts/checks/improvement_delta_carrier_check.py`、
  `skills/rdd-builder/SKILL.md` D3 节、`skills/rdd-doctor/SKILL.md:71`、`skills/add-improve/SKILL.md`、
  `skills/rdd-planner/SKILL.md`（role block 之外）、3 份存量 improvement、相关测试、
  `tests/fixtures/proposals_corpus_snapshot.json`（刷新）、本稿自身 `**delta**` 声明。
- **Out Scope**: `**delta**` 取值分类与头行解析（ADR-0065）、MODIFIED/ADDED 形态与场景守恒、
  `DeltaNotRequested` 的 exit 3 协议、字段分隔符（仍 `|`；不引转义/YAML）、已归档工件、
  3 份活规范的直接修改（另案）、启发式「散文提到 delta」门、`phase0_approval.sh` info 级别、
  挂 `pre_create_brainstorm_check`（登记后续）。

### 备选方案

| 备选 | 结论 | 理由 |
|---|---|---|
| A. 多行全量收集 + 逐条 fail-loud（5 段且非空）+ 三态诊断 + 单源 + doctor 校验（选中） | **接受** | 消掉静默丢数据 / 误导报错 / 发现太晚；与 ADR-0065「不猜、不退化」一致 |
| B. 只改报错文案（提示「支持多行 / 需 5 段」） | **拒绝** | 多行合法输入仍静默丢 4 条；「说清」不等于可判 |
| C. 支持多行但保留 `continue` 静默跳过 | **拒绝** | 仍静默丢部分条目，不可判 |
| D. carrier 搬到 `proposal.md` 让 planner 直写 | **拒绝** | 违 ADR-0065 Decision 1（生成真源 = improvement） |
| E. 换分隔符 / 引入 YAML/JSON | **拒绝** | 21 份既有 carrier 语料全要迁；D3 契约已定粗体头行 + 纯 stdlib，迁移成本高 |
| F. 多行拒绝 + 文档要求单行 `;;` | **拒绝**（非 correctness 更差） | 更简单且能消除静默丢失；但会强迫重写自然输入，仍需解决围栏问题；多行收集成本有限 |
| G. 只拒 `<5`，`>5` 取前 5 或合并 | **拒绝** | 取前 5 就是 THEN 截断根因；合并无通用、可证明的字段映射 |

## Consequences

### 正面

- 多行合法载体（重复头行）不再静默丢条目；非法 chunk 不再静默跳过（fail-loud）。
- 「缺载体 / 载体为空 / 段数或字段错」三态可区分 ⇒ 不再把排查引向错误病因。
- 形态错在 doctor 体检阶段即可见（not just builder P0）；围栏示例不再被误收。

### 负面 / 风险

- 解析收严：`≠5` 或空字段从「静默取前 5 / 跳过」变为「拒绝」⇒ 3 份存量须规范化，否则 doctor 红。
- 字段内含 `|` 的文本会被判段数错（当前无转义机制）⇒ 作者须避免字段内出现 `|`（新约束）。
- doctor 在阻塞的 structural 门里 ⇒ 存量规范化不到位会让门红；实施时须确认全仓零红。
- 既有 `test_doctor_improvement_delta_carrier.py::test_legal_values_are_silent` 以「无 carrier 的 added/modified」
  断言静默 ⇒ 必须改 fixture 并拆新用例（属本 change 范围）。
- 3 份活规范错误 THEN 另案修（不在本 change），期间仍错误 —— 已登记关联改善。

### 后续待办

- [ ] 立项 change 并回填本篇「关联 change」与「AC 映射」
- [ ] `未来参考`：字段内 `|` 的转义机制（当前口径 = 字段内不得出现 `|`）
- [ ] `未来参考`：改善创建期校验（挂 `pre_create_brainstorm_check.sh` / add-improve 门）—— 本稿不做
- [ ] 另案：`fix-live-spec-truncated-then-residue`（3 份活规范 THEN 修正）

## Verification

- [ ] **V-1** fixture「5 行重复 `**语义要求**` 头行（各 5 段）」⇒ `generate_spec_delta` 产 **5 条** `### Requirement:`（逐名断言）；单行 `;;` 输出逐字不变；混排按文档顺序 → 行内 `;;` 顺序；大写 `ADDED` / 全角冒号识别；空 chunk 忽略
- [ ] **V-2** fixture「4 段 / 6 段（实际 6 段）/ 5 段含空字段」⇒ `ValueError` 含「第 N 条」「实际 M 段」或「字段 #k 为空」「期望 5 段」+ 行号 + 修复指引，且不含前缀 `缺少 **语义要求** 载体`；混排 ⇒ 整体拒绝（不产部分 delta）；文件面无 `spec.md`
- [ ] **V-3** 三态（含两条判别性 fixture）：无头行 ⇒ 仍含精确前缀 `缺少 **语义要求** 载体`；
  ①「合法 chunk + 空值头行」⇒ ③ 格式错（`problem.reason=="empty_header"`, `index is None`）；
  ②「仅 `;;` 头行 + 空值头行」⇒ ② 载体为空（`nonempty_chunk_count==0`，行号来自 `header_lines[0]`）；
  围栏内示例被忽略（pin）；缩进/列表前缀/续行不参与解析（pin）；BOM 不破匹配
- [ ] **V-4** doctor：`invalid` 短路在前；`added/modified` 缺/空/错 ⇒ CRITICAL 且 `Finding.line` 非空；`none`/缺省（含带 `**语义要求**`）⇒ 静默；全仓 `improvement-delta-carrier` 零红（存量 3 份规范化后）
- [ ] **V-5** 单一真源：`skills/**/*.py` + `_lib/**/*.py` 中 `语义要求` 解析正则只允许在 `_lib/delta_carrier.py`；generator/doctor 的 `parse_semantic_requirements` `inspect.getsourcefile` 指向该文件；`**delta**` 头行解析未迁移（行为不变）
- [ ] **V-6** `./test.sh --gates` 绿 + `./test.sh --full --regression` 新增失败 0；既有 delta 测试族 + `test_rdd_quick_isolation.bats` 全绿；快照已刷新；本稿 `**delta**`/`**语义要求**` 合法且可生成 delta

## References

- `skills/rdd-builder/SKILL.md` D3 spec-delta 契约（410-423）
- `skills/rdd-builder/scripts/generate_full_proposal.py`（456 / 469 / 489 / 629）
- `_lib/delta_carrier.py`（`classify_delta_field` 单源 + 新增 `parse_semantic_requirements`）
- `skills/rdd-doctor/scripts/checks/improvement_delta_carrier_check.py`
- `openspec/specs/spec-delta-generator-fidelity/spec.md`（`spec-delta-semantic-requirement-carrier` 段）
- ADR-0065（P0 输入契约）
- 对应改进项：`.rddf/improvements/fix-delta-carrier-semantic-parse.md`；
  另案改善：`.rddf/improvements/fix-live-spec-truncated-then-residue.md`
