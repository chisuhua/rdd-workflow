---

优先级: P2
来源: 2026-12-03 change `align-rddf-session-delegate-identity` 归档后的传播面核查
阶段: phase-1
分类: docs-contract
类型: feature

主题: 完整多会话支持
依赖: ADR-0064
roadmap_ref:
  project_id: 完整多会话支持
  phase: phase-1
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-14 · planner 批次审查通过 + 修订（载体清单补 2 处）· metis 已审 · 前置：architect 裁决 AC-2 的字段语义）"

---

**优先级**: P2 | **来源**: 2026-12-03 传播面核查 | **阶段**: phase-1 | **分类**: docs-contract | **类型**: feature

**主题**: 完整多会话支持

**delta**: 无（本稿交付裁决 + 文档 + schema 描述；若裁决结果为「state_vector 字段改名」，改名本身**另起 change 并携带 delta**，见范围边界）

## metis 结论（planner 阶段固定审查者，批量 1 轮 · 覆盖本批 6 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| P2-4 隐藏意图（**关键**） | 真正的目标不是「把文档改个名」，而是「**同名跨 schema 字段的语义一致性**」：`state_vector_schema.json` 与 `sessions.json` 都曾有 `owner_opencode_session_id`；sessions 侧已正名为执行体，若 state_vector 侧语义本就不同（发起者），**改名反而制造第二个歧义字段** | **采纳**：本稿首要交付物=该字段的**语义裁决**（它到底指发起者还是执行体），文档同步只是结果 |
| P2-4 歧义 | 裁决者未定（提案自定 / ADR-0064 补充 / 新 ADR） | **采纳**：明确本稿**无裁决权** —— 语义属 ADR-0064 决策域 ⇒ 实施前需 architect 出补充裁决（ADR-0064 增补段或新 ADR），planner 侧先出「选项+影响+成本」材料 |
| P2-4 歧义 | 引用的「events.jsonl 有意不对称先例」**没给坐标** | **采纳并补坐标**：`docs/architecture/multi-session.md`「字段名不对称（有意保留，ADR-0064 Decision 5）」段（该段本次由 change-1 写入）+ `docs/adr/ADR-0064-session-layering-contract.md` Decision 4/5 |
| P2-4 缺调查 | 改名选项的影响面（读者/存量数据归一化）**零调查** | **采纳**：AC-1 定为「先出读者/写者/存量清单」；本稿已提供初判（实测 grep 见架构依据） |
| P2-4 边界 | 若裁决=改名，需回答是否复用 ADR-0064 的读时归一化模式（ADR 自己警告「兼容读必须在归一化之后校验」）⇒ 工作量翻倍 | **采纳**：写进 Impact 作为改名选项的显式成本，并要求裁决时一并回答 |
| P2-4 slop | 「文档同步」可能膨胀成「第二次字段正名」 | **采纳**：范围边界写死 —— 本稿只交付裁决+文档；改名另起 change |
| P2-4 歧义 | `docs/migration/` 落点与标题未定（ADR 明文「版本号不 bump」⇒ 无版本号的迁移说明放哪？） | **采纳并定案**：新建 `docs/migration/session-identity-field-rename.md`（与版本号解耦、spoke 可直接 grep），并在 `docs/migration/v3-to-v4.md` 加一行指针 |
| P2-4 缺 AC | 裁决的机判形式二选一未写；「零残留」判据须**白名单公开参数名**（ADR 明文保留 `owner_opencode_session_id` 参数名） | **采纳**：AC-4/AC-5 给两种裁决各自的机判形式；AC-6 明确白名单，防误报 |

## planner 复核（2026-12-14 · batch review）

| # | 复核发现 | 处置 |
|---|---|---|
| R1 · 载体清单不全 | 原稿列「三处活载体」，实测 `grep -rn owner_opencode_session_id --include=*.py --include=*.sh _lib skills` 落在 **5 类**载体上：漏了 ① `skills/rddf-session/scripts/rddf_session_hooks.sh` 的 **6 处真实调用点**（events 侧**写者**）② `skills/rdd-doctor/scripts/checks/state_schema_check.py` 的 docstring 口径描述 | **采纳**：架构依据段改为「五处活载体」并补全两类；AC-1 的四类归类表相应扩为五类（events 侧读 + events 侧写 + 口径描述 + 公开参数名 + 待正名的活载体） |
| R2 · 结论未变 | 复核后结论**不变**：state_vector 那个字段在本仓**既无读者也无写者**（仅 schema 声明）⇒ 「改名」的连锁成本仍然全部落在存量数据与 spoke 侧 | AC-1 的读者/写者/存量清单仍按原口径交付 |
| R3 · 坐标核实 | `state_vector_schema.json:120` ✅、`rdd-env-bootstrap/SKILL.md:106` ✅、`rddf_session.py:9` ✅、`grep -rl execution_session_id docs/migration/` 空 ✅ | 坐标无误，AC 的 grep 判据成立 |

## 架构依据

- ADR-0064 Decision 5 只闭环了**数据面**：`sessions.json` 的 `owner_opencode_session_id` → `execution_session_id`，读时归一化、不写回。**语义面**（其余载体仍用旧名指代什么）未闭环。
- 实测残留（**五处活载体**，2026-12-14 planner 复核补全 —— 原稿记 3 处，漏 2 处）：
  1. `_lib/schemas/state_vector_schema.json:120` —— `session_management.sessions[]` 内仍有 `owner_opencode_session_id`，描述写「Links to rddf-session via ADR-0017」⇒ 读者无法判断该值指发起者还是执行体；
  2. `skills/rdd-env-bootstrap/SKILL.md:106` —— 「skill entry SHOULD bind to a rddf-session via `owner_opencode_session_id`」（**活文档**，非历史归档）；
  3. `skills/rddf-session/scripts/rddf_session.py:9` 模块 docstring 同。注意：**公开参数名 `owner_opencode_session_id` 是 ADR-0064 明文保留的**（防破坏调用方）⇒ 这里要改的是「描述」而非「签名」。
  4. **（复核新增）** `skills/rddf-session/scripts/rddf_session_hooks.sh` —— **6 处真实调用点**（`owner_opencode_session_id=opencode_sid` 作为关键字实参传入）⇒ 不是文档提及，是**活的写者**（写 events 侧）；按 ADR-0064「events 侧有意不对称」的先例它**可能不需要改**，但必须由 AC-1 明确归类，不允许漏在清单外；
  5. **（复核新增）** `skills/rdd-doctor/scripts/checks/state_schema_check.py` —— docstring 内仍以 `owner_opencode_session_id` 描述 schema 字段；属「诊断器口径描述」，改不改取决于该 category 的 schema 是否指向 sessions schema。
- `grep -rl execution_session_id docs/migration/` → **空**：schema 随 skill 分发给使用方仓，兼容读已交付（AC-1/2/3 of change-1），但**没有任何一处告诉 spoke 作者字段改名与语义变更**。
- 影响面初判（本仓）：`grep -rn owner_opencode_session_id --include=*.py --include=*.sh _lib skills` 命中落在 5 类载体上 —— ① events 侧（`_lib/cli/session_show_cmd.py`、`skills/rddf-session/scripts/events_log.py`）② **events 侧写者**（`skills/rddf-session/scripts/rddf_session_hooks.sh`，6 处调用点）③ 归一化模块自身（`_lib/session_normalize.py`）④ 口径描述（`_lib/state_reader.py`、`skills/rdd-doctor/scripts/checks/state_schema_check.py` 的 docstring）⑤ **公开参数名**（`skills/rddf-session/scripts/rddf_session.py`，ADR-0064 明文保留）⇒ **没有一处命中是 state_vector 的读者或写者**：该字段在本仓**仅是 schema 声明**。真实暴露面在存量数据与 spoke 侧（需 AC-1 查清）。

## 范围

- **In Scope**
  - 产出「同名跨 schema 字段」的**裁决材料**（语义现状 + 读者/写者/存量清单 + 两个选项的成本），交 architect 定论。
  - 按裁决落地文档面：`rdd-env-bootstrap/SKILL.md`、`rddf_session.py` 模块 docstring、（若裁决为不对称）`state_vector_schema.json` 的 description 补语义说明。
  - 新增 `docs/migration/session-identity-field-rename.md`：字段正名、读时归一化契约、spoke 升级注意事项；在 `docs/migration/v3-to-v4.md` 加指针。
- **Out Scope（边界写死）**
  - **不改** `state_vector_schema.json` 的**字段名**、不迁移 state_vector 存量数据 —— 若裁决为改名，那是**另一个 change**（需自带 spec delta + 归一化 + 兼容门）。
  - 不改任何公开函数/方法的参数名（ADR-0064 明文保留）。
  - 不动 `events.jsonl` 的字段名（有意不对称，先例见 `docs/architecture/multi-session.md`）。
  - 不改 ADR-0064 的决策正文（增补由 architect 出）。

## Why

- 一个仓库里同一个字段名在两份 schema 里指两件不同的事（或指同一件事却无人说明），正是 ADR-0064 想消除的「身份分裂」在文档层的复现点。
- spoke 侧升级时读不到任何说明 ⇒ 兼容读虽然不炸，但**语义变更不可发现**；不可发现的 breaking 变更会在下一次被当成 bug「修回去」。
- 参数名保留 + 描述改名的区分很微妙，不写清楚，下一次清理就会顺手改掉签名，触发 ADR 明令避免的调用方断裂。

## What Changes

- `.rddf/reviews/` 或本文件内落一份裁决材料（选项 A：state_vector 字段随正名对齐 / 选项 B：声明有意不对称并补 description 与术语表条目），由 architect 定论。
- 按裁决同步两处活文档 + schema description。
- 新增 spoke 迁移说明（含一行可复制的自检命令：读 `sessions.json` 应走归一化后的键）。

## Acceptance

- [ ] **AC-1** 影响面清单交付：全仓（含 `docs/`、`skills/`、测试、归档目录）`owner_opencode_session_id` 命中逐条归类为「公开参数名（保留）」/「events 侧（有意不对称）」/「历史文档（不改）」/「待正名的活载体」，四类计数之和==总命中数。
- [ ] **AC-2** 裁决记录在案：architect 对「state_vector 字段语义」给出结论（A 或 B），并落在 ADR-0064 增补段或新 ADR；本文件只引用指针，不自立决策。
- [ ] **AC-3** 若裁决=B：`state_vector_schema.json` 的该字段 description 含明确的语义说明字符串，且 `docs/architecture/multi-session.md` 术语表新增对应条目（grep 可判）。
- [ ] **AC-4** 若裁决=A：改名**不在本稿实现**，本稿须产出立项指针（新 improvement/change 名 + 是否复用 ADR-0064 读时归一化模式 + 存量数据处理结论）；缺该指针即视为未完成。
- [ ] **AC-5** `skills/rdd-env-bootstrap/SKILL.md` 与 `skills/rddf-session/scripts/rddf_session.py` 的旧表述不再存在（判据：原句 `bind to a rddf-session via \`owner_opencode_session_id\`` 全仓 grep 为 0 命中）。
- [ ] **AC-6** 公开签名未被改动：`grep -n "owner_opencode_session_id" skills/rddf-session/scripts/rddf_session.py` 中**参数名行仍存在**（白名单要求，防「顺手改名」破坏调用方）。
- [ ] **AC-7** `grep -rl execution_session_id docs/migration/` 非空；`docs/migration/v3-to-v4.md` 含指向新迁移说明的链接，且 `python3 tests/scripts/check_md_links.py --all` 绿。
- [ ] **AC-8** `./test.sh --gates` 绿（含 markdown drift 门与 ADR 索引门）。

## Capabilities

- `session-identity-migration-doc`（新增：spoke 可发现的字段语义与升级说明）
- `session-field-terminology-consistency`（新增：跨 schema 同名字段的语义裁决与登记）

## Impact

- **影响面**：`skills/rdd-env-bootstrap/SKILL.md`、`skills/rddf-session/scripts/rddf_session.py`（docstring）、`_lib/schemas/state_vector_schema.json`（仅 description）、`docs/migration/`（新增 1 份 + 1 处指针）、`docs/architecture/multi-session.md`（术语表条目）。
- **依赖**：ADR-0064（决策真源）；实施前置=architect 裁决 ⇒ **本稿不可直接进 P0**，须先完成 AC-2。
- **风险**：裁决为 A（改名）时连锁成本（schema + 读写 + 测试 + 存量归一化 + spoke）远大于本稿 ⇒ 已由范围边界挡住，但需在裁决时正式承担。
- **后续挂点登记**：state_vector 字段改名（若裁决为 A）→ 立项名建议 `align-state-vector-session-field-name`；spoke 侧 `sessions.json` 直读代码的迁移提示扩散（本仓只提供文档，不做全量 spoke 通知）。
- **回滚**：文档与 description 可整段回退，无数据面变更。
