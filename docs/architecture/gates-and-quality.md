# Gates and Quality

Four quality mechanisms, each with a different scope and severity model.

| Mechanism | Scope | Severity | Where |
|-----------|-------|----------|-------|
| `gate.py` | **retired** registration layer (ADR-0068 D1)；仅保留 arch-handoff 路径解析 | — | `_lib/gate.py` |
| `tribunal.py` | Cross-agent validation of a single artefact | error / warning | `_lib/loop/tribunal.py` (imported as `skills._lib.loop.tribunal`) |
| `arch_quality_gate.py` | Architecture proposals (ADRs, gap analyses) | warning only | `_lib/arch_quality_gate.py` |
| `change_alignment.py` | A change vs the architecture | warning only | `_lib/change_alignment.py` |

## Core Invariant

**Warning = soft prompt.** The user sees the warning and chooses to proceed.
**Error = hard block.** The operation cannot continue without resolving.

No quality mechanism silently swallows issues. If a check cannot run (e.g. file missing, schema invalid), it fails as an error — never as a silent pass.

## `gate.py` (ADR-0007 → retired by ADR-0068 D1)

`GateMechanism` / `_DEFAULT_CHECKS` / `register_gate_check` / `_PLUGIN_REGISTRY` were removed:
they had zero production call sites (the 17 registered checks lived at most in tests).
The check implementations remain at their live sources — `ArchQualityReport.verify`,
`ChangeAlignmentReport.verify`, `arch_done_gate.sh`, `archive.sh`, CI — and the
`_lib/plugins/` gate-plugin extension point is gone. `_lib/gate.py` now only keeps
`_read_arch_handoff_paths` (called by the loop engine).

The retired register-only layer is replaced by the **aggregator reachability guard**
(ADR-0068 D4, `tests/unit/test_gate_aggregator_reachability.py`): every check exposed by a
live aggregator must either have a production call point or be listed with a reason in
`.rddf/config/gate-check-exemptions.txt`.

### The archive has THREE gates — do not confuse them

| Gate | What it decides | Where |
|------|-----------------|-------|
| **Trunk gate** (`archive_premerge_check`) | is the implementation branch **already merged into the default branch**? | `_lib/archive.sh` (the `openspec_tracked=false` branch, **before** `openspec archive`) |
| **AC archive gate** (`archive_gate_check`) | is the verdict cache fresh and complete? | `_lib/archive.sh` (the AC-verification block) |
| **Debt-registration gate** (`archive_gate_check` → `archive_debt_gate`) | are the TODO markers in this change's **committed** delta registered? | `_lib/archive.sh` → `_lib/cli/archive_debt_gate_cmd.py` |

**The archive never merges for you.** `git.openspec_tracked=false` skips `git merge` (per the
`complete-project-yaml-config-gaps` spec's `archive-openspec-tracked-skip-git` requirement) — but an
unmerged implementation is **refused**, with a copy-pasteable command, instead of being archived and then
silently left on a branch that is about to be deleted.

Judgment order (ADR-0061): branch ref missing → refuse; worktree dirty → refuse; already merged → allow;
content-equivalent (patch-id via `git cherry`) → allow with a warning; **not merged → refuse**; cannot
decide → allow with a warning. The three return states are consumed separately by the caller — state `2`
(“cannot decide”) must **not** be folded into a refusal.

Explicit opt-in: `ARCHIVE_ALLOW_UNMERGED=yes` + `RDDF_ARCHIVE_UNMERGED_REASON` (audited; it must not be
combined with `FORCE_BRANCH_DELETE=yes` — that combination deletes the code).

**Pre-merge visibility (P2.5 probe)**: `phase2_5_review.sh` runs the same trunk gate read-only before the
review decision (`archive_premerge_check`, three states consumed separately). When the branch is not
merged (state `1`) it prints the copyable merge command and records `needs_manual_merge` +
`needs_manual_merge_branch` + `needs_manual_merge_command` in the builder handoff; state `2` (“cannot
decide”) never writes the field. This is **visibility only** — the ADR-0061 default (refuse at archive)
is unchanged.

### Post-archive spec-length gate (`_lib/spec_length_gate.py`)

`openspec archive` merges the change delta into `openspec/specs/` — a Requirement body can cross the
500-character `very long` threshold. Rather than waiting for the full regression guard
(`tests/unit/test_spec_requirement_length.py`), both archive paths (`archive_change` tracked/false
branches and the `phase3_archive.sh` lightweight sequence) run the gate right after `openspec archive`
succeeds:

- **reuses** `test_spec_requirement_length.py::_very_long_for` (and its `_strip_injected` second
  reading) — no second parser;
- compares against `FROZEN_VERY_LONG`; a new very-long entry is **named** (spec id + `requirements[N]` +
  current character count) with the freeze-list update guidance;
- the archive has already happened ⇒ the gate **never rolls it back** (remaining steps still run; exit
  code **9** signals “archived, but the gate is red”);
- `openspec` CLI missing / stdout non-JSON / guard module missing ⇒ **visible skip** (rc 2), never a
  silent pass.

### Archive-gate bypasses are never silent (2026-12-25)

Every bypass of the archive gate needs a **reason** and leaves an **audit row**
(`.rddf/state/.bypass-audit.jsonl`, aggregated by `rddf doctor --category bypass-audit`):

| Env var | Reason env var | Gate it skips |
|---------|-----------------|---------------|
| `SKIP_CHANGE_ALIGNMENT_GATE=yes` | `RDDF_ALIGNMENT_BYPASS_REASON` | the change-alignment gate (ADR-0068 D2) |
| `SKIP_AC_VERIFICATION=yes` | `RDDF_AC_VERIFY_BYPASS_REASON` | the AC-verification block |
| `SKIP_REVIEW_DEBT=yes` | `SKIP_REVIEW_DEBT_REASON` | the debt-registration gate (ADR-0014 D7) |

A missing reason **fails closed** — a bypass that nobody can explain is not a bypass, it is an accident.
`SKIP_VERIFIER_CONTRACT=yes` still behaves the old way (no reason, no audit row) — **not** changed by this
round; it is the remaining known silent bypass.

rdd-quick mode (a) skips the AC gate because its **own** P3 verdict already satisfies it (ADR-0067 D9) —
that is an *equivalent*, not a user bypass: it passes a reason and the scope `quick-mode-a`, and the
doctor's bypass-audit statistic excludes equivalent scopes from the user's bypass budget (the rows stay
in the log, so the skip is still traceable).

### The debt-registration gate (ADR-0014 decision 7)

The P2.5 review-debt gate scans the **uncommitted** working-tree diff (after the aggregate commit the
diff is empty — that is why it must run before it). The archive is the final promise point, so a second,
different check runs there:

| | P2.5 gate | P3 archive gate |
|---|---|---|
| scans | uncommitted working-tree diff | **committed** delta (merge-base → `openspec/<change>` tip) |
| decides | which markers this change **introduced** | whether those markers are **registered** |
| receipt rule | `review_debt_checker.find_persisted_receipt` | same function (single source) |

The P3 gate judges “registered”, **not** “cleaned” — cleaning is the human's decision; the gate only
guarantees that debt cannot disappear silently. When the delta cannot be scoped (no implementation branch,
unresolvable merge-base) it prints a **visible skip notice** and allows: neither a silent pass nor an
unfounded refusal.


Bypass paths that this gate does **not** cover: `phase0_approval.sh`'s rdd-quick direct-archive path,
and a manual `openspec archive`. The lightweight inline path (`phase3_archive.sh`) is no longer a
bypass: it carries its **own** commit-ownership check (`lightweight_commit_ownership_check`) plus the
same `archive_premerge_check` — called with an empty `wt_path`, because there is no worktree and
main-repo dirt may belong to another change. Its full sequence is enumerated in
`docs/architecture/workflow-phases.md` (Hard gates).

## ADR-0035 双轨边界与 ADR-0060 形态门（增量模式）

**ADR-0035 —— verifier 与 archive-gate 的双轨边界**：验收与归档是两道**不同**的门，各读各的工件：

| 轨 | 判据 | 工件 | 真源 |
|---|---|---|---|
| verifier | AC 是否逐条满足 | `.rddf/state/verifier/.ac-verdict-<change>.json`（判决缓存） | `_lib/verifier/` |
| archive gate | 判决缓存是否**新鲜且完整** | 同一份缓存 | `_lib/archive.sh::archive_gate_check` |

边界（写清楚就不容易互相顶替）：

- verifier 判「实现对不对」；archive gate **不重判 AC**，只判缓存可用（缺失 / 过期 / 不完整 ⇒ 拒绝归档）。
- 缓存的**唯一写入口**是 verifier；archive gate 只读。
- 缓存锚点是**实现分支 tip**，不是 `HEAD` —— 在 `openspec_tracked=false` 的仓里 HEAD 已被切回默认分支，
  用 HEAD 当锚点会把一份好缓存误判成过期。

**ADR-0060 —— ADR 形态门（增量模式）**：形态门判 ADR 是否越出「决策文档」边界（行数预算、必备章节、
Verification 章、备选方案表、过程日志、Status 行长度）。它原本是「永远 opt-in」的警告：本仓 163 项存量形态债里
有 56 项是事后补不了的 `missing_verification`（ADR-0060 的「不追溯」），所以清存量这条路走不通。

现在它是**增量门**（`fix-adr-shape-debt-convergence`）：

| 概念 | 落点 |
|---|---|
| 冻结账本（per-file × per-signal） | `docs/adr/.adr-shape-baseline.json`（163 项存量） |
| 增量判定 | `adr_shape_check.sh --all --diff-baseline` —— 只报基线外的新增 |
| ratchet | 基线**只降不升**：新增债务先修 ADR，不能记进账本 |
| CI | `.github/workflows/test.yml` 的「ADR shape gate」step（无 `if:`，实际执行） |
| 本地门 | `./test.sh --gates` 跑同一条命令（镜像门 `test_ci_local_mirror.py` 守住） |

判据本身**一条没放宽**（信号集 / 250 行预算 / 200 字符 Status 预算都不动）—— 增量的是**账本**，不是判据。

## `tribunal.py` (ADR-0008)

Multi-agent cross-validation. Given an artefact (proposal, design.md, etc.), it runs N reviewer agents and aggregates weighted scores. Sensitive content (paths, env vars, secrets) is sanitised via `_lib/loop/sanitizer.py` (imported as `skills._lib.loop.sanitizer`) before review.

Use cases:
- Verifying an improvement proposal's quality before it enters `improvement-approved.md`.
- Cross-checking a generated implementation plan against its source design.md.

Tribunal scores are advisory unless explicitly wired into a hard gate.

## `arch_quality_gate.py` (ADR-0018)

Four warning-level checks run on architecture artefacts (ADRs, gap analyses):

1. **alignment** — does the proposal reference existing ADRs (when relevant)?
2. **debt** — does it acknowledge trade-offs or technical debt?
3. **clarity** — is the rationale unambiguous?
4. **actionable** — does it produce a concrete next step?

Default: warnings are soft prompts. Set `STRICT_ARCH_GATE=yes` in env to upgrade warnings to errors (CI mode).

## `change_alignment.py` (ADR-0019)

Three warning-level checks run on a change proposal against the current architecture:

1. **refs_valid** — every ADR reference in `proposal.md` actually exists in `docs/adr/`.
2. **no_contradiction** — the change does not contradict an active ADR.
3. **task_traceability** — every `- [ ]` in `tasks.md` traces back to a `##` section in `proposal.md`.

Default: warnings. Set `STRICT_CHANGE_GATE=yes` for CI.

## How the Four Mechanisms Compose

```mermaid
graph LR
    P[Proposal] --> AG[arch_quality_gate]
    AG --> CA[change_alignment]
    CA --> T{tribunal}
    T -->|ok| A[archive]
```

Each live aggregator may invoke multiple checks. A phase only advances if all **error-level** checks pass.

## Adding a New Gate

1. Decide scope: arch artefact validation (`arch_quality_gate.py`), change alignment (`change_alignment.py`), doctor category (`skills/rdd-doctor/scripts/doctor_main.py::_GATES`), or archive gate (`_lib/archive.sh`).
2. Implement check as a function returning `(level, message)`.
3. Wire it into the chosen **live aggregator**'s check list (the old `gate.py` registration layer is retired — ADR-0068 D1). It must have a production call point, or be listed with a reason in `.rddf/config/gate-check-exemptions.txt` (guarded by `tests/unit/test_gate_aggregator_reachability.py`).
4. Add a test in `tests/unit/` (TDD — write the test first).
5. Document the check name in this file (so future readers know what `STRICT_*_GATE=yes` actually enables).

See [extension-points.md](extension-points.md) for the full pattern.

## Cross-references

- State model: [state-and-events.md](state-and-events.md)
- ADR index: `../adr/README.md`
