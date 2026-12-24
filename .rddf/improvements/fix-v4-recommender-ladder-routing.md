---
优先级: P0
priority: P0
来源: "2026-12-24 实测（master 5655c2ad）：objective-v4-state-surface-consistency §1 症状 1/2/5 —— `rddf guide` 在 v4 项目恒推荐 rdd-builder，推荐器无 rdd-verifier 档，roadmap 路径用旧口径"
阶段: phase-2
分类: 架构治理
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-24 归档） · 原记录：已批准（2026-12-24 · planner 审查通过 + 修订（metis 1 轮全采纳 13 条：待审判定改可机判两条件合取 / 已批准未实施改用 awaiting_builder / verifier 档口径显式接受 / roadmap 路径复用 rddf_paths.resolve 并保留 arch-handoff 信号 / 终态词表抽公共模块 / reason 含信号标识 / 补 fail-open 与 worktree 边界）· metis 真审查 1 轮）"
生成时间: 2026-12-24
主题: 编排能力完善
依赖: ADR-0062（单一决策阶梯 —— 本稿只补档位与触发条件，不改该 ADR 的决策内容）、ADR-0034、ADR-0045
roadmap_ref:
  project_id: 编排能力完善
  phase: phase-2
---

# fix-v4-recommender-ladder-routing

**主题**: 编排能力完善

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 4 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **AC-6 现状断言与事实不符**：`improvement-approved.md` 匹配行 383 条 vs `.rddf/improvements/*.md` 397 个 ⇒ 差集 **14** 项（含 3 条「已推迟」/ 3 条「已合并」/ 1 条「已取代」/ 2 条「作废」/ 本批 4 条「待审查」）⇒ 一旦 v4 解锁该分支，本仓会返回 `rdd-planner`，与 AC-6 写的 `rdd-builder` 矛盾 | **采纳**：待审判定改为**可机判的两条件合取**（`状态:` 非终态 **且** slug 不在已批准表）；删掉「沿用 `:261-281` 字面差集」的说法；AC-6 改为 fixture 断言 + 「本批 4 份批准后」的实测断言 |
| M-2 **「未审查提案」定义含混**（suggestions 池 vs improvements 差集用「或」连接） | **采纳**：只取 `improvements/` 一处口径；`improvement-suggestions.md` 的行**不**参与该判据（该池当前只列「已推迟」等条目） |
| M-3 **「已批准未实施 change」无可机判读法**（proposal 存在 / `list_change_names()` 非空 / handoff `awaiting_builder` 非空，三种行为不同） | **采纳**：钉死为 **handoff `awaiting_builder` 非空**（v4 权威信号，归档时由 `prune_change_from_handoff` 剪枝）—— 避免 improvement↔change 的映射问题 |
| M-4 **`rdd-verifier` 口径说「复用即无新判据」不成立**：`discover_eligible` 只看 tasks 全勾 + disk status ∈ {in_worktree, completed}，**不看 verdict cache** ⇒ 已验收通过但未归档的 change 仍会被推荐 | **采纳**：明确写出该口径并**显式接受**（「已验收未归档」仍推荐 verifier），与 `rddf rdd-verify --dry-run` 同一口径；AC 里写死这个期望值，不再声称「无新判据」 |
| M-5 **roadmap 路径优先级漏了 `arch-handoff.roadmap_path`**（老项目自定义路径会回归） | **采纳**：路径顺序钉死为 `.rddf/roadmap.md` → `arch-handoff.roadmap_path` → `<root>/roadmap.md` → 缺失；并**复用既有** `_lib/core/rddf_paths.py::resolve()`（不新造 helper） |
| M-6 **AC-1「grep 计数与描述一致」不可机判**（伪验收） | **采纳**：AC-1 改为「行为 fixture 返回 `rdd-verifier`」+「注册描述字符串包含 `rdd-verifier`」两条断言，去掉 grep 计数 |
| M-7 **AC-2 结构断言脆弱** | **采纳**：AC-2 改为**行为 fixture**（v4 + 待审提案 ⇒ `rdd-planner`），并写死变异操作（把 `:196-230` 改回短路 ⇒ 该 fixture 必红） |
| M-8 **终态词表要在 D1/D3 之间共享，否则 W1 并行会各写一份** | **采纳**：终态词表抽到公共模块 `_lib/improvement_status.py`，**由本 change 建立**（C3 复用）⇒ 批次顺序标注 C1 → C3（见 objective §9.5） |
| M-9 **`reason` 文案未做成可机判的「信号标识」**（隐藏意图 D1：入口要能自证下一步） | **采纳**：`reason` 必须含命中的信号标识（未审查提案数 / `awaiting_builder` 条目 / worktree 路径 / 已实现未归档 change 名），AC-6 断言具体子串 |
| M-10 **缺 fail-open 边界判据**（无 `.rddf/improvements/`、approved 文件缺失/不可读、git 不可用） | **采纳**：AC-9 写死三种降级的返回值与「不抛栈」 |
| M-11 **缺 worktree cwd 口径** | **采纳**：AC-10 明确 linked worktree 下的解析根（state 根 vs worktree 根）与期望行为 |
| M-12 **变异验证缺留证形式** | **采纳**：AC-8 写死留证位置（`.rddf/reviews/<change>-verify.md` 记录变异前后命令与输出）与可复现步骤 |
| M-13 **空流水线时四档皆无信号 ⇒ 阶梯无兜底**（隐藏意图 D1：空流水线也要说得出「该去哪个阶段」） | **采纳**：新增**兜底档** —— 四档信号全无 ⇒ 返回 `rdd-planner`，reason 明写「无待验收、无待执行、无待审提案」；并补 AC-4b（三态实测） |
| M-14 **终态词表已有单一真源，新建模块会制造第二份词表**（实施期核实）：`_lib/dashboard/improvement_status.py` 已有 `TERMINAL_MARKERS` + `classify_improvement_status(raw) -> (is_terminal, label)`，其 docstring 明写「**Single definition point** for the terminal vocabulary (AC5)」；`_lib/state_reader.py::read_improvement_entries` 已提供 front-matter 读取（含 `status`）；既有词表把 **`已推迟` 归为非终态**（`_OPEN_MARKERS`，label 单独可辨） | **采纳**：**删除**「新建 `_lib/improvement_status.py`」方案 ⇒ 改为**复用**既有分类器 + 既有读取器；「待审」判据显式排除 `label == "已推迟"`（deferred 不是下一步，但条数在 reason 里可见）⇒ **C1 与 C3 的依赖消失**，4 个 change 可全并行 |

## 架构依据

- **ADR-0062**（recommender 单一真源）：`_lib/recommender.py::scan_state` 是**唯一**决策阶梯，
  `rddf guide` 与 `rddf monitor` 共享其结论。本稿**不推翻**该决策，只补「v4 下的档位与触发条件」——
  「v4 项目恒推荐 rdd-builder」是实现层缺口，不是该 ADR 的决策内容。
- **ADR-0034 / ADR-0045**（rdd-verifier 阶段）：四阶段架构的第四档是 verifier；
  推荐面缺该档 ⇒「实现完成 → 待验收」这段在推荐面上是黑洞。
- **ADR-0025**（v4 阶段划分）：v4 的阶段真源是 `.planner-handoff.json`；`.plan-handoff.json` 只作回退。
- **`_lib/cli/__init__.py:148`**：CLI 自己的注册描述已写明 `rddf guide` 可推荐
  `rdd-arch/rdd-planner/rdd-builder/rdd-verifier` ⇒ 本稿是**兑现既有契约**。
- **`_lib/dashboard/improvement_status.py`（既有单一真源）**：`TERMINAL_MARKERS` + `classify_improvement_status(raw) -> (is_terminal, label)`
  （docstring 明写「Single definition point for the terminal vocabulary」）+
  **`_lib/state_reader.py::read_improvement_entries`**（front-matter 读取，含 `status`）
  ⇒ 本稿**复用**这两处，**不新建**终态词表；既有语义把 **`已推迟` 归为非终态**（`_OPEN_MARKERS`，label 单独可辨）
  ⇒ 本稿据此把 deferred 单列（不当作「下一步」，但可见）。
- **`_lib/core/rddf_paths.py`**（ADR-0026 落点规则）：`resolve(project_root, name)` 已是「`.rddf/` 优先、legacy 回退」的
  **单一路径解析函数**（`candidates()` 先 `.rddf/<name>` 再 `<root>/<name>`）⇒ 路径解析**复用它**，不新造 helper。
- **`_lib/verifier/discovery.py::discover_eligible`**：`rddf rdd-verify` 的 disk 推导口径 ⇒ verifier 档**复用它**。

## 范围

**In Scope**:

- **复用既有终态判定**（**不新建模块**）：`_lib/state_reader.py::read_improvement_entries`（读 front-matter，取 `status`）
  + `_lib/dashboard/improvement_status.py::classify_improvement_status`（`is_terminal` + `label`）；
  「待审查提案」= `is_terminal == False` **且** `label != "已推迟"` **且** slug 不在已批准表；
  deferred 条数在 `reason` 里报出（可见，但不当作「下一步」）；
- `_lib/recommender.py::scan_state` 的 v4 分支：解除「planner-handoff 存在即短路到 rdd-builder」，
  按**可机判**触发条件补齐四档（`rdd-verifier` / `rdd-builder` / `rdd-planner` / `rdd-arch`）；
- 新增 `rdd-verifier` 档的触发条件与 reason 文案（须含信号标识）；
- roadmap 路径解析改用 `_lib/core/rddf_paths.py::resolve(project_root, "roadmap.md")`，
  并把 `arch-handoff.roadmap_path` 纳入回退链（顺序见「触发条件」表）；
- `_lib/cli/guide_cmd.py` 的状态面板同步显示**实际解析到的路径**（不再恒报 `roadmap.md ❌ 缺失`）；
- 守卫测试（四档行为 fixture + 可达性变异 + 路径顺序 fixture + fail-open 边界）。

**Out of Scope**:

- 不改 ADR-0062 的决策内容、不新建第二个决策实现（若实施期发现必须改 ADR 决策 ⇒ `design_drift`，走 architect 轨）；
- 不改 `rddf monitor` / `rddf dashboard` 的面板（属 change `fix-v4-phase-status-handoff-read`）；
- 不改 `rddf status` 的 pending 推导（已由 `_lib/change_status.py` 承担，Mode A disk 推导）；
- 不改 `.planner-handoff.json` 的写入侧与 objective 快照（属 change `fix-planner-handoff-objective-drift`）；
- 不改 `_lib/core/rddf_paths.py` 本身（复用，不改）；不动治理面（`~/.config/opencode/**`）。

## Why

**症状 1：v4 项目的推荐阶梯恒返回 `rdd-builder`。**

`_lib/recommender.py:196-230` 的阶梯在 `planner_effective is not None`（v4 即 `.planner-handoff.json` 存在）时**直接返回**：

- `fs_active == 0` ⇒ `("rdd-builder", "planner-handoff 已完成 → 进入变更生成", "high")`（`:217`）；
- `fs_active > 0` ⇒ 落到 `("rdd-builder", "变更生成已完成 → 进入变更执行", "high")`（`:230`）。

⇒ 阶梯的第 3–10 级（worktree 状态 `:232-247`、roadmap 缺失 `:249-255`、`openspec/changes` 缺失 `:257-259`、
**未审查提案 `:261-281`**）在 v4 项目里**全部不可达**。后果：任何 v4 项目在第一次 planner 跑完后，
`rddf guide` 永远说「去做 rdd-builder」——哪怕现在**没有任何已批准 change**
（本仓实测：已批准表匹配 383 条、improvements 397 个，差集 14 项里 10 项是**终态**文档）。

**症状 2：推荐器没有 `rdd-verifier` 档。**

`grep -n "rdd-verifier" _lib/recommender.py` ⇒ **0 命中**（返回值只有 `rdd-arch` 3 处、`rdd-planner` 2 处、
`rdd-builder` 10 处）。而 `_lib/cli/__init__.py:148` 的注册描述写的是
`Project state scan + recommendation (rdd-arch/rdd-planner/rdd-builder/rdd-verifier)` ⇒ **自身契约不成立**。

**症状 3（实测口径纠偏）：现有「未审查提案」判据不能直接沿用。**

`:261-281` 的判定是 `all_improvements - approved`（**无状态过滤**）。本仓实测：
`improvement-approved.md` 匹配 383 条 vs improvements 397 个 ⇒ 差集 **14** 项 =
本批 4 条「待审查」+ 3 条「已推迟」+ 3 条「已合并」+ 1 条「已取代」+ 2 条「作废」。
⇒ 直接沿用会把**终态**文档也算成待审 ⇒ 恒返回 `rdd-planner`（又一个假信号）。
⇒ 必须引入**终态判定**（公共模块 `_lib/improvement_status.py`）。

**症状 4：roadmap 路径用旧口径。**

`_lib/recommender.py:249-255` 用 `roadmap_rel = "roadmap.md"`（项目根），而 v4 的 roadmap 在
`.rddf/roadmap.md`（本仓存在，8509 字节）。`_lib/cli/guide_cmd.py` 的面板同样查
`Path(project_root) / "roadmap.md"` ⇒ 面板恒显 `roadmap.md ❌ 缺失`；阶梯第 7 级若可达，
会以「无 roadmap.md → 进入架构定义」**误路由**到 `rdd-arch`。
⇒ 路径解析**已有单一真源**（`_lib/core/rddf_paths.py::resolve`），本稿复用而非新造；
并保留 `arch-handoff.roadmap_path`（老项目自定义路径）作为中间回退。

## What Changes

### 触发条件（可机判，逐档钉死）

| 档位 | 触发条件（信号） | 判据来源（单一真源，不另造） |
|---|---|---|
| `rdd-verifier` | 存在**已实现但未归档**的 change（tasks 全勾 + disk status ∈ {`in_worktree`, `completed`}） | 复用 `_lib/verifier/discovery.py::discover_eligible`（= `rddf rdd-verify` 的口径）。**已知边界**：该口径**不看 verdict cache** ⇒ 「已验收通过但未归档」的 change 仍会被推荐 —— 本稿**接受**该口径（与 `rddf rdd-verify --dry-run` 一致），不新增过滤 |
| `rdd-builder` | ① handoff `awaiting_builder` 非空（v4 权威信号，归档时剪枝）；② **已批准表中的 slug 对应的 change 尚未出现在 `openspec/changes/`（非 archive）** ⇒ 该提案正等着 builder P0 建 change；③ 存在 worktree 且任务未完成；④ 存在已提交待建 worktree 的 change | ① = `.planner-handoff.json::awaiting_builder`；② = 已批准表 slug 集合 ∖ `openspec/changes/*`（非 archive）目录名集合（**避免 improvement↔change 映射歧义**：按 slug 同名约定）；③④ = 现有 `:232-247` 三级 |
| `rdd-planner` | 存在**未审查提案**：`.rddf/improvements/*.md` 中 `classify_improvement_status(status)` ⇒ `is_terminal == False` **且** `label != "已推迟"`（deferred 已被显式推迟，不是下一步）**且** slug **不在** `improvement-approved.md` 已批准表 | 终态判定 = `_lib/dashboard/improvement_status.py::classify_improvement_status`（**既有单一真源**，不复制）；front-matter 读取 = `_lib/state_reader.py::read_improvement_entries`；已批准表 = `_lib/core/rddf_paths.py::approved_file` + 既有正则。**不**使用 `all_improvements - approved` 的字面差集（实测含 10 项终态文档）；**不**使用 `improvement-suggestions.md` 的行（避免两套判据） |
| `rdd-arch` | v4 口径下 roadmap 不存在 | 路径顺序：`.rddf/roadmap.md`（`rddf_paths.resolve`）→ `arch-handoff.roadmap_path` → `<root>/roadmap.md` → 缺失 |
| **兜底（空流水线）** | 四档均无信号（无待验收 / 无待执行 / 无待审提案 / roadmap 在位） | 返回 **`rdd-planner`**，reason 明写「当前无待验收、无待执行、无待审提案 ⇒ 回到 planner 起草下一批」——**不许静默返回一个与实际不符的档位** |

> 冲突裁决：`rdd-verifier` 优先于 `rdd-builder`（先验收再执行）——与 v4 流水线顺序一致。
> `reason` 文案**必须含命中的信号标识**（如「未审查提案 2 份」「awaiting_builder: fix-x」「worktree: <path>」
> 「已批准待建 change: fix-y」），使推荐**可对账**（不只给阶段名）。

### 具体动作

1. **新建 `_lib/improvement_status.py`**：
   - `TERMINAL_MARKERS`（终态标记元组）+ `is_terminal(status_value: str) -> bool`
     （**包含**判定，支持多段式值如 `已完成并归档（…） · 原记录：待审查`、`已实施**`）+ `is_pending_status(...)`；
   - 本仓终态样本核对：`已拆分并全部交付`（`fix-worktree-mode-integrity.md`）、`已回填`（`adr-0060-shape-contract-implementation.md`）、
     多段式 `已实施**`（`fix-improvement-frontmatter-field-pollution.md`）⇒ 均须命中。
2. `_lib/recommender.py`：
   - 引入 `_lib.improvement_status.is_terminal`；
   - 重排 v4 分支：`rdd-verifier` → `rdd-builder`（awaiting_builder / 已批准待建 change / worktree 三级）→ `rdd-planner`（未审查提案）→ `rdd-arch`（roadmap 缺失）；
   - **兜底**：四档信号全无 ⇒ 返回 `rdd-planner` + reason「无待验收、无待执行、无待审提案」；
   - roadmap 路径：`_lib/core/rddf_paths.py::resolve(project_root, "roadmap.md")` 优先，回退 `arch-handoff.roadmap_path` → `<root>/roadmap.md`；
   - 每档 `reason` 含信号标识。
3. `_lib/cli/guide_cmd.py`：状态面板的 roadmap 行显示**实际解析路径 + 存在与否**（不再硬编码 `roadmap.md`）。
4. 守卫测试（`tests/unit/`）：
   - 四档各一 **行为 fixture**（最小临时项目：v4 handoff + 相应信号）；
   - **可达性变异**：把 `:196-230` 改回短路 ⇒ pending fixture 必红；
   - 路径顺序 fixture：`.rddf/roadmap.md` / 仅 `arch-handoff.roadmap_path` / 仅 `<root>/roadmap.md` / 全无；
   - fail-open：无 `.rddf/improvements/`、approved 文件缺失、git 不可用 ⇒ 不抛栈且返回值写死。

## Acceptance

- [ ] **AC-1（rdd-verifier 档存在且可判）**：fixture「1 个已实现未归档 change（tasks 全勾 + status=in_worktree）」⇒ `scan_state` 返回 `("rdd-verifier", ...)`；且 `reason` 含该 change 名；注册描述 `_lib/cli/__init__.py:148` 的字符串包含 `rdd-verifier`
- [ ] **AC-2（rdd-planner 档可达 + 变异能红）**：fixture「v4 handoff + 1 份 `状态: 待审查` 的 improvement（不在已批准表）」⇒ 返回 `("rdd-planner", ...)`，`reason` 含「未审查提案」与份数；**变异**：把 `:196-230` 改回「planner-handoff 存在即 return rdd-builder」⇒ 本 fixture **必红**
- [ ] **AC-3（rdd-builder 档 · 四路信号）**：fixture「handoff `awaiting_builder` 非空」⇒ `("rdd-builder", ...)`，`reason` 含该条目名；fixture「已批准表含 slug `fix-x` 但 `openspec/changes/fix-x` 不存在」⇒ `rdd-builder` 且 `reason` 含「已批准待建 change: fix-x」；fixture「worktree 存在且任务未完成」⇒ 仍 `rdd-builder`（沿用现有三级判定）
- [ ] **AC-4（rdd-arch 档不误触 + 路径回退链）**：四组路径 fixture —— ① `.rddf/roadmap.md` 存在 ⇒ **不得**返回 `rdd-arch`；② 仅 `arch-handoff.roadmap_path` 存在 ⇒ **不得**返回 `rdd-arch`（该信号不得被淘汰）；③ 仅 `<root>/roadmap.md` 存在 ⇒ **不得**返回 `rdd-arch`；④ 三个都不存在 ⇒ 返回 `rdd-arch`
- [ ] **AC-4b（空流水线兜底 · 不说假话）**：四档信号全无的 fixture（无待验收 change / `awaiting_builder` 空 / 已批准 slug 均有对应 change / 无待审提案 / roadmap 在位）⇒ 返回 `rdd-planner` 且 `reason` 明写「无待验收、无待执行、无待审提案」；**禁止**返回任一与实际不符的档位
- [ ] **AC-5（guide 面板路径）**：`rddf guide` 面板的 roadmap 行**包含实际解析路径**（本仓为 `.rddf/roadmap.md`）且**不含** `❌ 缺失`
- [ ] **AC-6（本仓实测一致 · 三态）**：① 本批 4 份草稿**已批准但 change 未建** ⇒ `rddf guide` 返回 `rdd-builder`，`reason` 含「已批准待建 change」；② 4 份 change 建好后 ⇒ `rdd-builder`（`awaiting_builder` 路径）；③ 4 份 change 全部归档且无其它待办 ⇒ 走 AC-4b 的兜底（`rdd-planner`）；**归档前**（4 份仍为「待审查」）⇒ `rdd-planner`，`reason` 含「未审查提案 4」
- [ ] **AC-7（终态判定复用既有单一真源 · 可机判）**：① **不新增词表**：`_lib/improvement_status.py` 不存在，且 `TERMINAL_MARKERS` 元组在本仓**只有一处定义**（`grep` 计数断言，限 `_lib/` 内）；② 本仓样本全命中 `is_terminal=True`：`已完成并归档… · 原记录：待审查` / `已实施**` / `已落地` / `已拆分并全部交付` / `已取代` / `已合并` / `已拒绝` / `已作废`；③ `待审查` / `已批准` / `进行中` ⇒ `is_terminal=False`；④ `已推迟` ⇒ `is_terminal=False` 且 `label == "已推迟"` ⇒ **不计入待审**（deferred 单独可见）
- [ ] **AC-8（fail-open 边界）**：① 无 `.rddf/improvements/` 目录；② `improvement-approved.md` 缺失；③ `git` 不可用（`openspec_worktrees` 返回 `[]`）—— 三种情形下 `scan_state` **不抛栈**，且返回值与降级口径写死进测试断言
- [ ] **AC-9（worktree cwd 口径）**：linked worktree 下运行 `rddf guide` 时，状态根解析到**主仓**（`.planner-handoff.json` 在主仓），不因 cwd 变化而误判「无 handoff ⇒ rdd-planner」
- [ ] **AC-10（变异留证）**：AC-2 / AC-4 的变异各做一次，命令与前后输出写入 `.rddf/reviews/fix-v4-recommender-ladder-routing-verify.md`（可复现步骤：改哪一行 ⇒ 跑哪条命令 ⇒ 期望哪个 fixture 变红）
- [ ] **AC-11（门）**：`python3 -m pytest tests/unit/ -q` 绿 + `./test.sh --gates` 绿；改本 improvement 正文须同 commit 刷新语料快照（`git add` 后 `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`，再 `python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q` 绿）—— **本批 4 个 change 并行时由最后归档的那个统一刷新**（避免互相覆盖）

## Capabilities

- **MUST**：`rddf guide` 在 v4 项目里能推荐四档（`rdd-verifier` / `rdd-builder` / `rdd-planner` / `rdd-arch`），每档触发条件可机判。
- **MUST**：`reason` 必须含命中的信号标识 ⇒ 推荐**可对账**，不只给阶段名。
- **MUST**：v4 项目中「有未审查提案」时不再推荐 `rdd-builder`；终态文档不计入「待审」。
- **MUST**：roadmap 路径按 `_lib/core/rddf_paths.py::resolve` 解析（`.rddf/` 优先），并保留 `arch-handoff.roadmap_path` 回退。
- **MUST NOT**：不得新增第二处决策阶梯（ADR-0062 的「单一实现」断言必须仍绿）。
- **MUST NOT**：不得改动 ADR-0062 的决策内容；若必须改 ⇒ 停止实施并走 architect 轨。
- **MUST NOT**：不得新建或复制终态词表（必须复用 `_lib/dashboard/improvement_status.py::classify_improvement_status`）。

## Impact

- 触及：`_lib/recommender.py`（阶梯重排 + 路径回退）、`_lib/cli/guide_cmd.py`（面板）、
  `tests/unit/`（四档 fixture + 变异 + 边界）。**不新增产品模块**（终态判定复用既有实现）。
- 不受影响：`rddf monitor` / `rddf dashboard`（另一个 change）、`rddf status`、CI 工作流、openspec 产物、治理面。
- 风险：中 —— 推荐结果变化会影响用户的下一步动作；用「每档一条行为 fixture + 可达性变异 + fail-open 边界」钉死，
  且 `reason` 保留信号标识供对账。
- 关联：`fix-v4-phase-status-handoff-read`（同目标 objective 的另一个面，代码面不相交）；
  `fix-planner-handoff-objective-drift`（消费 handoff 的那侧）；**`fix-deferral-registration-noise` 与本 change 无依赖**
  （两者都复用 `_lib/dashboard/improvement_status.py`）⇒ 4 个 change 可全并行（见 objective §9.5）。
- 回滚：`_lib/recommender.py` + `_lib/cli/guide_cmd.py` + 测试 revert（无新增文件需清理）。
