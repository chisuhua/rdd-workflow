---
优先级: P2
来源: 2026-12-03 change `fix-p0-improvement-change-name-coupling` 验收实测 —— tracked=false 下兄弟 change 条目的 commit 字段语义未定义
阶段: phase-2
分类: core-impl
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-05 归档） · 原记录：pending"
主题: 编排能力完善
依赖: ADR-0065
roadmap_ref:
  project_id: 编排能力完善
  phase: phase-2
---

**优先级**: P2 | **来源**: 2026-12-03 归档实测 + metis 差距分析 | **阶段**: phase-2 | **分类**: core-impl | **类型**: bugfix

**主题**: 编排能力完善

**delta**: 无（补齐记账字段与语义成文，不改对外接口形态）

## metis 结论（planner 阶段固定审查者 · 1 轮 · 覆盖本稿）

| # | metis finding | 处置 |
|---|---|---|
| B-1 **前提被推翻** | 我初稿的前提是「归档提交后回填真实 sha」。metis 指出：tracked=false 时 `openspec/` 整树 gitignored（`change_status.py:62-64` 注释确认）⇒ 归档的 change 目录移动**永远不进入任何 commit** ⇒ **「归档提交」在该配置下不存在** ⇒「归档提交后回填」框架整体不成立 | **采纳**：删除整个「回填」框架；本稿改为「**先裁决语义，再落地**」，并把候选 ①②③ 列成显式裁决项（见 AC-1） |
| B-2 真正的缺口 | 不是「少一个 sha 字段」，而是 **tracked=false 下兄弟条目的 `commit` 字段指什么，从未定义** ⇒ 语义裁决先于一切实现 | **采纳**：本稿首条 AC 即裁决项；实现细节随裁决条件化（AC-2/AC-3） |
| B-3 sha 语义候选 | ① 归档时主干 HEAD（`archive_premerge_check` 已保证实现已 merge 进主干 ⇒ 归档当时即可知）② 实现 merge commit（分支随后被删，reconstruct 脆弱）③ 归档后首个 commit（代理值，需 post-commit hook，而仓内已有 `add-archive-post-commit-hook-and-force-flag` 提案，正是因为 hook 会被绕过） | **采纳**：三候选列入裁决项；metis 推荐 ①（改动 = false 分支把 `""` 换成 `git rev-parse HEAD`，**零新机制**）。**本稿不预设裁决结果**，但推荐 ① 并写明理由 |
| **B-9 裁决覆盖（2026-12-05 用户裁决）** | metis 的推荐 ① 在**本仓实测**下有缺陷：归档前必然有一���「提交验收报告」的步骤把 HEAD 推离 merge commit ⇒ ① 在本轮三个真实 change 里全部记成了**验收报告的 commit**（`33f03b6d` / `33f03b6d` / `554bae04`），与「该 change 的工作落在哪」无关。⇒ 用户裁决采纳**候选 ④（实现分支 tip）**：与 ADR-0064 已生效的「implementation commit = openspec 分支 tip」**同一概念**（verifier 的判决锚点就是它），零新机制（判决缓存已持久记录该值，分支删后仍在）。降级形态同批裁决为**省略 `commit` 键** | **采纳**：AC-1 的候选清单扩为 ①②③**④**（④ = 实现分支 tip）；AC-1 的裁决结论与 AC-4 的降级结论**直接写进本稿**（下方「裁决结论」段），不再留给实施期 |
| B-4 降级形态二选一 | 省略 `commit` 键（现状，解析端 `generate_full_proposal.py:713-716` 天然容忍）vs 显式标记值（如 `commit: unknown`）；且「已归档但缺 sha」与「未归档兄弟只填 change」两种省略在解析端**无法区分原因** | **采纳**：建议**省略 `commit` 键**（零代码改动、解析端已容忍），并要求在契约文档写明两种省略的语义区别（AC-4） |
| B-5 入口漏项 | 回填/填充不止 `archive.sh` 一个调用点：`repair.py:165::force_mark_archived` 也只填非空 sha ⇒ 修复要覆盖**两个入口** | **采纳**：AC-2 点名两个入口 |
| B-6 幂等语义 | `post_archive.py:241` 仅「not already present」才填 ⇒ 首次空、二次有值时**不会**回填 ⇒ 这是天然的「补空入口」；需明确「保留优先、补空允许」的优先级 | **采纳**：AC-3 把该既有语义 pin 住（重跑不覆盖既有 sha） |
| B-7 历史条目缺理由 | 「不追改历史条目」缺论证：HEAD 已移动 ⇒ 历史 sha 不可 reconstruct ⇒ 不追改是唯一选项 | **采纳**：写入「历史条目」段作为显式论证 |
| B-8 相邻既有降级 | iteration.json 损坏时 `phase0_approval.sh:361-365` 静默 `it={}` ⇒ 已归档兄弟被渲染成裸名，连 `archived_at` 都丢 | **登记，不在本稿修**（另案回流） |

## 裁决结论（2026-12-05 · 用户）

### AC-1 语义裁决：兄弟条目的 `commit` = **该 change 的实现分支 tip**

| 项 | 结论 |
|---|---|
| 语义 | `siblings[].commit` = 该 change 的**实现提交**（`openspec/<change>` 分支的 tip） |
| 为何不是「归档提交」 | tracked=false 下 `openspec/` 整树 gitignored ⇒ 归档的目录移动**永不进任何 commit** ⇒「归档提交」在该配置下**不存在**（metis B-1） |
| 与既有契约的关系 | 与 [ADR-0064](ADR-0064-session-layering-contract.md) 已生效的「implementation commit = openspec 分支 tip」**同一概念** —— verifier 的判决锚点就是它（ADR-0064 的「Implementation commit SHALL be the openspec branch tip」）⇒ 归属链与验证链用**同一个**可机判值 |
| 与候选①的差别 | ①（归档时主干 HEAD）在归档前有一步「提交验收报告」⇒ 实际记成的是**验收报告的 commit**，与「工作落在哪」无关（本轮三个真实 change 的实测值：`33f03b6d` / `33f03b6d` / `554bae04`，而它们的实现分别是 `cc37630e` / `6453bf0a` / `93addafa`） |
| 两种仓配置是否一致 | **一致** —— 该字段只表达「实现提交」，不表达「归档提交」（`archive_commit_sha` 是另一个字段，tracked=true 的既有语义由 AC-5 钉住不动） |
| 取值来源 | 归档时**在分支被删之前**取分支 tip ⇒ 写入 iteration 条目的实现提交字段 ⇒ 兄弟渲染时从条目读 |

### AC-4 降级形态裁决：**省略 `commit` 键**

| 情形 | 条目形态 | 语义 |
|---|---|---|
| 兄弟已归档且有实现提交 | `{change, archived_at, commit}` | `commit` = 实现分支 tip |
| 兄弟已归档但**拿不到**实现提交（历史条目：分支已删、sha 不可 reconstruct） | `{change, archived_at}` | **省略 `commit` 键**（不是 `commit: unknown`）⇒ 解析端零改动即可容忍 |
| 兄弟未归档 | `{change}` | **省略 `archived_at` 与 `commit`** |

⇒ 两种省略的语义区别**只存在于文档**（条目形态本身无法区分「已归档缺 sha」与「未归档」）⇒
契约文档必须写明，且可 grep。

## 架构依据

ADR-0065 Decision 5 给派生 change 的机读归属字段定的是
`siblings[{change, archived_at, commit}]` —— 已归档兄弟带归档日与 commit，未归档兄弟只填 `change`。
本仓 `git.openspec_tracked=false`（`.rddf/project.yaml`），实测结果：

- `_lib/archive.sh` 的 false 分支调 `mark_iteration_archived "$name" "$main_root" ""`
  （**空 sha**）⇒ iteration.json 的条目**没有** `archive_commit_sha`
  （实测：已归档的 `align-rddf-session-delegate-identity` 条目只有 `archived_at`）；
- tracked=true 分支传的是真实 `git rev-parse HEAD` ⇒ 有 sha；
- ⇒ 派生 proposal 的兄弟条目实测形态：
  `**siblings**: [{change: align-rddf-session-delegate-identity, archived_at: 2026-12-03}]`
  —— **缺 `commit` 键**。

这不是「少个装饰字段」：兄弟条目的用途是**让 verifier 区分「哪条 AC 由哪个 change 交付」**
（`generate_full_proposal.py:700-702` 注释明写此意图），归属链少一环 ⇒ 跨 change 的 AC 归属
核对少一条可机判线索。

**更深一层的缺口（metis 指出）**：在 tracked=false 下，「归档提交」**根本不存在**
（`openspec/` 整树 gitignored ⇒ 归档的目录移动永不进 commit）⇒ 字段「commit 指什么」
从未被定义过。⇒ **语义裁决先于实现**。

## 范围

- **In Scope**:
  - 裁决 tracked=false 下兄弟条目 `commit` 字段的语义（AC-1，候选 ①②③）；
  - 按裁决落地写入（两个入口：`archive.sh` 的 false 分支 + `repair.py::force_mark_archived`）；
  - 兄弟条目的**降级形态**成文（缺 sha 时省略 `commit` 键 / 或显式标记，二选一）；
  - 该语义在 ADR-0065 D5（或兄弟契约文档）成文，grep 可判；
- **Out Scope**:
  - tracked=true 分支的既有语义（它已有真实 sha，AC-5 只做防回归）；
  - 已归档 change 的**历史条目**数值（HEAD 已移动 ⇒ sha 不可 reconstruct ⇒ 不追改是唯一选项，
    见「历史条目」段）；
  - iteration.json 损坏时兄弟渲染丢失 `archived_at` 的相邻降级（另案）；
  - `add-archive-post-commit-hook-and-force-flag` 提案的 hook 机制（候选 ③ 才需要它）。

## Why

「归属链少一环」在今天不致命（verifier 尚不按标注过滤 AC，ADR-0065 已把根治项
「AC 子集分配 + verifier 按标注过滤」登记为后续项），但它是那条根治项的**前置**：
一旦 verifier 开始按 `siblings` 过滤，缺 `commit` 的条目就会让归属判定退化成「按名字猜」。

而且语义现在就该定：**同一字段在两种仓配置下含义不同（tracked=true = 归档提交，
tracked=false = ?）**，若不先定义，后续任何依赖该字段的判定都会带着这个未定义前提。

## What Changes

- `_lib/archive.sh`：false 分支的 `mark_iteration_archived` 调用（按裁决决定传什么）；
- `_lib/iteration/repair.py`：`force_mark_archived`（第二入口，同一语义）；
- `_lib/iteration/store.py`（若裁决要求「补空允许」的优先级语义）；
- `skills/rdd-builder/scripts/generate_full_proposal.py`：兄弟条目的降级渲染（若裁决要求显式标记）；
- 文档：`docs/adr/ADR-0065-p0-input-contract.md` 的 D5 段（或兄弟契约文档）补语义；
- 测试（点名）：新增 `tests/integration/test_archive_sibling_commit_semantics.bats`、
  扩展 `tests/unit/test_iteration_tasks_total.py`（幂等 pin）。

## Acceptance

- [x] **AC-1（裁决项，本稿的先决条件）** tracked=false 下兄弟条目 `commit` 字段的语义被裁决并成文：
      候选 ① 归档时主干 HEAD（**metis 原推荐，但本仓实测有缺陷**：归档前必有一步「提交验收报告」
      把 HEAD 推离 merge commit ⇒ 本轮三个真实 change 全部记成验收报告的 commit）／② 实现 merge commit
      （语义精确，但归档时分支已被删，需新增识别机制）／③ 归档后首个 commit（需 post-commit hook）／
      **④ 实现分支 tip（= ADR-0064 已生效的 "implementation commit = openspec 分支 tip"）**
      —— **用户裁决（2026-12-05）采纳 ④**：与仓内既有契约同一概念、语义精确（工作落在哪）、
      零新机制（判决缓存已持久记录该值，分支删后仍在）。⇒ 裁决结果在 ADR-0065 D5（或兄弟契约文档）可 grep
- [ ] **AC-2（按裁决条件化）** 两个写入入口产出同一语义：
      `_lib/archive.sh` 的 false 分支 与 `_lib/iteration/repair.py::force_mark_archived`
      ⇒ `tests/integration/test_archive_sibling_commit_semantics.bats` 断言**逐值相等**
      （不是「存在性」断言）
- [ ] **AC-3（幂等 pin）** 对已含 sha 的条目重跑 `mark_iteration_archived` / `rddf archive-sync`，
      既有 sha **不被覆盖**（pin 住 `post_archive.py:241` 的既有语义）⇒ 同上 bats 覆盖
- [x] **AC-4（降级形态确定）** 「已归档但缺 sha」的兄弟在生成的 proposal 里条目形态**逐字节确定**
      —— **用户裁决（2026-12-05）：省略 `commit` 键**（解析端 `generate_full_proposal.py:713-716`
      已天然容忍，零代码改动），且「已归档缺 sha」与「未归档只填 change」两种省略在**文档**里语义可区分 ⇒ grep 可判
- [ ] **AC-5（防回归）** tracked=true 分支的 `archive_commit_sha` 仍等于归档自动提交后的 HEAD
      ⇒ 既有 bats 绿 + 本稿新增一条断言
- [ ] **AC-6** tracked=false 仓里归档**同一 change 两次**（幂等路径）时，
      条目的 sha 语义与 AC-1 的裁决一致，且第二次不产生第二个值

## Capabilities

- **兄弟条目 `commit` 字段的语义成文**（tracked=false 下的明确定义 + 降级形态）；
- **归档记账字段补齐**（按裁决：`archive_commit_sha` 在两种仓配置下都有明确含义）。

## Impact

- **影响面**：`_lib/archive.sh`、`_lib/iteration/{store.py,repair.py}`、
  `skills/rdd-builder/scripts/generate_full_proposal.py`、`docs/adr/ADR-0065-*`；触达测试。
- **行为变更风险**：false 分支写入的 sha 语义变化 ⇒ 消费方（兄弟条目渲染、
  `archive-sync`）须同步；AC-2/AC-5 覆盖两处。
- **不做的事**：不发明 post-commit hook 机制（候选 ③ 才需要，且仓内已有相关提案）；
  不追改历史条目（sha 不可 reconstruct）；不修 iteration.json 损坏时的相邻降级（另案）。
- **回滚**：字段写入可单点回退；回滚即恢复「tracked=false 下条目无 sha」的现状，
  回滚说明必须写明该代价（归属链继续缺一环）。

## 历史条目

已归档 change 的 iteration 条目**不追改 sha**：归档当时的主干 HEAD 已随后续提交移动，
reconstruct 出的 sha 不等于当时的归档提交 ⇒ 写进去是**假值**，比缺字段更有害。
⇒ 这些条目在兄弟渲染中一律走 AC-4 的降级形态（缺 `commit` 键）。
