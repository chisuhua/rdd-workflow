---
优先级: P2
priority: P2
来源: "2026-12-20/21 change wire-review-debt-gate-phase25 实施期实测（commit-gate 两次拒提交）"
阶段: phase-2
分类: quality-gate
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-22 归档） · 原记录：待审查"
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

### 决策回填轮（2026-12-21，不占 metis 预算）

architect 经 oracle + critic 双审落 `ADR-0014` 决策 6 ⇒ 本稿从「候选 + 待决」改为「结论 + 论据」。
实质改动三处：① 加 `chosen: b1` 行并**放宽 AC-1 正则**（原 `(a|b|c)` 不含 `b1`，会让该 AC 永不自洽）；
② 原「(b1) 必须配套给 deferral 排除子目录」与「AC：`iter_scan_targets()` 不含 debt 路径」两条**方向被推翻**，
改为「deferral 必须仍扫到 + fixture 证明未登记措辞照报」；③ 语料数字由写死的 385/386 改为
「以实施时重测基线 −1」（现值 388 且已含该 debt 项，写死即过期）。
**未再跑 metis**：判据引自已双审的 ADR 决策文本，属决策回填而非重做 gap 分析
（该 improvement 的 metis 预算总计 1 轮，已用尽）。⚠ 改动量超原文件 1/3 ⇒ 补审需你明确批准。

### metis 第 1 轮（2026-12-21，两份合并，本份 1 轮在预算内）

逐条复核后处置：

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

「登记债务」本该是低摩擦的合规动作，现在它要求提交者顺带刷新一个 388 条的 golden 快照，
否则提交被拒。摩擦会把人推向 `SKIP_REVIEW_DEBT`（写审计但绕过判定），门于是失效。
根治点在数据模型（证据 ≠ 提案），不在给 N 个消费点各加一行 filter。

## What Changes

**决策已定（2026-12-21，architect 经 oracle + critic 双审）**，载体为 `ADR-0014` 新增的
`### 决策 6：提案命名空间与执行期证据命名空间二分`，裁决记录见
`.rddf/reviews/ADR-0014-amendment-2026-12-21.md`：

chosen: b1

即：债务回执落 `.rddf/reviews/debt/<change>.md`，判定侧**永久双读**旧两形态，
且**不排除**债务记录于 deferral 扫描面。下面保留候选比较，作为该结论的论据面（已上收到
`ADR-0014` 备选方案表 E/F/G/H 行）：

- **(a)** 子目录 `.rddf/improvements/debt/cleanup-<change>.md` —— **已否决**
  ⇒ 即便建子目录也**必须**改 `refresh_proposals_corpus_snapshot.py`（`git ls-files -- <dir>` 是
  **递归**）与 `_lib/deferral_registration.py`（`rglob` 递归），否则本项故障原样保留；
  且回执仍住提案命名空间，未来每个提案类消费点都要重新记得排除（结构性税）。另需
  `_lib/core/rddf_layout.py` 注册与文档同步。
- **(b1)** 证据目录 `.rddf/reviews/debt/<change>.md`（committed）—— **采纳**
  ⇒ 与 `ADR-0068` 把审稿报告落 `.rddf/reviews/` 同取向；`layout_check.py:114` 只遍历 `.rddf`
  **顶层**，故该子目录既不被判 unregistered、也**无需**新增 manifest 条目。
  关于 `SCAN_DIRS` 含 `.rddf/reviews`：决策 6 判定这是**特性而非缺陷**——deferral 是文档卫生惯例
  判定，不是提案分类器；本项实证过它抓到一条真实的未登记措辞。**不做任何排除**；
  若日后某份回执被证明确属噪声，走既有救济阀 `.rddf/deferral-exemptions.txt`
  （`_lib/deferral_registration.py:50` 的 `EXEMPTIONS_FILE`，按路径登记、fail-closed、
  条目失效反报「可清理」），**不得**为此新增排除分支。
- **(b2)** 运行时目录 `.rddf/state/...` —— **已否决**：该目录在 layout manifest 是 runtime-only，
  债务证据不提交即丢失，违反本稿 Capabilities。
- **(c)** 留在原地，给全部消费点加**同源排除** —— **已否决**
  （排除键 = `debt_candidates` 的两种命名形态，**不是** `cleanup-*` 也不是宽口径 `*-debt`；
  理由见下）⇒ 8+ 触点 × bash/python 双实现，「同一真源」只能靠每个消费者自觉，drift 面最大，
  正是 `ADR-0068` 在治的那类「同一判定多份实现」。

共同动作（任一方案）：`ADR-0014` 相应条款加修订注；同步 `skills/rdd-builder/SKILL.md` 的 P2.5 小节；
存量记录兼容（旧路径继续被识别，过渡窗版本数由 architect 定）。

## Acceptance

基线数字为本会话实测（2026-12-21），实现者不得另行「预计」。

- [ ] **决策已落且可机判**：`grep -cE '^chosen: (a|b1|b2|c)$' .rddf/improvements/debt-record-path-corpus-collision.md`
      ≥ 1（本稿现为 `chosen: b1`；**正则已放宽**——原写法 `(a|b|c)` 不含 `b1`，会让本 AC 永不自洽），
      且与 `_lib/review_debt_checker.py::debt_candidates` 的 **3 条**候选一致（配结构测试：
      新形态 1 + 旧形态 2，与 `ADR-0014` 决策 6 逐字对齐）
- [ ] **本 change 内一次性收敛**：以**实施时重测**的语料基线为准（本会话实测快照为 **388 且已含
      该 debt 项**），修复落地后刷新一次快照 ⇒ 基线 **−1** 且 `items` 不再含该 debt 项；
      **不得**把具体数字写死进测试（`corpus_count` 按设计是动态的）
- [ ] **核心判据（此后成立）**：在临时仓新增一份债务回执 ⇒ `len(tracked_improvements())` 不变、
      `rddf` 推荐器与 `rddf status` 的待审计数不变、
      `pytest tests/unit/test_generate_full_proposal_corpus.py -q` 在**不刷快照**前提下绿
- [ ] **deferral 侧方向相反（按决策 6）**：`.rddf/reviews/debt/` 下的文档**必须仍在**
      `_lib/deferral_registration.iter_scan_targets()` 结果内；新增 fixture——该目录下写一句未登记的
      defer 措辞 ⇒ deferral 检查**照报**。若某条被实现成「排除 debt 子目录」，本 AC 判不通过
- [ ] **提案类消费点全部脱开**：corpus（`git ls-files -- .rddf/improvements` 递归口径）、
      `_lib/recommender.py`、`_lib/state_reader.py`、两个 doctor improvement check、
      `migrate_improvement_frontmatter.py` 各加一条断言：存在债务回执时其结果不变
- [ ] **反例不误伤真提案**：现有 `cleanup-guide-star-residue.md`、`cleanup-rddf-session-residue.md`
      与 13 份 `类型: debt / tech-debt` 的 improvement **仍**被计入语料与提案扫描（逐条断言）
- [ ] **功能不回归 + 双读兼容**：新路径回执（mtime 新于 execute）⇒ 门放行；不存在或陈旧 ⇒ `exit 8`；
      **旧路径**存量那份 `cleanup-wire-review-debt-gate-phase25-debt.md` 不迁移也必须 `persisted=True`
- [ ] **doctor 数字（本会话基线：frontmatter 1 / deferral 55 / delta-carrier 0 / layout 0 / review-debt 0）**：
      走 (b1) ⇒ `improvement-frontmatter-consistency` 回到 **0**（回执不再被当提案查 frontmatter）、
      `deferral-registration` 命中数**不减少也不增加**（它仍应扫到回执）、`layout` 保持 **0**（子目录不触发）
- [ ] **救济阀未被绕过**：若实施中给 deferral 加了 debt 子目录排除分支 ⇒ 本 AC 判不通过；
      噪声处理只允许走 `.rddf/deferral-exemptions.txt` 登记
- [ ] **跨仓兼容**：单测覆盖「下游 spoke 仓只有旧路径记录」时门不误阻断（`ADR-0030`）
- [ ] `./test.sh --gates` 与 `./test.sh --quick` 绿；`bats tests/integration/test_ship_review_phase25_helper.bats` 不回归

## Capabilities

- **MUST**：债务记录的候选路径**只有** `debt_candidates` 一处定义（3 条），任何第二处硬编码路径皆视为缺陷。
- **MUST**：一次债务登记不改变 improvement 语料规模，也不要求提交者刷新无关的 golden 快照。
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

## 决策回填（原「待 architect 定夺」，2026-12-21 闭合）

载体：`docs/adr/ADR-0014-review-phase-and-debt-reflow.md` 新增 `### 决策 6`
（**非**新开 ADR——新开需付 `## Verification` + AC 映射的形态义务，而本次是补既有 ADR 未写清的定性）；
裁决记录 `.rddf/reviews/ADR-0014-amendment-2026-12-21.md`，经 oracle 1 轮 + critic 2 轮
（首轮 REJECT：本会话曾把双读候选写成 4 个而枚举只有 3，已修正）。

| 原待决项 | 结论 | 要点 |
|---|---|---|
| 1. (a)/(b1)/(c) 三选一 | **`chosen: b1`** | (a) 被否是因为 `git ls-files` 与 `rglob` **都是递归**的，子目录隔离修不掉肇事扫描器；(c) 被否是因为 8+ 触点双实现等于 `ADR-0068` 在治的「同一判定多份实现」；(b2) 因 runtime-only 违反 MUST NOT |
| 2. deferral 是否排除债务记录 | **不排除，保留为特性** | deferral 是文档卫生判定而非提案分类器；实证抓到过真违规。噪声只走既有救济阀 `.rddf/deferral-exemptions.txt`（`deferral_registration.py:50`），不得新增排除分支 |
| 3. `ADR-0014` 是修订还是替代 | **修订（增补决策 6）** | 原决策 1-5 语义未被反转；被补的是「债务回执的性质与落点」——原 ADR 全文从未规定该路径（`:97` 是提案条目名，不是路径） |
| 4. 旧路径过渡窗长度 | **不设版本窗，永久双读** | 回执短命、存量有界；3 个 `is_file()` 换掉整套迁移机制（同 `ADR-0060` 存量不追溯的取向） |
| 5.（新增，非本稿原问）两侧输入面差异 | **保留 + 差异表** | 语言集合（18 种 per `ADR-0027` vs doctor 3 种）与扫描根属输入面契约差异；统一只会把 ADR-0027 拖进 advisory 全仓扫或砍窄门的覆盖面 |
| 6. 该边界是否上升为通用约定 | **是**——已写成通用条款而非本项专属：「凡执行期证据不得进入提案命名空间」（`ADR-0014` 决策 6 正文），本项是该约定的第一个实例 | 后续同类工件（在飞快照、清理计划等）按同一条款路由，不必逐个再开决策 |
