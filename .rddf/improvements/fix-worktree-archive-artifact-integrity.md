---
优先级: P1
来源: 拆自 `fix-worktree-mode-integrity`（父稿面 B + 面 C；planner 2026-11-29 批准，拆分决议见 `.planner-handoff.json::proposal_split`）；证据来自 change `fix-commit-gate-generator-fake-green` 的 P2/P3 实测 + `fix-worktree-root-resolver-contract` 的归档实测
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已落地（2026-11-30 归档 `2026-11-30-fix-worktree-archive-artifact-integrity` · capability = worktree-archive-artifact-integrity · 7 条 ADDED requirement；P2.5 用户选 merge）
主题: worktree 模式归档的两个死锁 —— 归档读陈旧 artifacts（面 B）+ 归档门读错根（面 C）
---

**优先级**: P1 | **来源**: 父稿面 B/C 的实测证据 | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: worktree 模式归档的两个死锁 —— 归档读陈旧 artifacts（面 B）+ 归档门读错根（面 C）

> 本稿是父稿 `fix-worktree-mode-integrity` 的**面 B + 面 C 切分**。面 A 段 1（root-resolver SSOT）已由
> `fix-worktree-root-resolver-contract` 归档；面 A 段 2（两份 capability 的 MODIFIED delta）另由
> `fix-spec-delta-modified-body-duplication` 解锁后另开 change。

**delta**: added worktree-archive-artifact-integrity

**语义要求**: worktree-artifacts-synced-before-archive | modifies: worktree-archive-artifact-integrity In worktree mode with `openspec` untracked, the archive SHALL sync the artifacts (`openspec/changes/<name>`, `.rddf/plans/<name>.md`) from the worktree to the main repo first — the worktree copy is authoritative. The sync SHALL compare per-file sha256 against the carry-time baseline: both unchanged ⇒ no action; worktree changed ⇒ overwrite the main copy; any side changed ⇒ fail closed naming the files. It SHALL NOT run when `openspec` is tracked. | worktree artifacts are synchronized before the archive | a change was implemented in a worktree, `openspec` is untracked, and the archive runs | the main repo's copy of the change artifacts equals the worktree copy before `openspec archive` runs ;; archive-gate-sees-the-implementation-tasks-after-sync | modifies: worktree-archive-artifact-integrity In worktree mode with `openspec` untracked, the archive SHALL synchronize the change artifacts from the worktree to the main repository BEFORE the archive gate runs, so the gate reads the implementation's up-to-date `tasks.md` — the worktree copy is the authoritative one — instead of the main repository's stale copy. | the gate sees the implementation's completed tasks | a change's tasks are checked in the worktree while the main repository's copy is stale | the archive gate reports the tasks as completed and does not refuse the archive ;; archive-backs-up-the-target-spec-before-applying-a-delta | modifies: worktree-archive-artifact-integrity Before applying a change-local delta to a capability spec, the archive SHALL copy the target spec into the project state directory, so an interrupted or wrong archive can be restored when the spec tree is not under version control. | the target spec is backed up before the delta is applied | an archive applies a delta to a capability spec | a copy of the pre-archive spec exists in the project state directory ;; archive-refuses-a-delta-with-duplicate-scenario-names | modifies: worktree-archive-artifact-integrity Before applying a change-local delta, the archive SHALL reject a delta that declares the same scenario name twice within one requirement, naming the duplicated scenario, because two same-named scenarios with different semantics are a silent contradiction that `openspec validate` does not report. | a delta with a duplicated scenario name is refused | a change-local delta declares the same scenario name twice within one requirement | the archive is refused naming the duplicated scenario, and the main spec is left unchanged ;; archive-sync-assumes-the-worktree-wins-when-no-baseline-was-recorded | modifies: worktree-archive-artifact-integrity When no carry-time baseline was recorded, the archive SHALL still copy the worktree's change artifacts over the main repository's copies — overwrite only, never delete — and print a visible warning that conflict detection was unavailable, because the worktree copy is the authoritative one. | the sync copies the worktree copy when no baseline exists | a worktree implementation started through the downgrade path, so no baseline was ever recorded | the archive copies the worktree artifacts over the main repository's copies without deleting any, and warns that conflict detection was unavailable ;; archive-refuses-to-delete-main-artifacts-when-the-worktree-change-directory-is-gone | modifies: worktree-archive-artifact-integrity When the worktree's change directory is missing or empty, the archive SHALL fail closed and name that directory, because every baselined file would otherwise look like a deliberate deletion and the main repository's artifacts would be bulk-deleted — the change tree is not under version control, so that deletion is unrecoverable. | the sync fails closed when the worktree change directory is missing | the worktree's openspec/changes/<name> directory is missing or empty at archive time | the archive is refused naming that directory and the main repository's artifacts are left intact ;; archive-refuses-an-added-requirement-that-already-exists-in-the-capability | modifies: worktree-archive-artifact-integrity Before applying a delta, the archive SHALL reject a requirement declared under ADDED Requirements whose name already exists in the target capability spec, because from the delta alone it cannot tell whether that name replaces the existing requirement or duplicates it — an ambiguity that `openspec validate` does not report. | an ADDED requirement that already exists is refused | a delta declares under ADDED Requirements a requirement whose name already exists in the target capability spec | the archive is refused naming the requirement and the main spec is left unchanged

## critic 处置记录（2026-11-30 · 架构面审稿第 1 轮 REJECT 的 3 个 BLOCKER）

| BLOCKER | 处置 |
|---|---|
| B1 冻结契约描述了实现不具备的机制（delta 正文说「门读 worktree」，实现是「先同步、门仍读主仓」） | ①delta 正文改写为 `archive-gate-sees-the-implementation-tasks-after-sync`（描述真实机制）；②approved 稿 In Scope #5 同步纠正（并记下「改传 `wt_path` 会让门内 file-presence guard 在 worktree 内静默失效」的理由） |
| B2 守卫 + 备份只挂在 tracked=false，而契约无条件 | `archive_spec_preflight` 提到**三条归档路径**的公共位置（`_lib/archive.sh` 的 tracked=false / tracked=true 分支 + `phase3_archive.sh` 的 lightweight 路径），全部在 `openspec archive` 之前 |
| B3 `phase2` 第二条 carry 路径（lightweight→worktree 降级）没记基线 ⇒「无基线 ⇒ 跳过同步」使面 B 静默失效 | ①降级路径补记基线（`phase2_execute.sh` 现 2 处 `record_artifact_baseline`）；②「无基线」改为**按权威副本覆盖主仓（只覆盖不删除）**并打可见告警（不再静默跳过）—— 方向与 D-1 一致；③基线记录**幂等**（已有基线不重记 ⇒ P2 重跑不会把基线刷成陈旧状态） |

SHOULD_FIX 处置：S1（worktree 侧 change 目录整体缺失 ⇒ fail-closed，不批量删除）/ S2（pin 测试：主 spec 里存在重复场景名时 `openspec validate --all` 仍报 passed ⇒ 证明本地守卫必要）/ S4（ADDED 形态下 requirement 名已存在于目标 capability ⇒ 拒绝）/ S5（requirement 分块正则只看 spec delta 的段标题）已一并修；S3（`_carry_artifacts` 覆盖 worktree 同名文件 ⇒ P2 重跑会毁掉 worktree 内编辑）属**既有缺陷**（本 change 只让基线记录**幂等**：已有基线时不重记），登记为 follow-up。S6（备份目录无清理策略）登记为 follow-up（见「备注」段）；NITS 均已处理（见下一段 ⑤）。

SHOULD_FIX 处置（第 2 轮 APPROVE_WITH_CONDITIONS）：①`proposal.md` 的「统一 gate root」旧机制已改为「面 C 由同步解决，不改 gate root」（含 `wt_path` 会让 file-presence guard 静默失效的理由）；②契约补 3 条被代码强制的形态（无基线 ⇒ 覆盖+告警 / worktree change 目录缺失 ⇒ fail-closed / ADDED 同名 ⇒ 拒绝），requirement 由 4 条增为 7 条；③R2 补 `with openspec untracked` 限定；④接线顺序断言改匹配**调用点**（原先命中函数定义，是空断言）；⑤ADDED 拒绝理由改为「结果不确定（openspec 按名键控，是替代还是重复无法从 delta 看出）」。

## 架构依据

`rdd-builder` 的 worktree 模式把实现放进独立工作树，归档回主仓执行。2026-11-29 在该模式下实测到两个死锁。

### 面 B — 归档读的是主仓的**陈旧** change artifacts

- P2 的 `_carry_artifacts`（`skills/rdd-builder/scripts/phase2_execute.sh`）把 `openspec/changes/<name>`
  + `.rddf/plans/<name>.md` **单向搬进** worktree；
- P3 在 `git.openspec_tracked=false` 时**回主仓**执行 `openspec archive`，读的是**主仓**那份
  ⇒ **worktree 内对 delta / tasks / design 的修改不会生效**；
- 实测后果：delta 在 worktree 内已修好（同名场景 1 条）且 `openspec validate --strict <change>`（单 change 级）valid，
  归档后主 spec 出现**两条同名、THEN 互相矛盾**的场景，而 `openspec validate --specs` 报 **169 passed / 0 failed**；
- **本次（`fix-worktree-root-resolver-contract`）再次实测**：worktree 内勾完 tasks.md（9/9）后，
  主仓副本仍是 0/9 ⇒ iteration.json 记 `tasks_done=0`，必须**手工把 artifacts 拷回主仓**才能归档
  （本次手工同步了 `tasks.md` 与 `design.md`）⇒ 机制性缺陷，非偶发。

### 面 C — 归档门的 tasks_root 与实现所在根不一致

`_lib/archive.sh`：
- tracked=false 分支（约 1024 行）以 **`main_root`** 作为 tasks_root；
- tracked=true 分支（约 1054 行）以 **`wt_path`** 作为 tasks_root。

⇒ worktree 模式（tracked=false + worktree 存在）下，agent 在 **worktree 内**勾 tasks，
门却读**主仓副本** ⇒ 「0 个完成任务」⇒ 拒绝归档。**比面 B 更致命且更便宜**（改一个变量 vs 搬一整套机制）。

### 面 C′ — 归档前缺少「哪个副本权威」的规则

worktree 与主仓**各有一份** `openspec/changes/<name>/`，两人都可能改过。现有机制**既不记录基线，
也不检测冲突，更不指定谁赢** ⇒ 只能靠人肉同步（本仓两次都是手工拷）。

## 权威副本规则（design 的必答题，先定后改）

**worktree 副本为权威**（它是「被实现、被验证」的那一份）。基线 = **P2 carry 时刻记录的 per-file sha256**
（写进 builder handoff）⇒ 四格真值表：

| 主仓副本 | worktree 副本 | 动作 |
|---|---|---|
| == 基线 | == 基线 | 无差异 ⇒ 不做任何事 |
| == 基线 | ≠ 基线 | **覆盖**主仓副本（worktree 赢），逐文件记录覆盖清单 |
| ≠ 基线 | == 基线 | **fail-closed**：主仓被第三方改过 ⇒ 指名到文件（不静默择一） |
| ≠ 基线 | ≠ 基线 | **fail-closed**：两侧都动过 ⇒ 指名到文件 |

补充：worktree 侧**缺文件**而主仓有 ⇒ 属**删除语义**（单向 `cp` 不删）⇒ 需按差集删除并记录；
同名等长但内容不同 ⇒ 走 sha256 比较，不比 mtime。

## 范围

**In Scope**：

1. **基线记录**：`phase2_execute.sh::_carry_artifacts` 在 carry 时记录**每文件 sha256** 到 builder handoff
   （⇒ 原稿「不改 P2 carry 清单」与方案自相矛盾，已改为 In Scope）；
2. **归档前同步**：`phase3_archive.sh` **只在 `openspec_tracked=false` 分支**、**`archive_premerge_check` 之后**、
   **`openspec archive` 之前**执行；tracked=true 分支**不得**预写主仓（会让 merge 因 dirty 失败）；
   同步**只**覆盖 `openspec/changes/<name>` + `.rddf/plans/<name>.md`，禁 `git add -A`；
3. **delta 内部场景唯一性预检**（守卫）：delta 的**每个 requirement 内**不得出现**同名场景两次**
   ⇒ 否则**拒绝并指名**。
   ⚠️ **判据已纠正（2026-11-30，builder 实施前核实）**：本稿原写的「delta 的 scenario 名 ∩ 现有 spec 同
   requirement 的 scenario 名 = ∅」是**错的** —— openspec 的场景守恒按**名字**键控，**同名替代是合法形态**
   （`fix-commit-gate-generator-fake-green` 已把生成器改成「按场景名替代」）；按原判据，
   `fix-canonical-root-contract-spec` / `fix-canonical-root-wrapper-spec` 两份**刚归档**的 delta
   （都含同名场景替代）会被**误拒** ⇒ 该判据会拦下合法交付。
   ⇒ 真正的失败形态是 **delta 内部**出现两条同名场景（旧生成器「逐字复制 + 追加同名」⇒ 归档后两条同名且
   THEN 矛盾，而 `openspec validate` 仍绿）⇒ 守卫查 delta 自身的唯一性即可，且**不误伤**合法替代；
4. **可恢复性**：归档前把目标 spec 复制到 `.rddf/state/` 作备份（`openspec/` 不在 git ⇒ 没有 revert 兜底）；
5. **统一 gate root**（面 C）：**不改**门读哪个根 —— 门继续读主仓（`tracked=false` 分支的注释给的理由成立：
   openspec/ 未入库 ⇒ worktree 里既没有 `openspec/changes/<name>/tasks.md` 也没有 `.rddf/state/verifier/`），
   改传 `wt_path` 会让门内的 file-presence guard（读 `$tasks_root/.rddf/improvements/<name>.md`，
   该路径**不在** carry 清单里）在 worktree 内**静默失效**。
   ⇒ 面 C 由**面 B 的同步**解决：先同步（权威副本 = worktree），门随后读到的就是最新 tasks.md；
6. **pin 测试**：人为造一条重名场景 ⇒ 断言 `openspec validate --specs` **仍然绿**（证明本地守卫必要，
   防「半年后因为 validate 绿了」把守卫删掉）。

**Out of Scope**：

- 不改 `openspec archive` 的语义（第三方 CLI）；
- 不改 P2 carry 的**搬入**方向（它只负责搬进去）；
- 不把「同名 Scenario 守卫」扩成通用 spec linter（只做上面那一条交集判据）；
- 不处理 tracked=true 分支的同步（它靠 merge 带回）。

## 关键场景

1. worktree 内改 delta ⇒ 归档后主 spec 的该 requirement 下**恰好 1 条**该场景且 THEN 为新语义。
2. 主仓副本被第三方改过（≠ 基线）⇒ 同步 fail-closed 并指名文件。
3. 两侧都被改过 ⇒ fail-closed，指名到文件。
4. worktree 内勾完 tasks.md ⇒ 归档门读到 `tasks_done == tasks_total > 0`（现状读到 0 而拒）。
5. 人为造与既有场景同名的 delta 场景 ⇒ 归档前拒绝并指名。
6. tracked=true 分支 ⇒ 不做同步（靠 merge 带回）；lightweight 模式 ⇒ 行为不变。

## 技术约束

- 同步必须**窄**（两个路径），不得宽粒度覆盖别人的改动；
- 差异判定用 sha256，不比 mtime；
- 守卫必须在 `openspec archive` **之前**跑（之后无法 revert）；
- 冲突一律 fail-closed 并**指名**，不静默择一；
- 两个面（同步 / gate root）**分开提交、分开关**，任一可独立回滚。

## 验收标准

- [ ] **AC1（红→绿 · 同步）** fixture：worktree 内改 delta 后归档 ⇒ 断言「主 spec 的该 requirement 下
      **恰好 1 条**该场景，且 THEN 为新语义」（不是「反映新语义」这种不可机判的说法）⇒ 现状红（用旧的）；
- [ ] **AC2（四格真值表）** 4 个 fixture 覆盖上表四行，断言「覆盖 / 拒绝 / 指名字段级路径」；
- [ ] **AC3（守卫）** 人为造一条与既有场景同名的 delta 场景 ⇒ 归档前拒绝并指名；
      同一 fixture 下断言 `openspec validate --specs` **仍然绿**（pin 住「validate 抓不到」）；
- [ ] **AC4（面 C · gate root）** worktree 内勾完 tasks.md ⇒ 归档门放行（现状读到 0 而拒 ⇒ 红）；
- [ ] **AC5（可恢复）** 归档前目标 spec 已备份到 `.rddf/state/`，断言备份存在且可还原；
- [ ] **AC6（lightweight 非回归）** 既有归档用例全绿；轻量路径不做同步（无 worktree）；
- [ ] **AC9（spec 侧）** 新 capability `worktree-archive-artifact-integrity` 的 **4 条 ADDED requirement**
      （同步 / gate root / 备份 / delta 场景唯一性）由**生成器**产出（`## ADDED Requirements`），
      `openspec validate --all` ⇒ 0 failed；requirement 正文 ≤ 500 字符（含 `modifies:` 行）；
- [ ] **AC7（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）；
      `openspec validate --all`（0 failed）。

**变异演练（PR 证据，不进 AC checkbox）**：① 关掉同步 ⇒ AC1 红；② 关掉跨副本守卫 ⇒ AC3 红；
③ 把 gate root 改回 `main_root` ⇒ AC4 红。

## Capabilities

- MUST: 归档所用的 change artifacts 与验收时的副本一致（面 B）。
- MUST: 归档门读到**实现所在根**的 tasks.md（面 C）。
- MUST: 冲突 fail-closed 并指名；同名 Scenario 必须被本地守卫拦下（openspec 查不出）。
- MUST NOT: 用宽粒度同步把别的 change 的改动带进来；不得静默择一。

## Impact

| 面 | 影响 |
|---|---|
| `skills/rdd-builder/scripts/phase2_execute.sh` | 基线（per-file sha256）记录 |
| `skills/rdd-builder/scripts/phase3_archive.sh` | 同步 + 守卫 + 备份的挂载点 |
| `_lib/archive.sh` | 场景交集守卫 + gate root 统一 |
| `.rddf/state/builder/<name>.json` | 基线与冲突证据的落点 |
| 所有 worktree 模式的 change | 解除「归档用陈旧 artifacts / 勾完 tasks 仍被拒」两个死锁 |

## 备注（超出本 change 范围 · 只登记不处理）

- **S3（既有缺陷）**：`_carry_artifacts` 在 P2 重跑时会**覆盖 worktree 内同名文件**（worktree 里的编辑被 carry
  过去的主仓副本顶掉）。本 change 只让基线记录**幂等**（已有基线不重记），**没有**修这件事；两者耦合 ——
  修 S3 时必须同时把基线语义改成显式幂等（否则基线会随 carry 漂移）。**本次不做**。
- **S6（既有缺陷）**：`spec-backup` 备份目录无清理策略（每次归档一份，长期累积）。**本次不做**。
- **观察（既有机制，普遍存在）**：`sync_iteration_after_archive` 对 `tasks_done` / `tasks_total` 采用
  「已存在则不覆盖」⇒ 立项时登记为 0 的条目归档后仍显示 0/N。实测本仓 **382 条 archived 中 78 条**如此
  （本条归档后为 0/5）。`status=archived` 正确，且 `discover_eligible` 只认 `in_worktree`/`completed`
  ⇒ **无功能影响，仅展示失真**；`.rddf/state/iteration.json` 是 `rddf` CLI 单写 ⇒ 未手改。**本次不做**。
- **观察（既有缺陷，主 worktree 分支）**：`phase2_execute.sh` 的主 worktree 分支在 `git worktree add` 失败时
  把 `WT_PATH` 回落成 `$PROJECT_ROOT`（主仓）并**继续**按 worktree 模式记录 handoff —— 而**降级分支**明确禁止
  这种「handoff 声称 worktree、实际跑在主仓」的形态。本 change 只补了降级路径的基线记录，主分支的这条回落
  路径**未改**（改动会改变 P2 的失败语义，需单独立项）。**本次不做**。

## 边界（design 必须逐条裁决）

- **worktree 创建失败会静默退回主仓**（`phase2_execute.sh` 把 `WT_PATH` 设成 `$PROJECT_ROOT` 且**不更新 handoff 的 mode**）
  ⇒ 同步逻辑会遇到 `src == dst`；
- **worktree 目录被删 / `prune` 后仍注册** ⇒ `phase3_archive.sh` 早退（与同步无关，但同属可用性）；
- **同名 Scenario 跨 requirement = 合法** ⇒ 守卫必须**按 requirement 作用域**，全局计数会误报；
- **删除语义**：单向 `cp` 不删多余文件（DELETED / MODIFIED requirement）；
- **并发**：两个 change 同时 worktree 模式 ⇒ `switch_to_default_branch` + 提交归属检查争用主仓 HEAD；
- **`.rddf/state/` 在 worktree 里不存在** ⇒ 备份与基线必须落**主仓**的 canonical state 根；
- **路径含空格** / worktree 落在 `.rddf/wt/`（现有两种做法并存）。
