# Workflow Stages

rdd-workflow v4.0+ runs every change through **four stages** in order (per [ADR-0043](../adr/ADR-0043-rdd-workflow-v4-stage-merge.md), superseding the v3.0 five-phase model from [ADR-0034](../adr/ADR-0034-rdd-verifier-verify-phase-architecture.md)).

**v4.0.1 (per [ADR-0048](../adr/ADR-0048-v4-stage-merge-revision.md), 2026-09-09)** introduces three structural refinements to the four-stage model:
1. **rdd-arch 完全脱离 roadmap** (single-gate arch-done; Phase 4 deleted)
2. **rdd-planner 完全接管 roadmap** (new Phase 0 roadmap-bootstrap + Phase 5 dual-gate)
3. **rdd-builder P0 触发 rdd-quick** (5-option HARD pause + recommended_route advisory signal)

Plus **rdd-quick** as a parallel bypass path (per [ADR-0047](../adr/ADR-0047-rdd-quick-bypass-path.md), AMENDED per ADR-0048).

For the complete path diagram and data-flow timeline, see **[v4-pipeline-data-flow.md](v4-pipeline-data-flow.md)** — this doc focuses on role + ownership + gate semantics per stage.

## High-Level Stage Flow (v4.0.1)

```mermaid
graph LR
    A[arch<br/>rdd-arch<br/>slim per ADR-0048] -->|.arch-handoff.json| P[planner<br/>rdd-planner<br/>full roadmap owner]
    P -->|.planner-handoff.json<br/>+recommended_route| B[builder<br/>rdd-builder<br/>6-phase P0-P3<br/>P0 5-option]
    B -->|builder state| V[verifier<br/>rdd-verifier<br/>batch AC check]
    V -->|all pass| ARC[(archived<br/>openspec/changes/archive/)]
    V -.->|fail → bounded retry<br/>max 3 iterations| B
    Q([rdd-quick<br/>bypass path]) -.->|entry (a) from-builder P0<br/>entry (b) direct invocation| ARC

    classDef archFill fill:#fef3c7,stroke:#d97706
    classDef plannerFill fill:#dbeafe,stroke:#2563eb
    classDef builderFill fill:#dcfce7,stroke:#16a34a
    classDef verifierFill fill:#f3e8ff,stroke:#9333ea
    classDef quickFill fill:#fee2e2,stroke:#dc2626
    class A archFill
    class P plannerFill
    class B builderFill
    class V verifierFill
    class Q quickFill
```

Each stage:
- Has **one entry skill** (a `rdd-*` skill in v4; the deprecated `guide-*` skills were hard-removed in Wave 3 per [ADR-0044](../adr/ADR-0044-v4-stage-merge-wave3-hard-removal.md)).
- Writes a **handoff file** that the next stage reads.
- Has a **gate** at its exit (warnings + errors per [gates-and-quality.md](gates-and-quality.md)).

`rdd-quick` is a parallel **bypass path** for small, well-scoped changes (per ADR-0047 + ADR-0048 amendment). After ADR-0048, it has **two entry modes**:
- **(a) from rdd-builder P0 选项 5** (主路径): reads `.planner-handoff.json::recommended_route` as the primary advisory signal
- **(b) from `rddf guide` CLI** (旁路): self-triage fallback per original ADR-0047 D1

## Stage 1 — `arch` (slim per ADR-0048)

**Purpose**: define the architecture (ADRs + arch gap analysis only — roadmap is now planner's responsibility).

**Entry skill**: `rdd-arch`.

### v4.0.1 boundary cleanup (per ADR-0048 §Decision 1)

rdd-arch is **completely detached from roadmap** in v4.0.1. The v4.0 arch still owned Phase 4 roadmap-define; v4.0.1 removes it. Roadmap creation + maintenance moves to rdd-planner Phase 0.

| Owned (v4.0.1) | Owned (v4.0, REMOVED) |
|---|---|
| `docs/adr/ADR-*.md` | ~~`roadmap.md`~~ |
| `docs/architecture/*-gap-analysis.md` | ~~`.rddf/roadmap/phases/*.md`~~ |
| `.rddf/state/.arch-handoff.json` | ~~`.rddf/roadmap/features/*.md`~~ |
| | ~~`.rddf/state/.populate-state.json`~~ |

### Single-gate arch-done (per ADR-0048 §Decision 1)

arch-done no longer requires `roadmap.md`. **Only one gate** remains: **ADR ≥ 1**.

```text
arch-done gate: ADR >= 1   (was: ADR >= 1 AND roadmap.md exists)
```

The removed roadmap check is now enforced at **planner-done gate** instead (Phase 5 dual-gate below).

### Inputs / Outputs

- **Inputs**: project state (`.rddf/state/`), `docs/adr/` (read), `roadmap.md` (read-only advisory).
- **Outputs**:
  - New / updated ADRs in `docs/adr/`.
  - Optional gap analysis in `docs/architecture/*-gap-analysis.md`.
  - `.rddf/state/.arch-handoff.json` (ADR-0016 v3 schema, no roadmap fields per ADR-0043).
- **Human load**: high. ADR creation is a deliberate authoring task; arch-done is a hard human gate.

### Sub-skills

- `rdd-env-check` (Phase 1 health snapshot).
- (Removed: `roadmap` sub-skill delegation — moved to rdd-planner).

## Stage 2 — `planner` (full roadmap owner per ADR-0048)

**Purpose**: roadmap + proposal authoring orchestrator. In v4.0.1, planner is the **sole owner of roadmap** (per ADR-0048 §Decision 2). Owns proposal lifecycle (create → review → approve/reject/defer → planner-done) plus roadmap CRUD + sprint governance.

**Entry skill**: `rdd-planner`.

### v4.0.1 expansion (per ADR-0048 §Decision 2)

rdd-planner now has **6 phases** (was 5 in v4.0):

| Phase | v4.0.1 (ADR-0048) | v4.0 (pre-ADR-0048) |
|---|---|---|
| 0 | **roadmap-bootstrap** (NEW) | — (arch owned roadmap) |
| 1 | setup | setup |
| 2 | sprint governance | sprint governance |
| 3 | proposal lifecycle | proposal lifecycle |
| 4 | audit / sync | audit / sync |
| 5 | **planner validation (DUAL-GATE)** | planner validation (single-gate) |

### Phase 0 — roadmap-bootstrap (NEW per ADR-0048)

When user invokes `rdd-planner`:
1. Detect `.rddf/roadmap.md` existence
2. If missing: guide user through `rddf roadmap init` (4 templates per `skills/roadmap/SKILL.md`)
3. After bootstrap succeeds → Phase 1 setup

This ensures roadmap is **always** present before planner work begins (replacing arch's old Phase 4 responsibility).

### Phase 5 — dual-gate planner validation (per ADR-0048 §Decision 2)

planner-done now requires **two gates** (was one):

```text
Gate 1: .rddf/roadmap.md exists
Gate 2: .planner-state.json::recommended_route != "unknown"
```

If either gate fails, `planner_stage_exit.sh` exits 2 with a stderr message identifying the missing gate. Both gates must pass before `.planner-handoff.json` is written.

### `recommended_route` advisory signal (REQUIRED per ADR-0048)

`recommended_route` is now a **required** field in both `planner-state-schema.json` (v1.1) and `planner-handoff-schema.json` (v1.1). It signals to rdd-builder P0 whether the change is suitable for `rdd-quick` fast-path.

Computed by `_lib/planner_sync.py::_compute_recommended_route` heuristic:

- **simple**: all active_projects have priority=P3 AND no complex keywords AND no `_lib/core/`/`_lib/schemas/` involvement
- **complex**: any priority∈{P0,P1} OR touching `_lib/core/`/`_lib/schemas/` OR breaking-change/public-interface keyword
- **unknown**: empty active_projects OR mixed signals (heuristic cannot decide)

Excluded from `state_revision` semantic hash (advisory recompute alone must not bump revision). Excluded from `_lib/planner_state.py:56` `_SEMANTIC_HASH_EXCLUDE` FileLock TODO (see KNOWN LIMITATION).

### Inputs / Outputs

- **Inputs**: `.arch-handoff.json` + `improvement-suggestions.md` / `improvement-approved.md`.
- **Outputs**:
  - New `.rddf/improvements/<name>.md` files.
  - Updated `improvement-suggestions.md` / `improvement-approved.md`.
  - Updated `roadmap.md` + `.rddf/roadmap/features/*.md` (NEW in v4.0.1).
  - `.rddf/state/.planner-state.json` (no `schema` key; `version: 1`; includes `recommended_route`).
  - `.rddf/state/.planner-handoff.json` (`planner-handoff-v1`, `version: 1`; includes `recommended_route` + `awaiting_builder` + `active_objectives`).
  - (Optional) feedback channel: `.rddf/state/.planner-feedback.json` (advisory, per [ADR-0042](../adr/ADR-0042-rdd-arch-rdd-planner-bidirectional-feedback.md)).

### Two-tier content review (inherited from v3.0)

- **Tier 1**: `arch_quality_gate.py` — alignment / debt / clarity / actionable.
- **Tier 2**: `change_alignment.py` — refs_valid / no_contradiction / task_traceability.

### Sub-skills

`add-improve`, `rdd-workflow-brainstorm`, `roadmap` (init/edit/validate/advance), `rdd-env-check`.

## Stage 3 — `builder` (5-option P0 per ADR-0048)

**Purpose**: proposal approval + plan generation + execution + archive. v4.0.1 changes **P0 from 4-option to 5-option HARD pause** (per [ADR-0048](../adr/ADR-0048-v4-stage-merge-revision.md) §Decision 3).

**Entry skill**: `rdd-builder`.

### 阶段脚本执行位置（rc=3 语义）

P0/P1/P1.5（`phase0_approval.sh` / `phase1_plan.sh` / `phase1_5_deps.sh`）与 planner 的
`planner_stage_entry.sh` / `planner_stage_exit.sh` **必须在项目根执行**：cwd 位于 linked
worktree 且未显式设置 `PROJECT_ROOT` 时，它们以 **rc=3** 拒绝（与 P2/P3 的「前置条件不满足」同码），
并打印可直接 `cd` 过去的 main 根路径。原因：这些入口的 state 写入（`.rddf/state/**`）在 worktree
里落的是 gitignored 副本 ⇒ 主仓永远读不到，且不报错。

**写点不止 state。** 这 5 个入口既写 state（`.rddf/state/**`），也写 artifact
（`openspec/changes/<c>/proposal.md`、`openspec/changes/<c>/tasks.md`、spec delta、
`.rddf/plans/<c>.md`、`AGENTS.md` 的 objectives 哨兵）。守卫要挡的是 **state 落进 worktree 的
gitignored 副本**（主仓读不到且不报错）；artifact 则落在**当次 cwd 所在的那份副本**上。

**逃生阀的准确语义。** `PROJECT_ROOT=<main>` 只把 **state** 指回主仓，**artifact 的读/写仍落在主仓副本**。
按 per-root 规则，worktree 已存在时 artifact 的权威副本在 **worktree** ⇒ 此时从主仓重跑会读/改主仓的
**陈旧副本**：

- `phase1_5_deps.sh` 的 `task_count` 取自主仓 `tasks.md` ⇒ `execution_mode_decision` 可能按陈旧值翻转（此处不告警）；
- `phase2_execute.sh` 的 `_carry_artifacts` 不覆盖已存在且内容不同的目标 ⇒ 分叉在 stderr 报出；
- 归档侧 `sync_worktree_artifacts` 对同一情形报冲突。

⇒ **这 5 个脚本应在建树前运行**；worktree 已存在时的重跑必须显式决定 artifact 用哪一份。

**守卫的覆盖边界。** 它只挡「脚本被从 worktree cwd 调用」这一条路径；agent 用 Write/Edit 直接在
worktree 里写 `.rddf/state/**`（或直接调 `_lib.builder_handoff` 等模块）不在守卫范围内。

**判据口径。** helper `_lib/worktree.sh::guard_stage_script_cwd` 的判据是 **cwd 身份必须是项目根**
（两侧都归一为物理路径再比较）：`pwd -P` != `git rev-parse --show-toplevel` 的物理路径 ⇒ **子目录**
（主仓或 worktree）拒绝，理由 token `subdirectory of the project root`；cwd == toplevel 但
`--absolute-git-dir` != 归一后的 `--git-common-dir` ⇒ **linked worktree** 拒绝，理由 token
`linked worktree`。它与 Python 侧 `_lib/cli/__main__.py::_is_in_worktree()` **相关但不等价**：
Python 只回答「是否 linked worktree」，守卫**额外拒绝主仓子目录**（该形态下 `phase1_5_deps.sh`
会把 `.rddf/state/` 写进源码树，且 `task_count=None` 让执行模式判定 fail-closed 到 worktree）。
fail-open（放行）：显式 `PROJECT_ROOT`、submodule、git 不可得、bare、cwd 已删除、
`--separate-git-dir` / `GIT_DIR`+`GIT_WORK_TREE`。

### v4.0.1 — P0 5-option (HARD pause, per ADR-0048 §Decision 3)

The P0 approval gate now offers 5 choices (was 4 in v4.0):

```
══════════════════════════════════════════════
rdd-builder Phase 0: Approval Gate (HARD pause, LLM-augmented per ADR-0049)
══════════════════════════════════════════════
变更: <change-name>
Planner advisory: recommended_route = simple|complex|unknown
LLM assessment: simple|complex|unknown (per ADR-0049 Pre-flight Reasoning)
AC 数量: N 个 (from openspec/changes/<change>/proposal.md ## 验收标准，存在则优先；proposal 是骨架（0 条 AC）时才回落 improvement)

💡 推荐选项 (per planner advisory + LLM agreement):
   - 三者一致 (advisory=simple AND LLM=simple AND AC ≤ 2)
     → 💡 推荐选项 5 (dispatch-to-quick)
   - LLM=complex 或 advisory=complex
     → 选项 1 (approve) 是常规路径, 仔细评估 LLM concerns
   - LLM 标记 conflict (Agreement: no)
     → 用户应仔细 review LLM concerns 后再决策

1. ✅ approve       → 继续 Phase 1 plan gen
2. ❌ reject        → rddf feedback add --kind rejected (LLM-generated body), exit 0
3. ⏸ defer         → rddf feedback add --kind blocked (LLM-generated body), exit 0
4. 🔄 revise        → rddf feedback add --kind needs-revision (LLM-generated body), exit 1
5. ⚡ dispatch-quick → 转 rdd-quick (per ADR-0047 + ADR-0048)
   + LLM hidden complexity check (per ADR-0049)
   仅当 recommended_route=simple 时启用 (会警告但允许 user override)
══════════════════════════════════════════════
```

### v4.0.2 — LLM-augmented P0 (per ADR-0049)

（**已实施**；数据源契约已由 ADR-0065 对齐）

Per [ADR-0049](../adr/ADR-0049-rdd-builder-phase0-llm-integration.md), P0 引入 LLM Pre-flight Reasoning：

**LLM 数据源** (per ADR-0065 Decision 1)：
- **PRIMARY**: `.rddf/improvements/<change>.md` 5 段 (Why/What/How/Acceptance/Capabilities)
- **SECONDARY**: `.rddf/state/.planner-handoff.json::recommended_route`
- **TERTIARY**: `.rddf/state/.planner-state.json::active_projects`
- **AC 计数源**: `openspec/changes/<change>/proposal.md`（存在则优先；proposal 是骨架（0 条 AC）时才回落 improvement 的 `## 验收标准`）
- **ALWAYS**: `docs/adr/ADR-*.md` (架构约束检查)

**触发边界** (Decision 1)：
- case 1 approve → ❌ 不调 LLM (用户已显式选择)
- case 2/3/4 → ✅ 调 LLM 生成 feedback body
- case 5 dispatch-quick → ✅ 调 LLM hidden complexity check

**Conflict 兜底** (Decision 3)：
- planner advisory > LLM assessment (advisory 优先)
- `--dispatch-quick` CLI flag 仍要求 `recommended_route=simple` (不变)
- LLM 与 advisory 冲突时 prose 显式标记但不改变 routing
- 冲突时**暂停问用户**（per 用户 UX 需求）

### v4.0.2.1 — 全自动决策模式 (per 用户 UX 需求 2026-09-10)

**用户诉求**: rdd-builder / rdd-quick **用户不接入，全程自动推进**。AI 代理基于所有信号自动选 1-5。

**默认行为**: AI 代理在 P0 入口自动决策 1-5，**不展示菜单给用户**，不需要用户输入。

**自动决策表** (per SKILL.md 阶段 0.0.5)：

| Planner advisory | LLM assessment | AC count | 隐含复杂度 | AI 自动选 |
|---|---|---|---|---|
| `simple` | `simple` | ≤ 2 | 无 | **case 5 (dispatch-quick)** |
| `simple` | `simple` | > 2 | 无 | **case 1 (approve)** |
| `simple` | `complex` | 任意 | 有 | **case 1 (approve)** |
| `simple` | `unknown` | 任意 | 未知 | **case 1 (approve)** |
| `complex` | 任意 | 任意 | 高 | **case 1 (approve)** |
| `unknown` | `unknown` | 任意 | 未知 | **暂停问用户** |
| 任意 | `complex` AND advisory 不一致 | 任意 | 冲突 | **暂停问用户** |
| `unknown` | `simple` | 任意 | 不一致 | **暂停问用户** |

**用户介入门控**（仅低置信度触发）：
- `planner-handoff.json::recommended_route == "unknown"`
- `LLM assessment == "unknown"`
- LLM 与 planner advisory 冲突 (`Agreement: no`)
- LLM 检测到 `complex` AND 与 advisory 不一致
- 环境变量 `RDDF_REQUIRE_USER_CONFIRM=yes`（强制用户确认）

**实现**:
- `skills/rdd-builder/scripts/phase0_approval.sh`: 默认 auto-pick（`AUTO_APPROVE` 和 `DISPATCH_QUICK` 默认 0；无 user input）
- `--auto-approve` / `--dispatch-quick` / `--require-confirm` CLI flags 仍可用（per 阶段 0.0.5）
- `RDDF_REQUIRE_USER_CONFIRM=yes` env var 强制询问用户
- `RDDF_LLM_DECISION` env var (NEW per GAP-1 fix): AI 代理在 prose 推理后注入 LLM 决策信号
  - `approve` / `dispatch-quick` / `reject` / `defer` / `revise` → 强制 case X
  - `ask-user` → 强制 ASK USER（per SKILL.md 阶段 0.0.5 用户介入门控 5 条件）
  - `auto` → 用 bash 默认 auto-pick 逻辑
  - bash 脚本不实现 LLM（保持 determinism），LLM 信号通过 env var 注入

**测试**:
- `tests/integration/test_rdd_builder_phase0_auto_pick.bats` (36 cases, 含 12 个 GAP-1/3/4 fix 测试)

**LLM 输出落点** (Decision 5)：
- Pre-flight → prose 展示 (不入文件)
- case 2/3/4 → `rddf feedback add --body "<LLM-generated>"` → `.rddf/state/.planner-feedback.json`
- case 5 → `.rddf/state/builder/<change>.json::dispatch_quick_review` → rdd-quick P1 读取

**LLM 架构** (Decision 2)：
- executing AI agent IS the LLM (per ADR-0045 模式)
- 无 ANTHROPIC_API_KEY / OPENAI_API_KEY env var
- 无 llm_client 模块 / SDK 依赖
- SKILL.md 用自然语言指示 AI 代理执行 LLM 推理

### Option 5 (dispatch-quick) behavior

When user picks option 5:

1. **Pre-flight LLM hidden complexity check** (per ADR-0049):
   - AI 代理读 `.rddf/improvements/<change>.md` 5 段
   - 检查 `_lib/core/` / `_lib/schemas/` 路径、跨模块、AC 数量、env 依赖
   - 写入 `.rddf/state/builder/<change>.json::dispatch_quick_review`
   - 若 `complexity_confirmed == "complex"`, echo warning 但不阻断
2. **Write context**: `.rddf/state/rdd-quick-context.json` (NEW schema, contains `change_name`, `proposal_path`, `from_builder=true`, `planner_advisory`, `llm_advisory`, etc.)
3. **Write handoff**: `.rddf/state/builder/<change>.json::approval_status="dispatched_to_quick"` + `dispatch_quick_at` timestamp
4. **Delegate**: emit `DISPATCH_TO_QUICK=1 CHANGE_NAME=<change>` marker; orchestrator calls `skill_use("rdd-quick") --from-builder`
5. **Outcome handling** (rdd-quick P4):
   - `completed` → directly `openspec archive <change> --yes` (skipping builder P1-P3)
   - `escalated` → return to builder P0 with options 1-4 (per ADR-0048 amendment; was rdd-planner in pre-amendment ADR-0047)
   - `unverified` → return to builder P0 (similar to escalated)

### `--dispatch-quick` CLI flag

Auto-selects option 5 when `recommended_route=simple` (CI / scripted use case). Refuses to run when `recommended_route != simple` (user must explicitly use the interactive `5` choice to override).

### 6-phase internal state machine (unchanged from v4.0)

```
P0 (5-option approval) → P1 (plan) → P1.5 (deps + exec_mode) → P2 (execute) → P2.5 (review) → P3 (archive with verifier retry)
└─── verifier retry loop (P3 → P1 or P2, max 3) ───┘
```

### Inputs / Outputs

- **Inputs**: `.planner-handoff.json` (now includes `recommended_route` advisory) + `openspec/changes/<name>/` (created during planner approval).
- **Outputs**:
  - 6-phase internal transitions + per-change `.rddf/state/builder/<name>.json` (schema `builder-handoff-v1`, version 1: adds `dispatch_quick_at` + `dispatch_quick_outcome` fields).
  - `.rddf/plans/<name>.md` (TDD 5-step plan).
  - Worktree at `.rddf/wt/<name>/` (worktree mode) or commits directly on branch (lightweight mode).
  - `openspec/specs/<name>/spec.md` (when approved proposal includes it).
  - `openspec/changes/archive/<date>-<name>/` on P3 archive.
  - **NEW (v4.0.1)**: `.rddf/state/rdd-quick-context.json` (when option 5 dispatched).

### Execution mode contract (ADR-0024 + ADR-0036 AMENDED)

| mode | workspace | implementation branch |
|---|---|---|
| **worktree** | a dedicated worktree under `.rddf/wt/<name>/` | `openspec/<name>` |
| **lightweight** | the **main repository** (no worktree) | **also `openspec/<name>`** (checked out in the main repo) |

`lightweight` therefore HAS a branch and no worktree — the verifier's anchor is the branch tip, so a branchless "lightweight" change can never be archived. The mode is decided **only** by the change's inputs (`compute_mode_inputs` → `decide_execution_mode`): the tasks.md checkbox total, the plan's `**Files:**` count, and the structured `risk:` declaration; an unavailable input fails closed to `worktree`. `git.openspec_tracked` does **not** take part in the decision (archive path only), and `RDDF_EXECUTION_MODE` is retired.

`LIGHTWEIGHT_EXECUTION_READY` (`_lib/builder_deps.py`) is **True** since
`fix-lightweight-branch-and-archive`: P2 creates the branch from the default branch tip
(create / reuse / fail closed to `worktree` with the reason recorded in
`execution_mode_decision.reason`) and P3 runs an enumerated inline archive sequence
(see the gates below). Flipping the constant back to `False` is the rollback.

### 权威副本与读侧解析（worktree → 主仓 fallback）

worktree 模式下「**权威副本 = worktree**」（被实施、被验证的那一份）。该口径原先**只在归档侧**
成立（`_lib/archive.sh::sync_worktree_artifacts` 明写），**读侧**一律取主仓副本 ⇒ worktree 模式的主仓
`tasks.md` 永远是 P1 carry 的旧副本 ⇒ verifier eligibility 静默返回空列表。

读侧现在经 `_lib/worktree_paths.py` 统一解析（**fallback 顺序：worktree → 主仓**）：
verifier eligibility（`_lib/verifier/discovery.py`）、状态派生（`_lib/change_status.py`）、
P2 task 快照（`_lib/iteration/writer.py` 的 `tasks_root`）、P2.5 实现态显示
（`_lib/builder_handoff.py::implementation_state`）、`rddf status` 的任务计数
（`_lib/cli/status_cmd.py::_tasks_disp`）、dashboard 的任务列
（`_lib/dashboard/__init__.py::_live_task_counts`）。

> **「进度」类读面必须读真源**：`iteration.json` 的 `tasks_done` / `tasks_total` 是**流程记账**
> —— P1 记总量、P2 起始记一次（0/N）、P2.5 review 前刷新一次（post-P2 / pre-review 检查点），
> P3 归档同步收尾。因此它仍是记账镜像（非实时逐 task 刷新）；任何渲染「完成度」的读面都要
> 回到权威 `tasks.md`。

> **枚举是并集，解析是优先级**（两个问题，不能混）：`_lib/worktree_paths.py` 分开回答它们 ——
> 「读哪一份？」= `authoritative_tasks_path`（worktree 赢，主仓兜底）；
> 「有哪些 change？」= `list_change_names`（**主仓 ∪ 各 worktree**）。
> 只扫主仓会让「只存在于 worktree 的 change」对状态视图**和**verifier 队列同时隐身
> （队列返回空列表 = 「没有待验证的 change」，是静默降级而非报错）。
> `state_reader.list_change_dirs` 已委托给该并集 ⇒ `rddf status` 的清单、dashboard 的漂移检测、
> openspec 配额三处共用同一口径（配额与状态视图的数字必须相等，见 `_lib/openspec_quota.py`）。
> 已归档的 change 不会被残留 worktree「复活」（`archived_change_names`）。

> **不对称声明（有意为之）**：P2→P3 窗口内若有人**手改主仓**的 `tasks.md`，读侧按「**worktree 赢**」
> 静默忽略主仓编辑，而归档侧（`sync_worktree_artifacts`）对同一情形**报冲突**。两侧严格度不同，
> 是有意的：归档侧要防止「主仓被第三方改动」在无提示的情况下被覆盖；读侧要保证「被实施的那一份」
> 是判据。若主仓被手改是真实意图，请改 worktree 副本（或在归档门处人工裁决）。

### Hard gates (v4.0 + lightweight additions)

- `archive_gate_check`: worktree branch must have commits; lightweight mode must have ≥1 new commit.
- **债务登记门** `archive_debt_gate` (per ADR-0014 决策 7, 2026-12-25): scans the **committed** delta (merge-base → `openspec/<change>` tip) and refuses the archive when this change's TODO markers are **not registered** (receipt at `.rddf/reviews/debt/<change>.md`, written inside this implementation window). It judges “registered”, **not** “cleaned”; an unscopable delta (no implementation branch / unresolvable merge-base) prints a visible skip notice and allows. Bypass `SKIP_REVIEW_DEBT=yes` + `SKIP_REVIEW_DEBT_REASON` (audited). Complements — does not replace — the P2.5 gate, which scans the *uncommitted* diff.
- **Commit ownership (lightweight)** `lightweight_commit_ownership_check`: the branch must carry a commit of its own — `branch tip != execution_mode_decision.branch_base_sha` (the creation point P2 records), falling back to `git rev-list --count <default>..openspec/<name> > 0` for handoffs without that field. An empty-shell branch is refused: the anchor would point at a commit that does not contain this change's work.
- **合入门** `archive_premerge_check` (per ADR-0061): the implementation branch must be merged into the default branch before the archive runs — the archive **never merges for you** (`git.openspec_tracked=false` skips `git merge` per spec), it **refuses** and hands over a copy-pasteable command; explicit opt-in `ARCHIVE_ALLOW_UNMERGED=yes` + `RDDF_ARCHIVE_UNMERGED_REASON` (audited; must not be combined with `FORCE_BRANCH_DELETE=yes`). On the **lightweight** path the gate is called with an empty `wt_path` (no worktree exists) — its "uncommitted changes" criterion does not apply, and main-repo dirt is only warned about.
- **Lightweight archive sequence** (enumerated; `archive_change` cannot serve it because it requires a worktree): AC gate → switch to the default branch → commit ownership → merge judgment (tracked=false) or merge (tracked=true) → `openspec archive` → **post-archive spec-length gate** → branch cleanup (empty `wt_path`, so the main repo is never treated as a worktree) → `commit_archive_moves` (tracked only) → `mark_iteration_archived` with the real default-branch tip → `post_archive_cleanup`.
- **P2.5 pre-merge probe** (`phase2_5_review.sh`, visibility only): reuses `archive_premerge_check`'s three states read-only; state 1 (unmerged) prints a copyable merge command and records `needs_manual_merge*` in the builder handoff, state 2 (cannot decide) never writes the field. The ADR-0061 archive refusal is unchanged.
- **P3 tasks snapshot refresh** (`archive_gate_check` entry, both archive paths): `record_tasks_snapshot(..., tasks_root=authoritative_root(...))` runs before `mark_iteration_archived`, so `tasks_done` no longer depends on P2.5 having been executed.
- **Post-archive spec-length gate** (`_lib/spec_length_gate.py`): after `openspec archive` succeeds, reuses `tests/unit/test_spec_requirement_length.py::_very_long_for` + the frozen list; a new very-long requirement is named (spec id + `requirements[N]` + char count) with freeze-list guidance. The archive is NOT rolled back; exit code 9 signals "archived, gate red". Missing CLI / non-JSON ⇒ visible skip.
- Post-archive cleanup hook (idempotent). A failed cleanup is a **warning**, not an archive failure — and the "worktree removed" message is printed only when the removal really happened.

### Sub-skills

`rdd-workflow-writing-plans` (P1), `feature` (per-feature view), `rddf-session` (binding). Archive is the `rddf archive` CLI (the `status` skill was retired 2026-11-20).

## Stage 4 — `verifier` (per ADR-0034 + ADR-0045)

**Purpose**: before archive, batch-verify all implemented, task-complete, non-archived changes against their acceptance criteria. Classify failures heuristically (`implementation_gap` vs `proposal_drift`). Route failures back to builder with a bounded retry loop (max 3 iterations per change).

**Entry skill**: `rdd-verifier`.

Unchanged from v4.0; v2.0 self-contained LLM verification (per [ADR-0045](../adr/ADR-0045-inline-ac-verifier-into-rdd-verifier.md)) removed the external `ac-verifier` subprocess.

### Inputs / Outputs

- **Inputs**: scan of `openspec/changes/` for `status=implemented + tasks complete + not archived`, plus `.rddf/state/iteration.json` for cycle context.
- **Outputs**:
  - Per-change `.rddf/state/verifier/<change>.json` (loop state, classification history, route, halt reason).
  - Verdict cache at `.rddf/state/verifier/.ac-verdict-<name>.json` (SHA-fingerprint, prevents double LLM calls).
  - Audit log at `.rddf/state/verifier/<change>.audit.jsonl` (append-only).
  - Failure classification (`implementation_gap` → builder retry; `proposal_drift` → planner re-evaluate via feedback channel, per ADR-0042).
  - Bounded retry counter, max 3 iterations per change.
  - Final `pass` flag enables archive; `fail` or `halted` flag blocks archive.

### Human load

Low. The executing AI agent is the LLM verifier (per ADR-0045). Human only intervenes when classification is ambiguous or retry budget exhausted.

### Sub-skills

`rdd-doctor --category state` (cross-check handoff consistency).

## Bypass — `rdd-quick` (per ADR-0047, AMENDED per ADR-0048)

**Purpose**: parallel bypass path for small, well-scoped changes that don't warrant the full 4-stage ceremony. Skips `openspec/changes/<name>/` creation and `.rddf/wt/<name>/` worktrees.

**Entry skill**: `rdd-quick`.

### v4.0.1 — two entry modes (per ADR-0048 §Decision 3)

**Entry Mode (a) — from rdd-builder P0 (主路径, NEW in v4.0.1)**:

```bash
skill_use("rdd-quick") --from-builder
# Reads .rddf/state/rdd-quick-context.json (passed from builder P0)
# Reads .planner-handoff.json::recommended_route as P1 primary signal
```

When invoked this way:
- P1 complexity triage **reads `recommended_route` as primary signal** (not self-triage)
- `simple` → only confirm with user (skip Metis/Oracle review)
- `complex` → mandatory Metis + Oracle + user confirm (per ADR-0047)
- `unknown` → fallback to original 5-signal heuristic

**Entry Mode (b) — direct invocation (旁路, fallback)**:

```bash
skill_use("rdd-quick")
# Self-triage per ADR-0047 D1 original
```

When invoked this way, original self-triage logic applies (no planner advisory available).

### State machine (P0-P4, modeled on `rdd-verifier` v2.0 self-contained pattern)

- **P0** — plan generation: produces `.rddf/plans/quick-<name>.md` (TDD 5-step + `## Acceptance` checkboxes)
- **P1** — complexity triage: AI agent judges simple vs complex; complex branch triggers Metis + Oracle review
- **P2** — in-place execution: runs on current branch, no worktree
- **P3** — AC verification: from plan `## Acceptance` section, emits verdict JSON matching `rdd-verifier`'s `VERDICT_ITEM_SCHEMA`
- **P4** — completion / retry / escalation: 3-retry cap, then stdout upgrade summary

### v4.0.1 — upgrade contract amendment (per ADR-0048 §Decision 3)

The P4 escalation recommendation **changed from** `skill_use("rdd-planner")` (pre-amendment ADR-0047) **to** `skill_use("rdd-builder")` (post-amendment ADR-0048).

**Reason**: pre-amendment contract created a potential loop `planner → builder → quick → planner`. Post-amendment contract routes the escalation back to the builder P0 5-option (where the user re-decides between options 1-5).

### Hard invariants (enforced by `test_rdd_quick_isolation.bats` sha256 locks)

- MUST NOT create `openspec/changes/<name>/` or `openspec/specs/<name>/`
- MUST NOT create `.rddf/wt/<name>/`
- MUST NOT invoke `git worktree add` or `openspec archive`
- MUST NOT write to `iteration.json` / `sessions.json` / `roadmap-state.json`
- MUST NOT read `openspec/changes/<name>/proposal.md` for AC extraction
- MUST NOT read or write the rdd-builder-reserved env vars (`QUICK_FINISH_DETECTED`, `SKIP_PROMETHEUS_PLANNING`)

### Audit log

`.rddf/state/.quick-history.jsonl` (11-field atomic append). Now also records `dispatched_from_builder` outcome for mode (a) entries.

## Stage Recap (v4.0.1 per ADR-0048)

| Stage | Entry skill | Handoff out | Hard gate(s) | Human load |
|-------|-------------|-------------|---------------|------------|
| arch | `rdd-arch` | `.arch-handoff.json` | arch-done: ADR ≥ 1 (single-gate, no roadmap check) | high |
| planner | `rdd-planner` | `.planner-handoff.json` (schema `planner-handoff-v1`, version 1, includes `recommended_route`) | planner-done: roadmap.md exists AND recommended_route ≠ unknown (dual-gate) | medium |
| builder | `rdd-builder` | archive event | per-phase: P0 approval (5-option HARD), P1 plan quality, P1.5 deps, P2 worktree+COMMIT, P2.5 review, P3 archive | medium → low |
| verifier | `rdd-verifier` | (no handoff out — gate to archive) | verify-done: all AC pass + retry ≤ 3 | low |
| _bypass_ | `rdd-quick` | `.quick-history.jsonl` (audit only) | n/a (in-place) | medium |

## Why This Order

Each stage **consumes a contract** the previous stage wrote. A stage cannot start until its predecessor wrote the handoff file (or it falls through to the entry skill to bootstrap the missing stage). This is why a fresh project starts with `rddf guide` (the recommender CLI), which inspects which handoff files exist and routes the user to the earliest missing stage.

The `rdd-quick` bypass deliberately skips the stage chain — it has its own entry contracts (mode a: rdd-quick-context.json; mode b: P0 plan file) and its own audit log (`.quick-history.jsonl`), distinct from the main 4-stage pipeline.

## What Changed in v4.0.1 (ADR-0048)

| Area | Before (v4.0) | After (v4.0.1) |
|------|---------------|------------------|
| **rdd-arch owns** | roadmap.md + .rddf/roadmap/features + .populate-state.json | **none of the above** (transferred to rdd-planner) |
| **rdd-arch Phase 4** | roadmap-define (last phase) | **deleted** |
| **arch-done gate** | ADR ≥ 1 AND roadmap.md exists (dual) | **ADR ≥ 1 only** (single) |
| **rdd-planner phases** | 5 (1-5) | **6** (0 roadmap-bootstrap + 1-5) |
| **rdd-planner Phase 5 gate** | single (state_revision bump) | **dual** (roadmap exists + recommended_route) |
| **recommended_route field** | optional, dead field | **required** (planner-state: `version: 1`, no `schema` key; planner-handoff: schema `planner-handoff-v1`) |
| **rdd-builder P0** | 4-option (approve/reject/defer/revise) | **5-option** (+ dispatch-quick) |
| **rdd-quick entry** | `rddf guide` CLI only (self-triage) | **rddf guide + builder P0 选项 5** (with planner advisory) |
| **rdd-quick upgrade** | → rdd-planner (loop risk) | **→ rdd-builder P0** (no loop) |
| **rdd-quick-context.json** | does not exist | **NEW** (builder→quick handoff) |

## Cross-references

- **Complete path diagram + data flow timeline**: [v4-pipeline-data-flow.md](v4-pipeline-data-flow.md)
- Loop engine: [loop-engine.md](loop-engine.md) — explains how stages are orchestrated.
- State and events: [state-and-events.md](state-and-events.md) — handoff file format.
- Skills + handoff protocol: [skills-and-handoff.md](skills-and-handoff.md).
- v3 → v4 migration: [../migration-v3-to-v4.md](../migration-v3-to-v4.md) — the full v3 5-phase → v4 4-stage migration map.
