---
优先级: P2
来源: 2026-12-14 CppHDL spoke 实测 —— 两个 active feature 片段（`feat-hierarchical-rtl-output`
  / `feat-hdl-logical-deprecation`）因「已登记 change 全 archived」或「无 tracked change」 ⇒ `feature_view`
  派生为 `done` 或干脆不出现 ⇒ doctor `roadmap-feature.iteration-drift` 2 条 CRITICAL；且 `feat-*`
  片段 id 不被 `derive_feature_name` 的 `feature-` 前缀识别。
阶段: phase-4
分类: bug-fix
类型: fix
主题: feature-management / feature_view
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-14 · planner 批次审查通过 + 修订（两处前缀副本同改 / 新增收敛路径判据）· metis 真审查 1 轮）"
roadmap_ref:
  project_id: 多方对称 + 回归 (P1-P3, 后续)
  phase: phase-4
---

**优先级**: P2 | **来源**: CppHDL spoke 反馈（2026-12-14） | **阶段**: phase-4 | **分类**: bug-fix | **类型**: fix

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 10 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M8-1 **根因 vs 症状** | 真正要的是「**诚实的 active feature 恒可见**」；草稿首选却是 doctor 降级（症状侧）。播种（根因侧）让 feature 恒可见 + `change_count=0` 自解释，降级 = 永久静默 | **采纳（路线收敛，但保留降级为首选）**：定案为「**`feat-` 前缀扩展 + doctor 分级降 INFO**」；**Rejected alternative**：「feature_view 播种」—— 会改 `rddf feature` 的派生契约与 `rollup_status` 的消费面（对外契约变更面更大）⇒ 否决；「文档钉死只许 `feature-`」—— 与产品自身 fragment 命名惯例（`feat-*`）冲突 ⇒ 否决 |
| M8-2 **前缀要改两处（草稿像单点）** | `_FEATURE_PREFIX_RE` 有**两份副本**：`_lib/iteration/store.py:555` 与 `skills/feature/scripts/feature_view.py:23`（后者注释明写「Mirror iteration._FEATURE_PREFIX_RE … self-contained」），且 `feature_view.py:26-34` 的 `_is_ungrouped` 用同一正则决定 `__ungrouped__` 分桶 ⇒ 只改一处 ⇒ doctor（读 `feature_view`）行为**不变** | **采纳**：What Changes 写死「**两个文件同改**」，并加一条**两处一致**断言 |
| M8-3 **AC-1 对两条实现都绿** | 「零 CRITICAL（降 INFO 或播种均满足）」= 不判别的 AC；INFO 是否出现这个唯一可观测差异没被断言 | **采纳**：AC-1 改为「finding **存在**且 `severity is Severity.INFO`、category 仍是 `roadmap-feature.iteration-drift`」 |
| M8-4 **缺「修后真实仓如何收敛」的 AC（最关键）** | doctor 读的是 `iteration.json` 里**已落盘**的 `feature_view`（`roadmap_feature_check.py:163-174`），而 feature_view **只在写入时重算** ⇒ **改代码不会自动修好 spoke**（它仍带着旧的 feature_view） | **采纳**：新增 **AC-4（收敛路径）**：临时仓写入旧 `feature_view`（不含该 feat）⇒ doctor 仍报；跑一次 `rddf feature` 重算后 ⇒ 降为 INFO / 消失。**这条决定改动对真实 spoke 是否有效** |
| M8-5 **边界** | `iteration.json` 缺失 / 无 `feature_view` 键 ⇒ 现 `return []`（`:164`），「零 change」与「state 没写」不可区分；fragment 状态取值超出 `active/done/archived`（如 `paused`）⇒ Check 1 只收 `active` | **采纳**：写入 design 的边界清单（保持 `return []` 的现状语义，但要在 design 里写明「本提案不区分这两种情况」） |
| M8-6 **迁移时机** | 扩展前缀后，change 名恰等于 fragment id（`feat-x`）会从 `__ungrouped__` 迁出；`iteration.json` 里历史 `__ungrouped__` 键由 Check 3 显式跳过（`:237`）⇒ 安全 | **采纳**：写入 design（迁移在 `rddf feature` 重算时发生；历史 `__ungrouped__` 键由 Check 3 跳过，安全） |

## 背景与问题（Why）

`feature_view` 由 `iteration.json.changes` **纯派生**（`skills/feature/scripts/feature_view.py`）：
分组键来自 `_lib/iteration/store.py::derive_feature_name`（`:555-568`）——
① change 的 `parent_feature` ② 名字前缀 `feature-<name>`（正则
`^(feature-[a-z0-9]+)(-[a-z0-9-]+)?$`，`feature_view.py:23`）③ 回落到 change 名。

由此三个可复现缺陷：
1. **零 change 的 active feature 无法表示**：`skills/rdd-doctor/scripts/checks/roadmap_feature_check.py:191`
   对「active 片段不在 `feature_view`」报 **CRITICAL**；但 feature_view 只能从 change 派生
   ⇒ 一个尚无 tracked change 的 active feature（未来工作 / 日历锁，如 deprecation 移除）**永远**清不掉，
   除非伪造一个 change。
2. **`feat-` 前缀不被识别**：片段 id 惯用 `feat-*`，而前缀派生只认 `feature-*`
   ⇒ 不靠显式 `parent_feature` 就落 `__ungrouped__`。
3. 全部 change 已 archived 但 feature 仍 active（还有未完子项）时，rollup=`done` 与 fragment=`active`
   冲突 ⇒ 一条 WARNING，且无诚实的收敛路径。

## 变更内容（What Changes）

- **doctor 分级**（主选）：`roadmap-feature.iteration-drift` 的 Check 1 在「该片段**无任何** tracked
  change」时降为 **INFO**（hint：未来工作请立项 / 或标 completed），仅当「片段曾有/已有 change
  但 feature_view 缺失或陈旧」才 CRITICAL（真正的 drift）。
  - **Rejected alternative**：「feature_view 播种」—— 会改 `rddf feature` 的派生契约与 `rollup_status` 的消费面（对外契约变更面更大），而本提案要解决的是**诊断分级**问题 ⇒ 否决。
  - **Rejected alternative**：「文档钉死只许 `feature-` 前缀」—— 与产品**自身**的 fragment 命名惯例（`feat-*`，见 `rddf roadmap add-feature` 与 `roadmap_feature_check.py:116` 的索引正则）冲突 ⇒ 否决。
- **`feat-` 前缀扩展（必须两个文件同改）**：`_FEATURE_PREFIX_RE` 有**两份副本** ——
  `_lib/iteration/store.py:555`（`derive_feature_name` 用）与 `skills/feature/scripts/feature_view.py:23`
  （后者注释明写「Mirror iteration._FEATURE_PREFIX_RE … self-contained」）⇒ **只改一处 doctor 行为不变**；
  且 `feature_view.py:26-34` 的 `_is_ungrouped` 用同一正则决定 `__ungrouped__` 分桶 ⇒ 扩展前缀会连带改变分桶。
  ⇒ 两处**同改** + 一条「两处一致」断言。

## 验收标准（Acceptance）

- [ ] **AC-1（分级，可判别）** active 片段 + 零 change 的 spoke：`roadmap-feature` 的 finding **存在**且 `severity is Severity.INFO`，category 仍是 `roadmap-feature.iteration-drift`（⚠ 原 AC 写「零 CRITICAL（降 INFO 或播种均满足）」= 对两条实现都不判别）。
- [ ] **AC-2（真 drift 不降级）** 「片段有 change 但 feature_view 陈旧」仍 CRITICAL（判别力：不能把真 drift 一起降级）。
- [ ] **AC-3（`feat-` 前缀 + 两处一致）** ① change 名 `feat-hierarchical-rtl-output` 能被正确分组；② 同一 change 名在 `iteration.store.derive_feature_name` 与 `feature.scripts.feature_view.group_changes_by_feature` 给出**同一个 key**（两副本一致断言）。
- [ ] **AC-4（收敛路径 —— 最关键）** 临时仓写入**旧** `feature_view`（不含该 feat）⇒ doctor **仍报**；跑一次 `rddf feature` **重算**后 ⇒ finding 降为 INFO / 消失。⚠ doctor 读的是 `iteration.json` 里**已落盘**的 `feature_view`（`roadmap_feature_check.py:163-174`），feature_view 只在写入时重算 ⇒ **没有这条 AC，改代码不会自动修好真实 spoke**。
- [ ] **AC-5（全 archived + active 混合态）** 不再产生不可收敛的 WARNING（有明确处置文案）。

## 影响与边界（Impact / Out of Scope）

- 是否**伪造 change** 来消警：明确**禁止**（本提案动机之一就是「诚实无法收敛」）。
- 不改 `rollup_status` 的优先级链；只新增「零 change 片段」的处理与 doctor 分级。
- **边界（2026-12-14 planner 复核 / metis M8-5 / M8-6，写入 design）**：① `iteration.json` 缺失或无 `feature_view` 键 ⇒ 现 `return []`（`:164`），「零 change」与「state 没写」**不可区分** ⇒ 本提案**不**区分这两种情况（保持现状语义）；② fragment 状态取值超出 `active/done/archived`（如 `paused`）⇒ Check 1 只收 `active`；③ 前缀扩展后 change 名恰等于 fragment id 会从 `__ungrouped__` 迁出，迁移发生在 `rddf feature` 重算时，历史 `__ungrouped__` 键由 Check 3 显式跳过（`:237`）⇒ 安全。
