---
优先级: P3
来源: 2026-12-17 OpenCode 会话调用史复盘（rdd-workflow 调用链）—— iteration tasks_done 在 P2.5/执行中途陈旧
阶段: phase-2
分类: quality-gate
类型: fix
状态: "✅ **已实施**（2026-12-18，commit ca31daaa；未走 openspec 归档流程）"
主题: 阶段步骤化执行
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**优先级**: P3 | **来源**: 2026-12-17 OpenCode 会话调用史复盘 | **阶段**: phase-2 | **分类**: quality-gate | **类型**: fix

**主题**: 阶段步骤化执行

## metis 结论（2026-12-18 · 1 轮，批量覆盖本提案 + fix-phase2-5-review-noninteractive）

| 检查面 | 结论 | 处理 |
|---|---|---|
| 真实陈旧面未证实 | P2/P2.5 的状态展示入口（dashboard/_live_task_counts、rddf status::_tasks_disp、phase2_5_review.sh::implementation_state、verifier/discovery.py）已读磁盘 `tasks.md`；仍读 iteration 记账值的主要是 `_lib/roadmap_sprint.py::render_sprint_table` 与 `_lib/iteration/render.py`。 | **已补齐（证据见下文“陈旧面证据 + 方案裁决”）**：保留写侧刷新，理由写明。 |
| 插入点/语义不定 | “中途刷新点（至少 P2.5 前/后或 review/verify 读取前）/等价检查点”未收敛；P2 无逐 task 钩子；标题称“中途”但候选点实为 P2.5。 | **已补齐**：钉死唯一插入点=`phase2_5_review.sh` 打印实现状态之前（post-P2 / pre-review 检查点）；删“verify 读取前/等价检查点”备选；标题改为“P2.5 前刷新”。 |
| worktree 权威根缺失 | P2.5 只有 `PROJECT_ROOT`，直接 `record_tasks_snapshot(PROJECT_ROOT,...)` 会读主仓 P1 旧副本（0/N）。 | **已补齐**：明确 `tasks_root=authoritative_root(PROJECT_ROOT, $CHANGE_NAME)`。 |
| phase 参数/失败语义未定 | `record_tasks_snapshot` phase 只接受 `"plan"/"execute"`；失败容错未写死。 | **已补齐**：`phase="execute"`；失败 `|| true` + stderr `  ⚠️ <msg>`，不改变退出码/不写坏 handoff。 |
| 单调性与“反映最新”冲突 | 磁盘勾选数下降时 max 会高报旧值。 | **已补齐（裁决）**：沿用 writer 既有语义（execute 模式 `keep_done=max(previous_done, done)`，status 置 `in_worktree`，total 取本次 count）。不在本提案改 writer 语义；total 收缩导致 `keep_done>total` 的既有边界单独登记。 |
| 与既有文档冲突 | `docs/architecture/workflow-phases.md:372-374`、`_lib/dashboard/__init__.py:84-87` 写明“P2 起始 0/N，直到 P3 才有下一次写入”。 | **已补齐**：In Scope 列出文档同步项。 |
| AC 结构问题 | 同时存在 `## Acceptance` 与 `## 验收标准`；生成器会优先取 `验收标准` 且静默丢弃 `Acceptance`。 | **已补齐**：合并为单一 `## Acceptance`，编号 AC-1..AC-5。 |
| 边界缺口 | worktree 主仓副本陈旧、无 iteration.json / 损坏 iteration.json、已 archived 条目、status 回退风险、0 checkbox、不可读 tasks.md、choice=2/3/4 是否写快照。 | **已补齐**：AC/边界写明；refresh 在 prompt/choice 之前执行（与 review 选项无关）。 |

**planner 复审结论（2026-12-18）**：**批准进入 rdd-builder P0**（证据+方案裁决已补齐；用户已确认下方两点）。

**用户确认（2026-12-18）**：① AC-4 沿用 writer 既有单调 max 语义（不改为磁盘真值优先）；② 仅 P2.5 一个刷新点覆盖本次复盘场景（不追加 verify 前刷新）。

## 陈旧面证据 + 方案裁决（读侧 vs 写侧）

### 证据（代码事实）

- **写入点（唯一两处）**：`skills/rdd-builder/scripts/phase1_plan.sh:86-87`、`skills/rdd-builder/scripts/phase2_execute.sh:469-470` 调用 `record_tasks_snapshot()`；`skills/rdd-builder/scripts/phase2_5_review.sh` 无调用。
- **writer 语义**（`_lib/iteration/writer.py`）：phase 仅接受 `"plan"|"execute"`；execute 模式写 `status="in_worktree"`，`tasks_done=max(previous_done, done)`（单调不回退），`tasks_total=本次 count`；无 `tasks.md` / total=0 / change 不在 iteration.json / 已 archived → no-op 返回 warning，不抛错；支持 `tasks_root`（权威副本）。
- **已 disk-live（不陈旧）**：
  - `_lib/dashboard/__init__.py` 通过 `_live_task_counts()` 读磁盘 `tasks.md`（权威副本）渲染 Tasks（line ~390-405）。
  - `phase2_5_review.sh` 通过 `_lib/builder_handoff.py::implementation_state()` 读 `authoritative_tasks_path()` 的 `tasks.md`（line ~212+）。
  - `_lib/verifier/discovery.py` 按磁盘发现/计数（模块 docstring + `authoritative_tasks_path` / `count_tasks`）。
- **仍读 iteration.json 记账值（陈旧）**：
  - `_lib/roadmap_sprint.py::render_sprint_table()`：`c.get("tasks_done")/tasks_total`（line ~138-140），无 `project_root`/无磁盘读。
  - `_lib/iteration/render.py::print_view()`：`c.get("tasks_done")/tasks_total`（line ~88-89），虽有 `project_root` 但未做 live 读。

### 方案裁决

- **选定：写侧刷新（P2.5 前一次 snapshot）**。
- **理由**：单点改动、保持“单一 writer + iteration.json 记账”模型，一次修复所有读取 iteration.json 的展示面；不需要改 `render_sprint_table` 签名（其无 `project_root`）/不复制 live-read 逻辑；与现有 phase1/phase2 调用模式一致。
- **不选读侧作为主方案**：读侧可让 render 也 live，但需改 `render_sprint_table(data)` 签名或线程化 project_root，且 iteration.json 仍保持陈旧（记账不诚实）；可作为后续独立增强，不阻塞本修复。
- **范围边界**：这不是“执行中途每次勾选都刷新”（P2 无逐 task 钩子）；而是“P2 执行结束后、进入 P2.5 review 决策前”刷新一次，使 roadmap-sprint / `rddf iteration` 在 review 阶段不再停留在 P2 初始快照。

## 架构依据

见上文证据。`record_tasks_snapshot()` 已支持 `tasks_root` 与 execute 幂等/单调语义；P2.5 处缺一次调用。

## 范围

### In Scope
- 在 `skills/rdd-builder/scripts/phase2_5_review.sh` 中，于“实现状态打印”之前新增一次 `record_tasks_snapshot(..., phase="execute", tasks_root=authoritative_root(...))` 调用（bash 内嵌 python，与现有 phase1/phase2 风格一致）。
- 失败容错：`|| true` + stderr `⚠️`，不改变 review 退出码、不阻断 review。
- 同步文档：`docs/architecture/workflow-phases.md:372-374`、`_lib/dashboard/__init__.py:84-87`（反映 P2.5 前会刷新一次记账快照；dashboard 仍以 disk-live 为准）。
- 新增回归测试覆盖 P2.5 刷新（含 worktree 权威根）。

### Out of Scope
- 不改变 `tasks.md` 格式与完成判定规则。
- 不重做 iteration 状态模型；不修改 `record_tasks_snapshot` writer 语义（含单调 max 行为）。
- 不改 `render_sprint_table` / `print_view` 为 disk-live（后续可单独提案）。
- 不新增 P2 逐 task 钩子/执行中途实时刷新。

## Why

P2.5/review 是用户/agent 决策点；此时 iteration.json 的 tasks_done 若仍停留在 P2 初始值，会让 `rddf iteration` 与 ROADMAP AUTO-SPRINT 展示误导进度（虽决策面 implementation_state 已读磁盘）。

## What Changes

- `phase2_5_review.sh`：在 implementation state python 块之前插入 snapshot 刷新 python 块（`phase="execute"`，`tasks_root` 走 authoritative_root）；异常仅告警。
- 文档：更新“直到 P3 才有下一次写入”的表述为“P2.5 review 前刷新一次（记账），P3 归档再同步”。
- 测试：新增 P2.5 刷新场景（轻量 + worktree）。

## Acceptance

- [ ] AC-1（P2.5 前刷新）: 在有 `iteration.json` 条目且 `tasks.md` 为 3/5 的 change 上运行 `phase2_5_review.sh <change> --auto-approve`（或等价非交互选择），脚本退出 0 且 iteration.json 中该 change 的 `tasks_done=3, tasks_total=5`（status 仍为 in_worktree）。
- [ ] AC-2（worktree 权威根）: worktree 模式下主仓 `openspec/changes/<name>/tasks.md` 为 0/5、worktree 副本为 3/5，运行 P2.5 后 iteration.json 记录 3/5（证明使用 authoritative_root/worktree 副本，而非主仓）。
- [ ] AC-3（失败容错/不阻断）: 无 `iteration.json`、change 不在 iteration.json、无 `tasks.md`、或 `tasks.md` 无 checkbox（total=0）时，P2.5 仍按原行为完成（退出码与 review_status 写入不变），stderr 含 `⚠️` 告警，不写盘破坏。
- [ ] AC-4（幂等/单调沿用既有语义）: 同一状态重复运行 P2.5 不产生额外错误；当磁盘计数低于已记录 `tasks_done` 时，结果遵循 writer 既有单调语义（保留 max），测试断言该现状（不改变 writer）。
- [ ] AC-5（回归/文档）: `tests/unit/test_iteration_tasks_total.py`、`tests/integration/test_worktree_task_authority.bats`、`tests/integration/test_phase25_shows_implementation_state.bats` 通过；`docs/architecture/workflow-phases.md` 与 `_lib/dashboard/__init__.py` docstring 不再声称“直到 P3 归档才有下一次写入”。

## Capabilities

- `iteration-progress-freshness`: P2.5 review 前 iteration 记账快照与 tasks.md 一致（post-P2 / pre-review checkpoint）。

## Impact

- 正面：`rddf iteration` / ROADMAP AUTO-SPRINT 在 review 阶段显示真实进度。
- 风险：额外一次写盘；execute 模式会强制 status=`in_worktree`（P2.5 场景可接受，archive/非登记项由 writer no-op 保护）。既有单调 max 在“total 收缩”极端手工场景下可能产生 `done>total`（既有 writer 行为，本提案不扩大）。
- 兼容：不改变 gate 判据；不改变 disk-live 决策面。

## 复审要点（已确认）

- ✅ AC-4 沿用既有单调 max（非磁盘真值优先）；若后续要“真实值优先”另开提案改 writer 语义。
- ✅ 仅 P2.5 一个刷新点；不追加 verify 前刷新。
