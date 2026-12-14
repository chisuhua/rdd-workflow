# Roadmap

## Phase Skeleton
| Phase | Theme | Status | Started | Done |
|-------|-------|--------|---------|------|
| phase-1 | 完整多会话支持 | active | | |
| phase-1 | 定时循环与事件触发 | active | | |
| phase-1 | 提案生成阶段 — 自动跨仓分析 (A1/A2/A3) | active | | |
| phase-1 | 2026-08-26 文档与代码一致性审计后续修复 | active | | |
| phase-2 | 审批交互阶段 — 引导式 RFC 内容确认 (B1/B3/D2) | active | | |
| phase-2 | 编排能力完善 | active | | |
| phase-2 | 阶段步骤化执行 | active | | |
| phase-3 | 审批后自动发 RFC (C1/C2) | active | | |
| phase-3 | 流程定制层 | active | | |
| phase-4 | 多方对称 + 回归 (P1-P3, 后续) | active | | |
<!-- AUTO-INDEX -->

## Fragment Index (auto-generated)

### Phases
- `phase-1` — 完整多会话支持
- `phase-2` — 审批交互阶段 — 引导式 RFC 内容确认
- `phase-3` — 审批后自动发 RFC
- `phase-4` — 多方对称与回归

### Features
- `feat-fix-agent-interface-contracts` — 对外契约修复（v4 handoff 识别 / owns 可机读 / design.md 归属 / P2 commit gate 删除 / status 暴露 builder phase） (refs: phase-4)
- `feat-fix-archive-gaps-v2` — 第二波归档治理改进（ADR 索引自动同步 / CHANGELOG-USAGE 同步 / verifier-archive-gate 边界明确化 / 第 3 波 doc drift 清理） (refs: phase-1, phase-2, phase-3, phase-4)
- `feat-fix-audit-findings` — 2026-08-26 文档与代码一致性审计后续修复 (refs: phase-1, phase-2, phase-3, phase-4)
- `feat-fix-skill-manifest-drift` — 消除 skill 清单漂移与断言硬编码 —— manifest 三向对齐 + 7 个 identity-merge shim 的 __spec__ + 日期无关的 sprint 断言 (refs: phase-4)
- `feat-fix-test-isolation-and-hygiene` — 测试隔离与仓库卫生 — 测试零污染 + 根解析统一到 canonical resolver + 状态快照/worktree 垃圾清理 + doctor plan-tdd 降噪 (refs: phase-4)
- `feat-fix-v4-residue-contract` — 契约面 v4 残留修复 — 失败路由统一 rdd-builder + feedback schema 对齐 + 用户可见文案 + v4-residue 守卫 + schema 路径扫描扩展到代码 (refs: phase-4)
- `feat-rdd-doctor-coverage-completion` — rdd-doctor coverage completion — lazy-import refactor + CI 护送 14/22 + review-debt/roadmap-backup 新 category (refs: phase-2)
- `feat-rddf-layout-manifest` — rddf 布局单一真源 —— .rddf/ 机读清单 + layout 子命令 + doctor layout category + 散文由清单派生 (refs: phase-4)
- `feat-remove-dead-dup-layer` — 删除 skills/_lib 陈旧重复层 — iteration 副本 + 20 个 schema 副本 + 3 个失效代理 + 8 条死 dash 注册 + 修 populate 路径恢复被静默跳过的校验 (refs: phase-4)

### Objectives
- `objective-bypass-audit-hub-governance` — 统一 bypass audit + hub federation governance (status: deferred, priority: P2)
- `objective-onboard-new-skill` — 新增 skill 的标准化 onboarding 流程 (status: active, priority: P1)
- `objective-proposal-lifecycle-truth` — 提案产物与状态面的可信性 —— 立项产物一次成型 + 状态/队列不再静默失效 (status: active, priority: P0)

<!-- AUTO-SPRINT-START -->
## Current Sprint: sprint-2026-12

| Project | Phase | Priority | Feedback | Proposal |
|---------|-------|----------|----------|----------|
| 多方对称 + 回归 (P1-P3, 后续) | phase-4 | P2 | none | add-ai-context-bootstrap-exclusion |
| 流程定制层 | phase-3 | P1 | none | add-env-bootstrap-skill |
| 完整多会话支持 | phase-1 | P0 | needs-revision | add-guide-polling-loop-implementation |
| 多方对称 + 回归 (P1-P3, 后续) | phase-4 | P3 | none | add-layout-user-check-handoff-dirs |
| 流程定制层 | phase-3 | P1 | none | add-objective-tracking |
| 流程定制层 | phase-3 | P2 | none | add-planner-feedback-kind-checks |
| 流程定制层 | phase-3 | P2 | none | add-planner-feedback-lifecycle-drive |
| 流程定制层 | phase-3 | P2 | none | add-planner-feedback-schema-and-doctor |
| 多方对称 + 回归 (P1-P3, 后续) | phase-4 | P2 | none | add-review-debt-vocabulary-config |
| 流程定制层 | phase-3 | P1 | noted | add-skill-onboarding |
| 完整多会话支持 | phase-1 | P1 | none | add-stage-guide-e2e-cross-process-coverage |
| 多方对称与回归 | phase-4 | P1 | none | add-worktree-mode-chain-e2e |
| 多方对称与回归 | phase-4 | P1 | none | add-worktree-script-smoke-matrix |
| 多方对称与回归 | phase-4 | P1 | none | align-arch-state-root-diagnostics |
| 多方对称与回归 | phase-4 | P1 | none | align-arch-state-root-in-worktree |
| 完整多会话支持 | phase-1 | P1 | none | align-rddf-session-delegate-identity |
| 完整多会话支持 | phase-1 | P3 | none | cleanup-rddf-session-residue |
| 完整多会话支持 | phase-2 | P0 | resolved | complete-guide-orchestrator-flow |
| 多方对称 + 回归 (P1-P3, 后续) | phase-4 | P1 | none | fix-arch-audit-adr-pattern-hardcoded |
| 多方对称与回归 | phase-4 | P2 | none | fix-arch-version-consumer-drift |
| 编排能力完善 | phase-2 | P1 | none | fix-archive-artifact-sync-false-conflict |
| 编排能力完善 | phase-2 | P3 | none | fix-archive-prune-log-escape |
| 编排能力完善 | phase-2 | P2 | none | fix-archive-sibling-commit-semantics |
| 多方对称 + 回归 (P1-P3, 后续) | phase-4 | P3 | none | fix-doctor-baseline-freshness-spoke-script |
| 多方对称 + 回归 (P1-P3, 后续) | phase-4 | P2 | none | fix-doctor-review-debt-vendor-skip |
| 多方对称 + 回归 (P1-P3, 后续) | phase-4 | P1 | none | fix-doctor-state-schema-root |
| 多方对称 + 回归 (P1-P3, 后续) | phase-4 | P2 | none | fix-feature-view-active-fragment-no-change |
| 阶段步骤化执行 | phase-2 | P2 | none | fix-flow-drift-batch-1 |
| 多方对称 + 回归 (P1-P3, 后续) | phase-4 | P2 | none | fix-layout-class-mismatch-missing-entry |
| 编排能力完善 | phase-2 | P2 | none | fix-p0-delta-carrier-form-classifier |
| 编排能力完善 | phase-2 | P2 | none | fix-p0-improvement-change-name-coupling |
| 阶段步骤化执行 | phase-2 | P1 | none | fix-p3-verifier-gate |
| 阶段步骤化执行 | phase-2 | P1 | none | fix-phase3-cleanup-wiring |
| 多方对称 + 回归 (P1-P3, 后续) | phase-4 | P2 | none | fix-plan-tdd-archive-name-and-recency |
| 多方对称与回归 | phase-4 | P1 | none | fix-rdd-quick-ac-bridge |
| 多方对称与回归 | phase-4 | P2 | needs-revision | fix-rdd-quick-closeout-gaps |
| 编排能力完善 | phase-2 | P2 | none | fix-script-project-root-anchoring |
| 流程定制层 | phase-3 | P1 | none | fix-skill-post-install-discoverability |
| 多方对称与回归 | phase-4 | P2 | none | fix-stage-entry-root-alignment |
| 2026-08-26 文档与代码一致性审计后续修复 | phase-1 | P2 | none | fix-theme-doc-p0-source-contract-drift |
| 多方对称与回归 | phase-4 | P2 | none | fix-verifier-staged-context-anchor |
| 多方对称 + 回归 (P1-P3, 后续) | phase-4 | P2 | noted | fix-wallclock-perf-assertion-residue |
| 阶段步骤化执行 | phase-2 | P1 | none | fix-worktree-archive-path |
| 多方对称与回归 | phase-4 | P2 | none | fix-worktree-state-write-target |
| 编排能力完善 | phase-2 | P1 | none | fix-worktree-task-authority-readside |
| 编排能力完善 | phase-2 | P2 | none | own-planner-handoff-archive-prune |
| rdd-workflow | phase-3 | P1 | none | rdd-builder-auto-pick-mode |
| rdd-workflow | phase-3 | P2 | none | rdd-builder-phase0-llm-integration |
| 多方对称与回归 | phase-4 | P1 | none | rddf-layout-manifest |
| 阶段步骤化执行 | phase-2 | P2 | none | register-change-in-iteration |
| 完整多会话支持 | phase-1 | P2 | none | sync-session-field-rename-propagation |
| 完整多会话支持 | phase-3 | P1 | none | wave3-opencode-session-injection |
| 完整多会话支持 | phase-3 | P2 | none | wave3-phase-heartbeat-progressing |
| 完整多会话支持 | phase-3 | P2 | none | wave3-rddf-session-show-events |
| 流程定制层 | phase-3 | P2 | none | wire-builder-acfail-routing-to-planner-feedback |

### Unmapped (314)
- RDDF-0001-fix-rddf-session-import-path
- add-archive-post-commit-hook-and-force-flag
- add-auto-rfc-from-approve
- add-brainstorm-hardgate-enforcement
- add-change-content-review
- add-cli-coverage-rdd-doctor-roadmap-rdd-hub
- add-commit-gate-baseline-doctor-carrier
- add-commit-gate-baseline-known-failures
- add-commit-gate-declaration-bootstrap
- add-config-validation
- ... and 304 more

<!-- AUTO-SPRINT-END -->





