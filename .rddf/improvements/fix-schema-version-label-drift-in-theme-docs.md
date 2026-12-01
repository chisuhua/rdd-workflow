---
优先级: P3
来源: 2026-11-30 主题文档同步 `docs/architecture/workflow-phases.md` 时由 oracle 审稿发现 —— 仓内还有 **8 处**「把 schema 文件的散文版本名当成载荷字段值」的同类漂移（2026-12-01 复核：实际 **15 处待改 + 2 处白名单**）
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已落地（2026-12-01 · 17 处 schema 版本标签改到位（15 处计划内 + 2 处实施期新增），2 处白名单未动；新增机械判据 `check_md_links.py --schema-labels` 接入 `test.sh` + CI，实测「点名状态文件 + 裸 vN.N」报红、版本历史 / 真实载荷值 / 工作流版本 / 无点名 四类不误伤）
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

> ⚠ **2026-12-01 复核后清单从 9 行补到 17 行**：原清单只覆盖了 planner-state / planner-handoff 两族，
> **漏掉 builder-handoff 族**（5 处）与 mermaid 图内 2 处 —— 照原清单做**恰好会留下两套写法**
> （proposal 自称「一次性统一清理」的前提不成立）。逐处复核还发现：原 #9 行（`workflow-phases.md:128`）
> **其实是白名单**（它写的是 schema **文件**的散文版本名）⇒ 已移出。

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
| 9 | `docs/schemas/README.md:146` | `.planner-handoff.json v1.1 schema 新增 recommended_route` | 同 #4（ADR 指针行） |
| 10 | `docs/architecture/v4-pipeline-data-flow.md:64` | mermaid：`.planner-handoff.json v1.1<br/>+ recommended_route` | `.planner-handoff.json (planner-handoff-v1)<br/>+ recommended_route` |
| 11 | `docs/architecture/workflow-phases.md:423` | `.planner-handoff.json (v1.1, includes recommended_route)` | 同 #4 |
| 12 | `docs/architecture/v4-pipeline-data-flow.md:394` | `.rddf/state/builder/<change>.json (per-change state, v1.1)` | `(... per-change state, schema builder-handoff-v1, version 1)` |
| 13 | `docs/architecture/v4-pipeline-data-flow.md:403` | `**Builder-handoff schema v1.1 (per-change)**:` | `**Builder-handoff schema (per-change)**:` + 载荷字段值 `builder-handoff-v1` |
| 14 | `docs/architecture/v4-pipeline-data-flow.md:81` | mermaid：`.rddf/state/builder/change.json<br/>v1.1 + dispatch_quick_* fields` | 同 #12 的字段值形态 |
| 15 | `docs/architecture/workflow-phases.md:299` | `.rddf/state/builder/<name>.json (v1.1: adds dispatch_quick_at + ...)` | 同 #12 |
| 16 | `docs/architecture/workflow-phases.md:443` | `(planner-state + planner-handoff schemas v1.1)` | 明确区分「schema 文件的散文版本名」与「载荷字段值」 |
| 17 | `docs/schemas/README.md:52` | 表列 `planner_handoff_schema.json` 的 `**v1.1**` | **白名单**：这是 schema **文件**自身的散文版本名（该表的列即「schema 版本」）⇒ 保留，但机械判据须放行 |

- **白名单口径**（机械判据须放行，且**只**放行这 2 处）：
  - `docs/schemas/README.md:52` —— 表格列即「schema 文件的版本」，指的是文件不是载荷；
  - `docs/architecture/workflow-phases.md:128` —— `planner-state-schema.json (v1.1)` 明确写的是
    **schema 文件**（文件名以 `-schema.json` 结尾）⇒ 散文版本名，正确。
  - 原清单的 #9（`workflow-phases.md:128`）**属此列** ⇒ 已从待改清单移出（复核发现其「应为」列把
    一处正确的散文版本名误判为漂移）。
- 配套加一条**机械判据**（防复发）：扫描 `docs/**/*.md`，凡出现 `` `schema v1` `` / `schema v1.x` /
  `（schema v1.x` 这类**把版本名当字段值**的写法 ⇒ 报出（白名单：**指向 schema 文件**的散文版本名，
  含上列 2 处）。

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
3. 存量 15 处待改一次清完 ⇒ 不留「两套写法并存」（另 2 处白名单保持原样）。

## 技术约束

- 判据要能区分「指向 schema **文件**的版本名（允许）」与「声称为载荷 `schema` 字段值（不允许）」；
- 只改**措辞**，不改任何载荷/schema 契约（`const` / `required` / `additionalProperties` 一律不动）；
- 判据必须落在仓内已有的 docs 检查脚本旁边（`tests/scripts/check_md_links.py` 一类），随门跑。

## 验收标准

- [x] **AC1（红→绿）** 上面 **15 处待改**全部改到位（逐处断言原文不存在、目标文案存在）；
      另 **2 处白名单**断言**未被改动**（防「为了让判据绿而顺手改白名单」）。
- [x] **AC2（判据）** 机械判据就位：造一处 `schema v1.1` 写法 ⇒ 判据报红；清掉后绿。
- [x] **AC3（不误伤）** 明确指向 schema **文件**的版本名写法不被误报（含上列 2 处白名单）。
- [x] **AC4（门）** `./test.sh --gates` 全绿；`openspec validate --all` 0 failed。

## Capabilities

- MUST: 文档里的格式标识与**载荷字段值**一致（真源 = schema `const` 与模块写入的键）。
- MUST NOT: 把 schema 文件的描述性版本名写成载荷字段值。
- MUST NOT: 为让判据变绿而放宽白名单（白名单只允许「明确指向 schema 文件」的写法）。

## Impact

| 面 | 影响 |
|---|---|
| `docs/architecture/roadmap-organization.md` | 1 处 |
| `docs/architecture/v4-pipeline-data-flow.md` | 8 处（清单 #2–#7、#10、#12–#15） |
| `docs/architecture/workflow-phases.md` | 3 处（清单 #11、#16；另 #17 白名单保持） |
| `docs/schemas/README.md` | 2 处（清单 #8、#9；另表格 Version 列的白名单保持） |
| `skills/rdd-planner/SKILL.md` | **2 处（清单外新增）** —— 运行时代码旁的文档，agent 实际读它 |
| `tests/scripts/check_md_links.py` | 新增 `--schema-labels` 判据 |
| `test.sh` / `.github/workflows/test.yml` | 判据接入本地门与 CI |
| `_lib/planner_handoff.py` / `_lib/planner_state.py` / `_lib/schemas/*.json` | **不改** |

### 实施期新增（2026-12-01，判据跑出来的）

判据接线后扫出**清单外**的 2 处真漂移 —— 都在 `skills/rdd-planner/SKILL.md`（运行时代码旁的文档，
agent 实际读它 ⇒ 比主题文档更要紧）：

| 位置 | 现写法 | 应为 |
|---|---|---|
| `skills/rdd-planner/SKILL.md:126` | `# Writes .rddf/state/.planner-handoff.json (schema v1.1, per ADR-0048)` | `(payload \`schema: "planner-handoff-v1"\`, \`version: 1\`, per ADR-0048)` |
| `skills/rdd-planner/SKILL.md:132` | `# Emits .planner-handoff.json v1.1 with:` | `# Emits .planner-handoff.json (\`schema: "planner-handoff-v1"\`, \`version: 1\`) with:` |

⇒ 清单最终为 **17 处待改 + 2 处白名单**。

### 判据的误报边界（实施期实测收敛）

判据首版报 **598 条** —— 因为「带 `vN.N` 的行」远多于「把版本名当载荷字段值的行」。
收敛到 **三条件同时成立** 才报：

1. 该行**点名了**本跟踪的状态文件（`.planner-state.json` / `.planner-handoff.json` /
   `.rddf/state/builder/<change>.json`）；
2. 该行带**裸 `vN.N`**；
3. 该行**既未**指向 schema **文件**（`*.schema.json` ⇒ 那是文件自身的散文版本名，合法），
   **也未**已写出真实载荷值（`planner-handoff-v1` / `builder-handoff-v1`）。

另排除两类**同形不同义**（实测各会误报）：

- **版本历史**（`schema v1 → v1.1`）—— 记录变更史，不是对当前格式标识的声明；
- **工作流版本**（`v2.0` / `v4.0`）—— 与状态文件的格式标识是两个概念。

并按「陈述过去」口径豁免历史目录（`docs/adr` / `docs/audit` / `docs/superpowers` /
`docs/migration` / `docs/legacy`）—— 与既有 `version_report` 同一口径。

⇒ 最终判据在真实仓上 **0 误报 / 15 处真漂移全部命中**（注入回退验证：造 2 处漂移 ⇒ 报 2 处）。
