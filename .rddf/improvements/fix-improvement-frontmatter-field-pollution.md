---
优先级: P3
来源: 2026-12-01 第 7 项（fix-planner-feedback-theme-ref-key-compat）修复后实测暴露 —— 中英文键归一后，首次读出 4 份提案的 front matter 字段值不规范
阶段: phase-3
分类: governance
类型: fix
状态: 已落地（2026-12-01 · 4 份提案 front matter 规范化：3 份优先级去掉变更历史、1 份拆分被塞进同行的来源/分类字段并清 HTML 实体；category 从空串恢复为 core；变更历史移入正文「优先级变更」小节不丢信息；未新增字段值域校验判据，防复发另案）
主题: 流程定制层
---

**优先级**: P3 | **来源**: 第 7 项修复后实测暴露 | **阶段**: phase-3 | **分类**: governance | **类型**: fix

**主题**: 流程定制层

> 本稿的具体议题 = 提案 front matter 的字段值规范性（不是优先级语义，也不是判定规则）。

## Why

第 7 项把 `_scan_improvements` 改为复用中英归一的单一真源后，**首次**读到了 4 份提案的
front matter 字段值不规范（修复前它们被"只认英文键"的解析整片跳过，所以从未暴露）。

实测 4 份（2026-12-01）：

| 提案 | 字段 | 实际值 |
|---|---|---|
| `adr-index-auto-sync` | `优先级` | `P1 (↑ from P2, 2026-08-28 per feat-fix-archive-gaps-v2)` |
| `changelog-usage-sync` | `优先级` | 同上 |
| `verifier-archive-gate-clarification` | `优先级` | 同上 |
| `proposal-approval-pipeline` | `优先级` | `P0 &nbsp;\|&nbsp; **来源**: 架构改进 — 提案审批管线缺失` |
| `proposal-approval-pipeline` | `阶段` | `v2.1 &nbsp;\|&nbsp; **分类**: core` |

两种缺陷形态：

1. **派生信息污染字段**（3 份）：`P1 (↑ from P2, ...)` —— 优先级**变更历史**被写进值里。
   与第 7 项同属「派生信息污染字段」这一族：值不再是可枚举的 `P0`-`P3`。
2. **front matter 结构损坏**（1 份）：`优先级` 与 `阶段` 的值里塞了 `| **来源**: ...` /
   `| **分类**: ...` 整段，`proposal-approval-pipeline` 的 `category` 因此解析为空串。

**实际影响面（如实界定，不夸大）**：

- 这 4 份**全部已实施 / 已归档** ⇒ 不在 pending 池 ⇒ `rddf status` 的默认输出**看不到它们**
- 因此**不是**告警面问题，也**不影响** severity 判定（`priority in ("P0","P1")` 只对 pending 项生效）
- 真实影响是**潜在**的：任何按 `priority` / `category` 全量列出或统计的消费方会读到乱值
  （`rddf status` 的 `pri = (entry.priority or "-")[:6]` 会截断成 `P1 (↑ ` / `P0 &nb`）

⇒ 这是**数据整洁度**问题，不是判据正确性问题。定 P3 而非 P2。

## What Changes

把那 4 份提案的 front matter 字段值规范化：

- 3 份 `P1 (↑ from P2, ...)` ⇒ `优先级: P1`，变更历史移到正文（或独立的 `优先级历史:` 字段）；
- 1 份 `proposal-approval-pipeline` ⇒ 拆开被塞进同一行的 `来源` / `分类` 字段，
  并把 HTML 实体（`&nbsp;`）清掉。

**不新增判据**（本稿只修数据）；防复发另案（见 Out of Scope）。

## 架构依据

front matter 的**键归一**已有单一真源：`_lib/state_reader.read_improvement_entries`
（`_first_str(meta, "priority", "优先级")` 等六组中英别名）。本稿修的是**值**，不是键 ——
两者是不同层的问题：

| 层 | 归属 | 状态 |
|---|---|---|
| 键名（`priority` vs `优先级`） | 单一真源已归一 | ✅ 第 7 项已修 |
| **值域**（`P1` vs `P1 (↑ from P2, ...)`） | **无任何校验** | ❌ 本稿 |

`_lib/dashboard/improvement_status.py` 的终态词表（`TERMINAL_MARKERS`）只归一 `状态` 字段的值，
`优先级` 值域没有任何等价机制 ⇒ 脏值可以一路流到消费方。

## 范围

**In Scope**：

- 修那 4 份提案的 `优先级` / `阶段` / `来源` / `分类` 字段值，使其符合 `P0`-`P3` 等可枚举形态；
- 变更历史保留（移到正文的「优先级变更」小节或独立字段），**不丢信息**；
- 修完跑语料快照刷新（改 `.rddf/improvements/*.md` 的既有纪律）。

**Out of Scope**：

- **不新增字段值域校验判据**（那是防复发，需单独裁决"`优先级` 允许哪些形态"）；
- 不改 `read_improvement_entries`（它已正确，问题在数据）；
- 不批量扫描其余 325 份提案的字段值（只修实测出的这 4 份）；
- 不改 `rddf status` 的截断逻辑（`[:6]` 是显示层选择）。

## 关键场景

1. `优先级: P1 (↑ from P2, 2026-08-28 per feat-fix-archive-gaps-v2)`
   ⇒ 改为 `优先级: P1`，变更历史移入正文 ⇒ 读出值恰为 `P1`；
2. `优先级: "P0 &nbsp;|&nbsp; **来源**: 架构改进 — 提案审批管线缺失"`
   ⇒ 拆成 `优先级: P0` + `来源: 架构改进 — 提案审批管线缺失` 两行 ⇒ 两个字段都可读；
3. `阶段: "v2.1 &nbsp;|&nbsp; **分类**: core"` ⇒ 拆成 `阶段: v2.1` + `分类: core`
   ⇒ `category` 不再是空串；
4. 4 份的 `状态` 字段保持原样（`✅ 已实施 (...)`）⇒ 仍被判为终态，不进 pending。

## 技术约束

- **改值不改语义**：3 份的实际优先级就是 P1（`↑ from P2` 的终态），不得借机调整优先级；
- 变更历史必须**保留在文件里**（低优先级信息不能因为"字段要干净"而丢失）；
- 改了 `.rddf/improvements/*.md` ⇒ 必须同 commit 跑
  `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`，否则语料 golden snapshot 红；
- 只动这 4 份，不做"顺手扫全仓"（范围外的历史遗留只登记）。

## 验收标准

- [x] **AC1（值域合规）** 4 份的 `优先级` 读出值 ∈ `{P0, P1, P2, P3}`
      （用 `read_improvement_entries` 实测，不靠肉眼看）；
- [x] **AC2（字段拆分）** `proposal-approval-pipeline` 的 `来源` / `分类` 可独立读出，
      `category` 不再是空串；
- [x] **AC3（不丢信息）** 3 份的「↑ from P2, 2026-08-28 per feat-fix-archive-gaps-v2」历史
      仍能在文件里查到（正文小节或独立字段，位置不限）；
- [x] **AC4（状态不变）** 4 份的 `状态` 字段未被改动 ⇒ 仍判终态、仍不进 pending；
- [x] **AC5（语料快照）** `tests/unit/test_generate_full_proposal_corpus.py` 绿
      （快照与树一致）；
- [x] **AC6（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）。

## Acceptance

> 与上方 `## 验收标准` 同内容（`add-improve` 的 7 段结构要求 `## Acceptance` 一段）。
> 生成器优先取 `验收标准` ⇒ 上面那份是**生效版本**，本段仅为满足结构校验器。

- [x] **AC1（值域合规）** 4 份的 `优先级` 读出值 ∈ `{P0,P1,P2,P3}`。
- [x] **AC2（字段拆分）** `proposal-approval-pipeline` 的 `来源`/`分类` 可独立读出，`category` 非空。
- [x] **AC3（不丢信息）** 3 份的优先级变更历史仍可查到。
- [x] **AC4（状态不变）** 4 份 `状态` 未改动，仍判终态。
- [x] **AC5（语料快照）** 语料 golden snapshot 用例绿。
- [x] **AC6（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）。

## Capabilities

- MUST: 4 份提案的 `优先级` / `阶段` / `来源` / `分类` 值可被消费方如实读出。
- MUST: 优先级变更历史不因字段规范化而丢失。
- MUST NOT: 借规范化为名调整实际优先级；扫全仓其余提案。
- MUST NOT: 新增字段值域校验判据（防复发属另案）。

## Impact

| 面 | 影响 |
|---|---|
| 4 份提案的 front matter | 字段值规范化；变更历史移至正文 |
| `.rddf/improvements/` 其余 325 份 | **不改**（只登记，不顺手清） |
| `_lib/state_reader.read_improvement_entries` | **不改**（键归一已正确） |
| `_lib/planner_feedback._scan_improvements` | **不改**（第 7 项已交付） |
| `tests/fixtures/proposals_corpus_snapshot.json` | 需同 commit 刷新（4 份的 sha256 变化） |
| `rddf status` 显示 | 无变化（这 4 份已是终态，本就不在 pending 池） |

## 后续（防复发，本稿不做）

字段值域没有**任何**校验 ⇒ 同类脏值还会再产生。防复发需要先裁决：

- 「`优先级` 允许哪些形态」（纯 `P0`-`P3`？允许 `P0 (↑ from P2)`？）；
- 若允许带历史，则需一个**可机判的切分规则**（否则消费方还得各自猜）；
- 且须与 `TERMINAL_MARKERS`（`状态` 的终态词表）同族设计，不要发明第二套归一机制。

⇒ 登记为独立议题，不并入本稿。
