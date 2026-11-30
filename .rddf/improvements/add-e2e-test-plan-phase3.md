---
优先级: P1
来源: 2026-09-08 e2e-test-plan 主策略（docs/superpowers/specs/2026-09-08-e2e-test-plan-design.md）Phase
  3 — C-layer 4 skills 36 scenarios
阶段: v4.1 follow-up
分类: core-test
类型: feature
状态: "✅ **已完成并归档**（2026-09-08 归档）"
---
# add-e2e-test-plan-phase3 (C-layer 4 skills 36 scenarios)

> 提案已实施归档。规格见 `docs/superpowers/specs/2026-09-08-e2e-test-plan-design.md` §9 Phase 3。
> 4 个 scenario spec: `2026-09-08-rdd-{builder,verifier,arch,planner}-e2e-scenarios.md`。
> 实施 plan: `docs/superpowers/plans/2026-09-08-e2e-test-plan-phase3-c-layer-4-skills.md`。
> 归档: `openspec/changes/archive/2026-09-08-add-e2e-test-plan-phase3/`。
> D3 spec-delta: `openspec/specs/c-layer-4-skills/spec.md`（4 Scenarios）。

## 实施摘要

- 36 scenarios: 4 skill × 8/12 cases
- 4 bats files: rdd-builder 12 / rdd-verifier 8 / rdd-arch 8 / rdd-planner 8
- 36/36 mock mode 绿

## 后续 Phase

- Plan 4: CI 集成（.github/workflows/e2e-nightly.yml）
- Plan 5: 外部 testbed 联动文档
