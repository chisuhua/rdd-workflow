---
优先级: P3
来源: 2026-11-30 主题文档同步 `docs/architecture/workflow-phases.md` 时由 oracle 审稿发现 —— 仓内还有 **8 处**「把 schema 文件的散文版本名当成载荷字段值」的同类漂移
阶段: phase-3
分类: quality-gate
类型: fix
状态: 待审查
主题: 主题文档把 schema 文件的散文版本名（v1.1 / v1.2）当成载荷里的字段值写进「schema v1.1」⇒ 读者无法判断状态文件的格式标识是什么
---

**优先级**: P3 | **来源**: oracle 审稿发现（2026-11-30） | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: 主题文档把 schema 文件的散文版本名当成载荷字段值（`schema v1.1`）

## 架构依据

两个状态文件的**载荷字段值**与 schema 文件里的**散文版本名**是两套东西，文档把它们混写成
`schema v1.1` / `v1.1` ⇒ 读者无法判断「格式标识是什么」：

| 文件 | 载荷里的字段值（真源） | schema 文件的散文版本名 | 模块 docstring 的内部口径 |
|---|---|---|---|
| `.rddf/state/.planner-state.json` | **没有 `schema` 键**，只有 `version: 1`（`additionalProperties: false` ⇒ 写了会被 `jsonschema.validate` 拒绝） | `planner_state_schema.json` 的 description 里称 v1.1 | v1.1 |
| `.rddf/state/.planner-handoff.json` | `schema: "planner-handoff-v1"` + `version: 1`（schema `const` 一致） | `planner_handoff_schema.json` 的 description 里称 v1.1 / v1.2 | v1.2（per add-objective-aware-planner, 2026-09-22：加了 `active_objectives`） |

**根因**：写文档时把「schema 文件里的描述性版本名」抄成了「载荷里的 `schema` 字段值」。

**已修 1 处**（2026-11-30，单独走了一轮 oracle 审稿）：
`docs/architecture/workflow-phases.md:145-146` 的 planner 产出清单 ⇒
`no \`schema\` key; \`version: 1\`` 与 `\`planner-handoff-v1\`, \`version: 1\``。
审稿报告：`.rddf/reviews/workflow-phases-schema-version-label-drift.md`。

## 范围

**In Scope**（**一次性统一清理** —— 分两次修会留下两套写法）：

| # | 位置 | 现写法 | 应为 |
|---|---|---|---|
| 1 | `docs/architecture/roadmap-organization.md:64` | `（schema v1.1, 含 recommended_route）` | `（`version: 1`, 含 recommended_route）` |
| 2 | `docs/architecture/v4-pipeline-data-flow.md:239` | planner-state 行 | 同 #1 |
| 3 | `docs/architecture/v4-pipeline-data-flow.md:548` | `planner_state.json (schema v1.1, ...)` | 同 #1 |
| 4 | `docs/architecture/v4-pipeline-data-flow.md:224` | `writes .planner-handoff.json (schema v1.1)` | `(schema planner-handoff-v1, version 1)` |
| 5 | `docs/architecture/v4-pipeline-data-flow.md:242` | 同 #4 | 同 #4 |
| 6 | `docs/architecture/v4-pipeline-data-flow.md:244` | `**Handoff output**（.planner-handoff.json v1.1）` | 同 #4 |
| 7 | `docs/architecture/v4-pipeline-data-flow.md:554` | `planner-handoff.json (schema v1.1, ...)` | 同 #4 |
| 8 | `docs/schemas/README.md:58` | `v4 现写 .planner-handoff.json（schema v1.1）` | 同 #4 |
| 9 | `docs/architecture/workflow-phases.md:128` | `planner-state-schema.json (v1.1) and planner-handoff-schema.json (v1.1)` | 同文档内并列两套口径（散文版本名 vs 载荷字段值）⇒ 读者仍会混淆；改为明确「schema 文件名 / 其描述性版本名」与「载荷字段值」的区分 |

- 配套加一条**机械判据**（防复发）：扫描 `docs/**/*.md`，凡出现 `` `schema v1` `` / `schema v1.x` /
  `（schema v1.x` 这类**把版本名当字段值**的写法 ⇒ 报出（白名单：明确指向 schema **文件**的散文版本名）。

**Out of Scope**：

- 不改 `_lib/planner_handoff.py` / `_lib/planner_state.py` 的**代码**（含模块 docstring 里的
  「v1.2」内部口径 —— 那是代码面的命名问题，另案（backlog：planner-handoff 模块 docstring 的内部版本口径））；
- 不改 `_lib/schemas/*.json` 的 `description` 散文；
- 不改 ADR-0048 对该 handoff 的表述（其 `:125` 用的就是 `planner-handoff-v1`）；
- 不动 `docs/architecture/skills-and-handoff.md`（已在 2026-11-30 同步，措辞已正确）。

## 关键场景

1. 读者查「`.planner-handoff.json` 的 schema 标识是什么」⇒ 在**任一**主题文档里得到的答案
   都一致（`planner-handoff-v1` / `version: 1`），且不与 schema 文件的散文版本名混淆；
2. 新增/改动主题文档时，机械判据能挡下「把版本名当字段值」的写法；
3. 存量 9 处一次清完 ⇒ 不留「两套写法并存」。

## 技术约束

- 判据要能区分「指向 schema **文件**的版本名（允许）」与「声称为载荷 `schema` 字段值（不允许）」；
- 只改**措辞**，不改任何载荷/schema 契约（`const` / `required` / `additionalProperties` 一律不动）；
- 判据必须落在仓内已有的 docs 检查脚本旁边（`tests/scripts/check_md_links.py` 一类），随门跑。

## 验收标准

- [ ] **AC1（红→绿）** 上面 9 处全部改到位（逐处断言原文不存在、目标文案存在）；
- [ ] **AC2（判据）** 机械判据就位：造一处 `schema v1.1` 写法 ⇒ 判据报红；清掉后绿；
- [ ] **AC3（不误伤）** 明确指向 schema **文件**的版本名写法不被误报；
- [ ] **AC4（门）** `./test.sh --gates` 全绿；`openspec validate --all` 0 failed。

## Capabilities

- MUST: 文档里的格式标识与**载荷字段值**一致（真源 = schema `const` 与模块写入的键）。
- MUST NOT: 把 schema 文件的描述性版本名写成载荷字段值。
- MUST NOT: 为让判据变绿而放宽白名单（白名单只允许「明确指向 schema 文件」的写法）。

## Impact

| 面 | 影响 |
|---|---|
| `docs/architecture/roadmap-organization.md` | 1 处 |
| `docs/architecture/v4-pipeline-data-flow.md` | 5 处 |
| `docs/architecture/workflow-phases.md` | 1 处（`:128`） |
| `docs/schemas/README.md` | 1 处 |
| `tests/scripts/check_md_links.py`（或同族脚本） | 新增一条机械判据 |
| `_lib/planner_handoff.py` / `_lib/planner_state.py` / `_lib/schemas/*.json` | **不改** |
