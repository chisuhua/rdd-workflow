---
优先级: P2
priority: P2
来源: "母稿 fix-live-spec-truncated-then-residue（2026-12-27 按 capability 拆为 3 份）；根因 ADR-0069（2026-12-25 oracle 审查）"
阶段: phase-2
分类: 质量门
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-27 归档） · 原记录：已批准（2026-12-27 · 母稿拆分 · metis 1 轮已并入）"
生成时间: 2026-12-27
主题: 阶段步骤化执行
依赖: ADR-0069（语义要求载体解析契约）；母稿 fix-live-spec-truncated-then-residue
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# fix-live-spec-worktree-build-hint-then

**主题**: 阶段步骤化执行 —— worktree-build-hint 活规范的「截断 THEN」残留修正

**delta**: modified worktree-build-hint
**语义要求**: Worktree creation SHALL announce a missing build directory | When Phase 2 creates a worktree that has no `build/` directory, it SHALL print one fixed-text hint line on stderr telling the agent that the first build may be slow and that it should run the build as a background task instead of polling with sleep. The hint SHALL NOT appear when a `build/` directory exists, the detection SHALL be read-only, and no execution behaviour SHALL change. | A worktree without a build directory gets the hint | Phase 2 created a worktree whose directory has no `build/` and the Phase 2 output is inspected | stderr contains the fixed hint line and stdout does not

## metis 结论（planner 阶段固定审查者 · 批 1 轮 · 覆盖本批 3 份草稿）

本轮覆盖：本稿 + `fix-live-spec-deferral-registration-then` + `fix-live-spec-arch-handoff-cross-tree-then`（批级 finding 在三份逐条登记）。

| # | metis finding | 处置 |
|---|---|---|
| M-1 | AC-1「全仓 grep 0 命中」不可满足（improvement 自引 / 归档旧 delta / 测试自身都含旧错文本） | **采纳**：AC-1 收窄为**只查** `openspec/specs/worktree-build-hint/spec.md` + 确切 `grep -F` 命令 |
| M-2 | 判分时序未分层：`archive_gate_check` 在 `openspec archive` **之前**跑，verdict 也在之前写 ⇒ AC-1/3/5 归档前必 fail | **采纳**：AC-1/3/5 标「归档后判」；另加「归档前 = 副本模拟应用 delta」预验证口径 |
| M-3 | 「场景守恒」baseline 不明 | **采纳**：baseline = `.rddf/state/spec-backup/<change>/worktree-build-hint/spec.md`（`archive_spec_preflight` 备份） |
| M-4 | 缺「delta 由生成器产出」可判据 | **采纳**：AC-3 加 `generate_spec_delta(<本稿>)` 逐字节一致 + 落点目录 == capability 名 |
| M-5 | `./test.sh --gates` 不跑 pytest unit ⇒ 守卫测试不会被跑 | **采纳**：AC-4 明列 `python3 -m pytest tests/unit/<test> -q` + `./test.sh --full --regression` |
| M-6 | 缺「新 improvement 入库 + 语料快照刷新」 | **采纳**：AC-6（`git ls-files` 可见 + 快照刷新 + corpus/carrier 测试绿） |
| M-7 | AC-5「存在含该路径的 commit」历史已真；整目录 status 会被兄弟 change 干扰 | **采纳**：单文件 + `git diff --quiet HEAD -- <spec>` + `git show HEAD:<spec>` 含真语义 + 收口 commit 晚于归档 |
| M-8 | 「不手改主 spec」与 plan 的 `Files: Modify: openspec/specs/<cap>/spec.md` 字面相冲 | **采纳**：plan 注明该文件是「归档应用产物、不由人编辑」；AC-5 同时断言非手改 |
| M-9 | 红测试先于修复进默认分支 ⇒ 红窗口 | **采纳**：明说红窗口（merge → 归档 → 收口 commit 连续执行）；红→绿两段输出落 verify 报告 |
| M-10 | 三份守卫测试重复切块 helper | **采纳**：共享 helper `tests/unit/_live_spec_scenario_helper.py` |
| M-11 | 母稿 + `improvement-suggestions.md` 登记漂移 | **采纳**：`improvement-suggestions.md` 行改指 3 份子稿（母稿不再作为可立项项） |
| M-12 | 3 个 change 共享 `openspec/specs/**` 写面 ⇒ 串行 | **采纳**：三份 change **串行**归档；AC-5 单文件判据 |
| M-13 | 缺归档失败回滚 | **采纳**：失败 `git restore openspec/specs/worktree-build-hint/spec.md`（specs tracked） |
| M-14 | 缺前置步骤（P0 生成 change / P1 tasks / rdd-verify verdict） | **采纳**：`## 具体动作` 补全链（P0 → P1 → 预验证 + verdict → 归档 → 收口） |
| M-15 | 候选方案表/A…C 逐字重复 | **部分采纳**：三份 `候选方案` 压成一行结论；`架构依据` 保留（各稿独立可读） |
| M-16 | 守卫测试在无 `openspec/specs/` 环境会 FileNotFoundError | **采纳**：沿用 `requires_specs_dir` skipif 约定 |
| M-17 | AC 措辞三份不一致 | **采纳**：AC-2 三份统一措辞（受影响 requirement 正文 == carrier `body` 逐字） |

## 架构依据

`openspec/specs/**` 是当前消费的**活规范真源**（tracked）。旧 P0 生成器对 6 段 `**语义要求**` chunk
静默取前 5 段，把「动作」段当成 THEN、真 THEN 被丢（根因/契约见 ADR-0069 / 已归档 change
`fix-delta-carrier-semantic-parse`）⇒ 错误 THEN 已落进活规范：

| 位置 | 现状（错） | 应为 |
|---|---|---|
| `openspec/specs/worktree-build-hint/spec.md:15` | `- **THEN** the Phase 2 output is inspected` | `- **THEN** stderr contains the fixed hint line and stdout does not`（WHEN 合并 `and the Phase 2 output is inspected`） |

本稿的 `**语义要求**` 即已归档改善 `improve-worktree-build-hint` 修正后 carrier 的 5 段（逐字一致）。

## 范围

**In Scope**:

- 经 **MODIFIED delta** 修正 `openspec/specs/worktree-build-hint/spec.md` 的 requirement
  `Worktree creation SHALL announce a missing build directory`（scenario `A worktree without a build directory gets the hint`）
  的 WHEN/THEN → carrier 真语义值；
- change-local delta 由 `generate_full_proposal.generate_spec_delta` 从本稿 `**delta**` + `**语义要求**` 产出
  （不手写 delta）；落点目录名 == capability 名（`worktree-build-hint`）；
- 常驻回归守卫：`tests/unit/test_live_spec_worktree_build_hint_then.py`（共享 helper
  `tests/unit/_live_spec_scenario_helper.py`；沿用 `requires_specs_dir` skip 约定）；
- `openspec validate --all` 0 ERROR；`openspec validate <change> --strict` valid；`./test.sh --gates` 绿 +
  `./test.sh --full --regression` 新增失败 0。

**Out of Scope**:

- 不改解析器（归 `fix-delta-carrier-semantic-parse`，已归档）；
- 不追溯改 `openspec/changes/archive/**`（untracked 历史工件）；
- 不改另外 2 个 capability（兄弟稿 `fix-live-spec-deferral-registration-then` /
  `fix-live-spec-arch-handoff-cross-tree-then`）；
- 不手改 `openspec/specs/**`（必须经 delta + `openspec archive`）；
- 不钉「副本 == 源 carrier」的常驻守卫（属 `fix-delta-carrier-semantic-parse` 面）。

## Why

错误 THEN 不是「历史残留」而是**活规范里当前生效的契约文本**；改写后读规范的人/agent 才会看到
「stderr 有固定提示行且 stdout 没有」而不是「the Phase 2 output is inspected」。改法必须走 delta
（改成 ADDED 同名 requirement 会被 `archive_spec_preflight` 拒），按 capability 分 change 与既有归档机制一致。

## What Changes

候选方案：**A（推荐）经 MODIFIED delta 修正**；B 直接手改 `openspec/specs/**`、C 不修 —— 均拒
（破「spec 单源经 delta 演进」/ 保持错文本）。详见 `.rddf/improvements/fix-live-spec-truncated-then-residue.md`。

### 具体动作

1. **P0 立项**：本稿（`**delta**` + `**语义要求**`）→ change-local `## MODIFIED Requirements` delta；新
   improvement 入库（`git add`）+ 刷新 `tests/fixtures/proposals_corpus_snapshot.json`；
2. **P1**：`design.md` / `tasks.md`（全勾）；
3. **归档前预验证**：临时副本上把 change-local delta 应用到主 spec 副本 ⇒ 断言真语义 WHEN/THEN + 场景守恒 +
   旧错文本 0 命中；写 verdict cache（`rddf rdd-verify`）；
4. **归档**：`phase3_archive.sh` → `openspec archive` 应用 MODIFIED 到活规范；失败回滚
   `git restore openspec/specs/worktree-build-hint/spec.md`（specs tracked）；
5. **归档后收口 commit**（本仓 `git.openspec_tracked: false` ⇒ 归档不提交 `openspec/specs/**`）+ 复跑守卫；
6. 红→绿两段输出 + 逐条 AC 证据落 `.rddf/reviews/fix-live-spec-worktree-build-hint-then-verify.md`（tracked）。

## Acceptance

- [ ] **AC-1（活规范真语义 WHEN/THEN · 归档后判）** `openspec/specs/worktree-build-hint/spec.md` 的 scenario
      `A worktree without a build directory gets the hint` 块内：`- **WHEN** Phase 2 created a worktree whose
      directory has no \`build/\` and the Phase 2 output is inspected` 与 `- **THEN** stderr contains the fixed hint
      line and stdout does not` 各出现一次；且 `grep -F -- '- **THEN** the Phase 2 output is inspected'
      openspec/specs/worktree-build-hint/spec.md` 命中 0（**只查该文件**；不扫 `.rddf/improvements/**` /
      `openspec/changes/archive/**` / 测试自身）（ADR-0069）
- [ ] **AC-2（场景守恒 + 正文以 carrier 为准）** 以 `.rddf/state/spec-backup/fix-live-spec-worktree-build-hint-then/worktree-build-hint/spec.md`
      为基线：该 requirement 内 `#### Scenario:` 标题有序列表逐条相同（不新增/不改名）；受影响 requirement 的
      正文 == carrier `body` 逐字；其它 requirement 逐字不变
- [ ] **AC-3（delta 真实性 + 归档前模拟）** `openspec/changes/fix-live-spec-worktree-build-hint-then/specs/worktree-build-hint/spec.md`
      与 `generate_spec_delta(<本稿内容>)` 输出逐字节一致；落点目录名 == capability 名；归档前在副本上应用
      delta ⇒ 真语义成立；归档后
      `openspec/changes/archive/<date>-fix-live-spec-worktree-build-hint-then/specs/worktree-build-hint/spec.md`
      存在且为 `## MODIFIED Requirements`
- [ ] **AC-4（常驻守卫 + 门）** 新增 `tests/unit/test_live_spec_worktree_build_hint_then.py`（归档前红 →
      归档后绿，两段输出落 verify 报告）；`python3 -m pytest tests/unit/test_live_spec_worktree_build_hint_then.py -q`
      通过；`./test.sh --gates` 绿；`./test.sh --full --regression` 新增失败 0
- [ ] **AC-5（归档后收口 + validate · 归档后判）** 归档后 `git status --short openspec/specs/worktree-build-hint/spec.md`
      为空、`git diff --quiet HEAD -- openspec/specs/worktree-build-hint/spec.md`、
      `git show HEAD:openspec/specs/worktree-build-hint/spec.md` 含真语义 WHEN/THEN，且收口 commit 产生于本次
      归档之后（非手改主 spec）；`openspec validate --all` 0 ERROR；
      `openspec validate fix-live-spec-worktree-build-hint-then --strict` valid
- [ ] **AC-6（语料快照）** 本稿已入库（`git ls-files .rddf/improvements/fix-live-spec-worktree-build-hint-then.md` 可见）
      且 `tests/fixtures/proposals_corpus_snapshot.json` 已刷新；
      `tests/unit/test_generate_full_proposal_corpus.py` 与 `tests/unit/test_delta_carrier_corpus.py` 绿

## Capabilities

- **MUST**：修正经 MODIFIED delta 应用（场景名同名替换），活规范 THEN/WHEN 等于 carrier 真语义。
- **MUST**：常驻 pytest 守卫钉住两侧（真语义文本出现 + 旧错文本不出现）。
- **MUST NOT**：不改解析器；不手改 `openspec/specs/**`；不追溯 `openspec/changes/archive/**`。

## Impact

- **触及**：`openspec/specs/worktree-build-hint/spec.md`（经 MODIFIED delta 归档应用）、
  `tests/unit/test_live_spec_worktree_build_hint_then.py`（新）、`tests/unit/_live_spec_scenario_helper.py`（新，共享）、
  1 个 change、本稿、快照。
- **风险**：低 —— 纯文本修正；真正的交付风险面是**归档前 verdict 时序 / 红窗口 / 兄弟 change 串行**（已在 AC 钉住）。
- **关联**：`docs/adr/ADR-0069-spec-delta-carrier-parse-contract.md`、母稿
  `.rddf/improvements/fix-live-spec-truncated-then-residue.md`、
  `.rddf/improvements/improve-worktree-build-hint.md`（carrier 来源）。
