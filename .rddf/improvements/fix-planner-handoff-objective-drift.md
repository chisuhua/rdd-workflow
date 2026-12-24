---
优先级: P1
priority: P1
来源: "2026-12-24 实测（master 5655c2ad）：objective-v4-state-surface-consistency §1 症状 7 —— `.rddf/state/.planner-handoff.json` 的 `active_objectives` 快照把两个已 completed 的 objective 记为 active，`current_sprint` 停在 sprint-2026-11"
阶段: phase-4
分类: 架构治理
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-24 归档） · 原记录：已批准（2026-12-24 · planner 审查通过 + 修订（metis 1 轮全采纳 13 条：AC-2 改 active/deferred 双集合 / Why 更正为「stage 之间与直接读快照者」/ SKILL 改道降级为文档注明 / refresh-handoff 三约束（保事件时间·锁+原子写·worktree guard）/ sprint 用公式断言 / doctor 扩展既有 objective-lifecycle / 补消费方清单与 tmp 隔离）· metis 真审查 1 轮）"
生成时间: 2026-12-24
主题: 多方对称 + 回归 (P1-P3, 后续)
依赖: ADR-0028（角色模型 —— planner 拥有 objective / handoff 面）、已归档 change `add-objective-aware-planner`（`active_objectives` 字段的来源与消费约定）
roadmap_ref:
  project_id: 多方对称 + 回归 (P1-P3, 后续)
  phase: phase-4
---

# fix-planner-handoff-objective-drift

**主题**: 多方对称 + 回归 (P1-P3, 后续)

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 4 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **AC-2 预期集合错**：`collect_active_objectives` 过滤 `status in ("active","deferred")` ⇒ 本仓 `objective-bypass-audit-hub-governance`（deferred）**也在派生结果里** ⇒ 派生是 **2 条**不是 1 条 | **采纳**：AC-2 改为**双集合断言**：active == {`objective-v4-state-surface-consistency`}、deferred == {`objective-bypass-audit-hub-governance`}，且**不含**两个 completed 的 |
| M-2 **Why 不准确**：stage entry 已现场派生并写回（`skills/rdd-planner/scripts/planner_stage_entry.sh:60-66` → `_lib/planner_handoff.py:217-222`），stage exit 同理 ⇒ 「stage entry 读旧快照」不成立 | **采纳**：Why 更正为 —— **两次 stage 运行之间**、以及**人或文档直接读磁盘上的 handoff**（`skills/rdd-planner/SKILL.md:193`）这两条路径才拿到旧快照 |
| M-3 **SKILL.md 改道收益极低**（行为已由 stage entry 保证）⇒ 「看起来在修、其实在搬文字」 | **采纳**：SKILL.md 改动**降级**为「文档注明快照权威性 + 指向新只读出口」，不吹成主修复；主修复是「新鲜出口 + 检出」 |
| M-4 **`refresh-handoff` 的三类风险**：写/读无 FileLock + 无 atomic_write（`_lib/planner_handoff.py:22-25` 自陈）、会与归档侧 `prune_change_from_handoff`（`os.replace` 原子写）竞争、linked worktree 下会写进 worktree 副本（`planner_stage_entry.sh:10-14` 有 cwd guard） | **采纳**：三条约束写进 In Scope：① **保留原 `planner_complete_at`**（事件时间，不刷新成 now）；② 锁 + 原子写（与 archive 侧同一临界区）；③ worktree cwd guard（参照 `planner_stage_entry.sh:10-14`） |
| M-5 **AC-4「不再停在 sprint-2026-11」是时间相关断言**（下月自动失效） | **采纳**：改为断言 `current_sprint == f"sprint-{now:%Y-%m}"`（与 `_lib/planner_sync.py:267` 的 `render_state()` 默认式同口径） |
| M-6 **doctor 分类二选一不可判** | **采纳**：钉死 **扩展既有 `objective-lifecycle`**（`skills/rdd-doctor/scripts/doctor_main.py:46` 已注册，且有既有测试 `tests/unit/test_objective_lifecycle_check.py`）⇒ 不新增 category |
| M-7 **doctor 新 WARNING 的副作用未写清**：实现后本仓当前漂移会立刻触发 ⇒ `./test.sh --gates` 可能先红 | **采纳**：AC 写死「实现后先跑一次 `refresh-handoff` 再对门」，并在 Impact 段说明该顺序 |
| M-8 **AC-1「结构断言：无重复过滤逻辑」不可机判（空话）** | **采纳**：改为**可机判断言**：monkeypatch records 函数返回带标记的数据 ⇒ 断言外层 JSON 恰为该数据的序列化（证明外层是包装而非第二套实现） |
| M-9 **动作数量偏多**（抽函数 + 两命令 + SKILL 改道 + doctor + 5 组测试） | **采纳**：保留「派生单一 + 只读出口 + doctor 检出 + 显式刷新」四件；SKILL 改道降级为文档注明（见 M-3） |
| M-10 **缺「消费方清单」**（隐藏意图 D4：任何消费方读不到旧快照） | **采纳**：新增「消费方清单与逐个处置」小节（枚举 + 每个消费方的读法 + 本 change 的处置） |
| M-11 **缺 doctor 在 handoff 缺失时不报 / `recommended_route` 非法值 / 无 objectives 目录时的退出码** | **采纳**：全部补入 AC-5 / AC-6 |
| M-12 **测试隔离**：涉及 `.rddf/state/` 的 AC 若在共享 state 上跑 `refresh-handoff` ⇒ 污染他人工作树 | **采纳**：AC-6 写死「所有涉及 `.rddf/state/` 的用例一律用 tmp fixture，不碰共享 state」 |
| M-13 **「collect_active_objectives 的 archive 子目录跳过恒 False」（`_lib/objective_parser.py:59-60` 用非递归 glob）** | **采纳**：AC 明确**不得**把该分支当有效行为写断言（实现时若要支持 archive 子目录，需另开一条 improvement） |

## 架构依据

- **ADR-0028**（角色模型）：planner 拥有 `.rddf/state/.planner-handoff.json` 与 `.rddf/roadmap/objectives/*.md` 两个面；
  objective 文件是**真相**，handoff 是**跨阶段契约快照** ⇒ 快照不得成为第二份真源。
- **已归档 change `add-objective-aware-planner`**（2026-09-22）：给 handoff 加了 `active_objectives` 字段，
  消费方是 rdd-planner 的 stage 流程 ⇒ 快照陈旧会把 planner 导向已完成的工作。
- **`_lib/objective_parser.py::collect_active_objectives`**（`:32`）：已实现「从 objective 文件派生 active/deferred 列表」
  （过滤 `status in ("active","deferred")`、跳过解析失败文件）⇒ 派生逻辑**已有真源**，本稿复用而非新写。
- **`_lib/planner_handoff.py::write_planner_handoff`**（`:41`）：handoff 写入端；其 `planner_complete_at`（`:75`）是
  **事件时间**（写入时刻），刷新时**必须保留原值**（与 C2 的面板语义一致）。
- **`_lib/planner_sync.py:267`**：`current_sprint` 的默认口径 = `f"sprint-{now:%Y-%m}"` ⇒ 刷新时沿用同一公式。

## 范围

**In Scope**:

- `_lib/objective_parser.py`：把派生逻辑抽成**返回结构化记录**的单一函数
  （`collect_active_objectives_records() -> list[dict]`），现有 JSON 字符串版改为调用它（**行为不变**、签名兼容）；
- `_lib/cli/planner_cmd.py`：新增只读子命令 `rddf planner active-objectives`
  —— 从 objective 文件**实时派生**并打印（`--json` / 表格两种形态），供消费方取新鲜值（不读 handoff 快照）；
- 新增写侧刷新入口 `rddf planner refresh-handoff`（复用 `write_planner_handoff`），三条约束：
  ① **保留原 `planner_complete_at`**（事件时间）；② 锁 + 原子写（与归档侧 `prune_change_from_handoff` 同一临界区）；
  ③ linked worktree cwd guard（参照 `planner_stage_entry.sh:10-14`）；
- doctor 检出：**扩展既有 `objective-lifecycle` category**，报出「handoff 快照的 objective 状态与 objective 文件不一致」；
  handoff 文件**缺失**时**不报**（缺省不刷屏）；
- `skills/rdd-planner/SKILL.md`：把 handoff 的 `active_objectives` 标注为**写入时点的历史记录**，
  并指向 `rddf planner active-objectives`（文档注明级改动，非行为修复）；
- 守卫测试（派生单一性 / 只读出口 / 刷新一致性 / doctor 检出 / 缺省不报 / 优雅降级 / tmp 隔离）。

**Out of Scope**:

- 不改 `.planner-handoff.json` 的 **schema**（字段名与 v1.2 兼容）；只改**值的来源与新鲜度**；
- 不改 handoff 的**写入时机**（objective 状态变更没有单一写入方 ⇒ 按本 objective 的 No-Go 判据，
  **写侧自动同步降级为 noted**，本稿只提供显式刷新入口 + 只读出口 + doctor 检出）；
- 不改 `collect_active_objectives` 对 `archive` 子目录的支持（当前为非递归 glob，恒不命中 —— 不当有效行为写断言，另开一条 improvement）；
- 不改 `rddf guide` 的推荐阶梯（属 change `fix-v4-recommender-ladder-routing`）；
- 不改 `rddf dashboard` / `rddf monitor` 面板（属 change `fix-v4-phase-status-handoff-read`）；
- 不动治理面（`~/.config/opencode/**`）。

## Why

**症状 7：handoff 里的 objective 状态是快照，与真相漂移。**

`.rddf/state/.planner-handoff.json`（`planner_complete_at` = 2026-12-22T16:55:34Z）的 `active_objectives` 段：

```json
"active_objectives": [
  { "id": "objective-bypass-audit-hub-governance", "status": "deferred", ... },
  { "id": "objective-onboard-new-skill",            "status": "active",   ... },
  { "id": "objective-proposal-lifecycle-truth",     "status": "active",   ... }
]
```

而两个 objective 文件的 frontmatter 都已是 `status: completed`
（`objective-onboard-new-skill.md:2`、`objective-proposal-lifecycle-truth.md:2`），AGENTS.md 的 AUTO 段也显示 completed
⇒ **三方不一致**（handoff 说 active，文件与看板说 completed）。

根因与**真实漂移窗口**（metis 核实后更正）：
`active_objectives` 是 **stage 时刻的快照** —— `planner_stage_entry.sh:60-66` 与 `planner_stage_exit.sh:79-84`
都会调 `collect_active_objectives` **现场派生**并写回 ⇒ **stage 流程内部读到的是新鲜的**。
真正拿到旧快照的是这两条路径：
1. **两次 stage 运行之间**，任何人或工具直接读磁盘上的 handoff；
2. **文档消费方** —— `skills/rdd-planner/SKILL.md:193` 指示「读 handoff 的 `active_objectives`」。

⇒ 每有一个 objective 结项而 handoff 未刷新，磁盘上就多一条陈旧的 active 条目，且**无任何检出**。

附带漂移：`current_sprint` = `sprint-2026-11`（今天 2026-12-24）⇒ 同一份快照的第二个陈旧字段。

## What Changes

### 消费方清单与逐个处置（隐藏意图：任何消费方读不到旧快照）

| 消费方 | 现状读法 | 本 change 的处置 |
|---|---|---|
| rdd-planner stage 流程（`planner_stage_entry.sh` / `planner_stage_exit.sh`） | 现场派生 → 新鲜 | **不动**（已正确） |
| `skills/rdd-planner/SKILL.md:193`（文档指示） | 指示直接读 handoff 快照 | 改为「读 handoff 快照 = 历史记录；当前值用 `rddf planner active-objectives`」 |
| 人 / 外部工具直接读 `.pldfanner-handoff.json` | 读到快照 | 提供 `rddf planner active-objectives`（新鲜只读出口）+ `refresh-handoff`（显式刷新） |
| doctor 巡检 | 无检出 | 扩展 `objective-lifecycle` 检出快照 vs 文件不一致 |
| `rddf guide` / `rddf dashboard` / `rddf monitor` | 只读 handoff 的**存在性 / 阶段字段**，不读 objective 状态 | **不受影响**（C1 / C2 各自处理） |

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **(A) 派生单一化 + 只读出口 + 显式刷新 + doctor 检出** | 真相在文件；快照只是缓存；三道防线 | **推荐**：读侧新鲜 / 写侧可刷新 / 检出可见 |
| (B) 只在 objective 状态变更时自动刷新 handoff | 结项路径挂 hook | 拒绝：objective 状态**无单一写入方** ⇒ hook 覆盖不全 ⇒ 与本 objective No-Go 判据一致地降级为 noted |
| (C) 从 handoff 里删掉 `active_objectives` 字段 | 只留文件派生 | 拒绝：**改 handoff schema** 属跨阶段契约变更（`planner-handoff-v1` 被 rdd-builder P0 读）⇒ 代价大于收益；本稿只降级其权威性 |

**推荐 (A)**。

### 具体动作

1. `_lib/objective_parser.py`：
   - 抽出 `collect_active_objectives_records(project_root) -> list[dict]`（现有逻辑：过滤 `status in ("active","deferred")`、
     跳过解析失败文件），`collect_active_objectives` 改为其 JSON 序列化包装（**行为与签名不变**）。
2. `_lib/cli/planner_cmd.py`：
   - `active-objectives` 子命令：调用派生函数，输出 JSON（`--json`）或表格；**只读**，不写任何文件；
   - `refresh-handoff` 子命令：复用 `write_planner_handoff`，`active_objectives` 取派生值、
     `current_sprint` 取 `f"sprint-{now:%Y-%m}"`（与 `_lib/planner_sync.py:267` 同式）、其余字段沿用现值；
     **保留原 `planner_complete_at`**（写后回填，不刷新）；加锁 + 原子写（`os.replace`）+ worktree cwd guard。
3. `skills/rdd-planner/SKILL.md`：标注 handoff 的 `active_objectives` 为「写入时点的历史记录」+ 指向新只读出口。
4. doctor：**扩展 `objective-lifecycle`** —— 对比 handoff 快照与 objective 文件现值，不一致 ⇒ WARNING（含双方 id + 双方状态）；
   handoff 缺失 ⇒ 不报。
5. 守卫测试：
   - 派生单一性：monkeypatch records 函数返回带标记数据 ⇒ 断言外层 JSON 恰为该数据的序列化；
   - `rddf planner active-objectives --json` == objective 文件现值（active / deferred 双集合）；
   - `refresh-handoff` 后 handoff 的 `active_objectives` == 派生值、`planner_complete_at` **未变**、`current_sprint` == 公式值；
   - doctor：人为把 handoff 里某条 status 改掉 ⇒ 必报 WARNING；handoff 缺失 ⇒ 不报；
   - 无 objectives 目录 / objective 解析失败 ⇒ 命令输出空列表、**退出码 0**、不抛栈；
   - 所有涉及 `.rddf/state/` 的用例用 **tmp fixture**（不碰共享 state）。

## Acceptance

- [ ] **AC-1（派生真源单一 · 可机判）**：monkeypatch `collect_active_objectives_records` 返回带标记的数据 ⇒ `collect_active_objectives` 的输出**恰为该数据的 JSON 序列化**（证明外层是包装而非第二套实现）；既有调用方（`planner_stage_entry.sh` / `planner_stage_exit.sh`）行为不变
- [ ] **AC-2（新鲜值出口 · 双集合断言）**：`rddf planner active-objectives --json` 的 **active 集合 == {`objective-v4-state-surface-consistency`}**、**deferred 集合 == {`objective-bypass-audit-hub-governance`}**，且**不含** `objective-onboard-new-skill` / `objective-proposal-lifecycle-truth`（两个 completed）；该命令**只读**（执行前后 handoff 文件 sha256 不变）
- [ ] **AC-3（漂移可见）**：扩展后的 `objective-lifecycle` category 报出「handoff 快照 vs objective 文件」不一致（把 handoff 里某条 status 改掉 ⇒ **必报 WARNING**；改回 ⇒ 恢复）；handoff 文件**缺失**时**不报** WARNING
- [ ] **AC-4（显式刷新可用 · 三约束）**：`rddf planner refresh-handoff` 执行后 ⇒ handoff 的 `active_objectives` == 派生值；**`planner_complete_at` 保持原值不变**（事件时间）；`current_sprint == f"sprint-{now:%Y-%m}"`（与 `_lib/planner_sync.py:267` 同式，**非**硬编码字面量）
- [ ] **AC-5（消费方改道 · 文档级）**：`skills/rdd-planner/SKILL.md` 含「`active_objectives` 是写入时点的历史记录」与「当前值用 `rddf planner active-objectives`」两处说明（文档断言命中）
- [ ] **AC-6（优雅降级 + 测试隔离）**：无 `.rddf/roadmap/objectives/` 目录 / objective frontmatter 解析失败 ⇒ 两个新命令输出空列表、**退出码 0**、不抛栈；所有涉及 `.rddf/state/` 的用例用 **tmp fixture**（不写共享 state）
- [ ] **AC-7（门禁顺序 · 副作用）**：实现后**先跑一次 `rddf planner refresh-handoff`** 再跑 `./test.sh --gates`（否则新增的 `objective-lifecycle` WARNING 会因存量漂移先红）；该顺序写入 `.rddf/reviews/fix-planner-handoff-objective-drift-verify.md`
- [ ] **AC-8（守卫能红）**：把派生函数改成「读 handoff 快照」⇒ AC-2 必红（变异验证，命令与输出写入同一 review 文档）
- [ ] **AC-9（门）**：`python3 -m pytest tests/unit/ -q` 绿 + `./test.sh --gates` 绿；改本 improvement 正文须同 commit 刷新语料快照（`git add` 后 `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`，再 `python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q` 绿）—— **本批 4 个 change 并行时由最后归档的那个统一刷新**

## Capabilities

- **MUST**：objective 的**当前**状态有单一新鲜出口（`rddf planner active-objectives`），消费方不必采信 handoff 快照。
- **MUST**：handoff 快照与 objective 文件不一致时，doctor 的 `objective-lifecycle` 报 WARNING（漂移可见）。
- **MUST**：派生逻辑只实现一次（`_lib/objective_parser.py::collect_active_objectives_records`）。
- **MUST NOT**：不得改 `.planner-handoff.json` 的 schema 字段名（跨阶段契约，`planner-handoff-v1`）。
- **MUST NOT**：不得引入「objective 状态变更自动刷新 handoff」的隐式 hook（无单一写入方 ⇒ 覆盖不全）。
- **MUST NOT**：刷新时**不得**把 `planner_complete_at` 改成 now（它是事件时间）。

## Impact

- 触及：`_lib/objective_parser.py`（派生函数化）、`_lib/cli/planner_cmd.py`（两个新子命令）、
  `skills/rdd-planner/SKILL.md`（文档注明）、doctor `objective-lifecycle`（漂移检出）、`tests/unit/`。
- 不受影响：handoff schema、推荐阶梯、dashboard/monitor 面板、CI 工作流、openspec 产物、治理面。
- 风险：低-中 —— 新增两个命令 + 一处检出；核心风险是「消费方仍读快照」⇒ 用 AC-5 的文档断言 + AC-3 的检出兜住；
  `refresh-handoff` 的写侧风险（并发 / worktree）由三条约束覆盖，且 AC-7 写明门禁顺序。
- 关联：`fix-v4-recommender-ladder-routing`（推荐面读 handoff 的**存在性**，不读 objective 状态 ⇒ 不冲突）；
  `fix-v4-phase-status-handoff-read`（面板读阶段字段，不读 objective 状态 ⇒ 不冲突）。
- 回滚：`_lib/objective_parser.py` + `_lib/cli/planner_cmd.py` + SKILL.md + doctor 四处 revert。
