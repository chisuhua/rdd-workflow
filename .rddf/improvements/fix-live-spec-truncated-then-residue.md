---
优先级: P2
priority: P2
来源: "2026-12-25 ADR-0069 oracle 审查指出：6 段 `**语义要求**` carrier 被静默截断后，错误 THEN 已进入 3 份**活规范**真源（不只归档 delta）"
阶段: phase-2
分类: 质量门
类型: bugfix
状态: "已拆分（2026-12-27）→ 3 份 per-capability improvement：fix-live-spec-deferral-registration-then / fix-live-spec-worktree-build-hint-then / fix-live-spec-arch-handoff-cross-tree-then（本身不再实施）"
生成时间: 2026-12-25
主题: 阶段步骤化执行
依赖: ADR-0069（语义要求载体解析契约；配套改善 `fix-delta-carrier-semantic-parse`）
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**主题**: 阶段步骤化执行

## 架构依据

`openspec/specs/**` 是当前消费的**活规范真源**（tracked，`openspec/changes/` 为 untracked）。历史 P0 生成器对 6 段
`**语义要求**` chunk 静默取前 5 段，把「动作」段当成 THEN，真 THEN 被丢 ⇒ 错误 THEN 已落进活规范：

| 活规范文件 | 行 | 现状（错） | 应为 |
|---|---|---|---|
| `openspec/specs/deferral-registration/spec.md` | 15 | THEN `rddf doctor` runs | WHEN 合并 + THEN「reports one warning naming the file and the line」 |
| `openspec/specs/worktree-build-hint/spec.md` | 15 | THEN `the Phase 2 output is inspected` | WHEN 合并 + THEN「stderr contains the fixed hint line and stdout does not」 |
| `openspec/specs/arch-handoff-cross-tree-diagnostics/spec.md` | 15 / 24 | THEN「运行 arch 质量门」/「重新计算 planner feedback」 | WHEN 合并 + THEN「输出一条 artifact_root 相关的 notice…」/「该 feedback 被标记为 stale」 |

根因见 ADR-0069（`fix-delta-carrier-semantic-parse` 修解析器与存量 improvement）；本稿只处理**已落入活规范**的错误文本。

## 范围

**In Scope**:

- 以 3 份 improvement（`add-deferral-registration-guard` / `improve-worktree-build-hint` /
  `align-arch-state-root-diagnostics`）修正后的 carrier 为准，经 **MODIFIED delta** 修正 3 份活规范中的对应 Requirement
  （WHEN/THEN 与修正后的 carrier 一致；按 capability 分 change：`deferral-registration`、`worktree-build-hint`、
  `arch-handoff-cross-tree-diagnostics`）。
- 校验 `openspec validate --strict` 全绿。

**Out Scope**:

- 不改解析器（归 `fix-delta-carrier-semantic-parse`）；
- 不追溯改 `openspec/changes/archive/**`（untracked 历史工件）。

## Why

错误 THEN 不是「历史残留」，而是**活规范里当前生效的契约文本**（`rddf` 的 spec 单源真源）。
若不修，读规范的人/agent 会以错误的 THEN 为准（例如 `deferral-registration` 的 THEN 写成「rddf doctor runs」
而不是「报告 warning」）。oracle 在 ADR-0069 审查中指出「归档不可改不能成为保留错误活规范的借口」。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| A（推荐）按 capability 分 3 个 change，经 MODIFIED delta 修正 3 份活规范 | 合规走 delta 流程 | 推荐：与既有归档机制一致，可验证 |
| B 直接手改 `openspec/specs/**/*.md` | 绕过 delta | 拒绝：破坏「spec 单源经 delta 演进」流程，无 archived 证据 |
| C 不修（归「已知残留」） | no-op | 拒绝：活规范错文本继续保持错误 |

**推荐 A**。

### 具体动作

1. 对 3 个 capability 各起一个 change，carrier = 修正后的 improvement 的 5 段 carrier（或最小 MODIFIED 条目）。
2. 归档时经 `generate_spec_delta`（已修版）产出 MODIFIED delta；`openspec validate --strict` 全绿。

## Acceptance

- [ ] **AC-1** `openspec/specs/deferral-registration/spec.md` 的 THEN 为「it reports one warning naming the file and the line」（非 `rddf doctor` runs），WHEN 为「an improvement document contains a deferral statement without a registration target and `rddf doctor` runs」
- [ ] **AC-2** `openspec/specs/worktree-build-hint/spec.md` 的 THEN 为「stderr contains the fixed hint line and stdout does not」（非 `the Phase 2 output is inspected`）
- [ ] **AC-3** `openspec/specs/arch-handoff-cross-tree-diagnostics/spec.md` 两处 THEN 分别为「输出一条 artifact_root 相关的 notice…」与「该 feedback 被标记为 stale」
- [ ] **AC-4** `openspec validate --all` 0 ERROR（本仓 `--strict` 全仓 156 fail 属既有占位 Purpose WARNING，不归本稿口径）；三份 change 均经 MODIFIED delta 归档（存在 archived delta 证据）
- [ ] **AC-5** 归档后收口：`git status --short openspec/specs/` 为空且存在含 spec 路径的 commit（本仓 `git.openspec_tracked=false` ⇒ 归档不提交 `openspec/specs/**`）

## Capabilities

- **MUST**：3 份活规范的 4 条 Scenario 的 WHEN/THEN 等于对应 improvement 修正后的 carrier 语义。
- **MUST NOT**：不改解析器实现；不直接手改活规范绕过 delta 流程。

## Impact

- **触及**：3 份 `openspec/specs/<capability>/spec.md`（经 MODIFIED delta）、3 个 change。
- **风险**：低 —— 纯文本修正，语义以修正后 carrier 为准。
- **关联**：`.rddf/improvements/fix-delta-carrier-semantic-parse.md`、`docs/adr/ADR-0069-spec-delta-carrier-parse-contract.md`。

## 拆分记录（2026-12-27 · 立项前评审修订）

本稿原记「按 capability 分 change」，但 P0 的 `**delta**` 头行是**单 capability**（`delta_target_capability` 单值）⇒
单一 improvement 产不出 3 个 capability 的 delta。先例（`fix-canonical-root-contract-spec` /
`fix-canonical-root-wrapper-spec`）是 **per-capability 一份 improvement** ⇒ 本稿按 capability 拆为 3 份：

| capability | 子稿 | change 名 |
|---|---|---|
| `deferral-registration` | `fix-live-spec-deferral-registration-then` | 同名 |
| `worktree-build-hint` | `fix-live-spec-worktree-build-hint-then` | 同名 |
| `arch-handoff-cross-tree-diagnostics` | `fix-live-spec-arch-handoff-cross-tree-then` | 同名 |

同步修正 3 处判据（评审发现）：
- AC-1 原写「WHEN 含 tracings 前提」——`tracings` 全仓不存在（该字串仅此一处）⇒ 改为真实 WHEN 文本；
- AC-4 原写 `openspec validate --strict` 全绿——实测 `--specs --strict` = 25 passed / 156 failed（占位 Purpose
  等 WARNING 计入），且 3 份目标 spec 自身就 fail strict ⇒ 改为 `openspec validate --all` 0 ERROR（CI 同口径）；
- 补 AC-5（归档后收口 commit，本仓 `git.openspec_tracked=false` 归档不提交 `openspec/specs/**`）。
