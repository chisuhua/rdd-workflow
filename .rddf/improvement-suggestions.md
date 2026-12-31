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
| [lesson-mining-2026-12-29-每日会话教训候选-180-类-i17](improvements/lesson-mining-2026-12-29-每日会话教训候选-180-类-i17.md) | P1 | auto-handler from-issue (chisuhua/rdd-workflow#17)；**2026-12-31 用户决议**：不立项（占位稿未 brainstorm、候选未复核）⇒ 已推迟 | 2026-12-28 | 已推迟 |
| [lesson-mining-2026-12-30-每日会话教训候选-181-类-i18](improvements/lesson-mining-2026-12-30-每日会话教训候选-181-类-i18.md) | P1 | auto-handler from-issue (chisuhua/rdd-workflow#18)；**2026-12-31 用户决议**：不立项（占位稿未 brainstorm、候选未复核）⇒ 已推迟 | 2026-12-29 | 已推迟 |
| [fix-archive-moves-commit-and-amend-guard](improvements/fix-archive-moves-commit-and-amend-guard.md) | P0 | 用户报告 2027-01-01（沙箱实测复现，git 2.43.0）—— `commit_archive_moves` 的 `git add` 在「某 pathspec 匹配不到任何文件」形态下**整条失败且不 stage 任何东西**（`fatal: pathspec '…' did not match any files`，exit 128；两种触发形态：change 目录从未被 git 跟踪 / 项目无 `openspec/specs/`）⇒ 归档移动从未进入 git；随后无条件的 `git commit --amend --no-edit` 把 cleanup 的删除折进**上一个无关提交**并重写其 SHA（用户侧观察 2d455313 → 6f5dc9aa）⇒ change 内容从 git 历史删除却从未归档。含同源问题：空索引 amend 也会改 SHA、`archive_commit_sha` 悬空、脏检查用错仓库 | 2027-01-01 | 待审 |
