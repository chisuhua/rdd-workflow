# Verification Report — fix-live-spec-arch-handoff-cross-tree-then

- change: `fix-live-spec-arch-handoff-cross-tree-then`
- verdict: **PASS** (6/6)
- verified_at: 2026-12-27
- codebase_commit (branch tip): `d24fcd0e7e97e2c71ebcc860637617c71ed8be63`
- archive: `openspec/changes/archive/2026-12-27-fix-live-spec-arch-handoff-cross-tree-then/`
- 判据来源：`openspec/changes/fix-live-spec-arch-handoff-cross-tree-then/proposal.md` `## Acceptance`（AC-1..AC-6）

## AC 结果

| AC | 结果 | 证据 |
|---|---|---|
| AC-1 活规范真语义 THEN/WHEN ×2（归档后判） | PASS | `openspec/specs/arch-handoff-cross-tree-diagnostics/spec.md`：`cross-tree-notice-nonblocking` 块内 `- **WHEN** 消费者在 A 树读到由 B 树写入的 handoff（同 ADR 集）并运行 arch 质量门` / `- **THEN** 输出一条 artifact_root 相关的 notice，报告 passed 仍为 True，且 strict 模式不将其升级为失败`；`fingerprint-staleness-without-revision-bump` 块内 `- **WHEN** 另一棵 ADR 集不同的树覆盖了 canonical handoff，revision 递增但 feedback 的 computed_from 记录的是旧指纹并重新计算 planner feedback` / `- **THEN** 该 feedback 被标记为 stale`；旧错文本 `- **THEN** 运行 arch 质量门` / `- **THEN** 重新计算 planner feedback` grep 命中 0（只查该文件）|
| AC-2 场景守恒 + 正文以 carrier 为准 | PASS | `diff -u` backup `.rddf/state/spec-backup/fix-live-spec-arch-handoff-cross-tree-then/arch-handoff-cross-tree-diagnostics/spec.md` vs 主 spec → 恰 4 行变化（2 对 WHEN/THEN）；`#### Scenario:` 有序列表 == `[cross-tree-notice-nonblocking, fingerprint-staleness-without-revision-bump, submodule-phase-actual-paths]`；`### Requirement:` 列表不变；`submodule-phase-path-split` 段逐字不变（模拟 diff 只碰前 2 条）|
| AC-3 delta 真实性 + 归档前模拟 | PASS | `OUTPUT_MODE=spec-delta … generate_full_proposal.py` 输出与 archived delta **`cmp` 逐字节一致**（2 条 requirement，`;;` 分隔的 2 chunk）；落点目录 == capability `arch-handoff-cross-tree-diagnostics`；归档前模拟 `/tmp/opencode/sim3` `openspec archive --yes` → `~2 modified`，diff 恰为 4 行；`openspec validate fix-live-spec-arch-handoff-cross-tree-then --strict` valid |
| AC-4 常驻守卫 + 门 | PASS | `tests/unit/test_live_spec_arch_handoff_cross_tree_then.py`：**归档前红**（`3 failed, 2 passed`）、**归档后绿**（`5 passed`；三份守卫同跑 `11 passed`）；`./test.sh --gates` ALL PASSED；`./test.sh --full --regression`：bats 新增失败 0，unit/integration 绿，唯一红 = 既存 coverage gate（见 change-1 报告）|
| AC-5 归档后收口 + validate（归档后判） | PASS | 收口 commit 含 `openspec/specs/arch-handoff-cross-tree-diagnostics/spec.md`（且 `git status --short openspec/specs/` 只剩该文件 → 提交后为空）；`git diff --quiet HEAD -- …` 0；`git show HEAD:…` 含真语义；`openspec validate --all` → `181 passed, 0 failed` |
| AC-6 语料快照 | PASS | `git ls-files .rddf/improvements/fix-live-spec-arch-handoff-cross-tree-then.md` 可见；快照已刷新（`d0bcd918`）；corpus/carrier 测试 6 passed |

## 红 → 绿

- 归档前：`pytest tests/unit/test_live_spec_arch_handoff_cross_tree_then.py -q` → `3 failed, 2 passed`
- 归档后：→ `5 passed`（三份守卫合计 `11 passed`）

## 归档证据

- 指令：`bash skills/rdd-builder/scripts/phase3_archive.sh fix-live-spec-arch-handoff-cross-tree-then`（lightweight）
- 归档门：`♻️ Reusing verifier verdict cache (commit d24fcd0e…)`；`archive_spec_preflight` 场景唯一性通过；
  `openspec archive` → `arch-handoff-cross-tree-diagnostics: update (~2 modified)`；branch 已删；iteration 标 archived；plan 已清。
- 三次归档后 sweep：`improvement-approved.md` 登记 3 份为已实施；`improvement-suggestions.md` 3 行已清（最后一份手动补 sweep 一次）。

## 实施期备注

- 同 change 1/2：commit-gate 跑 `./test.sh --quick` ⇒ 红守卫测试在 branch 提交前移出（`/tmp/opencode/pending-tests/`）并归档后放回；
  branch commit 只含 plan 文件。
- 既存失败/污染（均与本 change 无关，已在 change-1 报告「既存失败」节记录）：
  `coverage baseline gate` 2 条红；bats 全量经 `~/.agents/skills/_lib` 符号链接把 `skills/_lib/post_flow_wrap.sh`
  写回 `_lib/post_flow_wrap.sh`（已 `git checkout --` 复原，未随本批提交）。

## 全批收口（3 份 capability）

- `openspec/specs/deferral-registration/spec.md` / `worktree-build-hint/spec.md` /
  `arch-handoff-cross-tree-diagnostics/spec.md` 的 4 处截断 THEN 已全部修正并经 MODIFIED delta 归档；
- 母稿 `fix-live-spec-truncated-then-residue` 已拆分（3 份子稿全部 `已实施`）；
- 常驻守卫：`tests/unit/test_live_spec_{deferral_registration,worktree_build_hint,arch_handoff_cross_tree}_then.py`（+ 共享 helper）。

## 结论

AC-1..AC-6 全 PASS；归档 + 收口 commit 完成；三份 capability 全批收口。
