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
| [fix-session-lesson-mining-export-schema-drift](improvements/fix-session-lesson-mining-export-schema-drift.md) | P0 | 2026-12-27 会话记录复盘实测：opencode 会话库于 2026-11-24 换形状（assistant 正文从内联 `session_message.data.content[]` 挪进独立 `session_part` 表），`session_export.py` 未适配 ⇒ 近期会话导出仅 4 行（user 消息）、`mine_lessons.py` 候选 0 条；CI 一直为绿的原因是 `selftest.sh` 夹具与被测代码**同形**（自证绿）。第二缺陷：V1 回落按库而非按会话判定 ⇒ 旧会话导出 0 行 | 2026-12-27 | 待审 |
| [add-workflow-process-lesson-mining](improvements/add-workflow-process-lesson-mining.md) | P1 | 2026-12-27 会话记录复盘实测：现有 7 个检测器全为文本/报错类，**零流程信号**检测器；本机 `events.jsonl` 精确配对得 33 悬空 stage、8/15 `stage_verify` 无父、同会话 18 小时起 5 次 builder 收 0 次 —— 均为结构化信号，非文本可挖。附：skill 终点无通向 `.rddf/improvements/**` 的路径 | 2026-12-27 | 待审 |
| [fix-rddf-session-phase-lifecycle-consistency](improvements/fix-rddf-session-phase-lifecycle-consistency.md) | P1 | 2026-12-27 会话记录复盘实测：`check_heartbeat_timeouts` 置 `orphaned`、`abandon()` 置 `abandoned`、`update_session_status()` 置 `failed` 三条终态入边**都只改状态面不落 `phase_completed`** ⇒ 状态面终态 105 条 vs 事件面 23 条（**缺 82 条**），`rddf session show --events` 回放尾部 8 条全是「开始了没结束」。附：`stage_verify` 15 个中 8 个静默 `parent=None`；`.rddf/state/` 入库与 P4 判别力快照路径冲突 | 2026-12-27 | 待审 |
| [fix-improvement-generator-input-completeness](improvements/fix-improvement-generator-input-completeness.md) | P1 | 2026-12-27 改进稿普查实测：新建 brainstorm HARD-GATE 与 P0 proposal 生成器（ADR-0065）要求两套不同章节契约且**无跨契约断言**；408 份存量中 **145 份（35%）缺生成器唯一输入源「关键场景」**、11 份 5 段全缺，而生成器 `_extract_section` 缺段时**静默返回空串** ⇒ 可产出全空 proposal 且 `openspec validate` 不报错（假绿）。门禁逐份实跑 326/408 判失败，但该门禁是 pre-create only + CI 只跑合成夹具 ⇒ 落差对 CI 永远不可见 | 2026-12-27 | 待审 |
