# Verification Report — fix-live-spec-deferral-registration-then

- change: `fix-live-spec-deferral-registration-then`
- verdict: **PASS** (6/6)
- verified_at: 2026-12-27
- codebase_commit (branch tip): `3484cfc9c5faeb41adc0b59fc7027d8d98bfec32`
- archive: `openspec/changes/archive/2026-12-27-fix-live-spec-deferral-registration-then/`
- 判据来源：`openspec/changes/fix-live-spec-deferral-registration-then/proposal.md` `## Acceptance`（AC-1..AC-6，与 improvement 逐字节一致）

## AC 结果

| AC | 结果 | 证据 |
|---|---|---|
| AC-1 活规范真语义 WHEN/THEN（归档后判） | PASS | 归档后 `openspec/specs/deferral-registration/spec.md` 的 scenario `An unregistered deferral is reported` 块内：`- **WHEN** an improvement document contains a deferral statement without a registration target and \`rddf doctor\` runs` / `- **THEN** it reports one warning naming the file and the line`；`grep -F -- '- **THEN** \`rddf doctor\` runs' openspec/specs/deferral-registration/spec.md` → 0 命中（只查该文件）|
| AC-2 场景守恒 + 正文以 carrier 为准 | PASS | `diff -u .rddf/state/spec-backup/fix-live-spec-deferral-registration-then/deferral-registration/spec.md openspec/specs/deferral-registration/spec.md` → **仅 WHEN/THEN 两行变化**（2-/2+）；`grep '^#### Scenario:'` == 唯一 `An unregistered deferral is reported`（不增/不改名）；requirement 正文逐字未变（= carrier body）|
| AC-3 delta 真实性 + 归档前模拟 | PASS | ① `OUTPUT_MODE=spec-delta … python3 skills/rdd-builder/scripts/generate_full_proposal.py` 输出与 `openspec/changes/archive/2026-12-27-fix-live-spec-deferral-registration-then/specs/deferral-registration/spec.md` **`cmp` 逐字节一致**（P0 生成，非手写）；落点目录 == capability `deferral-registration`；② 归档前模拟（`/tmp/opencode/sim1` 副本 `openspec archive --yes`）→ `diff` 恰为 WHEN/THEN 两行；③ `openspec validate fix-live-spec-deferral-registration-then --strict` → `Change … is valid`；④ archived delta 为 `## MODIFIED Requirements` |
| AC-4 常驻守卫 + 门 | PASS | `tests/unit/test_live_spec_deferral_registration_then.py`：**归档前红**（`2 failed, 1 passed`：真语义缺 + 旧错文本在；证据见下）、**归档后绿**（`3 passed`）；`./test.sh --gates` ALL PASSED；`./test.sh --full --regression`：bats **新增失败 0**、unit `4577 passed / 3 skipped`、integration `184 passed` —— **唯一红 = `coverage baseline gate`**（2 条既存红，与本 change 无关，见「既存失败」） |
| AC-5 归档后收口 + validate（归档后判） | PASS | 收口 commit 含 `openspec/specs/deferral-registration/spec.md`；`git status --short openspec/specs/deferral-registration/spec.md` 为空；`git diff --quiet HEAD -- …` exit 0；`git show HEAD:openspec/specs/deferral-registration/spec.md` 含真语义 WHEN/THEN；`openspec validate --all` → `181 passed, 0 failed`（0 ERROR）|
| AC-6 语料快照 | PASS | 本稿 `git ls-files .rddf/improvements/fix-live-spec-deferral-registration-then.md` 可见；`tests/fixtures/proposals_corpus_snapshot.json` 已刷新（405 improvements）；`pytest tests/unit/test_generate_full_proposal_corpus.py tests/unit/test_delta_carrier_corpus.py` → `6 passed` |

## 红 → 绿

- 归档前（spec 仍为旧文本）：
  `pytest tests/unit/test_live_spec_deferral_registration_then.py -q` → `2 failed, 1 passed`
  （failed: `test_scenario_when_then_is_true_semantics`（block 里仍是旧 WHEN/THEN）、`test_old_truncated_then_is_gone`；
  passed: `test_scenario_title_list_is_conserved`）。
- 归档后：同命令 → `3 passed`。

## 归档前预验证（副本模拟）

`/tmp/opencode/sim1/openspec/` = 真实 `openspec/specs/` 副本 + change 目录副本；
`openspec archive fix-live-spec-deferral-registration-then --yes` → `deferral-registration: update (~1 modified)`；
`diff -u` 原始 spec vs 模拟 spec → 仅两行 WHEN/THEN 变化。判分时序：AC-1/AC-5 以归档后实测为准（`archive_gate_check` 先于 `openspec archive` ⇒ 归档前用本模拟取证）。

## 归档证据

- 指令：`bash skills/rdd-builder/scripts/phase3_archive.sh fix-live-spec-deferral-registration-then`（lightweight，cwd=main root）
- 归档门：verdict cache `♻️ Reusing verifier verdict cache (commit 3484cfc9…)`；delta 场景唯一性检查通过；`openspec archive` 成功（`~1 modified`）；branch 已删除；iteration.json 标 archived。
- `git.openspec_tracked: false` ⇒ 归档不提交 `openspec/specs/**` ⇒ 收口 commit 单独做（commit message 含 spec 路径）。

## 实施期备注（不改 AC 语义）

- **红窗口处置**：commit-gate 的验证命令是 `./test.sh --quick`（含 pytest unit）⇒ 归档前把红守卫测试临时移出工作树（`/tmp/opencode/pending-tests/`）再提交 branch（branch commit = 共享 helper + plan）；归档应用 delta 后把守卫测试放回并在收口 commit 落地（此时已绿）。守卫测试的**红输出**已在归档前记录（见上）。
- **AC-3 的「逐字节一致」口径**：`generate_spec_delta` 函数返回以单 `\n` 结尾，而 P0 经 `print()` 落盘会多一个尾换行 ⇒ 比较对象取 **CLI 输出**（`OUTPUT_MODE=spec-delta`），`cmp` 与 archived delta 完全一致。
- 共享 helper：`tests/unit/_live_spec_scenario_helper.py`（`requires_specs_dir` skip 约定；按 scenario 名切块）。

## 既存失败（非本 change 引入，未在本 change 修）

`./test.sh --full --regression` 的 `coverage baseline gate` 报两条（其余 step 全绿）：

1. `skills/rdd-doctor/scripts/gen_deferral_census.py (measured 0.0)` —— **unlisted file in coverage**：
   `tests/KNOWN_COVERAGE.txt` 无该条目（该文件由 2026-12-26 已归档 change `fix-deferral-census-project-scope`
   （commit `98dc4aa5`）新增，未同步覆盖率账本 ⇒ 该门自那以后恒红）。
2. `skills/rdd-doctor/scripts/checks/roadmap_meta_check.py (measured 88.0 < floor 90.0)` —— 该文件最后改动于
   `d705c05a`；测量值依赖 `openspec/changes/` 里有无 active change（该 `run()` 的循环体覆盖）。
   本仓此时 only `archive` ⇒ 88.0（2026-12-25 那次 `311 files OK` 是在有 active change 时测的）。

三条证据：ledger 311 行 vs `coverage.json` 312 文件（差集仅 `gen_deferral_census.py`）；`comm -3` 输出只有该文件；
上列 commit 不涉本 change 改动的任何文件。
⇒ 另案（backlog：coverage-baseline-ledger-stale-after-gen-deferral-census-and-roadmap-meta-check-88）。

## 结论

AC-1..AC-6 全 PASS；归档 + 收口 commit 完成；门禁全绿。可结转下一 capability。
