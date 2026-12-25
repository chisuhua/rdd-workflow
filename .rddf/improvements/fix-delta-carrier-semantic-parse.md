---
优先级: P1
priority: P1
来源: "2026-12-25 CppHDL 会话 `ses_d59fc8e6`（examples/stream 改造）实测：5 条 `**语义要求**` 写成 5 行重复头行、每行只有 4 段（WHEN/THEN 挤在同一段）⇒ P0 抛 `ValueError: 缺少 **语义要求** 载体`；会话用 ~10 轮排查并误诊「第二次 P0 时 proposal.md 已存在 ⇒ 生成器改读 proposal.md」。复核（本机跑生成器）另发现：多行合法载体**静默只取首行**（5 条丢 4 条）；存量 3 份 / 4 条 6 段 chunk **静默截断**（已归档 delta 与活规范的 THEN 被丢）；格式错与「完全没写载体」**报错一字不差**"
阶段: phase-2
分类: 质量门
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-26 归档） · 原记录：草稿（metis 1 轮 + oracle 1 轮 REJECT 已修订；待 oracle 复审）"
生成时间: 2026-12-25
主题: 阶段步骤化执行
依赖: ADR-0065（P0 输入契约：生成真源 = improvement）、ADR-0069（本稿对应决策文档）
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**主题**: 阶段步骤化执行

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-25）

| # | metis finding | 处置 |
|---|---|---|
| metis-1 | 「校验前移」实际只落 doctor（体检面），planner 无批准门 ⇒ 不构成真前移 | **采纳**：改为「体检面补齐（doctor）」，明确 planner 侧仅文档指针；「创建期即拦」登记为后续 |
| metis-2 | 报错缺行号 / 片段 / 修法，下一个 agent 仍要烧轮次 | **采纳**：错误消息含第 N 条 + 实际段数 + 行号 + 模板与修复指引；进 AC-2 |
| metis-3 | 多行可能写成「重复头行 / 续行 / 列表项」三态，提案只覆盖重复头行 | **采纳**：用 CppHDL 原文钉死 = **重复 `**语义要求**:` 头行**；续行/列表前缀**不参与解析**，写进 SKILL 契约 + pin 测试 |
| metis-4 | 「诊断三元」第三态（有头行但全空）措辞未定 | **采纳**：定三态 —— 无头行 / 有头行但载体为空 / 有头行但段数或字段错，各自独立文案 + fixture |
| metis-5 | 「第 N 条」编号口径、`line` 字段、problem 结构未定义 | **采纳**：N = 全文档顺序（行内 `;;` 顺序）1-based、只数非空 chunk；`problem` 结构钉死 `{index, found, expected=5, line, reason}`；doctor `Finding.line` 填上 |
| metis-6 | 字段内 `\|`/`;;` 约束只在散文 | **采纳**：写进 SKILL D3 契约 + 反例 AC；文案写「字段内不得出现 `\|`；当前无转义机制」（oracle 修正措辞） |
| metis-7 | 续行静默忽略 | **采纳**：同 metis-3（SKILL 写明 + pin 测试） |
| metis-8 | 多 `**delta**` 头行仍「第一条赢」，与「语义要求全收集」不对称 | **采纳**：D3 契约写明「`**delta**` 只读第一条，多条未定义」+ pin 测试 |
| metis-9 | problems 非空时 requirements 是否可消费未定 | **采纳**：写死「problems 非空 ⇒ requirements 返回空列表（不可消费）」 |
| metis-10 | `delta: none`/缺省 + 有 `**语义要求**` 的行为未定 | **采纳**：忽略（不校验）+ fixture |
| metis-11 | AC-5「grep 全仓无第二处正则」不可机判且自伤 | **采纳**：收窄为 `skills/**/*.py` + `_lib/**/*.py` 且只允许 `_lib/delta_carrier.py` |
| metis-12 | 函数对象 `is` 断言易 flaky；doctor 还有第二份 `_HEAD_FIELD_RE` | **部分采纳**：改 `inspect.getsourcefile` 断言；**不**迁移 `**delta**` 头行解析（oracle-5：AC-5 收窄为「无第二份语义要求解析」，不顺手改 delta 头行解析） |
| metis-13 | 不为 `\|` 引转义/YAML | **采纳**：保持 Out of Scope + 后续登记 |
| metis-14 | 存量清点错（实为 3 份 / 4 条 chunk） | **采纳**：全文改 3 份 / 4 条，并列出文件 + chunk 序号 |
| metis-15 | AC-7「值固定」自相矛盾（THEN 会从错的变对的） | **采纳**：改断言「条目数不变 + when/then 等于真语义值」 |
| metis-16 | `test_doctor_improvement_delta_carrier.py::test_legal_values_are_silent` 会冲突 | **采纳**：入范围 + AC；该 fixture 改为带合法载体，并拆缺载体 CRITICAL 新用例 |
| metis-17 | `--gates` 不含 pytest unit ⇒ 跑不到 AC-1..5 | **采纳**：AC-6 改 `./test.sh --gates` + `./test.sh --full --regression`（新增失败 0） |
| metis-18 | 缺「其余 carrier 零 problem」正面断言 | **采纳**：新增 AC-8（全语料 `parse_semantic_requirements` 零 problem） |
| metis-19 | 缺边界 fixture 清单 | **采纳**：空 chunk / 空值头行 / 混排 / 大写 `ADDED` / 全角冒号 / `none`+carrier / 多 `delta` / 缩进列表前缀 入 AC |
| metis-20 | 文档锚点不具体；漏 doctor SKILL.md；planner role block 有 sha256 锁 | **采纳**：锚点具体化；doctor SKILL.md 入范围；planner 指针写 role block **之外** 并跑 `test_rdd_quick_isolation.bats` |
| metis-21 | 新 improvement 入语料后 snapshot 必红 | **采纳**：Impact/AC 补「刷新 `tests/fixtures/proposals_corpus_snapshot.json`」 |
| metis-22 | 空输入/空值/全空 chunk 无确定结果 | **采纳**：并入三态（同 metis-4） |
| metis-23 | 全角冒号无 fixture；头行缩进/列表前缀未定 | **采纳**：`[:：]` 保留 + fixture；「必须列首（无缩进/无列表前缀）」写进契约 |
| metis-24 | 大数据量无风险 | **采纳**：直接用全语料做回归样本 |
| metis-25 | 「不产部分 delta」只测函数，缺文件面 | **采纳**：补 bats 断言 `specs/` 下无 `spec.md` |
| metis-26 | BOM/CRLF | **采纳**：解析前 `lstrip('\ufeff')` + 一条 BOM fixture（低优先） |
| metis-27 | 改存量可能撞并行改动 | **采纳**：实施前确认工作树无他人改动该批文件 |

## oracle 结论（architect 固定审查者 · 1 轮 · 2026-12-25 · 判定 REJECT → 已修订）

| # | oracle finding | 处置 |
|---|---|---|
| oracle-1 | 「恰好 5 段」漏了「5 段**均非空**」（旧实现有 `all(parts[:5])`） | **采纳**：D2 改成「恰好 5 段且 5 段均非空」；空字段 ⇒ problem（`found=5, reason="empty_field"`）；补 fixture |
| oracle-2 | 三态需能承载的结构：`(requirements, problems)` 区分不了「无头行」vs「有头行但空」 | **采纳**：返回 `SemanticRequirementsResult(requirements, problems, header_count, nonempty_chunk_count, header_lines)`；判定优先级固定 ①header_count==0 → ②nonempty_chunk_count==0 → ③problems 非空 → ④消费；复审仍指出缺 `nonempty_chunk_count` 无法区分「合法+空值头行」vs「仅 `;;`+空值头行」⇒ **已按复审补齐该字段 + `header_lines` + `Problem.field_index`/`index=None`（empty_header）+ 两条判别性 fixture** |
| oracle-3 | 收集全部头行未定义 **Markdown 作用域**：fenced code block 内的示例会被收进去 ⇒ 静默注入 | **采纳**：**围栏内头行忽略**（fence 状态跟踪）；并明确「多个独立列首头行」vs「字段折行续写」（续行不解析） |
| oracle-4 | 存量事实：3 份 / 4 条 chunk（已改）；**活规范** `openspec/specs/**` 的 THEN 也仍错误，不能只归「归档残留」 | **采纳**：3 份活规范错误**另案登记**为改善 `fix-live-spec-truncated-then-residue`（关联指针写入 Impact）；本 change 不直接改活规范（需按 capability 分 change） |
| oracle-5 | AC-5 自相矛盾（一边「delta `_head_field` 行为不变」一边删 `_HEAD_FIELD_ANY_RE`）；grep 收窄到生产代码 | **采纳**：**不**迁移 delta 头行解析；AC-5 只断言「无第二份 `语义要求` 解析」且只扫 `skills/**/*.py` + `_lib/**/*.py` |
| oracle-6 | 活规范 `spec-delta-generator-fidelity` 须通过 MODIFIED delta 更新，当前改善无 `**delta**` | **采纳**：本稿补 `**delta**: modified spec-delta-generator-fidelity` + `**语义要求**`（覆盖 `spec-delta-semantic-requirement-carrier`） |
| oracle-7 | doctor CRITICAL 恰当；invalid delta 应继续短路 | **采纳**：保持既有 `invalid` 短路在前；新分支只对 `added/modified` 且 `delta` 合法时生效 |
| oracle-8 | 「improvement 是 planner 的产物」不准确 —— 创建归 `add-improve` | **采纳**：加 `skills/add-improve/SKILL.md` 条件式 carrier 指引；planner 仅指针；doctor 模块 docstring 同步 |
| oracle-9 | 措辞：「只有 6 段」→「实际 6 段」；缺失文案精确前缀 `缺少 **语义要求** 载体`；ADR-0025 D6 只定元数据优先级，不背「粗体头行 + 纯 stdlib」 | **采纳**：措辞统一；拒绝 YAML 的理由改引真实 D3 契约与迁移成本 |

## 架构依据

- **ADR-0065 Decision 1**：`generate_full_proposal.py` 的**生成真源 = improvement**；
  `phase0_approval.sh` 的 `IMPROVEMENTS_PATH` 恒为 improvement 文件 ⇒ 读的**不是** proposal.md。
- **ADR-0069**：本稿对应决策文档（语义要求载体解析契约）。
- **D3 spec-delta 契约**（`skills/rdd-builder/SKILL.md:410-423`）与活规范
  `openspec/specs/spec-delta-generator-fidelity/spec.md`（`spec-delta-semantic-requirement-carrier` 段）
  —— 现行契约只写「多条以 `;;` 分隔」，**未规定**「多行重复头行」「恰好 5 段且非空」「围栏作用域」。
- **实现落点**（实测定位）：
  - `skills/rdd-builder/scripts/generate_full_proposal.py:456` `_HEAD_FIELD_ANY_RE`（`re.MULTILINE`，value `.+?` + `$` ⇒ 不跨行）
  - `:469-474` `_head_field`：`finditer` 命中第一条就 `return`
  - `:489-511` `_semantic_requirements`：`if len(parts) < 5 or not all(parts[:5]): continue` ⇒ 静默跳过/截断
  - `:629-636`：`if not reqs: raise ValueError("缺少 **语义要求** 载体 …")` ⇒ 一词多义
- **doctor 现状**：`improvement-delta-carrier` 只校验 `**delta**` 取值、不校验 `**语义要求**`。

## 范围

**In Scope**:

- `_lib/delta_carrier.py`（单一真源）新增 `parse_semantic_requirements(text) -> SemanticRequirementsResult`：
  - 返回结构：`{requirements: list[dict[str,str]], problems: list[Problem], header_count: int,
    nonempty_chunk_count: int, header_lines: list[int]}`；
    `Problem = {index, found, expected=5, line, reason, field_index}`（`reason ∈ {"field_count","empty_field","empty_header"}`；
    `index` 对 `empty_header` 为 `None`；`field_index` 只在 `empty_field` 时给 0..4，其余 `None`）；
  - **作用域**：只认**列首**（无缩进、无列表前缀）`**语义要求**` 头行；**fenced code block 内忽略**；
    续行（非头行）不参与解析；
  - 每个头行 value 按 `;;` 切 chunk（空 chunk 忽略）；每个非空 chunk 按 `|` 切，必须**恰好 5 段且 5 段均非空**；
  - **编号**：全文档顺序（文档顺序 → 行内 `;;` 顺序）1-based，只数非空 chunk；一次列出**全部** problems；
  - 空值头行 ⇒ problem（`found=0, reason="empty_header"`, `index=None`）；
  - **判定优先级固定**：① `header_count == 0` → 缺载体；② `nonempty_chunk_count == 0` → 载体为空（行号取 `header_lines[0]`）；
    ③ `problems` 非空 → 格式错；④ 消费 `requirements`；进入 ②③ 时 `requirements` 返回空列表；
  - `nonempty_chunk_count` = 合法性检查**之前**的非空 chunk 数（合法 + 非法均计）—— ②/③ 的判别性计数。
- `skills/rdd-builder/scripts/generate_full_proposal.py`：
  - `_semantic_requirements` / `generate_spec_delta` 改走 `parse_semantic_requirements`；不再 `continue` 静默跳过；
  - **诊断三态**（判据用 `header_count` / `problems`）：
    ① `header_count == 0` ⇒ 保留原文 **`缺少 **语义要求** 载体`**（精确前缀）；
    ② 有头行但无非空 chunk ⇒ 新句（含「载体为空」+ 行号）；
    ③ 有 problem ⇒ 新句（「第 N 条（第 L 行）实际 M 段，期望 5 段（requirement | body | scenario | WHEN | THEN）；`|` 是字段分隔符，字段内不得出现 `|`（当前无转义机制）」；空字段写「字段 #k 为空」）；
  - `delta` 的 `_head_field` / `_HEAD_FIELD_ANY_RE` / `delta_target_capability` 行为**不动**。
- `skills/rdd-doctor/scripts/checks/improvement_delta_carrier_check.py`：
  - 保持 `invalid` 取值**短路在前**（不叠加语义要求报错）；
  - 对 `delta ∈ {added, modified}` 用 `parse_semantic_requirements` 校验：有 problem 或无非空合法条目 ⇒ CRITICAL（`Finding.line` = problem.line，`fix_hint` 指格式）；
  - `delta ∈ {none, absent}` ⇒ 不校验语义要求（即使带 `**语义要求**` 也忽略）；`invalid` 既有 CRITICAL 不变；
  - 模块 docstring 同步。
- `skills/rdd-builder/SKILL.md` D3 节：多行（重复头行）示例 + 恰好 5 段且非空 + 「字段内不得出现 `|`（无转义机制）」+ 续行/列表前缀不解析 + 围栏内忽略 + `**delta**` 只读第一条 + fail-loud；保留既有「粗体头行」锚点。
- `skills/rdd-doctor/SKILL.md:71` 的 category 描述同步（补校验 `**语义要求**` 形态）。
- `skills/add-improve/SKILL.md`：条件式 carrier 指引（若要 spec delta ⇒ 写 `**delta**` + `**语义要求**`，格式见 rdd-builder SKILL D3）；`skills/rdd-planner/SKILL.md` 仅指针（role block **之外**）。
- 存量 **3 份 / 4 条** 6 段 chunk 的 carrier 规范化（语义不变，逐条给期望 WHEN/THEN）：
  `add-deferral-registration-guard`（1 条）、`align-arch-state-root-diagnostics`（2 条）、`improve-worktree-build-hint`（1 条）。
- 本稿自身补 `**delta**: modified spec-delta-generator-fidelity` + `**语义要求**`（改活规范
  `spec-delta-semantic-requirement-carrier`）。
- 测试：新增/更新单元 + bats（含 `test_doctor_improvement_delta_carrier.py` 冲突修正）。
- `tests/fixtures/proposals_corpus_snapshot.json` 同 commit 刷新。

**Out Scope**:

- 不改 `**delta**` 头行的**取值分类**（ADR-0065 / `classify_delta_field`）、不迁移 `**delta**` 头行解析（oracle-5）；
- 不改 MODIFIED/ADDED 形态逻辑、场景守恒、`DeltaNotRequested` 的 exit 3 协议；
- 不改字段分隔符（仍 `|`；**不**引入转义机制 / YAML / JSON）；
- **不直接改** 3 份错误的活规范（`deferral-registration` / `worktree-build-hint` / `arch-handoff-cross-tree-diagnostics`）
  —— 另案登记 `fix-live-spec-truncated-then-residue`；已归档工件亦不追溯；
- 不挂 `pre_create_brainstorm_check.sh`（创建期校验，留作后续）；
- 不加「improvement 散文提到 delta 却无 carrier」的启发式门；
- 不改 `phase0_approval.sh` 的 `ℹ️ 未声明 **delta**` 提示级别。

## Why

**症状（2026-12-25 CppHDL `ses_d59fc8e6`）**：builder 在 `## Capabilities` 写了 5 条
`**语义要求**`（**重复头行**），每条 4 段（`WHEN … THEN …` 挤在同一段）。重跑 P0 时
`generate_spec_delta` 抛 `ValueError: 缺少 **语义要求** 载体 …`。会话为此烧掉 ~10 轮排查并给出**错误根因**
（「第二次 P0 时 proposal.md 已存在 ⇒ 生成器改读 proposal.md」—— 实测生成器恒读 improvement）。

**本机复核（直接调生成器函数）**：

| 输入 | 实际结果 |
|---|---|
| 5 行重复 `**语义要求**` 头行（各 5 段） | `_semantic_requirements` 只返回 **1 条**（静默丢 4 条，无报错） |
| 1 行 4 段（WHEN/THEN 合并） | `ValueError: 缺少 **语义要求** 载体 …` |
| 完全无 `**语义要求**` 头行 | **同一句** `ValueError: 缺少 **语义要求** 载体 …` |
| 存量 3 份 / 4 条 6 段 chunk | 静默取前 5 段 ⇒ **真 THEN 被丢**（已归档 delta 与活规范均可见） |

**CppHDL 历史**：5 个会话踩同一族（`ses_d59fc8e6` 12-25 ValueError；`ses_da4732875` 12-13 多行+字段切错改两次；
`ses_d67a9280` 12-22 / `ses_d721fdc9` 12-20 / `ses_d5a7e6e38` 12-24 为 improvement 无 carrier ⇒ P0 仅 `ℹ️` 跳过 delta）。

**为什么现在是缺陷而不是「文档没说清」**：
1. 多行写法是**自然写法**，但只被静默读 1 条 ⇒ **数据丢失静默发生**（比报错更糟）；
2. `continue` 静默跳过非法 chunk ⇒ 部分合法时**部分丢失**也不可判；
3. 「格式错」与「没写」同文案 ⇒ **误导排查**（实测烧 ~10 轮）；
4. 校验只在 builder P0 一次 ⇒ improvement 由 add-improve/planner 写、只有 P0 读 ⇒ 发现太晚
   （3 个会话到 P0 才发现缺 carrier，builder 卡在 planner-owned 改善的归属冲突上）。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **A（推荐）多行全量收集 + 逐条 fail-loud + 三态诊断 + 单源 + doctor 校验** | 解析器收集全部头行；每 chunk 恰好 5 段且非空；doctor 同源校验 | **推荐**：消掉静默丢数据 + 误导报错 + 发现太晚；与 ADR-0065「不猜、不退化」一致 |
| B 只改报错文案 | 不改解析 | 拒绝：多行合法输入仍静默丢 4 条 |
| C 支持多行但保留 `continue` 静默跳过 | 只改收集 | 拒绝：仍静默丢部分条目 |
| D carrier 搬到 `proposal.md` | 改数据源 | 拒绝：违 ADR-0065 Decision 1 |
| E 换分隔符 / 引 YAML/JSON | 改载体形态 | 拒绝：21 份既有 carrier 语料全迁；D3 契约已定粗体头行 + 纯 stdlib 迁移成本高 |
| F 多行拒绝 + 文档要求单行 `;;` | 更简单 | **作为已排除备选记入 ADR**（oracle）：多行收集成本有限且更符合自然写法；但仍需处理围栏问题 ⇒ 选 A |
| G 只拒 `<5`、`>5` 取前 5 或合并 | — | 拒绝：取前 5 就是 THEN 截断根因；合并无通用映射（oracle） |

**推荐 A**。

### 具体动作

1. `_lib/delta_carrier.py::parse_semantic_requirements`（含 `SemanticRequirementsResult` / `Problem` 结构，见 In Scope 规格）。
2. `generate_full_proposal.py` 委派 + 三态报错；`delta` 头行解析不动。
3. doctor 新分支（`invalid` 短路在前）+ `Finding.line`。
4. 文档：builder SKILL D3、doctor SKILL:71、add-improve、planner 指针（role block 外）。
5. 存量 3 份 / 4 条 6 段 chunk 规范化（逐条期望 WHEN/THEN 在 AC-7 里钉死）。
6. 本稿补 `**delta**` / `**语义要求**`（MODIFIED `spec-delta-generator-fidelity::spec-delta-semantic-requirement-carrier`）。
7. 新增测试 + 刷新 `tests/fixtures/proposals_corpus_snapshot.json`。

## **delta** / **语义要求**（本稿自身，dogfood）

**delta**: modified spec-delta-generator-fidelity
**语义要求**: spec-delta-semantic-requirement-carrier | The improvement MUST be able to carry a **semantic requirement** that the delta generator renders into a requirement with a non-tautological scenario. The carrier is one or more **bold head lines** at column 0 (requirement, body, scenario, WHEN, THEN separated by a vertical bar; one entry per line, or entries separated by double semicolons on one line). Each entry MUST split into exactly five non-empty fields; a malformed entry (wrong field count or empty field) MUST be refused naming the entry index, actual field count and line, and MUST NOT be silently skipped. A head line whose value is empty MUST be refused as an empty carrier. When no carrier exists the generator MUST refuse naming the missing carrier. Head lines inside fenced code blocks MUST be ignored. The generator MUST NOT fall back to machine-generated names. | carrier accepts multiple bold head lines and rejects malformed chunks | an improvement declares several **语义要求** bold head lines one per entry | all entries render into requirements and a malformed entry is refused naming its index, field count and line

## Acceptance

- [ ] **AC-1（多行全量收集 · 先红后绿）** fixtures：① 5 行重复 `**语义要求**` 头行（各 5 段）⇒ `generate_spec_delta` 产出 **5 条** `### Requirement:`（逐名断言、顺序保持）；② 单行 `;;` 多条既有写法 ⇒ 输出与改动前**逐字一致**；③ 多行 + `;;` 混排 ⇒ 全量收集、N 编号按文档顺序 → 行内 `;;` 顺序；④ `**delta**: ADDED <cap>`（大写，存量存在）与全角 `**语义要求**：` 均识别；⑤ 尾部 `;;` / 连续 `;;` / 空白 chunk 被忽略不报错
- [ ] **AC-2（段数或字段非空失败 · 逐条 fail-loud 可判诊断）** fixtures：4 段、6 段（文案写「实际 6 段」）、5 段含空字段（`a|b||d|e`）⇒ `ValueError` 消息含「第 1 条」「实际 M 段」/「字段 #k 为空」「期望 5 段」、行号、修复指引；**不含**精确前缀 `缺少 **语义要求** 载体`；「合法 + 非法」混排 ⇒ **整体拒绝**（不产部分 delta）；文件面 bats 断言 `openspec/changes/<name>/specs/` 无 `spec.md`
- [ ] **AC-3（三态 + 判别性 fixture + 作用域 + 边界 · 可机判）** ① 无 `**语义要求**` 头行 ⇒ 仍含精确前缀 `缺少 **语义要求** 载体`；② 有头行但值为空 / 全空 chunk ⇒ 独立诊断（含「载体为空」+ 行号，不含该前缀）；③ 有头行但段数错 ⇒ 含「语义要求」不含该前缀；**判别性一对**：④a「合法 chunk + 空值头行」⇒ ③ 格式错（`problem.reason=empty_header`, `index=None`）；④b「仅 `;;` 头行 + 空值头行」⇒ ② 载体为空（`nonempty_chunk_count==0`）；⑤ fenced code block 内的 `**语义要求**:` 示例**被忽略**（pin）；⑥ 缩进 / `- ` 列表前缀 / 续行的 `**语义要求**` 不被当头行（pin）；⑦ BOM 前缀不破匹配
- [ ] **AC-4（doctor 同源门 · 含既有测试修正）** `test_doctor_improvement_delta_carrier.py::test_legal_values_are_silent` 的 fixture 改为带合法 `**语义要求**` 并拆出「added/modified 缺 carrier ⇒ CRITICAL」新用例；空载体 / 段数错 / 空字段 ⇒ CRITICAL 且 `Finding.line` 非空；`delta: none`/缺省（即使带 `**语义要求**`）⇒ 静默；`invalid` 取值仍走既有短路文案（不叠加语义报错）；全仓 `improvement-delta-carrier` 零红
- [ ] **AC-5（单一真源 · 稳定可机判）** `skills/**/*.py` 与 `_lib/**/*.py` 中 `**语义要求**` 的解析正则只允许出现在 `_lib/delta_carrier.py`（`grep` 断言，排除 `__pycache__`）；generator / doctor 引到的 `parse_semantic_requirements` 的 `inspect.getsourcefile` 指向 `_lib/delta_carrier.py`；`**delta**` 头行解析**不**迁移（行为不变）
- [ ] **AC-6（文档锚点 + 门绿）** `skills/rdd-builder/SKILL.md` 含多行示例锚点且「粗体头行」仍在；`skills/add-improve/SKILL.md` 提到 carrier；`skills/rdd-planner/SKILL.md` 提到 carrier **且在 role block 之外**（`test_rdd_quick_isolation.bats` 仍绿）；`skills/rdd-doctor/SKILL.md` category 描述已同步；`./test.sh --gates` 绿 + `./test.sh --full --regression` **新增失败 0**
- [ ] **AC-7（既有行为不回归）** 既有 `tests/unit/test_generate_full_proposal_delta.py` / `test_spec_delta_generator_shape.py` / `test_spec_delta_generator_modified.py` / `test_generate_full_proposal.py` / `test_doctor_improvement_delta_carrier.py` / `test_p0_delta_carrier_form.bats` 全绿；3 份 / 4 条规范化后：条目数不变，`then` == 真 THEN、`when` == 合并后 WHEN（逐条断言）；`tests/fixtures/proposals_corpus_snapshot.json` 已刷新
- [ ] **AC-8（全语料零 problem）** 对 `.rddf/improvements/*.md` 中所有含 `**语义要求**` 头行的改善文件（规范化的 3 份 + 其余 18 份 + 本稿）调 `parse_semantic_requirements`：`problems` 为空且 `requirements` 非空

## Capabilities

- **MUST**：`**语义要求**` 支持**多行重复头行**（列首，无缩进/列表前缀；围栏内忽略）**与**单行 `;;` 分隔两种写法，解析为全部条目。
- **MUST**：每个非空 chunk 按 `|` 切后**恰好 5 段且 5 段均非空**；否则拒绝生成并指名第 N 条 / 实际段数或空字段 / 行号，不静默跳过、不产部分 delta。
- **MUST**：诊断三态可区分（无头行 / 载体为空 / 段数或字段错），前者保留精确前缀 `缺少 **语义要求** 载体`。
- **MUST**：解析为**单一真源**（`_lib/delta_carrier.parse_semantic_requirements`），generator 与 doctor 共用。
- **MUST**：doctor `improvement-delta-carrier` 对 `delta ∈ {added, modified}` 校验语义要求（缺/空/错 ⇒ CRITICAL + `line`）。
- **MUST NOT**：不改 `**delta**` 取值分类与头行解析；不换字段分隔符 / 不引转义或 YAML；不追溯改已归档工件；不静默丢 chunk；不把 `problems` 非空时的 `requirements` 当可用结果。

## Impact

- **触及**：`_lib/delta_carrier.py`、`skills/rdd-builder/scripts/generate_full_proposal.py`、
  `skills/rdd-doctor/scripts/checks/improvement_delta_carrier_check.py`、
  `skills/rdd-builder/SKILL.md`、`skills/rdd-doctor/SKILL.md`、`skills/add-improve/SKILL.md`、
  `skills/rdd-planner/SKILL.md`、3 份存量 improvement（4 条 chunk 段边界）、
  `tests/unit/` + `tests/integration/`、`tests/fixtures/proposals_corpus_snapshot.json`（刷新）。
- **活规范影响**：本稿带 `**delta**: modified spec-delta-generator-fidelity` ⇒ 归档时将 MODIFIED
  `openspec/specs/spec-delta-generator-fidelity/spec.md::spec-delta-semantic-requirement-carrier`。
- **已知残留（已登记：fix-live-spec-truncated-then-residue）**：3 份活规范 `deferral-registration` /
  `worktree-build-hint` / `arch-handoff-cross-tree-diagnostics` 的 THEN 截断错误见
  `fix-live-spec-truncated-then-residue`（不改归档工件）。
- **行为变更风险**：中 —— 解析收严（`≠5` 或空字段从「静默取前 5」变为「拒绝」）。缓解：3 份存量已规范化；
  AC-1 单行写法逐字回归；AC-2/AC-3 诊断分支；AC-8 全语料零 problem。
- **不做的事**：不挂 `pre_create_brainstorm_check`；不加启发式门；不改 `phase0_approval.sh` info；
  不直接改 3 份活规范。
- **回滚**：`parse_semantic_requirements` 单点回退到原 `_semantic_requirements` 实现 + doctor 关新分支；
  3 份改善段边界可单独回退（回退后 6 段重新触发静默截断 —— 回滚说明须写明该代价）。
