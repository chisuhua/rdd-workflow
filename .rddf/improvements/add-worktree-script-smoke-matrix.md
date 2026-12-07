---
优先级: P1
来源: 2026-12-05 用户要求（「在 worktree 下运行 rdd-workflow 的所有脚本都不会有意外错误」）+ 当日实测 —— linked worktree 作为 cwd 时，入口脚本对 PROJECT_ROOT 的解析存在三种口径，P2/P3 会拼出翻倍路径并嵌套建树
阶段: phase-4
分类: core-test
类型: fix
状态: "✅ **已完成并归档**（2026-12-05 归档） · 原记录：已批准（2026-12-05 · metis P0×5 闭合复审通过，planner 批准）"
主题: 多方对称与回归
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

**优先级**: P1 | **来源**: 2026-12-05 用户要求 + 实测 | **阶段**: phase-4 | **分类**: core-test | **类型**: fix

## metis 审查结论（2026-12-05 · 真审查 · 模型 `opencode-go/deepseek-v4.1-flash`）

**判定：不通过（P0 ×5）**。已按下表逐条修订；复审只验 P0 闭合与新增 diff。

| # | P0 finding | 处置 |
|---|---|---|
| 1 | S-2/AC-3 与方案 (a) 矛盾：若 canonical 归一，`phase2_execute.sh <other>` 会**合法地**在主仓新增树，「`git worktree list` 无新增」必红 | 改为「`git worktree list --porcelain` 中**不得出现以 `"$(pwd -P)"/` 为前缀的 worktree 路径**」（与 (a)/(b) 无关）；若走 (a)，另断言新增树路径必须是 `$MAIN/.rddf/wt/<other>` |
| 2 | 「6 入口」的选取规则缺失；同根因还有 6 个入口未列，其中 P0/P1 是**写** `.rddf/state/` 的 | 已写出规则，并把 6 个未覆盖入口列为**具名 gap**（不再写「全量不做也不承诺」） |
| 3 | 「从源码 `exit N` 抽取白名单 + 一致性元测试」**字面不可满足**（`scan_queue.sh` 0 个 `exit`、`doctor.sh` 是 `exec python3`、`run_verification.sh` 是 `exit "$STAGE_EXIT"`），且 `set -e` 会透传任意子命令退出码 | 删除白名单元测试，改为**每场景期望结果表**（exit + 关键 post-state） |
| 4 | 判据 ③(i)「路径在磁盘上不存在」会误判预期失败（`phase2_execute.sh nonexistent` 的 "plan file missing"、doctor 的缺失诊断）；④ 对 gitignored 路径失明 | 删 ③(i)；④ 降级为辅助；判据收敛为 3 条（见下） |
| 5 | 运行前置未写死：`tests/test_helper.bash:16` 会默认 `export PROJECT_ROOT=$REPO_ROOT` ⇒ 脚本对着真实仓跑、用例对着 fixture 断言（假绿 + 污染） | 技术约束写死 `env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT` + cwd=真实 linked worktree + `timeout` + `</dev/null` + isolation snapshot |

P1 处置：修正 `phase2_5_review.sh` 的实测证据（rc=1 是 TTY/EOF，不是根解析；真缺陷是写进 worktree 的 state）；`(a)/(b)` 改为 **per-root 规则**；doctor 语义现在就裁决；补 CI 归属、`KNOWN_*` 不增长、submodule 不回归、`cd $MAIN` 断言顺序、术语拆分。

## 架构依据

linked worktree 的 canonical root 契约是「**主仓根**」（ADR-0033；`_lib/worktree.sh:72-90` 的 `main_repo_root`，含 submodule 特判）。但入口脚本在 cwd=worktree 时并不统一（行号已核对）：

| 入口脚本 | PROJECT_ROOT 解析 | cwd=worktree 时的行为 |
|---|---|---|
| `phase2_execute.sh:13` | `${PROJECT_ROOT:-$(pwd)}` | **嵌套建树**：在 `<wt>/.rddf/wt/<name>` 再建一个 worktree（实测 demo2：rc=3 后仍残留 `.rddf/wt/demo2`） |
| `phase3_archive.sh:22` | `${PROJECT_ROOT:-$(pwd)}` | **路径翻倍**：报 `worktree not found at <wt>/.rddf/wt/demo`，rc=3 |
| `phase2_5_review.sh:7` | `${PROJECT_ROOT:-$(pwd)}` | `:63-75` 的 `update_builder_handoff("$PROJECT_ROOT", …)` 会写进 **worktree 的 `.rddf/state`**（gitignored）⇒ `review_status` 静默丢失 |
| `scan_queue.sh:13` | `git rev-parse --show-toplevel` | 实测 rc=0（worktree 里恰好能扫到本地 change） |
| `run_verification.sh:49-80` | `RDDF_PROJECT_ROOT` → canonical → pwd | **唯一正确**，可作回归锁 |
| `doctor.sh:12` | `git rev-parse --show-toplevel` | 读 worktree 的 state 副本 ⇒ 可能把缺失报成 CRITICAL（见 AC-7） |

同根因但本提案**不覆盖**的入口（具名 gap，见文末）：`phase0_approval.sh:14`、`phase1_plan.sh:7`、`phase1_5_deps.sh:7`、`planner_stage_entry.sh:6`、`planner_stage_exit.sh:6`、`rddf_session_hooks.sh:56,90`。

**实测证据（2026-12-05）**：

```
cwd=<main>/.rddf/wt/demo  toplevel=<main>/.rddf/wt/demo  common=<main>/.git
phase3_archive.sh demo   → rc=3  worktree not found at <main>/.rddf/wt/demo/.rddf/wt/demo
phase2_execute.sh demo2  → rc=3  plan file missing at <main>/.rddf/wt/demo/.rddf/wt/demo2/...
                                 且嵌套 worktree 残留：.rddf/wt/demo2 (nested=yes)
```

> `phase2_5_review.sh` 此前实测的 `rc=1` **不是**根解析问题：该脚本在 `:53` 用 `read -r -p`，无 TTY 时 EOF + `set -e` ⇒ 直接 rc=1。加入 `--auto-approve` 重测后，真正的缺陷是上表的「state 写进 worktree」。

### per-root 规则（替代 (a)/(b) 二选一）

- **state / registry → 主仓**（`main_repo_root`）：`.rddf/state/**`、handoff、sessions、role、verdict cache；
- **artifacts → 权威副本（worktree）**：`openspec/changes/<name>/tasks.md`、proposal、delta。
- 依据：`test_worktree_task_authority.bats:38-70` 已钉住 artifacts 读侧；`phase3_archive.sh:64-87` 已显式区分 **gate root** 与 **state root**。
- 该不变量由 planner 写进提案，architect 仅 ratify（可作为 ADR-0033 的补充），不再留给 design 阶段开放二选一。

## per-root 裁决与实施落地（2026-12-05 · 归档实施）

> 本段原为「待 architect 裁决（阻塞项）」，已由 2026-12-05 的归档实施落地，记录如下以便追溯。

- **裁决**：按用途分治（per-root），**不引入第四种解析器** ——
  **artifacts → 权威副本（worktree）**；**state / registry → canonical 主仓根**（`_lib/worktree.sh::main_repo_root()`，含 submodule 特判），并保留 `PROJECT_ROOT` 显式覆盖点；
- **落点**：`openspec/changes/archive/2026-12-05-add-worktree-script-smoke-matrix/`（design.md 的 per-root 段）；实现提交 `d4e89fbf fix(worktree): 入口脚本根解析统一到 canonical 主仓根`，测试提交 `64a5f50a`；
- **已修入口**：`phase2_execute.sh` / `phase2_5_review.sh` / `phase3_archive.sh` / `scan_queue.sh` / `doctor.sh` / `run_verification.sh`；
- **未覆盖**：下方「具名 gap」的 6 个入口不在本次实施范围 → 已另案 `fix-worktree-state-write-target`。
- **2026-12-07 复核（不追溯改写上表，只补记）**：把那 6 个候选入口逐个核实后，**实际真 gap 为 4 个** —— `phase0_approval.sh`（写 builder handoff / rdd-quick-context）、`planner_stage_entry.sh` 与 `planner_stage_exit.sh`（读写 `.planner-state.json`、写 `.planner-handoff.json`）、`phase1_plan.sh`（写 `.rddf/plans/`，形态是「tracked 路径的产物漂移」而非 state 丢失）；**排除** `phase1_5_deps.sh`（写的是 artifacts `roadmap-meta.yaml`，按 per-root 规则应落 worktree）与 `rddf_session_hooks.sh`（`:55` 的 `_rddf_resolve_state_root()` 已把 state 落点与 work_root 分开，`:53` 注释明示）。收敛后的清单见 `fix-worktree-state-write-target`。
- **2026-12-07 更正（`fix-worktree-state-write-target` · metis 第 2 轮 · 不追溯改写上文，只补记）**：上一条复核有两处结论被代码复核推翻 —— ① `phase1_5_deps.sh` **不是** artifacts 写点：`:78` 是对 `roadmap-meta.yaml` 的**读**，`:139 update_builder_handoff(PROJECT_ROOT, …)` 才是写点（写 `execution_mode_decision`/`deps_status`）⇒ 它是真 gap、应纳入；② `.rddf/plans/` 不是「不可复现的产物漂移」而是**真存在且响亮**的失败：`phase2_execute.sh:397-402` 在 `EXEC_DIR` 查 plan（缺 ⇒ exit 3），而 carry 源在 `PROJECT_ROOT`（`:174-177`，源缺 `continue`）⇒ 只有当 plan 落在**另一个** worktree（或该树已删）时才缺。权威清单以 `fix-worktree-state-write-target` 为准（该稿含 5 个入口的逐写点表与证据行号）。

## 范围

**In Scope**

1. **判据收敛为 3 条**（替代原「4 类信号」）：
   - ① `exit` ∈ 该场景的**期望结果表**（手工登记：成功码 / 预期拒绝码；不要求与源码 `exit N` 机械一致）；
   - ② stderr 不含翻倍路径正则 `/.rddf/wt/[^/]+/.rddf/wt/`；
   - ③ post-state 只含**声明过的差异**（主仓 state 更新、worktree `.rddf/state` 无新文件、主仓 `git status --porcelain` 无未声明差异）。
   - ④（辅助，非主判据）stderr 不含 `Traceback` / `unbound variable` / `command not found`。**删除**「路径在磁盘上不存在」这条（会误判诊断类脚本）。
2. **修复 worktree 路径上核心入口的根解析**（6 个），按 per-root 规则。
   **选取规则**：覆盖集 = **agent 在 worktree 内会触达的入口**，即 P2 建树之后运行的入口（P2 / P2.5 / P3 / verifier 读侧 / doctor）。P0/P1 在树存在之前运行 ⇒ 归具名 gap；`phase2_5_review.sh` 虽也写 `.rddf/`，但它运行在树已存在之后，故在覆盖集内。
   - `phase2_execute.sh` / `phase2_5_review.sh` / `phase3_archive.sh`：state 落主仓，artifacts 读权威副本；
   - `scan_queue.sh`：读侧按权威副本（现有 `--show-toplevel` 在 worktree 内恰好可用，但需显式化）；
   - `run_verification.sh`：已正确，纳入回归锁；
   - `doctor.sh`：按 AC-7 裁决（state root = 主仓；若要诊断单个 worktree，加显式 `--root`，不做推断）。
3. **场景矩阵（收窄版）**：6 个入口 × **cwd=linked worktree**；主仓 cwd 只做「不回归」断言（既有测试已覆盖，但注意它们多数 pin `PROJECT_ROOT`，不能替代 cwd 解析）。
4. **反向验证（变红演练）**：恢复 `PROJECT_ROOT="$(pwd)"` ⇒ 对应场景必红，红在指定断言。

**Out Scope**

- 不做具名 gap 里的 6 个入口（见文末）；要做须另案（backlog：P0/P1 入口的 worktree 根解析修复）。
- 不改各脚本已文档化的退出码语义（`rdd-builder/SKILL.md:506` 的 0–7 等）。
- 不覆盖「并发执行两个 phase2」；但**多 worktree 并存**（主 + 当前 + 目标树）属于本提案场景，必须覆盖。
- 不改 `rdd-workflow-e2e` 仓。
- 不覆盖 P2→P3 正常链路（那是 `add-worktree-mode-chain-e2e`）。

## 关键场景

- **S-1（P3）** **GIVEN** cwd 在主 worktree 内；**WHEN** 对该 change 跑 `phase3_archive.sh`；**THEN** 要么按 per-root 规则正常归档，要么 fail-closed 且 stderr 明确「从主仓运行」；**不得**出现 `<wt>/.rddf/wt/<name>` 翻倍路径。
- **S-2（P2 嵌套）** **GIVEN** cwd 在主 worktree 内；**WHEN** 跑 `phase2_execute.sh <other-change>`；**THEN** `git worktree list --porcelain` 中**不得出现以 `"$(pwd -P)"/` 为前缀的 worktree 路径**；若走 (a) 归一，新增树必须是 `$MAIN/.rddf/wt/<other>`。
- **S-3（P2.5 写侧）** **GIVEN** 同上；**WHEN** 跑 `phase2_5_review.sh --auto-approve`；**THEN** **主仓** handoff 的 `review_status` 被更新、worktree 的 `.rddf/state/` 无新文件。
- **S-4（读侧）** **GIVEN** 同上；**WHEN** 跑 `scan_queue.sh`；**THEN** 输出**必须含**该 change（rc=0 + 空结果 = 假绿）；`doctor.sh` 无 traceback、退出码在文档化集合内。
- **S-5（写错位置）** 全部场景结束后，主仓 `git status --porcelain` 无非预期差异；真实仓的 `git worktree list` 与 `.rddf/` 无新增（isolation snapshot 对比）。

## 技术约束

- **运行前置（硬要求）**：`env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT`（`PROJECT_ROOT=""` 不行，`:-` 会视为未设置）；cwd = 真实 linked worktree；`timeout N`；`</dev/null`；交互脚本加 `--auto-approve`；用 `tests/e2e/_lib/isolation.bash` 做 snapshot/verify。
- **CI 归属**：场景用例放 `tests/e2e/script/`（`./test.sh --e2e-smoke` **无条件**跑，`.github/workflows/test.yml:199-202`）；**语义断言**（state 落主仓、`review_status` 不丢）放 `tests/integration/` 2 条。新用例不得进 `tests/KNOWN_FAILURES.txt` / `KNOWN_UNEVALUATED.txt`。
- 判据只用退出码、stderr 正则、`git worktree list --porcelain`、`git status --porcelain`、JSON 字段；不依赖网络/模型/安装态。
- `git worktree list` 在 `prune` 前仍显示 stale entry ⇒ 断言前先 `git worktree prune`，否则上一轮污染会让「无新增」假红。
- 修复必须保持主仓 cwd 的现有行为不变；若走 canonical 归一，复用 `_lib/worktree.sh::main_repo_root`（含 submodule 特判），**不得**新造第四种解析。
- **归档会删调用者 cwd**：从 change 自己的 worktree 里成功归档 ⇒ `cleanup_worktree_and_branch` 删掉当前目录（`_lib/archive.sh:1367-1371`）⇒ 断言前先 `cd "$MAIN"`。
- 术语：**并发执行**（两个 phase2 同时跑）与**多 worktree 并存**（主 + 当前 + 目标树）是两件事；本提案只覆盖后者。

## 验收标准

- [ ] **AC-1（场景表）** 6 个入口在 cwd=linked worktree 下各跑一次，`exit` 全部落在场景期望表内（表内每行写明「成功码 / 预期拒绝码」；不要求与源码 `exit N` 机械一致）。
- [ ] **AC-2（翻倍路径）** 所有场景 stderr 不含正则 `/.rddf/wt/[^/]+/.rddf/wt/`；S-2 另断言 `git worktree list --porcelain` 的树路径不得以 `"$(pwd -P)"/` 为前缀（带尾斜杠，避免 `demo` 误匹配 `demo2`）；变红演练：恢复 `PROJECT_ROOT="$(pwd)"` ⇒ S-1 必红在「stderr 含翻倍路径正则」、S-2 必红在「worktree list 出现以 `pwd -P` 为前缀的条目」。
- [ ] **AC-3（写侧）** S-3 断言主仓 handoff 的 `review_status` 被更新、worktree 的 `.rddf/state/` 无新文件；变红演练：把 `update_builder_handoff` 的目标改回 `pwd` ⇒ 必红在「worktree 的 `.rddf/state/` 无新文件」。
- [ ] **AC-4（读侧）** S-4 断言 `scan_queue.sh` 输出含该 change（不是只看 rc=0）。
- [ ] **AC-5（零污染）** 全部场景前后，真实仓 `git worktree list --porcelain` 与 `.rddf/` 无新增；fixture 主仓 `git status --porcelain` 无非预期差异。
- [ ] **AC-6（不回归）** 主仓 cwd 的既有测试全绿（`test_phase2_*.bats`、`test_rdd_builder_phase3_archive.bats`、`test_lightweight_branch_and_archive.bats`）；canonical-root / submodule 测试全绿；`add-worktree-mode-chain-e2e` 的测试文件全绿；新用例不进 `KNOWN_*`。
- [ ] **AC-7（doctor 裁决）** 裁决记录：state root = 主仓；在无 `.rddf/state/` 的 worktree 里跑，若把缺失报成 CRITICAL ⇒ 判为缺陷（修复）；若要诊断单个 worktree，加显式 `--root`，不做推断。

## 具名 gap（本提案不做，须另案：`fix-worktree-state-write-target`）

同一根因（`PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}"`）且**写** `$PROJECT_ROOT/.rddf/` 的入口：

| 入口 | 行 | 风险 |
|---|---|---|
| `phase0_approval.sh` | :14 | 写 builder handoff / rdd-quick-context 进 worktree state ⇒ 静默丢失 |
| `phase1_plan.sh` | :7 | 同上 |
| `phase1_5_deps.sh` | :7 | 写 deps 决策进 worktree state |
| `planner_stage_entry.sh` | :6 | 读/写 `.planner-state.json` |
| `planner_stage_exit.sh` | :6 | 读/写 `.planner-state.json` |
| `rddf_session_hooks.sh` | :56,90 | session/事件落点 |

这些入口的写侧后果比 P2 的嵌套建树**更难发现**（无报错、状态静默丢在 gitignored 目录），已另案 `fix-worktree-state-write-target`（该案直接沿用本提案已落地的 per-root 规则）。

> 本稿经 metis 真审查（模型 `opencode-go/deepseek-v4.1-flash`）判为不通过（P0 ×5），已按上表修订；复审只验 P0 闭合。
