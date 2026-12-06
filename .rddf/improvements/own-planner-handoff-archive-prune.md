---
优先级: P2
来源: 2026-12-03 change `align-rddf-session-delegate-identity` 归档后实测 `.rddf/state/.planner-handoff.json`
阶段: phase-2
分类: core-impl
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-06 归档） · 原记录：已批准（2026-12-06 · 所有权裁决已定：归档侧统一剪 + planner 写入侧一次性自愈，读取侧不过滤 · 用户批准实施）"
主题: 编排能力完善
依赖: ADR-0043
roadmap_ref:
  project_id: 编排能力完善
  phase: phase-2
---

**优先级**: P2 | **来源**: 2026-12-03 归档后状态实测 | **阶段**: phase-2 | **分类**: core-impl | **类型**: bugfix

**主题**: 编排能力完善

**delta**: modified agent-interface-contracts

**语义要求**: stage-recommendation-reads-v4-handoffs | 系统 SHALL 继续以 `.rddf/state/.planner-handoff.json` 作为阶段推荐的权威来源，但该文件 MUST NOT 把**已归档**的 change 报告为可立项/待实施：change 进入 `archived` 终态后，其条目 MUST 由归档侧统一从 `proposals_ready` 与 `awaiting_builder` 两份列表中移除（**裁决：归档侧剪 + planner 写入侧一次性自愈；读取侧不过滤** ⇒ 判据只有「archived 状态」一处，不出现两处各清一半）。 | 归档后仍查询推荐 | 某 change 已在 `iteration.json` 标为 `archived`，且其名字仍留在 `.planner-handoff.json::proposals_ready` | `rddf guide` / 推荐器输出 MUST NOT 把该 change 当作待立项候选；AND 该条目在下一次 planner 写入时 SHALL 被清除（MUST NOT 出现「两个写入者各清一半」）

## metis 结论（planner 阶段固定审查者，批量 1 轮 · 覆盖本批 6 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| P2-2 隐藏意图 | 实质不是「顺手加剪枝」，而是「`.planner-handoff.json` 作为 P0 入口判据的**单一真源**地位」⇒ `proposals_ready` 的**写入者所有权**必须先裁决 | **采纳**：本稿首要交付物=所有权裁决（谁负责清），加剪枝只是其实现 |
| P2-2 歧义 | 两选项未选定：归档侧剪 vs `rddf planner sync --apply` 负责 + 归档后校验 | **采纳并给出定案要求**：AC-1 强制在实施前先定一侧；本稿推荐「归档侧剪 + planner 写入时二次过滤」，但结论由裁决记录决定 |
| P2-2 歧义 | 「归档后校验」的落点未定义 | **采纳**：定义落点为 bats 状态断言（AC-3），不新增 doctor category（与 P2-3 的「机械判据降级为 lint」同一取向） |
| P2-2 拆分 | 症状 A（3 行引号 + 误导日志）与本裁决（所有权决策）合在一稿 ⇒ 小修复被设计讨论阻塞；建议 A 拆出走 rdd-quick | **采纳**：已拆为独立提案 `fix-archive-prune-log-escape` |
| P2-2 边界 | `prune_awaiting_builder` 已成功执行，NameError 只坏在之后的 print ⇒ **剪枝当前是生效的**；「状态本来就正确」不能作为区分性 AC | **采纳**：本稿的判据落在 `proposals_ready` 的**状态**（确实残留），不依赖日志 |
| P2-2 边界 | `planner_handoff.py` 头部已声明 write/read 无 FileLock 的 KNOWN LIMITATION；prune 的 `os.replace` 与并发写入的交互需承认 | **采纳**：写进 Impact 风险段 —— 本稿 MUST NOT 恶化该限制（不新增第三个并发写入者），也不假装已解决 |
| P2-2 事实纠正（2026-12-06 实施前） | `**语义要求**` 里的 requirement 名 `stage-recommendation-source-of-truth` **在活规范里不存在** ⇒ P0 的 delta 生成器按 D3 契约 fail-loud（`MODIFIED 目标 requirement 不存在`）拒绝生成 | **已修正**：requirement 名改为活规范真实项 `stage-recommendation-reads-v4-handoffs`（`openspec/specs/agent-interface-contracts/spec.md:8`）；同时按已定裁决把 body 的括号口径从「读取侧过滤」改为「归档侧剪 + 写入侧一次性自愈、读取侧不过滤」 |
| P2-2 边界 | `proposals_ready` 条目与 change 名的匹配规则（大小写/别名）未定义 | **采纳**：AC-4 定死「精确串匹配 change 名」，不引入模糊匹配 |
| P2-2 缺 AC | 缺幂等 AC（重复归档不报错）；缺状态断言落点 | **采纳**：AC-5 幂等、AC-3 状态断言 |

## 架构依据

- `.rddf/state/.planner-handoff.json` 是 v4 的 stage 交接权威源，`openspec/specs/agent-interface-contracts/spec.md` 明文规定阶段推荐 MUST 由该文件派生。
- 归档侧的清理只覆盖一个列表：`prune_awaiting_builder` 只处理 `awaiting_builder`；`proposals_ready` **无任何清理路径**（`_lib/planner_handoff.py` 全文只有写入时整体赋值）。
- 实测：本 change 归档完成后（`iteration.json` 已 `archived`），`.planner-handoff.json::proposals_ready` 仍为 `["fix-worktree-mode-integrity", "align-rddf-session-delegate-identity"]`。
- 后果直接落在**推荐器**上：`rddf guide` / `rddf monitor` 依 spec 从该文件派生建议 ⇒ 已归档的 change 继续被当作「可立项候选」，诱导对同一 change 重跑 P0。这正是 `prune_planner_handoff_awaiting` 函数注释里想防的失效（「归档后仍留在名单里，会诱导对已归档的 change 重跑 P0」），只是它只防了名单的一半。

## 范围

- **In Scope**
  - 裁决 `proposals_ready` 的清理责任方（归档侧 / planner 写入侧 / 读取侧过滤），并把裁决写进本文件的 What Changes（实施前必须先定，不得实现期再猜）。
  - 按裁决落地：归档路径剪枝或写入侧过滤，二者之一，**且只允许一处实现**（防第二套判定标准）。
  - 状态断言测试（bats 集成）。
  - 与既有 `awaiting_builder` 剪枝的关系说明（不改其行为，只保证同一 change 不会一处被清、一处遗留）。
- **Out Scope**
  - 不改 `.planner-handoff.json` 的 schema（不新增字段、不改键名）。
  - 不引入并发写锁（`planner_handoff.py` 的 KNOWN LIMITATION 在本稿只声明、不解决）。
  - 不动 `improvement-suggestions.md` / `improvement-approved.md` 的生命周期（那是提案池侧，另一套机制）。
  - 不修 `prune_planner_handoff_awaiting` 的引号/日志问题（已拆至 `fix-archive-prune-log-escape`）。

## Why

- 「归档后状态面是否可信」目前只靠一个只清一半列表的函数维持 ⇒ 权威源与真实状态背离，而**背离对使用者不可见**（`rddf guide` 不会说「这条其实归档过了」）。
- 本 change 的归档就是活案例：推荐器侧仍能看到它。这不是假设风险，是当下状态。
- 所有权不裁决就动手，会得到两处「都在清但都不保证清干净」的实现 —— 正是本仓反复出现的第二套判定标准问题。

## What Changes

- **【裁决 · 2026-12-06 已确定，实施 PR 引用本段原文】** 归档成功后由 `archive_change` 统一剪 `proposals_ready` + `awaiting_builder`（**仓内只有这一处**实现 `proposals_ready` 清理逻辑）；planner 写入侧只做**一次性自愈**（写入时过滤掉已 `archived` 的条目）；**读取侧不加过滤** ⇒ 判据仍只有「archived 状态」一处，不出现第二套判定标准。
  - 裁决人：用户（2026-12-06 交互裁决，选项「走完整 rdd-builder + 按推荐裁决」）
  - 被否方案：① 只在读取侧过滤（`rddf guide` 输出前过滤）—— 判据落在**读取方**，任何第二个读取方都要重复实现 ⇒ 第二套判定标准；② planner 写入侧独占清理 —— 归档侧剪枝缺失，归档后仍留条目，推荐器继续误列（当前实测形态）。
- `_lib/planner_handoff.py`：新增/扩展 prune 能力覆盖 `proposals_ready`（与 `awaiting_builder` 同一函数、同一份原子写）。
- `_lib/archive.sh::prune_planner_handoff_awaiting`（或其调用点）：按裁决接线（两份名单在同一处剪）。
- `_lib/planner_handoff.py::write_planner_handoff`：写入侧一次性自愈（过滤已 `archived` 条目）—— **不新增第三个写入者**（仍是 planner_handoff.py 一个写入口）。
- 新增 bats：归档后两份列表均不含该 change；重复归档不报错。

## Acceptance

- [ ] **AC-1** 裁决先落地：本文件 What Changes 中记录的方案在实施 PR 之前已确定（PR 描述引用裁决原文），且仓内**只有一处**实现 `proposals_ready` 的清理逻辑（`grep` 可判：清理函数唯一）。
- [ ] **AC-2** 归档一个仍在 `proposals_ready` 中的 change 后，`.planner-handoff.json::proposals_ready` **不含**该 change 名（状态断言，bats 集成）。
- [ ] **AC-3** 同一测试断言 `awaiting_builder` 亦不含该 change（两名单一致收敛，不出现一半清一半留）。
- [ ] **AC-4** 匹配规则 = change 名精确串匹配；构造大小写/前缀相似名（如 `<name>-2`）⇒ MUST NOT 被误删。
- [ ] **AC-5** 幂等：对同一 change 重复执行归档收尾 ⇒ 不报错、不改变已清理后的状态。
- [ ] **AC-6** 不恶化并发限制：实现不得新增第三个 `.planner-handoff.json` 写入者；`planner_handoff.py` 头部的无锁 KNOWN LIMITATION 声明仍成立（若改动则同步更新该声明）。
- [ ] **AC-7** `rddf guide` / 推荐器输出不再把已归档 change 列为待立项候选（可用 `--dry-run`/只读模式的文本断言）。
- [ ] **AC-8** `./test.sh --gates` 绿；`bash tests/scripts/report_regression.sh` 无新增失败。

## Capabilities

- `agent-interface-contracts`（MODIFIED：stage 推荐权威源的「已归档条目不得作为候选」判据 —— 见头部 `**语义要求**`）
- 新增能力：planner handoff 的归档收敛可机判

## Impact

- **影响面**：`_lib/planner_handoff.py`、`_lib/archive.sh`（归档收尾接线）、`tests/integration/`（新 bats）、活规范 `agent-interface-contracts`。
- **与既有稿的关系**：`fix-planner-handoff-archive-prune` 的历史同名讨论已拆分 —— 引号/日志走 `fix-archive-prune-log-escape`（P3，可 rdd-quick），本稿只管收敛语义；`archive-cleanup-plan-handoff`（2026-07-29 已归档）管的是**另一个文件** `.plan-handoff.json`，不得混为一谈。
- **风险**：若裁决改为「读取侧过滤」，则权威源与视图长期不一致（写盘仍脏）⇒ 需在裁决时显式承担；本稿推荐写侧清理以避开该风险。
- **回滚**：撤销 prune 接线 + 删除新 bats；已清理的 handoff 可由 `rddf planner sync` 重建，无不可逆变更。
