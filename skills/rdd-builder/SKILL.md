---
name: rdd-builder
description: |
  Stage 3 of v4 architecture (rdd-arch → rdd-planner → rdd-builder → rdd-verifier).
  6-phase state machine: P0 (5-option approval gate, auto-decision per
  ADR-0049) → P1 (plan gen) → P1.5 (deps + execution_mode) →
  P2 (worktree/branch prep — the agent implements the plan itself) →
  P2.5 (review) → P3 (archive + verifier retry loop).

  Invoke when BOTH canonical preconditions hold:
    1. .rddf/improvements/<change>.md exists (5-segment draft)
    2. .rddf/state/.planner-handoff.json exists (written by rdd-planner
       stage exit, schema planner-handoff-v1)

  At P0, openspec/changes/<change>/proposal.md may already exist as input;
  if absent, P0 case 1 approve generates it from the improvement draft
  per ADR-0025 D1/D2. design.md and tasks.md are P1 fill outputs, not P0.

  Boundary ownership: see role.boundaries.owns / not_owns. Anti-routing
  guidance (when NOT to invoke this skill) lives in `guide` recommender,
  not here.
license: MIT
compatibility: requires openspec CLI v1.3.1+, Python 3.11+, git 2.25+
  + rddf planner + rddf-verifier installed
metadata:
  author: rdd-workflow
  version: 1.1
  evolved-from: "guide-design + guide-plan + guide-ship"
  user-invocable: true
role:
  title: "Builder (审批 + 执行 + 归档治理者)"
  perspective: "Think in terms of phase state machine progression, TDD discipline, verifier retry routing, AND dispatch-quick routing (per ADR-0048). Owns the actual change implementation lifecycle from approval to archive."
  boundaries:
    owns:
      - "openspec/changes/<name>/proposal.md"  # authoring via P0 approve, per ADR-0025
      - "openspec/changes/<name>/tasks.md"
      - ".rddf/wt/<name>/"
      - ".rddf/plans/<name>.md"
      - ".rddf/state/builder/<name>.json"
      - "openspec/specs/<name>/spec.md"
      - ".rddf/state/rdd-quick-context.json"  # transient dispatch context, per ADR-0048
    not_owns:
      - "docs/adr/ADR-*.md"
      - "roadmap.md"
      - ".rddf/state/.planner-feedback.json"
      - ".rddf/plans/quick-*.md"  # owned by rdd-quick, per ADR-0047
    human_involvement: "medium"
---

> 📖 **术语澄清**: P0 approval 阶段读取 **improvement**(`.rddf/improvements/<name>.md` 5 段),经 `generate_full_proposal.py` 转换为完整 **openspec proposal**(`openspec/changes/<name>/proposal.md`)。这是 v4 创建 openspec change 的 **canonical 路径** (per ADR-0025 D1/D2)。`propose` 技能仍存在作为 legacy/alternative path。详见 [AGENTS.md 关键术语对照表](../../AGENTS.md)。

> 📖 **owns 边界说明**（frontmatter 条目只放路径，括注说明一律用 YAML 行内注释，per ADR-0028）:
> - `design.md` —— **不由本 skill 生成**（P1 `phase1_plan.sh` 只补 `tasks.md`）；由执行该 change 的 agent 撰写（build agent 角色矩阵的 builder 角色，或 opencode `plan` agent 产出草稿）。
> - `.rddf/state/rdd-quick-context.json` —— dispatch 到 `rdd-quick` 时的临时上下文，P4 结束时清理。
> - `.rddf/plans/quick-*.md` —— 归 `rdd-quick` 所有（per ADR-0047），本 skill 只读。

> ⚠️ **执行位置**：P0/P1/P1.5 的脚本（`phase0_approval.sh` / `phase1_plan.sh` / `phase1_5_deps.sh`）**必须在项目根执行**。cwd 位于 linked worktree 且未显式设置 `PROJECT_ROOT` 时，它们以 **rc=3** 拒绝并打印 main 根路径 —— 这些入口的 state 写入（`.rddf/state/**`）在 worktree 里落的是 gitignored 副本，主仓永远读不到且不报错。cwd 是**主仓的子目录**（不是根）时同样 **rc=3**（理由 token `subdirectory of the project root`）：`phase1_5_deps.sh` 会在源码树里写出 `.rddf/state/`，且 `task_count=None` 让执行模式判定 fail-closed 到 worktree。
>
> **写点不止 state**：这 3 个脚本同时写 artifact（`openspec/changes/<c>/proposal.md`、`tasks.md`、spec delta、`.rddf/plans/<c>.md`）。逃生阀 `PROJECT_ROOT=<main>` **只修 state**，artifact 的读/写仍落在主仓副本；而 worktree 已存在时 artifact 权威副本在 worktree ⇒ **这 3 个脚本应在建树前运行**，worktree 已存在时的重跑需显式决定用哪一份 artifact（否则 `phase1_5_deps.sh` 的 `task_count` 会取主仓陈旧值）。守卫只挡脚本入口，不覆盖 agent 直接写 `.rddf/state/**` 的路径。

## Stage 1 Hook（强制前置步骤, per add-guide-polling-loop-implementation AC-8）

进入 Builder 阶段前必须调用 hooks，写 `phase_started` 到 `events.jsonl` 让 guide session 可观察 P0→P3 进度：

```bash
source "$(dirname "${BASH_SOURCE[0]:-$0}")/../rddf-session/scripts/rddf_session_hooks.sh"

# 进入前 (写 phase_started)
rddf_session_hook_entry stage_builder rdd-builder "builder-phase" "phase-3-archive" \
    .rddf/state/builder/${CHANGE_NAME}.json

# 阶段完成时 (写 phase_completed, INT/TERM/EXIT 均触发)
trap 'rddf_session_hook_close stage_builder phase-3-archive rdd-builder' EXIT INT TERM
```

# rdd-builder Skill

Stage 3 of v4 architecture (per spec §3.4). 6-phase internal state machine:

```
P0 (approval, 5-option per ADR-0048) → P1 (plan) → P1.5 (deps + exec_mode)
                                       → P2 (execute) → P2.5 (review) → P3 (archive)
                                       └─── verifier retry loop (P3 → P1 or P2, max 3) ───┘
```

## P0 Approval Gate (5-option, per ADR-0048)

**入口**: rdd-planner 写完 `.planner-handoff.json` 后, 用户调用 `skill_use("rdd-builder")` 进入 P0.

**P0 读取** (输入契约 per ADR-0065 —— 数据源按**用途**分治, 不是二选一):
- **生成真源** = improvement 的 5 段结构。一个 improvement 可派生多个 change, 故 improvement 名按四级解析:
  `--from-improvement <name>` > `.rddf/state/builder/<change>.json::improvement_name` (P0 成功后写入, 供 revise 重入)
  > `.rddf/improvements/<change>.md` (basename 回落) > **fail-loud**
  - 显式来源与 handoff 值不一致 ⇒ 报错指名两侧, **不静默择一**
  - `--from-improvement` 的名字含路径分隔符/穿越 ⇒ 拒绝
  - 显式指定的 improvement 文件不存在 ⇒ 报错, 不回落 basename (静默回落等于没指定)
- **AC 计数源** = `openspec/changes/<change>/proposal.md` 的 checkbox 数 (存在则优先, 否则取 improvement 段)
  - `AC_COUNT` 必须是单个整数: `grep -c` 无命中时 exit 1, 旧的 `|| echo 0` 会拼出 `"0\n0"` 使后续数值比较静默报错
- `.rddf/state/.planner-handoff.json::recommended_route` (REQUIRED per ADR-0048)

**缺失即失败 (E1-E4)** —— 判定在脚本入口、auto-pick **之前**:
- **E1** 执行路由 (case 1 / case 5, **含 auto-pick 自动落入 case 5**) 且既无 proposal.md 又无 improvement ⇒ 非零退出 + 指名缺失路径与两个出口。豁免只认**工件存在性**, 不认「路由由谁触发」⇒ `--auto-approve` / `--dispatch-quick` / `RDDF_LLM_DECISION` 都不能绕过
- **E2** `proposal.md` 存在 ⇒ 不再要求 improvement (planner attach / 手工预置是合法主流程)
- **E3** case 5 另需 `proposal.md` —— rdd-quick 的 `--from-builder` 入口复用已生成的 proposal.md (per `skills/rdd-quick/SKILL.md`), 无 proposal 时派发只会留下悬空的 `proposal_path`
- **E4** 反馈路由 (case 2/3/4) 不受 E1/E3 阻断 —— 拒绝或推迟一个畸形 change 是合法逃生口, 退出码仍按 ADR-0048 §Decision 3

**P0 prompt (HARD pause, 5-option)**:

```
 ══════════════════════════════════════════════
rdd-builder Phase 0: Approval Gate (HARD pause, LLM-augmented per ADR-0049)
══════════════════════════════════════════════

## 阶段 0.0 — LLM Pre-flight Reasoning (NEW per ADR-0049 Decision 1,2；数据源契约 per ADR-0065 Decision 1，取代原 ADR-0049 Decision 4)

在显示 5-option 菜单之前, AI 代理（executing AI agent IS the LLM, per ADR-0045）必须执行以下推理：

### 数据源读取（按优先级）

1. **PRIMARY（必读）**: `.rddf/improvements/<change>.md` 5 段结构 —— 它是**生成真源**（ADR-0065 Decision 1）；派生 change 时实际文件名可与 change 名不同，由上面的四级解析给出
   - `## Why` — 动机 / 问题
   - `## What` — 具体变更
   - `## How` — 实现路径 / 步骤
   - `## Acceptance` — 可验证标准
   - `## Capabilities` — MUST / MUST NOT
   - **解析不到源且无 proposal.md → 按 E1 立即报错**（此前是「⚠️ 一行 + 留骨架」的静默降级，per ADR-0065 Decision 3 废除）

2. **SECONDARY（必读）**: `.rddf/state/.planner-handoff.json`（若存在）
   - 关注 `recommended_route` 字段 (simple | complex | unknown)
   - 关注 `awaiting_builder` 数组确认 change 在列

3. **TERTIARY（选读）**: `.rddf/state/.planner-state.json`（若存在）
   - `active_projects[]` 数组提供 priority + theme 上下文

4. **FALLBACK（仅当 1 缺失时）**: `openspec/changes/<change>/proposal.md`（若存在）
   - 仅在 P0 入口前用户已用 `openspec init` 创建骨架时存在
   - 按 ADR-0025 D1/D2, P0 case 1 approve 时才会正式生成完整 proposal.md

5. **ALWAYS**: `docs/adr/ADR-*.md`（始终存在）
   - 检查 change 是否触碰已声明的架构约束（如 _lib/core/、_lib/schemas/）

### LLM 推理任务

AI 代理对上述数据源做以下推理：

- **复杂度评估**: 输出 `simple | complex | unknown`
- **Hidden complexity 检查**:
  - 是否触碰 `_lib/core/` 或 `_lib/schemas/` 路径？（查 `## What`）
  - 跨模块影响？（查 `theme` / ADR 引用）
  - Acceptance 数量 > 2 且每条都需要环境依赖（数据库 / docker / 网络）？
  - 数据迁移 / public interface / breaking change 关键词？
- **Acceptance 可量化性**: 是否 `- [ ] checkbox` 形式？是否能自动验证？
- **Capabilities MUST NOT 约束**: 是否清晰且可执行？
- **Conflict 检测**: LLM 结论 vs planner advisory 是否一致？

### 输出格式（prose 展示，不入文件）

AI 代理在 prose 中输出 **一行 LLM assessment**（在 5-option 菜单前）：

```
LLM assessment: simple | complex | unknown
LLM concerns: <bullet list or "none">
Agreement with advisory: yes | no (<advisory_value>)
```

### Decision 3 (Conflict 兜底): planner advisory 优先

- case 5 `--dispatch-quick` CLI 硬验证仍要求 `recommended_route=simple`（不变）
- LLM 与 advisory 冲突时 prose 显式标记但不改变 routing
- **冲突时暂停问用户**（per 用户 UX 需求，见 阶段 0.0.5 用户介入门控）

---

## 阶段 0.0.5 — 全自动决策逻辑 (NEW, 默认 ON, per 用户 UX 需求)

**默认行为**: AI 代理基于 LLM Pre-flight Reasoning + planner advisory + AC count **自动选择 1-5**，**不需要用户输入**。

rdd-builder / rdd-quick 默认是 **全自动推进** 模式。用户只在低置信度场景才介入（见下方"用户介入门控"）。

### 自动决策表（无需用户输入）

| Planner advisory | LLM assessment | AC count | 隐含复杂度 | AI 自动选 | 备注 |
|---|---|---|---|---|---|
| `simple` | `simple` | ≤ 2 | 无 | **case 5 (dispatch-quick)** | 全自动走 rdd-quick |
| `simple` | `simple` | > 2 | 无 | **case 1 (approve)** | 走完整 P1-P3 |
| `simple` | `complex` | 任意 | 有 | **case 1 (approve)** | LLM 警告但仍 approve（advisory 优先） |
| `simple` | `unknown` | 任意 | 未知 | **case 1 (approve)** | 保守走完整路径 |
| `complex` | 任意 | 任意 | 高 | **case 1 (approve)** | 走完整路径 |
| `unknown` | `unknown` | 任意 | 未知 | **暂停问用户** | 信号不足，需人工判断 |
| 任意 | `complex` AND advisory 不一致 | 任意 | 冲突 | **暂停问用户** | LLM 与 advisory 冲突，需人工 review |
| 任意 | `simple` 但 advisor=complex | 任意 | 冲突 | **暂停问用户** | advisor 提示 complex 不可 dispatch |
| `unknown` | `simple` | 任意 | 不一致 | **暂停问用户** | planner 信号缺失，需人工 |

### 用户介入门控（仅低置信度触发）

**默认 OFF**: AI 代理全自动推进

**触发用户介入的条件**（任一满足）：
- `planner-handoff.json::recommended_route == "unknown"`（planner 信号缺失）
- `LLM assessment == "unknown"`（LLM 也不能判定）
- LLM 与 planner advisory 冲突 (`Agreement: no`)
- LLM 检测到 `complexity_confirmed == "complex"` AND 与 advisory 不一致
- 环境变量 `RDDF_REQUIRE_USER_CONFIRM=yes`（强制用户确认）

**介入方式**（prose 中）：
```
🤔 AI 决策置信度低，需要用户确认:
  原因: <具体原因>
  Planner advisory: <value>
  LLM assessment: <value> (Agreement: no)
  LLM concerns: <list>

请选择:
  1) approve      2) reject       3) defer       4) revise       5) dispatch-quick
  或输入自定义 (例如: 'override to dispatch-quick because ...')
```

### 自动决策的 prose 展示（让用户能跟上）

即使全自动，AI 代理仍在 prose 中输出一段决策说明（让用户能 review）：

```
=== AI Auto-decision (per ADR-0049 + 用户 UX 需求) ===
变更: <change-name>
Planner advisory: simple
LLM assessment: simple (Agreement: yes)
AC count: 2
LLM concerns: none

🤖 Auto-pick (default): option 5 (dispatch-quick)
理由: 三者一致 (advisory=simple + LLM=simple + AC=2) → 走 rdd-quick 路径
下一步: 委托 skill_use("rdd-quick") --from-builder
```

---

## 阶段 0.1 — 5-option 决策上下文（仅低置信度展示）

> **NOTE**: 默认情况下 AI 已自动决策 1-5, 此节仅在低置信度场景下展示给用户。

展示格式（在 LLM assessment 之后）：

```
变更: <change-name>
Planner advisory: recommended_route = <value>
LLM assessment: <value> (Agreement: yes | no)
AC 数量: N 个 (from .rddf/improvements/<change>.md ## Acceptance, 或 fallback proposal.md)

💡 推荐选项 (per advisor advisory + LLM agreement):
   - 三者一致 (advisory=simple AND LLM=simple AND AC ≤ 2)
     → 💡 推荐选项 5 (dispatch-to-quick)
   - LLM=complex 或 advisory=complex
     → 选项 1 (approve) 是常规路径, 仔细评估 LLM concerns
   - LLM 标记 conflict (Agreement: no)
     → 用户应仔细 review LLM concerns 后再决策

请选择:
  1. ✅ approve       → 继续 Phase 1 plan gen
  2. ❌ reject        → rddf feedback add --kind rejected, exit 0 (no archive)
  3. ⏸ defer         → rddf feedback add --kind blocked, exit 0 (no archive)
  4. 🔄 revise        → rddf feedback add --kind needs-revision, exit 1
  5. ⚡ dispatch-quick → 转 rdd-quick (per ADR-0047 + ADR-0048 §Decision 3)
                       仅当 recommended_route=simple 时启用
                       → 创建 .rddf/state/rdd-quick-context.json 临时文件
                       → 委托 skill_use("rdd-quick") with --from-builder flag
                       → rdd-quick 完成后: 直接 openspec archive (跳过 P1-P3)
                                          或回 P0 重新决策 (用户选择)
══════════════════════════════════════════════
```

---

## 阶段 0.2 — Case 2/3/4: LLM-generated feedback body (NEW per ADR-0049 Decision 5)

> **Decision 1 note**: case 1 approve **不调 LLM**（用户已显式 approve；LLM 重新评估无信息增益；省 token）。仅 case 2/3/4/5 触发 LLM 推理（4 case）。

> **全自动 note (per 用户 UX 需求)**: 默认情况下, AI 代理在 阶段 0.0.5 自动决策表中已根据信号自动选择 2/3/4（reject / defer / revise）。用户不再需要输入。本节描述 AI 选 2/3/4 时生成的 feedback body 格式。

AI 自动选 2/3/4 时, AI 代理必须生成 actionable feedback body 传给 rdd-planner：

### 推理步骤

1. **READ** `.rddf/improvements/<change>.md` 5 段
2. **REASON**: 为什么这个 change 被 reject / defer / revise？
   - 引用具体段落（`## Why` / `## What` / `## How` / `## Acceptance` / `## Capabilities`）
   - 生成 actionable reason（rdd-planner 收到后能照做）
3. **GENERATE** feedback body 格式（3-5 行 markdown）：

```
## LLM-generated feedback
Concern: <引用 improvement 段落>
Severity: critical | warning | info
Suggested action: <具体下一步, rdd-planner 可执行>
Related ADR: <ADR-NNNN if applicable>
```

### 执行步骤

4. **EXECUTE**（不调 bash, AI 代理在 prose 中直接调 rddf CLI）:
   - case 2 reject: `rddf feedback add <change> --from rdd-builder --kind rejected --body "<LLM-generated>"`
   - case 3 defer: `rddf feedback add <change> --from rdd-builder --kind blocked --body "<LLM-generated>"`
   - case 4 revise: `rddf feedback add <change> --from rdd-builder --kind needs-revision --body "<LLM-generated>"`
5. **EXIT** 0 (case 2/3) 或 EXIT 1 (case 4 per ADR-0048)

### 落点

LLM 生成的 feedback body 经 `rddf feedback add` 写入 `.rddf/state/.planner-feedback.json`（现有字段，无需 schema 改动）。rdd-planner 下次 stage entry 通过 `_lib/planner_feedback.compute_planner_feedback` 立即可见。

---

## 阶段 0.3 — Case 5: dispatch-quick + LLM hidden complexity check (NEW per ADR-0049 Decision 5)

> **全自动 note (per 用户 UX 需求)**: 默认情况下, AI 代理在 阶段 0.0.5 自动决策表中已根据信号（advisory=simple + LLM=simple + AC ≤ 2）自动选 case 5 (dispatch-quick)。本节描述 AI 自动选 5 时执行的 hidden complexity check + review_note 生成。

AI 自动选 case 5 时（含 `--dispatch-quick` CLI flag），AI 代理必须执行 hidden complexity check 生成 review_note：

### 推理步骤

1. **READ** `.rddf/improvements/<change>.md` 5 段
2. **CHECK**:
   - 是否触碰 `_lib/core/` 或 `_lib/schemas/` 路径？（查 `## What`）
   - 跨模块影响？（查 theme / ADR 引用）
   - Acceptance 数量 > 2 且每条都需要环境依赖？
   - 数据迁移 / public interface / breaking change 关键词？
3. **EMIT** review_note JSON：

```json
{
  "complexity_confirmed": "simple | complex | unknown",
  "concerns": ["<bullet>", "<bullet>"],
  "suggested_action": "proceed | escalate",
  "reviewed_at": "<ISO timestamp>",
  "data_source": "<绝对路径 of improvement file>"
}
```

### 执行步骤

4. **EXECUTE**（env-var pattern, 避免 bash 字符串插值, per Oracle C1）:

```bash
DISPATCH_QUICK_REVIEW_JSON='<JSON above>' \
DISPATCH_QUICK_REVIEW_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
python3 -c "
import json, os, sys
sys.path.insert(0, '<repo_root>')
from _lib.builder_handoff import write_builder_handoff, read_builder_handoff

project_root = os.environ['PROJECT_ROOT']
change_name = os.environ['CHANGE_NAME']
review = json.loads(os.environ['DISPATCH_QUICK_REVIEW_JSON'])
review['reviewed_at'] = os.environ['DISPATCH_QUICK_REVIEW_AT']

# Preserve existing fields (approval_status, current_phase 等)
existing = read_builder_handoff(project_root, change_name)
write_builder_handoff(
    project_root=project_root,
    change_name=change_name,
    current_phase=existing.get('current_phase', 'phase-0'),
    approval_status=existing.get('approval_status', 'dispatched_to_quick'),
    dispatch_quick_review=review,
)
print('dispatch_quick_review written')
"
```

5. **IF** `complexity_confirmed == "complex"`:
   - **ECHO** warning 给用户:
     ```
     ⚠️ LLM 检测到 hidden complexity (concerns: <list>)
     但用户已显式选择 dispatch-quick, 按用户选择执行 (HARD pause 保持)
     ```
   - **不阻断** — HARD pause 是用户决策, LLM 仅提示
   - 可选: `dispatch_quick_review.forced_by_user = true` 标记覆盖意图

6. **CONTINUE** to 原有 case 5 逻辑（per ADR-0048）:
   - 写 `rdd-quick-context.json`
   - 写 `builder-handoff::approval_status=dispatched_to_quick`
   - emit `DISPATCH_TO_QUICK=1 CHANGE_NAME=<change>` marker
   - 委托 `skill_use("rdd-quick") --from-builder`

### 消费者

- rdd-quick P1 读 `.planner-handoff.json::recommended_route` 作为主 advisory
- rdd-quick P1 也读 `.rddf/state/builder/<change>.json::dispatch_quick_review.concerns` 作为额外 advisory
- 若 `complexity_confirmed == "complex"` AND `forced_by_user == true`:
  - rdd-quick P1 仍按 `complex` 走强制 Metis/Oracle 审查（per ADR-0048 amendment）
```

**P0 选项 5 (dispatch-quick) 触发逻辑** (per ADR-0048 §Decision 3):
- 前置条件: `recommended_route == "simple"`
- 写 `.rddf/state/builder/<change>.json::approval_status = "dispatched_to_quick"`
- 创建 `.rddf/state/rdd-quick-context.json` 临时文件, 包含:
  ```json
  {
    "change_name": "<change>",
    "proposal_path": "openspec/changes/<change>/proposal.md",
    "from_builder": true,
    "dispatched_at": "2026-09-09T...",
    "expected_outcome": "completed|escalated|unverified"
  }
  ```
- 关闭 `stage_builder` rddf-session
- 委托 `skill_use("rdd-quick") --from-builder`
- rdd-quick 完成时:
  - outcome=completed → 直接 `openspec archive <change> --yes` (跳过 P1-P3)
  - outcome=unverified → 回 P0 重新决策
  - outcome=escalated → 回 P0 重新决策 (失败升级契约 per ADR-0047 amendment)

## D3 spec-delta 契约（2026-11-27 · change `fix-proposal-generator-output-fidelity` 落地）

P0 approve 时由 `generate_full_proposal.py` 生成 change-local delta。契约三条（**缺一即退化**）：

### ① 载体 = **粗体头行**（与 ADR-0025 D6 的「头部」一致；纯 stdlib，不引入 YAML 解析）

```markdown
**delta**: modified <capability>
**语义要求**: <requirement> | <body> | <scenario> | <WHEN> | <THEN>
```

- 多条语义要求以 `;;` 分隔（**不用逗号** —— 逗号切分正是本 change 修掉的缺陷），
  **也可以写成多行**：每个 `**语义要求**:` 行一条（**必须列首**，无缩进、无列表前缀）—— 两种写法等价；
- 每条（按 `|` 切）必须**恰好 5 段且 5 段均非空**；字段内**不得出现 `|`**（当前无转义机制）；
- **作用域**：只认列首头行 —— 续行（非 `**语义要求**` 开头的后续行）不参与解析；
  fenced code block 内的示例被忽略；`**delta**` 头行只读第一条；
- **fail-loud**：段数 ≠ 5 / 字段为空 / 空头行 ⇒ 拒绝生成并指名「第 N 条（第 L 行）实际 M 段 / 字段 #k 为空 / 载体为空」；
  **缺 `**语义要求**`（无头行）⇒ 保留 `缺少 **语义要求** 载体` 诊断**（绝不回退到 `acceptance-N` / `capability-N`
  需求名或 `- **WHEN** the change is applied` 这类恒真场景）。

多行示例（等价写法）：

```markdown
**语义要求**: req-a | body-a | scenario-a | when-a | then-a
**语义要求**: req-b | body-b | scenario-b | when-b | then-b
```

### ② `**delta**: modified <capability>` ⇒ `## MODIFIED Requirements` + **按场景名保留**

- 落点目录 `openspec/changes/<name>/specs/<capability>/spec.md`（**按 capability 分目录**；
  未声明 `delta` 时保持历史形态 `specs/<change-name>/` ⇒ **新旧并存**，既有 change 不迁）；
- delta 块内**按场景名**保留 main spec 该 requirement 的**全部既有 Scenario**：作者场景名**命中** ⇒
  用作者版本**替换**该条正文；未命中的既有场景**逐字保留**；作者新场景追加。缺一个场景名 ⇒
  归档时 openspec 直接 abort（1.7.0+ 原生检查；更早版本由生成器内的本地守恒守卫兜底）。
- ⚠ 实测依据（openspec 1.14.3）：守恒检查**按场景名键控**，不按正文 —— 「同名改写正文」合法；
  「逐字复制 + 同名追加」会留下两条同名且 THEN 矛盾的场景，而 `openspec validate` 仍报 valid。

### ③ 版本口径：**1.7.0** 分流（**语义化**比较，禁字符串比较）

- `openspec >= 1.7.0` ⇒ 自带「MODIFIED 须含既有 Scenario」检查 ⇒ 生成侧复用其语义 + 本地预检；
- `openspec < 1.7.0` ⇒ 无原生检查 ⇒ **本地预检是唯一守卫**（生成时打印告警，不静默）。
- 版本探测走 `_lib/openspec_version.py`（`RDDF_OPENSPEC_VERSION` 可覆盖，供测试/离线环境）。

### 半成品防护

delta 与 proposal 一律「**写临时文件 + 成功后 `mv`**」；生成失败 ⇒ 删临时文件 + 非零退出
⇒ 不留空文件、不留半成品、**重试可再生成**（`> "$FILE"` 会留下零长度文件 ⇒ 幂等检查被永久骗过）。

## 执行模式契约（per ADR-0024 + ADR-0036 AMENDED）

两种模式的定义（**唯一契约**，别再各写各的）：

| 模式 | 工作区 | 实现分支 |
|---|---|---|
| **worktree** | 独立 worktree（`.rddf/wt/<name>/`） | `openspec/<name>` |
| **lightweight** | **主仓工作区**（不建 worktree） | **同样是 `openspec/<name>`**（在主仓上 checkout） |

⇒ lightweight **有分支**（`openspec/<change>`）、**无 worktree** —— 这是 ADR-0024 / ADR-0036 /
`config_schema.json` / `verifier-lifecycle` 四处一致的契约。验证锚点是分支 tip，所以「无分支」
会让 change 不可归档。

执行模式**只**由 P1.5 的三类输入决定（`_lib/builder_deps.py::compute_mode_inputs` →
`decide_execution_mode`）：tasks.md 的 checkbox 总数、plan 的 `**Files:**` 路径数、
`roadmap-meta.yaml` 的 `risk:` 结构化声明；任一输入不可得 ⇒ **fail-closed 到 worktree**。
`git.openspec_tracked` **不参与**执行模式判定（它只管归档路径），`RDDF_EXECUTION_MODE` 已退役。

> ✅ `LIGHTWEIGHT_EXECUTION_READY = True`（`_lib/builder_deps.py`，由 `fix-lightweight-branch-and-archive`
> 翻正）：P2 建 `openspec/<change>` 分支（起点 = 默认分支 tip；三档政策：不存在 ⇒ 建 / tip == 默认 tip ⇒
> 复用 / tip != 默认 tip ⇒ fail-closed 退回 worktree 并把原因写进 `execution_mode_decision.reason`），
> P3 走**枚举式 inline 归档**（提交归属检查 → 合入判定 → `openspec archive` → 分支清理 →
> `mark_iteration_archived`（带真实 sha）→ `post_archive_cleanup`）。回滚 = 把该常量改回 `False`
> （小改动退回 worktree 并在 `reason` 里说明原因）。

## P2 前置清单（per fix-builder-handoff-p2-lifecycle-truth · 2026-11-27）

P2 建 worktree **之前**必须过这三关（前两关由 `phase2_execute.sh` **只读**检查并报出）：

| # | 事项 | 为什么 | 谁检查 |
|---|---|---|---|
| 1 | **主仓有未提交的 tracked 改动** ⇒ 先 commit | `git worktree add` 从 HEAD 建 ⇒ 未提交的内容在 worktree 里**不存在** | `phase2_execute.sh::_p2_prereq_check` |
| 2 | **主仓 HEAD 领先上次 P2 基线**（`execution_mode_decision.branch_base_sha`）⇒ 报出 commit sha + 文件清单 | 同上：主仓新 commit 的产物（如授权台账 Entry）在 worktree 里**看不见** | 同上 |
| 3 | **carry 覆盖清单** = `openspec/changes/<name>` + `.rddf/plans/<name>.md` | 只有这两条路径会被搬进 worktree；其它路径不会 | `_carry_artifacts` |

> **上下文子树 carry**（`add-worktree-context-parity-check`）：`.rddf/project.yaml` 的
> `git.context_paths`（相对目录列表）可声明「被 gitignore 但被仓内判据依赖」的子树（如
> `openspec/changes/archive`）。`_carry_artifacts` 内的 `_carry_worktree_context` 在
> worktree 主路径与 lightweight→worktree 降级路径都生效：从主仓**只补缺失**（worktree 内已存在
> 且内容不同 ⇒ 不覆盖 + stderr 告警；永不删除；只处理常规文件，跳过 symlink/空目录），
> 之后在 stderr 报 parity 缺失（`python3 -m _lib.worktree_context_parity check --main <main> --worktree <wt>`
> 可独立复跑，缺失 exit 1）。无效清单项具名提示不 abort；`RDDF_CONTEXT_CARRY=0` 仅测试开关；
> 上下文输出全走 stderr。未声明 `git.context_paths` 时行为与现状逐字一致。

⇒ 检查**只报不自动做**：不自动 commit、不自动 merge（自动化同步的风险高，见该 change 的
Out of Scope）。看到提示 ⇒ 先在主仓 commit 授权类产物，再重跑 P2。

## P3 归档门（per ADR-0061 / ADR-0035 / ADR-0014 决策 7）

P3 有**三道不同的门**，别混用：

| 门 | 判什么 | 位置 |
|---|---|---|
| **合入门**（`archive_premerge_check`） | 实现分支**是否已进默认分支** | `_lib/archive.sh`（false 分支，`openspec archive` 之前） |
| **AC 归档门**（`archive_gate_check`） | verdict cache 是否新鲜且完整 | `_lib/archive.sh`（AC 验证段） |
| **债务登记门**（`archive_gate_check` → `archive_debt_gate`） | 本 change 的**已提交** delta 里的 TODO 标记**是否已登记** | `_lib/archive.sh` → `_lib/cli/archive_debt_gate_cmd.py` |

**债务登记门**（ADR-0014 决策 7，2026-12-25）与 P2.5 门**分工不同，不是重复**：

- P2.5 扫**未提交**的工作区 diff ⇒ 找出本 change 新引入的标记（提交后 diff 即为空，故必须在此）；
- P3 扫**已提交**的 delta（merge-base → `openspec/<change>` 分支 tip）⇒ 判回执
  `.rddf/reviews/debt/<change>.md` 是否存在且写在**本次实现窗口内**（窗口起点 = 分支点提交时间）。

P3 判的是「债务**已登记**」，**不是**「债务已清理」—— 清理是人的决定，门只保证债务不无声消失。
无法界定 delta（无实现分支 / merge-base 不可解）⇒ 打印可见的跳过说明并放行（既不静默通过，
也不无依据阻断）。旁路与 P2.5 同形：`SKIP_REVIEW_DEBT=yes` **且** `SKIP_REVIEW_DEBT_REASON='...'`
（缺一仍阻断；放行写 bypass 审计）。

**归档门旁路不再静默**（2026-12-25）：下列变量都必须给理由，缺一 fail closed；给了理由就写进
bypass 审计（`.rddf/state/.bypass-audit.jsonl`，`rddf doctor --category bypass-audit` 统计）：

| 变量 | 理由变量 | 跳过的门 |
|---|---|---|
| `SKIP_CHANGE_ALIGNMENT_GATE=yes` | `RDDF_ALIGNMENT_BYPASS_REASON` | change-alignment 门（ADR-0068 D2） |
| `SKIP_AC_VERIFICATION=yes` | `RDDF_AC_VERIFY_BYPASS_REASON` | AC 验证段（verdict cache 判定） |
| `SKIP_REVIEW_DEBT=yes` | `SKIP_REVIEW_DEBT_REASON` | 债务登记门 |

（`SKIP_VERIFIER_CONTRACT=yes` 仍是旧行为：**不**要求理由、**不**写审计 —— 本次未改，见 backlog。）

**归档不代劳合并**：`git.openspec_tracked=false` 时，归档**不执行** `git merge`（守
`complete-project-yaml-config-gaps` 的 `archive-openspec-tracked-skip-git` Requirement）
—— 但**未合入就拒绝归档**，并给出一次到位的指引：

- 分支有提交但未合入 ⇒ `git -C <main_root> merge --no-ff openspec/<name>`
- worktree 内有未提交改动 ⇒ 先在 worktree 里 commit（改动会随 worktree 清理丢失）
- 分支已不存在（通常被上一次归档的 cleanup 删了）⇒ 从 `git reflog` 找回

显式放行：`ARCHIVE_ALLOW_UNMERGED=yes` + `RDDF_ARCHIVE_UNMERGED_REASON='...'`（留 bypass
审计）；**不得**与 `FORCE_BRANCH_DELETE=yes` 同时生效（组合 = 未合入的提交被永久删除）。

⇒ **谁来合并由人决定**：门负责判定并把话说清楚，归档负责不谎报成功。

**Pause contract** (per spec §5.2):
- HARD pause at P0 / P2.5 (用户必须显式选择,不能跳过)
- SOFT pause at P1 / P1.5 / verifier back-route (`--no-pause` 可跳过)

**Exit codes**: 0 (success), 1 (P0 reject), 2 (plan quality), 3 (worktree/COMMIT), 4 (verifier halt), 5 (review revise), 6 (deps gate), 7 (archive gate), **8 (review-debt gate, ADR-0014)**, **9 (archived but spec-length gate red)**.

### P2.5 合入前置可见探针（fix-archive-chain-guardrails）

`phase2_5_review.sh` 在 review 决策之前跑一个只读探针（复用 `archive_premerge_check` 三态）：
分支未合入（rc 1）⇒ 打印可复制 merge 命令 + 写 builder handoff 的
`needs_manual_merge` / `needs_manual_merge_branch` / `needs_manual_merge_command`；
rc 2（无法判定）⇒ 只打印提示，**不写**该字段；rc 0 ⇒ 清除陈旧字段。**只做可见性**，
ADR-0061 的默认口径（归档拒绝未合入）一字不改。

P3 入口另有两道同形护栏：`archive_gate_check` 入口用 worktree 权威根刷新 `tasks_done`
（不依赖 P2.5 是否执行）；`openspec archive` 成功后跑 spec 体量门（复用
`test_spec_requirement_length.py::_very_long_for`，命中点名 spec id + `requirements[N]` + 字符数；
归档已完成不回滚，exit **9**；CLI 缺失/非 JSON ⇒ 可见 skip）。

### P2.5 review-debt 门（per ADR-0014 · wire-review-debt-gate-phase25）

`scripts/phase2_5_review.sh` 在 **4 选项 HARD pause 之前**调用
`_lib/review_debt_checker.check_review_debt_recorded`：扫描根取 `authoritative_root()`（代码在 worktree）、
债务登记根取 state root（`.rddf/` 不随 worktree 走；回执新落 `.rddf/reviews/debt/<change>.md`，
旧两形态 `.rddf/improvements/cleanup-<change>-debt.md` / `<change>-debt.md` 永久双读）；时间源取 builder-handoff 的
`updated_at`（缺失时回落到“现在”，此时任何预先写好的债务文件都会被判陈旧 —— 保守阻断）。
带 ticket 引用的标记（`TODO(RDDF-1)`）不计为债务，词表与 doctor 共用同一真源。

- **`8`** = 本 change 引入了未登记的 TODO 标记。出路只有两条：
  落 `.rddf/reviews/debt/<change>.md`（mtime 须晚于 execute 结束；旧 `.rddf/improvements/cleanup-<change>-debt.md` 仍兼容），或
  `SKIP_REVIEW_DEBT=yes` **且** `SKIP_REVIEW_DEBT_REASON='...'`（缺一仍阻断；放行会写
  `.rddf/state/.bypass-audit.jsonl`）。
- 已知噪声：触碰检测器自身或其测试夹具的 change 会被自己的词表命中（本 change 实测 38 处，
  全为夹具/正则字面量）。豁免策略与 doctor 的 `review-debt` 类别尚未共享 ⇒ 已登记待决，
  不在本 change 顺手改判据。

Cross-stage feedback (per spec §3.5.2 batch 4):
- Phase 2 ADR-drift detection → `rddf feedback add --kind ac-fail --from rdd-builder`
- Routed via `_lib/builder_feedback_router.py` to `.planner-feedback.json`
- Architect reads via `rddf arch feedback` (advisory)

P0 → rdd-quick dispatch 通道 (NEW per ADR-0048):
- 读取 `.planner-handoff.json::recommended_route` 作主信号
- 写 `.rddf/state/rdd-quick-context.json` 临时文件
- 委托 `skill_use("rdd-quick") --from-builder`