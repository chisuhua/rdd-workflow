# 会话身份字段正名：`owner_opencode_session_id` → `execution_session_id`

> **适用对象**：在 rdd-workflow-spoke 项目里直接读 `.rddf/state/sessions.json`（或 events.jsonl）的代码。
> **参考 ADR**：[ADR-0064](../adr/ADR-0064-session-layering-contract.md)（Decision 5 正名 + 兼容读；**增补 A** 2026-12-15）/ [ADR-0017](../adr/ADR-0017-rddf-session.md)。
> **与版本号解耦**：本次正名**不 bump** 任何 schema 版本号（`sessions_schema.json` 的能力谱系见其 `properties.version.description`）。

## 改了什么

| 载体 | 旧 | 新 |
|---|---|---|
| `.rddf/state/sessions.json` 记录字段 | `owner_opencode_session_id` | **`execution_session_id`**（语义 = **执行体**的 OpenCode 会话 id，**不是发起者**；发起者是 `front_session_id`） |
| 新增可选字段 | — | `front_session_id` / `owner_source` / `execution_scope` |
| `events.jsonl` 的事件字段 | `owner_opencode_session_id` | **保持不变**（有意不对称，见下） |
| `state_vector_schema.json` 的 `session_management.active_sessions[].owner_opencode_session_id` | `owner_opencode_session_id` | **字段名保持不变**，语义固定为「执行体」（ADR-0064 增补 A） |
| 公开 API 参数名（`rddf_session` / `_commands` / `_binding`） | `owner_opencode_session_id` | **保持不变**（避免破坏调用方） |

## 兼容读契约（spoke 升级要点）

- **写**：只写新字段名 `execution_session_id`。
- **读**：`_lib/session_normalize.py` 的 `normalize_session_record` 在 **jsonschema 校验之前**把旧字段名归一化为 `execution_session_id`（幂等纯函数，**不改写文件**）。
  ⇒ spoke 侧若直读 `sessions.json`：**请走归一化后的键**（或自己同时接受两种键），不要假设盘上文件已被改写。
- **校验顺序**：`additionalProperties: false` + `required` ⇒ **先归一化后校验**；跳过归一化直接校验旧记录会被拒。
- `events.jsonl` 侧**不要**跟着改名：历史事件键已固化（可重建派生流；ADR-0064 Decision 5 的「字段名不对称」段，见 `docs/architecture/multi-session.md`）。

## 自检命令（一行可复制）

```bash
# 你的 spoke 里若直读 sessions.json：把旧键名当作兼容输入（归一化后读），并优先读新键
python3 - <<'PY'
import json, pathlib
p = pathlib.Path(".rddf/state/sessions.json")
d = json.loads(p.read_text())
for s in d.get("sessions", []):
    owner = s.get("execution_session_id", s.get("owner_opencode_session_id"))
    print(s.get("session_id"), "owner(execution)=", owner)
PY
```

## 影响面五类清单（全仓 `owner_opencode_session_id` 命中归类）

统计口径：`git ls-files`（tracked 文件）内逐文件计出现次数；C1–C4 为显式类（**互斥**），其余归 C5；**排除本文件自身、校验它的单测文件、以及本次 change 工件**（`openspec/changes/sync-session-field-rename-propagation/**`）。分类与计数由一个单测机器校验（`tests/unit/test_session_identity_migration_doc.py`）。**2026-12-16 复基**（`cleanup-rddf-session-residue`）：删零调用方 gc 脚本及其 bats、修订 improvement 文案 ⇒ C5 331 → 327，合计 387 → 383。**2026-12-26 复基**（v4-residue R2 测试新增 intent-literal fixture）⇒ C5 327 → 329，合计 383 → 385。**2026-12-27 复基**（新增 4 份会话复盘类 improvement 提案；其中 `fix-rddf-session-phase-lifecycle-consistency` 7 次、`add-workflow-process-lesson-mining` 2 次引用该字段名）⇒ C5 329 → 338，合计 385 → 394。**2026-12-27 复基**（新增 `.rddf/reviews/add-workflow-process-lesson-mining-verify.md` 证据基线，1 次引用该字段名）⇒ C5 338 → 339，合计 394 → 395。**2026-12-27 复基**（`fix-rddf-session-phase-lifecycle-consistency` 实施：`_commands.py` 的终态事件 emit 新增 1 处引用 ⇒ C1 26 → 27；`rddf_session_hooks.sh` 移除 close 的手写 append ⇒ C2 15 → 14；新增夹具/测试/计划引用该字段名 ⇒ C5 339 → 378）⇒ 合计 395 → 434。**2026-12-28 复基**（`fix-rddf-session-phase-lifecycle-consistency` 归档收尾：plan 文件删除 −14；新增 verify 报告 `.rddf/reviews/fix-rddf-session-phase-lifecycle-consistency-verify.md` +2）⇒ C5 378 → 366，合计 434 → 422。**2026-12-28 复基**（`add-workflow-process-lesson-mining` 实施：新增 plan 11 / `mine_workflow_signals.py` 3 / `selftest.sh` 追加 6 / workflow_signals fixtures 8 / 单测 1 / SKILL.md P6 表 1）⇒ C5 366 → 396，合计 422 → 452。**2026-12-28 复基**（`add-workflow-process-lesson-mining` 归档收尾：plan 文件删除 −11；新增验收报告 `.rddf/reviews/add-workflow-process-lesson-mining-acceptance.md` 0）⇒ C5 396 → 385，合计 452 → 441。

| 类 | 含义 | 处置 | 命中数 |
|---|---|---|---:|
| **C1 公开参数名（保留）** | `rddf_session.py` / `_commands.py` / `_binding.py` 的函数签名与内部使用 | 不改 | 27 |
| **C2 events 侧写者（有意不对称）** | `events_log.py` 的事件行字段 + `rddf_session_hooks.sh` 的调用点 | 不改（events 侧保留旧键） | 14 |
| **C3 口径描述 / 兼容读** | `_lib/session_normalize.py`、`_lib/state_reader.py`、`session_show_cmd.py`、`state_schema_check.py`、`skills/_lib/README.md`、`_store.py`、`_types.py`、`docs/architecture/multi-session.md`、`skills/rdd-env-bootstrap/SKILL.md` | 说明/归一化（本次不改代码，只改文档表述） | 14 |
| **C4 待正名的活载体（保留字段名 + 语义正名）** | `_lib/schemas/state_vector_schema.json` | 保留字段名；description 固定「执行体」语义 | 1 |
| **C5 历史文档 / 归档 / 测试 fixture（不改）** | `docs/adr/**`、`docs/superpowers/**`、`openspec/**`、`tests/**`、`.rddf/**`、`CHANGELOG.md` | 不改（历史记录 / fixture 必须用旧键测兼容） | 385 |
| **合计** | | | **395** |

> **已知的「历史文档」例外**：`docs/superpowers/plans/2026-07-14-rddf-session-binding.md` 含旧句
> `bind to a rddf-session via \`owner_opencode_session_id\`` —— 那是 2026-07 的历史计划，按
> ADR-0064 Decision 6 的同类先例**不改写**；活文档（`skills/**`、`docs/architecture/**`）该句 0 命中。
