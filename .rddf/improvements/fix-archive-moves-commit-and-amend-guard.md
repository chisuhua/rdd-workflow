---
优先级: P0
来源: 用户报告 2027-01-01 —— `rdd-workflow _lib/archive.sh::commit_archive_moves` 的归档提交 bug（openspec archive 已把 `openspec/changes/<name>/` 移走 ⇒ 脚本 `git add openspec/changes/<name>/` 失败 ⇒ 归档移动未被脚本提交；末尾的 amend 逻辑把清理产生的删除 amend 进了上一个无关提交（用户侧观察：2d455313 → 现 6f5dc9aa））。本仓 git 2.43.0 沙箱实测完整复现（复现步骤见 §关键场景）。
阶段: phase-4
分类: bugfix
类型: bugfix
主题: 多方对称 + 回归 (P1-P3, 后续)
依赖: 无（既有 spec `archive-auto-commit` 的增量修订，不依赖新 ADR）
roadmap_ref:
  project_id: 多方对称 + 回归 (P1-P3, 后续)
  phase: phase-4
状态: 待审
---

# fix-archive-moves-commit-and-amend-guard

**优先级**: P0 | **来源**: 用户报告 2027-01-01（沙箱实测复现） | **阶段**: phase-4 | **分类**: bugfix | **类型**: bugfix

**主题**: 多方对称 + 回归 (P1-P3, 后续)
**副题**: 归档提交在「路径不存在」形态下静默失败，且末尾 amend 会劫持上一个无关提交改写历史

**delta**: modified archive-auto-commit
**语义要求**: `archive.sh::commit_archive_moves` SHALL stage the archive paths per-path and SHALL NOT fail as a whole when one of the three pathspecs matches no file | The helper SHALL `git add` only those of `openspec/changes/<name>/`, `openspec/changes/archive/`, `openspec/specs/` that exist in the working tree, and SHALL stage the deletion of `openspec/changes/<name>/` via `git rm -r --ignore-unmatch` when that directory has been moved away by `openspec archive` and is still tracked; it SHALL NOT widen the path scope to `openspec/` as a whole; a `git add` failure SHALL be reported with the failing pathspec visible on stderr instead of being discarded by `2>/dev/null` | A change directory that was never tracked by git, in a project that has no `openspec/specs/` directory | `openspec archive my-change --yes` has moved the change directory away and `commit_archive_moves "my-change" /repo` is called | exactly one commit with subject `archive(my-change): archive completed` is created, the archived copy under `openspec/changes/archive/` is contained in it, and the working tree is clean afterwards
**语义要求**: The archive flow SHALL NOT rewrite a commit that is not the archive commit | The `git commit --amend --no-edit` that folds `post_archive_cleanup` residue into the archive commit SHALL run only when HEAD is the archive commit produced by `commit_archive_moves` for the same change; when the archive commit does not exist, the residue SHALL be committed as its own commit instead, and HEAD's SHA SHALL NOT change; the amend SHALL run only when the index actually contains staged changes (`git diff --cached --quiet`), so an empty index never rewrites a commit | The archive commit failed to be created | `commit_archive_moves` returns non-zero and `post_archive_cleanup` has staged a residue deletion | the previous commit's SHA is unchanged, the residue deletion is committed separately, and `iteration.json`'s `archive_commit_sha` equals the current HEAD

## 架构依据

`openspec/specs/archive-auto-commit/spec.md:6-24` 把归档提交写成硬契约：helper 必须 stage 归档产生的 3 条路径、产生**恰好 1 个** `archive(<name>): archive completed` 提交、且「归档后工作区干净」（:83 场景「archive_change ships cleanly … working tree is clean at end of function」）。实现 `_lib/archive.sh::commit_archive_moves`（:1862-1936）用**一条** `git add` 带 3 个 pathspec（:1919-1922）。

git 的 pathspec 匹配是**全有或全无**：任一 pathspec 在**工作区与索引里都匹配不到任何文件** → `fatal: pathspec '…' did not match any files`（exit 128），且**整条命令一个文件都不 stage**。本仓 git 2.43.0 实测：

| 触发形态 | 实测报错 |
|---|---|
| change 目录从未被 git 跟踪（`openspec/changes/` 未纳管，而 `openspec/specs/` 被跟踪） | `fatal: pathspec 'openspec/changes/foo/' did not match any files` |
| 项目根本没有 `openspec/specs/` 目录 | `fatal: pathspec 'openspec/specs/' did not match any files` |

**代码注释与实现不符，是缺陷的认知来源**（`archive.sh:1914-1918`）：

```
# git add on the deleted path stages the deletions; git rm -r is NOT needed
# (and would cause git add to fail since the path no longer exists in the
# working tree after rm). The `|| true` handles the case where the path
# doesn't exist (e.g. already cleaned up by openspec archive).
```

注释说的 `|| true` 挂在 `git reset HEAD` 上（:1923），**不在 `git add` 上** ⇒ 注释承诺的「路径不存在时兜底」**根本不存在**。注释里「`git rm -r` 会让 git add 失败」的理由也反了：真正的失败源是 **pathspec 匹配不到任何文件**，与 `git rm` 无关。

失败后 `git reset HEAD`（:1923）把索引还原 ⇒ 归档移动**一个都没进 git**：删除仍是 unstaged、归档副本仍是 untracked。调用方按 spec 要求容错（`archive.sh:1642` `commit_archive_moves "$name" "$main_root" || true`；spec :74-76 明写「MUST be tolerant to failure (use `|| true`)」）⇒ **失败被静默吞掉**，工作区留下「删除未提交 + 归档副本未跟踪」的半归档态。`2>/dev/null`（:1922）又把 git 的具体报错吞掉，用户只看到「❌ commit_archive_moves: git add failed」，**无法定位是哪个 pathspec 不匹配**。

紧接着 `_lib/archive.sh:1713-1719` 无条件执行 `git commit --amend --no-edit`（条件只是 `status --porcelain` 非空，**含纯 untracked 的情形**）。该 amend 的隐含前提是「HEAD == `commit_archive_moves` 刚建的归档提交」（见 `reduce-archive-commit-noise` 立项稿的「cleanup 合并进 archive 主体 commit」设计）。归档提交失败时，HEAD 其实是 **merge 提交**（worktree 模式）或**上一个 feature 提交**（lightweight 模式）⇒ cleanup 的删除被**折叠进无关提交**，该提交被**重写**（SHA 变化），且提交里**只有删除、没有归档副本** ⇒ change 内容从 git 历史里被删掉却从未被归档 —— 与用户观察到的「清理产生的删除被 amend 进了 2d455313（现 6f5dc9aa）」完全一致。

沙箱逐字复刻真实调用序列的实测输出：

```
openspec archive 后:   D openspec/changes/foo/tasks.md    ?? openspec/changes/archive/
commit_archive_moves:  git add fatal(128) → reset HEAD → 什么都没 stage
post_archive_cleanup:  只 stage 了「删除」；?? 形态的归档副本不在白名单 case 里 ⇒ 永不 stage
amend:                 HEAD 被重写（SHA 变化），提交里只有删除、没有归档副本
```

（`post_archive_cleanup.sh:229-261` 的 porcelain 分类只处理 ` D` / `M ` / `A ` / ` M` / `MM` / `AM` / `MD` / `MA`，**没有 `??` 分支** ⇒ 归档副本永远不进索引。**这一行为本身是正确的** —— cleanup 只负责删除类残留，归档副本的提交责任在 `commit_archive_moves`。）

**同源问题（本次一并纳入）**：

1. **空索引也改 SHA**：`git commit --amend --no-edit` 在**无 staged 改动**时仍会重写提交 SHA（实测 tree 未变，SHA `2306085` → `b0a4a4f`）⇒ 即使无残留，每次归档也会无谓地重写 HEAD。
2. **`archive_commit_sha` 悬空**：`archive.sh:1646` 取 HEAD 写进 iteration.json，`:1718` 的 amend 又把它重写 ⇒ **记录的是已不存在的提交**（`openspec/specs/archive-iteration-sync/spec.md:8` 要求它是「current HEAD SHA」）。
3. **脏检查用错仓库**：`archive.sh:1908` 的 `git status --porcelain` 在 `cd "$main_root"`（:1912）**之前**执行 ⇒ 检查的是调用方 CWD 所在的仓库，而不是 main_root。

**影响面**：三条归档路径共用同一 helper —— worktree 模式 `_lib/archive.sh:1642`、lightweight 模式 `skills/rdd-builder/scripts/phase3_archive.sh:304`、rdd-quick 收尾 `_lib/quick_closeout.sh:348`（后者还有同形的 amend：:399-400）。`quick_closeout` 额外有「脏工作区守卫」（:246-259）拒绝把非白名单 staged 改动 amend 进去 ⇒ 比 archive.sh 侧好，但**同样会把白名单内的 staged 删除折进上一个提交**，且同样会重写 HEAD。

**为什么现有测试全绿**：`tests/integration/test_commit_archive_moves.bats` 第 1 例（:17-54）三个 pathspec 全部匹配得上（change 目录被跟踪 + `openspec/specs/my-cap/` 存在）⇒ **没有任何用例覆盖「某 pathspec 不存在」的形态**；第 2-5 例覆盖的是 skip / 幂等 / `openspec_tracked=false` 三条支路，同样碰不到该形态。

## 范围

- **In Scope**:
  - `_lib/archive.sh::commit_archive_moves` 的 staging 改为**逐路径容错**（存在的路径才 add；被移走且仍被跟踪的目录用 `git rm -r --ignore-unmatch` 暂存删除），并让 git 的报错可见。
  - `_lib/archive.sh::archive_change`（:1710-1719）与 `_lib/quick_closeout.sh`（:399-400）的 amend **前置守卫**（只允许 amend 本次归档提交）+ **空索引不 amend**。
  - `archive_commit_sha` 的取值时机（amend 之后再取 HEAD），消除悬空 SHA。
  - `commit_archive_moves` 的脏检查改用 `git -C "$main_root"`。
  - 回归测试：`tests/integration/test_commit_archive_moves.bats` 增补缺失形态的用例 + 新增「归档提交失败时不得改写上一提交 SHA」的用例。
  - spec 增量：`openspec/specs/archive-auto-commit/spec.md` 增补「路径缺失形态」与「amend 守卫」两个 scenario。
- **Out Scope**:
  - 不改 openspec CLI 自身的行为（它用 `fs.rename` 移动目录，行为正确）。
  - 不改 `archive(<name>): archive completed` 的 message 约定（`reduce-archive-commit-noise` 立项稿的 MUST NOT 约束）。
  - 不改 `git.openspec_tracked=false` 的短路语义，也不改 `SKIP_ARCHIVE_AUTO_COMMIT=yes` / `SKIP_POST_ARCHIVE_CLEANUP=yes` 两个逃生阀的语义。
  - **不追溯修复**用户仓里已被 amend 改写过的历史提交（不可逆）；另案（backlog：doctor 增加「归档目录存在未跟踪内容」的检测）—— 供用户自查残留。
  - 不动 `post_archive_cleanup` 的白名单语义（`??` 不 stage 是正确行为，不是缺陷）。
  - 不做「把 3 条 pathspec 放宽成 `openspec/` 父目录级 add」的改法（见 §What Changes 的 Rejected alternative）。

## 关键场景

**复现（沙箱实测，本仓 git 2.43.0）**：

```
$ git init q && mkdir -p openspec/changes/foo openspec/specs
$ echo a > openspec/changes/foo/tasks.md ; echo b > openspec/specs/s.md
$ git add openspec/specs && git commit -qm init      # changes/ 未纳管，specs/ 已纳管
$ mv openspec/changes/foo openspec/changes/archive/2026-01-01-foo   # 模拟 openspec archive
$ git add "openspec/changes/foo/" "openspec/changes/archive/" "openspec/specs/"
fatal: pathspec 'openspec/changes/foo/' did not match any files     # exit 128
$ git status --porcelain
 D openspec/changes/foo/tasks.md
?? openspec/changes/archive/          # 归档副本从未进入索引
```

- **GIVEN** change 目录从未被 git 跟踪（`openspec/changes/` 未纳管，`openspec/specs/` 已纳管），**WHEN** `openspec archive <name> --yes` 完成并调用 `commit_archive_moves`，**THEN** 必须产生恰好 1 个 `archive(<name>): archive completed` 提交，且归档副本进入该提交，工作区干净。
- **GIVEN** 项目没有 `openspec/specs/` 目录，**WHEN** 同上，**THEN** 归档移动仍被提交（不得因 `openspec/specs/` 匹配不到而整体失败）。
- **GIVEN** 归档提交**未能**产生（helper 返回非 0），**WHEN** 走到 `post_archive_cleanup` 之后的 amend 步骤，**THEN** 上一个提交的 SHA **不得**变化；cleanup 残留以**独立提交**落库，并明确告警。
- **GIVEN** 工作区没有任何 staged 改动（只有 untracked），**WHEN** 执行 amend 判定，**THEN** **不得**执行 `git commit --amend`（不得无谓重写 HEAD 的 SHA）。
- **GIVEN** 归档完成（含 amend），**WHEN** 读 `.rddf/state/iteration.json` 的 `archive_commit_sha`，**THEN** 该值 == 当前 HEAD 的 SHA（不得悬空）。
- **GIVEN** 调用方 CWD 不在 `main_root`（如 worktree 路径），**WHEN** `commit_archive_moves` 做「工作区是否干净」判定，**THEN** 判定的是 `main_root` 的工作区（不是 CWD 的）。

## Why

归档是 rdd-workflow 的**状态收敛动作** —— 它把「一个进行中的 change」转成「git 历史里的一个归档 change + iteration.json 的一条 archived 记录」。这份收敛必须**原子**：要么归档副本进了 git 且记账指向那个提交，要么明确失败让人来收拾。

今天的实现在这两点上都不成立：

- **静默失败**：pathspec 匹配失败时 helper 打印一行「git add failed」就返回 1，而三个调用点全部 `|| true` / `|| rc=3` 吞掉 ⇒ 用户看到的是「归档成功了，但工作区还脏着、归档目录还是 untracked」。这个状态**没有自愈路径**：`post_archive_cleanup` 只 stage 删除类残留，归档副本永远进不了索引；下一次归档会继续在同一个脏树上叠加。
- **静默改写历史**：amend 的前提（HEAD 是归档提交）从未被校验。前提不成立时，它改写的是**别的提交** —— 用户侧看到的就是一个自己没提交过的提交 SHA 变了（2d455313 → 6f5dc9aa），且该提交里出现了一条与它主题无关的删除。**「谁改了我的历史」是所有 git 事故里最难查的一类**，而这里是自动化在无人值守地做。

缺陷 1 的成因不是 git 语义难懂，而是**代码注释承诺了一个不存在的兜底**（:1914-1918）⇒ 后续维护者读注释就会以为「路径不存在已经被处理了」。缺陷 2 的成因不是 amend 用错了，而是**隐含前提没有守卫**：amend 的合法形态是「把 cleanup 折进刚建的归档提交」，非法形态是「把 cleanup 折进任意 HEAD」—— 后者不是边界情况，是**默认行为**。

两者叠加的严重性在于**它们互相掩盖**：缺陷 1 让归档提交缺席 ⇒ 缺陷 2 把清理结果折进错误提交 ⇒ 从 git log 看「归档提交好像还在」（只是内容被换掉了），从 `git status` 看「只剩几个 untracked 目录」—— 两个信号都不指向「归档产物丢了」。

## What Changes

1. **staging 逐路径容错**（`_lib/archive.sh::commit_archive_moves`）：
   - 只对**存在**于工作区的路径做 `git add`（`openspec/changes/<name>/`、`openspec/changes/archive/`、`openspec/specs/` 逐个判存在）；
   - 对被 `openspec archive` 移走、**且仍被 git 跟踪**的 `openspec/changes/<name>/`，用 `git rm -r --ignore-unmatch --` 暂存其删除（未被跟踪时该命令 no-op，退出 0）；
   - 保持**严格路径作用域**不变。
   - **Rejected alternative**：`git add -A -- openspec/changes/ openspec/specs/`（父目录级）—— 会把其它 active change 的脏改动一起 stage 进归档提交，违反 helper 的既有设计意图（spec :10-13「Stages exactly 3 paths derived from the openspec archive output」），且与「归档提交只含本次归档产物」的语义冲突 ⇒ 否决。
2. **失败可见**：`git add` 的 stderr 不再被 `2>/dev/null` 丢弃；失败信息须点名**是哪个 pathspec 匹配不到**。调用方的 `|| true` 容错按 spec 保留（`archive-auto-commit` :74-76），但 helper 自身的失败输出必须落到用户可见的 stdout/stderr。
3. **amend 前置守卫**（`archive.sh:1717-1719` 与 `quick_closeout.sh:399-400`）：只有当 HEAD **确实是**本次归档提交时才允许 amend。实现取其一或两者兼施：① `commit_archive_moves` 回写本次归档提交 SHA，amend 前比对；② 校验 HEAD 的 subject == `archive(<name>): archive completed`。**不匹配 ⇒ 跳过 amend**，cleanup 残留以**独立提交**落库（建议 subject `chore(post-archive): clean residue from <name>`），并打印明确告警 ⇒ **绝不改写既有提交**。
4. **空索引不 amend**：判定条件从 `git status --porcelain` 非空（把纯 untracked 也算进去）改为 `git diff --cached --quiet` 失败（即确有 staged 改动）⇒ 消除「无残留也重写 HEAD SHA」的副作用（实测 tree 未变但 SHA 由 `2306085` 变成 `b0a4a4f`）。
5. **`archive_commit_sha` 不悬空**：取值时机移到 amend **之后**（或 amend 后回填 iteration.json）⇒ 记录的 SHA 恒等于当前 HEAD，满足 `archive-iteration-sync` spec :8 的「current HEAD SHA」表述。
6. **脏检查用对仓库**：`archive.sh:1908` 的 `git status --porcelain` 改为 `git -C "$main_root" status --porcelain`（并移到 `cd "$main_root"` 之后）⇒ 判定的是目标仓库而非调用方 CWD。
7. **回归测试**（现有测试全绿是因为没有覆盖「某 pathspec 不存在」的形态）：
   - `tests/integration/test_commit_archive_moves.bats` 增补 2 例 —— ① change 目录未被跟踪；② 项目无 `openspec/specs/` 目录 ⇒ 两种形态都必须产生恰好 1 个 `archive(<name>): archive completed` 提交、归档副本在该提交内、工作区干净；
   - 新增 amend 守卫用例 —— 归档提交失败时，上一个提交的 SHA **不得**变化，cleanup 残留以独立提交落库；
   - 新增空索引用例 —— 无 staged 改动时不得产生 amend（HEAD SHA 不变）；
   - 新增 `archive_commit_sha` 用例 —— 归档后 iteration.json 记录的 SHA == 当前 HEAD。

## Acceptance

- [ ] **AC-1（缺失 pathspec 形态 · changes/ 未被跟踪）** `openspec/changes/<name>/` 从未被 git 跟踪时（`openspec/changes/` 未纳管、`openspec/specs/` 已纳管），`commit_archive_moves` 仍产生**恰好 1 个** `archive(<name>): archive completed` 提交，归档副本在该提交内，工作区干净。
- [ ] **AC-2（缺失 pathspec 形态 · 无 openspec/specs/）** 项目没有 `openspec/specs/` 目录时，归档移动仍被提交（**不得**因该 pathspec 匹配不到而整体失败），且路径作用域仍是那 3 条路径（**不**放宽到 `openspec/` 父目录级）。
- [ ] **AC-3（失败可见）** `git add` 失败时，helper 输出必须点名**是哪个 pathspec 匹配不到**（不再被 `2>/dev/null` 吞掉）；调用方的 `|| true` 容错语义不变（`archive-auto-commit` spec :74-76）。
- [ ] **AC-4（amend 不改写非归档提交）** 归档提交**未**产生（helper 返回非 0）时，amend 步骤**不得**执行：上一个提交的 SHA 保持不变，cleanup 残留以**独立提交**落库并有明确告警。
- [ ] **AC-5（空索引不 amend）** 无任何 staged 改动（只有 untracked）时**不得**执行 `git commit --amend`（HEAD 的 SHA 与 tree 均不变）。
- [ ] **AC-6（记账不悬空）** 归档流程结束后 `.rddf/state/iteration.json` 的 `archive_commit_sha` == 当前 HEAD 的 SHA（满足 `archive-iteration-sync` spec :8）。
- [ ] **AC-7（脏检查用对仓库）** 调用方 CWD ≠ `main_root` 时，「工作区是否干净」判定的是 **main_root** 的工作区。
- [ ] **AC-8（回归覆盖）** `tests/integration/test_commit_archive_moves.bats` 新增 AC-1 / AC-2 两种形态的用例 + AC-4 / AC-5 的守卫用例，全部 PASS；现有 5 例仍 PASS。
- [ ] **AC-9（判别力自证）** 删掉「逐路径容错」逻辑 ⇒ AC-1 / AC-2 的用例**必须变红**；删掉 amend 前置守卫 ⇒ AC-4 的用例**必须变红**（防止只有断言没有约束力的假绿）。

## Capabilities

- **归档提交从「best-effort + 静默失败」变为「要么成功、要么可见地失败」**：任何一条归档路径（worktree / lightweight / rdd-quick）产出的归档提交，都必然包含该 change 的归档副本；不存在「归档副本永远 untracked」的中间态。
- **归档流程不再改写非归档提交**：cleanup 残留要么折进本次归档提交（前提成立），要么独立提交（前提不成立）—— 不再出现「用户没提交过的提交 SHA 变了」。
- **归档记账与 git 事实一致**：`iteration.json` 的 `archive_commit_sha` 恒等于当前 HEAD。

## Impact

- **正面**：消除两类历史污染（归档产物丢失、归档提交改写无关提交）；把一个「归档成功但产物没进 git」的静默态变成可观测的失败或确定的成功。
- **兼容性**：`archive-auto-commit` spec 的「helper 调用 MUST 容错（`|| true`）」**保留不变** —— 本提案新增的是「**容错 ≠ 静默**」：helper 仍不阻断 ship 流程，但失败必须可见，且失败时不得改写历史。
- **风险 1（amend 守卫的行为变化）**：守卫生效后，部分「本来靠 amend 静默兜底」的场景会改为**独立提交** cleanup ⇒ 归档产生的 commit 数可能从 2 变 3（merge + archive + cleanup-residue）。这是有意的：宁可多一个语义清晰的提交，也不要改写历史。**实施时须同步核对** `reduce-archive-commit-noise` 的 commit 数相关断言与 `test_commit_archive_moves.bats` 的 commit 数断言。
- **风险 2（quick_closeout 的 rc 语义）**：`quick_closeout.sh:348` 现在用 `|| rc=3` 承接 helper 失败（会写非 completed 的 outcome 收据）；本提案要求 helper 失败**可见**，但**不**要求它阻断收尾 ⇒ 保持 `rc=3` 现状还是改为「可见但不失败」需在实施时定案（建议：保留 `rc=3`，因为归档提交缺失本身就是未完成态）。
- **不做的事**：不追溯修复用户仓已被改写的历史（不可逆）；doctor 的「归档目录未跟踪」检测另案（backlog：doctor 增加「归档目录存在未跟踪内容」的检测），避免一条提案承载两个决策点。
