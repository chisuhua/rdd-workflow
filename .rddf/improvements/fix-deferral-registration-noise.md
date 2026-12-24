---
优先级: P1
priority: P1
来源: "2026-12-24 实测（master 5655c2ad）：objective-v4-state-surface-consistency §1 症状 6 —— `rddf doctor` 的 70 条 WARNING 中 60 条来自 deferral-registration（终态文档的历史 deferral + 登记形式过严 + 措辞被引用三类假阳），占 86%，淹没其余真信号"
阶段: phase-3
分类: 质量门
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-24 归档） · 原记录：已批准（2026-12-24 · planner 审查通过 + 修订（metis 1 轮全采纳 13 条：普查文档移出 SCAN_DIRS 解死锁 / reviews 面按历史留痕处理 / 终态词表复用公共模块且含多段式 / 签名兼容 scan_text·is_registered / stale_exemptions 用有效扫描 / INFO 字段契约 / 豁免不增长改为 git diff 可机判）· metis 真审查 1 轮）"
生成时间: 2026-12-24
主题: 流程定制层
依赖: ADR-0037（欠账须有载体）、已归档 change `add-deferral-registration-guard`（约定本身不变，本稿只修扫描面与终态判据）、`_lib/dashboard/improvement_status.py`（既有终态分类器 —— 直接复用，不新建词表）
roadmap_ref:
  project_id: 流程定制层
  phase: phase-3
---

# fix-deferral-registration-noise

**主题**: 流程定制层

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 4 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **普查文档自指 ⇒ AC-1 与 AC-7 死锁**：普查放 `.rddf/reviews/` 会被 `iter_scan_targets`（`rglob("*.md")`）扫到，其「短语」列必含该措辞，且它无 frontmatter / 非 `-verify` / 非 `adr-*` ⇒ 按 fail-closed 判活跃 ⇒ 产生新 WARNING ⇒ 与 AC-1（0 条）和 AC-7（豁免不增长）同时冲突 | **采纳**：普查文档改落 **`docs/audit/deferral-registration-census-2026-12-24.md`**（`SCAN_DIRS` 之外 ⇒ 不被扫描）；AC-6 增加「普查文档自身计入 0 条 finding」的断言 |
| M-2 **reviews 终态规则不完整 ⇒ AC-1 的 0 不可达**：`.rddf/reviews/` 169 个文件里大量既非 `-verify` 也非 `adr-*`（`test-sh-local-gate-review.md` / `spec-residue-annotate-batch5-2026-11-21.md` / `openspec-tracked-specs-2026-11-23.md` 等 7 个含裸 deferral），「文件名可映射到 change 名」没给算法 | **采纳**：规则改为 **`.rddf/reviews/**` 一律按「历史审查留痕」处理**（终态，不报 WARNING）；**活跃性只由 `.rddf/improvements/**` 决定**（reviews 是验收/评审产物，其 deferral 天然是历史记录）。映射算法取消 |
| M-3 **终态词表缺项且判定方式错**：`已拆分并全部交付` / `已回填` / 多段式 `已实施**` 等值未覆盖；全等匹配会漏 | **采纳**：**改用既有分类器** `_lib/dashboard/improvement_status.py::classify_improvement_status`（其 `TERMINAL_MARKERS` 已覆盖 `已拆分` / `已取代` / `已合并` / `已拒绝` / `已落地` / `已作废` 等），**不新建词表**；`已推迟` 在既有语义里是**非终态**（label 单独可辨）⇒ 本稿把「静默集合」定义为 `is_terminal=True` **或** `label == "已推迟"`（已显式推迟 = 已被登记，不是未登记欠账） |
| M-4 **`另案 backlog`（无冒号）在新规则下仍会被报**，与「60 → 0」叙述冲突 | **采纳**：形态判定**保持严格**（`backlog:` 必须带冒号）；该行所在文档在 `.rddf/reviews/` ⇒ 按 M-2 规则不计 WARNING ⇒ 数值自洽；并在普查清单中列出 |
| M-5 **签名兼容风险**：`tests/unit/test_deferral_registration.py` 调 `scan_text(text, path)` 两参、`is_registered(line)`；把终态判定塞进 `scan_text` 会破坏既有测试 | **采纳**：**终态判定只在 `scan_project` 层**（它拿得到 project_root）；`scan_text(text, path="")` 与 `is_registered(line)` 签名与行为保持不变；`has_registration_target(line, project_root=None)` 的 project_root 可选（缺省时只认标记形式，不做 slug 存在性检查） |
| M-6 **`stale_exemptions` 用 raw `scan_text`（`:175`）** ⇒ 终态文件被豁免后永远「可清理」 | **采纳**：`stale_exemptions` 改用**同一套有效扫描**（含终态判定与登记形态判定）；AC 增加对应断言 |
| M-7 **「登记形态统计」无 schema / 无断言 / 无消费方**（AI slop 风险） | **采纳**：删掉该自由文本输出；只保留**一条 INFO 汇总**（字段契约：`count` + `census_path`），并给断言 |
| M-8 **普查文档的定位**：应作为**用户交付物**（「这批历史条目拿去立项」的输入），不是合规产物 | **采纳**：普查文档字段定为 `来源文档` / `行号` / `短语` / `文档终态判定` / `建议动作`；AC-6 断言字段齐全 + 条数与清单一致 |
| M-9 **AC-7「新增条目数 = 0」不可机判** | **采纳**：改为 `git diff -- .rddf/deferral-exemptions.txt` 的**新增行数 == 0**（可机判） |
| M-10 **终态词表与 D1 重复实现**（跨草稿 finding） | **采纳**：**实施期核实发现词表已有单一真源** —— `_lib/dashboard/improvement_status.py`（`TERMINAL_MARKERS` + `classify_improvement_status`，docstring 明写 "Single definition point"）；⇒ 本稿**复用**它，**不新建模块**，与 C1 **无依赖**（两者都指向同一处） |
| M-11 **「量级一致」式填充表述属 slop** | **采纳**：改为精确说明（存量 60 条；扫描面 566 个 markdown；豁免清单 33 条历史文件贡献 90 条） |
| M-12 **缺「哪些非 verify/非 ADR 的 review 文档按什么规则终态」的判据** | **采纳**：同 M-2 —— 取消映射算法，改为**面级规则**（reviews 全部按历史留痕） |
| M-13 **缺「终态词表多段式 / 已拆分 / 已回填 / 已推迟」的判定断言** | **采纳**：并入 AC-5（列出本仓样本清单） |

## 架构依据

- **ADR-0037**（feedback / 欠账契约）：缺陷与欠账必须有**载体**（improvement 或 backlog 占位），
  「另案」若无载体即等于丢弃 ⇒ 约定**保留**，本稿只修「怎么算没载体」。
- **已归档 change `add-deferral-registration-guard`**（2026-11-27）：确立了
  「deferral 必须带登记目标 + 存量豁免清单登记一次」的做法，并写明「**新写的 deferral 不在豁免清单里 —— 必须带登记目标**」。
  本稿**不改约定**，只修三处实现偏差（见 §Why 三条根因）。
- **`objective-proposal-lifecycle-truth`**（已 completed）的 done-when 第 6 条：
  「deferral 扫描对全仓零噪音（存量豁免清单已登记）—— W4 实测零噪音」⇒ 现状 60 条 = **回归**，
  恢复零噪音是既有判据，不是新标准。
- **`_lib/dashboard/improvement_status.py`（既有单一真源）**：`TERMINAL_MARKERS` + `classify_improvement_status(raw) -> (is_terminal, label)`
  （docstring 明写「Single definition point for the terminal vocabulary」）+ `_lib/state_reader.py::read_improvement_entries`（front-matter 读取）
  ⇒ 本稿**复用**，**不新建**词表；既有语义把 `已推迟` 归为非终态 ⇒ 本稿的「静默集合」= `is_terminal=True` **或** `label == "已推迟"`。

## 范围

**In Scope**:

- `_lib/deferral_registration.py`：
  - **文档终态判定**：`.rddf/improvements/*.md` 按**既有** `_lib.dashboard.improvement_status.classify_improvement_status(状态值)`
    ⇒ 静默集合 = `is_terminal=True` **或** `label == "已推迟"`（deferred = 已被显式登记）；
    `.rddf/reviews/**` 一律按**历史审查留痕**（终态）—— 活跃性只由 improvements 面决定；
  - **登记目标识别**（任一形态即算已登记）：`已登记：<slug>` / `backlog：<topic>` /
    行内反引号包裹的 kebab-case slug **且该 slug 在 `.rddf/improvements/` 真实存在**（`has_registration_target(line, project_root=None)`）；
  - **「引用 vs 使用」判别**：措辞出现在引号（`「」` / `""`）、反引号代码形态、
    或作为**术语被列举**的行上 ⇒ **不构成 deferral**；
  - **签名兼容**：`scan_text(text, path="")` 与 `is_registered(line)` 的签名与行为不变；
    终态判定只在 `scan_project` 层（能拿 project_root）；
  - `stale_exemptions` 改用**同一套有效扫描**（含终态 + 登记形态判定）；
- `skills/rdd-doctor/scripts/checks/deferral_registration_check.py`：
  WARNING 只报 **improvements 面活跃文档**的裸 deferral；
  终态文档的未登记 deferral 归为**一条 INFO**（字段契约：`count` + `census_path`），不逐条刷屏；
- **普查文档 `docs/audit/deferral-registration-census-2026-12-24.md`**（**用户交付物**）：
  逐条列 `来源文档` / `行号` / `短语` / `文档终态判定` / `建议动作`，供 planner 决定哪些欠账需要补载体
  （**不代写** improvement）；落在 `SCAN_DIRS` 之外 ⇒ 不被扫描；
- 豁免清单 `.rddf/deferral-exemptions.txt`：机制保留，**不再新增条目**；本次可清理已失效条目；
- 守卫测试（终态判定 / 登记形态三则 / 假 slug 不算登记 / 引用不算 deferral / reviews 面规则 / 签名兼容 / stale 交互 / INFO 契约）。

**Out of Scope**:

- 不改 deferral **约定**本身（措辞清单、两种登记形式、必须带目标的规则均不动）；
- 不改其它 doctor category 的判定；
- 不自动为终态文档里的历史 deferral **创建** improvement（代写欠账 = 越权；只出普查清单，由 planner 决策）；
- 不动 governance 面（`~/.config/opencode/**`）。

## Why

**症状 6：doctor 的巡检信号被单一类别淹没。**

`rddf doctor` 实测：70 WARNING 中 **60** 条来自 `deferral-registration`，占 **86%**；
其余真信号（`migration-residue` 2 条、`plan-tdd` 2 条、`ai-context-bootstrap` 1 条、
`roadmap-backup.stale-snapshot` 1 条）被淹没在噪声里。

逐条复算（`_lib/deferral_registration.py::scan_text` + 豁免清单，2026-12-24）⇒ **60 条**
（扫描面 **566** 个 markdown；豁免清单里的 33 个历史文件若不豁免将贡献 **90** 条；
存量报告 `.rddf/state/.doctor-report.json`（2026-12-23 14:35 生成）记 59 条，差 1 条为此后新增文档所致），
分布：`.rddf/improvements/` 37 条 + `.rddf/reviews/` 23 条。

⇒ 60 条噪声由**三个叠加原因**构成：

**原因 A（主因）：终态文档的历史 deferral 被当成活跃欠账。**
扫描面 `SCAN_DIRS = (".rddf/improvements", ".rddf/reviews")`（`_lib/deferral_registration.py:44-47`）
覆盖目录下**全部** markdown，不区分文档状态。实测样本全部来自**已完成/已归档**文档：
`fix-archive-sibling-commit-semantics.md`（已归档）、`fix-rdd-quick-closeout-gaps.md`（已归档）、
`adr-0066-worktree-state-root-disposition.md`（ADR 评审，已签批）、以及各 `*-verify.md` 验收报告。
这些文档里的「另案」是**当时的留痕**，不是今天还要还的欠账 —— 2026-11-27 之所以「零噪音」，
是因为当时只有 33 个文件被登记进豁免清单；此后每新增一个提到「另案」的归档文档，就多一条常驻 WARNING。

**原因 B（次因）：登记目标的识别形式过严 ⇒ 假阳。**
`is_registered()` 只认 `TARGET_MARKER_RE = r"(?:已登记|backlog)\s*[:：]\s*[^）\n]+"`（`:41`），
即必须是「已登记：/backlog：」+ 内容。实测 13 条的行内**已经指向了具体载体**，只是形式不同：

| 实测行 | 形式 |
|---|---|
| `.rddf/reviews/add-delegate-session-leak-visibility-verify.md:44` | `… 按 proposal 另案 backlog`（backlog 形态，无冒号） |
| `.rddf/improvements/add-worktree-script-smoke-matrix.md:71` | `… → 已另案 \`fix-worktree-stat…\``（反引号 slug） |
| `.rddf/improvements/add-worktree-script-smoke-matrix.md:129` | `## 具名 gap（本提案不做，须另案：\`fix-worktree-state-write-target\`）`（冒号 + slug） |

⇒ 这些不是「无载体的欠账」，而是「载体已存在但写法不统一」⇒ 报成 WARNING 是误判。
**关键**：放宽不能变成「随便写个字就算登记」—— 载体必须**真实存在**（slug 在 `.rddf/improvements/` 有对应文件）。

**原因 C（第三类假阳，本批自产证据）：措辞被**引用**而非**使用**。**
扫描器只看「行内是否出现措辞」，不看它是在**欠账登记**还是在**讨论这个约定本身**。
本批在起草本稿时即被实测命中：本稿**没有任何一条真实 deferral**（它只是在解释约定、列举措辞形态），
却被报出 **9 条** WARNING（`来源:` 行 1 条 + `## 架构依据` 1 条 + `## Why` 3 条 +
「实测形态」表 3 条 + `## Acceptance` 的 AC-2/AC-3 各 1 条）⇒ 全部是**引用**。
⇒ 扫描器必须区分「使用」与「引用」：引号（`「」`/`""`）、反引号代码形态、或作为**术语被列举**的出现，不构成 deferral。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **(A) 三条根因各修一处**：终态判定（improvements 按状态词表 / reviews 按面级规则）+ 登记形态精确化 + 引用不算 deferral | 缺一不可 | **推荐**：三条根因各对应一处实现偏差；终态文档的历史 deferral 仍进普查清单（不丢） |
| (B) 只扩豁免清单（把 60 条所在文件全登记） | 沿用现机制手工续登 | 拒绝：**每新增一个归档文档就要手工续登一次** ⇒ 噪音必然复发（2026-11-27 → 2026-12-24 已实证复发） |
| (C) 给 doctor 加「忽略 `.rddf/reviews/`」 | 缩小扫描目录 | 拒绝：会连带丢掉**验收报告里的范围外欠账**（那正是最该被看见的一类）—— 正确做法是**降级为 INFO + 进普查**，不是丢弃 |

**推荐 (A)**。

### 具体动作

1. `_lib/deferral_registration.py`：
   - `is_terminal_document(path, project_root)`：
     - `.rddf/improvements/*.md` ⇒ `_lib.dashboard.improvement_status.classify_improvement_status(状态值)`
       ⇒ `is_terminal=True` **或** `label == "已推迟"`（**复用既有分类器**，不复制词表）；
     - `.rddf/reviews/**` ⇒ **恒终态**（历史审查留痕面）；
   - `has_registration_target(line, project_root=None)`：
     `已登记：` / `backlog：` 标记 **或**（`project_root` 给出时）行内反引号 slug 且 `.rddf/improvements/<slug>.md` **真实存在**；
   - `is_quoted_mention(line)`：措辞出现在引号 / 反引号代码形态 / 术语列举行 ⇒ **不是 deferral**；
   - `scan_project`（唯一拿得到 project_root 的层）做终态分流：`terminal_findings` 与 `active_findings` 分开返回；
   - `scan_text(text, path="")` 与 `is_registered(line)` 的签名与行为**保持不变**（既有测试不破）；
   - `stale_exemptions` 改用与 `scan_project` 同一套有效扫描。
2. `skills/rdd-doctor/scripts/checks/deferral_registration_check.py`：
   - WARNING 只报 improvements 面**活跃**文档的裸 deferral；
   - 终态文档的未登记 deferral 归为**一条 INFO**（字段：`count` + `census_path`），不逐条刷屏。
3. 普查文档 `docs/audit/deferral-registration-census-2026-12-24.md`（**用户交付物**）：
   逐条列 `来源文档` / `行号` / `短语` / `文档终态判定` / `建议动作`；供 planner 决定哪些欠账要补载体（**不代写**）。
4. 豁免清单：机制保留；本次清理已失效条目（终态文档命中后不再需要豁免）。
5. 守卫测试（`tests/unit/`）：
   - 三种登记形态均不报；**假 slug**（improvements 目录不存在）**仍报**；
   - 活跃 improvement 里的裸 deferral **必报**；reviews 面的同类内容**不报 WARNING**（进普查）；
   - 终态判定（复用既有分类器）：本仓样本 `已拆分并全部交付` / `已实施**` / `已完成并归档… · 原记录：待审查` / `已合并` / `已取代` / `已拒绝` / `已作废` ⇒ `is_terminal=True`；
     `已推迟` ⇒ `is_terminal=False` 且 `label == "已推迟"` ⇒ **进静默集合**（已显式登记）；`待审查` / `已批准` ⇒ 不命中静默集合；
   - **引用不算 deferral**：引号 / 反引号 / 术语列举三种形态不报；同文档内未加引号的裸措辞**仍报**（判别力靠形态不靠位置）；
   - 签名兼容：`scan_text(text, path)` / `is_registered(line)` 的既有断言仍绿；
   - `stale_exemptions` 与终态过滤的交互（终态文件被豁免后不再恒「可清理」）。

## Acceptance

- [ ] **AC-1（噪声归零）**：本仓 `rddf doctor` 的 `deferral-registration` **WARNING 数 = 0**（存量基线 **60**；规划批已就本稿自身登记 1 条豁免，不计入基线）；其余 category 的 finding 数**不减少**（不被吞）
- [ ] **AC-2（守卫力保留）**：在一个**活跃** improvement 草稿里加一行裸 deferral ⇒ `rddf doctor` **必红**（WARNING ≥ 1）；移除后恢复 0
- [ ] **AC-3（登记形态三则）**：行内 `已登记：<slug>` / `backlog：<topic>` / 行内反引号 slug（该 slug 在 `.rddf/improvements/` 存在）⇒ 均**不报**
- [ ] **AC-4（假载体不算登记）**：行内反引号 slug 但 `.rddf/improvements/<slug>.md` **不存在** ⇒ **仍报**（防止「随便写个字就算登记」）
- [ ] **AC-5（终态判定 + reviews 面规则）**：① improvements 面（复用既有分类器 `_lib/dashboard/improvement_status.classify_improvement_status`）：
     `已拆分并全部交付` / `已实施**` / `已完成并归档… · 原记录：待审查` / `已合并` / `已取代` / `已拒绝` / `已作废` ⇒ 静默；
     `已推迟` ⇒ `is_terminal=False` 且 `label == "已推迟"` ⇒ **也进静默集合**（已显式登记）；
     `待审查` / `已批准` ⇒ 不静默（活跃）；② `.rddf/reviews/**` 的裸 deferral **不计 WARNING**（进普查）；③ `状态:` 缺失或无法解析的 improvements 文档 ⇒ **保守报出**（fail-closed）
- [ ] **AC-6（普查不丢 + 文档自身不被扫）**：`docs/audit/deferral-registration-census-2026-12-24.md` 落盘，字段齐全（`来源文档` / `行号` / `短语` / `文档终态判定` / `建议动作`），条数 == 清单条数；该文档**自身计入 0 条 finding**（不在 `SCAN_DIRS`）；doctor 的 INFO 汇总含 `count` 与该文档路径
- [ ] **AC-7（引用不算 deferral）**：措辞出现在引号 / 反引号代码形态 / 术语列举行的**活跃**文档 ⇒ **不报**；**未加引号的裸措辞**在同一文档内 ⇒ 仍报（判别力不靠位置靠形态）
- [ ] **AC-8（豁免清单不再增长 · 可机判）**：`git diff -- .rddf/deferral-exemptions.txt` 的**新增行数 == 0**（规划批已登记的 1 条除外）；已失效条目清理后 AC-1 仍成立
- [ ] **AC-9（签名兼容 + stale 交互）**：`tests/unit/test_deferral_registration.py` 既有断言（`scan_text(text, path)` 两参调用、`is_registered(line)`）**全绿**；`stale_exemptions` 在终态文件上不再恒判「可清理」
- [ ] **AC-10（守卫能红）**：把终态判定改成恒 `False` ⇒ AC-1 必红（回到 60）；把 slug 存在性检查去掉 ⇒ AC-4 必红；把「引用不算 deferral」判别去掉 ⇒ AC-7 必红（三处各做一次变异验证，命令与输出写入 `.rddf/reviews/fix-deferral-registration-noise-verify.md`）
- [ ] **AC-11（门）**：`python3 -m pytest tests/unit/ -q` 绿 + `./test.sh --gates` 绿；改本 improvement 正文须同 commit 刷新语料快照（`git add` 后 `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`，再 `python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q` 绿）—— **本批 4 个 change 并行时由最后归档的那个统一刷新**

## Capabilities

- **MUST**：`deferral-registration` 的 WARNING 只针对 **improvements 面活跃文档**的未登记 deferral。
- **MUST**：登记目标的识别覆盖三种形态（`已登记：` / `backlog：` / 指向**真实存在**的 slug）。
- **MUST**：终态文档的历史 deferral 进入普查清单，**不被静默丢弃**；普查文档是用户交付物（供立项输入）。
- **MUST NOT**：不得放宽到「行内出现任意反引号即算登记」（载体必须真实存在）。
- **MUST NOT**：不得改 deferral 约定本身（措辞清单 / 两种登记形式 / 必须带目标）。
- **MUST NOT**：不得新建或复制终态词表（必须复用 `_lib/dashboard/improvement_status.py::classify_improvement_status`）。

## Impact

- 触及：`_lib/deferral_registration.py`、`skills/rdd-doctor/scripts/checks/deferral_registration_check.py`、
  **新建** `docs/audit/deferral-registration-census-2026-12-24.md`（产品模块零新增：终态判定复用既有分类器）、
  `.rddf/deferral-exemptions.txt`（可能清理）、`tests/unit/`。
- 不受影响：其它 doctor category、约定文案、CI 工作流、openspec 产物、治理面。
- 风险：中 —— 降噪会掩盖「终态文档里的欠账确实没载体」这一真实风险 ⇒ 用普查清单（AC-6）+ 保守判定（AC-5 ③ fail-closed）兜住；
  普查清单的补载体决策属 planner，不在本 change 内。
- 关联：`objective-proposal-lifecycle-truth` 的 U6（deferral 载体）同源 —— 本稿是它的**回归修复**，不重开 U6 的设计；
  与 `fix-v4-recommender-ladder-routing` **无依赖**（两者都复用 `_lib/dashboard/improvement_status.py`）⇒ 4 个 change 可全并行。
- 回滚：`_lib/deferral_registration.py` + doctor check revert（普查文档可保留，不影响行为）。
