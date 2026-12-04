---
优先级: P1
来源: 2026-12-03 change `fix-p0-improvement-change-name-coupling` 验收实测 —— worktree 模式下「权威副本 = worktree」只在归档侧成立，读侧一律读主仓磁盘旧副本
阶段: phase-2
分类: core-impl
类型: bugfix
状态: 已实施（2026-12-04 · change `fix-worktree-task-authority-readside` 归档 = `openspec/changes/archive/2026-12-04-fix-worktree-task-authority-readside/`；验收 7/7 pass，报告 `.rddf/reviews/fix-worktree-task-authority-readside-verify.md`；实现 tip 6453bf0a）
主题: 编排能力完善
依赖: ADR-0061
roadmap_ref:
  project_id: 编排能力完善
  phase: phase-2
---

**优先级**: P1 | **来源**: 2026-12-03 归档实测 + metis 差距分析 | **阶段**: phase-2 | **分类**: core-impl | **类型**: bugfix

**主题**: 编排能力完善

> **delta**: 无 —— 恢复既有契约在 worktree 模式的可达性，不改对外接口形态。
> 活规范 `openspec/specs/verifier-lifecycle/spec.md:10` 已明写「verifier queue SHALL be derived from
> disk — the `openspec/changes/<name>/tasks.md` counter … MUST NOT consult `iteration.json`」⇒
> 本稿是**实现缺口**（读侧解析了错误的副本），**活规范不需要变更** ⇒ 不声明 delta 载体。
> （载体形态按 ADR-0065 的契约：需要 delta 时写粗体头行 `delta: added|modified <capability>` 加 `语义要求`；
> 不需要 delta 时**省略该头行** —— 写成散文值（如「无（…）」）会被生成器误判为「已声明但缺语义要求」。）

## metis 结论（planner 阶段固定审查者 · 1 轮 · 覆盖本稿）

| # | metis finding | 处置 |
|---|---|---|
| A-1 **病因误判** | 我初稿把病灶写成「`iteration.json` 的 `tasks_done` 记 0 ⇒ `discover_eligible()` 返回 []」。metis 指出 `_lib/verifier/discovery.py:11` 的 docstring 明写「`iteration.json` is **not consulted**」，eligibility 判据是**主仓磁盘** `tasks.md` 的勾选计数（`:111`）+ 从磁盘派生状态（`:114`）⇒ **只修 writer，verifier 仍不可达** | **采纳并实测核实**：按 `discovery.py` 实际代码路径逐行核对后确认 metis 正确（我先前的归因是把「同期同样陈旧的 `iteration.json` 值」当成了判据）。**本稿病因重写 + In Scope 必须含 verifier 读侧** |
| A-2 隐含意图 | 真正要的不是「三处各自打补丁」，而是**一个共享的权威 tasks.md 解析点**；否则下一个新增读侧（`status_cmd.py:106`、`builder_deps.py:145`、dashboard）还会再犯 | **采纳**：本稿引入 resolver + 单一解析点；但**不做通用框架**（见 A-4 over-design ①） |
| A-3 策略未裁决 | (a) 读侧经 resolver 解析权威副本（只读） vs (b) P2 结束时提前 sync worktree→main（写主仓）。(b) 有地雷：`sync_worktree_artifacts` 的三方比对不比较两侧是否相同 ⇒ 提前 sync 会让 `main_changed && wt_changed` 同时成立 ⇒ **直接判冲突、归档中止**（另案 `fix-archive-artifact-sync-false-conflict` 已登记同一缺陷） | **采纳**：选 (a)；**显式禁止 (b)**（除非连带更新 `artifact_baseline`，复杂度远高于 (a)） |
| A-4 over-design 风险 | ① 为「authoritative artifact resolver」造通用抽象层 —— 仓内已有 `wt_path_for_branch`(bash) + `has_worktree`(python)，真实缺口只是「python 侧返路径的小函数」；② 「相应测试 / 相关 bats 绿」这类不点名条款等于没写 | **采纳**：只新增「返 worktree 路径」的小函数 + 读侧 resolver（worktree → 主仓 fallback），不造框架层；**所有 AC 点名具体测试文件**（见下） |
| A-5 边界未覆盖 | P1 阶段 worktree 尚未创建（`phase1_plan.sh:70` 也调 `record_tasks_snapshot`）⇒ 签名改动的最大误伤点；lightweight（`EXEC_DIR==PROJECT_ROOT`）；`archived`/`archived_partial` 的跳过逻辑；rdd-quick 无 tasks.md；worktree 在 P2 与 P2.5 之间被删 | **采纳**：AC-4（AC-P1）/ AC-5（AC-F）逐条覆盖 |
| A-6 严格度不对称 | 窗口内主仓 `tasks.md` 被手改时，读侧按「worktree 赢」静默忽略主仓编辑，而归档侧 `sync_worktree_artifacts` 对同情形**报冲突** ⇒ 两侧严格度不同，需成文 | **采纳**：写入本稿「不对称声明」段，并要求 resolver 的 fallback 顺序（worktree → 主仓）与该声明一致 |
| A-7 缺 AC | 缺「用户面」的验收（`scan_queue.sh` 输出含该 change 名 —— 这是唯一能抓住原 bug 的判据；我原三条 AC 全过 verifier 仍可能返回 []）；缺防回归（P1 快照仍读主仓）；缺区分度（「碰巧相等」的假绿）；缺并发隔离 | **采纳**：AC-1 置于所有 AC 之首；AC-2 加「≠ 主仓副本计数」的区分度断言；AC-4/AC-6 补齐 |
| A-8 scope creep 双向 | 「统一权威副本口径」可膨胀到 status/dashboard/deps 全部读侧；而原状态反而**漏了最关键的 discovery.py** ⇒ 边界要重画而非扩张 | **采纳**：In Scope 逐个点名；Out Scope 逐名豁免其余读侧，防「以为修了其实没修」 |

## 架构依据

worktree 模式下的**权威副本 = worktree**（被实现、被验证的那一份）—— 这是仓内既有约定，
`_lib/archive.sh::sync_worktree_artifacts` 的注释明写「权威副本 = **worktree**」，
`archive_gate_check` 也显式把 `wt_path` 传进去以读「worktree 内勾完的 tasks.md」。

但这条约定**只在归档侧成立**。读侧一律拿 `PROJECT_ROOT`（= 主仓）当根：

| 读侧 | 落点 | 读的是 |
|---|---|---|
| verifier eligibility | `_lib/verifier/discovery.py:111`（`count_tasks(tasks_file…)`）、`:114`（`_derive(root, name)`） | 主仓磁盘 `openspec/changes/<c>/tasks.md` |
| 批次队列 | `skills/rdd-verifier/scripts/scan_queue.sh` → 同上 | 同上 |
| 状态派生 | `_lib/change_status.py::derive_status` → `has_worktree` / `has_committed` / `tasks_complete` | 同上 |
| P2 task 快照 | `skills/rdd-builder/scripts/phase2_execute.sh:448`（`record_tasks_snapshot(PROJECT_ROOT, …)`） | 同上 |
| P2.5 实现态显示 | `skills/rdd-builder/scripts/phase2_5_review.sh`（`implementation_state(PROJECT_ROOT, …)`） | 同上 |

⇒ worktree 模式（P2 的默认模式）下，主仓的 `tasks.md` 永远是 **P1 carry 时的旧副本**。
本次实测：主仓副本 0/8 勾选、worktree 8/8 ⇒

- `discover_eligible()` 返回 `[]` ⇒ **`rdd-verifier` skill 在 worktree 模式不可达**
  （实测：本次验收因此被迫走本地验收 1–5 步，逐条 AC 判据本身全绿，但走的不是产品主路径）；
- P2.5 的「实现状态」显示 `tasks 0/8（未完成）`，与真相相反；
- `iteration.json` 的 `tasks_done` 记 0。

**最危险的不是「显示错」，而是「静默」**：`discover_eligible()` 返回空列表而非报错，
`scan_queue.sh` 输出空行而非失败 ⇒ 降级不可见 ⇒ 只有到验收阶段才暴露，且看起来像「没有待验证的 change」。

> ⚠ 本稿病因在初稿里被写错过一次（归到 `iteration.json` 的 `tasks_done` 上）。按 metis 指出后
> 逐行核实 `discovery.py`：**eligibility 不读 `iteration.json`**（只读磁盘），初稿的归因错误已修正。

## 范围

- **In Scope**:
  - 新增 python 侧「返 worktree 路径」的小函数（与 bash 的 `wt_path_for_branch` 同口径，
    `git worktree list --porcelain`）+ 读侧 resolver：**worktree → 主仓 fallback**；
  - `_lib/verifier/discovery.py` 的 per-change tasks 解析入口（eligibility 与 `derive_status`
    共享该解析点）；
  - `skills/rdd-builder/scripts/phase2_execute.sh` 的 P2 task 快照（**仅 P2**；P1 不动）；
  - `skills/rdd-builder/scripts/phase2_5_review.sh` 的实现态显示；
- **Out Scope**（逐名豁免，防 scope creep 也防「以为修了其实没修」）：
  - `skills/rdd-builder/scripts/phase1_plan.sh` 的 P1 快照（此时 worktree 尚未创建，**必须**读主仓）；
  - `_lib/cli/status_cmd.py:106`、`_lib/builder_deps.py:145`、dashboard、`discover_ship_changes.py`
    等其余读侧；
  - `sync_worktree_artifacts` 的四格真值表（另案 `fix-archive-artifact-sync-false-conflict`）；
  - `post_archive.py` 对 `archived` 条目的所有权、`rdd-quick` 无 tasks.md 的跳过分支；
  - tasks.md 的勾选语义、iteration.json 的字段结构。

## Why

「verifier skill 不可达」是**静默降级**：产品主路径（`rdd-verifier` skill）在 worktree 模式
恒不可用，而验收仍能通过（本地验收路径能判完 AC）⇒ 缺陷不会被任何现有门发现，
只会在「团队开始依赖 skill 的判定缓存/审计日志」时才显形。

更一般的风险是**下一次新增读侧会再犯**：仓内已有 5 处读侧各自硬编码「读 PROJECT_ROOT」，
没有共享解析点 ⇒ 每加一个消费者就多一个静默降级面。

## What Changes

- `_lib/`（新增）：worktree 路径解析小函数 + 权威 tasks.md 解析点（供 discovery /
  change_status / builder 侧共用）；
- `_lib/verifier/discovery.py`：per-change 的 tasks/status 解析改走该解析点；
- `_lib/change_status.py`：`derive_status` 的 tasks 判定改走该解析点；
- `skills/rdd-builder/scripts/phase2_execute.sh`：P2 快照传入权威副本根；
- `skills/rdd-builder/scripts/phase2_5_review.sh`：实现态显示传入权威副本根；
- 测试（点名）：新增 `tests/unit/test_verifier_discovery.py`（worktree 布景）、
  新增 `tests/integration/test_worktree_task_authority.bats`（scan_queue / 快照 / 显示三处），
  扩展 `tests/unit/test_iteration_tasks_total.py`（P1 不回归 + 并行隔离）。

## Acceptance

- [ ] **AC-1（用户面，最关键）** 在「主仓 `tasks.md` 0/8 勾选 + worktree `tasks.md` 8/8 勾选」的布景下，
      `skills/rdd-verifier/scripts/scan_queue.sh` 的输出**包含**该 change 名，且
      `_lib/verifier/discovery.py::discover_eligible()` 把它列入 eligible
      ⇒ `tests/unit/test_verifier_discovery.py` 新增用例断言（worktree 布景）
- [ ] **AC-2** 同一布景下，iteration.json 的 `tasks_done` == worktree 的勾选数（8）
      **且** ≠ 主仓副本的勾选数（0）⇒ 断言两个值，防止「碰巧相等」的假绿
      ⇒ `tests/integration/test_worktree_task_authority.bats`
- [ ] **AC-3** 同一布景下，`_lib/builder_handoff.py::implementation_state()` 返回
      `(tasks_done=8, tasks_total=8)` ⇒ 单测断言**返回值**（不是「显示正确」）
- [ ] **AC-4（P1 不回归）** P1 阶段（worktree 不存在）快照仍读主仓：不报错、不读空路径、
      不造新条目 ⇒ `tests/unit/test_iteration_tasks_total.py` 扩展用例
- [ ] **AC-5（fallback 不回归）** 无 worktree（lightweight，`EXEC_DIR == PROJECT_ROOT`）时
      resolver 回落主仓，行为与现状逐值一致 ⇒ 同一 bats 覆盖
- [ ] **AC-6（并发隔离）** 两个 change 各自在**不同** worktree 中执行 P2 时，
      快照与 eligibility 各自解析到本 change 的 worktree，不串
      ⇒ `tests/unit/test_iteration_tasks_total.py` 扩展用例
- [ ] **AC-7** resolver 的 fallback 顺序（worktree → 主仓）与本稿「不对称声明」一致，
      且该声明成文（可在 `docs/architecture/` grep 到「worktree 赢 / 归档侧报冲突」的表述）

## Capabilities

- **恢复 `rdd-verifier` 在 worktree 模式的既有契约可达性**（**行为变化**，不是「无新增能力」）：
  当前 worktree 模式下 skill 恒不可达（静默），修复后应可达；
- **权威 tasks.md 解析点**（单一真源，供 discovery / change_status / builder 侧共用）；
- **不对称声明成文**：窗口内主仓 `tasks.md` 被手改时，读侧按「worktree 赢」静默忽略，
  归档侧对同情形报冲突 —— 两侧严格度不同，此前未成文。

## Impact

- **影响面**：`_lib/verifier/discovery.py`、`_lib/change_status.py`、`_lib/builder_handoff.py`、
  `skills/rdd-builder/scripts/phase2_execute.sh`、`skills/rdd-builder/scripts/phase2_5_review.sh`；
  触达 `tests/unit/` 与 `tests/integration/`。
- **行为变更风险**：eligibility 从「读主仓」变成「读 worktree」⇒ worktree 缺失时回落主仓
  （AC-5 覆盖）；`archived`/`archived_partial` 条目的既有跳过逻辑不得被新解析点侵犯（Out Scope）。
- **不做的事**：不造通用 artifact resolver 框架（只补「python 侧返路径」这一真实缺口）；
  不改四格真值表（另案）；不把「P2 结束提前 sync 主仓」当修法（会撞另案的假冲突）。
- **回滚**：读侧解析点可单点回退；回滚即恢复「skill 在 worktree 模式不可达」的现状，
  回滚说明必须写明该代价。
