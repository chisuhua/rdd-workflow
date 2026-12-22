---
优先级: P2
priority: P2
来源: "2026-12-22 rdd-workflow handoff governance_tasks #5（architect 复核）"
阶段: phase-2
分类: quality-gate
类型: bugfix
状态: 待审查
生成时间: 2026-12-22
主题: 阶段步骤化执行
依赖: ADR-0068, ADR-0034
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# ac-verdict-cache-schema-v3-drift

**主题**: 阶段步骤化执行

## Why

`_lib/schemas/ac_verdict_cache_schema.json` 与真实写入长期漂移（architect 2026-12-22 复核）：

| 项 | schema 声明 | 真实 cache（`_lib/verifier/cache.py` + 真实样本） |
|---|---|---|
| 顶层 metadata | `"version": {"const": "v1"}` | 写入 `schema_version: 3`, `version: 3`（align-gate-at-archive 前为 2） |
| 属性 `properties.version` | `{"const": 1}` | 写入 `3`（前 `2`） |
| `verdict[].status` | `enum: ["pass", "fail"]` | 实际还允许 `"partial"`（`protocol.py::VERDICT_ITEM_SCHEMA`） |
| `verdict[].evidence` | `items: {"type": "string"}` | 实际是对象数组 `{tool, query, result_summary}` |
| 新字段 | 无 | `verification_state` / `failed_acs` / `implementation_ref` / `source` / 可选 `ac_fingerprint` / `ac_source` / `ac_source_reason` |
| 文档 | `docs/schemas/README.md` 称「v1 → v2」 | 实际已是 v3（D7 升版） |

**实测**：用 `jsonschema` 验证真实 cache 样本 ⇒ `ValidationError`（version const / status enum / evidence 类型多处不符）。
**消费面**：全仓仅 schema 自身单测引用它，**无生产校验**（`read_verdict_cache` 只查 `schema_version in {2,3}`）。

⇒ 风险是**账本失真**：文档/schema 说 v1/v2，真实写 v3；下一位按 schema 改 cache 会写出 schema 拒绝的产物，
或按「已 v1→v2」的 README 误判当前版本。

## What Changes

**In Scope**:

- 同步 `ac_verdict_cache_schema.json` 到 v3 + 写者-契约联动测试；更新 `docs/schemas/README.md` 版本口径。
- Out Scope: 不改 `_lib/verifier/cache.py` 的读写语义（v2 仍可读、v1/未知 fail-closed 不变）；
  不新增生产侧 schema 校验（若将来需要，单独评估）。

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **(A) 同步 schema 到 v3 + 写者-契约联动测试** | 更新 `ac_verdict_cache_schema.json`：`properties.version`/`schema_version` const 3，补全真实字段与 `status` enum（含 `partial`）、evidence 对象 schema；新增单测「`verdict_cache()` 的产物通过该 schema」 | **推荐**：真源与产物重新一致；把「写者变了 schema 没变」变成机械可查 |
| (B) 降级为纯文档/弃用 schema | schema 头部标 deprecated+drift 警告，README 改口径（不用于生产校验），删/跳过其单测 | 成本最低，但以后仍可能误导；除非确认永不做 schema 校验 |
| (C) 删除 schema + README 行 | 既然无生产消费者，移除文件与文档条目 | 可接受但不必要（保留供工具消费更好） |

**推荐 (A)**（若评审认为 schema 无下游价值，可退 (B)）。

### 具体动作

1. 更新 `_lib/schemas/ac_verdict_cache_schema.json` 到 v3：同步 `schema_version`/`version` const、
   `verdict[]`（`status` 含 `partial`、`evidence` 对象结构、`reasoning`、`confidence`、`ac_id`）、
   顶层可选字段（`ac_fingerprint` / `ac_source` / `ac_source_reason` / `verification_state` 等）；
   保持 backward 可读口径（v2 cache 仍能被 reader 接受）。
2. `docs/schemas/README.md`：`ac_verdict_cache_schema.json` 行 Version 改为 **v3**，更新「v1→v2」注为
   「v1→v2→v3（v3 = `ac_source`/`ac_source_reason` + schema_version 3）」。
3. 新增单测：`verdict_cache()` 产物（含显式 0-AC 豁免与可选 `ac_fingerprint`）经
   `jsonschema.Draft7Validator` 验证通过；同时一条 v2 样例能通过 reader（迁移口径）。

## Acceptance

- [ ] `_lib/schemas/ac_verdict_cache_schema.json` 的版本字段与 `cache.py::_SCHEMA_VERSION` 一致（v3）
- [ ] schema 的 `verdict[]` 定义覆盖真实写入字段（`status` 含 `partial`、`evidence` 对象数组、
      `reasoning` 非空），**不再**把合法产物判 `ValidationError`
- [ ] 新契约测试：`verdict_cache()` 写出的 v3 cache（含/不含可选字段）通过 schema 校验
- [ ] 旧 v2 cache 仍通过 `read_verdict_cache`（迁移口径不变）
- [ ] `docs/schemas/README.md` 的版本行与真实版本一致（v3），旧「v1→v2」措辞已更新
- [ ] 全仓无其他生产消费者需要同步（若出现，列出并覆盖）
- [ ] 若评审否决 (A)：选 (B)/(C) 时，schema/README 必须明确标「非生产校验 / deprecated」；
      不得保留「看起来可校验但必失败」的中间态

## Capabilities

- **MUST**：schema 是**真实写入字段**的精确契约（或显式标明不用于生产校验）。
- **MUST**：版本演进（`schema_version`）与文档、schema 三处同源。
- **MUST NOT**：不得让 schema 继续声称 v1/v2 而写入端为 v3。

## Impact

- 触及：`_lib/schemas/ac_verdict_cache_schema.json`、`docs/schemas/README.md`、新单测；
  不改 `_lib/verifier/cache.py` 的读写语义（顶部 docstring 已写 v3 迁移策略）。
- 风险：低（当前无生产消费者）；若将来有下游工具消费该 schema，同步到 v3 是前置。
- 回滚：单文件 schema/README revert。
