---
优先级: P2
来源: 2026-12-17 对照 opencode 侧「architect 产出形态契约」逐行检查 rdd-workflow 文档约定 —— 三类架构文档的落点/边界表（ADR / theme doc / 实施与流程工件）在 rdd-workflow 只有第 1 行有明文契约与机械门，第 2、3 行缺失，且文档内部存在三处相反/冲突口径；相关背景见 .rddf/reviews/docs-adr-architecture-audit-2026-11-17.md:18（该报告的 P1-1 已由 docs/architecture/agent-role-alignment.md 落地，本项是其延伸）
阶段: phase-1
分类: docs
类型: improvement
主题: 2026-08-26 文档与代码一致性审计后续修复
状态: "✅ **已完成并归档**（2026-12-17 归档） · 原记录：已批准（2026-12-17 · planner 审查通过 + 修订（metis 1 轮 14 条全采纳：Primary ADRs 归属定案 / 悬空引用 / 结构化测试 / 模板改动移出另案）· metis 真审查 1 轮）"
roadmap_ref:
  project_id: 2026-08-26 文档与代码一致性审计后续修复
  phase: phase-1
---

**优先级**: P2 | **来源**: 2026-12-17 对照 opencode 侧治理契约检查 rdd-workflow 文档约定 | **阶段**: phase-1 | **分类**: docs | **类型**: improvement

**主题**: 2026-08-26 文档与代码一致性审计后续修复

> **挂载说明**：来源（2026-12-17 跨仓契约检查）与所挂 theme（2026-08-26 文档与代码一致性审计后续修复 / phase-1）不是同一批 —— 挂此 theme 是因为该 theme 的 phase-1 承载「文档与代码一致性 + 文档约定漂移」类改进（先例：`fix-theme-doc-p0-source-contract-drift` 亦挂此 theme），且无更贴切的活跃 theme。

## metis 结论（planner 阶段固定审查者 · 1 轮）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **Primary ADRs 归属冲突** | `skills/rdd-arch/SKILL.md:471-488` 主题文档模板示例带 `## Primary ADRs` 段，`skills/rdd-planner/SKILL.md:250,257` 却断言「per-Page theme doc 不含 `## Primary ADRs` section」；实测 `docs/architecture/*.md` 0 篇含该段，权威索引在 `docs/architecture/README.md:11` Doc Map 的 `Primary ADRs` 列 | **采纳（定案 README Doc Map）**：In Scope 增修 `rdd-arch` SKILL 的模板示例（删 `## Primary ADRs` 段、指向 README Doc Map）；新增 AC-4「三处口径一致」结构化断言 |
| M-2 悬空引用 | `skills/rdd-arch/SKILL.md:412,454` 写 `per ADR-0057 §Update Convention`，但 ADR-0057 无该节；真正的 Update Convention 在 `docs/architecture/README.md:31` | **采纳**：纳入 In Scope，改指 README Update Convention；AC-3 断「无该字符串残留」+ 锚点可解析 |
| M-3 决策背书缺失 | 本项自称「改约定不该静默」，却只走 improvement 流程，无决策依据 | **采纳**：Why 明写「为何不新立 ADR」——边界表是既有已采纳决策的汇编（ADR-0057:40 双工件、`docs/adr/ADR-0000-template.md:7-9` 推导/证据路由、ADR-0060:40、`docs/architecture/README.md:33` 既有 must）；SKILL「建议」与 README must 冲突 ⇒ 统一是向既有条款对齐，不是新决策。附边界：若 planner/architect 认定属新决策 ⇒ 先由 architect 出 ADR/修订，本项暂停 |
| M-4 应写/不应写 穷举还是示例；与既有消费方对账 | 若按穷举理解会与 `skills/deps/SKILL.md:42,121`（design.md 的接口行）和 `_lib/change_alignment.py:153-250`（design.md 须引 ADR）冲突；「不应写决策记录本身」字面有歧义 | **采纳**：改为「至少含（示例式）」+ 对账句；把该条改成「**不新立**未入 ADR 的决策；须引用 ADR 编号」 |
| M-5 「无主题文档模板」失实 | `skills/rdd-arch/SKILL.md:471-488` 已有模板示例 | **采纳**：改写为「缺 docs/architecture 侧权威模板；SKILL 示例与 planner 断言冲突（由 M-1 修）」 |
| M-6 「与 opencode 侧表格同字段」无可核对对象 | opencode 侧不在本仓、无门 | **采纳**：删该表述；Capabilities 降调为「本轮仅本仓侧成文；跨仓字段一致性无机械门，属已知残留」 |
| M-7 语言不一致 | `docs/architecture/README.md` 英文，AC 却用中文锚点 | **采纳**：README 边界段用英文（AC 锚点为英文子串，必要处括号注中文）；SKILL 侧用中文锚点 |
| M-8 SKILL 段范围未界定 | `:234` 也有「建议」，与 `:454-469` 两处 | **采纳**：两处都改（写进 What Changes），断言限定在这两段内 |
| M-9 同批同步触发集合未界定 | 新建？改 Status/supersede？改 theme doc 回改 ADR？ | **采纳**：写死触发集合 = 新建 ADR / ADR 状态变更（含 supersede）/ 新增 skill 或 handoff；单向（不反向要求改 theme doc 回改 ADR）；`docs/adr/README.md` 由生成器 + 索引门守，不列为手改要求 |
| M-10 测试判别力≈0 | 全文 grep 自己写的中文短语；先例 `tests/unit/test_agent_role_alignment_doc.py:58-90` 明确反对「出现即可」 | **采纳**：AC-1 改结构化解析 Markdown 表（必需 3 个 type 键 + 4 列非空）；AC-2 正锚点固定到改写句的新短语（唯一，非既有 README:7）、负锚点限定 README 第 5 行 block；锚点检查复用 `test_agent_role_alignment_doc.py:93-115` 同法 |
| M-11 模板改动是无门新约定 + AC-4 前提不成立 | `_lib/arch_quality_gate.py:349-357` 跳过 `-0000-template.md`；`tests/unit/test_arch_quality_gate.py:708-711` 对模板首个 `≤ N 行` 有断言 | **采纳**：整体删除模板改动（移入 Out Scope 并记理由）；原 AC-4 删除 |
| M-12 AC-5 命令错 | `./test.sh --gates` 不含 pytest/bats ⇒「含新增测试」是假话 | **采纳**：改 `./test.sh --unit`（或指定 pytest 文件）+ `./test.sh --gates`；归档前 `./test.sh --full --regression` |
| M-13 存量 / 链接 / 引文 / 挂载说明 | 18 篇既有 theme doc 无一篇满足新清单；README 链接需过 `check_md_links.py`；审查报告引文为 `:18` 且 P1-1 已由 `agent-role-alignment.md` 落地（本项是延伸，非未修缺口）；来源与挂载 theme 不同批 | **采纳**：Out Scope 写明存量不追溯；AC-5 加链接判据；引文改正并改写为「延伸」；正文加挂载说明 |

## 架构依据

ADR-0057 确立了「ADR + theme doc 双工件」模型（`ADR-0057:40`：ADR = atomic decision record，theme doc = topic current-state snapshot）；
ADR-0060 给 **ADR** 补了形态契约（模板 + `adr_shape_check.sh` + `arch_quality_gate.py::adr_shape_findings`）。
但「三类文档各自应写什么 / 不应写什么」的**落点边界表**在 rdd-workflow 只成型了第 1 行：

| 类型 | 存放位置 | rdd-workflow 现状 | 缺口 |
|---|---|---|---|
| 架构决策（ADR） | `docs/adr/ADR-*.md`（默认可发现，ADR-0016:81-88） | ✅ ADR-0060 形态契约：行预算 250、必备四章、Verification 前瞻判据、备选表 ≥3 行且含结论列、过程日志信号（`_lib/arch_quality_gate.py:193-233,402-426`）；opt-in + warning 级、基准线 `--diff-baseline` | ⚠️ 无「与其他 ADR 的偏离说明」约定（只有 `References` / `关联 ADR` / `supersedes`）；「同批同步」口径不一（`docs/architecture/README.md:33` 写 **must**，`skills/rdd-arch/SKILL.md:234,456` 写「**建议**」） |
| 架构主题 / 机制文档（theme doc） | `docs/architecture/*.md`（`_DEFAULT_ARCHITECTURE_DIR`，`_lib/arch_quality_gate.py:43`） | ⚠️ 只有角色定义（ADR-0057:40「组合叙事 + 当前架构快照」）与存在性检查（`skills/rdd-doctor/scripts/checks/arch_audit_check.py:_check_theme_docs`）+ ADR 引用可解析（`_check_arch_alignment`） | ❌ 无「应写什么」清单；**没有「不写决策理由与备选论证」的规定** —— `docs/architecture/README.md:5` 反而写 theme doc 解释 `why a piece of the system exists (intent + trade-offs)`，与「决策用 ADR，描述用 theme doc」相反；无 docs/architecture 侧权威模板（`skills/rdd-arch/SKILL.md:471-488` 的示例与 `rdd-planner/SKILL.md:250,257` 的「不含 `## Primary ADRs`」断言冲突） |
| 实施与流程工件 | `openspec/changes/<name>/design.md`、`tasks.md`、`.rddf/plans/**` | ⚠️ ADR 模板把「推导与证据」**路由到** `openspec/changes/*/design.md` 或 `tasks.md`（`docs/adr/ADR-0000-template.md:7-9`）；`design.md` 无 skill owns（`skills/rdd-builder/SKILL.md:53`）；接口行被 `skills/deps/SKILL.md:42,121` 消费 | ❌ 无明文「不新立未入 ADR 的决策；须引用 ADR 编号」；只有 ADR-0019 `change_arch_alignment` 间接约束（design.md 引 ADR 须存在且已采纳 / 反模式须有 ADR 背书 / tasks.md ≥80% 追踪 ADR；`_lib/change_alignment.py:153-250`；全 warning 级，`STRICT_CHANGE_GATE=yes` 才 error） |

**同源断点**：ADR-0060 自己声明两边需同源（`docs/adr/ADR-0060-adr-shape-contract-and-gate-demotion.md:92`：「rdd-workflow 与 opencode 两处约束需同步维护，存在措辞漂移风险」；`:124` 列出 opencode 侧同源约束）。现状是 opencode 侧有完整三类文档落点表，rdd-workflow 侧只有 ADR 一行。
相关背景：`.rddf/reviews/docs-adr-architecture-audit-2026-11-17.md:18` 曾把「rdd-workflow 侧完全没有镜像 opencode 侧的角色矩阵声明」判为**最大的系统性缺口**；其 P1-1 已由 `docs/architecture/agent-role-alignment.md` 落地 —— 本项是**该报告的延伸**（补文档类型落点边界），不是「仍未修」的缺口本体。

**为什么这类缺口会静默**：无任何门比对「主题文档 / 实施工件的叙述」与「文档类型边界」——`adr_shape_check` 只扫 `docs/adr/ADR-*.md`、`arch_audit_check` 只看 theme doc 存在性、`change_arch_alignment` 只查 ADR 引用；三条都不管 theme doc「写了什么」或 design.md「有没有自己立决策」。

**为何不新立 ADR（决策背书）**：边界表是既有已采纳决策的汇编，不引入新决策 ——
① ADR-0057:40「决策用 ADR，描述用 theme doc」（双工件模型）；
② `docs/adr/ADR-0000-template.md:7-9` 已把推导与证据路由到 `design.md` / `tasks.md`；
③ ADR-0060:40 决策文档只回答三件事 + 模板/门已落；
④ `docs/architecture/README.md:33` 的 Update Convention 已写 **must**（`skills/rdd-arch/SKILL.md:234,456` 的「建议」是与之冲突的漂移 ⇒ 统一是向既有条款对齐）。
**边界**：若 planner / architect 认定「三类文档边界表 + must 强度」构成新决策 ⇒ 先由 architect 立 ADR（或修订 ADR-0057 / ADR-0060）再实施，本项暂停。

## 范围

- **In Scope**:
  - `docs/architecture/README.md`（英文）：
    1. 新增 `## Document Types and Boundaries`（或等价英文标题，实现时固定）段 —— 4 列 Markdown 表（`Type` / `Location` / `Write` / `Do not write`），3 个必需 type 键：`ADR`、`theme doc`、`implementation / process artifacts`；表为「**至少含**（示例式）」而非穷举；附对账句（design.md 的接口行由 `skills/deps/SKILL.md:42,121` 消费；design.md 须引 ADR、反模式须有 ADR 背书，per ADR-0019）；
    2. 修正 `:5` 的 theme doc 角色表述：去掉 `intent + trade-offs`，写明「现行状态与结构接缝；决策理由与备选方案见 ADR」；
    3. Update Convention 写死触发集合 = 新建 ADR / ADR 状态变更（含 supersede）/ 新增 skill 或 handoff；单向（不反向要求改 theme doc 回改 ADR）；`docs/adr/README.md` 由 `_lib/adr_index_generator.py` + `tests/unit/test_adr_index_gate.py` 守，不列为手改要求；
  - `skills/rdd-arch/SKILL.md`：
    1. `:234` 与 `:454-469` 两段的主题文档同步从「**建议**」改为「**必须**」（与 README:33 同强度），指向 `docs/architecture/README.md#update-convention` / README 的边界表（不复制全文，避免第二份真源）；
    2. `:412,454` 的 `per ADR-0057 §Update Convention` 悬空引用改为指向 `docs/architecture/README.md#update-convention`；
    3. `:471-488` 的模板示例删除 `## Primary ADRs` 段、改为指向 README Doc Map（权威索引 = `docs/architecture/README.md:11` 的 `Primary ADRs` 列）；
  - 新增 1 条结构化回归测试（`tests/unit/` 或 `tests/integration/`，见 AC-1..AC-4）。
- **Out Scope**（逐名豁免，防 scope creep）：
  - **不改** `docs/adr/ADR-0000-template.md`：metis M-11 指出「偏离说明」是新的无门约定，且 `_lib/arch_quality_gate.py:349-357` 的 `_iter_adr_files` 跳过 `-0000-template.md`、`tests/unit/test_arch_quality_gate.py:708-711` 对模板首个 `≤ N 行` 有断言 ⇒ 模板改动另案（`另案（backlog：adr-template-deviation-hint）`）；同时「同批同步」提示不进模板（README 已载）；
  - 既有 ADR / 既有 theme doc 正文的存量改写（存量不追溯，per ADR-0060 先例；现况：18 篇 theme doc 无一篇按该边界表审计过）；
  - 不给 theme doc 加启发式「内容越界」检查（不可机械判定；参考 ADR-0060「负面/风险」对启发式的警告）；
  - 不改 ADR-0060 已落地的形态门语义（`adr_shape_findings` 的必备章节/预算/信号集）；不改 `change_arch_alignment`（ADR-0019）三项检查；
  - 不改 opencode 侧提示词（另一仓库）；不改 `.rddf/plans/**` 的 TDD 5 步结构；
  - 不改 `docs/adr/README.md`（由 `_lib/adr_index_generator.py` 生成）与 `docs/superpowers/specs|plans` 历史文档（含 `intent + trade-offs` 字样的历史残留不触碰）；
  - 不为「同批同步」造自动门（谁改 ADR 必须改哪个 theme doc 不可靠判定）——只统一口径成文；不加跨仓字段一致性门。

## Why

同一份「三类文档落点表」在 opencode 侧是治理契约，rdd-workflow 侧却只有 ADR 一行有约束，
另两行是**空白甚至反向**：

1. **theme doc 的定位自相矛盾**：ADR-0057:40 说「决策用 ADR，描述用 theme doc」，
   `docs/architecture/README.md:5` 却说 theme doc 解释 `why ... (intent + trade-offs)`
   —— 读者会把决策理由 / 取舍论证写进 theme doc，与「决策用 ADR」相反；
2. **同批同步口径不一（must vs 建议）**：README:33 要求 same change 同步更新，
   SKILL `:234` 与 `:456` 仅「建议」⇒ 走 SKILL 的 agent 有合法理由不同步（口径差异即漂移入口）；
3. **悬空引用**：SKILL `:412,454` 引 `ADR-0057 §Update Convention`，ADR-0057 无此节 —— 单一真源指错；
4. **Primary ADRs 归属冲突**：`rdd-arch` SKILL 模板示例含 `## Primary ADRs` 段，`rdd-planner` SKILL 却说 theme doc 不含该段（实测 0/18 篇含该段，权威索引在 README Doc Map 的 Primary ADRs 列）；
5. **实施工件无「不新立决策」明文**：ADR 模板把推导与证据**路由**到 design.md/tasks.md，
   但没有反向的「这些工件不承载决策记录本身」条款；只有 ADR-0019 的间接引用检查兜底；
6. **背景**：`.rddf/reviews/docs-adr-architecture-audit-2026-11-17.md:18` 曾把角色矩阵未镜像判为最大系统性缺口；P1-1 已由 `agent-role-alignment.md` 落地，本项是同一方向的**延伸**（文档类型落点边界）。

**为什么不本轮直接改掉**：本项要动 `docs/architecture/README.md` + `skills/rdd-arch/SKILL.md` +
新增测试（多文件、跨文档/流程契约面），属于需要 planner 审查与 change 流程的改动；
「顺手把 README 改一句」会绕过审查，且改的是「约定本身」（口径决定 agent 行为），不该静默发生。

**为何不新立 ADR**：见「架构依据」末段（既有 ADR-0057/0060 + 模板 + README:33 已给出依据；本项是对齐/展开，不是新决策）。

**成本 / 不修的代价**：改动约 2 个文档 + 1 条测试，成本有界；不修的代价是
每一轮走 SKILL 的 agent 都可能按「建议」跳过主题文档同步、按 README 把决策论证写进 theme doc，
且没有任何门会报告它。

## What Changes

1. **`docs/architecture/README.md`**（英文段落，与文件语言一致）：新增 `## Document Types and Boundaries` 段，
   含 4 列表（`Type` / `Location` / `Write` / `Do not write`），3 个必需 type 键与「至少含（示例式）」措辞：
   - **`ADR`**（`docs/adr/ADR-*.md`）：Write = what is decided / why / alternatives comparison（≥3 行含结论列）/ consequences & trade-offs / checkbox **Verification** criteria / related & deviating ADRs + same-change sync requirement；Do not write = implementation steps、derivation/evidence、review/process log、queue/ledger counts；
   - **`theme doc`**（`docs/architecture/*.md`）：Write = current-state snapshot & mechanism truth（protocol field tables / state machines / invariants & decision rules / interface matrix / directory layout / operational flow）；Do not write = decision rationale & alternatives argument（cite ADRs instead）；
   - **`implementation / process artifacts`**（`openspec/changes/**/design.md`、`tasks.md`、`.rddf/plans/**`）：Write = implementation steps、task breakdown、evidence & acceptance records；Do not write = decision record itself（不新立未入 ADR 的决策；须引用 ADR 编号）。
   - 对账句：design.md 的 `定义|接口|提供：` / `使用|调用|依赖：` 行由 `skills/deps/SKILL.md:42,121` 消费；design.md 须引 ADR、反模式须有 ADR 背书（ADR-0019 / `_lib/change_alignment.py:153-250`）。
   - 修正 `:5`：theme doc 描述**current state**与结构接缝；决策理由与备选方案见 `../adr/README.md`（去掉 `intent + trade-offs`）。
   - Update Convention：保留 `must`，写明触发集合（新建 ADR / ADR 状态变更含 supersede / 新增 skill 或 handoff；单向；`docs/adr/README.md` 由生成器守）。
2. **`skills/rdd-arch/SKILL.md`**：
   - `:234` 与 `:454-469`：主题文档同步「**建议**」→「**必须**」（与 README:33 同强度），并指向 README 的边界表/Update Convention 作为单一真源（不复制整张表）；
   - `:412,454`：`per ADR-0057 §Update Convention` → 指向 `docs/architecture/README.md#update-convention`；
   - `:471-488` 的模板示例：删除 `## Primary ADRs` 段，改为指向 README Doc Map（`docs/architecture/README.md:11` 的 `Primary ADRs` 列）—— 与 `skills/rdd-planner/SKILL.md:250,257` 的断言一致（该文件**不改**）。
3. **新增 1 条结构化回归测试**（落 `tests/unit/` 或 `tests/integration/`，见 AC-1..AC-4）：
   - 解析 README 的边界表（Markdown 表格）+ 必需 type 键集合 + 每行 4 列非空 + `Do not write` 列锚点；
   - README 第 5 行 block 的负向/正向锚点（不全文 grep）；
   - SKILL 两段范围断言（正则 `建议` / `必须|must`）+ 无 `ADR-0057 §Update Convention` 字符串 + 锚点可解析（复用 `tests/unit/test_agent_role_alignment_doc.py:93-115` 同法）；
   - 三处 Primary ADRs 口径一致断言。

## Acceptance

- [ ] **AC-1（边界表结构化落盘）** `docs/architecture/README.md` 新增边界段（英文标题，实现时固定并在测试中同源），含 4 列 Markdown 表（`Type` / `Location` / `Write` / `Do not write`）：解析后必含 3 个必需 type 键（`ADR`、`theme doc`、`implementation / process artifacts` —— 精确写法实现时选定并作为测试常量）、每行 4 格非空；`Do not write` 列逐行锚点（英文子串）：ADR 行含 `implementation steps` 与 `process`/`ledger` 类锚点；theme doc 行含 `decision rationale`；implementation 行含 `decision record`。结构断言用 Markdown 表解析 + 常量集合比对（**不得**仅「关键词在全文出现」）；缺表/缺行/缺格/空格时断言消息须指明缺哪个 type 键；只要求这 3 个必需键存在（允许未来追加第 4 类而不红）。
- [ ] **AC-2（theme doc 定位改写 · 判别性正负锚点）** `docs/architecture/README.md` 顶部（原第 5 行所在 block）不再出现 `intent + trade-offs`；同一 block 出现改写句的新短语（实现时选定、测试同源，例如 `Decision rationale and alternatives belong to the ADRs`）；负向断言仅作用于该 block（不全文/全仓 grep —— `docs/superpowers/**` 有历史残留不触碰）。
- [ ] **AC-3（同批同步口径统一 + 无悬空引用）** `docs/architecture/README.md` 的 Update Convention 与 `skills/rdd-arch/SKILL.md` 的 `:234` / `:454-469` 两段同强度：SKILL 该两段内不出现正则 `建议`，且出现 `必须|must`（正则，大小写不敏感）；README 保留 `must`；触发集合写明（新建 ADR / ADR 状态变更含 supersede / 新增 skill 或 handoff；单向）；`docs/**` 与 `skills/**` 不再出现字符串 `ADR-0057 §Update Convention`（`.rddf/**` 工作工件的追溯记述不属文档面）；SKILL 指向 `docs/architecture/README.md#update-convention` 且该锚点解析到真实标题（复用 `tests/unit/test_agent_role_alignment_doc.py:93-115` 锚点存在性检查同法）。
- [ ] **AC-4（Primary ADRs 归属三处一致）** 权威 = `docs/architecture/README.md:11` Doc Map 的 `Primary ADRs` 列（实证：`docs/architecture/*.md` 0 篇含 `## Primary ADRs` 段）；`skills/rdd-arch/SKILL.md:471-488` 的模板示例不含 `## Primary ADRs` 段并指向 README Doc Map；`skills/rdd-planner/SKILL.md:250,257` 保持「theme doc 不含 `## Primary ADRs`」的断言不动；同一测试内断言三者同时成立（README 表头含 `Primary ADRs` 列 + rdd-arch SKILL 模板段不含 `## Primary ADRs` + rdd-planner SKILL 仍含其断言）。
- [ ] **AC-5（链接 + 门 + 回归）** `docs/architecture/README.md` 新增/改动的链接通过 `python3 tests/scripts/check_md_links.py --all`（及 `--adr-refs docs/architecture` / `--versions docs/architecture` 既有链路）；新增测试通过 `python3 -m pytest <新增测试> -q` 与 `./test.sh --unit`；`./test.sh --gates` 全绿；归档前 `./test.sh --full --regression` 新增失败 0。

## Capabilities

- **架构文档三类工件的落点边界契约**（rdd-workflow 侧成文：ADR / theme doc / 实施与流程工件 的「应写 / 不应写」，示例式「至少含」+ 与 deps / change_alignment 消费方对账）；
- **ADR↔theme doc 同批同步口径统一**（README / SKILL 同强度 `must`，消除 must vs 建议 分叉；触发集合写死）；
- **单一真源修复**（SKILL 的 `ADR-0057 §Update Convention` 悬空引用改指 README；Primary ADRs 归属统一到 README Doc Map）；
- **本轮仅本仓侧成文**：跨仓（opencode 侧）字段一致性**无机械门**，属已知残留（不在本项范围）；
- **不新增**启发式内容门 / 不引入第二份判据实现（只在既有文档 + 一条结构化测试内收敛）。

## Impact

- **影响面**：`docs/architecture/README.md`、`skills/rdd-arch/SKILL.md`（`:234` / `:412,454` / `:454-469` / `:471-488`）、
  新增 1 条测试；无源码/CLI/状态机改动；不改 `rdd-planner/SKILL.md`、不改 ADR 模板、不改 ADR 正文。
- **行为变更风险**：低 —— 纯文档契约 + 一条测试；无 gate 强度上调、无既有 ADR/theme doc 存量改写。
  **误报风险**：新增结构化测试按锚点断言，文档措辞变更会让测试红（这正是要的，防止口径回退）；
  若日后重写 README 措辞，需同步更新测试锚点 —— 属可接受的维护成本。
- **等待的代价**：本项批准前，README 与 SKILL 继续同时给出相反口径，
  agent 可合法跳过 theme doc 同步、把决策论证写进 theme doc，且无门报告。
- **不做的事**：不改 ADR-0060 形态门；不改 ADR-0019 change_arch_alignment；不改 ADR-0000-template（另案 `backlog：adr-template-deviation-hint`）；不扫既有 ADR/theme doc 存量；不造 theme doc 内容检查器；不改 opencode 侧；不改 `.rddf/plans/**` 结构；不改 `docs/adr/README.md`。
- **回滚**：文档 + 测试均为单点可回退。
