---
优先级: P1
来源: 2026-12-03 change `align-rddf-session-delegate-identity` 归档实测（`_lib/archive.sh::sync_worktree_artifacts` 三方比对）
阶段: phase-2
分类: core-impl
类型: bugfix
状态: 已实施（2026-12-04 · change `fix-archive-artifact-sync-false-conflict` 归档 = `openspec/changes/archive/2026-12-04-fix-archive-artifact-sync-false-conflict/`；验收 7/7 pass，报告 `.rddf/reviews/fix-archive-artifact-sync-false-conflict-verify.md`；实现 tip cc37630e）
主题: 编排能力完善
依赖: ADR-0061
roadmap_ref:
  project_id: 编排能力完善
  phase: phase-2
---

**优先级**: P1 | **来源**: 2026-12-03 归档实测 | **阶段**: phase-2 | **分类**: core-impl | **类型**: bugfix

**主题**: 编排能力完善

**delta**: modified archive-openspec-tracked-skip-commit

**语义要求**: archive-openspec-tracked-false-branch-cleanup | 系统 SHALL 在 `git.openspec_tracked=false` 时跳过 git merge/commit，但 MUST 仍执行归档门与 change artifacts 同步。artifacts 同步的冲突判定 MUST 以「主仓与 worktree 是否存在真实分歧」为准：两侧内容逐字节相同（`main == worktree`，含两侧同缺）时 MUST 判为无分歧并放行，MUST NOT 仅因两侧都偏离 `artifact_baseline` 就判冲突。 | tracked=false 项目按归档提示先 merge 后重跑归档 | 实现分支已合入默认分支、`.rddf/plans/<change>.md` 因 tick 而偏离 P2 baseline、且主仓与 worktree 内容相同 | `sync_worktree_artifacts` SHALL 成功同步（或以 no-op 放行）且 `archive_change` SHALL 继续进入归档门；AND 真分歧（`main != worktree` 且两侧都改过）SHALL 仍 exit 1

## metis 结论（planner 阶段固定审查者，批量 1 轮 · 覆盖本批 6 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| P1-1 隐藏意图 | 真问题不是算法分支，而是**报错文案承诺的操作路径走不通**（提示与后续行为的一致性） | **采纳**：Why 段改为主症状=「流程给出的路径自己把自己锁死」；文案对齐列入 AC-6 |
| P1-1 歧义 | 「`m==w` 放行」与「按 worktree 权威覆盖」两方案未选定 | **采纳并定案**：`m==w` 即无分歧 ⇒ **no-op 放行**（不做多余拷贝）；`m==w==""`（两侧同缺）判无分歧、不报警；`w` 缺失而 `m` 存在属**真实分歧**，维持现判（见 AC-4） |
| P1-1 歧义 | 「把 sync 提到 premerge 之前」会引入「sync 已写、premerge 拒绝 ⇒ 主仓脏」新状态 | **采纳**：顺序调整**移出本提案范围**，写进 Impact 的后续挂点（另起 change 评估） |
| P1-1 歧义 | 与 `fix-builder-handoff-p2-lifecycle-truth`（待审查，同碰 baseline/分叉检测）的依赖顺序未声明 | **采纳**：Impact 显式登记依赖关系与 rebase 前提 |
| P1-1 slop | 「顺序调整 + `m==w` 放行」捆绑属 scope 膨胀 | **采纳**：本提案只交付 `m==w` 放行 |
| P1-1 缺 AC | 缺对偶门：真冲突仍拒、无变化不报警、无基线路径不回归、worktree change 目录缺失仍 fail-closed；复现序列应是「P2 后 worktree 改过 artifacts + 先 merge」 | **采纳**：AC-2/AC-3/AC-4/AC-5 逐条补齐；AC-1 写明精确触发序列 |
| P1-1 边界 | `main_changed and not wt_changed` 分支（archive.sh:1130）对「主仓有、worktree 无」也判冲突 —— 有意还是误报未说 | **采纳**：判为**有意**（主仓被手改即真分歧），在 AC-4 钉住并写进正文防「顺手放宽」 |
| P1-1 边界 | `artifact_baseline` 损坏被 except 吞掉走无基线路径（archive.sh:1084） | **采纳**：列为既有 fail-open 点，本提案不改（AC-3 守不回归） |
| P1-1 建议 10 | 同步 `archive_premerge_check` 的 ①②③ 指引文案 | **采纳**：列入 AC-6（结论可以是「不改」，但必须检查） |

## 架构依据

- `project.yaml: git.openspec_tracked=false` 是本仓（也是多数 spoke 使用方的常见形态）的归档模式：`archive_change` 自己**不做 merge**，改由 `archive_premerge_check` 给出两步指引「① worktree 内 commit ② `git -C <主仓> merge --no-ff <分支>`」，然后要求重跑归档（实测文案见本提案复现）。
- 但紧随其后的 `sync_worktree_artifacts` 用 P2 记录的 `artifact_baseline` 做三方比对（`rels = [openspec/changes/<change>, .rddf/plans/<change>.md]`），判据是「两侧各自是否偏离 baseline」，**从不比较两侧彼此是否相同**。
- `.rddf/plans/<change>.md` 是 **git-tracked** 文件 ⇒ 一旦用户照第 ② 步 merge，主仓副本就变成 worktree 那份（内容逐字节相同），于是「两侧都偏离 baseline」恒成立 ⇒ 判定为冲突 ⇒ `exit 1`。
- 结论：**流程给出的解锁步骤本身触发了拒绝**。实测 4 个文件全部 `main == worktree` 仍被列进冲突清单。

## 范围

- **In Scope**
  - `sync_worktree_artifacts` 的冲突判定改为先比两侧：`m == w` ⇒ 无分歧（含两侧同缺）；仅当 `m != w` 且两侧都相对 baseline 变化时才判冲突。
  - 保留并加断言的既有语义：真分歧仍拒；主仓有 / worktree 无 ⇒ 视为分歧；worktree 侧 change 目录整体缺失 ⇒ fail-closed；无 baseline ⇒ 走「worktree 权威覆盖」路径。
  - `archive_premerge_check` 指引文案与修复后行为的一致性检查（可结论为「不改」）。
  - bats 复现门（tracked=false + P2 后 worktree 改过 artifacts + 先 merge）。
- **Out Scope**
  - **不改** `sync_worktree_artifacts` 与 `archive_premerge_check` 的**调用顺序**（顺序调整会引入「已同步但归档未完成 ⇒ 主仓脏文件」新状态，另起 change 评估，见 Impact）。
  - 不改 `artifact_baseline` 的记录时机与内容（属 `fix-builder-handoff-p2-lifecycle-truth` 讨论域）。
  - 不改 tracked=true 路径的 merge 行为。
  - 不放宽任何冲突判据为「静默择一」。

## Why

- 本 change 归档时**实际卡死过一次**：P3 报「主仓与 worktree 的 change artifacts 冲突」，而列出的 4 项两侧 SHA 完全相同；唯一的绕行办法是人工把主仓 artifacts 恢复到 baseline 再重跑（本次即如此做，并把恢复脚本与判据留在了会话记录里）⇒ 这是一个**可复现、无提示、需人工逆向工程**的归档阻塞。
- 失效模式对使用方同样成立：`openspec_tracked=false` 正是面向 spoke 的模式（openspec 不入库），spoke 用户照提示 merge 后必然撞上。
- 「两侧相同」与「两侧分歧」在本判据里不可区分，是**判定标准的缺失**而非阈值松紧问题：修完后 `m != w` 的真冲突保护必须仍然生效。

## What Changes

- `_lib/archive.sh::sync_worktree_artifacts`：冲突判定引入「两侧相同 ⇒ 无分歧」前置；定义同缺（`m==w==""`）与单侧存在的语义。
- 新增 `tests/integration/test_archive_artifact_sync_identical.bats`：覆盖精确触发序列 + 四条对偶门。
- `archive_premerge_check` 文案：按修复后行为核对（改或不改，都需在 PR 里给结论）。

## Acceptance

- [ ] **AC-1** 复现门成立：tracked=false 项目，P2 后在 worktree 修改 artifacts（tick tasks/plan）→ commit → 主仓 `merge --no-ff` → 重跑归档 ⇒ `sync_worktree_artifacts` 不再判冲突，归档继续走完（现状：exit 1）。
- [ ] **AC-2** 对偶门（防掏空）：构造 `main != worktree` 且两侧都偏离 baseline 的真分歧 ⇒ 仍 `exit 1` 且冲突清单点名该文件。
- [ ] **AC-3** 不回归：无 `artifact_baseline` 时仍走「worktree 权威覆盖 + 警告」路径；baseline 损坏时仍静默降级为无基线（既有 fail-open 行为不变）。
- [ ] **AC-4** 单侧语义钉死：`m == w == ""`（两侧同缺）⇒ 无分歧、不报警、不删除任何文件；`m` 存在而 `w` 缺失（主仓被手改）⇒ 判冲突并提示人工裁决。
- [ ] **AC-5** worktree 侧 change 目录整体缺失/为空 ⇒ 仍 fail-closed（现有分支不被新逻辑绕过）。
- [ ] **AC-6** `archive_premerge_check` 的 ①②③ 指引与修复后实际行为一致（若结论为「无需改」，在 PR 描述里写明依据）。
- [ ] **AC-7** `./test.sh --gates` 绿；`bash tests/scripts/report_regression.sh` 无新增失败。

## Capabilities

- `archive-openspec-tracked-skip-commit`（MODIFIED：`archive-openspec-tracked-false-branch-cleanup` 的 artifacts 同步冲突判据 —— 见头部 `**语义要求**`）
- 新增测试能力：tracked=false 归档路径的 artifacts 同步冲突/无分歧判定可机判

## Impact

- **影响面**：`_lib/archive.sh`（一处判定函数）、`tests/integration/`（1 个新 bats）、活规范 `openspec/specs/archive-openspec-tracked-skip-commit/spec.md`。
- **依赖关系**：`fix-builder-handoff-p2-lifecycle-truth`（池内待审查）若改动 `artifact_baseline` 的记录时机，本修复的前提（baseline = P2 时刻快照）需重新核对 ⇒ **两稿不得并行实施**，实施顺序由 planner 在 approve 时定。
- **后续挂点登记（不留悬空）**：把 `sync_worktree_artifacts` 提到 `archive_premerge_check` 之前 —— 本稿**不做**，理由是它会引入「artifacts 已写主仓、但 premerge 拒绝 ⇒ 主仓脏」的新状态；需单独立稿评估（建议名 `reorder-archive-artifact-sync-before-premerge`）。
- **风险**：放宽判定若漏掉「两侧相同但其中一侧是新写入」的情形，可能掩盖主仓被第三方改动的信号 ⇒ 由 AC-4 的单侧判冲突兜住。
- **回滚**：单函数回退 + 删除新 bats，无数据迁移。
