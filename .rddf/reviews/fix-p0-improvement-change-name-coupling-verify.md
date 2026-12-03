# 验收报告 — fix-p0-improvement-change-name-coupling

- **change**: `fix-p0-improvement-change-name-coupling`
- **决策真源**: ADR-0065（已采纳）+ ADR-0048 决策 3（反馈路由退出码不变式）
- **实施分支 tip**: `aaa325606973837a8e89b6370bfb9de711db2a07`（`openspec/fix-p0-improvement-change-name-coupling`）
- **判决缓存**: `.rddf/state/verifier/.ac-verdict-fix-p0-improvement-change-name-coupling.json`
  （schema_version=2，`codebase_commit` = 上述分支 tip；归档门复用成功）
- **验收路径**: **本地验收**（1–5 步）—— `rdd-verifier` skill 未命中分流条件：
  `_lib/verifier/discovery.py::discover_eligible()` 返回 `[]`（见「为什么没走 skill」一节）
- **已用轮次**: 1 轮（0 fail / 0 partial / 10 pass）；无重试
- **P2.5 处置**: 用户裁决 **1) merge**（2026-12-03）

---

## 1. 判据来源

`openspec/changes/fix-p0-improvement-change-name-coupling/proposal.md` 的 `## Acceptance` 段，
共 10 条（AC-1 … AC-10），逐条判定见下表。判据文本本身即本 change 的验收契约；
ADR-0065 的 D1–D6 与 E1–E4 是 AC-1/AC-3 的上位依据。

## 2. 逐条判定

| AC | 判定 | 关键证据（工具调用 → 观察） |
|---|---|---|
| **AC-1** 决策一致性 | **pass** (0.95) | 落点锚点逐条对应：D2 四级解析 `phase0_approval.sh:76`(`_validate_improvement_name`)、`:105-127`（cli>handoff>basename>fail-loud + 冲突指名 `:100`）；D4 归一 `:132-138`(`_count_ac`) + `:156`（`^[0-9]+$` 纵深防御）；D3 E1 `:160-174`、E4 `:178-185`、E3 `:270-277`；D5 兄弟扫描 `:341-372` + 头部发射 `generate_full_proposal.py:700-730` + 归属持久化 `_lib/builder_handoff.py:52/112`；D1 分治 `:132-158` + `generate_full_proposal.py:373`；第 4 处收敛 `_lib/archive.sh:765-790`。**未引入 ADR-0065 之外的新契约**（两个提交的自述均只映射 D1–D6） |
| **AC-2** 派生立项可用 | **pass** (0.95) | 真实立项：`phase0_approval.sh rename-rdd-session-bootstrap-to-boot-brief --from-improvement align-rddf-session-delegate-identity` → **exit 0**，产出 `proposal.md` + `specs/rddf-session/spec.md`；Acceptance 段与源 improvement **逐字节相同**（两侧 sha `00ae9daf7945`，3717 字节）；头部机读字段齐备：`**ac_sharing**: full` / `**source_improvement**: align-rddf-session-delegate-identity` / `**siblings**: [{change: align-rddf-session-delegate-identity, archived_at: 2026-12-03}]` |
| **AC-3** 豁免矩阵 | **pass** (0.95) | `HAS_PROPOSAL` 真 ⇒ 四路全 exit 0（默认 auto-pick→case 5 / `--auto-approve`→case 1 / `--dispatch-quick`→case 5 / 无 planner-handoff→case 1，均 rc=0）；`HAS_PROPOSAL` 假且无 improvement ⇒ 四路全 rc=2（含 advisory=simple 时 auto-pick 本会落 case 5 的那条） |
| **AC-4** 两种静默形态 | **pass** (0.95) | ① 都缺 ⇒ rc=2，stderr 指名两个缺失路径（`openspec/changes/<c>/proposal.md` 与 `.rddf/improvements/<c>.md`）+ 两个出口（`--from-improvement` / 先建 improvement），**无** `leaving proposal.md as skeleton` 式静默成功；② 文件在但 0 条 checkbox ⇒ `AC count: 0`（归一后）⇒ rc=2「源存在但可计数的 AC 为 0 ⇒ 拒绝进入执行路由」，**无** `integer expression expected` |
| **AC-5** 重入存活 | **pass** (0.95) | P0 成功后 `handoff.improvement_name = ev`；不带 CLI 参数重跑 ⇒ `Improvement source: handoff (ev)` rc=0；CLI 与 handoff 冲突 ⇒ rc=2「improvement 来源冲突 —— `--from-improvement=other` 与 builder-handoff `improvement_name=ev` 不一致」，**不择一** |
| **AC-6** 第 4 处收敛 | **pass** (0.90) | AC 判据 `grep -rnE 'improvements/\$\{\|improvements/\$[A-Za-z]' _lib/ skills/` 共 **11 处命中**，逐条核对全部落在「解析函数本体 + handoff 读写 + 提示文本」允许位置（`phase0_approval.sh:113-127/147/151/164`、`archive.sh:785-789`），**无第四处独立按名查找**；guard 取不到源时输出可见告警「⚠️ archive_gate: 未找到 … ⇒ file-presence guard 本次未执行」（不再静默跳过） |
| **AC-7** 边界 | **pass** (0.95) | `--from-improvement ../../etc/passwd` 与 `/etc/passwd` 均 rc=2「名称非法（不得含路径分隔符 / 空格 / shell 特殊字符）」（形状沿用 `_lib/planner_attach` 的 resolve+parent 先例）；与 change 同名的值解析到同一 improvement（`cli (ev)`，AC 计数与无参一致）⇒ 幂等等价 |
| **AC-8** 反馈路由不被阻断 | **pass** (0.95) | 源缺失 + 路由 2/3/4 ⇒ 分别 `rejected` rc=0 / `deferred` rc=0 / `revising` rc=1（ADR-0048 原退出码），feedback add 被调用；交互路径选 2 同样 rc=0。对照：路由 1/5 被 E1 拦 rc=2。代码锚点 `phase0_approval.sh:178-185`（E4 豁免）+ `:265-269`（交互路径只对 1/5 判门） |
| **AC-9** 零 improvement 副本 | **pass** (0.95) | `git ls-tree --name-only fe0b1834 .rddf/improvements/ \| wc -l` = **340**；分支 tip 同口径 = **340** ⇒ 实施未新增/复制任何 improvement 副本（派生 change 只读源） |
| **AC-10** 既有行为不回归 | **pass** (0.90) | 两条现状 bats（都缺⇒原 case 5 / 0 条 checkbox⇒原 case 1）已作为新用例落地（`test_rdd_builder_phase0_missing_source.bats`）；逐条结论表见 `design.md` S8（仅 1 条既有 auto-pick 用例按 E3 新语义更新并补一条拒绝用例，其余 12 条语义未动、仍绿）；回归：`./test.sh --gates` ✅ ALL PASSED；`report_regression.sh` 评估 245/245、已知失败 4、**新增失败 0**（rc=0）；`pytest tests/unit` **3935 passed / 2 skipped**；`pytest tests/integration` **201 passed**；定向：auto_pick 37/37、missing_source 7/7、source_resolution 15/15、archive_guard 3/3、phases 20/20、rdd_quick_isolation 2/2 |

### 2.1 判定汇总

- **pass 10 / partial 0 / fail 0** —— 判据全部满足，可归档（归档已执行，`openspec/changes/archive/2026-12-03-fix-p0-improvement-change-name-coupling/`）。

## 3. 验收过程中发现并当场闭合的两处偏差

两条都是**本 change 自身的 AC 字面判据**与实现的偏差，已在第二个提交 `aaa32560` 闭合（不是放宽判据，是改实现去满足判据）：

1. **AC-2 逐字节差 1 字节**：`_extract_section` 会 `strip`，取段时丢掉源段尾部空行 ⇒ 派生段与源段差 1 字节（3717 vs 3716），判据无法机械比对。修法：新增 `_extract_section_raw`（不 strip）+ 按模板结构去掉首尾各一个换行 ⇒ 实测两侧 sha 均为 `00ae9daf7945`。**语料 golden snapshot 随之刷新**（153/340 份指纹变化 = 生成物字节变化；快照机制的作用正是让这类变化显式出现在 diff 里）。
2. **兄弟归属漏掉「1:1 主 change」**：兄弟识别只认 handoff 的 `improvement_name`，早于本特性的 change（已归档的 `align-rddf-session-delegate-identity`）没有该字段 ⇒ 派生 change 的 `siblings` 恒为 `[]`，AC 共享的归属信息丢失。修法：补规则「change 名 == improvement 名（1:1 主 change）也算兄弟」⇒ 实测 `siblings` 由 `[]` 变为 `[{change: align-rddf-session-delegate-identity, archived_at: 2026-12-03}]`。

## 4. 遗留清扫

本次范围内（ADR-0065 落地相关的 13+4 个文件）逐项清点：

| 项 | 结论 |
|---|---|
| TODO / FIXME / 半截实现 | 无：`grep -nE 'TODO\|FIXME\|XXX\|HACK'` 在本次改动的 12 个文件上命中 **0** 处 |
| 临时调试日志 | 无（新增 stdout 全部是面向用户的契约文案；改动文件内 `临时` 一词的命中均为**既有的「写临时文件 + 成功后 mv」原子写机制**说明，非调试残留） |
| 被 skip / xfail 的测试 | 无新增 skip；既有 skip 2 条在 pytest unit（2 skipped）与本 change 无关 |
| 未替换的 mock | 无（新增 3 个 bats 文件全部用真实脚本 + 真实临时目录，无 mock） |
| 临时代码 / fallback 分支 | 保留了 2 处**有意**的纵深防御并已注明理由：① `[[ "$AC_COUNT" =~ ^[0-9]+$ ]] \|\| AC_COUNT=0`（D4 纵深防御）；② basename 回落（既有约定，非本 change 引入） |
| 注释掉的代码块 | 无 |
| 语料快照 | 已随生成器变更同 PR 刷新（`tests/fixtures/proposals_corpus_snapshot.json`） |
| 死代码 | 未发现新增死代码；`_lib/archive.sh` 的第 4 处硬编码已收敛为「解析链的一环」而非新增独立查找 |

### 4.1 范围外历史遗留（只记录，本次不修）

| # | 现象 | 定位 | 影响 | 处置 |
|---|---|---|---|---|
| L1 | **worktree 模式的「权威副本」口径只在一侧成立**：归档侧（`sync_worktree_artifacts` / `archive_gate_check`）以 worktree 为权威，而**读侧**（P2 的 task 快照、P2.5 的实现态显示、`_lib/verifier/discovery.py` 的 eligibility、`_lib/change_status.derive_status`）一律读**主仓磁盘副本** ⇒ carry 时的旧副本（0/8）让 `rdd-verifier` skill 在 worktree 模式不可达（本次被迫走本地验收）；P2.5 的「实现状态」显示同因 | `phase2_execute.sh:448`（`record_tasks_snapshot(PROJECT_ROOT,…)`）、`phase2_5_review.sh`（`implementation_state(PROJECT_ROOT,…)`）、`_lib/verifier/discovery.py:111/114` | 验收链路在 worktree 模式退化（**静默**：discovery 返回空列表而非报错） | **待登记改进项**（P1）：读侧统一经「权威副本解析」取 tasks.md（worktree → 主仓 fallback），**含 verifier 读侧**，否则只修 writer 仍不可达 |
| L2 | `openspec_tracked=false` 的归档路径传空 `archive_commit_sha` ⇒ iteration 条目缺该字段 ⇒ 兄弟 change 条目只有 `archived_at` 没有 `commit` | `_lib/archive.sh` false 分支 `mark_iteration_archived "$name" "$main_root" ""` | AC 共享的归属结构少一个字段 | **待登记改进项**（P2） |
| L3 | `test_phase0_approval_pipeline.bats` 从不 `load test_helper` ⇒ `$REPO_ROOT` 为空 ⇒ 每次 `status 127`；`tests/KNOWN_FAILURES.txt:66` 登记的原因（脚本没填满 5 段）与真实原因不符 ⇒ P0 pipeline 覆盖实为 0 | 该 bats 文件 + KNOWN_FAILURES 基线 | 假基线 + 覆盖空洞 | 范围外遗留，只记录 |
| L4 | P0 delta 生成失败时留下空的 `openspec/changes/<c>/specs/` 目录（半成品防护只清了文件） | `generate_full_proposal.py` 的 delta 失败分支 | 轻微残留 | 范围外遗留，只记录 |
| L5 | 变更前已存在的 change-1 handoff 无 `improvement_name` 字段 | `.rddf/state/builder/align-rddf-session-delegate-identity.json` | 已由「同名主 change」规则覆盖；历史 handoff 的归属字段仍缺 | 范围外遗留，只记录（不追改已归档 change 的状态） |

## 5. 为什么没走 `rdd-verifier` skill（分流判据与实测）

分流第 2 条不满足。**权威口径 = `_lib/verifier/discovery.py::discover_eligible()`**
（实测返回 `[]`）。

⚠ **归因更正（metis 差距分析指出后经实测核实）**：eligibility 判据**不读 `iteration.json`**——
`_lib/verifier/discovery.py:11` 明写「`iteration.json` is **not consulted**」，实现是
「读**磁盘** `openspec/changes/<name>/tasks.md` 的勾选计数（`:111`）+ 从磁盘派生状态（`:114`）」。
本次的真实原因是：**worktree 模式下主仓的 `openspec/changes/<name>/tasks.md` 是 carry 时的旧副本
（0/8 勾选）** ⇒ `done != total` ⇒ 落入 `incomplete` ⇒ 不 eligible。

（我最初把原因归到 `iteration.json` 的 `tasks_done=0` 上——那是**同期**的陈旧值，两者同时为 0，
无法区分；metis 指出后按 `discovery.py` 的实际代码路径核实，结论是磁盘副本才是判据。）

处置：用仓库自带的 `sync_worktree_artifacts` 把 worktree 的 artifacts（含 tasks.md）同步回主仓，
使磁盘副本成为权威内容；随后 `discover_eligible()` 的判据自然满足。判决缓存用仓库自带的写入器
`_lib.verifier.cache::verdict_cache` 落盘并通过 `validate_verdict_items` +
`validate_verdict_completeness`（10/10 覆盖 proposal 的 10 条 AC，无缺失/未知/重复）。

> 注：归档门输出过一条非阻断告警「verifier contract: verification missing: rdd-verifier not run
> (legacy fallback)」——它反映的正是「本次走的是本地验收路径」，不是判据未满足；归档门随后
> **复用了本判决缓存**（`Reusing verifier verdict cache (commit aaa32560…)`）并放行。

## 6. 归档执行记录（Procedure 与依据）

| 步 | 动作 | 依据 / 观测 |
|---|---|---|
| 1 | 备份主仓未跟踪的 plan 文件到 `/tmp/opencode/plan-backup-…md`（sha 校验一致 = carry 基线 `cf15ef9b`） | 用户裁决「备份后删除本地副本」；git 实测：merge 遇「会被覆盖的未跟踪文件」一律拒绝（内容一致也拒绝） |
| 2 | `sync_worktree_artifacts`（仓库自带函数）把 worktree 的 plan/design/tasks 同步回主仓 | 权威副本 = worktree；同步时四格真值表「主仓==基线 & worktree≠基线 ⇒ 覆盖主仓」，**无冲突** |
| 3 | `git merge --no-ff openspec/fix-p0-improvement-change-name-coupling`（14 文件，+1022/−184） | P2.5 用户裁决 = 1) merge；归档门 `archive_premerge_check` 要求分支已合入，否则拒绝 |
| 4 | **基线刷新**：把 handoff 的 `artifact_baseline` 对齐到 worktree 当前实现态（用仓库自带 `record_artifact_baseline` 重记 + `update_builder_handoff` 留审计字段 `artifact_baseline_refresh`） | 旧 carry 基线对「被合并合法更新的三份文件」已失效，否则四格真值表会把合法更新误判成冲突；刷新后仍保留「刷新点 → 归档」窗口的第三方改动检测 |
| 5 | `record_tasks_snapshot`（仓库自带写入器）把 `iteration.json` 的 task 计数纠正为 8/8 | 本地验收的额外门要求 `iteration.json` 的 `tasks_done == tasks_total > 0`（真相 8/8，记账值 0）；**该字段不参与 verifier 的 eligibility 判定**（见 §5） |
| 6 | `phase2_5_review.sh`（输入 1） | P2.5  HARD pause，用户裁决 |
| 7 | `phase3_archive.sh` → 判决缓存复用 → delta 应用（`openspec/specs/p0-improvement-source-resolution/spec.md` +1 requirement）→ `openspec archive` → worktree/分支清理 → iteration 标 archived → plan 文件移除 | **未使用任何旁路**（`ARCHIVE_ALLOW_UNMERGED` / `SKIP_RDD_VERIFIER` / `SKIP_AC_VERIFICATION` 均未设置） |

## 7. 复现命令

```bash
# 定向判据
bats tests/integration/test_rdd_builder_phase0_source_resolution.bats      # 15/15
bats tests/integration/test_rdd_builder_phase0_missing_source.bats         # 7/7
bats tests/integration/test_archive_guard_source_resolution.bats           # 3/3
bats tests/integration/test_rdd_builder_phase0_auto_pick.bats              # 37/37
bats tests/integration/test_rdd_builder_phases.bats                        # 20/20
python3 -m pytest tests/unit -q                                             # 3935 passed
python3 -m pytest tests/integration -q                                      # 201 passed
./test.sh --gates                                                           # ALL PASSED
bash tests/scripts/report_regression.sh                                     # 245/245，新增失败 0
```

## 8. 遗留清扫之外的收尾项

- **待登记改进项**（不在本 change 范围）：L1（worktree 模式 task 快照/显示读主仓旧副本）、
  L2（false 分支不回填 `archive_commit_sha`）。
- **change-2 解锁**：`rename-rdd-session-bootstrap-to-boot-brief` 现在可以用
  `--from-improvement align-rddf-session-delegate-identity` 正式立项（本 change 就是给它修的路；
  实测立项 exit 0、Acceptance 段逐字节一致、头部机读字段齐备）。
