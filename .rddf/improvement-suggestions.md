# 提案池（待架构讨论）

> design 阶段输入。guide-design 逐个审查，批准后添加到 `improvement-approved.md`。
>
> **生命周期**: 提案从此文件创建 → design 审查 → 批准/拒绝/延迟 → 移至 `improvement-approved.md` 等待实施 → 实施后归档。
> **自动清理**: 提案被批准或实施后，`sync_suggestions()` 会自动从本表移除该行（不再停留）。
> **手动审计**: 已批准 / 已实施条目由 `sync_suggestions()` 自动移出本表；其余过期条目需手工删除对应行。
> **依赖记录**: `fix-orphan-hub-gates-wiring`（P1）阻塞于 `fix-adr-0031-safety-gate-substantiation`（P0）— audit log 须先非空，`check_cross_repo_approvals` 才能验证。

| 提案 | 优先级 | 来源 | 添加时间 | 状态 |
|------|--------|------|----------|------|
| [fix-spec-backup-dir-unbounded-growth](improvements/fix-spec-backup-dir-unbounded-growth.md) | P3 | 2026-11-30 change `fix-worktree-archive-artifact-integrity` 实施期登记（critic S6）—— 归档前的目标 spec 备份 `.rddf/state/spec-backup/<change>/<cap>/spec.md` **无任何清理策略**（无 TTL / 无上限 / 归档成功也不删）⇒ 随归档次数单调增长。**2026-12-01 复核**：机制已生效（复现写盘成功），累积量当前为 0（备份机制与首次归档的 change 同一 commit ⇒ 那次归档时备份代码尚未落地）⇒ 推迟 + 重估条件（累计 ≥10 个 change 目录 / 单份 MB 级 / 出现磁盘占满导致的归档失败） | 2026-11-30 | 已推迟 |
| [fix-lint-deferred-findings](improvements/fix-lint-deferred-findings.md) | P2 | 实施「本地门镜像 CI」时实测（2026-11-19 ruff 0.17.5 vs 0.15.22）；**2026-12-14 复核**：当前工具链 ruff 0.15.22 下发现数已漂移（39 ≠ 37）⇒ AC-1 的「可复现清单」须按版本重述 | 2026-11-19 | 已推迟 |
| [v5-roadmap-auto-refresh-hook](improvements/v5-roadmap-auto-refresh-hook.md) | P3 | 2026-09-29 fix-roadmap-phase-objective-parser 修复后续（update_objectives_sentinel 已就位但需手动触发） | 2026-09-29 | 已推迟 |
| add-delegate-session-leak-visibility | P3 | 2026-12-16 change `cleanup-rddf-session-residue` Out Scope 登记（原出处 ADR-0064「后果/代价」段 + change-1 proposal 后续挂点表）—— delegate 记录被 `kill -9` 后如何在 `sessions list` / gc 中被发现（性质：功能新增，不在清理稿里做） | 2026-12-16 | 待审查 |
| [fix-proposal-generator-acceptance-criteria-alias](improvements/fix-proposal-generator-acceptance-criteria-alias.md) | P1 | 2026-12-17 OpenCode 会话调用史复盘（ses_d81f85e0）—— generator 漏匹配 `## Acceptance Criteria` 导致 proposal AC 落 TBD | 2026-12-17 | 待审查 |
| [fix-phase2-scripts-pkg-root-global-install](improvements/fix-phase2-scripts-pkg-root-global-install.md) | P1 | 2026-12-17 OpenCode 会话调用史复盘（ses_d7dd3030）—— 全局安装 symlink 布局下 phase2/2.5 pkg/state root 解析回落 pwd | 2026-12-17 | 待审查 |
| [fix-openspec-tracked-config-from-package-root](improvements/fix-openspec-tracked-config-from-package-root.md) | P1 | 2026-12-17 OpenCode 会话调用史复盘—— 目标项目无 `_lib/project_config.sh` 时 openspec_tracked 被静默忽略 | 2026-12-17 | 待审查 |
| [fix-archive-gate-role-switch-guidance](improvements/fix-archive-gate-role-switch-guidance.md) | P2 | 2026-12-17 OpenCode 会话调用史复盘—— P3 archive gate 失败缺少 verifier 角色切换指引 | 2026-12-17 | 待审查 |
| [fix-worktree-merge-untracked-p0p1-artifacts](improvements/fix-worktree-merge-untracked-p0p1-artifacts.md) | P2 | 2026-12-17 OpenCode 会话调用史复盘（ses_d81f85e0）—— 主仓未跟踪 P0/P1 产物与 worktree 合并归档冲突 | 2026-12-17 | 待审查 |
| [fix-roadmap-reindex-fix-hint](improvements/fix-roadmap-reindex-fix-hint.md) | P2 | 2026-12-17 OpenCode 会话调用史复盘—— doctor/roadmap fix_hint 指向不存在的 `rddf roadmap --reindex` | 2026-12-17 | 待审查 |
| [fix-iteration-tasks-snapshot-midflow](improvements/fix-iteration-tasks-snapshot-midflow.md) | P3 | 2026-12-17 OpenCode 会话调用史复盘—— iteration tasks_done 在 P2.5/执行中途陈旧（P1/P2 快照外无刷新） | 2026-12-17 | 待审查 |
| [fix-phase2-5-review-noninteractive](improvements/fix-phase2-5-review-noninteractive.md) | P3 | 2026-12-17 OpenCode 会话调用史复盘—— phase2_5_review 非交互场景需手工 pipe，缺少可诊断兜底 | 2026-12-17 | 待审查 |
