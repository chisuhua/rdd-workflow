# rdd-workflow Architecture

> **For:** Project maintainers + contributors. If you are a **user** of rdd-workflow in another project, start at `../ONBOARDING.md` instead.

This directory is the **current-architecture snapshot** for rdd-workflow. Every doc here describes the current state of the system and **the key structural seams** (modules, contracts, data flow). Decision rationale and alternatives belong to the ADRs — see [`../adr/README.md`](../adr/README.md). Implementation details (function signatures, line-by-line) live in code + docstrings.

For **decisions** behind the design, see [`../adr/README.md`](../adr/README.md). For **transient design artefacts** (specs, plans), see `../superpowers/specs/` and `../superpowers/plans/`.

## Doc Map

| Doc | Topic | Primary ADRs |
|-----|-------|--------------|
| [overview.md](overview.md) | System overview, module map, design principles | 0003, 0025, 0034 |
| [workflow-phases.md](workflow-phases.md) | Four-stage arch → planner → builder → verifier + handoffs (v4.0.1 per ADR-0043 + ADR-0048; supersedes v3.0 five-phase) + `rdd-quick` bypass (per ADR-0047, AMENDED per ADR-0048) + **LLM-augmented P0** (per ADR-0049) | 0003, 0024, 0025, 0034, 0043, 0044, 0047, 0048, 0049 |
| [roadmap-organization.md](roadmap-organization.md) | **NEW** Roadmap 内容组织:三层文件结构 + 主文档三大 sentinel 区域 + 唯一写入方矩阵 + Sprint/Phase 正交关系 + 主题状态词汇(roadmap 概念入门,2026-09-21 沉淀) | 0038, 0041, 0048 |
| [v4-pipeline-data-flow.md](v4-pipeline-data-flow.md) | **NEW (v4.0.1)** Complete path topology + data flow timeline + `recommended_route` advisory signal pipeline (companion to workflow-phases.md) | 0048 |
| [loop-engine.md](loop-engine.md) | 5 building blocks + loop/menu/hybrid modes | 0002, 0004 |
| [state-and-events.md](state-and-events.md) | 3-layer state model | 0006, 0016 |
| [rddf-layout.md](rddf-layout.md) | `.rddf/` 布局单一真源（机读清单 `RDFF_LAYOUT` + `rddf layout --json` + doctor `layout` category） | 0026 |
| [gates-and-quality.md](gates-and-quality.md) | gate / tribunal / arch_quality_gate / change_alignment | 0007, 0008, 0018, 0019 |
| [improvement-check-mechanisms.md](improvement-check-mechanisms.md) | Project-level (ADR-0014) vs workflow-level (ADR-0027) improvement checks, Oracle-reviewed gap analysis + 6-PR plan | 0014, 0027, 0029 |
| [skills-and-handoff.md](skills-and-handoff.md) | SKILL.md frontmatter, discovery, handoff contracts | 0016 |
| [multi-session.md](multi-session.md) | rddf-session lifecycle + conflict resolver | 0010, 0017 |
| [extension-points.md](extension-points.md) | How to add a skill / detector / action / CLI / ADR | 0021 |
| [hub-and-spoke-federation.md](hub-and-spoke-federation.md) | **NEW (2026-09-30)** Multi-project collaboration: Hub Repo + Projects V2 + cross-repo RFC/MCP/contract/deps via `report-issue`+`watch-hub`+`sync-hub`+`cross-repo-protocol`+`spoke-system-prompt-injection`. Migrated from `multi-project-ai-collaborative-development-gap-analysis.md` (deleted per ADR-0058). | 0030, 0031, 0032, 0029, 0058 |
| [layer-0-progressive-context.md](layer-0-progressive-context.md) | Layer 0 渐进式上下文注入：按阶段注入最小必要背景，替代全量注入 | 0052 |
| [rdd-arch-rdd-planner-integration.md](rdd-arch-rdd-planner-integration.md) | rdd-arch ↔ rdd-planner 横向编排契约与双向反馈闭环 | 0038, 0042 |
| [agent-role-alignment.md](agent-role-alignment.md) | 两层角色体系对齐：opencode 治理角色层 vs rdd-workflow 阶段技能层 —— 命名消歧 / 工件归属判定 / verifier 双落点 / 派发模型浅述 / `.rddf/` 治理位置速查 / 不复述清单 | 0028, 0034, 0037 |
| [historical-evolution.md](historical-evolution.md) | v1.0 → v4.x timeline + per-refactor motivation | — |

## Document Types and Boundaries

This table is the **single source of truth** for what each kind of architecture document owns.
It is **at least** these three types (illustrative, not exhaustive) — append a row when a new artifact type appears.

| Type | Location | Write | Do not write |
|------|----------|-------|--------------|
| `ADR` | `docs/adr/ADR-*.md` | What is decided; why it was decided this way; alternatives table (≥3 rows, conclusion column); consequences / trade-offs; checkbox-forward `## Verification` criteria; related / deviating ADRs + same-change sync requirement | Implementation steps; derivation / evidence; review / process log; queue / ledger counts |
| `theme doc` | `docs/architecture/*.md` | Current-state snapshot and mechanism truth: protocol field tables, state machines, invariants and decision rules, interface matrix, directory layout, operational flows | Decision rationale and alternatives argument — cite ADRs instead (`../adr/README.md`) |
| `implementation / process artifacts` | `openspec/changes/**/design.md`, `tasks.md`, `.rddf/plans/**` | Implementation steps, task breakdown, evidence and acceptance records | The decision record itself — do not invent decisions that live in no ADR; cite the ADR id |

Reconciliation: `design.md` interface lines (`定义|接口|提供：` / `使用|调用|依赖：`) are consumed by
`skills/deps/SKILL.md`; `design.md` must reference ADRs and anti-pattern keywords need ADR
justification (ADR-0019, `_lib/change_alignment.py`).

## Update Convention

When you add a new ADR, change an ADR's status (including `supersede`), or add a new skill or
handoff file, the corresponding `architecture/*.md` and `../adr/README.md` must be updated in the
**same change**. This prevents documentation drift. Sync is one-way: editing a theme doc does not
require editing an ADR. `docs/adr/README.md` is maintained by `_lib/adr_index_generator.py`
(guarded by `tests/unit/test_adr_index_gate.py`); do not hand-edit its index block.

## When This Doc Set Was Last Refreshed

The doc set was last regenerated from live code as of **v4.0.0** (post ADR-0060). See `historical-evolution.md` for the full version history and `../adr/README.md` for the decision index.

> **Self-check before touching this directory**: the Doc Map table above must list every `*.md` file in this
> directory (count them with `ls docs/architecture/*.md | wc -l`), and every version / count written in these
> docs must be derivable from `package.json`, `ls skills/`, or `ls docs/adr/` — hand-written versions rot silently.
