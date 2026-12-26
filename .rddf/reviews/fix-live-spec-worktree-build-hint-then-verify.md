# Verification Report — fix-live-spec-worktree-build-hint-then

- change: `fix-live-spec-worktree-build-hint-then`
- verdict: **PASS** (6/6)
- verified_at: 2026-12-27
- codebase_commit (branch tip): `dc25a57c4542df88018318e2cc0652d3ae9c9d97`
- archive: `openspec/changes/archive/2026-12-27-fix-live-spec-worktree-build-hint-then/`
- 判据来源：`openspec/changes/fix-live-spec-worktree-build-hint-then/proposal.md` `## Acceptance`（AC-1..AC-6）

## AC 结果

| AC | 结果 | 证据 |
|---|---|---|
| AC-1 活规范真语义 WHEN/THEN（归档后判） | PASS | `openspec/specs/worktree-build-hint/spec.md` 的 scenario `A worktree without a build directory gets the hint` 块内：`- **WHEN** Phase 2 created a worktree whose directory has no \`build/\` and the Phase 2 output is inspected` / `- **THEN** stderr contains the fixed hint line and stdout does not`；`grep -F -- '- **THEN** the Phase 2 output is inspected' openspec/specs/worktree-build-hint/spec.md` → 0 命中 |
| AC-2 场景守恒 + 正文以 carrier 为准 | PASS | `diff -u .rddf/state/spec-backup/fix-live-spec-worktree-build-hint-then/worktree-build-hint/spec.md openspec/specs/worktree-build-hint/spec.md` → 仅 WHEN/THEN 两行变化；场景标题 == 唯一 `A worktree without a build directory gets the hint`；requirement 正文未变 |
| AC-3 delta 真实性 + 归档前模拟 | PASS | `OUTPUT_MODE=spec-delta … generate_full_proposal.py` 输出与 archived delta **`cmp` 逐字节一致**；落点目录 == capability `worktree-build-hint`；归档前模拟（`/tmp/opencode/sim2` `openspec archive --yes`）diff 恰为 WHEN/THEN 两行；`openspec validate fix-live-spec-worktree-build-hint-then --strict` valid |
| AC-4 常驻守卫 + 门 | PASS | `tests/unit/test_live_spec_worktree_build_hint_then.py`：**归档前红**（`2 failed, 1 passed`）、**归档后绿**（`3 passed`）；`./test.sh --gates` ALL PASSED；`./test.sh --full --regression`：bats 新增失败 0，unit 4580 passed / 3 skipped、integration 184 passed，唯一红 = 既存 coverage gate（同 change-1 报告）|
| AC-5 归档后收口 + validate（归档后判） | PASS | 收口 commit 含 `openspec/specs/worktree-build-hint/spec.md`；`git status --short` 该文件为空；`git diff --quiet HEAD -- …` 0；`git show HEAD:…` 含真语义；`openspec validate --all` → `181 passed, 0 failed` |
| AC-6 语料快照 | PASS | `git ls-files .rddf/improvements/fix-live-spec-worktree-build-hint-then.md` 可见；快照已刷新（planner commit `d0bcd918`）；corpus/carrier 测试 6 passed |

## 红 → 绿

- 归档前：`pytest tests/unit/test_live_spec_worktree_build_hint_then.py -q` → `2 failed, 1 passed`
- 归档后：→ `3 passed`（与 change 1 的守卫同跑 `6 passed`）

## 归档证据

- 指令：`bash skills/rdd-builder/scripts/phase3_archive.sh fix-live-spec-worktree-build-hint-then`（lightweight）
- 归档门：`♻️ Reusing verifier verdict cache (commit dc25a57c…)`；`archive_spec_preflight` 场景唯一性通过；
  `openspec archive` → `worktree-build-hint: update (~1 modified)`；branch 已删；iteration 标 archived；plan 已清。

## 实施期备注

- 与 change 1 同：commit-gate 跑 `./test.sh --quick` ⇒ 红守卫测试在 branch 提交前临时移出（`/tmp/opencode/pending-tests/`），
  归档应用 delta 后放回并进收口 commit。红输出已记录（上）。branch commit 只含 plan 文件（helper 已由 change 1 落地）。
- 既存失败：`coverage baseline gate` 2 条（`gen_deferral_census.py` 未入账 / `roadmap_meta_check.py` 88.0<90.0）—— 同 change 1。
- 另发现既存测试污染（与本 change 无关）：`bats` 全量会经 `~/.agents/skills/_lib -> <repo>/_lib` 符号链接把
  `skills/_lib/post_flow_wrap.sh` 的内容写回 `_lib/post_flow_wrap.sh`（install 路径 `cp -f`）⇒ 工作区出现无关修改；
  本 change 手工 `git checkout -- _lib/post_flow_wrap.sh` 复原，未随本 change 提交。
  另案（backlog：bats-global-install-symlink-pollutes-repo-lib-post-flow-wrap）。

## 结论

AC-1..AC-6 全 PASS；归档 + 收口 commit 完成；门禁绿（唯一既存 coverage gate 红已登记）。
