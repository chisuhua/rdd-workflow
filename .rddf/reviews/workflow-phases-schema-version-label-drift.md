# 审稿报告 — `docs/architecture/workflow-phases.md` 版本口径修正

- **审查对象**：`docs/architecture/workflow-phases.md`（主题文档 · 当前态快照面）
- **改动**：planner 阶段「Inputs / Outputs」清单里的两行状态文件识别口径（+2 −2）
- **意图**：消除「文档说 A、schema 说 B」—— 原文两行都写 `(schema v1.1, ...)`，而
  `.planner-state.json` **根本没有 `schema` 键**、`.planner-handoff.json` 的载荷字段值是
  `planner-handoff-v1` + `version: 1`（把 schema 文件的**散文版本名**当成了**载荷字段值**）
- **范围边界**：只改该文档这两行；不动其它章节、不动其它文档、**不引入新决策**；
  不动模块 docstring 的「v1.2」内部版本口径（属代码面，另案（backlog：planner-handoff 模块 docstring 的内部版本口径））
- **审查域**：其他审查（非 `~/.config/opencode/**` 路径）
- **审查者**：oracle（主题文档同步 ⇒ 只 oracle，不走 critic）
- **判定**：`判定: APPROVE`（无 BLOCKER；1 条可选加严已采纳）
- **审查指针**：本文件
- **关联**：`.rddf/improvements/fix-schema-version-label-drift-in-theme-docs`（8 处同类漂移的登记项）

## 改动前 → 改动后

```diff
-  - `.rddf/state/.planner-state.json` (schema v1.1, includes `recommended_route`).
-  - `.rddf/state/.planner-handoff.json` (schema v1.1, includes `recommended_route` + `awaiting_builder`).
+  - `.rddf/state/.planner-state.json` (no `schema` key; `version: 1`; includes `recommended_route`).
+  - `.rddf/state/.planner-handoff.json` (`planner-handoff-v1`, `version: 1`; includes `recommended_route` + `awaiting_builder` + `active_objectives`).
```

## oracle 的 finding 与逐条处置

| # | oracle finding（等级） | 处置 |
|---|---|---|
| 1 | **调用方前提错误（高）**：「`workflow-phases.md` 是**唯一**写「schema v1.1」的漂移点」——**不成立**，仓内另有 **8 处**同类漂移（见下表） | **已纠正**：①本报告不再声称唯一；②上一份审稿报告 `.rddf/reviews/skills-and-handoff-awaiting-builder-prune-sync.md` 里同样的措辞已就地更正（避免下一个审查者继承错误前提）；③8 处 + 同文档 `:128` 登记为 `fix-schema-version-label-drift-in-theme-docs` |
| 2 | **事实**：`.planner-state.json` 无 `schema` 键是**结构性**的（schema `additionalProperties: false` 且 properties 无 `schema`）⇒ 写 `schema` 会被 `jsonschema.validate` 拒绝 | **已采纳**（可选加严）：行 145 明写 `no \`schema\` key`，杜绝「schema 键还在、只是值没写」的误读 |
| 3 | **枚举**：括号里不是全部字段，而是「决策相关 / 相对上一版新增」的字段 ⇒ `active_objectives` 属同类补全，不是引入新信息 | **保留**（oracle 判定「不该撤回」）；理由同 oracle：它是 `rdd-planner` 阶段入口读来推荐下一步的字段 |
| 4 | **够用性**：行 145/146 改后，读者已能回答「产出哪些状态文件 + 格式标识是什么」 | 无需再加 |

## oracle 独立核实的事实（全部复核通过）

| 事实 | 证据 |
|---|---|
| `.planner-state.json` 无 `schema` 字段，只有 `version: 1` | `_lib/planner_state.py:35,90-100`；`_lib/schemas/planner_state_schema.json:8,10,53`（`additionalProperties: false`） |
| `.planner-handoff.json` 写 `schema: "planner-handoff-v1"` + `version: 1` | `_lib/planner_handoff.py:63-64`；`planner_handoff_schema.json:11-12`（const） |
| `active_objectives` 是**实际写入**字段（无条件写入，schema 里可选） | `_lib/planner_handoff.py:73`；`planner_handoff_schema.json:25-45` |
| 行内引用的字段全部在写入键内（无多写 / 无漏写） | `_lib/planner_handoff.py:62-74` |

## 遗留（只登记，不在本次处理）

**8 处同类漂移 + 1 处同文档残留**（同一根因：把 schema 文件的散文版本名当成载荷字段值）：

| # | 位置 | 现写法 | 应为 |
|---|---|---|---|
| 1 | `docs/architecture/roadmap-organization.md:64` | `（schema v1.1, 含 recommended_route）` | `（`version: 1`, 含 recommended_route）` |
| 2 | `docs/architecture/v4-pipeline-data-flow.md:239` | planner-state 行 | 同 #1 |
| 3 | `docs/architecture/v4-pipeline-data-flow.md:548` | `planner_state.json (schema v1.1, ...)` | 同 #1 |
| 4 | `docs/architecture/v4-pipeline-data-flow.md:224` | `writes .planner-handoff.json (schema v1.1)` | `(schema planner-handoff-v1, version 1)` |
| 5 | `docs/architecture/v4-pipeline-data-flow.md:242` | 同上 | 同 #4 |
| 6 | `docs/architecture/v4-pipeline-data-flow.md:244` | `**Handoff output**（.planner-handoff.json v1.1）` | 同 #4 |
| 7 | `docs/architecture/v4-pipeline-data-flow.md:554` | `planner-handoff.json (schema v1.1, ...)` | 同 #4 |
| 8 | `docs/schemas/README.md:58` | `v4 现写 .planner-handoff.json（schema v1.1）` | 同 #4 |
| 9 | `docs/architecture/workflow-phases.md:128` | `planner-state-schema.json (v1.1) and planner-handoff-schema.json (v1.1)` | **同文档内**并列出现两套口径（schema 文件的散文版本名 vs 载荷字段值）⇒ 读者仍会混淆 |

⇒ 已登记为 `.rddf/improvements/fix-schema-version-label-drift-in-theme-docs.md`（**一次性统一清理**，
分两次修会留下两套写法）。

**另有一项范围外**：`.planner-handoff.json` 的「归档后剪枝」只在 `skills-and-handoff.md` 描述，
`workflow-phases.md` 本段未提；按边界本次不补 —— 若要补应**整段重写**本小节，而非加半句
（⇒ 与上述登记项一并排队）。
