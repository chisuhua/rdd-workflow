---
优先级: P1
来源: 2026-12-02 ADR-0064 双审通过（oracle 第 1 轮 BLOCK → 修订 → critic 第 1 轮 REJECT → 修订 →
  复审 APPROVE_WITH_CONDITIONS，0 BLOCKER）
阶段: phase-1
分类: core-impl
类型: feature
状态: 已实施（change-1 `align-rddf-session-delegate-identity` 归档 2026-12-03 / 60752bd6，交付 AC-1~AC-10、AC-12、AC-13；change-2 `rename-rdd-session-bootstrap-to-boot-brief` 归档 2026-12-04 / fbce7856，交付 AC-11 ⇒ AC-1~AC-13 全部闭环）
主题: 完整多会话支持
依赖: ADR-0064
roadmap_ref:
  project_id: 完整多会话支持
  phase: phase-1
---

**优先级**: P1 | **来源**: ADR-0064（双审通过） | **阶段**: phase-1 | **分类**: core-impl | **类型**: feature

**主题**: 完整多会话支持

**delta**: modified rddf-session

**语义要求**: rddf-session 持久化 | 系统 SHALL 在 `.rddf/state/sessions.json` 文件中持久化所有 rddf-session 生命周期，文件路径符合 AGENTS.md“关键约定”gitignored 状态文件规范。系统 MUST 在每次 rddf-session 状态变更时执行原子写（write-temp + rename）以防止并发损坏。持久化字段 MUST 使用 `execution_session_id`（执行体 OpenCode session）取代 `owner_opencode_session_id`，并 MAY 携带 `front_session_id`、`owner_source`、`execution_scope` 三个可选字段；读取 MUST 兼容仅含旧字段名的存量记录（读时归一化），且 MUST NOT 改写文件。 | 创建 rddf-session 后立即落盘 | rdd-arch 在新的 OpenCode session 中启动并创建 stage_arch rddf-session | 系统 SHALL 在 .rddf/state/sessions.json 写入新 session 条目，包含 session_id/kind/execution_session_id/parent_session_id/goal/state/started_at/last_heartbeat；AND 文件 SHALL 通过原子写创建（write to .tmp + rename） ;; opencode session 冲突软提示 | 系统 SHALL 在创建新 rddf-session 前检测执行体（`execution_session_id`）冲突，如冲突提供 4 选项软提示。并发控制的唯一权威为治理面槽位（`pair.json` 中本工作树的占槽条目）：当存在占槽条目且当前会话命中该条目时，治理面槽位为唯一并发控制，项目侧阶段单例让位；否则阶段单例照旧拦截。 | 用户选择"转移所有权" | 用户在冲突软提示中选择选项 2 | 原 rddf-session 的 `execution_session_id` SHALL 更新为当前 OpenCode session ID（执行体）；AND SHALL 刷新 last_heartbeat；AND SHALL NOT 创建新 session ;; 心跳机制 | 系统 SHALL 在 rddf-session 创建后保持心跳活跃。心跳刷新阈值为 5 分钟，超时阈值为 30 分钟。`execution_scope` 为 `delegate` 的记录（治理面占槽执行体）MUST NOT 因心跳超时被标记为 orphaned。 | 30 分钟无操作标记为 orphaned | rddf-session 最后心跳距当前时间超过 30 分钟 | 系统 SHALL 在 `skill_use("rddf-session", "list")` 调用时自动检测并标记 orphaned；但 `execution_scope` 为 `delegate` 的记录 SHALL 保持 active ;; 与现有 Session 抽象的兼容性 | rddf-session MUST NOT 依赖已退役的 `skills/_lib/session.py` / `session_base.py` / `session_manager.py`（无生产调用方的僵尸层，随本 change 退役）。rddf-session 的向后兼容承诺落在持久化契约上：仅含旧字段名的存量 sessions.json MUST 仍可读且 MUST 通过 schema 校验，且读取 MUST NOT 改写文件。 | 向后兼容性 | rddf-session 实现完成 | 退役模块 MUST NOT 残留于仓内；AND 仅含 `owner_opencode_session_id` 的存量记录 MUST 仍可读并通过 schema 校验；AND 读取 MUST NOT 改写文件

> 本稿 = **ADR-0064 的实施化提案**。ADR 是决策真源（已采纳，未实施）；本稿只做「范围拆分 / 实施路径 / 验收判据」的可执行化，**不新增任何架构决策**。决策与理由见 `docs/adr/ADR-0064-session-layering-contract.md`；审稿记录见 `.rddf/reviews/adr-0064.md`。

## metis 结论（planner 阶段固定审查者，1 轮）

**结论采纳要点**（逐条处置见下）：受影响面清单不全（`_lib` 直读消费者）、doctor 侧不做归一化会让本地门必红、投影 outcome 无数据流锚点、僵尸层与**活规范**冲突、拆分粒度、以及「只改字段名不迁消费者」的静默失效风险。

| # | metis finding | 处置 |
|---|---|---|
| M-1 P0 | 拆分方案：建议拆 2 个 change（执行身份对齐 / 改名+术语表），并给出拆分依据 | **采纳**（见「范围 · 拆分方案」与「What Changes」） |
| M-2 P0 | doctor 兼容路径二选一 | **采纳 (a)**：`state_schema_check` 复用同一归一化函数后再校验（与「读时归一化」单点语义一致，不另造迁移命令） |
| M-3 P0 | 受影响面清单不全：`_lib` 直读消费者（不经 `_store`） | **采纳**：补 `workflow_synthesizer.py` / `dashboard/__init__.py` / `monitor_cmd.py` / `orchestrate_cmd.py` / `session_show_cmd.py` / `sessions_cmd.py` + `state_reader` + 两个 SKILL.md 文档段 |
| M-4 P0 | 投影数据流未定（close hook 签名无 outcome 入口） | **采纳**：close hook 按 owner 自行查治理面 ledger 的 outcome（不扩签名、不改 skill 调用约定）—— 落点写进「What Changes」 |
| M-5 P0 | events.jsonl 保留旧字段名是有意的不对称，须写明 | **采纳**：写进「Impact · 有意的不对称」与术语表要求 |
| M-6 P0 | doctor / 直读消费者 / 归一化幂等 的验收判据缺失 | **采纳**：AC-1 / AC-2 / AC-3 |
| M-7 P1 | 双根（stateRoot ≠ PROJECT_ROOT）未点破 | **采纳**：写进「What Changes」并补 AC-4 的 worktree/submodule 两例 |
| M-8 P1 | owner 取值归一的连带面（bats 断言 / `OPENCODE_SESSION_ID_FROM` 字面量 / SKILL.md 文档） | **采纳**：AC-9 |
| M-9 P1 | spec delta 范围（含 `:160` 条款改写） | **采纳**：AC-10 明确三份活规范 + 条款改写 + `openspec validate` |
| M-10 P1 | 回填 ADR-0064 头部（change 路径 / AC 映射） | **采纳**：立项批准后由 architect 回填（本稿不代 architect 改 ADR） |
| M-11 P2 | 后续挂点登记（不得悬空） | **采纳**：见「Impact · 后续挂点登记」 |
| M-12 P2 | `session_stats.py` 归属裁决 | **采纳**：并入僵尸层清理（含 `skills/_lib/README.md` / `INDEX.md` 登记条目与 `tools/phase2_path_migrator.py` 历史清单条目） |
| M-13 P2 | 风险段补两条（delegate kill -9 永久泄漏 / 混版本并发读失败） | **采纳**：写进「Impact · 风险」+ `docs/migration/` |
| M-14 — | 「`.rddf/reviews/adr-0064.md` 在盘上不存在」 | **不成立（metis 误报）**：该文件存在（96 行，2026-12-02 21:37 写入），ADR 头部指针 `.rddf/reviews/adr-0064.md` 正确；metis 的 glob 未覆盖 `.rddf/` 路径 |

**metis 未被采纳但记录在案**：metis 建议「顺手修 SKILL.md 的 schema『v1』漂移与 `orchestrate_cmd` 死代码」——与本 change 的 AC 无关，登记为后续挂点（M-11），不混入验收。

## 架构依据

ADR-0064 决策「会话四层分离」：每一类会话一个术语、一个权威载体、一个写入者。执行身份（谁在哪个 workRoot、以什么 role_class、权限如何定型）唯一权威 = 治理仓 `pair.json`；工作流阶段状态唯一权威 = 项目侧 `sessions.json`。

四层术语固定为 **platform session**（opencode 原生，含 subagent 子会话）/ **backend session**（delegate 工程 session）/ **workflow session**（rddf-session）/ **boot brief**（会话引导产物）。当前四者共用 "session" 一词，且 `rddf-session` 与 `rdd-session-bootstrap` 名字相邻 ⇒ 无法从名字判断「这是哪一类会话、状态存在哪、谁能写」。

ADR-0064 记录了 6 条实测缺口（身份分裂 / fallback 多窗口错挂不可审计 / 并发控制双份 / 状态三份无投影契约 / 僵尸层 / 命名债已产生 dash-bridge 代价），其中最硬的两条：

1. **身份分裂**：`rddf-session` 假定 `owner == 发起者`；delegate 架构里发起者（front/plan）≠ 执行者（backend），后端 shell 的 `$OPENCODE_SESSION_ID` 即便注入也是后端自己的 id，与 pair.json 的 `front_session_id` 天然不等。
2. **并发控制双份**：治理面按 `work_root` 硬占槽（占槽态 `dispatching` / `active`），项目侧阶段单例是软提示；两者互不知晓 ⇒ delegate 后端会被主会话的 active 阶段误拦。

**为什么是现在**：`sessions.json` 与其 schema 随 rdd-workflow 分发（给 spoke 用），字段语义变更的成本随版本上升；治理面 delegate 通道已在生产使用，两侧身份语义必须先对齐再叠加功能。

## 范围

**In Scope（本仓，change-1「执行身份对齐」）**

- `skills/rddf-session/scripts/rddf_session_pkg/`（`_types` / `_store` / `_commands` / `_binding`）
- `skills/rddf-session/scripts/rddf_session_hooks.sh`（owner 解析链 + stateRoot 解析 + 投影 outcome 取值）
- `_lib/schemas/sessions_schema.json`（字段集）
- `_lib/cli/sessions_cmd.py` / `monitor_cmd.py` / `orchestrate_cmd.py` / `session_show_cmd.py` / `dashboard/__init__.py` / `workflow_synthesizer.py` / `state_reader.py`（直读消费者）
- `skills/rdd-doctor/scripts/checks/state_schema_check.py`（doctor 复用归一化）
- `_lib/session.py` / `_lib/session_manager.py` / `_lib/session_base.py` / `_lib/session_stats.py` + `tests/unit/test_session*.py` + `tests/integration/test_phase2_python_imports.py`（僵尸层清理）
- `openspec/specs/rddf-session/spec.md` / `rddf-session-sub-phase` / `rddf-session-status`（活规范 MODIFIED delta）
- `docs/architecture/multi-session.md`（backing 指针 + 术语表）、`docs/adr/ADR-0010-multi-session-management.md`（Status 注记）
- `tests/integration/test_rddf_session_owner_stability.bats` / `test_rddf_session_owner_aware.bats`（取值断言同步）

**In Scope（本仓，change-2「boot-brief 改名 + 术语契约」）**

- `skills/rdd-session-bootstrap/` → `skills/rdd-boot-brief/`（目录 + SKILL.md + README.md + 脚本名 + `templates/profile.toml.example`）
- `package.json::skills[]`（字母序：`rdd-boot-brief` 排在 `rdd-builder` **前**）、`skills/INSTALL.md`、`README.md`、`docs/architecture/overview.md`
- `.rddf/improvements/rddf-layout-manifest.md`、`.rddf/roadmap/features/feat-fix-skill-manifest-drift.md`（活性引用）
- `docs/migration/`（改名迁移说明 + 升级注意事项）
- `docs/architecture/multi-session.md`（四类术语表）

**Out of Scope**

- **治理仓 `~/.config/opencode/**` 全部文件**（pair.json 格式、槽位语义、role_class、术语同步文档一律不动）⇒ 可机判判据见 AC-12。
- opencode 平台注入行为；`events.jsonl` 本体与 `rddf monitor`（ADR-0063 Decision 7 保留）。
- `skills/rdd-verifier/` 的 `context_pointer` 写入落点（ADR-0064 Decision 4 已显式降级为后续 change）。
- 历史记录不追溯改写：`.rddf/reviews/**`（改名命中 4 文件）、`openspec/changes/archive/**`（改名命中 9 文件）。
- 既有漂移顺手项（`skills/rddf-session/SKILL.md` 的 schema「v1」表述、`orchestrate_cmd.py` 读 schema 中不存在的 `current` 键）—— 登记为后续挂点，不混入本 change 的 AC。

### 拆分方案（2 个 change）

| change | 内容 | 拆分依据 |
|---|---|---|
| **change-1 `align-rddf-session-delegate-identity`** | schema 正名 + 读时归一化 + owner 反查/取值归一 + 并发让位 + 状态投影 + 僵尸层清理 + doctor/直读消费者同步 + 三份活规范 spec delta | 共享同一数据面（`sessions.json` 字段）与同一批文件（`hooks.sh` 被 owner/并发/投影三处同碰）⇒ **必须原子落地**，中途态本地门必红。再拆细只会把「中间态必红」的窗口拉长 |
| **change-2 `rename-rdd-session-bootstrap-to-boot-brief`** | 目录/skill 名改名 + 术语表 + 迁移说明 + 安装布局 | 与 change-1 **零代码耦合**，独立风险面（accepted breaking + `~/.agents/skills/` 布局），可独立回滚 |

**路由判定**：两者都碰公共契约（schema / 活规范 / 安装布局）⇒ `recommended_route = complex`，走 rdd-builder 全流程；`rdd-quick` 不适用。依据是**风险隔离 + 可回滚性**，不是文件数。

**实施顺序**：change-2 可先行（PoC 窗口内改名成本最低，且与 change-1 无耦合）；change-1 内部顺序 = 归一化函数与字段正名 → owner 反查与取值归一 → 并发让位 → 状态投影 → 僵尸层清理与 spec delta。

## Why

- **对 spoke 的升级兼容承诺才是真正的交付物**：`sessions_schema.json` 随 rdd-workflow 分发。本仓 `.rddf/state/sessions.json` 现存 **23 条记录、version 1、全部使用旧字段名** ⇒ 改名若不做兼容读，本仓 `rddf doctor` 的 state 分类（structural）会红、spoke 侧同理。交付物不是「仓内对齐」，而是「spoke 升级后不爆红、旧记录可读」。
- **治理仓零改动是卖点也是验收前提**：pair.json 只读消费 ⇒ 本 change 不依赖治理仓发版。这条必须可机判（AC-12），否则实施者可能顺手去改治理仓以「让反查更好用」。
- **改名是 PoC 窗口内最后一次低成本 breaking**：`rdd-session-bootstrap` 仍是 PoC v0.1，活性引用仅 6 处；窗口一过成本单调上升。accepted breaking 的代价（spoke 侧绝对路径调用即断）由迁移说明承担。
- **后续挂点不能悬空**：本仓刚立项 `add-deferral-registration-guard`（deferral 无登记载体的教训）⇒ ADR-0064 把 `context_pointer` 写入显式推给后续 change，本稿必须在 Impact 段登记它，否则就是下一个无限期悬空项。
- **events.jsonl 保留旧字段名是有意的不对称**（不是漏改）：events 流是派生流、其字段名属历史契约；`sessions.json` 用新名而 `events.jsonl` 留旧名必须写进术语表，否则后来者会当漏改「修」掉它。

## What Changes

### change-1 —— 执行身份对齐

1. **字段集**（`sessions_schema.json`）：`owner_opencode_session_id` → `execution_session_id`（语义正名：记执行体，非发起者）；新增可选 `front_session_id` / `owner_source` / `execution_scope`。**不 bump version 整数**（既有整数已被 v1→v4 能力谱系占用；真正的格式门是 `additionalProperties: false` + `required`）。
2. **归一化单点**：新增**中性落点**的归一化函数（`_lib/` 下，不放 dash 命名的 skills 包内 —— 否则又生一份 dash-bridge）：读入后、jsonschema 校验**之前**把旧字段名映射到新字段名，缺失的新字段补默认值；**幂等纯函数，不写回**（连续两次读取后文件字节与 mtime 不变）。`_store.read_unlocked()` 与 `skills/rdd-doctor/scripts/checks/state_schema_check.py` **共用同一函数**。
3. **owner 解析**（`rddf_session_hooks.sh`）：新增 stateRoot 解析函数（`dirname(abs(--git-common-dir))`；`--show-superproject-working-tree` 非空 ⇒ superproject；不可得 ⇒ 退回 workRoot；非 git ⇒ 路径本身）——**与 `PROJECT_ROOT`（worktree 根）并存且不同**，不得复用 `PROJECT_ROOT` 找 pair.json。反查 `<stateRoot>/.rddf/state/pair.json` 取本 workRoot + 占槽态（`dispatching` / `active`）条目，多条目取迭代顺序第一个；owner 取值三分支（env 平台真值 > pair_lookup > 降级链）；`owner_source` 七取值词表为真源，bash 侧 `RDDF_OWNER_FROM` / `OPENCODE_SESSION_ID_FROM` 字面量归一到该词表。
4. **反查 fail-open**：pair.json 不存在 / 坏 JSON / 无权限 ⇒ 一律按未命中处理，hook 不阻塞、不 crash（**本仓当前即「不存在」常态，是主路径不是边缘**）；心跳高频路径上的读取失败不得阻塞心跳。
5. **并发让位**：让位需**两条同时满足**（存在本 workRoot 占槽态条目 **且** 当前会话 owner 命中该条目）⇒ 治理面槽位为唯一并发控制；否则阶段单例照旧。
6. **状态投影**：close hook 按 owner 查治理面 `ledger.jsonl` 中本会话的 outcome（**不扩签名、不改 skill 调用约定**；查不到 ⇒ 直写 completed），映射 `succeeded → completed` / `unverified → completed + end_reason=unverified` / `blocked → failed + end_reason=blocked:<reason>`；`execution_scope == "delegate"` 的记录不参与心跳超时（冻结于创建时）。
7. **僵尸层清理**：删 `_lib/session.py` / `_lib/session_manager.py` / `_lib/session_base.py` / `_lib/session_stats.py`；同步 `tests/integration/test_phase2_python_imports.py` 的 import 契约清单、`skills/_lib/README.md` 与 `INDEX.md` 的登记条目、`tools/phase2_path_migrator.py` 的历史清单条目；修正 `docs/architecture/multi-session.md` 的 backing 指针；ADR-0010 补 Status 注记（**随清理落地时改写，不预先声明**）。
8. **活规范 delta**：三份活规范（`rddf-session` / `rddf-session-sub-phase` / `rddf-session-status`）出 MODIFIED delta，其中 `openspec/specs/rddf-session/spec.md:160` 的「MUST NOT 修改 `session.py` / `session_base.py` / `session_manager.py`」条款随僵尸层清理**改写**（不改 = 规范与现实矛盾）。

### change-2 —— boot-brief 改名 + 术语契约

9. `skills/rdd-session-bootstrap/` → `skills/rdd-boot-brief/`（含脚本名与 SKILL.md `name:`；`description` 按 ADR-0051 同步）；`package.json::skills[]` 字母序更新（`rdd-boot-brief` 在 `rdd-builder` 前）；`skills/INSTALL.md` / `README.md` / `docs/architecture/overview.md` / `.rddf/improvements/rddf-layout-manifest.md` / `.rddf/roadmap/features/feat-fix-skill-manifest-drift.md` 同步。
10. `docs/architecture/multi-session.md` 落四类术语表（platform / backend / workflow session + boot brief），并声明 events.jsonl 旧字段名的有意不对称。
11. `docs/migration/` 新篇：改名迁移说明（一行 sed 替换 + 「升级后重启进行中的 rdd 会话」+ 混版本并发读失败的说明）。

### 明确禁止（scope 护栏）

- ❌ 归一化实现成「读时顺便写回落盘」⇒ 幂等纯函数，判据见 AC-1。
- ❌ 为 delegate 心跳豁免引入缓存层 / 定时回读层（ADR 已定「冻结于创建时」）。
- ❌ 修改治理仓任何文件（判据 AC-12）。
- ❌ 事件流改字段名（events.jsonl 旧名保留为有意决策）。

## Acceptance

- [ ] **AC-1** 旧字段名记录读取成功且 `execution_session_id` 取到旧值；**连续两次 `read_unlocked` 后文件字节与 mtime 不变**（归一化幂等、不写回）；写出只含新字段名。
- [ ] **AC-2** 含旧字段名的 `sessions.json` 下 `rddf doctor --category state` 无 CRITICAL（doctor 与 `_store` 共用同一归一化函数）；`./test.sh --gates` 绿。
- [ ] **AC-3** 新字段名数据下 `workflow_synthesizer._active_session` / `rddf dashboard` sessions 面板 / `rddf monitor` OWNER 列 / `rddf sessions list|show` 显示正确 owner —— **不得静默空白**（这些消费者用 `s.get(...)`，改名后不报错即失效）。
- [ ] **AC-4** delegate fixture（临时 `pair.json`）下：`execution_session_id` == 占槽条目 `session_id`、`front_session_id` == 其 `front_session_id`、`execution_scope == "delegate"`；**worktree 场景**（stateRoot = 主仓）与 **submodule 场景**（stateRoot = superproject）各一例成立。
- [ ] **AC-5** pair.json **不存在 / 坏 JSON / 无权限** 三例 ⇒ 按未命中处理、hook 不阻塞、不 crash；心跳路径读取失败不阻塞心跳。
- [ ] **AC-6** 并发让位三例：① 占槽条目 + 当前会话命中 ⇒ 阶段单例不拦；② 仅 `idle` / `suspended` / `tombstone` 残留 ⇒ 仍拦；③ 非 delegate 会话 ⇒ 仍拦。
- [ ] **AC-7** 投影三例可复现（`succeeded` / `unverified` / `blocked` ⇒ `completed` / `completed+unverified` / `failed+blocked:<r>`），且 close hook 取 outcome 的通道有实现锚点（治理面 ledger 读取）。
- [ ] **AC-8** `execution_scope == "delegate"` 的记录超过其 kind 心跳阈值后仍不转 `orphaned`；`execution_scope == "local"` 的记录照常超时转 `orphaned`。
- [ ] **AC-9** `owner_source` 七取值；bash 侧 `RDDF_OWNER_FROM` / `OPENCODE_SESSION_ID_FROM` 字面量归一；`test_rddf_session_owner_stability.bats` / `test_rddf_session_owner_aware.bats` 更新后全绿；`skills/rddf-session/SKILL.md` 取值表同步。
- [ ] **AC-10** 僵尸层清理后：四个模块文件不存在、import 契约清单与 `skills/_lib/README.md` / `INDEX.md` / `phase2_path_migrator.py` 条目同步、`multi-session.md` backing 指针修正、ADR-0010 Status 注记补齐；**受影响的活规范 delta 齐备且 `openspec validate` 通过** —— `rddf-session`（4 个 requirement：持久化 / 冲突软提示 / 心跳机制 / 与现有 Session 抽象的兼容性，由 `**delta**: modified rddf-session` + 头部 `**语义要求**` 驱动 P0 生成器产出）；`rddf-session-status`（2 个场景 GIVEN 的字段名随正名同步 —— ⚠ P0 生成器每 change 只支持一个 capability，该份按同一载体格式产出并由 `openspec validate` 守恒校验）；`rddf-session-sub-phase` **无需 delta**（其「v1 Reads OK on v2」场景描述 v1 记录形态，兼容读使其继续成立）。
- [ ] **AC-11** 改名后：`skills/rdd-boot-brief/` 存在且可加载、`~/.agents/skills/rdd-boot-brief` symlink 存在、旧名 broken symlink 被安装器清理、`package.json` 字母序正确、`skills/INSTALL.md` 与 `docs/architecture/overview.md` 同步、`docs/migration/` 有迁移说明（含一行 sed 替换 + 「升级后重启进行中的 rdd 会话」）。
- [ ] **AC-12** 术语表四类限定词各命中 ≥1；events.jsonl 旧字段名作为有意决策写进术语表；**本仓 diff 不触碰任何治理仓路径**（`git diff --name-only` 无 `~/.config/opencode/**`）；跨系统文档无不带限定词却指代具体实体的 "session"（**人工复核项**）。
- [ ] **AC-13** `./test.sh --full --regression` 无新增失败（对照 `tests/KNOWN_FAILURES.txt`）。

## Capabilities

- **跨层会话身份可机判**：任一 workflow session 记录都能回答「执行体是谁、发起者是谁、这个答案有多可信」（`execution_session_id` / `front_session_id` / `owner_source` / `execution_scope`）。
- **并发判定单一权威**：治理面槽位是 delegate 场景的唯一并发控制，项目侧不再与之打架；非 delegate 场景保留阶段单例。
- **执行结果单向投影**：治理面 outcome → 工作流状态有确定映射，工作流记录不再靠时间戳猜结果。
- **兼容读能力**：旧格式 `sessions.json` 在不写回的前提下可读、可校验、可展示 —— doctor / CLI / dashboard / monitor 全部经同一归一化单点。
- **术语契约**：四类会话在跨系统文档中各自有唯一称呼，裸 "session" 不再指代具体实体。
- **单一实现真源**：仓内「session」只剩一个实现真源（僵尸层退役），dash-bridge 不再因新增 dash 命名 skill 而增加。

## Impact

### 影响面

- **本仓数据面**：`sessions.json` 字段集变更（兼容读）；本仓 23 条存量记录不受影响（读时归一化）。
- **本仓代码面**：rddf-session pkg 四模块 + hooks + `_lib` 六处直读消费者 + doctor 一处校验点 + 僵尸层四模块 + 活规范三份 + 两处文档指针。
- **spoke 侧**：schema 语义变化（字段名）；**升级兼容是交付承诺**（AC-1 / AC-2 / AC-3 覆盖）；混版本并发读失败窗口见「风险」。
- **安装布局**：`~/.agents/skills/rdd-boot-brief` 新增、`rdd-session-bootstrap` 旧 symlink 变 broken（安装器只在重跑 `--global` 时清理 ⇒ 不重跑则长期悬空，须在迁移说明写明）。
- **跨仓**：治理仓**零改动**（AC-12 可机判）。

### 有意的不对称

- `sessions.json` 用新字段名 `execution_session_id`；**`events.jsonl` 保留旧名 `owner_opencode_session_id`**（派生流，历史契约，不在本次范围）。
- 归一化只发生在读取路径；**不提供写时迁移命令**，也不改写存量文件。

### 风险

- **混版本并发**：旧版进程读新格式文件 ⇒ `required` / `additionalProperties` 拒绝 ⇒ 整文件读失败。窗口 = spoke 升级瞬间仍在跑的会话 ⇒ 迁移说明写明「升级后重启进行中的 rdd 会话」。
- **delegate 记录泄漏**：后端 `kill -9`（trap 不跑）时，`execution_scope=delegate` 记录永久 `active` 且免心跳 ⇒ 需可发现（`rddf sessions list` 可辨识 / gc 可清理），本稿**登记为已知限制**（见后续挂点）。
- **判定依赖治理面条目的完整性**：存量条目缺 `work_root` 需治理面回填（治理面已有回填机制）；条目缺失时判定退回软单例（不更坏）。
- **pair.json 缺失是常态**：本仓从未派发后端 ⇒ 反查恒不命中，`owner_source=pair_lookup` 无法自然复现 ⇒ AC-4 必须用临时 fixture 构造。

### 后续挂点登记（不留悬空）

| 挂点 | 来源 | 状态 |
|---|---|---|
| `skills/rdd-verifier/` 入口写 `context_pointer` 指向预算台账 | ADR-0064 Decision 4（显式降级） | 待后续 change |
| 术语守卫 ratchet（裸 "session" 黑名单，防 V-9/AC-12 人工项漂移） | metis M-11 | 待后续 change |
| `skills/rddf-session/SKILL.md` 的 schema 版本表述漂移（写 v1 / const 实为 v3） | metis 顺手项 | 待后续 change |
| `_lib/cli/orchestrate_cmd.py` 读 schema 中不存在的 `current` 键（死代码） | metis 顺手项 | 待后续 change |
| 治理仓 `docs/MULTI-AGENT-DESIGN.md` 术语同步 | ADR-0064 跨仓 Out of Scope | 需治理仓另案（走该侧审稿通道） |
| delegate 记录 `kill -9` 泄漏的可发现性（gc / list 标识） | 本稿风险段 | 待后续 change |

### 回滚

change-1 回滚 = 恢复旧字段名 + 移除归一化 + 撤销 spec delta（`sessions.json` 因不写回 ⇒ 无数据迁移需回滚）。change-2 回滚 = 目录改回 + 引用改回 + 重跑 `install.sh --global` 重建 symlink（**旧名 broken symlink 需一并清理**）。
