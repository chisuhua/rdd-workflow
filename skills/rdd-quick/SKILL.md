---
name: rdd-quick
description: |
  Bypass path per ADR-0047: in-place execution, no openspec change, no worktree.
  TDD 5-step plan + self-contained AC verification (executing AI agent IS the
  LLM per ADR-0045, no external provider).

  Use when: AI agent judges the change fits rdd-quick (no public API change,
  no openspec change / worktree required). Per ADR-0047 D3: no hard file-count
  threshold; the LLM (executing agent) is the final judge. Default: TDD 5-step
  + P4 retry up to `RDDF_QUICK_MAX_RETRIES` (default 3).
  Boundary ownership: see role.boundaries.owns / not_owns.
license: MIT
compatibility: requires Python 3.11+, bash 4+, git 2.25+. No external skill deps.
metadata:
  author: rdd-workflow
  version: "1.1"
  evolved-from: "rdd-verifier v2.0 self-contained pattern (ADR-0045) + ADR-0048 amendment"
  user-invocable: true
  forbidden_env_vars:
    - "QUICK_FINISH_DETECTED"
    - "SKIP_PROMETHEUS_PLANNING"
  forbidden_env_vars_rationale: "These are reserved by rdd-builder. rdd-quick MUST NOT read or write them. The literal names are kept in frontmatter only and NEVER appear in the SKILL.md body to prevent accidental code generation that references them."
role:
  title: "Quick Executor (快速执行者)"
  perspective: "Bypass openspec change ceremony for small, well-scoped changes while preserving TDD discipline and AC verification. Per ADR-0048: complexity triage reads planner advisory when invoked from builder P0."
  boundaries:
    owns:
      - ".rddf/plans/quick-*.md"
      - ".rddf/state/.quick-history.jsonl"
      - ".rddf/state/rdd-quick-context.json"  # owned lifecycle: created in P0, deleted in P4 via cleanup_context.sh (per ADR-0048 + v2.1 fix)
      - "openspec/changes/<name>/tasks.md"  # mode a minimal generation, per ADR-0048 amendment + v2.1 fix
    not_owns:
      - "openspec/changes/<name>/"
      - "openspec/specs/<name>/"
      - ".rddf/wt/<name>/"
      - "docs/adr/ADR-*.md"
      - ".rddf/state/iteration.json"
      - ".rddf/state/sessions.json"
      - ".rddf/state/roadmap-state.json"
      - ".rddf/plans/<name>.md"
    human_involvement: "medium"
---

## Stage 1 Hook（强制前置步骤, per add-guide-polling-loop-implementation AC-10）

进入 rdd-quick 旁路前必须调用 hooks，让 guide session 知晓小改动进度：

```bash
source "$(dirname "${BASH_SOURCE[0]:-$0}")/../rddf-session/scripts/rddf_session_hooks.sh"

# 进入前 (写 phase_started)
rddf_session_hook_entry stage_quick rdd-quick "quick-phase" "quick-done" \
    .rddf/state/.quick-history.jsonl

# 阶段完成时 (写 phase_completed)
trap 'rddf_session_hook_close stage_quick quick-done rdd-quick' EXIT INT TERM
```

# rdd-quick Skill

Bypass-path orchestration for small, well-scoped changes. P0–P4 prose state machine
modelled on the rdd-verifier v2.0 self-contained pattern (ADR-0045): the executing
AI agent IS the executor and verifier. No external LLM provider is invoked.

## Entry / Exit Contract

**Entry Mode (a) — from rdd-builder P0 (主路径, per ADR-0048)**:

```bash
# 由 rdd-builder P0 选项 5 触发:
skill_use("rdd-quick") --from-builder
# 读取 .rddf/state/rdd-quick-context.json (传递 proposal.md 内容)
# 读取 .planner-handoff.json::recommended_route (作为 P1 主信号)
```

**Entry Mode (b) — direct from guide recommender (旁路, per ADR-0048)**:

```bash
# Run from the project root (any branch, no worktree required).
skill_use("rdd-quick")
# Then describe the change in natural language.
```

The agent MUST (mode b):

1. Confirm a `<kebab-case-name>` with the user.
2. Run `bash skills/rdd-quick/scripts/scaffold_plan.sh --name <name> --proposal "<text>"`.
3. Edit the generated `.rddf/plans/quick-<name>.md` to fill in concrete TDD step bodies and the `## Acceptance` checkboxes.
4. Proceed to P1.

The agent MUST (mode a — invoked from builder P0):

1. 从 `.rddf/state/rdd-quick-context.json` 读取 change_name + proposal_path
2. 复用 rdd-builder 已生成的 `openspec/changes/<change>/proposal.md`（不重新生成）
3. 跳过 scaffold 步骤, 直接 `quick-<change>.md` 模板填充（从 proposal.md ## Acceptance 段提取 AC）
4. Proceed to P1

**Exit**:

- **Completion**: one JSONL line appended to `.rddf/state/.quick-history.jsonl` via
  `python3 skills/rdd-quick/scripts/append_history.py` with `outcome: "completed"`.
  - If invoked from builder (mode a): completion runs the **archive-side closeout entry**
    `_lib/quick_closeout.sh` (archive + bookkeeping in one entry; ADR-0067). This replaces the
    previous "invoke `openspec archive` directly" step — quick itself never writes the
    four-stage ledgers.
  - If invoked directly (mode b): completion is final
- **Escalation** (per ADR-0048 AMENDMENT): one JSONL line appended with `outcome: "escalated"` plus a stdout upgrade summary. **升级契约修订**: `skill_use("rdd-builder")` 回 P0 重新决策 (而非 `skill_use("rdd-planner")`, 避免 planner→builder→quick→planner 循环). No file is created under `openspec/changes/` or `openspec/specs/`.
  - Mode (a) also records the outcome in the builder handoff — `dispatch_quick_outcome`
    has exactly one writer (ADR-0067 Decision 8), and for escalation it is called
    **outcome-only** (Decision 5: escalation never runs the finalize):
    `source "_lib/quick_closeout.sh" && quick_closeout "<change_name>" --outcome escalated`
    It writes the field and nothing else (no archive, no ledger write); a change with no
    builder handoff (mode (b)) is refused rather than having one invented.
  - Mode (b) has no handoff ⇒ nothing to record.

### Mode (a) P4 — hooks + closeout entry (ADR-0067)

**Order contract**: `verify → finalize(closeout) → append_history → cleanup_context`.
The closeout entry must run **after** the two pre-hooks below (it needs `tasks.md` for the
archive gate) and **before** `append_history` (so `outcome: completed` can only be written
when the bookkeeping actually succeeded).

The two pre-hooks are idempotent. Neither touches tasks.md content beyond minimal one-shot
generation, and neither mutates proposal.md beyond appending the `## Acceptance (from
rdd-quick plan)` segment.

```bash
# 1. Generate minimal tasks.md for archive_gate_check compatibility
python3 skills/rdd-quick/scripts/generate_tasks_md.py \
    --change "<change_name>" \
    --plan ".rddf/plans/quick-<change_name>.md" \
    --proposal "openspec/changes/<change_name>/proposal.md"

# 2. Sync ACs from plan to proposal.md for rdd-verifier compatibility
python3 skills/rdd-quick/scripts/sync_ac_to_proposal.py \
    --plan ".rddf/plans/quick-<change_name>.md" \
    --proposal "openspec/changes/<change_name>/proposal.md"

# 3. Archive-side closeout entry (ADR-0067): archive + bookkeeping in one process.
#    It owns the writes quick must never do:
#      - openspec archive (and the secondary-archive guard / delta preflight / tasks gate)
#      - iteration.json entry (status=archived, plan_path=.rddf/plans/quick-<change>.md)
#      - .planner-handoff.json prune, collect_l2_count, builder-handoff outcome
#      - post_archive_cleanup (+ git commit --amend only when git.openspec_tracked=true)
source "_lib/quick_closeout.sh" && quick_closeout "<change_name>"
```

Exit codes: `0` all good; `2` precondition refused (no writes); `3` archive succeeded but
bookkeeping failed (prints `partial` and writes **one** `unverified` audit line — do NOT
then append `completed`).

### Mode (a/b) P4 — post-audit cleanup hook (added 2026-09-28, per v2.1 fix)

After the outcome entry is written (completed / escalated / unverified), the agent MUST clean
up the transient context file. This prevents stale advisory on subsequent invocations.

```bash
bash skills/rdd-quick/scripts/cleanup_context.sh --reason completed
# OR
bash skills/rdd-quick/scripts/cleanup_context.sh --reason escalated
# OR (closeout exited 3: archive done, bookkeeping failed — the entry already wrote unverified)
bash skills/rdd-quick/scripts/cleanup_context.sh --reason unverified
```

## Permission Context (added 2026-09-28, per v2.1 fix)

Mode (a) expands rdd-quick's write scope from "no-openspec-touch" to "minimal openspec touch" for two artifacts, both idempotent and documented:

| File | Write mode | Rationale |
|---|---|---|
| `openspec/changes/<change>/tasks.md` | One-shot minimal generation (Setup/Implementation/Verification, all `[x]`). Idempotent: skip if exists. | `archive_gate_check` requires tasks.md; rdd-quick retains no-逐任务-writeback spirit. |
| `openspec/changes/<change>/proposal.md` | Append `## Acceptance (from rdd-quick plan)` segment with `<!-- BEGIN/END rdd-quick-ac -->` markers. Idempotent. | rdd-verifier reads AC from `proposal.md` (per rdd-verifier/SKILL.md); rdd-quick AC source is plan file (per ADR-0047 §D5); sync is the bridge. |

Mode (b) write scope unchanged: zero openspec touch.

## P0 — Plan Generation

Generate `.rddf/plans/quick-<name>.md` containing the canonical TDD 5-step structure
AND a `## Acceptance` section with at least one checkbox. The scaffold script
(`scaffold_plan.sh`) emits a template; the AI agent MUST edit it to:

- Replace placeholder Goals with the actual change goal.
- Replace placeholder Files with concrete Create/Modify/Test paths.
- Fill in each TDD step body with concrete actions.
- Replace placeholder AC bullets with at least 1 verifiable acceptance criterion.

The `quick-` prefix is mandatory and is enforced by `scaffold_plan.sh` (kebab-case
validated, target file existence check, regex `^quick-[a-z0-9-]+$` enforced by the
audit-log schema).

## P1 — Complexity Triage (REVISED per ADR-0048)

The AI agent MUST determine complexity by **优先读 planner advisory** (mode a) 或 fallback to self-triage (mode b).

> **No hard file-count threshold (per ADR-0047 D3)** — File count is a hint, not a
> rule. Even when the change touches more than 2 files, the executing AI agent
> (which IS the LLM, per ADR-0045) MAY still judge the change fits rdd-quick if
> all simple signals hold and no complex signal fires. The previous hard
> `≤ 2 files AND ≤ 3 tasks` description text is removed; the agent is the final
> judge.

### Mode (a) from rdd-builder P0 (主路径, per ADR-0048)

```bash
# 读取 .planner-handoff.json
RECOMMENDED=$(jq -r .recommended_route .rddf/state/.planner-handoff.json)

case "$RECOMMENDED" in
  simple)
    # planner 已判定为 simple → 仅向用户确认
    echo "Planner advisory: simple"
    echo "⚡ 推荐进入 P2 (跳过 Metis/Oracle 审查)"
    read -p "确认? (y/n) "
    ;;
  complex)
    # planner 已判定为 complex → 必须双审 (不能跳过)
    echo "Planner advisory: complex"
    echo "⚠️ 必须 Metis + Oracle 双审 + 用户确认"
    # fallthrough to complex branch
    ;;
  unknown|*)
    # planner 未给出 advisory (mode b 或 edge case) → fallback to self-triage
    echo "Planner advisory: unknown, fallback to self-triage"
    # fallthrough to original 5-signal heuristic
    ;;
esac
```

### Mode (b) direct (旁路, fallback) — 原 5-signal heuristic

The AI agent MUST determine complexity by reasoning about ALL of the following
signals. There is NO hardcoded numeric threshold — judgement is by synthesis.

#### Complex signals (any ONE is sufficient to warrant review)

- The change touches a public interface, cross-module contract, or library API.
- The change modifies or extends an existing gate, handoff schema, or state-file schema.
- The change has data-migration, breaking-change, or rollback risk.
- The change spans 3 or more modules OR touches `_lib/core/` / `_lib/schemas/`.
- The user's description admits multiple plausible interpretations.

#### Simple signals (ALL must hold to skip review)

- The change is contained within a single module.
- The change has no public-interface impact.
- The change has clear, automatically verifiable success criteria.
- The change is fully reversible via `git checkout` with no side effects.

### Complex branch (both modes)

When any complex signal is detected, the AI agent MUST (prose spawn instructions,
no programmatic subagent exists for Metis/Oracle):

1. Spawn Metis to surface ambiguities and unstated assumptions in the user's
   description. Metis output goes into the plan file as a "Risks / Assumptions"
   section.
2. Spawn Oracle to review the technical approach for soundness, edge cases, and
   adherence to existing project conventions. Oracle output goes into the plan file
   as a "Review notes" section.
3. Use the `question` tool to present the user's original request alongside the
   Metis and Oracle findings, and obtain explicit user confirmation before proceeding
   to P2.

If the user chooses to proceed, the audit log records `complexity: "complex"` and
`reviewed_by: ["metis", "oracle"]`.

### Simple branch

When all simple signals hold, proceed directly to P2. The audit log records
`complexity: "simple"` and `reviewed_by: []`.

`RDDF_QUICK_SKIP_REVIEW=true` is an emergency-only override that skips this entire
branch; the audit log records `reviewed_by: []` and the user assumes the risk.

## P2 — In-Place Execution

Execute each Task from the generated plan file, following the TDD 5-step discipline.
The AI agent MUST:

- Run on the current branch (NEVER `git worktree add`; NEVER create an `openspec/*` branch).
- NEVER write to `openspec/changes/<name>/tasks.md` (no tasks.md writeback).
- NEVER invoke `openspec change create` / `openspec archive` **directly**.
  (mode (a) delegates archiving to the archive-side closeout entry; mode (b) never archives.)
- Track progress by updating the plan file's own `- [ ]` checkboxes (not tasks.md).
- Stop and return to P1 if a discovered complication changes the complexity signal
  (e.g. a "simple" change turns out to touch `_lib/schemas/`).

## P3 — AC Verification

The AI agent MUST verify every checkbox in the plan file's `## Acceptance` section
against the committed code, and emit a verdict JSON array whose item fields EXACTLY
match rdd-verifier's `VERDICT_ITEM_SCHEMA`:

```json
[
  {
    "ac_id": "AC-1",
    "description": "<verbatim AC bullet text>",
    "status": "pass | fail | partial",
    "confidence": 0.0,
    "evidence": [{"tool": "Read|Grep|...", "query": "...", "result_summary": "..."}],
    "reasoning": "<one or two sentences; if status is fail or partial, this MUST embed a gap keyword ('not implement', 'missing', 'absent', 'todo: implement') or a drift keyword ('exists but', 'discrepan', 'mismatch', 'differs from ac') so the routing layer can classify correctly>"
  }
]
```

**AC source is the plan file's `## Acceptance` section.** The AI agent MUST NOT read
`openspec/changes/<name>/proposal.md` for AC extraction — there is no openspec change
in this path. AC source is the plan file, period.

If all items pass, proceed to P4 (completion). If any item fails, branch to P4
(retry-or-escalate).

`SKIP_RDDF_QUICK_VERIFY=true` skips verification entirely (emergency-only). The
audit log records `outcome: "unverified"` and the user assumes the risk.

## P4 — Completion, Retry, or Escalation

### All AC pass → completion

Append one audit-log entry via `append_history.py` with `outcome: "completed"`,
`commit_sha: "<HEAD sha>"`, `verdict_summary: {total, pass, fail: 0}`. Done.

### Some AC fail with retries available

`retry_count < RDDF_QUICK_MAX_RETRIES` (default 3). Increment `retry_count`, return
to P2 to apply corrections guided by the verdict `reasoning`, then re-run P3.

### Retries exhausted → escalation

Append one audit-log entry with `outcome: "escalated"`, `retry_count` = ceiling,
`commit_sha` = last attempt (may be empty if the change was reverted), and print
the upgrade summary to stdout:

```
=== rdd-quick: escalation summary ===
Original proposal: <verbatim>
Files modified: <git diff --stat against the starting commit>
Failing ACs:
  - AC-<n>: <status> | <reasoning excerpt>
  - ...
Recommendation: re-frame by running skill_use("rdd-builder") — 回到 P0 重新决策
                (per ADR-0048 §Decision 3 amended D1; 不再回到 rdd-planner,
                 避免 planner→builder→quick→planner 循环).
                Provide the proposal text above plus the failing ACs as the
                initial design input for rdd-builder P0 选项 5 重新决策.
=== rdd-quick: escalation summary end ===
```

The agent MUST NOT create any file under `openspec/changes/` or `openspec/specs/`
during escalation. Escalation is guidance-only — and in mode (a) escalation does **not**
run the finalize (no archive, no ledger write); it only records `dispatch_quick_outcome=escalated`
via `quick_closeout "<change_name>" --outcome escalated`, so the change stays actionable for a re-run.

> **变更说明 (per ADR-0048, 2026-09-09)**: 原升级契约 `skill_use("rdd-planner")` 已修订为 `skill_use("rdd-builder")` 回 P0 重新决策. 原因: (a) rdd-planner 阶段已完成, 不再接收从 quick 升级的 change; (b) rdd-builder P0 是变更执行的权威决策点, 用户在 5-option 中重新选择 (1-5).

## Environment Variables

| Variable | Default | Semantics |
|---|---|---|
| `RDDF_QUICK_MAX_RETRIES` | `3` | P4 retry ceiling |
| `RDFF_QUICK_PLAN_DIR` | `.rddf/plans` | Plan file directory |
| `RDDF_QUICK_HISTORY_FILE` | `.rddf/state/.quick-history.jsonl` | Audit log path |
| `RDDF_QUICK_SKIP_REVIEW` | `false` | Skip P1 Metis/Oracle review (emergency only) |
| `SKIP_RDDF_QUICK_VERIFY` | `false` | Skip P3 verification (emergency only) |

**FORBIDDEN — do NOT read or write the rdd-builder-reserved environment variables
listed in the frontmatter `metadata.forbidden_env_vars` block**. Touching any
reserved variable is the most likely way for rdd-quick to corrupt the formal
workflow. The variable names use a deliberately distinct `RDDF_QUICK_` prefix
and the forbidden list is mirrored in `tests/integration/test_rdd_quick.bats`.

## Hard Constraints (per-mode; see ADR-0067 for mode (a))

These bind **rdd-quick itself** in both modes. Mode (a)'s extra writes are owned by the
archive-side closeout entry (`_lib/quick_closeout.sh`), not by this skill.

- MUST NOT create `openspec/changes/<name>/` or `openspec/specs/<name>/` (mode (b)).
  Mode (a) creates neither directly: the closeout entry's `openspec archive` creates the
  archive directory and applies the delta.
- MUST NOT create `.rddf/wt/<name>/`.
- MUST NOT invoke `git worktree add`.
- MUST NOT invoke `openspec archive` **directly** — mode (a) delegates to
  `_lib/quick_closeout.sh`; mode (b) never archives.
- MUST NOT write `iteration.json` / `sessions.json` / `roadmap-state.json` /
  `.rddf/state/builder/<change>.json` in **either** mode. Mode (a)'s reconciliation of the
  dispatched change is performed by the archive-side closeout entry (ADR-0067 Decision 1).
- MUST NOT read `openspec/changes/<name>/proposal.md` for AC extraction.
- MUST NOT read or write the rdd-builder-reserved environment variables listed in frontmatter `metadata.forbidden_env_vars`.
- MUST keep `select_worktree.sh` / `tasks_writeback.sh` / `_lib/archive.sh`
  byte-identical (sha256-locked by `tests/integration/test_rdd_quick_isolation.bats`).

## See also

- `skills/rdd-verifier/SKILL.md` — verdict JSON contract source (AC verbatim + scoring)
- `skills/rdd-builder/SKILL.md` — P0 dispatch-quick 触发方 (per ADR-0048 §Decision 3)
- `docs/adr/ADR-0047-rdd-quick-bypass-path.md` — decision record (AMENDED per ADR-0048)
- `docs/adr/ADR-0048-v4-stage-merge-revision.md` — v4 stage-merge revision (D1 立场反转)
- `.rddf/improvements/add-rdd-quick-skill.md` — design rationale
- `openspec/changes/archive/2026-07-29-guide-ship-quick-finish/` — coexistence boundary (different scenario)（历史 change 已归档）
- `_lib/quick_history.py` + `_lib/schemas/quick_history_schema.json` — audit log data layer