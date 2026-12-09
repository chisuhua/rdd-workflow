# ADR-0067: rdd-quick mode (a) 的归档收口语义 —— 归档侧入口、账实一致与半完成态

> **Status**: Accepted（2026-12-09）
> **Date**: 2026-12-09
> **Author**: architect
> **Amends**: [ADR-0047](ADR-0047-rdd-quick-bypass-path.md) 的 D7（追溯：独立审计日志）、D8（零污染契约：可验证）、以及「与 `guide-ship-quick-finish` 提案的边界」表的「终点」行（**不取代** ADR-0047 其余决策；ADR-0047 同步一段指针）
> **关联**: [ADR-0048](ADR-0048-v4-stage-merge-revision.md)（mode (a) 的入口与 `openspec archive` 触发点）、[ADR-0028](ADR-0028-role-model-per-phase.md)（角色模型 / `role.boundaries`）、[ADR-0016](ADR-0016-arch-artifact-discovery-contract.md)（schema 版本治理）
> **关联 change**: `openspec/changes/archive/2026-12-09-fix-rdd-quick-closeout-gaps/`（2026-12-09 归档；AC 映射见 Verification 章）
> **审稿报告**: `.rddf/reviews/adr-0067-quick-mode-a-closeout.md`

## 背景

### 缺口（实测，2026-12-08）

ADR-0048 §Decision 3b 让 mode (a)（从 rdd-builder P0 派发）在 quick 完成后直接 `openspec archive <change> --yes`（跳过 builder P1–P3）。但**归档侧的收口只挂在 `_lib/archive.sh::archive_change` 上**，而 mode (a) 走的是裸 `openspec archive`，**绕过**整个 `archive_change`。

后果实测（`fix-rdd-quick-ac-bridge`，mode (a)）：

| 记账面 | 期望 | mode (a) 实测 |
|---|---|---|
| `iteration.json` 条目 | `status=archived` + `archive_commit_sha` | 停在 `proposed`（归档后需人手补） |
| `.planner-handoff.json` | `awaiting_builder` / `proposals_ready` 均移除 | 残留（归档后仍把该 change 当待办） |
| builder-handoff | `dispatch_quick_outcome` ∈ `completed\|escalated\|unverified` | **全仓无写入方**（`_lib/builder_handoff.py:117-123` 校验存在，无人调用） |
| `iteration.json::plan_path` | 指向实际存在的计划文件 | 指向 `.rddf/plans/<change>.md`，而 quick 的计划是 `quick-<change>.md` ⇒ 悬空指针 |

同样的缺口在 `fix-arch-version-consumer-drift`（更早一次 mode (a)）上已复现过一次 —— 两次都是**人手补收口**，说明这不是偶发。

### 为什么现在

`fix-rdd-quick-closeout-gaps`（当时是 backlog）要收口 mode (a) 的 iteration / planner-handoff / builder-handoff 三处僵尸条目，但其实现前提是「mode (a) 归档后应当如何收口」有权威定义 —— 而 ADR-0047 的 D7/D8 与 ADR-0048 §Decision 3b 在这一点上**字面相反**（D7 说 quick 不接入 `iteration.json`；§3b 让 mode (a) 走归档）。该 change 当时因此无法立项（2026-12-09 已立项、实施、归档）。

### 三个边界事实（避免把问题定错位置）

1. **mode (a) 的 change 可能从未登记进 `iteration.json`** —— 只有 P0 **case 1**（approve）注册 iteration（`skills/rdd-builder/scripts/phase0_approval.sh:421-478`）；**case 5**（dispatch-quick，`:497-597`）不注册。所以「收口 = 更新既有条目」不总成立，需要覆盖「条目不存在 ⇒ 从磁盘事实补登记」的情形（归档侧 `force_mark_archived` 已有此 fallback，`_lib/iteration/post_archive.py:244-262`）。
2. **`plan_path` 由归档侧写死** —— `_lib/iteration/post_archive.py:323-325` 固定写 `.rddf/plans/<name>.md`，且仅在字段缺失时写（既有条目不被覆盖）。quick 的计划文件是 `quick-<name>.md` ⇒ 要指向真实文件，**必须**让归档侧写入函数接受参数，不能由调用方事后直接改 JSON。
3. **半完成态（归档成功、记账失败）在现有数据结构里无处安放** —— 审计 schema 的 `outcome` 枚举是 `completed|escalated|unverified` 且 `additionalProperties: false`（`_lib/schemas/quick_history_schema.json:63-75`）；`cleanup_context.sh --reason` 只接受两值（`skills/rdd-quick/scripts/cleanup_context.sh:43-46`）。而 spec 要求「每次执行恰好写一行」（`openspec/specs/add-rdd-quick-skill/spec.md`）。

## Decision

**mode (a) 的收口归归档侧，入口落在归档侧目录；「完成」是「归档 + 记账收口」两段；半完成态必须有持久表示。**

### Decision 1 — 收口归归档侧，入口不落在 quick 的 skill 目录

- mode (a) 的记账收口由**归档侧**执行。归档侧提供一个**专用收口入口**（落点：`_lib/` 侧，如 `_lib/quick_closeout.sh` 或等价的 `rddf` 子命令 —— **不在** `skills/rdd-quick/` 下），由 quick 的 mode (a) P4 **调用**它。
- **quick 侧不写任何四阶段状态文件**：入口在归档侧目录 ⇒「谁写」的归属落在归档侧 ⇒ ADR-0047 D7 的字面（quick 自身不写四阶段记账）与 `skills/rdd-quick/SKILL.md` 的 `role.boundaries.not_owns`（`.rddf/state/iteration.json` 等）**均不被触碰**。
- 该入口**复用**归档侧既有实现（`mark_iteration_archived` / `prune_planner_handoff_change`），**不改** `_lib/archive.sh` 的字节 ⇒ **ADR-0047 D8 的四个 sha256 锁不变**。
- **归属的可机验判据**：`skills/rdd-quick/**` 内不存在写 `iteration.json` / `.planner-handoff.json` / `builder/<change>.json` 的代码 —— quick 只调归档侧入口。

> **为什么不能用「quick 改 role.boundaries.owns」**：v2.1 给 quick 加 tasks.md 写权限时确实同步改了 `owns`（`skills/rdd-quick/SKILL.md:32`），先例存在。但那条路的代价是 quick 变成四阶段记账的**第二个写入者** —— 记账语义一旦有两处实现，归档侧与 quick 侧就会分叉。入口落在归档侧是更小的一步。

### Decision 2 — mode (a) 的「完成」是二段，不是一段

完成 = ① `openspec archive` 成功 **且** ② 归档侧记账收口成功。

- 裸 `openspec archive` 返回 0 只完成前半段；后半段失败时**必须**显式报失败（不得打印成功）。
- 收口入口**幂等可重入**（重跑只补记账，不重复归档）。
- 收口后账本与磁盘一致 —— 无论该 change 此前是否已登记进 `iteration.json`（未登记时沿用归档侧既有 fallback 从磁盘事实补登记）。

### Decision 3 — mode (b) 不变

mode (b)（guide 旁路直调）不产生 openspec change ⇒ 无归档 ⇒ 无记账对象 ⇒ ADR-0047 D7 全字面适用。

### Decision 4 — mode 判定：三个来源 + 逃生阀

收口前必须判定本次是 mode (a) 还是 mode (b)。判定依据按优先级取**第一个可得**者：

1. `.rddf/state/rdd-quick-context.json` 存在 ⇒ mode (a)（`from_builder: true`）。**不得只依赖它** —— `cleanup_context.sh` 会删它，收口若排在 cleanup 之后就永远判成 mode (b)。
2. `.rddf/state/builder/<change>.json::approval_status == "dispatched_to_quick"` ⇒ mode (a)（ADR-0048 §Decision 3b 写就，`_lib/builder_handoff.py:57` 枚举含该值）。该来源**持久**（不随 cleanup 消失），是 mode (a) 的**权威兜底**。
3. 磁盘事实：`.rddf/plans/quick-<change>.md` 存在 **且** `openspec/changes/archive/*-<change>/` 存在 ⇒ mode (a)（已归档 ⇒ 必须补记账）。此来源与归档侧 `force_mark_archived` 的「磁盘事实为准」同源。
4. 以上皆缺 ⇒ 按 mode (b) 处理并**告警**（保守方向：宁可不收口，也不误改四阶段账）。

**逃生阀**：收口入口提供显式 `--assume-mode-a` 开关 —— 当 1/2/3 三来源皆缺但操作者确知本次是 mode (a) 时可强制收口。理由：来源 2/3 都是持久证据，三者同时缺失只可能是人为删除或异常；此时静默判成 mode (b) 会永久留下本篇要消灭的僵尸条目。

**逃生阀的拒绝条件（2026-12-09 增补，change 实施期发现）**：逃生阀只用于「三来源缺失但确知是 mode (a)」，**不**用于「没有账本依据」的归档。以下三种情形一律 exit 2 且零写：change 不存在；该 change 已有 `escalated` 记录且尚未归档（仍待重做）；已归档但 `iteration.json` 无该条目**且**无 builder-handoff。理由：这三种都不是「来源缺失」而是「无法对账」—— 放行会从磁盘事实重建条目并凭空创建 builder-handoff，正是 Decision 1 要消灭的账实不符。代价：原表述「三来源皆缺可强制收口」不再无条件成立，这类归档须先补账本或说明来源。备选方案是「只告警不拒绝」（已否决：等于允许凭空造账）。回滚 = 删掉这三条守卫即可恢复原语义（无数据迁移）。验收落点 = change 的 **AC-17**。

### Decision 5 — 顺序契约

mode (a) 的**完成路径**顺序固定为：`verify → finalize（archive + 记账收口）→ append_history → cleanup_context`。

- `append_history` 落在 finalize **之后** ⇒ 审计日志的 `outcome=completed` 只在归档与记账都成功时出现。
- `cleanup_context` 最后跑 ⇒ mode 判定所需的 context 在判定时点仍在。
- **升级路径**（escalated / unverified）**不跑 finalize**：change 未归档 ⇒ 账本保持该 change 可执行（`iteration.json` 条目不被标 archived），否则一次失败的 quick 会把一个仍待重做的 change 永久标成已归档。

### Decision 6 — 半完成态必须有持久表示，不得静默

「归档成功、记账失败」是真实可达的状态（记账写盘失败、锁竞争、磁盘满）。它必须有持久表示：

- **表示**：审计日志写 `outcome=unverified` + `verdict_summary.fail ≥ 1`（`unverified` 的既有语义即「结果不确定」，见 `skills/rdd-quick/SKILL.md` 的 P3 跳过分支），**不**写 `completed`（归档已成功但记账未成功 ⇒ 写 completed 是说谎）。
- **不新增 outcome 值**：`quick_history_schema.json` 的 `outcome` 枚举为三值且 `additionalProperties: false` ⇒ 加值需要 schema v2 + 版本迁移流（ADR-0016）。本篇**不**为此升 schema —— 用既有三值的组合表达，避免为一次失败态付出 schema 迁移代价。
- **每次执行仍恰好写一行**（spec「Each execution MUST append exactly one JSONL line」）—— 半完成态**也写一行**（`unverified`），不是不写。不写会让这次执行零留痕，反而不可追。
- `cleanup_context.sh --reason` 需接受第三个值（`unverified`）。
- **本决策的判据不得建立在「审计日志每行都合 schema」之上** —— `cleanup_context.sh:63-64` 现会追加一行 `{"event": "context_cleanup", ...}`，该行缺 schema 必填字段且 `additionalProperties: false` 会拒绝它（既存缺陷，见「待同步的契约面」末行）。判据只能针对 `append_history.py` 写入的条目。

### Decision 7 — `plan_path` 由归档侧入口带参数写入

- quick 的计划文件是 `.rddf/plans/quick-<change>.md`；mode (a) 收口后 `iteration.json` 的 `plan_path` 必须指向它，不得沿用归档侧对常规 change 的 `.rddf/plans/<change>.md` 约定（否则 dashboard 对不存在的文件显示 ✅）。
- 实现约束：**`plan_path` 由归档侧收口入口以参数形式传给归档侧既有写入函数**（`sync_iteration_after_archive` / `force_mark_archived` 增可选 `plan_path` 参数，**缺省行为不变** ⇒ 四阶段路径的既有语义与既有测试不受影响）。
- **不由 quick 直接写 `iteration.json`** —— 否则 Decision 1 的归属前提被破。
- 该改动**不触碰** `_lib/archive.sh` ⇒ ADR-0047 D8 锁不变。

### Decision 8 — `dispatch_quick_outcome` 的写入方补齐

该字段（`.rddf/state/builder/<change>.json`）的值域已在 `_lib/builder_handoff.py:117-123` 定义并校验，但**全仓无写入方** ⇒ builder handoff 永远停在 `dispatched_to_quick`。

- 唯一写入方 = **Decision 1 的归档侧收口入口**（与 `docs/architecture/v4-pipeline-data-flow.md:466-468` 的「rdd-builder (orchestrator) writes」同一口径 —— orchestrator 即收口入口的调用方）。
- **不由 builder P0 写**：P0 与收口入口成为两个写入者，值域冲突时无法裁决。
- 值与 Decision 2/6 联动：记账收口成功 ⇒ `completed`；半完成（归档成功、记账失败）⇒ `unverified`；升级路径 ⇒ `escalated` / `unverified`。

### Decision 9 — mode (a) 对归档侧步骤的取舍，逐项表态

mode (a) 走裸 `openspec archive`，绕过了 `archive_change` 的多个步骤。收口入口**必须**逐项决定「复用 / 有意跳过」，不得默认继承：

| 归档侧步骤 | mode (a) 的处置 | 理由 |
|---|---|---|
| `archive_spec_preflight`（`_lib/archive.sh:1195`；delta 场景重名 + ADDED 同名 + 目标 spec 备份） | **必须复用** | mode (a) 的 change 同样带 delta；不预检 ⇒ 重名场景静默矛盾，且目标 spec 无备份（`openspec/specs/**` 入库，无法 revert） |
| `archive_gate_check`（`:699`；verifier contract + tasks.md 存在 + 二次归档守卫 + improvement 文件存在性） | **部分复用**：二次归档守卫（`:736-752`）必须保留；verifier contract 门（`:715-719`）由 quick 自身的 P3 verdict 替代（quick 不走 rdd-verifier，无 verdict cache）；tasks.md 存在门由 quick 的 `generate_tasks_md.py` 满足 | 三门各自有 mode (a) 的等价物，但**二次归档守卫无等价物** ⇒ 必须复用，否则「归档成功但记账失败」的重跑会产出第二个归档目录 |
| `post_archive_cleanup`（`:1329`；`improvement-approved.md` 同步 + stale suggestions 清扫 + plan 文件清理） | **必须复用** | `sweep_implemented_proposals` 的「Path 1：archive 目录匹配 ⇒ 移到『已实施』段」正依赖它；不跑 ⇒ mode (a) 的 improvement 永远停在「已批准」段（实测：`fix-rdd-quick-ac-bridge` 与 `fix-arch-version-consumer-drift` 归档后仍列在「已批准提案」段） |
| `commit_archive_moves`（`:1376`；tracked=true 时提交归档三件套） | **必须复用** | 不跑 ⇒ tracked=true 项目里 `openspec/specs/` 的 delta 结果不入库，`archive_commit_sha` 也会取到实现提交而非归档提交（与 Decision 2 的语义分叉） |
| `close_issues_for_change_hook`（`:1364`；关闭关联 GitHub issue，ADR-0027 change-b） | **必须复用** | 属**记账面**（issue 状态与归档事实对齐）；跳过 ⇒ 已归档的 change 的 issue 永远开着 |
| `collect_l2_count_wrapper`（`:1390`；经 `_lib/iteration/l2.py:10-12` 写 `iteration.json` 的 `l2_violation_count_after` / `l2_violation_kind`） | **必须复用，且必须与该 change 的记账收口（Decision 2 的 ②）同批执行** | 它**直接写 `iteration.json`** ⇒ 跳过会让 mode (a) 的 iteration 条目比四阶段路径少两个字段；若与收口分开执行，两次写盘的顺序会决定最终值（后者胜）⇒ 必须同批 |
| `check_tasks_completion`（`:1387`；tasks.md < 100% 时告警，`STRICT_TASKS_GATE=yes` 时阻断） | **必须复用** | quick 的 tasks.md 是 `generate_tasks_md.py` 生成的骨架（全 `[x]`），该门恒通过 ⇒ 复用的成本为零；跳过则 mode (a) 与四阶段路径的门集不一致 |
| tasks.md sidecar（`:1397-1408`；快照原 tasks.md 到 `.archived-snapshot` + 换成 archived-skeleton） | **必须复用** | 依赖 `mark_iteration_archived` 之后的原始 `[x]` 计数（注释 `:1395-1396` 明写）；不复用 ⇒ 归档后的 tasks.md 与 iteration 的 `tasks_done/tasks_total` 无对账源 |
| `reflect_engine(ship)`（`:1417-1442`；`SKIP_WORKFLOW_REFLECTION=1` 可关） | **复用（非阻断）** | 失败永不影响归档结果（`:1418-1419`），且是 issue 提案的入口 ⇒ 跳过纯属丢能力 |
| `git commit --amend`（`:1451-1453`；把 `_lib/post_archive_cleanup.sh` 的清场 stage 进归档提交） | **必须复用，且必须排在 `post_archive_cleanup` 之后** | 不跑 ⇒ 清场留下的暂存变更成为下一次提交的噪声（`reduce-archive-commit-noise v2.2.4+` 的原始动机）；顺序反了则 amend 的是清场前的提交 |
| `cleanup_worktree_and_branch`（`:1320`/`:1371`，两分支各一处） | **有意跳过** | mode (a) 无 worktree（ADR-0047 D2/D8 立场） |
| `check_worktree_commits`（`:1334`） | **有意跳过** | 无分支可比较 |
| `archive_premerge_check`（`:1294`） | **有意跳过** | 同上 —— 无待合并实现 |
| `switch_to_default_branch`（`:1285`/`:1345`） | **有意跳过** | mode (a) 原地执行，本就在默认分支上 |
| `merge_feature_branch`（`:1350`） | **有意跳过** | 同上 |
| `verify_merge_result`（`:1357`） | **有意跳过** | 同上 |
| `sync_worktree_artifacts`（`:1308`，仅 `wt_path` 非空时） | **有意跳过** | 前提（worktree）在 mode (a) 下不成立；change artifacts 就在当前树 |
| `openspec archive`（`:1312`/`:1358`） | **quick 自身调用** | 这是 mode (a) 的归档动作本身（ADR-0048 §3b）；收口入口在它**之后**执行记账 |
| `mark_iteration_archived`（`:1321`/`:1381`） | **必须复用**（收口入口直调；plan_path 需带参数，见 Decision 7） | 这是「账实一致」的核心；`_lib/archive.sh:1553-1554` 的 python 桥只传 sha ⇒ plan_path 必须由收口入口直调 `sync_iteration_after_archive` / `force_mark_archived` |
| `prune_planner_handoff_change`（`:1322`/`:1382`） | **必须复用** | `.planner-handoff.json` 的两个名单必须同批剪枝（`prune_change_from_handoff` 的契约是不允许半剪枝） |

> 上表覆盖 `archive_change`（`_lib/archive.sh:1258-1460`）两分支的全部**有副作用的步骤**（18 处调用点）—— 判据是「逐个调用点可点数」，不靠「看起来够了」。四个只读取值的辅助（`wt_path_for_branch` / `find_default_branch` / `main_repo_root` / `project_yaml_get`）无副作用，不需表态。实施时若 `archive_change` 新增步骤，本表需同步（列入 Verification 的回归项）。

**唯一逃生口与「不继承」（2026-12-09 增补，change 实施期发现）**：收口**不继承**既有的 `SKIP_POST_ARCHIVE_CLEANUP` / `SKIP_ARCHIVE_AUTO_COMMIT` / `SKIP_TASKS_GATE` / `FORCE_ARCHIVE_INCOMPLETE` / `SKIP_WORKFLOW_REFLECTION` —— 否则「必须复用」可被调用方环境变量静默绕过，AC 仍绿而账本没动，与本篇主题正面冲突。唯一的跳过通道是新变量 `RDDF_QUICK_CLOSEOUT_SKIP=<step>`，取值是**闭集步骤名**（`preflight gate archive commit iteration prune-handoff l2 cleanup improvement-status outcome`），未知名 ⇒ exit 2；每跳过一个都写审计（stderr + `.rddf/state/.quick-closeout-audit.jsonl`）。代价：该变量可以跳过上表标「必须复用」的步骤（含 `cleanup` / `iteration`），此时 `completed` 只覆盖**实际跑过**的步骤，审计文件是唯一追溯线索。备选方案是「完全不给逃生口」（已否决：某步有 bug 时收口永久卡死）。回滚 = 忽略该变量即回到「无逃生口」语义（审计文件可保留）。验收落点 = change 的 **AC-19**。

### Decision 10 — `sessions.json` 显式豁免

ADR-0047 D7 列的三个文件里，`sessions.json` **不**属 quick 的记账面：它是 rddf-session 层由**强制的 Stage 1 hook**（`skills/rdd-quick/SKILL.md` 的 Stage 1 Hook 段 → `skills/rddf-session/scripts/rddf_session_hooks.sh:412-427` 写 `sessions.json`）产生的，与 quick 的四阶段记账无关。

因此 mode (b) 的「零写」判据**不含** `sessions.json`（豁免），只含 `iteration.json` 的 `changes[]` 无新增、`roadmap-state.json` 逐字节不变、`.rddf/wt/` 无新增。

`roadmap-state.json` 与 `.rddf/wt/` 在 mode (a) 下同样**无需处理**（前者由 propose 路径写，quick 原地执行不写；后者 mode (a) 无 worktree）—— 此处显式表态，以免后人重复怀疑。

## 备选方案

| 选项 | 结论 | 理由 |
|---|---|---|
| **A. 归档侧专用收口入口（落 `_lib/` 侧，复用既有实现）** | ✅ 采纳 | 归属落在归档侧 ⇒ D7 字面与 quick 的 `not_owns` 都不破；记账语义与四阶段路径同源（单一实现）；不动 `_lib/archive.sh` ⇒ D8 锁不变；quick 侧只调一个入口 |
| B. quick 自己写 `iteration.json` / planner-handoff / builder-handoff | ❌ 否决 | 直接违反 D7 的字面与 quick 的 `role.boundaries.not_owns`（`skills/rdd-quick/SKILL.md` frontmatter 明列 `.rddf/state/iteration.json`）；且会与归档侧形成两套记账实现 |
| C. builder P0 根本不把 quick change 写进 iteration | ❌ 否决 | case 5 走的是**跳过 case 1** 的路径（case 5 不注册 iteration，`phase0_approval.sh:497-597`）；「事后不写回账本」⇒ 账本永远与磁盘不一致；且会让「quick 跑了」在 `rddf status` 视图里彻底不可见，代价高于收益 |
| D. 保持现状（收口靠人手） | ❌ 否决 | 已实测复现两次（`fix-arch-version-consumer-drift` / `fix-rdd-quick-ac-bridge`）；人手收口在真实使用中必然遗漏 |
| E. 归档侧新增**通用**入口（`rddf archive --quick` 之类），复用 `archive_change` 全流程 | ❌ 否决 | `archive_change` 的 worktree/branch 前提（`:1264-1272`）在 mode (a) 下不成立（无 worktree ⇒ 直接 `❌ 找不到 worktree for $branch`）；为 quick 改 `archive_change` 的分支语义会污染四阶段主路径 |
| F. builder orchestrator 在 quick 返回后单独执行收口 | ❌ 否决 | 与 A 同为「收口在归档侧」，但**多一个写入者**：quick 的 P4 与 orchestrator 都可能写账本，冲突时无法裁决；且 quick 与 orchestrator 之间无原子边界 |

## Consequences

### 正面

- mode (a) 归档后，四阶段账本与磁盘一致；`iteration.json` / planner-handoff 不再留僵尸。
- `dispatch_quick_outcome` 从「无写入方」变为有写入方。
- `plan_path` 指向真实文件 ⇒ dashboard 不再对不存在的文件显示 ✅。
- mode (a) 的 improvement 能被移到「已实施」段（`post_archive_cleanup` 生效）。
- ADR-0047 D7 / D8 的字面**不被触碰** ⇒ 零污染契约与角色边界都不破。

### 负面

- 归档侧新增一个收口入口（含 mode 判定与 Decision 9 的步骤取舍）。
- `post_archive.py` 的 `plan_path` 需参数化（缺省行为不变）。
- `cleanup_context.sh --reason` 需接受第三值。
- quick 的 SKILL.md 需改写三处自相矛盾的硬约束（见下）。

### 风险

- 若收口被实现成「quick 直接改 JSON」而不是调用归档侧入口，则 D7 + quick 的 `not_owns` 同时被破 ⇒ 判据必须能机验（V-10）。
- 半完成态用 `unverified` 表达，与「跳过验证」的既有语义共用一个值 ⇒ 读审计日志时须结合 `verdict_summary.fail` 区分。缓解：`verdict_summary.fail ≥ 1` 是本篇定义的区分条件。

### 回滚

本篇是**纯增补**且不触碰任何既有字节（`_lib/archive.sh` 四锁不变、ADR-0047 正文不改），故回滚路径是分层的：

1. **实施前的回滚（本篇层面）**：把 ADR-0067 的 Status 改为 `Rejected`，移除 ADR-0047 的三处指针与 README 的索引行 —— 回到「mode (a) 收口未定义」的现状（即选项 D），四阶段路径完全不受影响。
2. **实施后的回滚（change 层面）**：收口入口是**新增文件**（`_lib/` 侧）+ 一个**可选参数**（`sync_iteration_after_archive` / `force_mark_archived` 的 `plan_path`，缺省行为不变）+ 一个**新枚举值**（`cleanup_context --reason unverified`）。三者互不依赖 ⇒ 可单独回退：删掉入口文件即回到「mode (a) 无收口」；`plan_path` 参数不传即回到既有约定；`unverified` 不接受即回到两值。**不需要数据迁移**（Decision 6 已排除 schema 升版）。

## 待同步的契约面（本篇定口径，实施时逐项改）

| 契约面 | 现状冲突 | 本篇要求 |
|---|---|---|
| `openspec/specs/add-rdd-quick-skill/spec.md` 的 Requirement「zero pollution of the four-stage path」 | Scenario「four-stage state files are not written」要求 `iteration.json` 逐字节不变 ⇒ 与 mode (a) 的收口直接矛盾 | **MODIFIED**（按 mode 分治）：mode (b) 保持不变；mode (a) 改为「**除该 change 自身的归档收口外**不变」；`sessions.json` 依 Decision 10 豁免 |
| `skills/rdd-quick/SKILL.md` 的 Hard Constraints 段（自称 "verbatim, never violate"）+ P2 段 | `:343` MUST NOT create `openspec/changes/<name>/`、`:345` MUST NOT invoke `openspec archive`、`:347` MUST NOT read proposal.md for AC、`:253`（P2「NEVER invoke `openspec archive`」）—— 与 `:103`/`:107-124`/`:143` 的 mode (a) 归档动作、tasks.md 生成、proposal.md AC 追加段**正面冲突** | 改为按 mode 分治（mode (b) 保留原约束；mode (a) 走本篇口径），并同步 `:101-105` 的 Exit 段与 `:253` 的 P2 约束 |
| `docs/architecture/v4-pipeline-data-flow.md` | `:466-468`（orchestrator 写 `dispatch_quick_outcome`）、`:600`（quick P4 → builder P0 写该字段）、`:601`（quick P4 → openspec archive）三处互斥 | 统一为 Decision 8 的口径：唯一写入方 = 归档侧收口入口 |
| `skills/rdd-quick/scripts/cleanup_context.sh` | `--reason` 只接受 `completed|escalated`；且追加的 `{"event": "context_cleanup"}` 行不合审计 schema（缺必填字段 + `additionalProperties: false`） | 增第三值 `unverified`；审计日志的非 schema 行属**既存缺陷**，另案登记 —— 本篇不得依赖「审计日志每行都合 schema」作为判据 |

## Verification（可勾选验收判据）

> 前瞻判据。**AC 映射已于 2026-12-09（change 归档后）回填**，逐项标注关系（V-1 / V-8 / V-11 / V-12 与对应 AC 存在措辞或判据差异，不做「一一对应」的笼统声称）：

| 判据 | change AC | 关系 | 差异要点 |
|---|---|---|---|
| V-1 | AC-1 | 细化 | tracked=false 从「不写该字段」细化为「不新增、不覆盖」（保留既有历史值）；语义相容，措辞更严 |
| V-2 … V-7 | AC-2 … AC-7 | 等价 | 判据原文一致 |
| V-8 | AC-8 | 判据替换 | 弃用「二次归档守卫」作幂等判据（该守卫默认 warn-only，`_lib/archive.sh:744-751`），改用 archive 调用计数 + 归档目录数 + `iteration.json` mtime |
| V-9 … V-10 | AC-9 … AC-10 | 等价 | 判据原文一致 |
| V-11 | AC-11 | 拆分 | AC-11 只逐点断言 5 个 shell 入口 + 3 个 python 入口；`commit_archive_moves` 的 amend 顺序、issue hook、tasks sidecar 在 AC 层**无独立落点**，仍以 Decision 9 表为验收依据 |
| V-12 | AC-12 | 扩展 | V-12 只要求索引迁移；AC-12 追加要求写回 improvement 文件自身的 `状态:` |
| — | AC-13 … AC-21 | 派生 | 把上表判据细化为可测形态（tracked 两态 / delta 预检 / SKILL.md 断言 / 断点恢复 / 脏工作区守卫 / 双根 / 回归）。其中 **AC-17 / AC-19 触及决策**，已作为增补写入 Decision 4 / Decision 9 |

- [ ] **V-1**：mode (a) 收口后 `iteration.json` 该条目 `status=archived`；`archive_commit_sha` 按 `git.openspec_tracked` 两态取值 —— false → **不写该字段**（等价 null，归档侧 `_lib/archive.sh:1321` 传空串），true → 归档提交 sha（`:1380-1381`）。收口**不得**在 false 态下自行填 sha（否则与归档侧同名字段语义分叉）。
- [ ] **V-2**：mode (a) 收口后 `.planner-handoff.json` 的 `awaiting_builder` 与 `proposals_ready` **均**不含该 change（不允许半剪枝）。
- [ ] **V-3**：`dispatch_quick_outcome` ∈ `completed|escalated|unverified`，且**有**写入方 —— 判据形态为「调用点存在 + 写后读回值符合预期」，**不是**全仓字符串计数。
- [ ] **V-4**：mode (a) 收口后 `iteration.json::plan_path` 指向 `.rddf/plans/quick-<change>.md` 且该文件存在；**该写入由归档侧入口完成**（quick 侧无直接写 `iteration.json` 的代码）。
- [ ] **V-5**：mode (b) 收口后 —— `iteration.json` 的 `changes[]` **无新增**、`roadmap-state.json` **逐字节不变**、`.rddf/wt/` **无新增**；`.rddf/plans/` 只允许出现 `quick-<name>.md`（mode (b) 的计划文件，ADR-0047 D2 规定），无其他新增。`sessions.json` **豁免**（Decision 10：Stage 1 hook 强制写它）。
- [ ] **V-6**：ADR-0047 D8 的四个 sha256（`_lib/archive.sh` / `select_worktree.sh` / `tasks_writeback.sh` / `rdd-planner/SKILL.md::role:` 块）不变。
- [ ] **V-7**：mode 判定在 context 被删后仍生效 —— 删掉 `rdd-quick-context.json` 后重跑收口，仍按 mode (a) 判定（Decision 4 来源 2 或 3 命中）。
- [ ] **V-8**：收口幂等 —— 连跑两次，第二次**不产生第二个归档目录**、不重复剪枝；且二次归档守卫生效（Decision 9：`archive_gate_check` 的二次归档守卫被复用，第二次运行被识别为「已归档」而非新建目录）。
- [ ] **V-9**：记账失败 ⇒ 退出码非零**且**输出含固定串 `quick closeout failed:`；归档成功但记账失败 ⇒ 输出含 `partial` **且**审计日志写一行 `outcome=unverified`（不是 `completed`、不是零行）；退出码与其他非零失败可区分（约定：记账失败用退出码 3）。
- [ ] **V-10**：**归属判据** —— `skills/rdd-quick/**` 内不存在写 `iteration.json` / `.planner-handoff.json` / `.rddf/state/builder/<change>.json` 的代码；收口入口落点在归档侧目录（`_lib/` 侧）。
- [ ] **V-11**：Decision 9 表中标「必须复用」的步骤在 mode (a) 路径上被调用 —— 即 `archive_spec_preflight` / `post_archive_cleanup` / `commit_archive_moves` / `close_issues_for_change_hook` / `collect_l2_count_wrapper` / `check_tasks_completion` / `mark_iteration_archived` / `prune_planner_handoff_change` / tasks.md sidecar / `git commit --amend`（且 amend 排在 `post_archive_cleanup` 之后）；`archive_gate_check` 的二次归档守卫被调用，其余三门有 mode (a) 的等价物。**判据形态**：对 `archive_change` 的每个函数名逐个断言（可点数），不靠「看起来够了」；`collect_l2_count_wrapper` 与 iteration 收口同批执行（两次写盘的最终值不因顺序而异）。
- [ ] **V-12**：mode (a) 归档后，`.rddf/improvement-approved.md` 中该 improvement 移到「已实施」段（`post_archive_cleanup` 的 `sweep_implemented_proposals` 生效）。

## 审稿

oracle 三轮：首轮 REJECT（10 条 finding）→ 复审判 Decision 9 只覆盖 `archive_change` 的 4 / 10 步 → 补全后**第三轮 APPROVE**（逐个调用点核对：18 处有副作用步骤全覆盖；三项机械修正已随本版落地：行号真值、去掉残留占位符、收窄表尾自述）。

critic **模型不可用**（`Model unavailable: commandcode/minimax/minimax-m4`），按 `prompts/build.md` 的「审查者不可用时」降级：必备四要素 + arch 档判据摘要逐条自检，并在审查记录首行注明。**本篇未取得独立 critic 审查**，这是已知缺口。

**2026-12-09 收口复审**：oracle 首轮 REJECT（V↔AC 非一一对应 / AC-17·AC-19 触及决策 / 时态矛盾）→ 按上述处置后**复审 APPROVE**；详细 finding 与逐条处置见 `.rddf/reviews/adr-0067-quick-mode-a-closeout.md`。

逐条处置、自检明细与遗留清扫见 `.rddf/reviews/adr-0067-quick-mode-a-closeout.md`。

## 参考

- 上游 improvement：`.rddf/improvements/fix-rdd-quick-closeout-gaps.md`（已归档，`openspec/changes/archive/2026-12-09-fix-rdd-quick-closeout-gaps/`）
- 相关 ADR：ADR-0016（schema 版本治理）/ ADR-0028（角色模型）/ ADR-0047（rdd-quick bypass path）/ ADR-0048（v4 stage-merge 修订）
- 实测样本：`fix-arch-version-consumer-drift`（2026-12-08 第一次复现）/ `fix-rdd-quick-ac-bridge`（2026-12-08 第二次复现）
