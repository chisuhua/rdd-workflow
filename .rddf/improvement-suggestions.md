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
| [add-commit-gate-cmake-ctest-candidate](improvements/add-commit-gate-cmake-ctest-candidate.md) | P1 | 2026-12-28 CppTLM spoke 设施可达性审查实测：生成器 `CANDIDATES` 无 cmake/ctest 形态 ⇒ C++/CMake 仓落到 `pyproject.toml` 分支产出裸 `python3 -m pytest`（该仓裸 pytest 实测 120s 未完成 ⇒ 通用生成器会产出**不可用**声明，而 doctor 四面仍判绿）；且生成器输出键集合未与治理仓 `CommitGateDeclaration` schema 钉死 | 2026-12-28 | 待审 |
| [add-worktree-context-parity-check](improvements/add-worktree-context-parity-check.md) | P1 | 2026-12-28 CppTLM spoke 设施可达性审查实测：`git worktree add` 从 HEAD 建 ⇒ 被 gitignore 的子树不进 worktree（该仓 `.gitignore:64` 忽略 `openspec/changes/archive/`）⇒ 仓内判据读归档件 ⇒ worktree 必然假红（连两次人工 `cp -rn` 102 个目录才复跑绿）；现有 `_carry_artifacts` 只带当前 change 的 artifacts、`_p2_prereq_check` 用 `--untracked-files=no` 故意不看 ignored、doctor `gitignore_check` 只认 `openspec/` 与 `openspec/changes/` 两种整段排除（子路径排除 + `openspec_tracked` 未设 ⇒ 盲区） | 2026-12-28 | 待审 |
| [make-adr-namespace-and-pointer-gate-configurable](improvements/make-adr-namespace-and-pointer-gate-configurable.md) | P1 | 2026-12-28 CppTLM spoke 设施可达性审查实测：ADR 编号解析在 `arch_quality_gate.py:49` / `adr_index_generator.py:188-191` / `arch_audit_check.py:127` **三处各自硬编码 4 位数字** ⇒ 对系列命名仓（该仓 64 份 ADR 全为 `ADR-CEP-*`/`ADR-DGPU-*`/`ADR-X*`，`ADR-NNNN` 形态 0 份）全部失明 ⇒ `arch_alignment` **假绿**（existing=referenced=∅ ⇒ ghosts=∅）、`arch_audit_check` 报 `latest: ADR-0000` 误导摘要 ⇒ 该仓被迫自建整套 ADR 索引生成器 + 闸（双轨） | 2026-12-28 | 待审 |
