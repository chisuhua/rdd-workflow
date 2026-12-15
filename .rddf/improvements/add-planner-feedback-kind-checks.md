---
优先级: P2
来源: 2026-12-14 追踪 planner→arch 反馈通道（ADR-0042）时实测 —— `VALID_KINDS` 4 种只有 1 种有产出逻辑；
  oracle 第 1 轮 REJECT + metis 第 1 轮 gap 分析后：改正数据源 / 合法集合 / adr_drift 记录集 / 别名等价类
阶段: phase-3
分类: governance
类型: feature
主题: 流程定制层
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-15 · planner 批次审查通过 + oracle/metis 各 1 轮 · 实装 coverage_gap / roadmap_staleness / adr_drift 三种 kind（合法集合用 list_valid_projects / 主题等价类 / adr_drift 按方向二分） · rdd-builder P0 approve → openspec change 立项，P1.5 mode=worktree）"
roadmap_ref:
  project_id: 流程定制层
  phase: phase-3
---

**优先级**: P2 | **来源**: 2026-12-14 通道追踪实测 | **阶段**: phase-3 | **分类**: governance | **类型**: feature

**主题**: planner-feedback 的 4 种 kind 只有 1 种实现 —— arch 永远收不到「你自己记录陈旧」这一类反馈

## 审查记录（oracle 第 1 轮 + metis 第 1 轮 · 已逐条复核）

| # | finding（planner 已回源码复核） | 处置 |
|---|---|---|
| O1-1 | **数据源取错**：`_lib/roadmap_validate._extract_main_doc_phases` 只返回 phase id 集合（`:35-45`），**无 Theme 无 Status** | **采纳**：改用 `_lib/populate_lib._parse_main_doc_phase_skeleton`（`:169-191`，返回 `PhaseRecord(phase_id, theme, status)`） |
| O1-2 | **合法集合取窄**：合法 project_id = skeleton Theme ∪ phase fragment `主题`（`_lib/planner_attach.py:136-144`）。`phase-4.md:6` = `主题: [多方对称与回归, 多方对称 + 回归 (P1-P3, 后续)]` ⇒ `多方对称与回归`（11 条）合法 | **采纳，并修正原稿读数**：原稿「2 个 Theme 悬空」是取窄假象；实测 `list_valid_projects()` 16 项，真悬空只有 `rdd-workflow`（2 条） |
| O1-3 / A12 | 归一旦写死 `ADR-%04d`，3 位 ADR 仓（`_lib/adr_catalog.py:22,67` 支持 ChipForge 3 位）会复现 29 条假缺失；另 `ADR-0000` 是**模板**（`arch_env_check.sh:106` 明确排除），而 `scan_adr_catalog` 的正则会收它 | **采纳**：id 比较用**数值**（`int(digits)`）；比较前**排除 `ADR-0000`** |
| O1-4 | `adr_drift` 应二分：handoff ⊂ disk（设计上正常的短暂状态）= warning；handoff ⊄ disk（记录说谎）= critical | **采纳**：拆两条，修复人不同 |
| O1-5 | 缺空 skeleton 哨兵 ⇒ spoke（根 `roadmap.md` 或无 roadmap）会让**全部** active_projects 被判悬空 | **采纳**：skeleton ∅ ⇒ 两类 roadmap kind 均不产出 |
| O1-6 | handoff 的 `adr_pattern` 是 **glob** `ADR-*.md`，`scan_adr_catalog` 要 **regex** ⇒ 直接透传匹配 0 文件 = 假 critical | **采纳**：走既有 4 步链 `_lib/adr_catalog._resolve_adr_pattern_for_caller()` |
| O1-7 | `coverage_gap` 依赖 roadmap Status，而 Status 本仓 10/10 恒 `active` 且无非 active 取值 ⇒ 恒久 warning，且「降级主题」无处可写 | **采纳**：severity 降 **info**，去掉「删除/降级」措辞；Status 词表属**另案（backlog：roadmap-theme-status-vocabulary）** |
| A11 | **`adr_drift` 的「handoff 记录了哪些 ADR」未定义**：handoff 有 `completed_adr_ids`(29) / `pending_adr_ids`(2) / `adr_count`(31)；而 0030/0031 是 pending 但**磁盘存在**（`ADR-0030-*` / `ADR-0031-*`）。只用 completed 比 ⇒ 0030/0031 被误判「未记」 | **采纳**：记录集写死 `completed_adr_ids ∪ pending_adr_ids`（= 31），AC 覆盖 pending 子集 |
| A12 | 磁盘 68 份含 `ADR-0000` 模板 ⇒ 差额天然 +1 | **采纳**：差额口径 = 磁盘**非模板** id（67）− 记录集（31）= **36**；原稿写 37 是含模板的数 |
| A13 | **`coverage_gap` 与 `roadmap_staleness` 用的不是同一个集合**：后者用 `list_valid_projects`（含别名），前者按 skeleton Theme **精确比** ⇒ 提案一旦 attach 到 fragment 别名，对应 skeleton 主题被**假报空转**。实测存在 3 组别名（见下） | **采纳**：`coverage_gap` 也按**等价类**（同一 phase 的 skeleton Theme ∪ 其 fragment `主题`）判定；新增 AC |
| A14 | AC「本仓恰 N 条」是**数据快照**：本仓 roadmap 每周在变，attach 一份提案即红；与仓库既有约定反向（`feat-fix-skill-manifest-drift` 明确「日期无关断言」） | **采纳**：本仓侧改为**性质断言**（每条报告的主题其等价类确实 0 提案、且不含合法别名），条数只在 fixture 里断 |
| A15 | AC「第二次 compute 后**所有** `stale == false`」范围未限（221 条 legacy 混入） | **采纳**：限定「本轮新增的 3 个 kind 条目」 |
| M10 | 缺「连续两次 compute 的 `feedback_id` 稳定」AC（id 依赖 improvements 扫描顺序 `:515` 的 counter） | **采纳**：新增 AC |
| slop#2 | `adr_drift` warning 的「差额 36」是装饰性指标（每天都是 36，不区分落后 1 份与 36 份，且无法清零） | **采纳**：warning 只报**布尔 + handoff 生成时间**（`arch_complete_at`），不报差额数字 |

**依赖说明**：只用**词表内已有**的 3 个 kind（`coverage_gap` / `roadmap_staleness` / `adr_drift`），**不触碰** `VALID_KINDS` ⇒ 不被接线提案的 D1 裁决阻塞。

**⚠ 叙事边界（metis 指出的隐藏意图偏差）**：本提案的 `adr_drift` / `roadmap_staleness` 是「arch/planner 读自己写的东西」，`suggested_action` 指向「重跑 arch-done」或「attach 提案」—— 严格说**不是** ADR-0042 第二句「planner 向架构师反馈」的那种「架构变更驱动 planner」。它实现的是**自身记录一致性检查**。保留本提案的理由是「3 个空 kind 必须填上 + roadmap/handoff 卫生」，不挂 ADR-0042 第二句的旗；它可独立于反馈通道本批立项。

## Why

`_lib/planner_feedback.py:45` 声明 4 种 kind，但 `compute_planner_feedback()` 只在 `:508` / `:519` 产出 `unmapped_proposal`，全仓无第二个生成点。实测：

```
total: 221 | by kind: {'unmapped_proposal': 221} | by status: {'open': 221}
```

`rddf arch status` 的 `Planner: 150 critical, 71 warning` 因此**全部关于同一件事**（提案没绑主题），没有一条是「arch 自己的记录陈旧」。

本仓现有三类真实漂移（2026-12-14 实测；口径见审查记录 O1-2 / A11 / A12）：

| 漂移 | 实测值 | 数据源 | 方向 / severity |
|---|---|---|---|
| arch-handoff 落后于 ADR 目录 | 记录集 = `completed`(29) ∪ `pending`(2) = 31；磁盘非模板 id = 67 ⇒ 未记录 **36** 份；handoff 生成于 2026-08-15 | `.arch-handoff.json` vs `scan_adr_catalog` 归一 id | handoff ⊂ disk ⇒ **warning**（布尔，不报数） |
| 排期指向不存在的主题 | `active_projects` 中 `rdd-workflow`（**2** 条）∉ `list_valid_projects()`（16 项）；`多方对称与回归`（11 条）是合法别名 ⇒ **不计** | `.planner-state.json` vs `planner_attach.list_valid_projects` | **warning** |
| 主题空转 | Phase Skeleton 中 **4** 个 active 主题的**等价类**内 0 条 proposal | `populate_lib._parse_main_doc_phase_skeleton` + fragment `主题` vs `active_projects` | **info**（见 O1-7） |

实测别名（3 组，skeleton 侧 vs fragment 侧）：

| skeleton Theme | fragment `主题` |
|---|---|
| `提案生成阶段 — 自动跨仓分析 (A1/A2/A3)` | `提案生成阶段 — 自动跨仓分析` |
| `审批交互阶段 — 引导式 RFC 内容确认 (B1/B3/D2)` | `审批交互阶段 — 引导式 RFC 内容确认` |
| `多方对称 + 回归 (P1-P3, 后续)` | `多方对称与回归` |

## What Changes

1. **数据源与集合（单点复用，不新写 parser）**：
   - Phase Skeleton（Theme + Status）：`_lib/populate_lib._parse_main_doc_phase_skeleton(path)`；roadmap 路径与 `planner_attach._roadmap_path` 一致（先 `.rddf/roadmap.md`，回落根 `roadmap.md`）
   - 合法 project_id：`_lib/planner_attach.list_valid_projects(project_root)`
   - **主题等价类**：同一 `phase_id` 的 skeleton Theme ∪ 该 phase fragment 的 `主题` 列表（`phase-4.md:6` 就是两拼写绑在一个 phase 上）—— `coverage_gap` 与 `roadmap_staleness` **共用**该等价类，不得一个用一个不用（A13）
   - ADR：`scan_adr_catalog(project_root, adr_dir=<handoff.adr_dir>, adr_pattern=_resolve_adr_pattern_for_caller(project_root))`
2. **三个检测器**：

   | kind | 判据 | severity | suggested_action |
   |---|---|---|---|
   | `roadmap_staleness` | `active_projects` 的 `project_id` ∉ `list_valid_projects()` ⇒ 一主题一条（message 聚合该主题下 proposal 名） | warning | 「attach 到现存主题，或把该主题补回 Phase Skeleton / phase fragment」 |
   | `coverage_gap` | 某 active 主题的**等价类**内 `active_projects` 为 0 ⇒ 一主题一条 | **info** | 「attach 一份提案到此主题；若已不做，在 roadmap 上人工标注（Status 词表待定义 —— backlog：roadmap-theme-status-vocabulary）」 |
   | `adr_drift`（仅 handoff ⊄ disk） | 记录集（`completed ∪ pending`，**排除 `ADR-0000`**）中有 id 在磁盘不存在 ⇒ 单条聚合，message 列缺的 id（最多 10 个） | **critical** | 「handoff 引用了不存在的 ADR，重跑 arch-done 或修 handoff」 |
   | `adr_drift`（handoff ⊂ disk，**同 kind 另一方向**） | 磁盘非模板 id ⊄ 记录集 ⇒ 单条聚合，message 只报**布尔 + handoff `arch_complete_at`**（不报差额数字） | **warning** | 「该做 arch 了：重跑 arch-done 刷新 handoff」 |

3. **id 归一与排除**：比较用**数值**（`int(digits)`，兼容 3 位 / 4 位）；`ADR-0000`（模板）两边都排除。
4. **空集哨兵**：`_parse_main_doc_phase_skeleton` 返回空 ⇒ `roadmap_staleness` / `coverage_gap` **均不产出**；`.arch-handoff.json` 不存在或无 `completed_adr_ids` ⇒ `adr_drift` **不产出**。
5. `summary` 结构不变（severity 由既有 `compute_summary()` 归类）。

## 否决的备选（Rejected alternatives）

- **R1：把 3 个空 kind 从 `VALID_KINDS` 删掉**。否决：ADR-0042 Context 明写两方向是通道存在的理由；删词表 = 把「已记载但未实现」改成「决策作废」，属 ADR 决策域。
- **R2：`adr_drift` per-ADR 逐条对比状态**。否决：`adr_catalog._parse_frontmatter` 只认 YAML `---`，本仓 68 份 ADR 全用 `> **状态**: 已采纳` 引用块 ⇒ 实测 `status dist = {'未知': 68}` ⇒ 恒静默。属**另案（backlog：adr-catalog-adr-status-parse）**。
- **R3：「主题干完未关」判据**。否决：需 change→theme 映射（当前不存在，plan↔change 命名契约在漂，已登记 backlog）。改用「引用悬空」+ 等价类。
- **R4：`coverage_gap` 用「skeleton ∧ fragment ∧ active」三集合交集**。否决：交集仍靠字符串相等，只是少报；等价类（同 phase 的 `主题` 列表）是唯一有现成数据支撑的归一化。

## 验收标准

- [ ] **AC-1（三种 kind 真的产出）** fixture（roadmap 2 个 active Theme + 1 个悬空 project + handoff 与磁盘 ADR 不一致）跑 `compute_planner_feedback` ⇒ kind 集合**恰为** `{unmapped_proposal, roadmap_staleness, coverage_gap, adr_drift}`（集合断言）。**先红后绿**：改动前必红。
- [ ] **AC-2（id 归一 + 模板排除）** ① 4 位仓：handoff `completed_adr_ids: ["0001"]`、磁盘有 `ADR-0001-*.md` ⇒ **不产生** critical 方向；② 3 位仓（`project.yaml` `adr.pattern: ^ADR-(\d{3})-.*\.md$`，handoff `["001"]`）⇒ 同样不产生；③ 磁盘只有 `ADR-0000-template.md`、handoff 无 0000 ⇒ **不产生**任何 `adr_drift`（模板不计）；④ 各插一个磁盘不存在的 id ⇒ 各产生 1 条 **critical**。
- [ ] **AC-3（方向二分 + pending 子集）** ① handoff `pending_adr_ids` 的 id 在磁盘存在（如 0030/0031）⇒ **不**计入 critical；② 磁盘比记录集多 3 份 ⇒ 1 条 **warning**（不得是 critical），message 不含差额数字、含 `arch_complete_at`；③ handoff 有磁盘没有 1 份 ⇒ 1 条 **critical**；④ 两者同时 ⇒ **2 条**且 severity 不同。
- [ ] **AC-4（哨兵）** ① roadmap 缺失 / 无 `## Phase Skeleton` 段 / 表为空 ⇒ 两类 roadmap kind **均 0 条**；② `.arch-handoff.json` 不存在 ⇒ `adr_drift` **0 条**。
- [ ] **AC-5（别名等价类，A13 的判别力）** fixture：skeleton 有 `提案生成阶段 — 自动跨仓分析 (A1/A2/A3)`，把一条提案 attach 到 fragment 别名 `提案生成阶段 — 自动跨仓分析` ⇒ 该 skeleton 主题**不得**报 `coverage_gap`；把该提案拿掉 ⇒ **报 1 条**。（改动前：精确比 ⇒ 有提案也报空转。）
- [ ] **AC-6（本仓性质断言，不含快照数字）** 在本仓 `--recompute` 后：① 每个 `roadmap_staleness` 条目的 `project_id` 均 ∉ `list_valid_projects()`；② 任何条目**不得**含 `多方对称与回归`（合法别名）；③ `coverage_gap` 全部 `severity == info`，且每条报告的主题其等价类内确实 0 提案；④ `adr_drift` 若有，其 warning 方向 message 含 `arch_complete_at`、不含差额数字。
- [ ] **AC-7（computed_from / stale，范围受限）** 本轮新增的 3 个 kind 条目 `computed_from` 含 `state_revision` / `arch_handoff_revision`；同仓连续 compute 两次（中间无 state/handoff 变化）⇒ **这些条目** `stale == false`（不校验 221 条 legacy）。
- [ ] **AC-8（幂等与 id 稳定）** 连续两次 compute ⇒ ① 条目数与 kind 集合不变；② 新增 kind 条目的 `feedback_id` **相同**（id 分配依赖 improvements 扫描顺序 `:515`，新 detector 不得扰动它）。
- [ ] **AC-9（既有检测不回归）** `unmapped_proposal` 条目数与改动前**完全相同**；severity 规则不变。

## Capabilities

- `rddf arch status` 的计数首次能表达「arch 自身记录陈旧」；`rddf planner feedback --kind {coverage_gap,roadmap_staleness,adr_drift}` 从「合法但永空」变可查询。
- ⚠ **`coverage_gap` 长期输出是台账、不是待办**：本仓那 4 条会一直存在（确实是待排期 backlog），定为 info 就是为了不污染 warning 面。
- **不改**：`VALID_KINDS`（三个 kind 早已在词表内）、`FeedbackEntry` 字段集、`summary` 结构、`unmapped_proposal` 检测；`roadmap.md` / `.arch-handoff.json` **只读**。

## Impact

- **正面**：4 个 kind 全部有实现；handoff 落后能被看见（但只有 arch-done 能修）。
- **负面 / 风险**：
  - `adr_drift`（warning 方向）在 handoff 不刷新时**长期挂 1 条**，且其 `arch_handoff_revision` 不变 ⇒ **永不 stale**（`planner_feedback.py:579-587`）⇒ 唯一出口是重跑 arch-done。`suggested_action` 必须写明。
  - `coverage_gap` 4 条 info 长期存在（台账性质，见 Capabilities）。
- **顺序**：在 `add-planner-feedback-schema-and-doctor`（观察面 + 保留规则）与 `add-planner-feedback-lifecycle-drive`（可见性）**之后**；否则新增 6 条直接堆进没有任何清理路径的池子。
- **边界**：不修 ADR 状态解析（R2 backlog）；不定义 roadmap Status 词表（O1-7 backlog）；不做 gate（backlog：planner-feedback-gating-policy）。
