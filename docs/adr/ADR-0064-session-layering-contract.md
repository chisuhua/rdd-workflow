# ADR-0064: 会话四层分离 —— 执行身份归治理面、工作流状态归项目层

> **Status**: 已采纳 · 已实施（2026-12-03/04：Decision 1–5 随 change-1 归档落地；Decision 6 改名随 change-2 `rename-rdd-session-bootstrap-to-boot-brief` 归档落地）
> **增补状态**: 2026-12-15 增补 A/B **已裁决、待实施**（落地载体 = improvement `sync-session-field-rename-propagation` 与 `cleanup-rddf-session-residue` 的后续 change；判据见本篇 Verification 的 V-12 / V-13）
> **Date**: 2026-12-02
> **Author**: architect
> **Amends**: ADR-0017 的四处条款 —— Decision §3（心跳与超时）、Schema (v1) 段（字段集）、并发判定的隐含前提，以及 `skills/rddf-session/scripts/rddf_session_hooks.sh` 的 owner 解析链（**不取代** ADR-0017 其余决策；ADR-0017 同步一段增补说明）；**2026-12-15 增补 B** 另修订 ADR-0040 的**版本声明**（其 `metrics` 字段决策不变）
> **关联 change**: improvement `align-rddf-session-delegate-identity`（`.rddf/improvements/align-rddf-session-delegate-identity.md`，2026-12-02 已批准）；openspec change 由 **rdd-builder P0** 生成（本篇不预建）。该 improvement 拆 **2 个 change**：`align-rddf-session-delegate-identity`（执行身份对齐，共享同一数据面 ⇒ 原子落地）+ `rename-rdd-session-bootstrap-to-boot-brief`（改名 + 术语，零代码耦合 ⇒ 独立回滚）
>   **实施状态（2026-12-03）**：change-1 已归档 = `openspec/changes/archive/2026-12-03-align-rddf-session-delegate-identity/`（tasks 10/10、`iteration.json` 标 `archived`）；change-2 **已归档** = `rename-rdd-session-bootstrap-to-boot-brief`（`openspec/changes/archive/2026-12-04-rename-rdd-session-bootstrap-to-boot-brief/`；经 ADR-0065 的 `--from-improvement` 通道派生；交付边界 = **仅 AC-11**，其余 12 条由 change-1 交付 ⇒ 归属表见该 change 的 `design.md` §1；验收 13/13 pass，报告 `.rddf/reviews/rename-rdd-session-bootstrap-to-boot-brief-verify.md`）
> **AC 映射**: 本篇 V-1 ~ V-11 ⇒ improvement `AC-1 ~ AC-13`（V-1⇒AC-1/AC-2、V-2⇒AC-1、V-3⇒AC-4、V-4⇒AC-4/AC-9、V-5⇒AC-6、V-6⇒AC-7、V-7⇒AC-8、V-8⇒（并入 AC-2 门禁）、V-9⇒AC-12、V-10⇒AC-11、V-11⇒AC-10/AC-13；反向：improvement AC-3 直读消费者 / AC-5 pair.json fail-open 为 ADR 之外的新增判据）。**已回填**：P0 生成的 proposal.md 沿用同号 `AC-1 ~ AC-13`；verifier 判定 = 12 pass / 1 partial（AC-11 归 change-2）/ 0 fail，报告 `.rddf/reviews/align-rddf-session-delegate-identity-verify.md`
> **审稿报告**: `.rddf/reviews/adr-0064.md`（原始篇）· `.rddf/reviews/ADR-0064-amendment-review.md`（2026-12-15 增补 A/B 的审稿记录）
> **跨仓关联**: 治理仓（opencode 配置仓）的执行身份台账 = `lib/delegate-core.ts`（`pair.json` / `ledger.jsonl`）与 `docs/MULTI-AGENT-DESIGN.md`。本篇只定义项目侧与之对齐的消费契约，**治理仓文件零改动**（见「影响范围」）

## 背景

### 四类会话共用一个词

| 概念 | 载体 | 归属 |
|---|---|---|
| platform session（opencode 原生会话，含 subagent 子会话） | opencode 会话树（子会话带 parentID） | 平台 |
| backend session（delegate 工程 session） | `<stateRoot>/.rddf/state/pair.json` + `ledger.jsonl` | 治理面 |
| workflow session（rddf-session） | `<project>/.rddf/state/sessions.json` | 本项目 |
| boot brief（会话引导产物） | `rdd-session-bootstrap` 输出 | 本项目 |

四者都用 "session"，且 `rddf-session` 与 `rdd-session-bootstrap` 名字相邻 ⇒ 读者无法从名字判断「这是哪一类会话、状态存在哪、谁能写」。

### 实测缺口

1. **身份分裂**：`rddf-session` 假定 `owner == 发起者`，owner 从进程环境探测（`skills/rddf-session/scripts/rddf_session_hooks.sh` 的 env → 1.5 层 opt-in 探测 → 缓存 → `/proc` → trap 上下文 PID 链）；delegate 架构里**发起者（front/plan）≠ 执行者（backend）**，后端 shell 的 `$OPENCODE_SESSION_ID` 即便注入也是后端自己的 id，与 pair.json 的 `front_session_id` 天然不等。
2. **fallback 在多窗口必然错挂**：缓存文件与「最近的 opencode 进程」探测是 per-host 的，同机多窗口无法区分归属；解析来源不落盘 ⇒ 错挂不可审计。
3. **并发控制双份**：治理面按 `work_root` 硬占槽（占槽态 = `dispatching` / `active`）；项目侧阶段单例是软提示（`skills/rddf-session/scripts/rddf_session_pkg/_commands.py` 的同 kind 比较与 stage-level singleton 分支）。两套互不知晓。
4. **状态三份、无投影契约**：`sessions.json`（hooks 写）、`ledger.jsonl`（治理面插件写）、`events.jsonl`（hooks best-effort 写）各记一个切面，靠时间戳隐式对齐。
5. **僵尸层**：ADR-0010 的 `_lib/session.py` / `_lib/session_manager.py` / `_lib/session_base.py` 无任何生产调用方（仅被 import 契约测试引用），但 `docs/architecture/multi-session.md` 的 backing 指针仍指向它们 ⇒ 「session」一词在仓内有两个候选真源。
6. **命名债已产生实际代价**：`skills/rddf-session/` 的连字符使 Python 无法 `import skills.rddf_session`，被迫在 `_lib/cli/__init__.py` 与 `tests/conftest.py` 各维护一份 dash-bridge。

### 为什么现在

`sessions.json` 与其 schema 随 rdd-workflow 发布给 spoke 项目，字段语义变更的成本随版本上升；治理面 delegate 通道已在生产使用，两侧身份语义必须先对齐再叠加功能。

## Decision

**会话四层分离：每一类会话一个术语、一个权威载体、一个写入者。**

### Decision 1 —— 身份分层：执行身份唯一权威在治理面

- **执行身份**（谁在哪个工作树、以什么 role_class、权限如何定型）唯一权威 = 治理面 `pair.json`（条目字段：`front_session_id` / `owner_agent` / `work_root` / `state` / `role_class` / `claim_gen`）。项目侧**只读**，不写。
- **工作流阶段状态**唯一权威 = 项目侧 `sessions.json`。
- `sessions.json` **不再作为并发控制的权威**：并发权威归治理面槽位；项目侧**保留**阶段单例作为**非 delegate 场景**的准入拦截（让位条件见 Decision 3），并承担展示、恢复、审计三件事。

### Decision 2 —— owner 解析：反查优先，平台 id 为真，降级链标记来源

**项目侧 stateRoot 解析**（与治理面 `canonicalRoot` 同算法）：`dirname(abs(git rev-parse --git-common-dir))`；若 `git rev-parse --show-superproject-working-tree` 非空 ⇒ stateRoot = superproject 路径（submodule 场景）；若 `--git-common-dir` 不可得 ⇒ 退回 workRoot；非 git 目录 ⇒ stateRoot = 路径本身。⇒ **worktree 场景 stateRoot = 主仓**（本仓 rdd-builder 默认 worktree 模式，是主路径）。

**判定顺序**：

1. **反查 pair.json**：读 `<stateRoot>/.rddf/state/pair.json`，取 `work_root` 等于本工作树且 `state ∈ {dispatching, active}` 的条目 ⇒ 记 `occupant_entry`（同 `work_root` 多条目时取迭代顺序第一个，与治理面 `slotHolder` 一致；单槽约束下实际唯一）。
2. **owner 取值**：
   - `$OPENCODE_SESSION_ID` 存在 ⇒ `execution_session_id = $OPENCODE_SESSION_ID`（平台真值，**不得**被条目 id 覆盖）；`owner_source = env`。
   - 不存在且 `occupant_entry` 命中 ⇒ `execution_session_id = occupant_entry.session_id`；`owner_source = pair_lookup`。
   - 均不成立 ⇒ 降级链，**层序与实现真源一致**：`$OPENCODE_SESSION_ID` → 1.5 层 `RDDF_OPENCODE_SESSION_AWARE` 探测（opt-in）→ `~/.cache/rddf-session-owner` → `/proc` 探测 → shell PID 兜底（非 trap 默认层）；trap 上下文（`RDDF_RESOLVE_OWNER_FROM_TRAP=yes`）直接取当前 shell PID 并跳过上述层。`owner_source` 取对应来源。
3. **委托链信息**：`occupant_entry` 命中**且** `execution_session_id == occupant_entry.session_id` ⇒ `front_session_id = occupant_entry.front_session_id`、`execution_scope = delegate`；否则 `front_session_id = null`、`execution_scope = local`。
   ⇒ env 命中但与占槽条目不等 ⇒ 当前会话不是该执行体（主会话场景）；owner 仍是 env（正确），`execution_scope = local`。

**`owner_source` 取值**：`env` | `pair_lookup` | `cache` | `opencode-session-aware` | `proc` | `trap-shell-pid` | `shell_pid`。落在降级链取值 ⇒ 属**低置信度 owner**（可统计、可审计）。**本表为词表真源**：bash 侧现有 `RDDF_OWNER_FROM` 取值（`cached-file` / `proc-cmdline` / `shell-pid` / `trap-shell-pid`）须**归一到本表**（`cache` / `proc` / `shell_pid` / `trap-shell-pid`）后再落盘。

> pair.json 可能不存在（从未派发过后端）⇒ 反查未命中属正常，走 env 或降级链。

### Decision 3 —— 并发判定收敛为一条（会话级）

**让位条件（两条同时满足才让位）**：

- (a) `pair.json` 中存在 `work_root` 等于本工作树且 `state ∈ {dispatching, active}` 的条目；
- (b) 当前会话的 owner 解析**命中该条目**（`execution_session_id == 条目.session_id`，即本会话正是该占槽执行体）。

满足 ⇒ 治理面槽位是**唯一**并发控制，项目侧阶段单例跳过；否则维持现状软单例。`RDDF_ALLOW_CROSS_STAGE_PARALLEL` 的语义随之收窄为「仅非 delegate 场景」。

理由：

- delegate 完成后条目**必然残留为 `idle`**（治理面终态语义：pair/ledger 已写下 outcome/state=idle）⇒ 只看「存在条目」会让已释放的槽位继续解除项目侧并发约束 ⇒ 真空。
- 槽位只约束 delegate 写入者，**管不到主会话** ⇒ 让位必须**会话级**（本会话正是占槽执行体），否则主会话的并发约束被误解除。
- 占槽态词表与治理面 `slotOccupants` 逐字对齐（`dispatching` / `active`）。

### Decision 4 —— 状态单向投影与写者契约

- 写者契约：`sessions.json` = 工作流状态唯一写者；`ledger.jsonl` = 执行结果唯一写者；`events.jsonl` 降级为**可重建的派生事件流**（本体保留，与 ADR-0063 Decision 7 一致，只是不再承担状态权威）。
- 投影映射（由 close hook 一次性写入）：`succeeded → completed`；`unverified → completed` + `end_reason=unverified`；`blocked → failed` + `end_reason=blocked:<reason>`。
- **delegate 场景的记录不参与心跳超时**：判据 = 记录内 `execution_scope == "delegate"`（Decision 2 第 3 步冻结于**记录创建时**，心跳检查时**不再回读 pair.json**）。
  - 成本：创建时多一次 pair.json 读 + 一个字段。
  - 失败模式：创建时 pair.json 未就绪 / 条目未落 ⇒ `execution_scope` 误判为 `local` ⇒ 长任务记录仍可能被心跳标 orphaned（与改动前一致，不更坏）。
- 审查预算（critic 每 change 2 轮、verifier 每 change 3 轮）**不并入** `sessions.json`（属审查配对域）。**关联方向**：工作流记录可通过 `context_pointer` 指向预算台账路径以便查阅；**本篇只定该关联方向，具体落点（`skills/rdd-verifier/` 入口写入）由后续 change 承担**，本篇不改 `skills/rdd-verifier/`（见「影响范围」Out of Scope）。

### Decision 5 —— schema 字段正名 + 兼容读（不 bump 版本号）

字段集：

| 字段 | 变更 | 语义 |
|---|---|---|
| `owner_opencode_session_id` | **更名为 `execution_session_id`** | 执行体会话 id（不再暗示「发起者」） |
| `front_session_id` | 新增（可选） | 委托链上游；非 delegate 场景 = `null` |
| `owner_source` | 新增（可选） | owner 解析来源（见 Decision 2 取值表） |
| `execution_scope` | 新增（可选） | `delegate` \| `local`，冻结于创建时 |

> **作用域限定（2026-12-15 增补 A 补记）**：上表字段变更的作用域 = **`sessions.json` 的记录字段**。`state_vector_schema.json` 的 `session_management.active_sessions[]` 保留旧字段名 `owner_opencode_session_id`（无读者/写者 ⇒ 改名收益为零且 spoke 存量不可取证）—— 见文末「增补 A」。

**版本号不 bump（理由）**：盘上 `sessions_schema.json` 的 `properties.version` 是**能力谱系描述**（v1 原始 → v2 加 `sub_phase`/`workflow_group` → v3 加 `stage_guide` → v4 加 builder/verify/quick kinds），既有整数已被占用；代码实际写出的数据 `version` 恒为 `1`。真正的格式门是 `additionalProperties: false` + `required` ⇒ **兼容读必须在归一化之后校验**，否则新字段会被 `additionalProperties` 拒绝、旧字段会被 `required` 拒绝。故本篇只改字段集与校验顺序，**不新增版本号语义**（`properties.version.description` 补记本次字段扩展即可）。

**兼容读落点（选定方案 (a) 读时归一化）**：`_store.read_unlocked()` 在 jsonschema 校验**之前**做字段归一化（旧字段名 → `execution_session_id`；旧记录无 `front_session_id` / `owner_source` / `execution_scope` 时补默认值），schema 保持单字段形态（`additionalProperties: false` + `required` 含 `execution_session_id`）；写入只写新字段名。

- 理由：schema 保持单一形态 ⇒ 不出现「双字段 anyOf」的长期歧义；归一化是幂等纯函数，可单测。
- **须同步的受影响面**（字段名即序列化名，逐处核对）：
  - `RddfSession` dataclass 字段与 `to_dict()`（`_types.py`）；
  - 同 kind 冲突比较键（`_commands.py` 的 `existing["owner_opencode_session_id"] != owner_opencode_session_id`）；
  - `_binding.py` 的 owner 比较与过滤（`find_current_binding` / `find_next_recommendation` / `detect_conflict`，共 5 处 owner 引用；`transfer_ownership` 在 `_commands.py`）；
  - `transfer_ownership` 与 `list_sessions(owner=…)` 的 owner 参数语义同步为执行体 id（ADR-0017 原语义不变，只是字段名与语义对齐）。
- `sessions.json` 是 gitignored 的本地态（非分发数据）⇒ 无外部数据面 breaking；schema 文件在仓内版本化，破坏面由既有 bump 流程承接。

### Decision 6 —— 术语契约与 skill 名对齐

- 四类会话固定术语：**platform session / backend session / workflow session / boot brief**；跨系统文档**禁止写裸 "session"**，一律带限定词。术语表落 `docs/architecture/multi-session.md`。
- `rdd-session-bootstrap` → **`rdd-boot-brief`**（PoC 窗口内改名）。理由：该 skill 产出的是启动简报而非会话管理，与 `rddf-session` 正交。
  - **实测改名面**：skill 自身 4 文件（`SKILL.md` / `README.md` / `rdd-session-bootstrap.sh` / `templates/profile.toml.example`）+ 仓内活性引用 6 处（`package.json` / `skills/INSTALL.md` / `README.md` / `docs/architecture/overview.md` / `.rddf/improvements/rddf-layout-manifest.md` / `.rddf/roadmap/features/feat-fix-skill-manifest-drift.md`）。
  - **不改集合**：历史审稿记录（`.rddf/reviews/**`，实测 4 文件）与归档 change（`openspec/changes/archive/**`，实测 9 文件）—— 属历史记录，不追溯改写。
  - **breaking 事实**：安装器只对现存 skill `ln -sf` 并清理 broken symlink，**无 alias 机制**；`SKILL.md` 自身的示例即 `bash ~/.agents/skills/rdd-session-bootstrap/…` 绝对路径 ⇒ spoke 侧该调用形态**即断**。⇒ 归类为 **accepted breaking**，须在 `docs/migration/` 补迁移说明并在 `skills/INSTALL.md` 标注。
- `rddf-session` **不改名**：其实现与引用面 **78** 个 py/sh/bats 文件（实测口径：`grep -rln "rddf-session\|rddf_session" --include="*.py" --include="*.sh" --include="*.bats" .`）+ schema + CLI（`rddf sessions`）+ 安装布局 + spoke 使用习惯，改名收益低于成本；语义澄清由 Decision 1/2 承担。

### 影响范围

**In Scope（本仓）**：`skills/rddf-session/`（`rddf_session_pkg` + `scripts/rddf_session_hooks.sh`）、`_lib/schemas/sessions_schema.json`、`_lib/cli/sessions_cmd.py`、`skills/rdd-session-bootstrap/`（改名）、`docs/architecture/multi-session.md`（术语表 + backing 指针修正）、`_lib/session.py` / `_lib/session_manager.py` / `_lib/session_base.py` 及其单测与 import 契约清单（`tests/integration/test_phase2_python_imports.py`）（僵尸层清理）、`docs/adr/ADR-0017-rddf-session.md`（增补说明）、`docs/adr/ADR-0010-multi-session-management.md`（Status 注记：僵尸层退役后标注其 `SessionCoordinator`/`SessionManager` 部分不再实施 —— **随清理落地时改写，不预先声明**）、`docs/migration/`（改名迁移说明）、ADR 索引。

**Out of Scope**：治理仓 `lib/**` 与 `plugins/**` 全部文件（pair.json 格式、槽位语义、role_class 均不变，本篇只对齐消费侧）；opencode 平台注入行为；`events.jsonl` 本体与 `rddf monitor`（ADR-0063 Decision 7 保留）；治理仓 `docs/MULTI-AGENT-DESIGN.md` 的术语同步（属治理面文件，需在治理仓另案并走该侧审稿通道）；`skills/rdd-verifier/` 的 `context_pointer` 写入落点（Decision 4 已降级为后续 change）；`sessions.json` 之外的历史数据迁移脚本。

## 备选方案

| 方案 | 结论 | 理由 |
|---|---|---|
| **A. 四层分离：执行身份归治理面、工作流状态归项目层，术语固定**（选中） | 采用 | 与 delegate 架构既有分工一致（治理面已实现并门控）；消除并发双份与状态三份；项目侧只读消费，治理仓零改动 |
| B. `sessions.json` 升格、收编 `pair.json` | 拒绝 | 违反单一写者：项目侧脚本要写治理面状态文件；治理面的权限定型、角色租约、`claim_gen` 防丢更新与本仓耦合深；两仓生命周期不同步 |
| C. 维持双权威，各补文档说明差异 | 拒绝 | 并发双份、身份分裂、三份状态的根因全部保留；文档不能替代判定收敛 |
| D. 给 `sessions.json` 加强锁、替代治理面槽位 | 拒绝 | 等于重造 pair.json，且丢失 role_class / 租约 / 槽位释放语义；跨仓两套槽位更糟 |
| E. 让位条件只看「存在本工作树条目」，不要求占槽态与会话匹配 | 拒绝 | delegate 完成后条目残留 `idle` ⇒ 并发控制真空；且槽位管不到主会话 ⇒ 主会话并发约束被误解除 |
| F. 等平台修好 `$OPENCODE_SESSION_ID` 注入后再对齐 | 拒绝 | 平台修复只提升第 ① 层可靠性，解决不了「发起者 ≠ 执行者」的结构性分裂 |
| G. 两个状态机合并为一个枚举 | 拒绝 | `unverified` 在工作流生命周期无对应物，合并会丢掉「需 verifier 跟进」的审查挂接语义；单向投影更安全 |
| H. schema bump 到下一个整数版本号 | 拒绝 | `properties.version` 的既有整数已被占用（v1 → v4 能力谱系），bump 会与既有语义撞车；实际写出的数据 version 恒为 `1`，真正的格式门是 `additionalProperties` + `required` ⇒ 归一化优先 |

## 后果 / 代价

### 正面

- 并发判定与状态写入各归一处 ⇒ 双权威消失；delegate 后端不再被主会话的软单例误拦。
- owner 归属带来源与 scope 标记 ⇒ 多窗口错挂从「静默」变为「可审计、可统计」。
- 字段语义正名 + 术语表 ⇒ 「session 是哪个」不再靠猜；跨仓协作两侧用同一套词。
- 僵尸层退役 ⇒ 仓内「session」只剩一个实现真源。

### 负面 / 风险

- **行为变化**：delegate 场景下阶段软单例不再拦截，安全性改由槽位保证；判定依赖治理面条目的完整性与 `state` 正确性（存量条目缺 `work_root` 需回填，治理面已有回填机制）。
- **兼容读依赖归一化位置**：归一化必须在 jsonschema 校验之前，否则 `required` / `additionalProperties` 会拒新格式；漏改一处即整文件读失败（读取即抛）。
- **delegate scope 冻结时点**：`execution_scope` 在记录创建时冻结；创建后接管槽位的场景（如 resume）不刷新 ⇒ 极端时可能漏判（见 Decision 4 失败模式）。
- **跨仓术语未同步**：治理仓文档仍用旧词 ⇒ 两侧术语短暂不一致；本篇不改治理仓文件。
- **改名 breaking**：spoke 侧以绝对路径调用旧 skill 目录即断（无 alias 机制）⇒ 需迁移说明。
- **僵尸层清理触及契约测试**：`_lib/session*.py` 在 import 契约清单中，删除须同步改该清单，否则测试必红。
- **pair.json 缺失是常态**：非 delegate 环境（本项目当前即如此）永远走 env 或降级链 ⇒ 降级链的健壮性仍需维护。

## Verification

> 回填 2026-12-03：判据按 change-1 归档实跑结果勾选，证据为仓内测试/命令，可复现；未满足项保持未勾选并写明归属。

- [x] **V-1** 新建 workflow session 后，`sessions.json` 记录含 `execution_session_id` / `front_session_id` / `owner_source` / `execution_scope` 四字段。 —— 已勾选：新记录键集含 `execution_session_id`/`front_session_id`/`owner_source`/`execution_scope`（`_types.py` + `test_store_read_normalizes_legacy_owner_field_without_rewriting_file`）
- [x] **V-2** 用**仅含旧字段名 `owner_opencode_session_id`** 的存量记录（数据 version 任意整数，盘上实际写出恒为 `1`）读取时解析成功且 `execution_session_id` 取到旧字段值；写入后的文件只含新字段名，且旧记录不会被 schema 的 `required` / `additionalProperties` 拒绝。 —— 已勾选：`tests/unit/test_session_schema_v2.py` / `test_session_normalize.py`（幂等；且归一化**不补造** `sessions` 键 ⇒ 文档级 required 门不被掩盖）
- [x] **V-3** delegate 场景下，workflow session 的 `execution_session_id` 等于 `pair.json` 中该 `work_root` 的占槽条目 `session_id`，`front_session_id` 等于该条目 `front_session_id`，`execution_scope == "delegate"`；**worktree 场景**（stateRoot = 主仓）同样成立。 —— 已勾选：`bats tests/integration/test_rddf_session_delegate_identity.bats` 含**真 git worktree**（stateRoot=主仓）与**真 submodule**（stateRoot=superproject）两例
- [x] **V-4** `owner_source` 取值落在 {env, pair_lookup, cache, opencode-session-aware, proc, trap-shell-pid, shell_pid} 内；降级链取值被标记为低置信度；**本仓代码对 `pair.json` 无写入路径**（只读消费）。 —— 已勾选：`rddf_session_hooks.sh` 七值实测齐备；全仓对 `pair.json` **零写路径**（写模式 grep 为空）
- [x] **V-5** 并发判定三例可复现：① 占槽条目 + 当前会话命中该条目 ⇒ 阶段单例不拦；② 仅存在 `idle` / `suspended` / `tombstone` 残留条目 ⇒ 阶段单例仍拦；③ 非 delegate 会话（owner 未命中占槽条目）⇒ 阶段单例仍拦。 —— 已勾选：`test_rddf_session_concurrency.py::TestStageSingletonYieldToSlot` 6 例（让位 / idle 残留仍拦 / 非占槽会话仍拦 / 别工作树仍拦 / pair 缺失 fail-open / ADR 字面双条件）
- [x] **V-6** 投影映射三例可复现：治理面 outcome 为 `succeeded` / `unverified` / `blocked` 时，工作流状态分别为 `completed` / `completed` + `end_reason=unverified` / `failed` + `end_reason=blocked:*`。 —— 已勾选：`project_outcome_to_state` + `latest_delegate_outcome` 单测 + bats V-6 四例（含 ledger 缺失维持本地 reason）
- [x] **V-7** `execution_scope == "delegate"` 的记录超过其 kind 心跳阈值后仍不转 `orphaned`；`execution_scope == "local"` 的记录照常超时转 `orphaned`。 —— 已勾选：`check_heartbeat_timeouts` 过滤 `execution_scope=delegate` 三例（不转 orphaned / readonly 不报 / local 照常超时）
- [x] **V-8** 准入判定路径不读取 `events.jsonl`；事件流仍照常产出（派生流不丢）。 —— 已勾选：准入路径 grep 无 `events` 引用；hook 仍写 `phase_started`/`phase_completed`（`test_workflow_synthesizer_events.py` 18 passed）
- [x] **V-9** `docs/architecture/multi-session.md` 含四类术语表：四类限定词（platform session / backend session / workflow session / boot brief）各命中 ≥1；本次触及的文档中不再出现不带限定词却指代具体实体的 "session"（**人工复核项**）。 —— 部分勾选：四类限定词 8 处命中 + events.jsonl 有意不对称声明在位（`docs/architecture/multi-session.md`）；**人工复核仅覆盖本 change 触及的文档** ⇒ 全仓逐句复核另见 `sync-session-field-rename-propagation`
- [x] **V-10** 改名后：skill 目录、manifest、README 树、INSTALL 表一致，无残留指向旧名的悬空引用；排除集 = `.rddf/reviews/**` 与 `openspec/changes/archive/**`（不改）；`docs/migration/` 有迁移说明；`rddf-session` 的目录名与 skill 名未被改动。 —— 已实施：change-2 `rename-rdd-session-bootstrap-to-boot-brief`（归档 2026-12-04，实跑 `tests/integration/test_rdd_boot_brief_rename.bats` 9/9：目录/`name:`/`skills[]` 字母序/INSTALL+overview+README/迁移说明/安装布局含旧名 broken symlink 清理；`skills/rddf-session/` 未动）；**残留旧名的分类**（逐条）见该 change 的 `design.md` §2 —— 命中只剩「已标注的历史发现记述 + 本篇决策正文 + 迁移指南的映射行/替换命令 + 该 change 的计划与测试」，**无悬空的文件路径指针**（`skills/rdd-session-bootstrap/README.md` 这类路径指针已随改名更新，含 `.rddf/improvements/rddf-layout-manifest.md` 的 backing pointer）
- [x] **V-11** `_lib/session.py` / `_lib/session_manager.py` / `_lib/session_base.py` 及其单测移除、import 契约清单同步、ADR-0010 Status 注记补齐后，全量测试无新增失败（对照 `tests/KNOWN_FAILURES.txt`）。 —— 已勾选：四模块删除（b7a8c776）+ import 契约清单/`skills/_lib` README+INDEX/`phase2_path_migrator.py` 同步 + ADR-0010 Status 注记 + `report_regression.sh` 新增失败 0

- [ ] **V-12（增补 A 落地判据 · 待实施）** `state_vector_schema.json` 的 `owner_opencode_session_id` description 含「执行体」语义且点名保留字段名；`docs/architecture/multi-session.md` 有对应术语条目；`skills/rdd-env-bootstrap/SKILL.md` 与 `skills/rddf-session/scripts/rddf_session.py` 的旧表述已改述且**公开参数名未变**。 —— 未勾选：载体 = improvement `sync-session-field-rename-propagation`（AC-1/AC-3/AC-5/AC-6）
- [ ] **V-13（增补 B 落地判据 · 待实施）** `sessions_schema.json` 顶层 `version.const == "v1"` 且其 description 指向能力谱系；`properties.version.description` 为谱系真源；`skills/rddf-session/SKILL.md`、schema description、ADR 三处指向同一表述串；`tests/unit/test_session_metrics.py` 的 const 断言改为 v1；**回归断言**：ADR-0040 与 ADR-0055 头部的修订指针行仍在位（本次已落，实施批次只需保证不被回退）。 —— 未勾选：载体 = improvement `cleanup-rddf-session-residue`（AC-4）

## References

- ADR-0017 —— rddf-session（用户视角工作流会话；本篇为其增补）
- ADR-0010 —— 多会话管理（部分实施；其 `SessionCoordinator` 已成僵尸层）
- ADR-0055 / ADR-0063 —— events 总线与其保留决策（Decision 4 的事件流定位依据）
- ADR-0060 —— ADR 形态契约与门禁（行数预算、必备章节、备选表结论列）
- ADR-0051 —— skill `description` 字段约定（Decision 6 的改名须同步 `description`）
- 治理仓 `lib/delegate-core.ts` —— pair.json / 槽位 / role_class 真源（`canonicalRoot` / `slotOccupants` / `SLOT_OCCUPYING` / `slotHolder` / `readPairs` / `registerSession`）
- 治理仓 `docs/MULTI-AGENT-DESIGN.md` —— 多 agent / 多角色现状（术语同步待另案）

## 增补（2026-12-15 · architect 裁决）

> 依据：improvement `sync-session-field-rename-propagation`（AC-2）与 `cleanup-rddf-session-residue`（AC-4）的「前置：architect 裁决」。两问均属本篇 Decision 域的未闭环面（Decision 5 只闭环了 `sessions.json` 数据面）。
> 审稿记录（轮次与 finding 处置）见 `.rddf/reviews/ADR-0064-amendment-review.md`（不写在本篇正文）。

### 增补 A —— `state_vector_schema.json` 的 `owner_opencode_session_id`：**保留字段名（有意的范围裁剪）+ description 固定语义**

**裁决：不改字段名。** 保留 `owner_opencode_session_id`，语义由 schema description 固定为「**执行体**的 OpenCode 会话 id」（与 `sessions.json` 的 `execution_session_id` 同义）。这是**有意的范围裁剪**，**不是**「与 events 侧同族」—— events 侧的三条理由（可重建派生流 / 历史事件键已固化 / 活写者）在本 schema 上一条都不成立。

**取证分级**（已证事实 vs 未证假设）：

- **已证事实**：该字段在本仓**既无读者也无写者**（`_lib/core/state_vector.py` 的 `create_default()` 只建 `active_sessions: []`；全仓无读/写该字段的代码路径）；本仓**也没有 state_vector 数据文件**（真实路径 `.rddf/state/state-vector.json`，`_lib/core/defaults.py:67`；`.rddf/state/` 下无该文件），唯一校验入口 `StateVector.load` 对缺失文件直接返回 default，doctor 的 `state_vector.json` 映射键（`state_schema_check.py:29`）与真实文件名不匹配 ⇒ 校验路径在本仓是死的。
- **未证假设**：spoke 仓可能存在含该字段的 state_vector 存量数据（不可取证）⇒ 保守不动字段名。
⇒ 本仓改名零破坏面，但正名收益也为零（无读者/写者 ⇒ 无消费者可验证；且该记录整体是 ADR-0010 v2.1 遗留形态：`id` / `status` / `label` / `rddf_session_id`，单改一个字段名不带来内部连贯）。保留旧名 + 修 description 是成本最低的解；真正的正名属后续 change。

**已知错处（实施时勿照抄）**：improvement `sync-session-field-rename-propagation.md` 把容器写成 `session_management.sessions[]`；schema 实际是 **`session_management.active_sessions[]`**（容器 `state_vector_schema.json:104`，字段本体 `:120`）。**revisit 触发条件（必须登记）**：一旦该 schema 出现**写者或读者**，重开本裁决；届时须同批为 `active_sessions[]` 条目补 `front_session_id` / `owner_source` / `execution_scope` 三字段（现 `additionalProperties: false` 装不下 Decision 5 的四字段记录）。

**实施判据**（由 `sync-session-field-rename-propagation` 落地）：

1. `state_vector_schema.json` 该字段 description 写明：值为**执行体** OpenCode 会话 id（与 `sessions.json` 的 `execution_session_id` 同义）、字段名保留，并指向本增补；
2. `docs/architecture/multi-session.md` 的术语表（或「字段名不对称」段旁）新增条目点名该字段；
3. `skills/rdd-env-bootstrap/SKILL.md` 与 `skills/rddf-session/scripts/rddf_session.py` 的旧表述按目标措辞改述：「`owner_opencode_session_id` 是**公开参数名**（保留以免破坏调用方，per `_commands.py:204`），其语义 = **执行体** OpenCode 会话 id」；**不得改** `rddf_session.py` 的公开参数名（AC-6 白名单）；
4. 不改字段名、不迁移 state_vector 存量数据、不复刻读时归一化（无读路径 ⇒ 无落点）；另注：该 schema 的 `properties.version.const = "2.0"` 是第三套编号，勿与 `sessions_schema.json` 的谱系混读。

### 增补 B —— `sessions_schema.json` 版本谱系：**顶层 `version.const` 是 schema 元数据基线（恒 `v1`）；能力谱系真源 = `properties.version.description`**

**裁决（约定选择，非勘误）**：

- **能力谱系**唯一真源 = `sessions_schema.json` 的 `properties.version.description`。其完整字符串是「三处一致」的判据串（逐字）：
  `Schema version. v1 original; v2 adds optional sub_phase and workflow_group fields; v3 adds stage_guide kind, guide-orchestrator intent, and goal.last_seen_offset (per feat-guide-orchestrator-session-event-bus); v4 adds stage_builder/verify/quick kinds and rdd-arch/planner/builder/verifier/quick intents (per complete-guide-orchestrator-flow Step A.1 / D6).`
- **顶层 `version.const` 的语义 = schema 元数据基线，恒 `"v1"`**（与其余 34/35 个 schema 一致；依据 = 归档 change `fix-schema-version-field` D3「所有 schema const 固定为 v1」；ADR-0016 不是该约定的出处 —— 它的 `:146` bump 条款针对 **handoff 载荷版本**，与本轴同向且不冲突）。
  - ⇒ **`sessions_schema.json` 的 `version.const` 从 `v3` 回退为 `v1`**；顶层 `version.description` 改为「schema metadata baseline per `fix-schema-version-field`（恒 v1）；能力谱系见 `properties.version.description`」。
  - **本增补修订 ADR-0040 的版本声明**（其**决策内容不变**）：ADR-0040（已采纳 2026-09-01）Decision 写「`sessions_schema.json` 从 v2 升级到 v3, 在 `$defs.Session.properties` 加 `metrics` 字段」，其实现 `e6b95a1b` 把顶层 `version.const` 从 `v1` 改成 `v3`（并同步 `tests/unit/test_session_metrics.py` 的 `const == "v3"` 断言）。按本增补：`metrics` 仍是合法的 opt-in 字段（`additionalProperties` 与向后兼容声明不变），但**版本升级不由顶层 `version.const` 表达**；ADR-0040 的版本声明按本增补改写，ADR-0040 文件头部加一行修订指针。
  - **为何不是「保持 v3」**：**v3 实际指向 metrics**（ADR-0040 先落地，`e6b95a1b` 2026-09-01 改顶层 `version.const` v1→v3），而**另一次 v2→v3 声称**来自 `feat-guide-orchestrator-session-event-bus`（design:9/279「v2 → v3 升级」；其**已签批决策记录 ADR-0055:14**（v2 修订摘要表第 2 行）写「schema v2 → v3」，并记「ADR-0040 声称的 v3 metrics 未落地」—— 那是**当时的事实错误**，metrics 已于三周前的 `e6b95a1b` 落地）⇒ 同一个 `v3` 被两次声称占用，所指不可分辨。保留它 = 留一个只由其自身否认的谱系解释。**本次是约定选择**（把两轴分开），**不否证**任何一份归档记录或 ADR-0040 的字段决策。
  - **为何不是「升 v4」**：决定性理由 = 会把两轴重新耦合（下次谱系 +1 又要同步两个数字）；连带成本 = `tests/unit/test_schema_version_field.py:29` 的器白名单 `{v1,v2,v3}` 对全 schema parametrize，v4 直接红（该白名单本就是为容纳 sessions 的 v3 而放宽的）。**回退 v1 的成本** = `tests/unit/test_session_metrics.py::test_schema_version_is_v3` 钉死了 const=="v3" ⇒ 同批把该断言改为 `v1`（它 pin 的是漂移本身）。
- **`metrics` 的谱系归属（条件式，由 `cleanup-rddf-session-residue` AC-3 出口决定）**：
  - 默认出口（**删除** `metrics` 属性 —— 全仓无生产者）⇒ 其 description 的误引随属性一并消失，谱系串无需收录 metrics，同时须同批改 `tests/unit/test_no_stale_dup_layer.py:148` 的守卫（该守卫要求 `metrics` 存在于 canonical schema）。
  - 若改为**保留** ⇒ 谱系串必须显式收录 metrics（否则 metrics 成为「无谱系归属」的能力）并同步上述守卫。**两出口都必须保证「谱系串 ↔ schema 实际字段」相符**；本增补不预判保留/删除。
- **被本裁决取代的叙述载体清单**（逐条改同一口径）：
  1. `_lib/schemas/sessions_schema.json` 顶层 `version.description`（现文「v3 = per-session metrics fields」）；
  2. 同文件 `$defs.Session.properties.metrics.description` 的「(ADR-0036, schema v3)」误引（ADR-0036 是 `project.yaml` 配置决议；metrics 不绑定版本号）→ 删该句；
  3. `skills/rddf-session/SKILL.md:306` 的「`sessions_schema.json` v1 (ADR-0017)」→ 改为指向能力谱系串 + 注明元数据 const=v1；
  4. `docs/schemas/README.md:7`（「改 schema 必须 bump `version` 字段」）与 `:124`（修改流程第 1 步）→ 改为「改**载荷结构**时更新 `properties.version.description` 的**能力谱系**（载荷 `version` 值恒 `1`，per ADR-0064 Decision 5）；顶层 `version.const` 是 schema 元数据基线，恒 `v1`，不随能力演进 bump」；
  5. `docs/schemas/README.md` 的「Version」列口径 = **载荷契约版本**（`properties.version`；该列允许在单元格里附能力谱系区间），不是顶层 metadata const；据此 **sessions 行**改为「v1–v4（能力谱系；载荷恒 1）」。⚠ 该表另有既存偏差（`ac_verdict_cache` 标 v2 而其 payload `properties.version.const = 1`；`state_vector` 标 v1 而其 payload 为 `2.0`，且路径写 `.rddf/state/.state-vector.json` 而真实路径是 `.rddf/state/state-vector.json`）⇒ **不在本增补范围内修正，登记为 follow-up**。
  6. **ADR-0055**（已采纳 + 已实施，部分被 ADR-0063 取代）的 **v2 修订摘要表第 2 行**（`:14`，其决策记录形态的「schema v2 → v3」与「ADR-0040 声称的 v3 metrics 未落地」）⇒ 属其**起草过程的修订摘要**（历史记录），按 ADR-0064 Decision 6 的同类先例**不改写正文**；但须在 ADR-0055 头部加一行指针，声明该行的版本声明已由本增补 B 修订（其**决策内容** —— `stage_guide` kind 与 events 总线 —— 不变，且 `sessions_schema.json:47` 的 `stage_guide` enum 保留 ⇒ 无功能后果）。
- **对账已存在的仓内不变量**：
  - doctor `_check_schema_version_metadata`（`state_schema_check.py:126-134`）对 `const != "v1"` 判 WARNING ⇒ 回退 v1 后与之相符（该检查当前因 `resolve_real_lib_path("schemas")` 传目录而恒不起作用 —— 已另有 backlog：doctor-state-schema-version-metadata）；
  - `tests/unit/test_schema_version_field.py` 的 `{v1,v2,v3}` 白名单无需改（v1 在内）；数据载荷 `properties.version` 保持原样（整数；代码实际写出恒 1）。
- **不做**：不改 `properties.version` 的载荷值/类型；不新造 bump 协议或迁移脚本。

#### 后果 / 代价

- **正面**：两个版本轴彻底分开（metadata 基线 vs 载荷能力谱系）⇒ 「唯一真源」不再自相矛盾；`sessions_schema.json` 与其余 34 个 schema 的 metadata const 归一；spoke 侧读 schema 时不再有两个「v3」。
- **负面 / 风险**：① ADR-0040 的版本声明被修订（其**字段决策不变**）⇒ 需要一次指针式同步（ADR-0040 头部修订行 + 本篇 Amends 行），否则后人仍会读到旧声明；② `metrics` 的谱系归属取决于 cleanup change 的出口，两出口都要求守卫同步（`test_no_stale_dup_layer.py:148`）；③ 仓内另有既存的 schema 版本叙述偏差（README 表的 Version 列 / 路径列）未在本增补修正 ⇒ 登记为 follow-up。
- **承重安全事实**：JSON Schema 的顶层 `"version"` 是**未知关键字（annotation）** —— draft 2020-12 校验器忽略它 ⇒ 回退 `const` 对存量 `sessions.json`、spoke 侧数据与任何校验路径**零影响**（唯一成本是 `tests/unit/test_session_metrics.py` 的一条断言）。这正是「回退 v1 不破数据面」的依据。
