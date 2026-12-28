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
| [lesson-mining-mine_lessons-的-self_correction-guard_selfhit-把-tool-输出当-assistant-自述-93-77-误报-i14](improvements/lesson-mining-mine_lessons-的-self_correction-guard_selfhit-把-tool-输出当-assistant-自述-93-77-误报-i14.md) | P1 | auto-handler from-issue (chisuhua/rdd-workflow#14) | 2026-12-28 | proposed (auto-handler) |
| [lesson-mining-session_export-py-since-按会话-time_created-过滤-漏跨天会话消息-2026-12-26-实测-31-i15](improvements/lesson-mining-session_export-py-since-按会话-time_created-过滤-漏跨天会话消息-2026-12-26-实测-31-i15.md) | P1 | auto-handler from-issue (chisuhua/rdd-workflow#15) | 2026-12-28 | 待审 |
| [close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16](improvements/close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16.md) | P1 | auto-handler from-issue (chisuhua/rdd-workflow#16) | 2026-12-28 | 待审 |
| [test-manual-add-improve-from-issue-path-verification-i13](improvements/test-manual-add-improve-from-issue-path-verification-i13.md) | P1 | auto-handler from-issue (chisuhua/rdd-workflow#13) | 2026-12-28 | 待审 |
| [lesson-mining-2026-12-29-每日会话教训候选-180-类-i17](improvements/lesson-mining-2026-12-29-每日会话教训候选-180-类-i17.md) | P1 | auto-handler from-issue (chisuhua/rdd-workflow#17) | 2026-12-28 | proposed (auto-handler) |
