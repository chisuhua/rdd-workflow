---
优先级: P1
来源: 2026-12-05 rdd-workflow-e2e 测试覆盖审计（跨仓调查）—— worktree 是 P2 的默认模式，但「P2 建树 → worktree 内实施/提交 → P3 合并 → 归档」没有一条连续证据链；现有覆盖全部是分段函数级，唯一号称覆盖 worktree 的 agent 场景 B-E7 是 mock（不真建树），full e2e 则是 2026-09-06 Q4 用户决定下的 lightweight-only
阶段: phase-4
分类: core-test
类型: test
状态: "✅ **已完成并归档**（2026-12-06 归档） · 原记录：已批准（2026-12-05 · metis P0×3 闭合复审通过，planner 批准）"
主题: 多方对称与回归
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

**优先级**: P1 | **来源**: 2026-12-05 跨仓测试覆盖审计 | **阶段**: phase-4 | **分类**: core-test | **类型**: test

## metis 审查结论（2026-12-05 · 真审查 · 模型 `opencode-go/deepseek-v4.1-flash`）

**判定：不通过（P0 ×3）**。已按下表逐条修订；复审只验 P0 闭合与新增 diff，不重审全文。

| # | P0 finding | 处置 |
|---|---|---|
| 1 | 「不改变 Q4」是**自我裁定**：Q4 原文（`full-e2e-design-v2.md:37`）把 worktree 覆盖列为 non-goal，未限定层 | 已改为「决策记录」：引 Q4 原文 + §1.1 的 fake-stage 理由 + 明确本提案在 integration 层、复用真实脚本、不复制 arch/planner fake stages；并请 planner 在批准时留痕 |
| 2 | AC-3/AC-4 的「变红演练…必红」不可判定（不规定红在哪条断言） | 已移出 AC 列表，改为「实施记录要求」（必须贴命令 + 失败断言名），AC 只留可机判项 |
| 3 | `test_independent_build_session.bats` / `E2E_REAL_RUNTIME` **不在本仓**（在 `rdd-workflow-e2e`），却被当作本仓逃生口 | 已改为跨仓 residual risk 表述（该套件默认 skip、不进本仓 CI），Out Scope 写明 |

P1 处置：AC 合并为 6 条（AC-2 与旧 AC-6 合并）；补 seed 字段存活、`archive_commit_sha` 非空、`git worktree list` 清理、`KNOWN_*` 不增长；E-2 补「移除 premerge 会先撞 AC gate ⇒ rc=7」的演练说明；E-2 前置写全（cache 可省、project.yaml 位置、不 commit）。
P2：E-2 保留（用户要求链路完整），但标注「可先落 E-1」。

**复审第 3 轮新发现（已闭合）**：AC-4 曾写「E-2 保留的树不得位于 `"$(pwd -P)"/` 之下」——本提案的 cwd 就是主仓根，保留的树天然在其下 ⇒ AC 不可满足。已改为「必须等于 `$PROJECT_ROOT/.rddf/wt/demo` 且不含第二段 `/.rddf/wt/`」。

## 架构依据

worktree 是 P2/P3 的默认模式：

- `skills/rdd-builder/scripts/phase2_execute.sh:13`：`PROJECT_ROOT` 缺省取 `pwd`；`:61-76` 读不到 mode 时**回落 worktree**；
- `skills/rdd-builder/scripts/phase2_execute.sh:224-240`：建树失败 **fail-closed**（不回落主仓）；
- `skills/rdd-builder/scripts/phase2_execute.sh:407-433`：P2 结束时把真实 `worktree_path` / `branch` / `execution_status=running` / `current_phase=phase-2` 写回 handoff（`branch_base_sha` 只属 lightweight，worktree 模式不写）；
- `skills/rdd-builder/scripts/phase3_archive.sh:22, 88-158`：读同一 handoff，worktree 模式委托 `archive_change`（真 `merge_feature_branch` → `openspec archive` → 清理 → iteration 同步），退出码映射 `0→0 / 3→7 / 其他→3`。

现有覆盖逐段查过，**每段都有测试，但没有一条把它们串起来**：

| 环节 | 现有测试 | 覆盖形态 |
|---|---|---|
| P2 建树 / fail-closed | `test_phase2_worktree_creation_fail_closed.bats:54,68,87` | 真脚本 + 真 worktree，但只断言建树/不回落 |
| P2 carry / 前置 | `test_phase2_carry_artifacts.bats`、`test_phase2_prereq_check.bats` | 单函数语义 |
| P2 写回 handoff | 无独立断言 | — |
| P3 归档位置 / 清理 | `test_phase3_archives_in_main_repo.bats:72-119` | **fixture 手工建树 + 手写 handoff**（`{"mode":"worktree"}`，无 `worktree_path`/`branch`）⇒ 绕过 P2 真实输出 |
| 未合入 trunk 拒绝 | `test_archive_trunk_gate.bats` | 函数级；merge 只是造夹具 |
| agent e2e | `tests/e2e/agent/scenarios/b_e7.json`（`mock_output.files` 为空） | **mock**，不真建树 |
| full e2e | `test_full_workflow_e2e.bats` | lightweight-only（Q4） |
| lightweight 全链路 | `test_lightweight_branch_and_archive.bats:544` | 真脚本 e2e（worktree 对称版缺席） |

**缺口 = P2 的输出事实与 P3 的消费前提之间的衔接**。历史上三次同类事故（`fix-lightweight-branch-and-archive`、`fix-phase2-worktree-fallback-runs-in-main-repo`、`fix-verifier-gate-cache-root`）都落在这一层，且都不是单元测试能发现的。

### 与 Q4 的关系（决策记录，不再自我裁定）

Q4 原文：`docs/superpowers/specs/2026-09-06-rdd-workflow-full-e2e-design-v2.md:37`
「❌ worktree 模式覆盖（lightweight-only per Q4 user decision）」。

该 non-goal 的理由在 v2 §1.1：v1 的全流程 e2e 用**自包含 fake stage** 重实现了 3 个阶段，机械 18/18 绿但**零生产回归价值**。本提案与之不同：

- 位于 `tests/integration/`，**复用真实脚本**（`phase2_execute.sh` / `phase3_archive.sh` / `_lib/archive.sh`）与既有 helper；
- 不复制 arch/planner 的 fake stage，不新增 full-workflow 套件；
- 只是 `test_lightweight_branch_and_archive.bats` 的 worktree 对称回归锁。

⇒ 与 Q4 所反对的「fake-stage full e2e」不是同一件事。**批准时请 planner 显式留痕「这是 integration 层 mode-local 锁，不是 Q4 的 full e2e」**。

## 范围

**In Scope**

1. 在 `tests/integration/test_lightweight_branch_and_archive.bats` 追加两条用例（复用 `setup` / `_phase2` / `_phase3` / `_write_cache`，首次使用 `_handoff_worktree()`，`:86`）：
   - **E-1 主路径**（精确 test 名：`worktree e2e: P2 → worktree commit → P3 merge → archived`）：
     seed `iteration.json`（`status: in_worktree` + 可辨识字段，如 `roadmap_ref`）→ `_handoff_worktree` → `phase2_execute.sh`（真建树）→ 在 worktree 内写 `impl.py` 并 commit → **commit 之后**按新分支 tip 写 verdict cache（**写主仓** `.rddf/state/verifier/`，该目录 gitignored、不会被 carry 进 worktree）→ `phase3_archive.sh`（tracked=true，默认）→ 断言。
   - **E-2 拒绝路径**（精确 test 名：`worktree e2e: unmerged branch + tracked=false → exit 3, no residue`）：
     前置 = `git.openspec_tracked: false` 写进主仓 `.rddf/project.yaml` 并提交；**不需要 cache**（tracked=false 分支的 `archive_premerge_check` 在 AC gate **之前**，`_lib/archive.sh:1290-1297`）；worktree 内 1 个实现 commit、未合入 → `phase3_archive.sh` → 退出码 3。
2. 更新文件头注释一行：文件同时覆盖 lightweight 与 worktree 两种模式的 P2→P3 链路。

**Out Scope**

- 不改产品脚本（本提案只补证据）。
- **不验证 agent 行为**（agent 是否真的 cd 进 worktree 干活）。本仓**没有**真模型通道；`rdd-workflow-e2e/tests/integration/test_independent_build_session.bats` 是**跨仓**参考（默认 `skip`、不进本仓 CI）⇒ 作为 residual risk 记录，不作为本提案的逃生口。
- 不扩展 mock 场景 `b_e7`（mock 只验证文案）。
- 不改 `rdd-workflow-e2e` 仓。
- 不补 tracked × cache × merge 的组合矩阵。
- 不覆盖 cwd=linked worktree 时的根解析（见 `add-worktree-script-smoke-matrix`）。
- 不给文件改名（被多份提案与验收报告按名引用）。

## 关键场景

- **E-1 主路径**
  **GIVEN** 主仓默认分支干净、`openspec/changes/demo/{proposal,tasks}.md`、`.rddf/plans/demo.md` 就绪，handoff 声明 `mode=worktree`，`iteration.json` 已 seed；
  **WHEN** 跑 `phase2_execute.sh demo`；
  **THEN** `.rddf/wt/demo` 存在、HEAD 为 `openspec/demo`，handoff 的 `worktree_path` / `branch` / `execution_status=running` / `current_phase=phase-2` 与实物一致；
  **WHEN** worktree 内写 `impl.py` 并 commit、按分支 tip 写 cache 后跑 `phase3_archive.sh demo`；
  **THEN** 退出码 0、默认分支有 `impl.py`、`openspec/changes/demo` 已入 `archive/`、worktree 目录与 `openspec/demo` 分支消失、`git worktree list --porcelain` 无残留条目、`iteration.json` 为 `archived` 且 `archive_commit_sha` 非空、seed 的可辨识字段仍存活（证明走 update 而非 `force_mark_archived` 自愈）。

- **E-2 拒绝路径**
  **GIVEN** 同上但 `.rddf/project.yaml` 为 `git.openspec_tracked: false`（已提交），worktree 有 1 个实现 commit、未合入默认分支；
  **WHEN** 跑 `phase3_archive.sh demo`；
  **THEN** 退出码 3、worktree 与 `openspec/demo` 分支仍存在、活动 change 目录仍在、主仓默认分支 HEAD sha 前后不变、`openspec/changes/archive/` 无该 change、`iteration.json` 未被改写。

## 技术约束

- 只用真 git + 真脚本 + 现有 `bin/openspec` stub；不依赖网络、模型、安装态。stub **不校验 delta**，不得声称覆盖 `archive_spec_preflight`。
- 断言只认文件系统与 git 事实（路径、`git rev-parse`、`git worktree list --porcelain`、`git status --porcelain`、JSON 字段、退出码）；不断言 stdout 措辞。
- **存储值与断言值必须同源**：setup 里 `PROJECT_ROOT="$(cd "$TEST_TMP" && pwd -P)"`（P2 写入的 `worktree_path` 是未归一的 `$PROJECT_ROOT`；只在断言侧 `pwd -P` 会在 macOS 上必然不等）。其余路径比较再统一 `pwd -P`。
- **cache 必须写主仓**：`.rddf/state/` 是 gitignored（`.gitignore:9-10`），不会进 worktree；写进 worktree 会「用例绿、真实 gate 红」（`fix-verifier-gate-cache-root` 的教训）。
- `archive_commit_sha` 只断言**非空**，不断言等于最终 HEAD（`commit_archive_moves` 之后才取 HEAD，任何后续补提交都会改变它）。
- 测试隔离：`mktemp -d` + `teardown`；若失败复现产生嵌套 worktree，必须 `rm -rf` + `git worktree prune`，否则污染后续「无残留」断言。
- `phase3` 调用沿用 `_phase3` helper（`SKIP_VERIFIER_CONTRACT=yes` + 真 cache）。

## 验收标准

- [ ] **AC-1（主路径）** `bats tests/integration/test_lightweight_branch_and_archive.bats` 中 `worktree e2e: P2 → worktree commit → P3 merge → archived` 通过；断言：默认分支有 `impl.py`、`.rddf/wt/demo` 不存在、`refs/heads/openspec/demo` 不存在、`git worktree list --porcelain` 无 demo 条目、`iteration.json` 的 `status == "archived"`、`archive_commit_sha` 非空、seed 的可辨识字段仍存在。
- [ ] **AC-2（P2 输出契约）** 同一用例断言 P2 写回 handoff 的 `worktree_path == "$PROJECT_ROOT/.rddf/wt/demo"`（`PROJECT_ROOT` 已在 setup 归一到 `pwd -P`）、`branch == "openspec/demo"`、`execution_status == "running"`、`current_phase == "phase-2"`；**不得**断言 `branch_base_sha` 存在（worktree 模式不写该字段）。
- [ ] **AC-3（拒绝路径）** `worktree e2e: unmerged branch + tracked=false → exit 3, no residue` 通过；断言退出码 3 + 分支/worktree 保留 + 无归档 + 默认分支 HEAD 不变 + `iteration.json` 未改写。
- [ ] **AC-4（登记清理）** E-1 结束后 `git worktree list --porcelain` 条目数回到测试开始时基线；E-2 结束后 = 基线 + 1，且该条目路径**必须等于** `$PROJECT_ROOT/.rddf/wt/demo`、且**不得包含第二段 `/.rddf/wt/`**（防嵌套，而非防位于主仓之下）；两组用例 teardown（`git worktree prune`）后回基线。
- [ ] **AC-5（不新增豁免）** 新用例**不得**登记进 `tests/KNOWN_FAILURES.txt` / `tests/KNOWN_UNEVALUATED.txt`；`tests/scripts/check_test_isolation.sh` 通过；`bats tests/integration/test_lightweight_branch_and_archive.bats` 全绿。
- [ ] **AC-6（边界留痕）** 测试注释与提案正文都写明：本用例**不验证 agent 行为**（跨仓、默认 skip），且**不覆盖** cwd=worktree 的根解析（另案（已登记：add-worktree-script-smoke-matrix））。

## 实施记录要求（非 AC，不计入验收）

变红演练必须**贴命令 + 失败断言名**，不得只写「必红」：

1. 去掉 `_lib/archive.sh::merge_feature_branch` 的调用 ⇒ E-1 必须红在「默认分支存在 `impl.py`」（而不是退出码）。
2. 移除 tracked=false 分支的 `archive_premerge_check` ⇒ E-2 会**先撞 AC gate**（rc=7）⇒ 演练证明的是「路径判别力」，记录时须写明这一点，避免误判为演练失败。
3. 把 cache 写进 worktree（而非主仓）⇒ E-1 必须红在 AC gate 拒绝。

> 本稿经 metis 真审查（模型 `opencode-go/deepseek-v4.1-flash`）判为不通过（P0 ×3），已按上表修订；复审只验 P0 闭合。
