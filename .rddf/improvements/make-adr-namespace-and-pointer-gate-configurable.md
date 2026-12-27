---
优先级: P1
priority: P1
来源: "2026-12-28 CppTLM spoke 设施可达性审查（.rddf/reviews/rdd-workflow-feasibility-review-2026-12-28.md §2.3）实测：该仓 64 份 ADR 全为系列命名（ADR-CEP-* / ADR-DGPU-* / ADR-X*），ADR-NNNN 形态 0 份 ⇒ rdd-workflow 三处硬编码 4 位正则的 ADR 工具全部失明（arch_alignment 假绿、arch_audit_check 报 latest: ADR-0000），该仓被迫自建整套 ADR 索引生成器 + 闸"
阶段: phase-4
分类: arch-design
类型: feature
状态: "📋 待批准（2026-12-28 起草 · 待 planner metis 审查 · 待用户裁决后立项）"
生成时间: 2026-12-28
主题: 多方对称与回归
依赖: 无
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

# make-adr-namespace-and-pointer-gate-configurable

**主题**: 多方对称与回归
**副题**: ADR 编号形态可配置 + 引用指针解析闸通用化，消除「对系列命名仓假绿 / 误导」两个既有缺陷

**delta**: added adr-pointer-resolution
**语义要求**: ADR 编号形态 SHALL 可配置 | 编号解析 SHALL 由单一可配置形态驱动（缺省为 `ADR-<4 位数字>`）；文件发现与引用解析 SHALL 共用同一解析器 | 系列命名的引用被解析 | 项目配置把编号形态设为系列形态，文档中含一个指向不存在 ADR 的系列引用，且指针闸运行 | 闸报出该未解析引用 ;; 解析器失明 SHALL 可检出 | 当扫描面非空但一个引用都解析不到时，闸 SHALL 报出「解析器可能失明」；SHALL NOT 以「无悬空引用」结案 | 假绿被拦 | 扫描面内存在至少一个 ADR 引用文本，但当前编号形态解析不到任何引用，且闸运行 | 闸报出一条「解析器可能失明」的 finding，而不是通过 ;; 指针解析闸 SHALL 支持 grandfather 基线且只减不增 | 闸 SHALL 读入机读基线文件；基线内的既有命中 SHALL 不报红，基线外的命中 SHALL 必红；基线 SHALL 只减不增 | 基线外的命中必红 | 基线文件登记了一处既有命中，而当前扫描多出一处未登记的命中 | 闸只对未登记的那一处报红 ;; 既有 ADR-NNNN 仓 SHALL 行为逐字不变 | 未配置编号形态时 SHALL 沿用 `ADR-<4 位数字>` 形态；既有相关测试 SHALL 全绿 | 缺省形态不变 | 项目未配置编号形态，且既有 ADR-NNNN 仓的测试运行 | 全部通过，且解析出的引用集合与改动前一致

## 架构依据

**rdd-workflow 侧的 ADR 引用解析在三个地方各自硬编码了「4 位数字」**：

| 位置 | 形态 | 后果 |
|---|---|---|
| `_lib/arch_quality_gate.py:49` | `_ADR_REF_RE = re.compile(r"\bADR-(\d{4})\b")` | 见下 |
| `_lib/adr_index_generator.py:188-191`（`check_readme`） | 同形 `r"\bADR-(\d{4})\b"` | 只认 4 位引用 |
| `skills/rdd-doctor/scripts/checks/arch_audit_check.py:127` | `re.match(r"ADR-(\d{4})-", ...)` | 编号提取失败 ⇒ 摘要失真 |

**两个既有缺陷（对系列命名仓必然命中）**：

1. **`arch_alignment` 假绿**：`arch_quality_gate.py` 的 `_discover_existing_adr_ids`（`:95`）与
   `_extract_adr_refs_in_file`（`:111`）**共用同一条正则** ⇒ 对系列命名仓，existing = ∅、referenced = ∅
   ⇒ `_check_arch_alignment`（`:639`）算出 `ghosts = ∅` ⇒ **报「绿」**。
   ⚠ 这个绿**不是**因为引用可解析，而是因为**看不见任何引用** —— 即「失明 ≠ 通过」。
2. **`arch_audit_check` 误导性摘要**：同样因 `ADR-(\d{4})-` 不匹配而全部 `continue`
   ⇒ `adr_numbers` 为空 ⇒ 报 **`latest: ADR-0000, superseded: 0`**（实际该仓有数十份 ADR、若干已取代）。

**实测（2026-12-28，CppTLM spoke）**：`ls docs/adr | wc -l` = 64；`ls docs/adr | grep -cE '^ADR-[0-9]{4}-'` = **0**
⇒ 上述两个缺陷在该仓**必然命中**。

**后果链（这是本条真正的价值所在）**：通用件失明 ⇒ 使用方仓**被迫自建**整套 ADR 索引生成器 + 闸
（该仓自建版：独立 marker `<!-- BEGIN ADR INDEX (generated) -->`、独立 §7 抽取契约、9 项封闭状态词表、
独立的 `docs_adr_index_check.sh` 四变异 selftest）⇒ **通用件与仓内件双轨**，两套 marker、两套词表、两套漂移判据。

**已有可复用范式（本条不新造机制，只接线）**：
- `.arch-handoff.json` 已有 `adr_pattern` 字段（**文件发现**已配置化）⇒ 缺的只是**引用解析**那一半；
- `_lib/adr_catalog.py::_resolve_adr_pattern_for_caller`（`:209`）已有「按调用方解析 pattern」的先例；
- `arch_quality_gate.py:460-497` 已有「**per-file × per-signal** 机读基线」范式，
  且明确禁止「把全部发现算作 pre-existing」这种自欺做法 ⇒ 指针闸的 grandfather 基线沿用该范式，不另造。

## 范围

- **In Scope**：
  1. **编号形态配置化**：新增「编号形态」配置项（与 `adr_pattern` 同层；落点由 design 阶段裁决），
     缺省 = `ADR-<4 位数字>`；**文件发现与引用解析共用同一解析器**（单一真源，禁第二份实现）。
  2. **三处调用点迁移**：`arch_quality_gate._check_arch_alignment` / `arch_audit_check` / `adr_index_generator.check_readme`
     全部改用该解析器（源码断言：全仓只有一处定义编号正则）。
  3. **指针解析闸**（通用件）：扫描面可配（声明式 globs + **排除类**：历史快照 / 冻结面 / append-only 面）、
     输出未解析引用清单、**grandfather 基线**（沿用既有 per-file × per-signal 范式，只减不增）。
  4. **失明防护（本条最重要的行为修正）**：扫描面非空却一个引用都解析不到时，闸 SHALL 报「解析器可能失明」，
     **SHALL NOT** 以「无悬空引用」结案。
  5. **`arch_audit_check` 摘要修正**：无编号形态时不得报 `latest: ADR-0000`（改为显式措辞，如「本仓无 4 位编号形态」）。
  6. 文档：`skills/rdd-arch/SKILL.md` / `USAGE.md` 补「ADR 编号形态」与「指针闸」说明。
- **Out of Scope**：
  - ⛔ 不改任何**使用方仓**的 ADR 政策（三态分类 / 冻结面 / append-only / 跨仓核实）—— 属使用方仓。
  - ⛔ 不强制任何仓给 ADR 改名（只让工具读懂，不改命名规范）。
  - ⛔ 不要求使用方仓立刻退役其自建生成器 / 闸（那是使用方仓的后续动作，**依赖本条落地**）。
  - ⛔ 不改 `adr-index` capability 的既有 Requirement 文本（其检测面扩大由本条新 capability 承接；
     ⚠ 若 planner 判定需同时产出 `adr-index` 的 MODIFIED delta，须走**另一次**立项 —— `**delta**` 头行只读第一条）。

## Why

**不做的代价**：① 对系列命名的仓，rdd-workflow 的两个 ADR 工具给出的是**假绿**与**误导摘要** ——
「假绿」尤其危险，因为它让「引用可解析」这条判据在错误前提下被当成已满足；
② 每个此类仓都要自建一整套索引生成器 + 闸 ⇒ 双轨维护、成本翻倍、且通用件的修复永远到不了这些仓。

**为什么规则先行已经做完**：配置化不需要新决策 —— 仓内**已经**有 `adr_pattern`（文件发现半边已配置化），
本条只是把**引用解析半边**接到同一条线上 ⇒ 属「补齐既有设计」，不是新开设计面。

**为什么是 P1 不是 P2**：假绿属「判据在错误前提下成立」，比「缺功能」更危险；
且本条同时消掉一份使用方仓的重复实现（净收益可量）。

## What Changes

1. **解析器单一真源**：抽出一处「ADR 编号形态」解析器（编号提取 + 引用提取 + 存在性判定三件事共用），
   缺省形态 = 现状的 `ADR-<4 位数字>`。
2. **配置面**：新增编号形态配置项（落点由 design 阶段裁决；候选：`.arch-handoff.json` 同层 / `project.yaml`）。
3. **三处调用点迁移** + **失明防护**（扫描面非空 + 解析结果为空 ⇒ 报失明，不报通过）。
4. **指针闸**：新模块（扫描面配置 + 排除类 + 基线读入 + 只减不增判定）。
5. **`arch_audit_check` 摘要**：无编号形态时的显式措辞；编号形态下的 `latest` / `superseded` 取值随解析器走。
6. **测试**：系列命名形态的解析用例 + 失明防护用例 + 基线只减不增用例 + 排除类用例
   + **判别力用例**（把解析器切回硬编码 4 位 ⇒ 主用例变红）+ 既有 `ADR-NNNN` 仓回归全绿。

⚠ **设计待裁决点（交 design 阶段，本稿只列不拍板）**：
① 编号形态的表达方式（正则 / 前缀族白名单 / 「系列 + 序号」二元组）与**多形态共存**是否允许；
② 「扫描面非空」的判定口径（按 glob 命中的文件数？按含 ADR 字样的文件数？）；
③ 基线文件的位置与格式（是否复用 `arch_quality_gate` 既有基线文件，还是独立一份）；
④ 排除类的表达（声明式 glob 白名单 / 显式路径清单）与「排除项是否计入基线」；
⑤ 通用指针闸与 `arch_alignment` 的关系：合并为一个闸，还是并列两个闸（前者更彻底，后者改动面更小）。

## Acceptance

- [ ] **AC-1**：配置系列编号形态后，仓内一个指向**不存在** ADR 的系列引用被指针闸报出（必红）。
- [ ] **AC-2**：**失明防护** —— 扫描面内存在 ADR 引用文本但解析器解析不到任何引用时，闸报出「解析器可能失明」finding，**不得**以「无悬空引用」结案（用例断言 finding 存在且文案含失明字样）。
- [ ] **AC-3**：`arch_audit_check` 在无编号形态的仓上**不得**报 `latest: ADR-0000`（断言输出不含 `ADR-0000`）。
- [ ] **AC-4**：**单一真源断言** —— 全仓只有一处定义 ADR 编号正则（源码级断言：三处调用点均引用该定义）。
- [ ] **AC-5**：grandfather 基线**只减不增** —— 基线内的既有命中不报红；基线外多出的命中必红；基线文件本身不得被闸改写。
- [ ] **AC-6**：排除类生效 —— 被列入排除类的路径**不计入**基线、**不报红**（用例断言：排除类下的悬空引用不进基线）。
- [ ] **AC-7**：既有 `ADR-NNNN` 仓行为**逐字不变** —— 未配置编号形态时解析结果与改动前一致，既有 bats / pytest 用例全绿。
- [ ] **AC-8**：**判别力**：把解析器切回硬编码 4 位形态后，AC-1 的用例变红（变异测试，非空断言）。
- [ ] **AC-9**：`adr_index_generator.check_readme` 的既有行为在 `ADR-NNNN` 仓上逐字不变（索引块漂移检查 + 计数检查仍生效）。

## Capabilities

- **新增**：ADR **编号形态可配置**（文件发现与引用解析共用同一解析器）。
- **新增**：**ADR 指针解析闸**（扫描面可配 + 排除类 + grandfather 基线只减不增）。
- **修复**：两个既有缺陷 —— `arch_alignment` 对系列命名仓的**假绿**、`arch_audit_check` 的 **`latest: ADR-0000`** 误导摘要。
- **可退役**：使用方仓的自建 ADR 索引生成器 / 闸（**依赖本条落地后**才可退役，非本条自动完成）。

## Impact

- **正面**：通用 ADR 工具对**任意**编号形态可用；假绿被显式拦下（判据只在真能判时成立）；
  使用方仓可退役一份重复实现；不再需要「每仓一套 marker + 词表 + 漂移判据」。
- **负面 / 风险**：编号形态放开 ⇒ 解析器复杂度上升（须防「形态过宽 ⇒ 误把散文里的 ADR-0 之类当引用」）；
  闸的排除类与基线两套配置并存 ⇒ 需明确「排除类 vs 基线」的职责边界（见设计待裁决点④）。
- **对既有 capability 的影响**：`adr-index` capability 的既有 Requirement **文本不变且仍成立**
  （其检查对 `ADR-NNNN` 仓逐字不变），但**检测面扩大**（本条新 capability 承接）——
  ⚠ 若 planner 判定需同时产出 `adr-index` 的 MODIFIED delta，须另开一次立项（`**delta**` 头行只读第一条）。
- **跨仓说明**：本条改的是 rdd-workflow 仓；使用方仓需 ① 落配置 ② 用本仓生成的指针闸替换其自建闸 ③ 退役自建生成器 ——
  其中 ③ **必须在本条落地之后**，否则会先失守再补。
