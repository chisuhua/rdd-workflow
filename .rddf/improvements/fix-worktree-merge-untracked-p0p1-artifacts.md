---
优先级: P2
来源: 2026-12-17 OpenCode 会话调用史复盘（HydraForge ses_d81f85e0）—— 主仓未跟踪 P0/P1 产物与 worktree 合并归档冲突
阶段: phase-2
分类: bugfix
类型: fix
主题: 阶段步骤化执行
状态: "✅ **已完成并归档**（2026-12-18 归档） · 原记录：已批准（2026-12-18 · planner 审查通过 + 修订（metis 1 轮全采纳：fail-closed 不自动删移 / 路径公式定案 / merge_feature_branch + _premerge_refuse 两处接线 / 只读+降级+TOCTOU / 双路径 AC）· metis 真审查 1 轮）"
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**优先级**: P2 | **来源**: 2026-12-17 OpenCode 会话调用史复盘（HydraForge ses_d81f85e0） | **阶段**: phase-2 | **分类**: bugfix | **类型**: fix

**主题**: 阶段步骤化执行

## metis 结论（planner 阶段固定审查者 · 1 轮）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **「同内容跳过」与实测相反** | git merge 遇会被覆盖的未跟踪文件一律拒绝（内容一致也拒绝）—— 见 `.rddf/reviews/fix-p0-improvement-change-name-coupling-verify.md:99-102` | **采纳**：统一 fail-closed（不自动删/不自动移）；AC 用测试固定「内容一致也拒绝」；自动备份+移走入 `另案（backlog：merge-preflight-auto-backup）` |
| M-2 **两处接线未定** | tracked=true 走 `merge_feature_branch`（`_lib/archive.sh:248-270`）；tracked=false 不 merge（`:1283-1331`），用户照 `_premerge_refuse:574` 手敲 merge | **采纳**：In Scope 两处接线 —— `merge_feature_branch` merge 前预检；`_premerge_refuse`（unmerged）输出附同一预检诊断；AC 两路径分开写 |
| M-3 **预检路径公式未定义** | 未跟踪=目录会被 `git status` 折叠成 `?? openspec/`；分支 diff 可能含无关路径 | **采纳**：定案单一公式 = `git -C main ls-files --others --exclude-standard` ∩ `git -C main diff --name-only <default>..<branch>`；输出区分 change 产物（`openspec/changes/<name>/` + `.rddf/plans/<name>.md`）与其它未跟踪（不建议删其它） |
| M-4 缺只读/不误伤判据 | — | **采纳**：AC 断言预检前后未跟踪文件 sha256 不变；不删任何文件 |
| M-5 缺 gitignored 不触发判据 | 本仓 `openspec/changes/` 在 `.gitignore:47` | **采纳**：AC 断言 gitignored 路径永不触发（用 `--exclude-standard`） |
| M-6 缺降级判据 | 非 git / 分支不存在 / detached ⇒ 不得误拒（对齐 `archive_premerge_check:311-318`「绝不误拒」） | **采纳**：AC 断言上述情形降级放行（预检 rc=0） |
| M-7 tracked-dirty（本地修改被分支改动）未取舍 | 另一类 merge 拒绝；别误报成「未跟踪冲突」 | **采纳**：Out of Scope 明写不改（由 git 原生报错），输出不把它归为未跟踪冲突 |
| M-8 TOCTOU | 预检通过后并发 session 新建同名文件 ⇒ merge 仍失败 | **采纳**：AC 断言 merge 失败时仍打印同一份诊断（失败后重跑预检） |
| M-9 Why 表述不准确 | untracked 冲突在 unpack 前失败、git 已列文件名；缺的是前置诊断与处置指引 | **采纳**：Why 改为「缺前置诊断与可执行处置指引」 |
| M-10 AI slop：通用 merge 预检框架 / 自动冲突解决器 | 过度设计 | **采纳**：只加 1 个共享只读函数 + 2 个调用点 |
| M-11 快照 AC | 改 improvement 正文须同 commit 刷新语料快照 | **采纳**：批准提交已刷新；实施期再改正文亦须刷新 |

## 架构依据

worktree 模式下 P0/P1 产物（`.rddf/plans/<name>.md`、`openspec/changes/<name>/**`）可能先以**未跟踪**文件存在于主仓，
P2 被 carry 进 worktree 并随分支 commit；`openspec_tracked=true` 路径归档时 `_lib/archive.sh::merge_feature_branch`
（`:248-270`）直接 `git merge --ff-only` / `--no-ff`，无任何未跟踪冲突预检 ⇒ 报
`error: The following untracked working tree files would be overwritten by merge: ...`。

实测（见 `.rddf/reviews/fix-p0-improvement-change-name-coupling-verify.md:99-102` 与本轮三个 change 归档）：
- 内容**一致**的未跟踪文件同样被 git 拒绝；
- 本仓 `git.openspec_tracked=false`（`.rddf/project.yaml`）：`archive_change` false 分支**不执行 merge**
  （`:1283-1331`），merge 由用户照 `_premerge_refuse`（`:574`）的指令手敲 ⇒ 预检诊断也要出现在那条指引里。

`fix-worktree-archive-artifact-integrity` 处理归档前 artifact 同步/门根；`fix-carry-artifacts-overwrites-worktree-edits`
处理 carry 覆盖；均不覆盖「merge 前未跟踪冲突」形态。

## 范围

### In Scope

- 在 `_lib/archive.sh` 新增一个**共享只读预检**函数（暂名 `_merge_untracked_conflict_check <main_root> <branch> <default_branch>`）：
  - 冲突集公式：`git -C main_root ls-files --others --exclude-standard` ∩
    `git -C main_root diff --name-only <default_branch>..<branch>`；
  - 命中 ⇒ 返回非零 + 打印逐条冲突路径（带引号）+ 一行处置指引（先备份/移走/删除本地副本后重跑 merge；
    若命中项属 change 产物 `openspec/changes/<name>/**` 或 `.rddf/plans/<name>.md` 则点名「change 产物」，
    其它未跟踪点名「其它未跟踪 —— 不要代删」）；
  - 只读；不删除、不移动、不备份任何文件（fail-closed）；
  - 降级放行（rc=0）：`main_root` 非 git 仓 / 分支 ref 不存在 / 无法判定 —— 对齐「绝不误拒」。
- 调用点 1（tracked=true）：`merge_feature_branch` 在 `git merge` **之前**调预检；不通过 ⇒ rc=1（既有映射：
  `archive_change` return 1 → `phase3_archive.sh` exit 3），且不产生 `MERGE_HEAD`。
- 调用点 2（tracked=false）：`_premerge_refuse` 的 `unmerged` 指引（`:574` 附近）在给出
  `git -C '<main_root>' merge --no-ff '<branch>'` 时附上同一预检诊断（因为该分支不代 merge）。
- TOCTOU 兜底：`merge_feature_branch` 的 merge 失败分支在报错前重跑预检并打印同一份诊断。
- 集成回归测试（`tests/integration/` 新增或既有归档测试内）：见 AC。

### Out of Scope

- **不自动**备份 / 移走 / 删除未跟踪文件（实测内容一致也拒绝，自动处理属用户裁决动作）——
  `另案（backlog：merge-preflight-auto-backup）`。
- 不改变 worktree 模式基本执行模型；不改 `archive_change` 的 tracked=true/false 分支流向。
- 不处理 tracked-dirty（已跟踪但本地被改导致 merge 拒绝）—— 由 git 原生报错；输出不得把它误报成「未跟踪冲突」。
- 不改 `archive_premerge_check` 的 0/1/2 三态语义与 `ARCHIVE_ALLOW_UNMERGED` 旁路语义。
- 不改 carry 清单（`openspec/changes/<name>` + `.rddf/plans/<name>.md`）。
- 不做通用 merge 预检框架 / 自动冲突解决器。

## Why

worktree 归档在 merge 前缺**前置诊断与可执行处置指引**：git 原生报错在 unpack 前就失败且只列文件名，
用户/agent 不知道冲突来自 P0/P1 产物，也不知道该备份/移走还是删（历史会话里只能手工走 4 步善后）。
需要确定性的 fail-closed 预检与两条路径（tracked=true 自动 merge / tracked=false 人工 merge）的一致诊断。

## What Changes

- `_lib/archive.sh`：新增共享只读预检函数 + 接入 `merge_feature_branch` 与 `_premerge_refuse`（unmerged）。
- 新增/更新集成测试（untracked 冲突 + 同内容 + 降级 + 只读 + 双路径）。

## Acceptance

- [ ] **AC-1（tracked=true：merge 前 block）** 主仓有未跟踪冲突文件（与分支 diff 同名）时调归档 merge 路径：
      `merge_feature_branch` 在 `git merge` 之前拒绝（rc=1 → phase3 exit 3），不产生 `MERGE_HEAD`；
      输出列出冲突文件路径 + 一行处置指引（含「change 产物 / 其它未跟踪」区分）。
- [ ] **AC-2（同内容也拒绝，固定实测）** 未跟踪文件与分支内容**逐字节一致**时仍按 fail-closed 拒绝（测试真跑，不假设可跳过）。
- [ ] **AC-3（tracked=false：人工 merge 指引附诊断）** `archive_premerge_check` 的 `unmerged` 拒绝输出
      （`_premerge_refuse`）包含同一预检诊断 + 冲突文件清单。
- [ ] **AC-4（只读 + gitignored 不触发 + 降级放行）** 预检前后未跟踪文件 sha256 不变、不删除任何文件；
      gitignored 路径（如 `openspec/changes/` 在 tracked=false 仓）永不触发；`main_root` 非 git / 分支不存在 /
      detached ⇒ rc=0 放行（不误拒）。
- [ ] **AC-5（TOCTOU 兜底）** 预检通过后 merge 仍失败（合成场景）时，失败输出包含同一份冲突诊断（重跑预检）。
- [ ] **AC-6（门）** 既有归档成功路径与 artifact-integrity / trunk-gate 测试不回归；`./test.sh --gates` 全绿；
      改 improvement 正文时语料快照已随同提交刷新。

## Capabilities

- `worktree-archive-merge-safety`: 归档 merge 前对「主仓未跟踪文件 ∩ 分支 diff」做只读预检，fail-closed 并给出可执行诊断（两条归档路径一致）。

## Impact

- 正面：worktree 归档不再停在不可诊断的 git merge 错误上；诊断在 merge 前出现且可照做。
- 风险：预检范围过宽会误伤 —— 已限定为「未跟踪 ∩ 分支 diff」且非 git / 无法判定一律放行；
  不处理 tracked-dirty、不对 `openspec/` gitignored 路径触发。
- 兼容：既有成功路径行为不变（无冲突时预检 rc=0 直接放行）。
