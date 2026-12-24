---
id: objective-v4-state-surface-consistency
status: active
created: 2026-12-24
last_revised: 2026-12-24
review_by: 2027-03-24
owner: rdd-planner
priority: P0
manual_deps: []
supersedes: null
theme: 状态面可信性续期 —— v4 迁移后的读取面、陈旧数据与巡检信噪比
---

# Objective: objective-v4-state-surface-consistency

## 1. 驱动诊断（Why now）

`objective-proposal-lifecycle-truth`（2026-11-27 ~ 2026-12-27）把「产物对不对 / 状态真不真」变成可机判的判据，
覆盖的是 **proposal 生成面 + 状态/队列面**（U1–U10）。它关闭后（2026-12-27 结项），
本仓出现一个新事实：**流水线空了、门禁全绿、语料池全终态，但三个用户入口仍在报告过期或错误的状态**。

2026-12-24 实测（master `5655c2ad`，`./test.sh --gates` = ALL PASSED，393 份 improvement 全部终态，
0 active change / 0 worktree / master == origin/master）：

| # | 症状 | 证据 |
|---|---|---|
| 1 | v4 项目的推荐阶梯**恒**返回 `rdd-builder` | `_lib/recommender.py:196-230`：`.planner-handoff.json` 存在即短路，阶梯第 3–10 级（worktree / roadmap / openspec/changes / 未审查提案）**全部不可达** ⇒ 永远回不到 `rdd-planner` / `rdd-arch`；实测 `rddf guide` → `💡 建议: rdd-builder / planner-handoff 已完成 → 进入变更生成`，而已批准池为空（`improvement-approved.md` 表无待实施项）⇒ 用户被指向一个**无输入**的阶段 |
| 2 | 推荐器**没有** `rdd-verifier` 档 | `grep -c rdd-verifier _lib/recommender.py` = **0**；而 CLI 自己的注册描述 `_lib/cli/__init__.py:148` 明写 `rdd-arch/rdd-planner/rdd-builder/rdd-verifier` ⇒ 自身契约不成立（四阶段架构的第四档不可达） |
| 3 | dashboard / monitor 的阶段面板只读 v3 handoff | v4 只写 `.planner-handoff.json`；`.rddf/state/.plan-handoff.json` 在本仓**不存在**，但 `_lib/cli/monitor_cmd.py:203-205` 与 `_lib/dashboard/__init__.py:137` 仍只读它 ⇒ 实测 dashboard 显示 `[ ] Plan not started` + `[ ] Ship waiting on plan`，monitor 显示 `⏳ plan not done` —— 同期 3 个 change 刚走完 v4 流水线并归档 |
| 4 | ADR 计数陈旧 | `.rddf/state/.arch-handoff.json:3` 的 `adr_count: 31` vs doctor arch-audit 实测 **68 ADRs**（最新 ADR-0068）⇒ dashboard 显示 `ADRs: 31` |
| 5 | roadmap 路径用旧口径 | `_lib/recommender.py:249-255` 与 guide 面板（`_lib/cli/guide_cmd.py`）查 `<root>/roadmap.md`，v4 实际在 `.rddf/roadmap.md`（存在，8.5 KB）⇒ 面板恒报 `roadmap.md ❌ 缺失` |
| 6 | doctor 巡检被单一类别淹没 | `rddf doctor`：70 WARNING 中 **60** 条来自 `deferral-registration`（37 份 `.rddf/improvements/` + 23 份 `.rddf/reviews/` 的**终态**文档里的历史「另案」+ 登记形式过严/引用措辞三类假阳）；而 `objective-proposal-lifecycle-truth` 的 done-when 明写「deferral 扫描对全仓零噪音（W4 实测零噪音）」⇒ **已回归**。噪声占全部 warning 的 **86%**，把 `migration-residue` / `plan-tdd` / `ai-context-bootstrap` 等真信号淹没 |
| 7 | planner-handoff 的 objective 状态与真源不一致 | `.rddf/state/.planner-handoff.json::active_objectives` 把 `objective-onboard-new-skill` 记为 `active`，而 `.rddf/roadmap/objectives/objective-onboard-new-skill.md` 与 AGENTS.md 均为 `completed`；`current_sprint` 停在 `sprint-2026-11`（今天 2026-12-24） |

⇒ 本 objective **续期**「状态面可信性」主题，只覆盖三块残留：**读取面**（症状 1/2/3/5）、
**陈旧数据**（症状 4/7）、**巡检信噪比**（症状 6）。产物面（proposal 生成）已由上一 objective 覆盖，本轮不重开。

## 2. 目标愿景 + 完成判据

- **推荐面能路由**：v4 项目能推荐 `rdd-planner`（有待审提案）/ `rdd-builder`（有已批准 change 或 worktree）/ `rdd-verifier`（有已实现待验收 change）/ `rdd-arch`（无 roadmap），四档各有**可机判**的触发条件；
- **面板说真话**：dashboard / monitor 的阶段面板在 v4 项目里显示 planner 已完成；ADR 计数与磁盘一致；
- **路径口径统一**：roadmap 路径按 v4 解析（`.rddf/roadmap.md`），不再报假缺失；
- **巡检可用**：`deferral-registration` 对**终态**文档零噪音，同时「活跃文档的新 deferral 必须登记目标」这条守卫**不被削弱**（红→绿→变异三段判据）；
- **状态真源一致**：planner-handoff 里的 objective 状态**由 objective 文件派生**，不独立维护第二份。

**done-when**（全部满足 ⇒ 转 completed）：

- [ ] 4 个 change 全部归档，各自带工具证据（AC 逐条）；每个 change 的守卫测试**能红**（变异验证）；
- [ ] 推荐面四档各有可机判触发条件，`rddf guide` 在本仓实测给出与实际状态一致的推荐；
- [ ] `rddf dashboard` / `rddf monitor` 在本仓实测显示 planner done（不再 `plan not started`）；
- [ ] doctor 的 `deferral-registration` 对终态文档零噪音（存量 60 → 0），活跃文档新 deferral 仍被拦；
- [ ] planner-handoff 的 objective 状态与 objective 文件一致（不再出现 active/completed 矛盾）；
- [ ] `./test.sh --gates` 绿 + `./test.sh --full --regression` 仅 baseline 已知失败。

## 3. 架构依据

- **ADR-0062**（recommender 单一真源）：阶梯的**决策结构**属该 ADR 的决策面。本 objective 只补**档位与触发条件**，
  不推翻「单一实现」决策；**若实施期发现必须改动 ADR-0062 的决策内容** ⇒ 走 architect 轨（`design_drift`），本仓只交付其余单元；
- **ADR-0025**（v4 阶段划分）：`.planner-handoff.json` 是 v4 的阶段真源 ⇒ v3 `.plan-handoff.json` **只能作回退**，不能是唯一来源；
- **ADR-0034 / ADR-0045**（rdd-verifier 阶段）：verifier 是四阶段架构的第四档 ⇒ 推荐面缺它即缺一档；
- **ADR-0027 / ADR-0028**（持续演化 + 角色模型）：planner 拥有 objective / improvement / handoff 面，builder 拥有实施面；
- **`objective-proposal-lifecycle-truth` §9.4b 性质轴**：本 objective 的单元分属「状态可信性」（读取面 / 陈旧数据）与
  「流程纪律（载体化）」（巡检信噪比）两轴 ⇒ **按代码面拆 change**，不合成一个大 change；
- **`add-deferral-registration-guard`（已归档）**：deferral 登记**约定本身不变**，本轮只修**扫描面与终态判据**。

## 5. 反例

- 不要为了「面板好看」回填 `.arch-handoff.json` 的 `adr_count`（runtime 状态随用随陈旧）⇒ 改为由磁盘派生；
- 不要给 doctor 加「忽略某目录」的全局开关来压噪音 ⇒ 只按**文档终态**区分，且要保活性文档的守卫力；
- 不要在推荐面里再造第二套判据（如另起一个 `state_reader` 判定）⇒ 真源仍是 `_lib/recommender.py::scan_state`；
- 不要把 4 个单元合成一个大 change（代码面不相交 ⇒ 按面拆；跨面耦合会让验收变成串行）；
- 不要把治理面（`~/.config/opencode/**`）的改动混进本仓的 change（两仓各自的审查链）。

## 9. 目标依赖与 Decision Gate

### 9.1 前置 objective 依赖

- 无硬前置；**续期** `objective-proposal-lifecycle-truth`（已 completed）的「状态面可信性」主题，不改其历史判据与台账；
- 与 `objective-bypass-audit-hub-governance`（P2 / deferred）无耦合。

### 9.2 Go / No-Go Decision Gate

**Go 判据**（全部满足 ⇒ 转 completed）：

- [ ] 4 个 change 全部归档，且各自 AC 有工具证据；
- [ ] 推荐面四档各有可机判触发条件（测试先红后绿 + 变异腿）；
- [ ] doctor `deferral-registration` 对终态文档零噪音（存量 60 → 0），活跃文档新 deferral 仍被拦；
- [ ] `rddf dashboard` / `rddf monitor` 在本仓实测显示 planner done；
- [ ] planner-handoff 的 objective 状态与 objective 文件一致；
- [ ] `./test.sh --gates` 绿。

**No-Go / 降级判据**：

- 若 U1（推荐阶梯）必须改动 ADR-0062 的**决策内容**（而非档位补充）⇒ U1 降级为 architect 轨，本仓先交付 U2–U5；
- 若「文档终态」无法在不读 frontmatter 状态的前提下可靠判定 ⇒ U4 降级为「按文件粒度续登豁免」的清单形态，
  「自动判终态」留作 follow-up（登记在 `improvement-suggestions.md`，不静默丢弃）；
- 若 `.planner-handoff.json` 的 objective 状态无单一写入方 ⇒ U5 降级为 noted（只登记漂移事实，不改写入路径）。

### 9.3 跨 objective 影响

- 下游消费方：`rddf guide` / `rddf dashboard` / `rddf monitor` 三个用户入口；
- 上游依赖：无（本 objective 自包含）。

### 9.4 单元清单与批次

| 单元 | 主题 | 归属仓 | 优先级 | 批次 | 阻塞于 |
|---|---|---|---|---|---|
| U1 | recommender 阶梯在 v4 恢复可达性 + 补 `rdd-verifier` 档（终态判定**复用**既有 `_lib/dashboard/improvement_status.py`，不新建词表） | rdd-workflow | P0 | W1 | — |
| U2 | roadmap 路径口径改 v4（复用 `_lib/core/rddf_paths.py::resolve`） | rdd-workflow | P1 | W1 | U1 |
| U3 | dashboard / monitor 阶段面板改读 v4 handoff + ADR 计数由 `adr_catalog.discover_adr_files` 派生 | rdd-workflow | P0 | W1 | — |
| U4 | doctor `deferral-registration` 对终态文档降噪（终态判定**复用**既有分类器 / 登记形态 / 引用不算 deferral） | rdd-workflow | P1 | W1 | — |
| U5 | planner-handoff 的 objective 状态漂移收口（只读出口 + 显式刷新 + doctor 检出） | rdd-workflow | P1 | W2 | U1 |

### 9.4b 单元 → change 映射（按**代码面不相交**拆）

| change | 单元 | 主改文件 | 优先级 |
|---|---|---|---|
| `fix-v4-recommender-ladder-routing` | U1 + U2 | `_lib/recommender.py` / `_lib/cli/guide_cmd.py`（终态判定复用 `_lib/dashboard/improvement_status.py`） | P0 |
| `fix-v4-phase-status-handoff-read` | U3 | `_lib/state_reader.py` / `_lib/dashboard/__init__.py` / `_lib/dashboard/renderer.py` / `_lib/cli/monitor_cmd.py` / `_lib/cli/validate_cmd.py` | P0 |
| `fix-deferral-registration-noise` | U4 | `_lib/deferral_registration.py` / `skills/rdd-doctor/scripts/checks/deferral_registration_check.py` / **新建** `docs/audit/deferral-registration-census-2026-12-24.md`（终态判定复用既有分类器） | P1 |
| `fix-planner-handoff-objective-drift` | U5 | `_lib/objective_parser.py` / `_lib/cli/planner_cmd.py` / `skills/rdd-planner/SKILL.md` / doctor `objective-lifecycle` | P1 |

⇒ **无跨 change 依赖**：终态判定两侧都**复用**既有 `_lib/dashboard/improvement_status.py`（不新建词表）⇒ 4 个 change 的代码面互不相交，可全并行。

### 9.5 批次与执行顺序

```
W1（4 个 change，代码面互不相交 ⇒ 可并行）
  ├─ C1 fix-v4-recommender-ladder-routing   (P0, U1+U2)
  ├─ C2 fix-v4-phase-status-handoff-read     (P0, U3)
  ├─ C3 fix-deferral-registration-noise      (P1, U4)
  └─ C4 fix-planner-handoff-objective-drift  (P1, U5) —— 与 C1 的依赖已消除（终态判定复用既有模块）⇒ 同批可并行
```

**批级约定（metis 2026-12-24）**：

- **语料快照统一刷新**：4 个 change 的 AC 都要求「改正文后刷新 `tests/fixtures/proposals_corpus_snapshot.json`」，
  但该文件是**单文件** ⇒ 并行实施会互相覆盖 ⇒ **由本批最后一个归档的 change 统一刷新**（已写入各 change 的 AC）。
- **共享 state 隔离**：任何涉及 `.rddf/state/` 的验收用例一律用 **tmp fixture**，不在共享工作树上跑写侧命令。
- **门禁顺序**：`fix-planner-handoff-objective-drift` 实现后，doctor 的 `objective-lifecycle` 会因**存量漂移**新增 WARNING
  ⇒ 该 change 的验收顺序为「先跑一次 `rddf planner refresh-handoff` → 再跑 `./test.sh --gates`」。

## 10. next_sprint_candidates

- [ ] **C1 `fix-v4-recommender-ladder-routing`**（P0 · U1+U2）—— 推荐阶梯在 v4 恢复可达性 + 补 `rdd-verifier` 档 + roadmap 路径口径改 v4
- [ ] **C2 `fix-v4-phase-status-handoff-read`**（P0 · U3）—— dashboard / monitor 阶段面板改读 v4 handoff + ADR 计数由磁盘派生
- [ ] **C3 `fix-deferral-registration-noise`**（P1 · U4）—— doctor `deferral-registration` 对终态文档降噪（60 → 0）
- [ ] **C4 `fix-planner-handoff-objective-drift`**（P1 · U5）—— planner-handoff 的 objective 状态由 objective 文件派生（W2）

## 11. 跟踪台账（append-only）

| Sprint | kind | 内容 | Decision/调整 | 原因 |
|--------|------|------|---------------|------|
| sprint-2026-12-24 | go-decision | objective 创建（5 单元 · 拆 4 个 change · 4 档推荐面 + 面板读真源 + 巡检降噪 + 状态派生） | 用户裁决：新建 objective（续期「状态面可信性」主题）· change 数由 objective 内容决定 · doctor 降噪并进同一批 | 上一 objective 结项后本仓无在飞工作、门禁全绿、语料池全终态；实测 7 处状态面失真全部是「静默失效」，与该 objective 主题同源 |
| sprint-2026-12-24 | sprint-review | 立项 4 份 improvement 草稿（metis 批量 1 轮） | 4 份合批 metis 1 轮（每份 1 轮在预算内），metis 结论逐条落盘 | 4 份代码面不相交，可并行实施；合批审查省 3 轮预算 |
| sprint-2026-12-24 | scope-change | **实施期核实推翻「新建终态词表模块」方案**（C1 P0 起草时发现）：`_lib/dashboard/improvement_status.py` 已有 `TERMINAL_MARKERS` + `classify_improvement_status`（docstring 明写 "Single definition point for the terminal vocabulary"），`_lib/state_reader.py::read_improvement_entries` 已提供 front-matter 读取 ⇒ 新建模块 = **第二份词表**（违反单一真源）；且既有语义把 `已推迟` 归为**非终态**（label 单独可辨） | C1 / C3 改为**复用**既有分类器；单元表 6 → **5 单元**（删 U0）；C1 ⇄ C3 依赖**取消** ⇒ 4 个 change 可全并行；C1 的待审判据显式排除 `label == "已推迟"`（deferred 不是下一步，但条数可见） | 该模块的 docstring 自己就声明了单一真源位置；metis 提出的「D1/D3 词表重复」风险由此从根上消除（不是靠约定，而是靠指向同一处实现） |
| sprint-2026-12-24 | scope-change | **metis 1 轮结论处置完成**（C1 13 条 / C2 11 条 / C3 13 条 / C4 13 条，**全部采纳**）⇒ 单元表从 5 单元扩为 **6 单元**（新增 U0 公共终态词表模块），change 数仍为 **4**（U0 并入 C1） | 依赖方向改为 **C1 → C3**（终态词表单一真源）；C4 改排 W2 | metis 核实出 4 处**事实性错误**：① C1 的 AC-6 现状断言与语料实测不符（差集 14 项含 10 项终态）；② C2 的期望 token `[v] Plan done` 不存在（实为 `[$]`/`💼`）；③ C3 的普查文档自指会使 AC-1 与 AC-7 死锁；④ C4 的 AC-2 漏了 deferred objective |
