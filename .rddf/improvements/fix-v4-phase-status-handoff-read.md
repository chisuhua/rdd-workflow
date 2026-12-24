---
优先级: P0
priority: P0
来源: "2026-12-24 实测（master 5655c2ad）：objective-v4-state-surface-consistency §1 症状 3/4 —— `rddf dashboard` 显示 `[ ] Plan not started` + `[ ] Ship waiting on plan`，`rddf monitor` 显示 `⏳ plan not done`，ADR 计数显示 31（磁盘实为 68）"
阶段: phase-2
分类: 架构治理
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-24 归档） · 原记录：已批准（2026-12-24 · planner 审查通过 + 修订（metis 1 轮全采纳 11 条：期望 token 改双渲染模式 / v4 损坏不回退 v3（kind=corrupt）/ ADR 计数统一走 adr_catalog.discover_adr_files 且 monitor 一并修 / validate 不造「可选」语义 / 结构断言按文件限定 / 保住 planner_complete_at 事件时间）· metis 真审查 1 轮）"
生成时间: 2026-12-24
主题: 阶段步骤化执行
依赖: ADR-0025（v4 阶段划分 —— `.planner-handoff.json` 是 v4 阶段真源）、ADR-0057（ADR 计数口径由 `adr_catalog.discover_adr_files` 承担）
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# fix-v4-phase-status-handoff-read

**主题**: 阶段步骤化执行

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 4 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **AC-1 期望 token 不存在**：plain 渲染器产出 `[$] Plan  done`（`renderer.py:738`），terminal 渲染器产出 `💼 Plan  done`（`:368`）⇒ 没有 `[v] Plan  done` | **采纳**：AC-1 改为**双渲染模式断言**（plain `[$] Plan  done` / terminal `💼 Plan  done`）+ 两者都不含 `not started` / `Ship waiting on plan` + `mode="json"` 字段断言 |
| M-2 **「v4 损坏 ⇒ 回退 v3」与 recommender 口径冲突**（`recommender.py:172-177` 把「handoff 存在但损坏」判为「planner 未完成 ⇒ rdd-planner」） | **采纳**：新增 `kind="corrupt"`，**不回退 v3**；面板显示「plan 状态未知（handoff 损坏）」⇒ 与 recommender 同向（异常显式，不静默换源） |
| M-3 **ADR 计数「与 doctor 同源」写成 glob 不准确**：真正单一发现函数是 `_lib/adr_catalog.py:39 discover_adr_files`（支持 `adr-*.md` 回退与自定义 pattern，doctor arch-audit 与 adr_catalog 共用） | **采纳**：ADR 计数统一调 `discover_adr_files`，不自写 glob；AC 断言改为「== `discover_adr_files` 返回的 files 长度」 |
| M-4 **monitor 的 `31 ADRs` 未纳入范围**（`monitor_cmd.py:198-201` 同样读 `arch.adr_count`） | **采纳**：并入本 change 的 In Scope（同一口径，一次改齐）；AC-3 同时覆盖 dashboard 与 monitor |
| M-5 **validate 的「可选（`-`）」无对应语义**：`_lib/cli/validate_cmd.py:93-96` 对所有缺失项都打印 `−`（U+2212），无 required/optional 概念，命令恒返回 0 | **采纳**：AC 改为「输出中出现 `.rddf/state/.planner-handoff.json` 行」；**不**断言「可选」；并在正文写明「validate 恒 0 ⇒ 缺失不可通过退出码体现」 |
| M-6 **AC-6 结构断言（全仓 grep）脆弱**：会误命中 `_lib/recommender.py:146-160` 与 `_lib/planner_handoff.py:92` | **采纳**：断言**按文件限定**（只查 `_lib/state_reader.py` 内该选择逻辑的实现处数 = 1），不要求全仓唯一 |
| M-7 **缺「v4 与 v3 同时存在」的优先级断言**、**缺 corrupt 行为断言**、**缺 `awaiting_builder` 缺失/非 list 的兜底断言**、**缺 `planner_complete_at` 缺失（老 v1.0 handoff）的行为断言** | **采纳**：全部补入 AC-4 / AC-5 / AC-6 |
| M-8 **`planner_complete_at` 是事件时间，必须保住语义**（隐藏意图 D2：时间线可信） | **采纳**：Plan 行的完成时间**必须**显示 v4 handoff 的 `planner_complete_at`；AC 断言其值等于 fixture 里的原值（不得被刷新成 now） |
| M-9 **`dashboard --plain` 在非 tty 自动降级** ⇒ CI 断言可能读到 plain 文案 | **采纳**：AC 显式指定渲染模式（调用 `renderer.render(..., mode=...)`），不依赖 tty 探测 |
| M-10 **「回滚：四处 revert」等模板话属 slop** | **采纳**：Impact 段压缩为实际影响面（4 文件 + 测试），删去套话 |
| M-11 **候选方案表模板感** | **采纳**：保留三案对比（各有实质取舍），但删去重复句式 |

## 架构依据

- **ADR-0025**（v4 阶段划分）：v4 的阶段真源是 `.rddf/state/.planner-handoff.json`（schema `planner-handoff-v1`，
  字段 `proposals_ready` / `proposals_approved_count` / `features_active` / `awaiting_builder` /
  `recommended_route` / `current_sprint` / `active_objectives` / `planner_complete_at`）；
  v3 的 `.plan-handoff.json`（字段 `active_changes` / `committed_changes`）**只作回退**。
- **`_lib/state_reader.py`** 已有两个 reader：`read_plan_handoff`（v3，`:109`）与 `read_planner_handoff`（v4，`:126`）
  ⇒ 本稿**不新建读取层**，只补一个「有效阶段 handoff」选择器并让消费方统一走它。
- **ADR-0057** / **`_lib/adr_catalog.py:39 discover_adr_files`**：ADR 文件发现的**单一实现**
  （doctor arch-audit 与 adr_catalog 共用；支持 `ADR-*.md` → `adr-*.md` 回退与 handoff 自定义 `adr_dir`/`adr_pattern`）
  ⇒ 面板的 ADR 计数**改为调用它**，不维护第二份计数逻辑。
- **隐藏意图（时间线可信）**：`planner_complete_at` 是**事件时间**（planner 何时完成），必须原样展示，
  不得被「刷新」成 now（与 C4 的 `refresh-handoff` 语义对齐）。

## 范围

**In Scope**:

- `_lib/state_reader.py`：新增「有效阶段 handoff」访问器 `read_effective_stage_handoff(project_root) -> tuple[Optional[dict], str]`，
  `kind ∈ {v4, v3, corrupt, none}`：
  - v4 `.planner-handoff.json` 存在且可解析 ⇒ `(data, "v4")`；
  - v4 存在但 **JSON 损坏** ⇒ `(None, "corrupt")`（**不回退 v3**，与 recommender「视为 planner 未完成」同向）；
  - 否则 v3 `.plan-handoff.json` 可解析 ⇒ `(data, "v3")`；v3 损坏 ⇒ `(None, "corrupt")`；都无 ⇒ `(None, "none")`；
- `_lib/dashboard/__init__.py:363-374`（Plan 段数据采集）与 `_lib/dashboard/renderer.py:368/384/394`（Plan / Ship 行渲染）：
  改读有效阶段 handoff；v4 口径下 `plan_complete_at = data["planner_complete_at"]`（**事件时间，原样**）、
  `active_changes = len(data.get("awaiting_builder") or [])`、`committed_changes = data.get("awaiting_builder") or []`
  （语义映射：v4 的 awaiting_builder ≈ v3 的 committed_changes）；
- `_lib/dashboard/renderer.py:361/733` 与 `_lib/cli/monitor_cmd.py:198-201` 的 **ADR 计数**：改为调用
  `_lib/adr_catalog.py::discover_adr_files`（**一次改齐 dashboard + monitor 两处**），不再读 `.arch-handoff.json` 的 `adr_count` 快照；
- `_lib/cli/monitor_cmd.py:203-211`（Phase Status 面板）：同上，改读有效阶段 handoff；
- `_lib/cli/validate_cmd.py:91` 的状态文件清单：补 `.rddf/state/.planner-handoff.json`（v3 项保留列出）；
- 守卫测试（dashboard 双渲染模式 + json 模式 / monitor 面板 / ADR 计数派生 / v4-v3 优先级 / corrupt 行为 /
  `awaiting_builder` 缺失兜底 / `planner_complete_at` 缺失的老 v1.0 行为 / validate 清单）。

**Out of Scope**:

- 不改 `.arch-handoff.json` / `.planner-handoff.json` 的**写入**侧（写入侧问题属 change `fix-planner-handoff-objective-drift`）；
- 不改 `rddf guide` 的推荐阶梯（属 change `fix-v4-recommender-ladder-routing`）；
- 不改 `rddf status` 的 pending 推导（已 disk 推导，Mode A）；
- 不改 `iteration.json` 的 schema、不改 openspec 产物；
- **不改 `rddf validate` 的退出码语义**（当前恒 0，`:11`）—— 缺失项无法用退出码体现，本稿只补清单项；
- 不动治理面（`~/.config/opencode/**`）。

## Why

**症状 3：dashboard / monitor 的阶段面板只读 v3 handoff。**

本仓 v4 流水线只写 `.rddf/state/.planner-handoff.json`（`skills/rdd-planner/scripts/planner_stage_exit.sh`
经 `_lib/planner_handoff.py::write_planner_handoff` 写入）；`.rddf/state/.plan-handoff.json` **不存在**
（实测 `ls` ⇒ No such file）。但两个用户入口仍只读 v3：

- `_lib/cli/monitor_cmd.py:203-205`：`plan = read_plan_handoff(project_root)` → `None` ⇒ 打印
  `⏳ plan not done (no .plan-handoff.json)`；
- `_lib/dashboard/__init__.py:363-374`：`read_plan_handoff` → `None` ⇒ `PlanInfo` 全空 ⇒
  `_lib/dashboard/renderer.py:384` 渲染 `⏳ Plan  not started`、`:394` 渲染 `⏳ Ship waiting on plan`。

实测（2026-12-24，同一时刻）：

```
$ rddf dashboard
| 1. Workflow Phase
|   [v] Arch  complete  (2026-08-15T16:40:59.312736+00:00)
|          ADRs: 31
|          Phase: v2.0 (已完成)
|   [ ] Plan  not started
|   [ ] Ship waiting on plan
$ rddf monitor
── Phase Status ──
✅ arch done (31 ADRs)
⏳ plan not done (no .plan-handoff.json)
```

⇒ 同期（2026-12-22 ~ 2026-12-23）本仓刚走完 3 个 change 的**完整 v4 流水线**并归档
（`fix-coverage-file-env-export-lost` / `fix-worktree-coverage-baseline-false-red` /
`add-delegate-session-leak-visibility`，`.planner-handoff.json` 的 `planner_complete_at` = 2026-12-22T16:55:34Z），
面板却显示「plan 尚未开始 / ship 等 plan」。**这是最典型的静默失效**：面板不报错、不报警，只是说假话。

**症状 4：ADR 计数取自陈旧快照。**

`.rddf/state/.arch-handoff.json:3` 的 `adr_count: 31` 停留在 2026-08-15；磁盘实为 68 个 ADR
（doctor arch-audit 实测：`68 ADRs (latest: ADR-0068, superseded: 5)`）⇒ dashboard 显示 `ADRs: 31`。
`.arch-handoff.json` 是 **runtime 状态**（`.rddf/state/` 整体 gitignored），**回填它只会再次陈旧**
⇒ 面板的 ADR 计数应**由磁盘派生**，与 doctor 同源（`_lib/adr_catalog.py::discover_adr_files`）。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **(A) `state_reader` 提供「有效阶段 handoff」访问器，消费方统一走它** | 一个函数返回 `(data, kind)`，kind 区分 v4 / v3 / corrupt / none；三个消费方只处理 kind 差异 | **推荐**：`state_reader` 已是本仓的状态读取面，扩展它不新增层；corrupt 显式暴露，不静默换源 |
| (B) 消费方各自判断 v4/v3 | dashboard、monitor、validate 各自写「先 v4 后 v3」 | 拒绝：三处各写一份 = 第三套判据 |
| (C) 把 v3 文件补写出来（让 v4 也写 `.plan-handoff.json`） | 维持旧消费方不变 | 拒绝：**制造第二份真源** ⇒ 漂移必然回来（与 objective §5 反例一致） |

**推荐 (A)**。

### 具体动作

1. `_lib/state_reader.py`：新增 `read_effective_stage_handoff(project_root) -> tuple[Optional[dict], str]`
   （kind = `v4` / `v3` / `corrupt` / `none`；**corrupt 不回退 v3**）。
2. `_lib/dashboard/__init__.py:363-374`：
   - 改用有效阶段 handoff；v4 口径下 `PlanInfo.plan_complete_at = data["planner_complete_at"]`（**事件时间，原样**）、
     `active_changes = len(data.get("awaiting_builder") or [])`（缺失/非 list ⇒ 0）、`committed_changes = data.get("awaiting_builder") or []`；
   - v3 口径下沿用现有字段映射（`active_changes` / `committed_changes`）；
   - `kind == "corrupt"` ⇒ 渲染「plan 状态未知（handoff 损坏）」，**不**渲染 `not started`（避免又说假话）。
3. `_lib/dashboard/renderer.py:361/733` + `_lib/cli/monitor_cmd.py:198-201`：
   ADR 计数改为 `_lib/adr_catalog.discover_adr_files(project_root)` 的返回长度（**不自写 glob**）；
   `Arch complete` 行的时间戳仍取自 arch-handoff（那是**事件时间**，不会陈旧）。
4. `_lib/cli/monitor_cmd.py:203-211`：Phase Status 面板改用同一访问器；
   v4 时打印 `✅ plan done (<planner_complete_at>)`；corrupt 时打印 `⚠️ plan handoff 损坏`。
5. `_lib/cli/validate_cmd.py:91`：状态文件清单补 `.rddf/state/.planner-handoff.json`。
6. 守卫测试（`tests/unit/`）：
   - v4 fixture（有 planner-handoff、无 plan-handoff）⇒ plain 渲染含 `[$] Plan  done`、terminal 含 `💼 Plan  done`，
     **不含** `not started` / `Ship waiting on plan`；json 模式含 `plan_complete_at` / `active_changes`；
   - v3 fixture（只有 plan-handoff）⇒ 旧行为不变（回归保护）；
   - v4 + v3 同时存在 ⇒ **v4 赢**；
   - v4 文件存在但 JSON 损坏 ⇒ kind = `corrupt`，**不回退 v3**，面板不显示 `not started`；
   - 老 v1.0 handoff（无 `planner_complete_at`）⇒ 显示 `not started`（事件时间缺失 ⇒ 不假装完成）；
   - ADR 计数：把 `.arch-handoff.json` 的 `adr_count` 改成任意值 ⇒ 面板显示值不变（证明不再读快照）；
   - validate 清单含 `.planner-handoff.json`。

## Acceptance

- [ ] **AC-1（dashboard 说真话 · 双渲染模式）**：`renderer.render(..., mode="plain")` 输出含 `[$] Plan  done`（且含 `planner_complete_at` 的**原值**）；
      `mode="terminal"` 输出含 `💼 Plan  done`；**两者都不含** `not started` / `Ship waiting on plan`；`mode="json"` 的 `plan` 段含 `plan_complete_at` 与 `active_changes`
- [ ] **AC-2（monitor 说真话）**：本仓 `rddf monitor` 的 Phase Status 段含 `plan done` 且**不含** `plan not done`
- [ ] **AC-3（ADR 计数磁盘派生 · dashboard + monitor）**：两处显示的 ADR 数 == `_lib/adr_catalog.discover_adr_files(project_root)` 返回的 files 长度；
      把 `.arch-handoff.json` 的 `adr_count` 改成 `1` 后重跑，两处显示值**不变**
- [ ] **AC-4（v4 优先 / corrupt 显式）**：① v4 与 v3 同时存在 ⇒ 取 v4；② v4 文件存在但 JSON 损坏 ⇒ `kind == "corrupt"`、**不回退 v3**、面板**不**显示 `not started`；③ 两者皆无 ⇒ `kind == "none"`、显示 `not started`、**不抛栈**
- [ ] **AC-5（v3 回退不回归 + 兜底）**：只有 `.plan-handoff.json` 的 fixture ⇒ 行为与改动前一致；`awaiting_builder` 缺失或非 list ⇒ `active_changes == 0` 且不抛栈
- [ ] **AC-6（老 handoff 事件时间缺失）**：v1.0 handoff（无 `planner_complete_at`）⇒ 显示 `not started`（**不**假装完成），且不抛栈
- [ ] **AC-7（单一判据守卫 · 按文件限定）**：`_lib/state_reader.py` 内「v4 优先 / v3 回退」的实现处数 == 1（断言限定在该文件，不要求全仓唯一）；dashboard / monitor / validate 三处均调用它
- [ ] **AC-8（validate 清单）**：`rddf validate` 输出中出现 `.rddf/state/.planner-handoff.json` 行（**不断言退出码** —— validate 当前恒返回 0）
- [ ] **AC-9（守卫能红）**：把访问器改回只读 v3 ⇒ AC-1 必红；把 ADR 计数改回读 `adr_count` ⇒ AC-3 必红（两处各做一次变异验证，命令与输出写入 `.rddf/reviews/fix-v4-phase-status-handoff-read-verify.md`）
- [ ] **AC-10（门）**：`python3 -m pytest tests/unit/ -q` 绿 + `./test.sh --gates` 绿；改本 improvement 正文须同 commit 刷新语料快照（`git add` 后 `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`，再 `python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q` 绿）—— **本批 4 个 change 并行时由最后归档的那个统一刷新**

## Capabilities

- **MUST**：`rddf dashboard` / `rddf monitor` 在 v4 项目里显示 planner 已完成，且**显示事件时间**（`planner_complete_at` 原值）。
- **MUST**：handoff 损坏时**显式**显示「状态未知」，不静默换源、也不显示 `not started`。
- **MUST**：面板的 ADR 计数由 `_lib/adr_catalog.discover_adr_files` 派生（dashboard 与 monitor 同一口径）。
- **MUST**：「v4 优先 / v3 回退 / corrupt 显式」的选择只在 `_lib/state_reader.py` **一处**实现。
- **MUST NOT**：不得为了迁就旧消费方而**补写** `.plan-handoff.json`（制造第二份真源）。
- **MUST NOT**：不得把 `planner_complete_at` 刷新成 now（它是事件时间，不是读取时间）。

## Impact

- 触及：`_lib/state_reader.py`（新增访问器）、`_lib/dashboard/__init__.py`（Plan 段采集）、
  `_lib/dashboard/renderer.py`（Plan / Ship / ADR 计数渲染）、`_lib/cli/monitor_cmd.py`（Phase Status + ADR 计数）、
  `_lib/cli/validate_cmd.py`（状态文件清单）、`tests/unit/`。
- 不受影响：`rddf guide`（另一个 change）、handoff 写入侧、CI 工作流、openspec 产物、治理面。
- 风险：中 —— 面板文案变化会影响用户既有预期（尤其 v3 项目）；用 v3 fixture 回归 + v4 fixture 双覆盖钉死；
  corrupt 态是新文案（此前无此态），需在 review 里说明。
- 关联：`fix-v4-recommender-ladder-routing`（同目标 objective 的另一个面，代码面不相交）；
  `fix-planner-handoff-objective-drift`（写入侧）。
- 回滚：`_lib/state_reader.py` + dashboard + monitor + validate 四处 revert（互相独立，同批回滚更稳）。
