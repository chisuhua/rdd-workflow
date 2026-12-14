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
| [add-planner-feedback-kind-checks](improvements/add-planner-feedback-kind-checks.md) | P2 | 2026-12-14 追踪 planner→arch 反馈通道实测 —— `VALID_KINDS` 4 种只实现 1 种（221/221 全 `unmapped_proposal`）；本仓现有三类真实漂移（handoff adr_count 31 vs 磁盘 68 / 2 个 Theme 悬空 / 4 个 Theme 空转）无人报 | 2026-12-14 | 待审查 |
| [add-planner-feedback-schema-and-doctor](improvements/add-planner-feedback-schema-and-doctor.md) | P2 | 2026-12-14 `planner_feedback.py:8` 引用的 `_lib/schemas/planner_feedback_schema.json` 不存在；畸形条目被 `FeedbackEntry(**e)` 静默跳过 ⇒ 列表/计数不一致；doctor 28 个 category 无一覆盖该文件 | 2026-12-14 | 待审查 |
| [wire-builder-acfail-routing-to-planner-feedback](improvements/wire-builder-acfail-routing-to-planner-feedback.md) | P2 | 2026-12-14 ADR-0043 §5 + 两份 SKILL.md 记载的 builder→arch `ac-fail` 路由三处断链（CLI 无 `--accept-builder-source` / `route_feedback` 无调用方 / 写入形态不合法） | 2026-12-14 | 待审查 |
| [add-planner-feedback-lifecycle-drive](improvements/add-planner-feedback-lifecycle-drive.md) | P2 | 2026-12-14 反馈池 221 条全 open、ack/resolved/dismissed 各 0（最早 2026-09-22）；无脚本推动迁移、无阶段必然读取、无细粒度清理 | 2026-12-14 | 待审查 |
