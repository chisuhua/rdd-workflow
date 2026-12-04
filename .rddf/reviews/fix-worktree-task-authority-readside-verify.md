# 验收报告 — fix-worktree-task-authority-readside

- **change**: `fix-worktree-task-authority-readside`（源 improvement 同名，1:1 主 change）
- **决策真源**: improvement `fix-worktree-task-authority-readside`（P1；含 metis 结论 A-1~A-8）
- **实现分支 tip（判决锚点）**: `6453bf0a10b1`（`openspec/fix-worktree-task-authority-readside`）
- **验收路径**: **`rdd-verifier` skill 产品主路径**（v2.0 内联 LLM Verification Protocol）
  —— 分流三条件本次全部满足（AC 段在 / `in_worktree` 且 5/5 / skill 可加载）
- **判决缓存**: `.rddf/state/verifier/.ac-verdict-fix-worktree-task-authority-readside.json`
  （schema v2，`codebase_commit` = **实现分支 tip**；`verification_state=passed`，`failed_acs=[]`）
- **loop 状态**: `.rddf/state/verifier/fix-worktree-task-authority-readside.json`
  → `route=archive-ready`、`loop_count=0`
- **已用轮次**: 1 轮（7 pass / 0 partial / 0 fail），无打回
- **无活规范 delta**: 本 change 是**实现缺口** —— 活规范
  `openspec/specs/verifier-lifecycle/spec.md:10` 已明写「verifier queue SHALL be derived from
  disk — the `openspec/changes/<name>/tasks.md` counter … MUST NOT consult `iteration.json`」
  ⇒ 规范正确、实现取错了副本 ⇒ `.openspec.yaml` 标 `skip_specs: true`

---

## 1. 判据来源

`openspec/changes/fix-worktree-task-authority-readside/proposal.md` 的 `## Acceptance` 段
= **7 条**（AC-1 … AC-7），由 improvement 的同名段逐字生成（头部机读字段齐备）。

## 2. 逐条判定（7 条，每条 ≥1 工具证据；证据均在**合并后的 master** 上重跑）

| AC | 判定 | 证据（合并后 master 实测） |
|---|---|---|
| AC-1（用户面）`scan_queue.sh` 输出含该 change 名 + `discover_eligible()` 列入 eligible | **pass** 0.95 | `test_worktree_task_authority.bats` AC-1 ok（输出含 `demo`）、AC-1b ok（`scan_queue.sh` 输出含该名）；`tests/unit/test_verifier_discovery.py` 3/3，其中 `test_the_main_copy_count_is_not_what_decides` 断言两侧计数确实不同（主仓 8 个未勾 vs worktree 8 个已勾）⇒ 防「碰巧相等」的假绿。实现落点 `_lib/verifier/discovery.py` 的 `authoritative_tasks_path(root, entry.name)` |
| AC-2 `iteration.json` 的 `tasks_done` == worktree 勾选数（8）**且** ≠ 主仓副本勾选数（0） | **pass** 0.95 | 同 bats AC-2 ok（读到 `tasks_done=8 / tasks_total=8`）；`tests/unit/test_iteration_tasks_total.py::test_p2_snapshot_reads_the_authoritative_worktree_copy` PASSED（布景：主仓 0/8、worktree 8/8）。实现：`record_tasks_snapshot` 增可选 `tasks_root`，P2 脚本把 `EXEC_DIR` 传下去；bats 另有**接线**断言确认脚本真的传了（防「参数存在但没人用」） |
| AC-3 `implementation_state()` 返回 `(8, 8)`（断言**返回值**，非显示） | **pass** 0.95 | 同 bats AC-3 ok —— 直接读 `s.tasks_done, s.tasks_total` 比对 `8 8`；实现 `_lib/builder_handoff.py::implementation_state` 改用 `authoritative_tasks_path`（handoff 仍从主仓读） |
| AC-4（P1 不回归）P1 阶段快照仍读主仓：不报错 / 不读空路径 / 不造新条目 | **pass** 0.9 | `pytest -k "p1_snapshot or authoritative_worktree" -v` ⇒ 2 passed（`test_p1_snapshot_writes_total_without_flipping_status` PASSED）；实现 `tasks_md = _tasks_md(tasks_root or project_root, ...)` ⇒ 不传即读主仓，P1 调用点不传 ⇒ 逐值同现状 |
| AC-5（fallback 不回归）无 worktree（lightweight）⇒ 回落主仓，行为同现状 | **pass** 0.9 | `test_worktree_paths.py` + `test_verifier_discovery.py` 共 9 passed（含 `test_no_worktree_falls_back_to_the_project_root`、`test_no_worktree_keeps_the_old_behaviour`）；`bats tests/integration/test_rdd_builder_phases.bats` 20/20 兜住 lightweight 路径（`EXEC_DIR == PROJECT_ROOT`） |
| AC-6（并发隔离）两个 change 各自在不同 worktree ⇒ 快照与 eligibility 各自解析到本 change 的 worktree，不串 | **pass** 0.9 | `test_worktree_paths.py` 6/6，含 `test_two_changes_resolve_to_their_own_worktrees`（`openspec/c1`、`openspec/c2` 两个真实 worktree 路径互不相同）与 `test_a_worktree_on_another_branch_does_not_leak`；实现按 `refs/heads/openspec/<name>` 精确匹配 `git worktree list --porcelain` |
| AC-7 resolver 的 fallback 顺序与「不对称声明」一致，且声明成文可 grep | **pass** 0.9 | `grep -c "worktree 赢" docs/architecture/workflow-phases.md` = **1**（新增小节「权威副本与读侧解析（worktree → 主仓 fallback）」，含「读侧按『worktree 赢』静默忽略主仓编辑，而归档侧…报冲突」）；`_lib/worktree_paths.py` 两处口径一致（模块 docstring「fallback order: worktree → main repo」+ `authoritative_root` docstring「Fallback order: worktree → project root」）；`check_md_links.py --all` ⇒ 391 files scanned、rc=0 |

## 3. 失败项与路由建议

无。`failed_acs = []`、`loop_count = 0`、`route = archive-ready` ⇒ 不打回 builder / planner。

## 4. 遗留清扫

| 项 | 结果 |
|---|---|
| TODO / FIXME / 半截实现 | 无（本次改动的 12 个文件内 `TODO\|FIXME\|XXX\|HACK` 命中 0） |
| 临时调试日志 | 无（新增输出只有既有形态的用户文案；resolver 无输出） |
| 被 skip 的测试 | 无新增 skip；pytest unit 多出的 1 个 skip 是既有条件跳过（`test_cross_repo_schemas.py:167`：「No active change has specs/ directory」—— 本 change 按设计无 delta ⇒ `specs/` 不存在 ⇒ 该测试按自身条件跳过，**与实现无关**） |
| 未替换的 mock | 无（三个新测试文件全部用真实 git worktree + 真实临时目录） |
| 临时代码 / fallback 分支 | resolver 的 fallback 顺序（worktree → 主仓）是**唯一**新增分支且带完整理由；探针永不抛（降级而非让视图空白）；无 mock、无静默择一 |
| 注释掉的代码块 | 无 |
| 实施期偏差 | plan 的 bats 初稿有三处**写法**缺陷（`PROJECT_ROOT` 被 test_helper 导出、python import 路径踩已知 circular import、fixture 的 iteration.json 不满足 schema）+ 一条**补充的接线断言** ⇒ 已逐条写入 plan 的偏离声明 D-1~D-3（改的是测试写法，不是判据） |
| 共享面影响（诚实记录） | `derive_status` 与 `rddf status` Mode A **共用**（`_lib/change_status.py` 的既有设计）⇒ 其 tasks 判定随之走权威副本。`status_cmd.py:106` 的**独立** reader `_tasks_disp`（improvement 的 Out Scope 明确豁免）**未动** |

## 5. 归档执行记录

| 步 | 动作 | 观测 |
|---|---|---|
| 1 | `sync_worktree_artifacts`（worktree → 主仓，**修复后的实现**） | 无冲突，rc=0；主仓 `tasks.md` 5/5 |
| 2 | P2.5 派发（用户裁决 **1) merge**） | 显示 `tasks 5/5（已完成）` |
| 3 | `record_tasks_snapshot` | `tasks_done=5 / tasks_total=5` |
| 4 | 合并前处置：备份 plan 文件 + `git checkout HEAD --` 复位（git 拒绝覆盖已跟踪的本地修改） | 内容未丢 |
| 5 | `git merge --no-ff openspec/fix-worktree-task-authority-readside` | `1d379028`（12 文件，与 change-1 文件面不相交 ⇒ 无冲突） |
| 6 | `rddf rdd-verify`（批量） | `2 change(s) in queue` → `aggregate exit 0 (states: ['passed', 'passed'])` |

## 6. 复现命令

```bash
bats tests/integration/test_worktree_task_authority.bats    # 5/5
python3 -m pytest tests/unit/test_worktree_paths.py tests/unit/test_verifier_discovery.py tests/unit/test_iteration_tasks_total.py -q   # 32/32
rddf rdd-verify                                               # exit 0, states: ['passed','passed']
./test.sh --gates                                             # ALL PASSED
bash tests/scripts/report_regression.sh                       # 248/248，新增失败 0
```
