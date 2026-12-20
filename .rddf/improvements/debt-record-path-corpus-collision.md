---
优先级: P2
priority: P2
来源: "2026-12-20/21 change wire-review-debt-gate-phase25 实施期实测（commit-gate 两次拒提交）"
阶段: phase-2
分类: quality-gate
类型: bugfix
状态: 待审查
生成时间: 2026-12-21
主题: 阶段步骤化执行
依赖: ADR-0014, ADR-0030
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# debt-record-path-corpus-collision

**主题**: 阶段步骤化执行

## 审稿记录

metis 1 轮（2026-12-21，两份合并，本份 1 轮在预算内）。逐条复核后处置：

- **采纳 P0（我稿里有一处事实错误）**：原写「(a) 子目录 ⇒ 7 处单层 glob 天然不误采」。**错**——
  实测 `tests/fixtures/refresh_proposals_corpus_snapshot.py:53-66` 用 `git ls-files -- .rddf/improvements`
  （**递归**），`_lib/deferral_registration.py:126-130` 用 `rglob("*.md")`（**递归**）⇒
  子目录**修不掉引发本次故障的那个扫描器**。已从候选论证中删除该说法并改为「(a) 需配套改两处」。
- **采纳 P0（(b) 自相矛盾）**：原候选写 `<state>/reviews/debt/`，语义含混。核实
  `_lib/core/rddf_layout.py:64` 的 `.rddf/state` 是 **runtime-only** ⇒ 直接违反本稿 MUST NOT
  「不得通过把 debt 记录排除在 git 之外实现」；而 `.rddf/reviews/` 是 committed（`:119`），
  但 `_lib/deferral_registration.py:44-47` 的 `SCAN_DIRS` **已包含 `.rddf/reviews`** ⇒ 裸 deferral 措辞照旧被扫。
  已把两个子选项拆成 (b1)/(b2) 并写明各自必须一并处理的消费点。
- **采纳 P0（AC-2 在实现前就不可满足）**：快照**现在就已包含**该 debt item
  （实测 `corpus_count: 386`、`items` 含 `cleanup-wire-review-debt-gate-phase25-debt`）⇒
  修复生效后语料变 385，而 `test_snapshot_metadata_is_dynamic` 比对快照元数据当场红。
  已改写为「本 change 内允许刷一次 386→385，**此后**新增 debt 记录不得改变计数」。
- **采纳 P0（(c) 的过滤键过宽）**：本仓 `类型: debt / tech-debt` 的真 improvement 有 **13 份**，
  `ADR-0014:97` 的示例名正是 `cleanup-fix-ns-pollution-debt`，另有 `cleanup-guide-star-residue.md`、
  `cleanup-rddf-session-residue.md` 两份 `cleanup-` 开头的**真提案** ⇒ 宽口径会误伤。
  已钉死为「与 `debt_candidates` 同源的两种命名形态」。
- **采纳 P1（消费点不全）**：补 `_lib/state.sh` 的 `count_pending_suggestions` / `list_improvements`、
  `_lib/cli/status_cmd.py`、`_lib/cli/feedback_cmd.py`、`_lib/deferral_registration.py`。
- **采纳 P1（AC-4 无基线不可判）**：已填入本会话实测基线（frontmatter 1 / deferral 55 /
  delta-carrier 0 / layout 0 / review-debt 0）。
- **采纳 P1（不合并两份）**：本项被 architect 的三选一阻塞，合并会连带冻住无待决问题的
  `share-review-debt-exemption-policy`。
- **采纳 P2（口径歧义）**：「本仓仅 1 份」按 `-debt.md` 命名口径成立；按 `cleanup-*.md` 口径有 3 份
  （其中 2 份是真提案）⇒ 已在范围段区分。

## 架构依据

`ADR-0014` 把债务登记落在 improvement 目录（路径由 `_lib/review_debt_checker.py::debt_candidates`
给出两种形态：`cleanup-<change>-debt.md` 与 `<change>-debt.md`）。该目录**同时是提案语料**，
而**没有任何消费点排除 debt 记录**：

| 消费点 | 取文件方式 | 是否递归 | 误采后果 |
|---|---|---|---|
| `tests/fixtures/refresh_proposals_corpus_snapshot.py:53-66` | `git ls-files -- <dir>` | **是** | 每次登记债务都要刷 golden 快照 |
| `_lib/deferral_registration.py:44-47,126-130` | `rglob("*.md")`（`SCAN_DIRS` 含 improvements 与 reviews） | **是** | 债务文案里的 deferral 措辞被当提案问题 |
| `_lib/recommender.py:267` | `glob("*.md")` | 否 | 债务记录进阶段推荐 |
| `_lib/state_reader.py:442` 附近 | 目录列举 | 否 | 被当待审 improvement |
| `skills/rdd-doctor/scripts/checks/improvement_frontmatter_check.py:40` | `glob("*.md")` | 否 | 债务记录无 frontmatter ⇒ 告警（实测 1 条） |
| `.../improvement_delta_carrier_check.py:53` | 同上 | 否 | 同上 |
| `_lib/cli/migrate_improvement_frontmatter.py:232` | `glob("*.md")` | 否 | 迁移工具会**改写证据文件**（doctor 的 Fix 提示即此命令） |
| `_lib/state.sh:100-130,137-149`、`_lib/cli/status_cmd.py`、`_lib/cli/feedback_cmd.py:104` | `*.md` 列举 | 否 | `rddf status` / 推荐器把债务记成待审提案 |

**现场证据**：wire change 落 debt 记录后，`./test.sh --quick` 两次被
`test_generate_full_proposal_corpus` 判红（`快照缺 cleanup-wire-review-debt-gate-phase25-debt`），
commit-gate 随之拒提交；刷新后语料 **385 → 386**。随后 doctor 又给出：

```
⚠️ [improvement-frontmatter-consistency] .rddf/improvements/cleanup-wire-review-debt-gate-phase25-debt.md
   Line 1: missing frontmatter delimiters … expected '---'
   Fix: run: python3 -m _lib.cli.migrate_improvement_frontmatter --project-root …
```

⇒ 工具链已经在**建议给一份执行期证据补 improvement 的 frontmatter**。
这不是快照刷新频率问题，是**两类工件（提案 / 执行期证据）共用一个命名空间**。

## 范围

- In Scope: 让 debt 登记不再进入提案语料与提案扫描，同时保持 `ADR-0014` 的判定语义
  （记录存在且新于 execute ⇒ 放行）。
- Out Scope: 不改 mtime/Scenario E 判定；不改 18 种语言范围；不动豁免策略
  （见 `share-review-debt-exemption-policy`）；**不**批量迁移历史债务记录——本仓按 `-debt.md`
  口径只有 1 份；按 `cleanup-*.md` 口径另有 2 份是**已归档真提案**，不得误伤。

## Why

「登记债务」本该是低摩擦的合规动作，现在它要求提交者顺带刷新一个 386 条的 golden 快照，
否则提交被拒。摩擦会把人推向 `SKIP_REVIEW_DEBT`（写审计但绕过判定），门于是失效。
根治点在数据模型（证据 ≠ 提案），不在给 N 个消费点各加一行 filter。

## What Changes

⚠ **路径契约属 `ADR-0014` 的范围，planner 不拍板**（用户 2026-12-21 指示：决策留 architect）。
本稿登记候选与**各候选必须一并处理的消费点**：

- **(a)** 子目录 `.rddf/improvements/debt/cleanup-<change>.md`
  ⇒ **必须配套**改 `refresh_proposals_corpus_snapshot.py`（`git ls-files` 递归）与
  `_lib/deferral_registration.py`（`rglob`），否则本项故障不消失；另需在
  `_lib/core/rddf_layout.py` 注册新目录并同步 `docs/architecture/rddf-layout.md`。
- **(b1)** 证据目录 `.rddf/reviews/debt/<change>.md`（committed）
  ⇒ 与 `ADR-0068` 把审稿报告落 `.rddf/reviews/` 同取向；但 `SCAN_DIRS` 含 `.rddf/reviews`
  ⇒ **必须配套**给 deferral 扫描排除该子目录，否则只是把误采换了个目录。
- **(b2)** 运行时目录 `.rddf/state/...` ⇒ **不可选**：该目录在 layout manifest 是 runtime-only，
  债务证据不提交即违反本稿 Capabilities。登记在此只为说明它被排除的理由。
- **(c)** 留在原地，给全部消费点加**同源排除**（排除键 = `debt_candidates` 的两种命名形态，
  **不是** `cleanup-*` 也不是宽口径 `*-debt`）⇒ bash 与 python 两侧必须共用同一判定
  （`_lib` 导出 + `_lib/state.sh` 调同一助手），否则「同一真源」是假的。

共同动作（任一方案）：`ADR-0014` 相应条款加修订注；同步 `skills/rdd-builder/SKILL.md` 的 P2.5 小节；
存量记录兼容（旧路径继续被识别，过渡窗版本数由 architect 定）。

## Acceptance

基线数字为本会话实测（2026-12-21），实现者不得另行「预计」。

- [ ] **决策可机判**：`grep -cE '^chosen: (a|b|c)$' .rddf/improvements/debt-record-path-corpus-collision.md` ≥ 1
      （或新 ADR 的 `## 决策` 段含同形行），且与 `_lib/review_debt_checker.py::debt_candidates` 实现一致（配结构测试）
- [ ] **本 change 内一次性收敛**：刷新快照后 `corpus_count` 由 **386 → 385**，且 `items` 不再含
      `cleanup-wire-review-debt-gate-phase25-debt`
- [ ] **核心判据（此后成立）**：在临时仓新增一份 debt 记录 ⇒ `len(tracked_improvements())` 不变、
      `rddf` 推荐器与 `rddf status` 的待审计数不变、`pytest tests/unit/test_generate_full_proposal_corpus.py -q`
      在**不刷快照**前提下绿
- [ ] **递归消费点也覆盖**：`_lib/deferral_registration.iter_scan_targets()` 的结果不含 debt 记录路径；
      `git ls-files` 口径同样排除（直接判 (a)/(b1) 是否只做了一半）
- [ ] **反例不误伤真提案**：现有 `cleanup-guide-star-residue.md`、`cleanup-rddf-session-residue.md`
      与 13 份 `类型: debt / tech-debt` 的 improvement **仍**被计入语料与提案扫描（逐条断言）
- [ ] **功能不回归**：debt 记录存在且 mtime 新于 execute ⇒ 门放行；不存在或陈旧 ⇒ `exit 8`；
      存量那份 `cleanup-wire-review-debt-gate-phase25-debt.md` 在迁移/兼容后 `persisted=True`
- [ ] **doctor 数字（基线：frontmatter 1 / deferral 55 / delta-carrier 0 / layout 0 / review-debt 0）**：
      走 (a)/(b1) ⇒ `improvement-frontmatter-consistency` 回到 **0**、`deferral-registration` 命中数**不增加**；
      走 (c) ⇒ 前两项维持 **1**（记录仍是 improvement 命名空间）且必须在本稿补一句「为何接受该残留」
- [ ] **布局一致性（走 (a) 时）**：`rddf layout` 输出含新目录条目、`doctor --category layout` 为 0 告警、
      `docs/architecture/rddf-layout.md` 表格同步
- [ ] **跨仓兼容**：单测覆盖「下游 spoke 仓仍只有旧路径记录」时门不误阻断（`ADR-0030`）
- [ ] `./test.sh --gates` 与 `./test.sh --quick` 绿；`bats tests/integration/test_ship_review_phase25_helper.bats` 不回归

## Capabilities

- **MUST**：一次债务登记不改变 improvement 语料规模，也不要求提交者刷新无关的 golden 快照。
- **MUST**：排除判定单一真源，bash 与 python 消费点共用。
- **MUST NOT**：不得通过把债务记录排除在 git 之外实现（它是需要留痕的证据工件）——故 (b2) 不可选。
- **MUST NOT**：排除键不得使用 `cleanup-*` 或宽口径 `*-debt`（会吞掉 `ADR-0014:97` 自己示例的
  `cleanup-fix-ns-pollution-debt` 这类真提案）。

## Impact

- 触及：`_lib/review_debt_checker.py::debt_candidates`、`ADR-0014`（修订注）、按方案另触
  `refresh_proposals_corpus_snapshot.py` + `_lib/deferral_registration.py`（a/b1）
  或全部 8+ 消费点（c）、`_lib/core/rddf_layout.py` 与 `docs/architecture/rddf-layout.md`（a）、
  `_lib/state.sh`（c）、本仓现存 1 份债务记录。
- 顺序：**先** `share-review-debt-exemption-policy`（无待决），**后**本项（等 architect）；
  两者同改 `_lib/review_debt_checker.py` ⇒ **不得并行分派**，后落者需 rebase 前者的改动。
- 前置：本项同样须在 `wire-review-debt-gate-phase25` 归档后实施（`debt_candidates` 的当前形态在
  master 与 worktree 上不同）。
- 风险：走 (a)/(b1) 会让历史债务记录失联 ⇒ 误阻断，故 AC-6 的兼容判据是硬条件；
  下游 spoke 仓的存量数量无探测手段（`ADR-0030`）。

## 待 architect 定夺（本稿不做答）

1. (a) / (b1) / (c) 三选一（(b2) 已按 MUST NOT 排除，理由见上）。
2. 若走 (a)/(b1)：`ADR-0014` 是**修订**还是**替代**，以及旧路径识别的过渡窗长度（版本数或日期）。
3. 债务记录与 improvement 的边界是否应上升为一条通用约定（凡「执行期证据」均不入提案命名空间），
   若是则本项只是该约定的第一个实例。
