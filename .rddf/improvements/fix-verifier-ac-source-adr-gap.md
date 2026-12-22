---
优先级: P1
priority: P1
来源: "2026-12-20 验收覆盖缺口审计 G-1（.rddf/reviews/verify-gap-audit-2026-12-20.md）"
阶段: phase-2
分类: quality-gate
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-22 归档） · 原记录：待审查"
生成时间: 2026-12-20
主题: 阶段步骤化执行
依赖: ADR-0068, ADR-0034, ADR-0045, ADR-0060
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# fix-verifier-ac-source-adr-gap

**主题**: 阶段步骤化执行

## 阻塞声明

**已解除（2026-12-20）**：文末两条待决项由 `docs/adr/ADR-0068-gate-aggregator-single-source.md`
（D6/D7，oracle + critic 双审通过）裁决为 **`chosen: exclude + 映射闭合`** ⇒
`parse_acs` 保持**单源**（只读 proposal，不并入 ADR 条目）、verdict cache 的 `ac_source` 字段与
`schema_version` 演进按 D7 的口径执行。本稿可进入实施讨论与立项。

## 审稿记录

### 决策回填轮（2026-12-20，不占 metis 预算）

原稿的 `chosen: include` 前提被 `ADR-0068` D6 否决（并入会让 `classify.py:14,42` 系统性误判 ⇒ 白烧
ADR-0034 的 3 轮额度）⇒ 本稿 What Changes / Acceptance 的「条件式」全部改为**单一路径**
（exclude + 映射闭合），并补 V-4/V-5/V-6/V-7/V-8 五条可直接引用的判据。
**未再跑 metis**：本轮判据引自已过 oracle + critic 双审的 ADR，属决策回填而非重新做 gap 分析
（该 improvement 的 metis 预算总计 1 轮，已用尽）。⚠ 改动量已超原文件 1/3 ⇒ 若要补审需你明确批准。

### metis 第 1 轮（2026-12-20，四份合并，本份 1 轮在预算内）

逐条处置（承重结论已本会话复核）：

- **采纳 P0-1（同一稿自相矛盾）**：原 Out Scope「不改 verdict schema 字段」与 Impact「新增字段 + `schema_version` 2→3」
  直接冲突。已改写为「不改既有字段**语义**，允许新增 `ac_source` 并升版本」，并要求给出旧版本 cache 的迁移/拒绝口径
  （`_lib/verifier/cache.py:157-159` 未知版本 ⇒ fail-closed）。
- **采纳 P0-2（AC-2 预设了未决分支）**：原 AC 假定 architect 选「进」，若不进则整条作废 ⇒ 重演
  `fix-p3-verifier-gate.md` 被 metis 打回的「AC-1 不可满足」。已改成 `chosen` 条件式并补「不进」分支的 AC。
- **采纳 P0-3（隐含数据源未点出）**：核实本仓**没有** change 级「关联 ADR」字段；现成可复用的是
  `_lib/change_alignment.py:152 _extract_adr_ids_in_change(project_root, change_name)`
  （从 `design.md` 抓 `ADR-\d{4}`，缺失返回空集）⇒ 已写死复用，禁止新造字段。
- **采纳 P0-4（What Changes 5 重复且越权）**：新增 ADR 缺 Verification 章**已被 CI ADR shape gate 拦**
  （`test.yml:125-131` `--diff-baseline`）⇒ 该条只对存量有意义，而存量追溯正是未决项 #2。已删该条。
- **采纳 P0-5（0-AC 目标语义未写死）**：已定「统一为 pending + 归档门对空 AC 集 fail-closed」，
  并把 AC-3 从「任一改动都有对应断言」这种不可判表述展开成 3 条可 grep/可单测的断言。
- **采纳 P1（去重归一、bypass 落点、AC-4 取巧出口、Markdown drift、风险缓解互斥）**：全部落实；
  其中「`ran_at` 晚于本次落地」与「冻结基线」两条互斥缓解已删前者，改为「实施前先统计存量 AC-less change 数量再定过渡窗」。
- **补强 metis 未提的一点**：AC 集变大 ⇒ **已落盘的旧 verdict cache 会立刻被判不完整**
  （旧 5 条 vs 新 8 条 ⇒ `validate_verdict_completeness` 报 unknown/missing）⇒ 已加兼容 AC。
- **依赖字段修正**：删去原列的 ADR-0057（gap-analysis 删除／主题文档口径，与本项无直接约束关系）。

## 架构依据

治理面要求 verifier 把 ADR 的 Verification 章当第 4 顺位判据来源，机器侧无实现；同时 ADR 自身大面积缺该章。

1. **AC 唯一来源 = proposal.md**。`_lib/verifier/protocol.py::parse_acs(proposal_path)` 入参是单个 proposal；
   段头只认 `## 验收标准 | Acceptance Criteria | Acceptance(可选括注)`（`:36-40`）与表格式 `| AC-N |`（`:44-47`）。
   `grep -n "adr" _lib/verifier/*.py` 命中全是注释里的 ADR 编号，**无读 ADR 文件的代码路径**。
2. **58 个 ADR 本就没有验收判据**。实测 `adr_shape_check.sh --all --summary` → 163 项形态债，
   `missing_verification: 56` + `verification_section_empty: 2`；存量已冻结进 `docs/adr/.adr-shape-baseline.json`，
   CI 只拦新增 ⇒ 缺章的 ADR 永远不会因「验收要读它」而被补。
3. **「0 个 AC」三套互不一致的语义**（真正的静默风险）：

| 位置 | 处理 | 证据 |
|---|---|---|
| skill 指令 | `exit 0` pass-through「视为无 AC 提案，跳过验证」 | `skills/rdd-verifier/SKILL.md:319` |
| CLI 聚合层 | `pending` + `archive_ready=False` | `_lib/cli/rdd_verify_cmd.py:299-308` |
| 归档门完整性 | `acs == []` ⇒ `validate_verdict_completeness([], [])` 无 problems ⇒ `complete=True` ⇒ 放行 | `_lib/cli/rdd_verify_cmd.py:395-405`、`_lib/verifier/protocol.py:319-331` |

`validate_verdict_completeness` 的目标是防「5-AC 只判 1 条」（docstring `:328-330`），对 0-AC 退化路径**无断言**。
第四道兜底也是软的：`_lib/archive.sh::verifier_contract_check` 在 `iteration.json` 无 verification 元数据时
返回 0（理由 `verification-missing`，`:719-723`），需 `RDDF_REQUIRE_VERIFIER_CONTRACT=yes` 才严格阻断。

## 范围

- In Scope: AC 集来源集合、0-AC 语义统一、归档门对空 AC 集的判定、verdict cache 版本演进。
- Out Scope: **不补写 58 个 ADR 的 Verification 章**（属 ADR-0060 形态债，另有
  `.rddf/improvements/fix-adr-shape-debt-convergence.md`）；不改 `classify_failure` 关键词表；
  不改 `verifier-v2-hardening` 已确立的 verdict **语义**（`pass/fail/partial` 枚举、`evidence ≥1`、`reasoning` 必填），
  但**允许新增字段**并升 `schema_version`。

## Why

验收阶段的判据面决定「什么算完成」。现在它只看 proposal 抄了什么，于是有两个洞：架构决策真正承诺的验收判据
（ADR Verification 章）没人验；「压根没写 AC」的 change 能拿到一个空的通过记录。合起来 ⇒
**「验收通过」不蕴含「架构承诺被验证过」**。

## What Changes

> 本稿对应 `ADR-0068` D8 的后半 change **`align-gate-at-archive`**（含 D2/D3/D6/D7）；
> 退役注册层那半属 `wire-gate-mechanism-transitions`，两者不得合并。

1. （**决策 = `exclude + 映射闭合`**，`ADR-0068` D6）**不并入 AC 集**：`parse_acs` 保持单源，
   verdict 条目集仍只来自 proposal。改为在归档门做**增量**校验——
   ① 本 change 引用的 ADR（复用 `_lib/change_alignment.py:152 _extract_adr_ids_in_change` 读 `design.md`，
   **不新造** change 级字段）其 `## Verification` 章必须非空且 ≥1 条可勾选，**复用**
   `_lib/arch_quality_gate.py:306-313` 的既有口径，不写第二套存在性判据；
   ② 该章每条判据要么带 `AC 映射 → change AC 编号`，要么在 proposal AC 段反向标注来源 ADR 条目；
   ③ 缺映射 ⇒ 报新信号 **`unmapped_verification`**（与 `missing_verification` 独立计数，级别沿用
   D2 的 warning/strict 矩阵）。`design.md` 缺失 ⇒ 空集，但**必须在 stderr 打印「引用为空」**，
   不得静默通过（该三态定义见 `ADR-0068` D3，属本 change 的实质改动面）。
   ⚠ 原稿「并入 AC 集」的前提已被否决：并入会让 `classify.py:14,42` 把 ADR 级失败系统性误判为
   `implementation_gap`（判据词天然含 `missing`/`absent`）⇒ 白烧 ADR-0034 的 3 轮额度。
2. 0-AC 语义统一为**一条**：`pending`（非 pass、非 halted）+ **归档门对 `len(acs)==0` fail-closed**
   （`ADR-0068` D7）。`SKILL.md:319` 的 pass-through 行改为指向该唯一口径（或删行并留指针）。
   **仅对新归档动作生效**，存量 238 份零 checkbox 的归档 proposal 不追溯。
2b. 接线位置纪律（`ADR-0068` D2）：新判定调在 `archive_gate_check` 内且必须**早于**
    `FORCE_ARCHIVE_INCOMPLETE` 早退（`_lib/archive.sh:778-780` 是裸 `return 0`、不写审计）；
    根取 `authoritative_root(project_root, change_name)`（worktree 优先），避免双根假绿/假红。
3. 显式豁免路径：无 AC 且确有理由 ⇒ 写 `ac_source: "none"` + 理由进 cache，并调
   `_lib/bypass_audit.sh::audit_bypass_log`（`:48`）记一行 ⇒ **不新造审计落点**。
4. `schema_version` 2→3 的迁移策略：旧版本 cache 的处置（重验 / 拒绝）写进 `_lib/verifier/cache.py`，
   与 `:157-159` 的未知版本 fail-closed 行为保持一致。
5. 解除历史锁：`tests/integration/test_rdd_verifier_self_contained.bats:131-141`
   （skip 理由「已无工作代码路径」⇒ 现有文档语义无人守）。**不留「删掉也算过」的出口**：
   `SKILL.md:319` 的去留先定，再据此给对应断言。

## Acceptance

- [ ] **空 AC 集 fail-closed**：fixture「proposal 无 AC 段 + tasks 全勾」⇒ 归档门拒绝，不再 `complete=True` 放行；且三处一致：
      ① `grep -n "exit 0.*pass-through\|0 个 AC" skills/rdd-verifier/SKILL.md` 不再给出「跳过验证」语义；
      ② 单测断言 `rdd_verify_cmd` 在 0 AC 时 `archive_ready == False`；
      ③ 单测断言 `validate_cache_for_archive` 对 `len(acs)==0` 返回 `complete=False`
- [ ] **豁免路径**：无 AC + 显式理由 ⇒ 归档放行且 `.rddf/state/.bypass-audit.jsonl` 多一行；无理由 ⇒ 拒绝
- [ ] **映射闭合（`ADR-0068` V-4）**：fixture ADR「Verification 章只有一条 `- [ ] 略` 且无 `AC 映射`」⇒ 报
      `unmapped_verification`；fixture「章完全缺失」⇒ 报 `missing_verification`；**两信号计数相互独立**，
      且 `parse_acs` 的返回条目数不因 ADR 内容变化（证明未并入 AC 集）
- [ ] **未接线到 shape 判定（V-8）**：`unmapped_verification` 不出现在 `adr_shape_check.sh --all` 的输出中，
      且 `docs/adr/.adr-shape-baseline.json` 中不存在该键 ⇒ 证明它只在归档门算、未混入 CI 增量门
- [ ] **三态（V-7，属 D3）**：缺 `design.md` ⇒ 默认不阻断但出现在 `warnings` 与 `detail.severity="skipped"`，
      并 stderr 打印「引用为空」；`STRICT_CHANGE_GATE=yes` ⇒ 进 `failed_checks` ⇒ 归档返回 1
- [ ] **双根（V-6）**：worktree 模式下归档 fixture ⇒ 门读到的是 **worktree 根**的 `design.md`/`tasks.md`（断言非主仓副本）
- [ ] **旁路审计对称（V-5 后半）**：`FORCE_ARCHIVE_INCOMPLETE=yes` ⇒ 放行且 `.rddf/state/.bypass-audit.jsonl`
      新增一行；新判定的调用点行号**早于**该早退（`grep -n` 可判）
- [ ] **`schema_version` 演进**：`ac_source` 字段落地时 2→3 的迁移/拒绝策略有单测（`cache.py:157-159`
      未知版本 fail-closed 行为保持一致）；旧版本 cache 归档不被无提示卡死
- [ ] `test_rdd_verifier_self_contained.bats` 的历史 skip block 已被真断言替换（与该 case 对应的 `@test` 存在且非 skip）
- [ ] **负向/判别力**：把归档门的空 AC 判定回退成旧逻辑 ⇒ 至少一条新断言必红（实测记录留档）
- [ ] fixture **不依赖本仓真实 ADR 数量**（58/163 会漂）⇒ 全部用临时仓构造
- [ ] `./test.sh --full --regression` 无 KNOWN_FAILURES 之外新增失败；因改 `SKILL.md` ⇒
      `check_md_links.py --all` / `--adr-refs docs/architecture` / `_lib/adr_index_generator.py --check` 三命令绿

## Capabilities

- 让「架构决策承诺的验收判据」以**映射闭合**而非 AC 扩容的方式进入机器可判集合：既堵住
  「空壳 Verification 章」，又不把决策前瞻判据降格为 feature 行为判据。
- 使 `AC-less` 成为**显式状态**而非通过状态。

## Impact

- 触及：`_lib/verifier/protocol.py`（保持单源，只加归档侧校验入口）、`_lib/cli/rdd_verify_cmd.py`、
  `_lib/verifier/cache.py`（`ac_source` + `schema_version`）、`_lib/archive.sh`（D2 调用点 + 旁路审计）、
  `_lib/change_alignment.py`（defensive-pass 改三态，属实质改动）、`skills/rdd-verifier/SKILL.md`、相关 bats/pytest。
  **治理面 `prompts/build.md` 不在本仓**，其「判据来源第 4 项」与新口径的措辞对齐已登记为移交项
  （`ADR-0068` 审稿报告第七节），属另一仓，本 change 不代改。
- 风险 1：**存量 AC-less change 会被新语义卡住**。已定处置：实施前先统计 `.rddf/state/` 现有
  AC-less change 数量并写进实施记录，再决定是否开过渡窗；`ADR-0068` 已实测归档侧存量为
  238/451 份且**不追溯**、当前无活跃 change 与 worktree ⇒ 无在飞受害者。
- 风险 2：schema 升版 ⇒ 与 `fix-verifier-gate-cache-root`（2026-11-17 implemented）确立的双根读取契约需保持，
  cache 键路径不变。
- 顺序：本稿属 D8 的**后半** change，须排在 `wire-gate-mechanism-transitions`（退役注册层）之后或并行不冲突面执行；
  两者交集只有 `_lib/archive.sh` 与测试账本 ⇒ **不得同 worktree 并行**。

## 决策回填（原「待 architect 定夺」，2026-12-20 闭合）

| 原待决项 | 结论 | 落点 |
|---|---|---|
| 1. ADR Verification 章是否构成验收判据来源 | **`chosen: exclude + 映射闭合`** —— 不并入 AC 集；改为归档门校验被引 ADR 的章非空 + 每条需 `AC 映射`，缺则报 `unmapped_verification` | `ADR-0068` D6 |
| 2. 反转 ADR-0060「存量不追溯」到什么程度 | **不批量补章、不追溯存量**；只对被本 change 引用的 ADR 增量生效，且新信号**禁止**进 `.adr-shape-baseline.json`（否则复制 163 项形态债被永久化的同一失败） | D6-④ + Out Scope + V-8 |
| 3.（新增，非原稿问题）0-AC 三处口径统一成哪条 | **pending + 归档门 fail-closed**，仅对新归档动作生效；`SKILL.md:319` 的 pass-through 行改指向唯一口径 | D7 |
| 4.（新增）新门能否被 `FORCE_ARCHIVE_INCOMPLETE` 绕过 | 不能——调用点必须早于该裸 `return 0`，且该变量补写 `audit_bypass_log` | D2 + V-5 |
