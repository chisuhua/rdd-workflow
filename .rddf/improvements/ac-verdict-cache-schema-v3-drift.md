---
优先级: P2
priority: P2
来源: "2026-12-22 rdd-workflow handoff governance_tasks #5（architect 复核）"
阶段: phase-2
分类: quality-gate
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-22 归档） · 原记录：已批准（2026-12-22 · planner 审查通过 + 修订（metis 1 轮全采纳：顶层 version 恒 v1 / properties.version+schema_version→3 / schema 只描述 v3 写格式 / 既有 schema 单测改写入 scope / verification_state 按代码实际值 / 登记行 + 快照刷新）· metis 真审查 1 轮）"
生成时间: 2026-12-22
主题: 阶段步骤化执行
依赖: ADR-0068, ADR-0034
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# ac-verdict-cache-schema-v3-drift

**主题**: 阶段步骤化执行

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 3 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **顶层 `version.const` 恒 `v1`（不是漂移项）**：它是 schema 元数据基线（ADR-0064 增补 B / `docs/schemas/README.md:7,124` / `tests/unit/test_schema_version_field.py` / `tests/unit/test_ac_verdict_cache_schema.py:23` 期望）；真实漂移在载荷面 `properties.version.const`（现 1，实写 3）与缺 `properties.schema_version` | **采纳**：Why 表改写；AC-1 拆成顶层 v1 + 载荷 3 两条 |
| M-2 **schema 语义 = 只描述 v3 写格式**，v2 可读性由 `cache.py:40` 的 `_READABLE_SCHEMA_VERSIONS=(2,3)` 管（与 schema 无关） | **采纳**：不做 v2/v3 `anyOf` 双形；AC-4 改为 reader 测试并注明「不要求 v2 过 v3 schema」 |
| M-3 `verification_state` 枚举漂移未裁决：代码写 `"passed"/"failed"/"error"` + `None`（`cache.py:167` 默认 null；`rdd_verify_cmd.py:332,337,342,346,350`），`SKILL.md:278,336` 写 `"errored"` | **采纳**：schema 按代码实际值（含 null）；`SKILL.md` 漂移另案（`另案（backlog：verifier-state-errored-naming-drift）`） |
| M-4 漏既有测试改写：`tests/unit/test_ac_verdict_cache_schema.py:23-55`（`version:1` / 字符串 `evidence`）必破；`openspec/specs/remove-ac-verifier-completely/spec.md:74` 要求该文件必须存在 | **采纳**：改写入 In Scope + AC（改断言不删，docstring 口径同步） |
| M-5 漏 null / 可选字段 / `partial` / 两种 `ran_by` / 0-AC 豁免等边界 | **采纳**：契约测试矩阵进 AC |
| M-6 `Draft7Validator` 默认不查 `format`（`ran_at`）；`codebase_commit="unknown"` 恰过 `minLength:7` 是巧合 | **采纳**：已知限制登记 |
| M-7 与 `protocol.VERDICT_ITEM_SCHEMA` 两套判定并存风险 | **采纳**：AC 增枚举/pattern 联动断言 |
| M-8 登记缺口：本文件 `状态: 待审查` 但 `improvement-suggestions.md` 无行 | **采纳**：已补登记行（本次批准时随行移出） |
| M-9 方案 (B)/(C) 成本低估：`(B)` 撞 spec:74 与 README:98；`(C)` 需同步 spec:74 守卫/README/ADR 引用 | **采纳**：方案表补事实 |
| M-10 README 其他既有偏差（`state_vector` 行，ADR-0064:236 已列）/ 全仓消费者清点 | **采纳**：Out of Scope 写明不顺手修；AC-6 给 grep 白名单 |

## Why

`_lib/schemas/ac_verdict_cache_schema.json` 与真实写入长期漂移（architect 2026-12-22 复核）：

| 项 | schema 声明 | 真实 cache（`_lib/verifier/cache.py` + 真实样本） |
|---|---|---|
| 载荷版本 `properties.version` | `{"const": 1}` | 写入 `3`（前 `2`） |
| 载荷 `schema_version` | **缺失** | 写入 `3`（`_SCHEMA_VERSION`） |
| `verdict[].status` | `enum: ["pass", "fail"]` | 实际还允许 `"partial"`（`protocol.py::VERDICT_ITEM_SCHEMA`） |
| `verdict[].evidence` | `items: {"type": "string"}` | 实际是对象数组 `{tool, query, result_summary}` |
| `verdict[].reasoning` | 无 `minLength` | `VERDICT_ITEM_SCHEMA` 要求 `minLength: 1` |
| 新字段 | 无 | `verification_state` / `failed_acs` / `implementation_ref` / `source` / 可选 `ac_fingerprint` / `ac_source` / `ac_source_reason` |
| 文档 | `docs/schemas/README.md:98,104` 称「v1 → v2」 | 实际已是 v3（D7 升版） |

**顶层 `version.const: "v1"` 不是漂移**：它是 schema 文件元数据基线，按 ADR-0064 增补 B（`docs/adr/ADR-0064-session-layering-contract.md:217-241`）与 `docs/schemas/README.md:7,124` 约定**恒 `v1`**，`tests/unit/test_schema_version_field.py:21-32` 依赖它、`tests/unit/test_ac_verdict_cache_schema.py:23` 也断言 `"v1"` ⇒ 不得按「一并升级」的直觉改成 `v3`。

**实测**：用 `jsonschema` 验证真实 v3 cache 样本 ⇒ `ValidationError`（`properties.version` const 1 / `status` enum / `evidence` 类型多处不符）。
**消费面**：无生产校验（`read_verdict_cache` 只查 `schema_version in {2,3}`，`cache.py:199-202`）。

⇒ 风险是**账本失真**：文档/schema 说 v1/v2，真实写 v3；下一位按 schema 改 cache 会写出 schema 拒绝的产物，
或按「已 v1→v2」的 README 误判当前版本。

## What Changes

**In Scope**:

- 同步 `_lib/schemas/ac_verdict_cache_schema.json` 到 v3 写格式 + 写者-契约联动测试；
  顶层 `version.const` **保持 `"v1"`**，载荷面 `properties.version.const → 3`、新增
  `properties.schema_version.const: 3`（考虑入 `required`）；
  补全 `verdict[]`（`status` enum 含 `partial`、`evidence` 对象数组 `{tool, query, result_summary}`、
  `reasoning` `minLength:1`、`ac_id` pattern `^AC-\d+$`）；补顶层字段（`verification_state`
  按代码实际值 `passed/failed/error` 且允许 null、`failed_acs`、`implementation_ref` 允许 null、
  `source`、`ac_fingerprint` / `ac_source` / `ac_source_reason` 可选不 required）；
- 改写既有 `tests/unit/test_ac_verdict_cache_schema.py`（`version: 1 → 3`、`evidence` 字符串 → 对象；
  **保留文件**，`spec:74` 要求其存在；docstring 的 DEPRECATED 与断言口径对齐）；
- 新增契约测试：`verdict_cache()` 产物过 schema（含可选字段组合）；与 `protocol.VERDICT_ITEM_SCHEMA`
  的 enum/pattern 关键约束联动断言；
- 更新 `docs/schemas/README.md:98,104` 版本口径为 v3 并更新演进注（v1→v2→v3）；
- 补 `.rddf/improvement-suggestions.md` 登记行（本稿；批准时随行移出）。

**Out Scope**: 不改 `_lib/verifier/cache.py` 的读写语义（v2 仍可读、v1/未知 fail-closed 不变）；
不做 v2/v3 双形 `anyOf` schema（schema 只描述 v3 写格式）；不接生产侧 schema 校验；
不修 `SKILL.md:278,336` 的 `errored` 漂移 → `另案（backlog：verifier-state-errored-naming-drift）`；
不顺手修 `docs/schemas/README.md` 的其他既有偏差（`state_vector` 行等，ADR-0064:236 已列）。

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **(A) 同步 schema 到 v3 + 写者-契约联动测试** | 更新 `ac_verdict_cache_schema.json`：顶层 `version.const` 保持 `"v1"`；`properties.version` / `properties.schema_version` const 3；补全真实字段与 `status` enum（含 `partial`）、evidence 对象 schema；改写既有单测 + 新增单测「`verdict_cache()` 的产物通过该 schema」 | **推荐**：真源与产物重新一致；把「写者变了 schema 没变」变成机械可查 |
| (B) 降级为纯文档/弃用 schema | schema 头部标 deprecated+drift 警告，README 改口径（不用于生产校验），删/跳过其单测 | 拒绝：标 deprecated 但仍撞 `spec:74`（要求测试文件存在）与 `README:98` 索引，且留「看起来可校验但必失败」中间态（本稿 AC 也禁该态） |
| (C) 删除 schema + README 行 | 既然无生产消费者，移除文件与文档条目 | 拒绝：需同步 `spec:74` 守卫 / README / ADR 引用，成本不低，且断掉未来工具消费可能 |

**推荐 (A)**。

### 具体动作

1. 更新 `_lib/schemas/ac_verdict_cache_schema.json` 到 v3 写格式：
   - 顶层 `version.const` **保持 `"v1"`**（不动）；顶层其余说明按需补（`$schema` 之后顺序保持，`test_schema_version_field.py:46-56` 有断言）；
   - `properties.version` → `{"const": 3}`；新增 `properties.schema_version` → `{"const": 3}`（并加入 `required` 考虑）；
   - `verdict.items.properties.status` enum → `["pass", "fail", "partial"]`；
     `evidence` → `{"type": "array", "minItems": 1, "items": {"type": "object", "required": ["tool", "query", "result_summary"], ...}}`；
     `reasoning` → `{"type": "string", "minLength": 1}`；`ac_id` pattern `^AC-[0-9]+$`；
   - 顶层补 `verification_state`（`enum: ["passed","failed","error", null]` 或 `type: ["string","null"]` + enum）、
     `failed_acs`（string 数组）、`implementation_ref`（允许 null）、`source`、
     `ac_fingerprint` / `ac_source` / `ac_source_reason`（可选、不 required）；
   - 保持 backward 可读口径（v2 cache 仍能被 `read_verdict_cache` 接受 —— 这是 reader 的事，不是 schema 的事）。
2. `docs/schemas/README.md:98,104`：`ac_verdict_cache_schema.json` 行 Version 改为 **v3**，更新「v1→v2」注为
   「v1→v2→v3（v3 = `schema_version` 3 + `ac_source`/`ac_source_reason` + `partial`）」。
3. 改写 `tests/unit/test_ac_verdict_cache_schema.py`（version 1→3、evidence 对象；保持 `SCHEMA["version"]["const"] == "v1"` 断言；文件保留）。
4. 新增契约测试：`verdict_cache()` 产物（默认参数 / 含/不含 `ac_fingerprint` / 含/不含 `ac_source_reason` /
   0-AC 豁免 / 两种 `ran_by`）过 `jsonschema.Draft7Validator`；与 `protocol.VERDICT_ITEM_SCHEMA` 的
   `status` enum / `ac_id` pattern 联动断言；一条 v2 样例仍过 `read_verdict_cache`。

## Acceptance

- [ ] **版本口径两条分列**：顶层 `version.const == "v1"` 保持不变（`tests/unit/test_schema_version_field.py` 绿）；载荷 `properties.version.const == 3` 且 `properties.schema_version.const == 3`（与 `cache.py::_SCHEMA_VERSION` 一致）
- [ ] **schema 描述真实 v3 写格式**：`verdict[]` 覆盖 `status` enum（含 `partial`）、`evidence` 对象数组（`{tool, query, result_summary}`，≥1）、`reasoning` `minLength: 1`、`ac_id` pattern `^AC-\d+$`；顶层覆盖 `verification_state`（按代码实际 `passed/failed/error`，允许 null）、`failed_acs`、`implementation_ref`（允许 null）、`source`、可选 `ac_fingerprint` / `ac_source` / `ac_source_reason`；**不再**把合法 v3 产物判 `ValidationError`
- [ ] **契约测试矩阵**：`verdict_cache()` 写出的 v3 cache（默认参数；含/不含 `ac_fingerprint`；含/不含 `ac_source_reason`；0-AC 豁免 `ac_source="none"`+非空 reason；`ran_by` 两种取值）通过 schema 校验（含 `partial` 样例）；并与 `protocol.VERDICT_ITEM_SCHEMA` 的 `status` enum / `ac_id` pattern 联动断言一致
- [ ] **既有单测改写**：`tests/unit/test_ac_verdict_cache_schema.py` 按新格式改写（`version: 3`、`evidence` 对象），文件保留（`spec remove-ac-verifier-completely:74` 守卫）；docstring 与断言口径一致（改断言不删）
- [ ] **v2 可读性不回归**：v2 样例仍通过 `read_verdict_cache`（reader 测试，如 `tests/unit/test_verifier_cache_v2.py`）；**不要求** v2 doc 过 v3 schema（不做 `anyOf` 双形）
- [ ] **README 版本行同步**：`docs/schemas/README.md:98,104` 版本口径 = v3 并更新演进注（v1→v2→v3）
- [ ] **消费者白名单核销**：`grep -rn ac_verdict_cache_schema` 命中仅白名单（自身单测、`tests/unit/test_schema_version_field.py`、`docs/schemas/README.md`、`docs/adr/ADR-0064:236`、`CHANGELOG.md`、`.rddf/**` 历史记录、本 improvement）
- [ ] **登记行**：`.rddf/improvement-suggestions.md` 含本提案行（批准时随行移出）
- [ ] **已知限制登记**：`ran_at` 的 `format: date-time` 在 `Draft7Validator` 不传 `FormatChecker` 时不校验；`codebase_commit="unknown"` 恰过 `minLength:7` 是巧合（不改）
- [ ] **门**：`python3 -m pytest tests/unit/test_ac_verdict_cache_schema.py tests/unit/test_schema_version_field.py tests/unit/test_verifier_cache_v2.py -q`、`./test.sh --gates` 全绿；改本 improvement 正文须同 commit 刷新语料快照（`python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`，`python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q` 绿）

## Capabilities

- **MUST**：schema 是**真实 v3 写入字段**的精确契约（顶层元数据 `version` 恒 `v1`，载荷版本为 `3`）。
- **MUST**：版本演进（`schema_version`）与文档、schema 三处同源。
- **MUST NOT**：不得让 schema 继续声称 v1/v2 而写入端为 v3。
- **MUST NOT**：不得把 v2/v3 做成 `anyOf` 双形或让 schema 冒充 reader 可读集合。

## Impact

- 触及：`_lib/schemas/ac_verdict_cache_schema.json`、`docs/schemas/README.md`、
  `tests/unit/test_ac_verdict_cache_schema.py`（改写）、新单测；
  不改 `_lib/verifier/cache.py` 的读写语义（顶部 docstring 已写 v3 迁移策略）。
- 风险：低（当前无生产消费者）；若将来有下游工具消费该 schema，同步到 v3 是前置。
- 回滚：单文件 schema/README revert（既有单测随同 revert）。
