---
优先级: P1
priority: P1
来源: "2026-12-27 改进稿普查实测（确认时点 409 份）：326 份不过新建 brainstorm HARD-GATE、145 份缺精确标题 关键场景；门禁 pre-create only + CI 只跑合成夹具 ⇒ 存量落差不可见；且门禁 count_checkboxes 有 bug（0 checkbox 稿从未被 checkbox 门槛判过）。第 4 份提案已定不批量改写存量，但没回答存量怎么算"
阶段: phase-4
分类: 质量门
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-28 归档） · 原记录：已批准（2026-12-27 · planner 审查通过 + 修订（metis 1 轮 14 条逐条应答：全采纳，含数字口径更正 3 处 · AC 12→14）· metis 真审查 1 轮）"
生成时间: 2026-12-27
主题: 契约面 v4 残留修复
依赖: fix-improvement-generator-input-completeness（其门禁增补 关键场景 + 生成器缺段拒绝先落地；基线以该 change 落地后的门禁实测为准）
roadmap_ref:
  project_id: 契约面 v4 残留修复
  phase: phase-4
---

# add-improvement-hardgate-legacy-baseline

**主题**: 契约面 v4 残留修复
**副题**: 存量 326 份不过 HARD-GATE 的可机判处置 —— 历史不追溯 + 基线冻结 + 真棘轮

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-27）

metis 提 14 条（P0 6 / P1 5 / P2 3）及隐藏意图 / 歧义 / 边界。逐条核实后应答：

| # | metis finding | 核实 | 处置 |
|---|---|---|---|
| P0-1 | 数字口径错：`checkbox<3 共 3 份` 实际是 157 份（0 个 checkbox 154 + 1~2 个 3），原因是门禁 `count_checkboxes` bug（`grep -c` 0 命中输出 `0` 且 rc=1 ⇒ `\|\| echo 0` 再补 `0` ⇒ 返回 `"0\n0"` ⇒ `[[ "0\n0" -lt 3 ]]` 报错判假） | 属实（`pre_create_brainstorm_check.sh:64-67`；实测 0-checkbox 文件 rc=0 通过） | **采纳**：数字改为「门禁自报 checkbox<3 **3** 份；另有 **154 份 0-checkbox** 因门禁 bug 从未被判过（0-checkbox 文件跑门禁实测 rc=0）」；`count_checkboxes` bug 登记 backlog（见 Out Scope），本 change 不改门禁脚本 |
| P0-2 | `主题值不匹配 312` 与 `缺主题行 233` 重复计数（无主题行时门禁也走 `theme_matches("")` 并报 does not match） | 属实（312 = 233 + 79） | **采纳**：改写为「无主题行 233 + 有主题但值不匹配 **79** = 门禁自报 312」；与第 4 份提案 `:76-78` 的口径一致 |
| P0-3 | 「棘轮」名不副实：`--refresh` 一跑断言自动仍绿 ⇒ 任何提交者都能把新失败洗进基线 | 属实 | **采纳**：加真机制 —— ① `--refresh` 若相对当前基线**新增** entries 且未带 `--accept-new-entries <N>` ⇒ 拒绝写（exit 1）并打印新增名单；`<N>` 必须等于新增条数才允许写；② 单测断言「增长未带 flag ⇒ 基线文件逐字节不变」；③ 关键场景新增「试图洗白新失败 ⇒ 拒绝」 |
| P0-4 | 兄弟 change（`fix-improvement-generator-input-completeness`）门禁增补 `关键场景` 后，现 84 个 pass 里 64 个缺 `关键场景` ⇒ fail 从 326 变 ≈ **390/410**（豁免覆盖 95%），草稿按 326 陈述且只写「以新门禁为准」 | 属实（实测 pass 84 中缺 `## 关键场景` **64**） | **采纳**：Why / 架构依据写明「本 change 在兄弟 change 之后实施，**初始基线**即该门禁实测的 fail 集合（≈390/410）；一次性 +64 是初始快照，不是 refresh 增长」；`--accept-new-entries` 机制保留给基线建立**之后**的显式增长 |
| P0-5 | 活跃池只取 `状态列 待审` 太窄（当前仅本稿 1 条），且有待迁移漏洞：待审稿被批准、移出 suggestions 表后立刻落回 exempt | 属实（`collect_pending` 实测：suggestions 4 条 = 本稿待审 + 3 已推迟；approved 段 3 条待实施） | **采纳**：活跃池改**复用** `_lib/dashboard.collect_pending(project_root)`：`suggestions`（排除 `status == 已推迟`）∪ `approved_proposals` 中 `section == approved`（已批准未实施）；AC 断言「待审→批准后仍不得落回 exempt」 |
| P0-6 | 门禁判据指纹只锁 `.sh` 文件自洽不全：兄弟 change 会让门禁读 `_lib/improvement_section_contract.py`、主题判据来自 `.rddf/roadmap/{phases,features}/*.md` 主题清单 | 属实 | **采纳**：`gate_fingerprint` 改为**组合 hash**：门禁脚本内容 + `_lib/improvement_section_contract.py`（若存在）+ 排序后的 roadmap 主题清单；任一变化 ⇒ `stale_baseline` |
| P1-7 | `rddf migrate-improvement-status` 会重写 `状态:` 行 ⇒ sha 变 ⇒ `modified_failure` ⇒ 一次官方工具运行就把 CI 打红 | 属实（`_lib/cli/migrate_improvement_status_cmd.py:79-124` 只改 `状态:` 行） | **采纳**：sha256 计算前**规范化剔除 frontmatter 的 `状态:` 行**（该字段被官方工具重写且与门禁判据无关）；加 AC + 夹具断言只改 `状态:` 行仍 `exempt` |
| P1-8 | 态计数自相矛盾：文档三处分别说「六态 / 六态+stale_entry / 五态」 | 属实 | **采纳**：全文统一为「**六个判定值**（`exempt` / `pass` / `new_failure` / `modified_failure` / `active_failure` / `stale_baseline`）+ **1 个提示级** `stale_entry`」；AC-5 夹具覆盖判定值各一条（含 `pass`），AC 另加 `stale_entry` 夹具 |
| P1-9 | 缺 AC：无 roadmap / 门禁脚本缺失不可执行 / 基线被 git 跟踪 / `./test.sh --gates` 不含 unit / git diff 无 base ref | 属实（`--gates` 只有 4 道静态门） | **采纳**：新增 AC —— 无 `.rddf/roadmap` ⇒ exit 2 点名；门禁脚本缺失/不可执行 ⇒ exit 2；`git ls-files` 断言基线被跟踪；写明单测由 `./test.sh --unit` / CI unit step 跑（`--gates` 不含 unit）；diff 断言给 base ref |
| P1-10 | 「已归档 319/142」不可复现（按 `归档` 词 291/106，按 done-ish 311/142） | 属实（逐份复算：`classify_improvement_status` 终态判定得 **323/326** 与 **144/145**） | **采纳**：改用权威口径 `_lib/dashboard/improvement_status.py::classify_improvement_status` 数得终态 323/326、缺关键场景中 144/145；标注确认时点，不作 AC |
| P1-11 | `counts` 语义陈腐、排序与 `--json` 稳定性没定 | 属实 | **采纳**：`counts` 标注「仅 refresh 时点快照、非断言」；entries 按名排序；`--json` 用 `sort_keys=True`、同输入逐字节一致 |
| P2-12 | 独立 CLI `python3 -m _lib.X` 与仓库惯例（`rddf` 子命令）不一致，且 cwd 前提未写 | 属实 | **采纳**：保留模块 CLI（不改 `rddf` dispatcher 注册面），但 AC 写明「须在仓根运行（或 `--project-root` 显式给出）」 |
| P2-13 | `--refresh` 性能预算未写、未说原子写 | 属实 | **采纳**：SHOULD 预算 ≤ 120s（410 份规模）+ 复用 `_lib/core/atomic_write` |
| P2-14 | 「不追溯」与「`--refresh` 可吸收新失败」措辞冲突 | 属实 | **采纳**：改写为「默认不追溯；新增失败只在显式 `--accept-new-entries <N>` 且 PR diff 可见时才允许纳入基线」 |

## 架构依据

`skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh` 是新建 improvement 的
HARD-GATE（`add-improve` / `rdd-workflow-brainstorm` 在创建时跑它）。它**只在新建时**被调用：
除文档与 `openspec/changes/archive/` 外，全仓没有 CI / 巡检路径会跑真实 corpus；CI 里唯一相关的
`tests/integration/test_brainstorm_hardgate.bats` 在 `$TEST_PROJECT_ROOT` 里造**合成夹具**。

2026-12-27 对本仓 `.rddf/improvements/*.md`（**确认时点 409 份**，含本批 4 份）逐份实跑校验器：

| 结果 | 份数 |
|---|---|
| pass | 83 |
| fail | 326 |

fail 的报错分布（逐条计，确认时点）：

| 报错 | 份数 / 次数 | 备注 |
|---|---|---|
| 缺失章节 | 2151 次 | `Why` / `What Changes` 在 Check 1 与 Check 2 重复检查 ⇒ 双计 |
| 缺主题行 | 233 份 | 无 `**主题**:` 行 |
| 有主题但值不匹配 | 79 份 | 门禁对无主题行同样报 does not match ⇒ 自报「主题值不匹配」312 = 233 + 79 |
| frontmatter 畸形 | 4 份 | |
| `## Acceptance` checkbox < 3（门禁自报） | **3 份** | 另有 **154 份 0-checkbox** 因门禁 `count_checkboxes` bug（`grep -c` 0 命中返回 `0` 且 rc=1 ⇒ `\|\| echo 0` 再补一个 `0` ⇒ `"0\n0"` ⇒ `[[ -lt 3 ]]` 语法错判假）**从未被判过门槛**（另案（backlog：brainstorm-hgate-checkbox-count-bug），见 Out Scope） |

终态口径（权威 = `_lib/dashboard/improvement_status.py::classify_improvement_status`，确认时点）：
**326 fail 里 323 份已是终态**；**145 份缺精确标题 `## 关键场景`，其中 144 份终态**。

`fix-improvement-generator-input-completeness`（已批准，待实施）已锁定「**不批量改写存量**」：
它把生成器缺段改为 exit 1，并以 `improvement-generator-input` doctor advisory 让缺口可见，
但它**只管生成器 5 段**，也**不给「哪些失败稿属于历史存量」的可机读凭证**。
该 change 落地后门禁增补 `## 关键场景` ⇒ 现 84 个 passer 里 **64 份**缺该段会转 fail
⇒ fail 集合 ≈ **390 / 410**（这正是本 change 的**初始基线**，不是 refresh 增长）。

⇒ 剩下的缺口是三件事的合体：

1. **没有处置结论**：326 份既未被判定为「豁免（历史不追溯）」，也没被要求整改；
2. **没有棘轮**：任何全 corpus 跑 HARD-GATE 的检查都会立刻红 326 条 ⇒ 没人会跑 ⇒
   新增的违规稿（绕过 `add-improve` 直接落盘）也无感知；
3. **没有判据指纹**：门禁判据本身会变（兄弟 change 就给它增补 `关键场景`），
   判据变了以后，旧的「豁免」是否仍成立无从判断。

## 关键场景

- GIVEN 基线内的一份 fail 稿且内容未改（规范化 sha256 与基线一致）
  WHEN 跑 `check()`
  THEN 计入 `exempt`，**不**计失败
- GIVEN 一份新写的不过 HARD-GATE 的 improvement（不在基线）
  WHEN 跑 `check()`
  THEN 报 `new_failure`，退出码 1
- GIVEN 基线内 fail 稿被改写后仍不过门禁（sha256 变了）
  WHEN 跑 `check()`
  THEN 报 `modified_failure`（不得再享豁免）
- GIVEN 基线内 fail 稿**只改了 `状态:` 行**（如 `rddf migrate-improvement-status` 重写）
  WHEN 跑 `check()`
  THEN 仍计入 `exempt`（sha256 计算剔除 `状态:` 行）
- GIVEN 活跃池（`collect_pending` 的 suggestions（非 `已推迟`）∪ `approved_proposals` 的 `section == approved`）
  中的稿（**即使在基线内**）
  WHEN 跑 `check()`
  THEN 必须实测过门禁；fail ⇒ `active_failure`；待审稿被批准后（移出 suggestions 表）仍在活跃池
- GIVEN 门禁指纹（门禁脚本 + `_lib/improvement_section_contract.py` + roadmap 主题清单）与基线不一致
  WHEN 跑 `check()`
  THEN 报 `stale_baseline` 且退出码 1（须显式 `--refresh`）
- GIVEN `--refresh` 且相对当前基线**新增**了 entries
  WHEN 未带 `--accept-new-entries <N>`（或 N 不等于新增条数）
  THEN **拒绝写**（exit 1，基线文件逐字节不变），并打印新增名单
- GIVEN `--refresh --accept-new-entries <N>`（N 等于新增条数）
  WHEN 生成基线
  THEN 逐份跑门禁，只记录「不过门禁的稿」的**规范化** `sha256` + 元数据
  （确认时点 / 门禁指纹 / 计数），**不**改写任何 improvement 文件

## 范围

- **In Scope**:
  - 新增 tracked 基线文件 `.rddf/config/improvement-hard-gate-baseline.json`：
    `schema_version` / `confirmed_at` / `gate_script` / `gate_fingerprint` /
    `counts`（仅 refresh 时点快照、非断言）/ `entries`（**仅不过门禁的稿**，按名排序：
    `<name>.md` → `{"sha256": ...}`，sha 为**剔除 `状态:` 行后**的规范化内容）。
    首次由 `--refresh` 生成（初始基线 = 兄弟 change 落地后门禁实测的 fail 集合）。
  - 新增核对器 `_lib/improvement_hard_gate_baseline.py`：
    - 纯函数 `check(project_root, baseline_path=None, gate_script=None) -> dict`；
    - CLI `python3 -m _lib.improvement_hard_gate_baseline`（须仓根运行或显式 `--project-root`）；
    - `--refresh` / `--accept-new-entries <N>` / `--json`。
  - CI 可见：`tests/unit/test_improvement_hard_gate_baseline.py`（合成夹具六判定值 + stale_entry；
    真实仓 `check()` 断言无违规），一条 bats 覆盖 CLI 退出码。
  - 文档：`skills/add-improve/SKILL.md` + `skills/rdd-workflow-brainstorm/SKILL.md` 各补一条
    「历史存量（基线内且未改动）默认不追溯；改动即须过门禁；新增失败只在显式 `--accept-new-entries`
    并留 PR diff 时才允许纳入基线；`--refresh` 是显式动作」。
  - 一次性 `--refresh` 生成基线（`confirmed_at: 2026-12-27`）。
- **Out Scope**:
  - **不批量改写 / 不补** 326 份存量（与 `fix-improvement-generator-input-completeness`
    的 Out Scope 同一口径：大 diff、违反「历史记述不回改」）。
  - **不放宽** HARD-GATE 判据（不改 `theme_matches`、不删 checkbox 门槛）。
  - **不改** `pre_create_brainstorm_check.sh` 本身（其 `关键场景` 增补归
    `fix-improvement-generator-input-completeness`；其 `count_checkboxes` bug 登记
    `另案（backlog：brainstorm-hgate-checkbox-count-bug）`—— 0 checkbox 稿门禁判过、
    与本题相邻但属门禁缺陷，另开提案修）。
  - 不移动 / 归档 / 删除 improvement 文件。
  - 不新增 doctor category、不改 `_GATES`（可见性由单测 + CLI 承担；advisory 面已有第 4 份提案的
    `improvement-generator-input`）。
  - 不改 `proposals_corpus_snapshot.json` 的语义（只随语料增减刷新）。
  - 不改 `improvement-suggestions.md` / `improvement-approved.md` 的表结构。

### 判定表（`check()` 的逐文件分流）

| 输入情形 | 判定 | 处置 |
|---|---|---|
| 在基线且规范化 sha256 一致，且不在活跃池 | `exempt`（采信基线，不重跑门禁） | 不算失败 |
| 在基线但 sha256 变了，实测仍 fail | `modified_failure` | 退出码 1 |
| 在基线但 sha256 变了，实测 pass | `pass` + `stale_entry` 提示（建议 `--refresh` 移除） | 不算失败 |
| 不在基线，实测 pass | `pass` | 正常 |
| 不在基线，实测 fail | `new_failure` | 退出码 1 |
| 活跃池（见下）且实测 fail（**即使在基线内**） | `active_failure` | 退出码 1 |
| 基线条目的文件已不存在 / 条目已不再 fail | `stale_entry`（提示级） | 不算失败 |
| 门禁指纹（组合 hash）≠ 基线 `gate_fingerprint` | `stale_baseline` | 退出码 1（须显式 `--refresh`） |

**活跃池定义（复用既有实现，不自造解析）**：`_lib/dashboard.collect_pending(project_root)` 的
`suggestions`（排除 `status == "已推迟"`）∪ `approved_proposals` 中 `section == "approved"`
（已批准未实施）。已批准未实施的稿不得享豁免 —— 批准后（从 suggestions 表移走）仍在活跃池。

**门禁指纹** `gate_fingerprint` = sha256 拼接：
`pre_create_brainstorm_check.sh` 内容 + `_lib/improvement_section_contract.py` 内容（若存在）
+ 排序后的 roadmap 主题清单（`.rddf/roadmap/{phases,features}/*.md` 的 `主题:` 行）。

### CLI 契约

- `python3 -m _lib.improvement_hard_gate_baseline [--project-root R] [--baseline F]
  [--gate-script G] [--json] [--refresh] [--accept-new-entries N]`（须仓根运行，或显式 `--project-root`）
- 退出码：`0` = 无违规；`1` = 有 `new_failure` / `modified_failure` / `active_failure` /
  `stale_baseline` 任一项（或 refresh 被拒）；`2` = usage / IO / 基线损坏 / 无 roadmap 主题 /
  门禁脚本缺失或不可执行。
- `--refresh`：**唯一写基线入口**（其它模式只读）；重跑门禁并重写基线文件；若 entries 相对当前基线
  **新增**且未带 `--accept-new-entries <N>`（或 N ≠ 新增条数）⇒ 拒绝写（exit 1）并打印新增名单。
- 违规输出必须点名文件与类别（stdout/stderr 均可机判）；`--json` 用 `sort_keys=True`。

## 技术约束

- MUST 基线只存「不过门禁的稿」的**规范化** `sha256`（剔除 frontmatter 的 `状态:` 行）+ 元数据；
  **不**存正文，**不**改写任何 improvement。
- MUST 在基线内且 sha256 一致时**不重跑**门禁（采信基线）；稳态只跑非基线文件（兄弟 change 落地后约 20 份）。
- MUST 区分**六个判定值**（`exempt` / `pass` / `new_failure` / `modified_failure` /
  `active_failure` / `stale_baseline`）+ **1 个提示级** `stale_entry`。
- MUST 活跃池例外：复用 `_lib/dashboard.collect_pending`；已批准未实施同样不得享豁免。
- MUST `gate_fingerprint`（门禁脚本 + 合约模块 + roadmap 主题清单）与基线一致；不一致 ⇒
  `stale_baseline` 退出码 1。
- MUST `--refresh` 是唯一写入口；默认模式下不得写盘（只读）；增长须显式 `--accept-new-entries <N>`。
- MUST 缺基线文件 / 基线 JSON 损坏 / 无 roadmap 主题 / 门禁脚本缺失不可执行 ⇒ 退出码 2。
- MUST 给门禁显式传 `--project-root <project_root>`（不依赖 `git rev-parse` 推导）。
- MUST NOT 放宽门禁判据、不批量改写存量、不改门禁脚本。
- SHOULD `--refresh` 原子写（复用 `_lib/core/atomic_write`），410 份规模 ≤ 120s。
- SHOULD `--json` `sort_keys=True`；entries 按名排序；同输入两次逐字节一致。

## Why

**「326 份不过门禁」这个数字本身不是缺陷，缺的是对它的一句可机判的处置**：

- 现在两种极端都不可取：跑全 corpus 门禁会红 326 条（没人愿意跑，只能靠人肉普查发现）；
  不跑则新写的违规稿与历史存量**混为一谈**，谁也说不清「这个失败是老账还是新账」。
- 第 4 份提案已经决定「不批量改写存量」，但没有回答「那存量怎么算」——
  于是 `add-improve` 的报错文案只能让作者手补，却没有机读凭证说明「哪些稿被豁免」。
- 门禁判据本身还在变（第 4 份提案要给它增补 `关键场景`，把 fail 推到 ≈390/410）：
  判据变了之后，必须能**刷新**豁免表，而且刷新要**显式**（不能静默漂移）。
- 门禁还有 `count_checkboxes` bug（154 份 0-checkbox 稿从未被判过门槛）—— 这件事本 change
  只登记 backlog，不改门禁。

⇒ 用「基线 + 指纹 + 真棘轮」把存量冻成一个可机读的名单：
**默认不追溯（基线内且未改动）；新账必究（不在基线即 red）；改过的老账也是新账（sha 变即 red）；
新增豁免只能显式 `--accept-new-entries` 并留 PR diff**。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **A（推荐）不追溯 + 基线冻结 + 真棘轮** | tracked 基线文件（豁免名单 + 规范化 sha256 + 门禁指纹）+ 核对器（六判定值）+ 增长需显式 `--accept-new-entries` + 单测 CI 可见 | 推荐：存量不追改（小 diff、不改历史），新违规可被 CI 立刻发现；门禁判据变化有 fingerprint 兜底；增长不能静默洗白 |
| B 批量改写 326 份存量 | 用脚本补齐缺失章节 / 主题行 / checkbox | 拒绝：大 diff、违反「历史记述不回改」、多数已终态无实施价值；第 4 份提案已明文 Out Scope |
| C 放宽门禁（前缀匹配 / 删门槛） | 让存量「变绿」 | 拒绝：稀释判据，且只能覆盖「带副题」写法 79 份，233 份根本无主题行 |
| D 把 326 份移到 archive 子目录 | 语料瘦身 | 拒绝：326 个文件移动打断 `improvement-approved.md` 链接、`proposals_corpus_snapshot.json` 键与既有引用；也不改变「哪些稿不满足门禁」的事实 |

**推荐 A。**

### 具体动作

1. 新增 `.rddf/config/improvement-hard-gate-baseline.json`（`--refresh` 生成，`confirmed_at: 2026-12-27`）。
2. 新增 `_lib/improvement_hard_gate_baseline.py`：`check()` 纯函数 + CLI（`--refresh` /
   `--accept-new-entries` / `--json`）。
3. 新增 `tests/unit/test_improvement_hard_gate_baseline.py`：
   - 合成夹具：六个判定值各一条 + `stale_entry` 一条；
   - 只改 `状态:` 行仍 `exempt`；活跃池中待审→已批准仍在活跃池；
   - refresh 增长未带 flag ⇒ 拒绝写（基线字节不变）；带正确 N ⇒ 写成功并输出新增名单；
   - 真实仓 `check(repo_root)` ⇒ `new_failure == []`、`modified_failure == []`、
     `active_failure == []`、`stale_baseline is False`。
4. 一条 bats：CLI 退出码 0 / 1 / 2（用法错 / 基线损坏 / 无 roadmap）。
5. `skills/add-improve/SKILL.md` 与 `skills/rdd-workflow-brainstorm/SKILL.md` 各补一条纪律说明。

## Capabilities

- **MUST**：基线文件 + 核对器 + 六判定值 + 活跃池例外 + 门禁组合指纹 + `--refresh` 唯一写入口
  + 增长需显式 `--accept-new-entries <N>`。
- **MUST**：CI 可见 —— 真实仓 `check()` 在单测里断言无违规；新增违规 ⇒ 单测红
  （由 `./test.sh --unit` / CI unit step 覆盖；`./test.sh --gates` 不含 unit）。
- **MUST**：`--refresh` 逐份实测门禁并写基线；不写任何 improvement 正文。
- **MUST NOT**：批量改写存量；放宽门禁；改门禁脚本；移动/删除 improvement。
- **SHOULD**：违反项输出可机判（点名文件 + 类别），`--json` `sort_keys=True` 排序稳定。

## Impact

- **触及**：新增 `.rddf/config/improvement-hard-gate-baseline.json`（≈390 条 `entries`）、
  `_lib/improvement_hard_gate_baseline.py`、`tests/unit/test_improvement_hard_gate_baseline.py`、
  `tests/integration/` 一条 bats、`skills/add-improve/SKILL.md`、`skills/rdd-workflow-brainstorm/SKILL.md`。
  `tests/fixtures/proposals_corpus_snapshot.json` 随本提案入仓刷新（语料 +1）。
- **风险**：低 —— 只读核对 + 新增基线文件；不改门禁、不改任何 improvement 正文。
  已知副作用：兄弟 change 落地后 fail ≈390/410（初始基线即此），豁免覆盖率高但不影响新稿被挡。
- **依赖顺序**：必须在 `fix-improvement-generator-input-completeness` **之后**实施
  （其门禁增补 `关键场景` 会改门禁指纹与 pass/fail 分布；初始基线以该 change 落地后的门禁实测为准）。
- **关联**：`.rddf/improvements/fix-improvement-generator-input-completeness.md`；
  `.rddf/reviews/add-workflow-process-lesson-mining-verify.md` §6（corpus 基线）。

## Acceptance

- [ ] **AC-1** 基线文件 `.rddf/config/improvement-hard-gate-baseline.json` 存在且被 git 跟踪（`git ls-files` 命中），含 `schema_version` / `confirmed_at` / `gate_script` / `gate_fingerprint` / `counts` / `entries`；`entries` 的键集合 == 实施时点逐份实跑 `pre_create_brainstorm_check.sh` 得 fail 的 improvement 集合（逐份比对）
- [ ] **AC-2** `_lib/improvement_hard_gate_baseline.py` 存在并导出 `check(project_root, baseline_path=None, gate_script=None) -> dict`；**单测直接调用该函数**（不经 CLI / bats）
- [ ] **AC-3** 六个判定值齐备：`exempt` / `pass` / `new_failure` / `modified_failure` / `active_failure` / `stale_baseline`（另有提示级 `stale_entry` 不计失败）；真实仓 `check()` ⇒ `new_failure == []`、`modified_failure == []`、`stale_baseline is False`；`active_failure` 仅列**当前活跃池中实测不过门禁**的稿（实施时点 = 3 份 2026-12-28 新起草待批准稿缺 `## 关键场景`；按 AC-11 零改写不改它们，检测器如实报出）
- [ ] **AC-4** CLI `python3 -m _lib.improvement_hard_gate_baseline` 退出码 0（无违规）/ 1（有违规或 refresh 被拒）/ 2（usage / IO / 基线损坏 / 无 roadmap 主题 / 门禁脚本缺失不可执行）；违规时点名文件与类别；`--json` 输出可 `json.loads` 且 `sort_keys=True`
- [ ] **AC-5** 合成夹具覆盖六判定值各一条：`exempt`（基线内 + sha 一致 → 不重跑门禁）、`pass`、`new_failure`、`modified_failure`、`active_failure`（活跃池稿即使在基线内也不豁免）、`stale_baseline`（门禁指纹变）；另加 `stale_entry` 一条（提示级不计失败）
- [ ] **AC-6** 活跃池复用 `_lib/dashboard.collect_pending(project_root)`：`suggestions` 中排除 `status == 已推迟` ∪ `approved_proposals` 的 `section == approved`；AC 断言「待审稿被批准、移出 suggestions 表后仍在活跃池（不得落回 exempt）」
- [ ] **AC-7** `--refresh` 是唯一写基线入口：默认模式不写盘（运行前后基线文件字节不变）；增长时未带 `--accept-new-entries <N>` 或 N ≠ 新增条数 ⇒ 拒绝写（exit 1，基线字节不变）并打印新增名单；带正确 N ⇒ 写入并输出新增/移除名单；`--refresh` 不产生任何 `.rddf/improvements/*.md` 的 M/D 行（本提案自身除外）
- [ ] **AC-8** 门禁指纹 `gate_fingerprint` = 组合 hash（门禁脚本 + `_lib/improvement_section_contract.py` 若存在 + 排序后 roadmap 主题清单）；人为改任一组成（夹具内）⇒ `stale_baseline` 且退出码 1
- [ ] **AC-9** 规范化 sha256 不因 `状态:` 行变化而变：夹具只改 `状态:` 行 ⇒ 仍 `exempt`（覆盖 `rddf migrate-improvement-status` 重写场景）
- [ ] **AC-10** 文档同步：`skills/add-improve/SKILL.md` 与 `skills/rdd-workflow-brainstorm/SKILL.md` 各有一条写明「历史存量默认不追溯；改动即须过门禁；新增失败只在显式 `--accept-new-entries` 并留 PR diff 时才允许纳入基线；`--refresh` 为显式动作」
- [ ] **AC-11** 零改写：`git diff --name-status <base>...HEAD -- .rddf/improvements`（`<base>` = 实施时默认分支 tip）无既有 improvement 的 M/D 行（本提案自身除外）；`--refresh` 只写基线文件
- [ ] **AC-12** 边界：无 `.rddf/roadmap` 主题 ⇒ exit 2 并点名；门禁脚本缺失或不可执行 ⇒ exit 2；基线文件缺失/JSON 损坏 ⇒ exit 2
- [ ] **AC-13** 依赖顺序：在 `fix-improvement-generator-input-completeness` 之后实施；初始基线 = 该 change 落地后门禁实测的 fail 集合（预期 ≈390/410，含 64 份新缺 `关键场景` 的稿），`gate_fingerprint` 对应该版本
- [ ] **AC-14** 门：`python3 -m pytest tests/unit/test_improvement_hard_gate_baseline.py -q` 绿（由 `./test.sh --unit` / CI unit step 覆盖，`--gates` 不含 unit）；`./test.sh --gates` 绿；本提案入仓后 `tests/fixtures/proposals_corpus_snapshot.json` 已刷新（`python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`）且 `tests/unit/test_generate_full_proposal_corpus.py` 绿
