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
状态: "✅ **已完成并归档**（2027-01-01 归档） · 原记录：已批准（2027-01-01 · planner 审查通过 + 修订（metis 1 轮 19 条：采纳 17 / 部分采纳 1 / 不采纳 1）· metis 真审查 1 轮）"
---

# fix-archive-moves-commit-and-amend-guard

**优先级**: P0 | **来源**: 用户报告 2027-01-01（沙箱实测复现） | **阶段**: phase-4 | **分类**: bugfix | **类型**: bugfix

**主题**: 多方对称 + 回归 (P1-P3, 后续)
**副题**: 归档提交在「路径不存在 / 被 ignore」形态下静默失败，且末尾 amend 会劫持上一个无关提交改写历史

**delta**: modified archive-auto-commit
**语义要求**: `archive.sh::commit_archive_moves <name> <main_root>` MUST stage + commit the archive paths | The `skills/_lib/archive.sh` library MUST expose a function `commit_archive_moves <name> <main_root>` that stages exactly 3 paths derived from the `openspec archive <name>` output (`openspec/changes/<name>/`, `openspec/changes/archive/`, `openspec/specs/`), creates exactly 1 git commit with message `archive(<name>): archive completed` after `openspec archive` succeeds and before any subsequent git operations, and returns 0 on success. The 3 paths MUST be staged per path: the helper SHALL `git add` only those that have stageable content, and SHALL stage the deletion of `openspec/changes/<name>/` via `git rm -r --ignore-unmatch` only when that directory no longer exists on disk and is still tracked; it SHALL NOT use `git rm` while the directory still exists on disk, and SHALL NOT widen the path scope beyond these 3 paths | Pathspec matches nothing — archive commit still produced | `openspec archive my-change --yes` has moved the change directory away and one of the 3 pathspecs matches no stageable file (never tracked by git, or covered by .gitignore) | exactly 1 commit with subject `archive(my-change): archive completed` is created, the archived copy under `openspec/changes/archive/` is contained in it, and the working tree is clean afterwards
**语义要求**: `commit_archive_moves` MUST rollback `git add` on commit failure | The helper MUST run `git reset HEAD` to un-stage the paths it added whenever `git commit` fails (e.g. pre-commit hook rejection, GPG signing failure, index corruption), preventing index pollution. The same rollback MUST apply when staging itself fails: a pathspec that matches no stageable file, or that is covered by `.gitignore`, makes the whole `git add` fail without staging anything. Such a failure MUST be reported on stdout/stderr naming the offending pathspec — tolerating the failure (not aborting the ship flow) MUST NOT mean failing silently | Staging fails — failing pathspec reported, index rolled back, no commit rewritten | `git add` fails because one of the 3 pathspecs matched no stageable file or is covered by `.gitignore` | the helper names the offending pathspec in its output, rolls the index back via `git reset HEAD`, creates no commit, and rewrites no existing commit
**语义要求**: `archive_change` MUST call helper after `openspec archive` | The `skills/_lib/archive.sh::archive_change <name>` function MUST call `commit_archive_moves` after the `openspec archive` call succeeds and before the `cleanup_worktree_and_branch` call. The helper call MUST be tolerant to failure (the shell call MUST NOT abort the ship flow on helper failure): the file moves are still in the working tree, so the human can review/retry. When no archive commit was produced — because the helper failed, or because `SKIP_ARCHIVE_AUTO_COMMIT=yes` made it skip — the subsequent `post_archive_cleanup` and amend steps MUST NOT amend any existing commit: the residue SHALL be committed separately, the previous commit's SHA SHALL remain unchanged, and `iteration.json`'s `archive_commit_sha` SHALL equal the current HEAD | Archive commit absent — no existing commit is rewritten | the helper did not produce an archive commit (it failed, or `SKIP_ARCHIVE_AUTO_COMMIT=yes` made it skip) and `post_archive_cleanup` has staged residue deletions | no existing commit is amended, the previous commit's SHA is unchanged, the residue is committed separately, and `iteration.json`'s `archive_commit_sha` equals the current HEAD

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-31）

| # | metis finding | 处置 |
|---|---|---|
| M1 | 把「归档产物丢失（staging 契约）」与「历史被改写（amend 无前提守卫）」合并成一条 P0 不合适，应拆成两条 improvement | **不采纳（不拆）**：两者是**同一条失效链的两个面** —— B 的危害只在「归档提交缺席」时发生，而 A 正是该缺席的主因；metis 另找出 B 的第二个触发形态（`SKIP_ARCHIVE_AUTO_COMMIT=yes` 合法跳过），该形态与 A 无关但**共用同一个守卫**（HEAD 是不是本次归档提交）。拆成两条会让 `archive.sh:1919-1936` 与 `:1717-1719` 这一个代码区域被两个 change 争抢，且用户报告本身是一条。⇒ 改为在本稿显式标注两条失效链各自的 owner / severity（见 §架构依据「失效链 A / 失效链 B」）+ 给每条 AC 标注作用域（helper 级 / 调用方级 / 端到端级） |
| M2 | `git rm -r --ignore-unmatch` 没有判别谓词；目录**仍在磁盘上**时用它会连工作区文件一起删掉（新增数据删除） | **采纳**：§What Changes 1 写死谓词 —— 仅当 `[ ! -e "$main_root/openspec/changes/$name" ]` **且** 该路径仍被跟踪时才用 `git rm -r --ignore-unmatch --`；目录尚在磁盘上时**禁止**用 `git rm`（会删工作区文件），只做 `git add` |
| M3 | 「存在才 add」的「存在」不可判定：空目录 / 纯 ignored 目录仍会 fatal | **部分采纳**：metis 的**空目录**说法经实测**不成立**（git 2.43.0：`git add <空目录>/` EXIT=0，git 不索引目录本身）⇒ 不采纳该论据。但其**结论方向成立**：ignored 路径实测为 `exit 1` + `The following paths are ignored by one of your .gitignore files`，且**整条 `git add` 原子失败**（同型后果、异型退出码）⇒ 采纳「存在判据 = 该 pathspec 有**可 stage 内容**（`git status --porcelain -uall -- <path>` 非空），不是 `[ -d ]`」，并新增第 4 种触发形态进 §架构依据 与 AC-2 |
| M4 | AC-9「判别力自证」是自指条款、无法机器判定 | **采纳**：删除 AC-9 的自指表述，改为两条可判定断言 —— ① 行为级：放一个**无关 active change** 的脏文件，断言它**不在**归档提交内（顺带替代原 AC-2 的否定式表述）；② 源码级：断言 `_lib/archive.sh` 不再出现三连 pathspec 的 `git add` 字面量（本仓已有该先例：`test_archive_sibling_commit_semantics.bats:121`） |
| M5 | 逃生阀被打折：`SKIP_ARCHIVE_AUTO_COMMIT=yes` 时 helper 早返回（`archive.sh:1887-1890`）不提交，但 `:1717` 仍会 amend ⇒ **今天就在发生的既存违规**，直接违反 `archive-auto-commit` spec :33-40（opt-out ⇒ no commit created / working tree remains dirty for human review） | **采纳（升级为独立 AC-10）**：并按 metis 要求**如实标注为既存违规**（不是本次新引入的风险）。§架构依据「失效链 B」列出这条今天即生效的路径 |
| M6 | `git.openspec_tracked=false` 时新加的「独立提交 cleanup 残留」必须同样不触发 | **采纳（AC-11）**：`archive.sh:1594` / `quick_closeout.sh:399` 已有短路，新逻辑不得绕过它 |
| M7 | amend 守卫的「取其一或两者兼施」让 AC 不可判定；且 `commit_archive_moves` 没有回传 SHA 的通道，`quick_closeout.sh:348` 的 subshell 里变量回传看不见 | **采纳（§What Changes 3 定案）**：选 **① SHA 比对**（subject 比对有同名 change 二次归档的假阳性，不采用）。通道定案为 **stdout 标记行 `ARCHIVE_COMMIT_SHA=<sha>`**（命令替换在父 shell 取结果 ⇒ 跨 subshell 有效），并写明 `quick_closeout.sh:348` 的 `( cd "$root" && … )` 调用点必须改为捕获 stdout 后再回显，避免吞掉 helper 的用户可见输出 |
| M8 | 独立提交的 subject `chore(post-archive): clean residue from <name>` 与 `post-archive-cleanup-hook/spec.md:5,44`（仍写「hook MUST commit 1 个 `chore(post-archive)` 提交」）及 10 处 bats 断言（`test_post_archive_cleanup_hook.bats:52,78,102,115,132,145` 等）三方互斥 | **采纳（§What Changes 3）**：本提案引入的独立提交**不得**复用 `chore(post-archive)` 这个 subject —— 该 message 已被实现弃用（`post_archive_cleanup.sh:283-286` 注释 + 10 处 bats 断言「不得出现该 message」）。本提案统一用 `chore(archive-residue): <name>`。另：`post-archive-cleanup-hook/spec.md` 与实现早已不一致（spec 说 hook 必须 commit、实现早已不 commit）属**存量漂移**，本提案不改它 ⇒ 登记 另案（backlog：post-archive-cleanup-hook spec 与实现漂移） |
| M9 | §What Changes 6 把 `git -C` 与 `cd` 写成两件事，且后移取值会破坏 tasks.md sidecar 的顺序约束（`archive.sh:1658-1662` 明写「Must run AFTER step 8 … so the [x] count is taken from the original file」） | **采纳（§What Changes 5 + 6）**：① 脏检查改 `git -C "$main_root" status --porcelain` 且**保留** `cd "$main_root"`（相对路径的 `git add` 依赖它）⇒ 两条必须成对改；② **禁止**把 `archive_commit_sha` 的读取 + `mark_iteration_archived`（:1645-1647）整块后移 —— 改为**保留 step 8 原位、amend 之后只回填 SHA** |
| M10 | lightweight 路径（`phase3_archive.sh:318` 调 `post_archive_cleanup`）**之后没有任何 commit** ⇒ cleanup 的 staged 删除永不落库，本稿 §Capabilities 的承诺在该路径上不成立 | **采纳**：把 `skills/rdd-builder/scripts/phase3_archive.sh` 纳入 In Scope，并新增 AC-12（lightweight 归档后无 staged 残留）。实测确认：`phase3_archive.sh` 在 `post_archive_cleanup` 之后直接 `fi`，无任何 commit |
| M11 | `quick_closeout.sh` 的 `archive_sha`（:349 采集 → :363-367 写入）同样在 amend（:399-400）之后悬空，本稿只点名了 `archive.sh:1646` | **采纳**：AC-7 改为逐路径写（`archive_change` / `quick_closeout` / lightweight 三个采集点） |
| M12 | `quick_closeout.sh:246-259` 的脏工作区守卫实际是 :245-261 | **采纳（行号更正）**：全文改为 :245-261 |
| M13 | spec 引用口径：`archive-iteration-sync` spec :8 的「current HEAD SHA」位于**reconciliation 兜底 requirement 内部**，不是通用契约 | **采纳（口径更正）**：改为「spec :8 的兜底口径是 current HEAD SHA；本提案**新增**一条通用 MUST 作为契约」 |
| M14 | 「`post_archive_cleanup` 不 stage `??` 是正确行为」缺判别力来源；且归档目录被 `.gitignore` 时「工作区干净」永久不成立 | **采纳**：保留该结论，但补 AC-13（归档提交成功后 `?? openspec/changes/archive/` 必须消失 —— 这才是该结论的判别力来源），并在 §Impact 写明「归档目录被 ignore 的项目拿不到『工作区干净』」这一例外 |
| M15 | 并发：`openspec/changes/archive/` 是所有归档的共用目录，并行会话的另一个 change 的归档产物会被一起 stage（严格 pathspec 作用域下照样发生） | **采纳（记为既有限制）**：写入 §Impact「已知限制」，本次不扩大作用域（扩大就违反 spec :10-13 的三条路径契约） |
| M16 | amend 会把索引里的**一切**折进去，包括 `post_archive_cleanup` 的 modified 白名单（`improvement-approved.md` / `roadmap.md`，:49-56）⇒ 归档提交会夹带 roadmap 改写 | **采纳（契约约束）**：写入 §What Changes 3 —— 守卫只保证「不改写非归档提交」，**不**保证「归档提交只含归档产物」；夹带 modified 白名单是既有行为，本次不改 |
| M17 | `git diff --cached --quiet` 的错误路径返回 128（metis 原话） | **不采纳该数字、采纳结论**：实测 git 2.43.0 在**非仓库**上下文里返回 **1**（与「有 staged 改动」同码）⇒ 判据必须写成 `git -C "$main_root" diff --cached --quiet`（永远在正确仓库里判）+ 区分退出码（0=无改动⇒跳过 amend；1=有改动⇒可 amend；其他⇒按错误处理⇒跳过 amend 并告警） |
| M18 | 风险 2 把「保持 `rc=3` 还是改为可见但不失败」这个**未决决策**留在 Impact 里，improvement 不该把决策推给 builder | **采纳（现在定案）**：保留 `rc=3`（归档提交缺失本身是未完成态），**同时**要求 helper 失败必须打印（见第三条语义要求） |
| M19 | 「容错 ≠ 静默」是全文最有价值的语义澄清，但只散落在 AC-3 与 §Impact，实施时最容易被丢掉 | **采纳（提升为独立 Requirement）**：新增第三条 `**语义要求**`，把「容错 ≠ 静默」写成 MUST |

> **P0 生成器 fail-loud 纠错（2027-01-01 · rdd-builder P0 首次运行）**：`generate_full_proposal.py` 拒绝生成 delta ——「MODIFIED 目标 requirement 不存在：archive-auto-commit :: `archive.sh::commit_archive_moves` SHALL stage the archive paths per-path…」。根因：D3 契约的 `**delta**: modified <capability>` 要求每条 `**语义要求**` 的 requirement 名与主 spec 既有 requirement **逐字对齐**（`_main_spec_block` 走精确正则匹配），而本稿首版用的是**三条新写的 requirement 名** ⇒ MODIFIED 无从对应。**修正（仅载体层，设计未变）**：3 条 `**语义要求**` 改为主 spec 的既有 requirement 名 —— ① `` `archive.sh::commit_archive_moves <name> <main_root>` MUST stage + commit the archive paths ``（承载逐路径容错）、② `` `commit_archive_moves` MUST rollback `git add` on commit failure ``（承载「容错 ≠ 静默」的可见性要求）、③ `` `archive_change` MUST call helper after `openspec archive` ``（承载 amend 守卫）；各自 body 改为「既有 body + 本次扩展」的**完整表述**（MODIFIED 会整体替换 body ⇒ 必须自足），scenario 一律用**新场景名**（既有场景由生成器按名逐字保留，`assert_scenarios_conserved` 守恒）。**What Changes / AC / Capabilities 一字未动** ⇒ 不构成设计变更，无需再开 metis 轮次（该 improvement 的 metis 预算 1 轮已用尽）。

## 架构依据

`openspec/specs/archive-auto-commit/spec.md:6-24` 把归档提交写成硬契约：helper 必须 stage 归档产生的 3 条路径、产生**恰好 1 个** `archive(<name>): archive completed` 提交、且「归档后工作区干净」（:83 场景「archive_change ships cleanly … working tree is clean at end of function」）。实现 `_lib/archive.sh::commit_archive_moves`（:1862-1936）用**一条** `git add` 带 3 个 pathspec（:1919-1922）。

git 的 pathspec 匹配是**全有或全无**：任一 pathspec 匹配不到任何**可 stage 内容** ⇒ 整条 `git add` 失败且**一个文件都不 stage**。本仓 git 2.43.0 实测四种触发形态（**原子失败 ⇒ 归档移动一个都没进 git**）：

| # | 触发形态 | 实测报错 / 退出码 |
|---|---|---|
| 1 | change 目录从未被 git 跟踪（`openspec/changes/` 未纳管，而 `openspec/specs/` 被跟踪） | `fatal: pathspec 'openspec/changes/foo/' did not match any files`（exit 128） |
| 2 | 项目根本没有 `openspec/specs/` 目录 | `fatal: pathspec 'openspec/specs/' did not match any files`（exit 128） |
| 3 | 路径存在但被 `.gitignore` 覆盖（本仓 `.gitignore:47` 就是这个形态；`git.openspec_tracked` 未置 false 的项目很常见） | `The following paths are ignored by one of your .gitignore files`（exit **1**，非 128） |
| 4 | change 目录**已不在磁盘上、且从未被跟踪** | 同 #1（pathspec 在工作区与索引里都匹配不到） |

> 实测补充（纠正一个常见误解）：**空目录**不是触发形态 —— `git add <空目录>/` 返回 0（git 不索引目录本身），只有空子目录同理。真正的判据是「该 pathspec 有没有**可 stage 的文件**」。

**代码注释与实现不符，是缺陷的认知来源**（`archive.sh:1914-1918`）：

```
# git add on the deleted path stages the deletions; git rm -r is NOT needed
# (and would cause git add to fail since the path no longer exists in the
# working tree after rm). The `|| true` handles the case where the path
# doesn't exist (e.g. already cleaned up by openspec archive).
```

注释说的 `|| true` 挂在 `git reset HEAD` 上（:1923），**不在 `git add` 上** ⇒ 注释承诺的「路径不存在时兜底」**根本不存在**。注释里「`git rm -r` 会让 git add 失败」的理由也反了：真正的失败源是 **pathspec 匹配不到可 stage 内容**，与 `git rm` 无关。

### 失效链 A —— staging 契约破裂（产物丢失，可补救）

失败后 `git reset HEAD`（:1923）把索引还原 ⇒ 归档移动**一个都没进 git**：删除仍是 unstaged、归档副本仍是 untracked。调用方按 spec 要求容错（`archive.sh:1642` `commit_archive_moves "$name" "$main_root" || true`；spec :74-76 明写「MUST be tolerant to failure (use `|| true`)」）⇒ **失败被静默吞掉**（`2>/dev/null` 还把 git 的具体报错吞了，用户只看到「❌ commit_archive_moves: git add failed」，**无法定位是哪个 pathspec 不匹配**）。工作区留下「删除未提交 + 归档副本未跟踪」的半归档态，且**没有自愈路径**：`post_archive_cleanup.sh:229-261` 的 porcelain 分类只处理 ` D` / `M ` / `A ` / ` M` / `MM` / `AM` / `MD` / `MA`，**没有 `??` 分支** ⇒ 归档副本永远不进索引。

### 失效链 B —— amend 无前提守卫（历史被改写，不可逆）

`_lib/archive.sh:1713-1719` 在 `post_archive_cleanup` 之后执行 `git commit --amend --no-edit`，条件只是 `status --porcelain` 非空（**含纯 untracked 的情形**）。该 amend 的隐含前提是「HEAD == `commit_archive_moves` 刚建的归档提交」（见 `reduce-archive-commit-noise` 立项稿的「cleanup 合并进 archive 主体 commit」设计）。**前提不成立时它改写的是别的提交**。三条成立路径：

1. **失效链 A 触发**（归档提交缺席）⇒ HEAD 是 merge 提交（worktree 模式）或上一个 feature 提交（lightweight 模式）⇒ cleanup 的删除被折叠进无关提交，该提交被**重写**（SHA 变化），且提交里**只有删除、没有归档副本** ⇒ change 内容从 git 历史里被删掉却从未被归档 —— 与用户观察到的「清理产生的删除被 amend 进了 2d455313（现 6f5dc9aa）」完全一致。
2. **`SKIP_ARCHIVE_AUTO_COMMIT=yes`（既存违规，今天即生效）**：helper 在 `:1887-1890` 提前 return 0 且**不提交** ⇒ 归档移动全在未暂存状态 ⇒ `:1717` 仍会 amend ⇒ **违反 spec :33-40**（opt-out ⇒「no commit is created」+「working tree remains dirty for human review」）。opt-out 用户以为「我不要自动提交」，实际发生的是「**你的上一个提交被改写了**」。
3. **空索引也会改 SHA**：`git commit --amend --no-edit` 在**无 staged 改动**时仍会重写提交 SHA（实测 tree 未变，SHA `2306085` → `b0a4a4f`）⇒ 即使无残留，每次归档也会无谓地重写 HEAD。

沙箱逐字复刻真实调用序列的实测输出：

```
openspec archive 后:   D openspec/changes/foo/tasks.md    ?? openspec/changes/archive/
commit_archive_moves:  git add fatal(128) → reset HEAD → 什么都没 stage
post_archive_cleanup:  只 stage 了「删除」；?? 形态的归档副本不在白名单 case 里 ⇒ 永不 stage
amend:                 HEAD 被重写（SHA 变化），提交里只有删除、没有归档副本
```

**同源问题**：

- **`archive_commit_sha` 悬空**：`archive.sh:1646` 取 HEAD 写进 iteration.json，`:1718` 的 amend 又把它重写 ⇒ **记录的是已不存在的提交**（`archive-iteration-sync` spec :8 的**兜底口径**是 current HEAD SHA；本提案**新增**一条通用 MUST 作为契约）。同源第二采集点：`quick_closeout.sh:349` 采集 → `:363-367` 写入 → `:399-400` amend。
- **脏检查用错仓库**：`archive.sh:1908` 的 `git status --porcelain` 在 `cd "$main_root"`（:1912）**之前**执行 ⇒ 检查的是调用方 CWD 所在的仓库，而不是 main_root。
- **lightweight 路径的残留永不落库**：`phase3_archive.sh:318` 调 `post_archive_cleanup` 之后**没有任何 commit** ⇒ cleanup 的 staged 删除长期滞留（实测确认：该 `if` 块在 `post_archive_cleanup` 后直接 `fi`）。

**影响面**：三条归档路径共用同一 helper —— worktree 模式 `_lib/archive.sh:1642`、lightweight 模式 `skills/rdd-builder/scripts/phase3_archive.sh:304`、rdd-quick 收尾 `_lib/quick_closeout.sh:348`（后者还有同形的 amend：:399-400；其脏工作区守卫在 `:245-261`，读的是**归档之前**的 `git diff --cached --name-only`，垫不到 amend 时的前提）。

**为什么现有测试全绿**：`tests/integration/test_commit_archive_moves.bats` 第 1 例（:17-54）三个 pathspec 全部匹配得上（change 目录被跟踪 + `openspec/specs/my-cap/` 存在）⇒ **没有任何用例覆盖「某 pathspec 不存在 / 被 ignore」的形态**；第 2-5 例覆盖的是 skip / 幂等 / `openspec_tracked=false` 三条支路，同样碰不到该形态。

## 范围

- **In Scope**:
  - `_lib/archive.sh::commit_archive_moves` 的 staging 改为**逐路径容错**（按「有可 stage 内容」判据 add；被移走且仍被跟踪的目录用 `git rm -r --ignore-unmatch` 暂存删除，且**仅在目录已不在磁盘上时**），并让 git 的报错可见。
  - `_lib/archive.sh::archive_change`（:1710-1719）与 `_lib/quick_closeout.sh`（:399-400）的 amend **前置守卫**（只允许 amend 本次归档提交）+ **空索引不 amend**。
  - `skills/rdd-builder/scripts/phase3_archive.sh`（:318 之后）补齐 cleanup 残留的落库（今天该路径没有 commit）。
  - `archive_commit_sha` 的取值时机（**保留 step 8 原位**、amend 之后**只回填 SHA**），消除悬空 SHA。
  - `commit_archive_moves` 的脏检查改用 `git -C "$main_root"`（与 `cd` **成对**修改）。
  - 回归测试：`tests/integration/test_commit_archive_moves.bats` 增补缺失形态的用例 + 新增守卫用例（amend / 逃生阀 / 作用域）。
  - spec 增量：`openspec/specs/archive-auto-commit/spec.md` 增补「路径缺失形态」「amend 守卫」「容错 ≠ 静默」三个 scenario。
- **Out Scope**:
  - 不改 openspec CLI 自身的行为（它用 `fs.rename` 移动目录，行为正确）。
  - 不改 `archive(<name>): archive completed` 的 message 约定（`reduce-archive-commit-noise` 立项稿的 MUST NOT 约束）。
  - 不改 `git.openspec_tracked=false` 的短路语义，也不改 `SKIP_ARCHIVE_AUTO_COMMIT=yes` / `SKIP_POST_ARCHIVE_CLEANUP=yes` 两个逃生阀的语义（只修它们被 amend 绕过的事实）。
  - 不动 `post_archive_cleanup` 的白名单语义（`??` 不 stage 是正确行为 —— 判别力见 AC-13）。
  - 不改 `post_archive_cleanup` 的 modified 白名单（`improvement-approved.md` / `roadmap.md`）⇒ 归档提交**仍可能夹带** roadmap 改写（既有行为，见 §What Changes 3 的契约约束）。
  - 不做「把 3 条 pathspec 放宽成 `openspec/` 父目录级 add」的改法（见 §What Changes 的 Rejected alternative）。
  - **不追溯修复**用户仓里已被 amend 改写过的历史提交（不可逆）；另案（backlog：doctor 增加「归档目录存在未跟踪内容」的检测）—— 供用户自查残留。
  - **不改** `openspec/specs/post-archive-cleanup-hook/spec.md`（该 spec 仍写「hook MUST commit 1 个 `chore(post-archive)` 提交」，而实现自 `reduce-archive-commit-noise` v2.2.4 起早已不 commit —— 属**存量漂移**，本提案的独立提交用**不同 subject** 以免与该 spec 与 10 处 bats 断言三方互斥）；另案（backlog：post-archive-cleanup-hook spec 与实现漂移）。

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
- **GIVEN** 归档路径被 `.gitignore` 覆盖，**WHEN** 同上，**THEN** 归档移动仍被提交（不得因该 pathspec 被 ignore 而整体失败）。
- **GIVEN** 项目没有 `openspec/specs/` 目录，**WHEN** 同上，**THEN** 归档移动仍被提交（不得因该 pathspec 匹配不到而整体失败）。
- **GIVEN** 归档提交**未能**产生（helper 返回非 0），**WHEN** 走到 `post_archive_cleanup` 之后的 amend 步骤，**THEN** 上一个提交的 SHA **不得**变化；cleanup 残留以**独立提交**落库，并明确告警。
- **GIVEN** `SKIP_ARCHIVE_AUTO_COMMIT=yes`（helper 合法跳过、不提交），**WHEN** 走到 amend 步骤，**THEN** **零提交**（含不 amend），工作区保持脏以供人工审阅。
- **GIVEN** 工作区没有任何 staged 改动（只有 untracked），**WHEN** 执行 amend 判定，**THEN** **不得**执行 `git commit --amend`（不得无谓重写 HEAD 的 SHA）。
- **GIVEN** 归档完成（含 amend），**WHEN** 读 `.rddf/state/iteration.json` 的 `archive_commit_sha`，**THEN** 该值 == 当前 HEAD 的 SHA（不得悬空）。
- **GIVEN** 调用方 CWD 不在 `main_root`（如 worktree 路径），**WHEN** `commit_archive_moves` 做「工作区是否干净」判定，**THEN** 判定的是 `main_root` 的工作区（不是 CWD 的）。
- **GIVEN** lightweight 模式归档完成，**WHEN** 检查工作区，**THEN** **无 staged 残留**（今天 `phase3_archive.sh:318` 之后无人 commit）。

## Why

归档是 rdd-workflow 的**状态收敛动作** —— 它把「一个进行中的 change」转成「git 历史里的一个归档 change + iteration.json 的一条 archived 记录」。这份收敛必须**原子**：要么归档副本进了 git 且记账指向那个提交，要么明确失败让人来收拾。

今天的实现在这两点上都不成立：

- **静默失败（失效链 A）**：pathspec 匹配失败时 helper 打印一行「git add failed」就返回 1，而三个调用点全部 `|| true` / `|| rc=3` 吞掉 ⇒ 用户看到的是「归档成功了，但工作区还脏着、归档目录还是 untracked」。这个状态**没有自愈路径**：`post_archive_cleanup` 只 stage 删除类残留，归档副本永远进不了索引；下一次归档会继续在同一个脏树上叠加。
- **静默改写历史（失效链 B）**：amend 的前提（HEAD 是归档提交）从未被校验。前提不成立时，它改写的是**别的提交** —— 用户侧看到的就是一个自己没提交过的提交 SHA 变了（2d455313 → 6f5dc9aa），且该提交里出现了一条与它主题无关的删除。**「谁改了我的历史」是所有 git 事故里最难查的一类**，而这里是自动化在无人值守地做。

两条链的严重性不同：A 的后果是**产物丢失但可补救**（工作区里文件还在），B 的后果是**历史被改写且不可逆**。但它们共用一个前提 —— **「归档提交存在」**。所以本提案不拆分，而是把「保证归档提交存在」与「保证 amend 只作用于归档提交」作为**同一条修复链的两个必要条件**来写。

缺陷 A 的成因不是 git 语义难懂，而是**代码注释承诺了一个不存在的兜底**（:1914-1918）⇒ 后续维护者读注释就会以为「路径不存在已经被处理了」。缺陷 B 的成因不是 amend 用错了，而是**隐含前提没有守卫**：amend 的合法形态是「把 cleanup 折进刚建的归档提交」，非法形态是「把 cleanup 折进任意 HEAD」—— 后者不是边界情况，是**默认行为**。

两者叠加的严重性在于**它们互相掩盖**：A 让归档提交缺席 ⇒ B 把清理结果折进错误提交 ⇒ 从 git log 看「归档提交好像还在」（只是内容被换掉了），从 `git status` 看「只剩几个 untracked 目录」—— 两个信号都不指向「归档产物丢了」。

**本提案真正要立的一条原则**：「**容错 ≠ 静默**」。归档提交失败**不该**阻断 ship 流程（spec :74-76 的容错契约保留），但它**必须**可见（点名失败的 pathspec），且**绝不允许**用「改写既有提交」来掩盖失败。

## What Changes

1. **staging 逐路径容错**（`_lib/archive.sh::commit_archive_moves`）：
   - **存在判据 = 有可 stage 内容**，不是 `[ -d ]`：对 `openspec/changes/<name>/`、`openspec/changes/archive/`、`openspec/specs/` 逐个用 `git status --porcelain -uall -- <path>` 判定非空才 `git add`；
   - **删除的暂存**：仅当 `[ ! -e "$main_root/openspec/changes/$name" ]` **且** `git ls-files -- "openspec/changes/$name"` 非空（仍被跟踪）时，用 `git rm -r --ignore-unmatch --` 暂存删除；**目录仍在磁盘上时禁止用 `git rm`**（会删掉工作区文件，属新增的数据删除）；
   - 保持**严格路径作用域**不变。
   - **Rejected alternative**：`git add -A -- openspec/changes/ openspec/specs/`（父目录级）—— 会把其它 active change 的脏改动一起 stage 进归档提交，违反 helper 的既有设计意图（spec :10-13「Stages exactly 3 paths derived from the openspec archive output」），且与「归档提交只含本次归档产物」的语义冲突 ⇒ 否决。
2. **失败可见（容错 ≠ 静默）**：`git add` 的 stderr 不再被 `2>/dev/null` 丢弃；失败信息须点名**是哪个 pathspec**匹配不到或被 ignore。调用方的 `|| true` 容错按 spec 保留（`archive-auto-commit` :74-76），但 helper 自身的失败输出必须落到用户可见的 stdout/stderr。
3. **amend 前置守卫**（`archive.sh:1717-1719`、`quick_closeout.sh:399-400`、`phase3_archive.sh` 补齐路径）：
   - **判据定案 = SHA 比对**（不用 subject 比对：同名 change 二次归档会假阳性）。`commit_archive_moves` 在成功创建归档提交时向 stdout 输出一行 `ARCHIVE_COMMIT_SHA=<sha>`；调用方捕获 stdout（命令替换在父 shell 取结果 ⇒ 跨 subshell 有效；`quick_closeout.sh:348` 的 `( cd "$root" && … )` 调用点须改为「捕获后回显」，避免吞掉 helper 的用户可见输出），再与 `git -C "$main_root" rev-parse HEAD` 比对；
   - **不匹配 / helper 跳过 / helper 失败** ⇒ **跳过 amend**，cleanup 残留由**调用方**以独立提交落库，subject 统一为 `chore(archive-residue): <name>`（**不得**复用 `chore(post-archive)` —— 该 message 已被实现弃用并被 10 处 bats 断言约束，见 §范围 Out Scope），并打印明确告警 ⇒ **绝不改写既有提交**；
   - **契约边界**：守卫只保证「不改写非归档提交」，**不**保证「归档提交只含归档产物」—— `post_archive_cleanup` 的 modified 白名单（`improvement-approved.md` / `roadmap.md`，:49-56）被 `git add` 后同样会被 amend 进归档提交，这是既有行为，本次不改；
   - **空索引不 amend**：判定条件从 `git status --porcelain` 非空（把纯 untracked 也算进去）改为 `git -C "$main_root" diff --cached --quiet` —— 退出码 0 = 无 staged 改动 ⇒ 跳过 amend；退出码 1 = 有 staged 改动 ⇒ 可 amend；**其他退出码 = 错误 ⇒ 跳过 amend 并告警**（实测：非仓库上下文里该命令返回 1，与「有改动」同码，故必须带 `-C` 且区分退出码）。
4. **lightweight 路径补齐**（`skills/rdd-builder/scripts/phase3_archive.sh`）：`post_archive_cleanup` 之后若无归档提交可 amend，则按 §What Changes 3 的同形逻辑把残留独立提交 ⇒ 该路径不再长期滞留 staged 残留。
5. **`archive_commit_sha` 不悬空**：**保留 step 8（`archive.sh:1645-1647`）原位不动** —— tasks.md sidecar（:1658-1662）明写「Must run AFTER step 8 … so the [x] count is taken from the original file」；改为 **amend 之后只回填 SHA**（再次调用 `mark_iteration_archived` 或独立的 sha 回填函数），使记录的 SHA 恒等于当前 HEAD。
6. **脏检查用对仓库（成对修改）**：`archive.sh:1908` 改为 `git -C "$main_root" status --porcelain`，**同时保留** `:1912` 的 `cd "$main_root"` —— 后续 `git add` 用的是相对路径，删掉 `cd` 会让 pathspec 失效。两条必须成对改。
7. **回归测试**（现有测试全绿是因为没有覆盖「某 pathspec 不存在 / 被 ignore」的形态）：
   - `tests/integration/test_commit_archive_moves.bats` 增补：① change 目录未被跟踪；② 归档路径被 `.gitignore` 覆盖；③ 项目无 `openspec/specs/` 目录 ⇒ 三种形态都必须产生恰好 1 个 `archive(<name>): archive completed` 提交、归档副本在该提交内、工作区干净；
   - 新增 amend 守卫用例 —— 归档提交失败 / `SKIP_ARCHIVE_AUTO_COMMIT=yes` 时，上一个提交的 SHA **不得**变化，残留以独立提交落库；
   - 新增空索引用例 —— 无 staged 改动时不得产生 amend（HEAD SHA 不变）；
   - 新增无关 change 隔离用例 —— 另一个 active change 的脏文件**不在**归档提交内；
   - 新增源码级断言 —— `_lib/archive.sh` 不再出现三连 pathspec 的 `git add` 字面量（本仓先例：`test_archive_sibling_commit_semantics.bats:121`）；
   - 新增 `archive_commit_sha` 用例 —— 三条路径各自归档后 iteration.json 记录的 SHA == 当前 HEAD。

## Acceptance

> 作用域标注：**helper 级** = 直接调 `commit_archive_moves` 的夹具；**调用方级** = 经 `archive_change` / `phase3_archive.sh` / `quick_closeout.sh` 的夹具；**端到端级** = 完整归档流程。

- [ ] **AC-1（helper 级 · 失效链 A · changes/ 未被跟踪）** `openspec/changes/<name>/` 从未被 git 跟踪时（`openspec/changes/` 未纳管、`openspec/specs/` 已纳管），`commit_archive_moves` 仍产生**恰好 1 个** `archive(<name>): archive completed` 提交，归档副本在该提交内，工作区干净。
- [ ] **AC-2（helper 级 · 失效链 A · 路径被 ignore）** 归档路径被 `.gitignore` 覆盖时，`git add` 不得使整条 staging 失败：归档移动仍被提交；且失败信息里**能看出**是哪个 pathspec 被 ignore（实测形态：`The following paths are ignored by one of your .gitignore files`，exit 1）。
- [ ] **AC-3（helper 级 · 失效链 A · 无 openspec/specs/）** 项目没有 `openspec/specs/` 目录时，归档移动仍被提交（**不得**因该 pathspec 匹配不到而整体失败），且路径作用域仍是那 3 条路径 —— 断言方式：**放一个无关 active change 的脏文件，断言它不在归档提交内**（不做否定式表述）。
- [ ] **AC-4（调用方级 · 失效链 B · 归档提交缺席）** 归档提交**未**产生（helper 返回非 0）时，amend 步骤**不得**执行：上一个提交的 SHA 保持不变，cleanup 残留以独立提交（subject `chore(archive-residue): <name>`）落库并有明确告警。
- [ ] **AC-5（调用方级 · 失效链 B · 空索引）** 无任何 staged 改动（只有 untracked）时**不得**执行 `git commit --amend`（HEAD 的 SHA 与 tree 均不变）。
- [ ] **AC-6（端到端级 · 记账不悬空）** 归档流程结束后 `.rddf/state/iteration.json` 的 `archive_commit_sha` == 当前 HEAD 的 SHA（满足 `archive-iteration-sync` 的兜底口径；本提案新增通用 MUST）。
- [ ] **AC-7（端到端级 · 三路径逐路径记账）** 三个采集点各自归档后记账 SHA == 当前 HEAD：`archive.sh:1646`（worktree）、`quick_closeout.sh:349`（rdd-quick）、`phase3_archive.sh`（lightweight）。
- [ ] **AC-8（helper 级 · 脏检查用对仓库）** 调用方 CWD ≠ `main_root` 时，「工作区是否干净」判定的是 **main_root** 的工作区。
- [ ] **AC-9（helper 级 · 判别力）** ① 行为级：无关 active change 的脏文件不在归档提交内（AC-3 同款断言）；② 源码级：`_lib/archive.sh` 不再出现三连 pathspec 的 `git add` 字面量 —— **删掉「逐路径容错」逻辑 ⇒ AC-1/AC-2/AC-3 必须变红**；**删掉 amend 前置守卫 ⇒ AC-4 必须变红**。
- [ ] **AC-10（调用方级 · 逃生阀不打折 · SKIP）** `SKIP_ARCHIVE_AUTO_COMMIT=yes` 时：**零提交**（含不 amend —— 今天 `:1717` 仍会 amend，属既存违规）、工作区保持脏以供人工审阅、`iteration.json` **不**写入伪造 SHA。
- [ ] **AC-11（调用方级 · 逃生阀不打折 · openspec_tracked=false）** `git.openspec_tracked=false` 时同样零提交，且新增的「独立提交 cleanup 残留」逻辑**不得**触发（该分支已是 git-commit-free：`archive.sh:1594` / `quick_closeout.sh:399`）。
- [ ] **AC-12（端到端级 · lightweight 残留）** lightweight 模式归档后**无 staged 残留**（今天 `phase3_archive.sh:318` 之后无人 commit）。
- [ ] **AC-13（helper 级 · 白名单结论的判别力）** 归档提交成功后，工作区**不得**再出现 `?? openspec/changes/archive/`（这是「`post_archive_cleanup` 不 stage `??` 是正确行为」这一结论的判别力来源）。⚠ 例外：归档目录被 `.gitignore` 覆盖的项目拿不到「工作区干净」—— 该例外须在实现文档里写明。
- [ ] **AC-14（回归覆盖）** `tests/integration/test_commit_archive_moves.bats` 新增 AC-1 / AC-2 / AC-3 三形态用例 + AC-4 / AC-5 / AC-9 / AC-10 守卫用例，全部 PASS；**受影响既有测试逐条核对**：`test_commit_archive_moves.bats`（现有 5 例）、`test_archive_sibling_commit_semantics.bats:118-125`（硬编码断言 `archive_commit_sha=$(git -C "$main_root" rev-parse HEAD` 字面量 —— AC-6 的取值时机若改写该行会变红）、`test_post_archive_cleanup_hook.bats:52,78,102,115,132,145` 与 `test_post_archive_cleanup_changes.bats:79,94`、`test_post_archive_cleanup_changes_e2e.bats:155,183`（断言不得出现 `chore(post-archive)` —— 本提案的独立提交用 `chore(archive-residue)` 以免冲突）。

## Capabilities

- **归档提交从「best-effort + 静默失败」变为「要么成功、要么可见地失败」**：任何一条归档路径（worktree / lightweight / rdd-quick）产出的归档提交，都必然包含该 change 的归档副本；不存在「归档副本永远 untracked」的中间态。
- **归档流程不再改写非归档提交**：cleanup 残留要么折进本次归档提交（前提成立），要么独立提交（前提不成立）—— 不再出现「用户没提交过的提交 SHA 变了」，**包括 opt-out 路径**。
- **归档记账与 git 事实一致**：`iteration.json` 的 `archive_commit_sha` 恒等于当前 HEAD（三条路径皆是）。
- **「容错 ≠ 静默」成为显式契约**：归档失败不阻断 ship 流程，但必须点名失败原因，且不得留下 staged 索引或被改写的提交。

## Impact

- **正面**：消除两类历史污染（归档产物丢失、归档提交改写无关提交）；把一个「归档成功但产物没进 git」的静默态变成可观测的失败或确定的成功；顺带修掉 opt-out 路径上**今天就在发生**的历史改写。
- **兼容性**：`archive-auto-commit` spec 的「helper 调用 MUST 容错（`|| true`）」**保留不变** —— 本提案新增的是「**容错 ≠ 静默**」：helper 仍不阻断 ship 流程，但失败必须可见，且失败时不得改写历史。
- **风险 1（amend 守卫的行为变化）**：守卫生效后，部分「本来靠 amend 静默兜底」的场景会改为**独立提交** cleanup ⇒ 归档产生的 commit 数可能从 2 变 3（merge + archive + residue）。这是有意的：宁可多一个语义清晰的提交，也不要改写历史。**实施时须逐条核对** AC-14 列出的既有测试断言。
- **风险 2（quick_closeout 的 rc 语义 —— 已定案）**：保留 `|| rc=3`（归档提交缺失本身是未完成态，outcome 收据不应写 completed），**同时**要求 helper 失败必须打印（第三条语义要求）。不改为「可见但不失败」。
- **风险 3（helper 签名/输出面变化）**：新增 stdout 标记行 `ARCHIVE_COMMIT_SHA=<sha>` 改变了 helper 的输出契约 —— 调用方须捕获并回显 stdout（`quick_closeout.sh:348` 的 subshell 调用点必须改写）。既有 bats 若断言 helper 的完整 stdout 需同步核对（`test_commit_archive_moves.bats` 现有 5 例只断言 status / commit 数 / subject / 工作区，不受影响）。
- **已知限制（本次不扩大作用域）**：① `openspec/changes/archive/` 是所有归档的**共用目录**，并行会话中另一个 change 刚归档的产物会被一起 stage 进本次提交 —— 严格 pathspec 作用域下仍会发生；扩大作用域会违反 spec :10-13 的三条路径契约 ⇒ 记为既有限制。② 归档提交**仍可能夹带** `post_archive_cleanup` 的 modified 白名单内容（`improvement-approved.md` / `roadmap.md`）⇒ 守卫只保证「不改写非归档提交」，不保证「归档提交只含归档产物」。③ 归档目录被 `.gitignore` 覆盖的项目拿不到「工作区干净」（AC-13 的例外）。
- **不做的事**：不追溯修复用户仓已被改写的历史（不可逆）；doctor 的「归档目录未跟踪」检测另案（backlog：doctor 增加「归档目录存在未跟踪内容」的检测），避免一条提案承载两个决策点。
