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
| [add-delegate-session-leak-visibility](improvements/add-delegate-session-leak-visibility.md) | P3 | 2026-12-16 change `cleanup-rddf-session-residue` Out Scope 登记（原出处 ADR-0064「后果/代价」段 + change-1 proposal 后续挂点表）—— delegate 记录被 `kill -9` 后如何在 `sessions list` / gc 中被发现（性质：功能新增，不在清理稿里做） | 2026-12-16 | 待审查 |
| [wire-review-debt-gate-phase25](improvements/wire-review-debt-gate-phase25.md) | P1 | 2026-12-20 验收覆盖缺口审计 G-2（`.rddf/reviews/verify-gap-audit-2026-12-20.md`）—— `check_review_debt_recorded` 生产路径零调用：docstring 自述调用方 `skills/guide-ship/scripts/ship_review.sh` 已随 v4 改名消失（`find . -name "ship_review*.sh"` 空），现役 `phase2_5_review.sh` 无 `review_debt` 引用，`_lib/gate.py:340` 自标 @deprecated 且未注册进 `_DEFAULT_CHECKS`；测试标题声称测调用、测试体只直调函数 ⇒ CI 绿灯固化失效假设。是 `fix-review-debt-recorded-gate`（2026-08-24 归档）的回归，非重复 | 2026-12-20 | 待审查 |
| [add-test-coverage-baseline-gate](improvements/add-test-coverage-baseline-gate.md) | P2 | 2026-12-20 验收覆盖缺口审计 G-3 —— 全仓无覆盖率采集（无 `.coveragerc`/`setup.cfg`，`test.sh`+CI+`requirements.txt` 零 `--cov` 命中），`ship_done.tests_pass` 只判 pass/fail 且该门未接线；沿用 `KNOWN_FAILURES.txt`/`KNOWN_UNEVALUATED.txt` 的 shrink-only 形态做 per-module 基线，不设绝对阈值 | 2026-12-20 | 待审查 |
| [wire-gate-mechanism-transitions](improvements/wire-gate-mechanism-transitions.md) | P1 | 2026-12-20 验收覆盖缺口审计 G-4 —— `_DEFAULT_CHECKS` 17 项（含 ADR-0019 三项 change↔ADR 对齐）已注册但 `verify_transition` 无生产调用方（grep 只命中自身与文档示例）；`plan_done_gate.sh` 不存在；CI 两个同名 step 实际只跑 pytest，与 `ADR shape gate` 真跑本仓数据形成对照。三选一 (a)接流程/(b)接CI/(c)退役 属架构决策 ⇒ **已决：`chosen: c`（`ADR-0068` D1，2026-12-20）**；本稿随之收窄为 change `retire-gate-mechanism-registry`（D1/D4/D5），D2/D3 接线归 `align-gate-at-archive` | 2026-12-20 | 待审查 |
| [fix-verifier-ac-source-adr-gap](improvements/fix-verifier-ac-source-adr-gap.md) | P1 | 2026-12-20 验收覆盖缺口审计 G-1 —— AC 唯一来源是 proposal.md（`parse_acs(proposal_path)`，`_lib/verifier/*.py` 无读 ADR 路径）；实测 58 个 ADR 缺可用判据（`missing_verification:56` + `verification_section_empty:2`，已冻结进基线）；「0 个 AC」三套口径互不一致（SKILL.md:319 pass-through / CLI:302 pending / gate:400 complete=True 放行）⇒ 验收通过不蕴含架构承诺被验过。**已决：`chosen: exclude + 映射闭合`（`ADR-0068` D6/D7，2026-12-20）**，本稿对应 change `align-gate-at-archive` | 2026-12-20 | 待审查 |
