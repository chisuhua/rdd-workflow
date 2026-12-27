---
优先级: P1
priority: P1
来源: "2026-12-28 CppTLM spoke 设施可达性审查（.rddf/reviews/rdd-workflow-feasibility-review-2026-12-28.md §2.3）实测：该仓 64 份 ADR 全为系列命名（ADR-CEP-* / ADR-DGPU-* / ADR-X*），ADR-NNNN 形态 0 份 ⇒ rdd-workflow 三处硬编码 4 位正则的 ADR 工具全部失明（arch_alignment 假绿、arch_audit_check 报 latest: ADR-0000），该仓被迫自建整套 ADR 索引生成器 + 闸"
阶段: phase-4
分类: arch-design
类型: feature
状态: "✅ **已完成并归档**（2026-12-28 归档） · 原记录：已批准（2026-12-28 · planner 审查通过 + 修订（metis 1 轮 P0/P1 全采纳，AC 9→16）· metis 真审查 1 轮）"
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
**语义要求**: ADR 编号形态 SHALL 可配置 | `.rddf/project.yaml` 的 `adr.namespaces`（前缀族列表 `{prefix, digits}`，缺省为单族 `ADR-` + 4 位）SHALL 驱动编号解析；文件发现（ID 提取）、引用解析与 canonical ID 规范化 SHALL 共用同一解析器 `_lib/adr_namespace.py`；缺省形态下解析结果与改动前一致 | 系列命名的引用被解析 | 项目配置把编号形态设为系列形态（如 `ADR-CEP-` 4 位），文档中含一个指向不存在 ADR 的系列引用，且指针闸运行 | 闸报出该未解析引用且退出码非零 ;; 解析器失明 SHALL 可检出 | 当扫描面（排除类之外）内存在形态无关探针（`ADR-[A-Za-z0-9-]+`）命中的 ADR 类文本，但当前编号形态解析不到任何引用时，闸 SHALL 报出「解析器可能失明」并失败；SHALL NOT 以「无悬空引用」结案；扫描面无 ADR 类文本时 SHALL NOT 报失明 | 假绿被拦 | 扫描面内存在至少一个 ADR 引用文本（如 `ADR-ZZZ-0001`），当前编号形态（`ADR-CEP-` 4 位）解析不到任何引用，且闸运行 | 闸报出一条含失明字样的 finding 且退出码非零 ;; 指针解析闸 SHALL 支持 grandfather 基线且只减不增 | 闸 SHALL 读入机读基线文件（键含文件与引用文本）；基线内的既有命中 SHALL 不报红，基线外的命中 SHALL 必红；基线缺失或为空且存在命中时 SHALL 失败（不得全部当存量放行）；基线 SHALL 只减不增且闸 SHALL NOT 改写基线文件 | 基线外的命中必红 | 基线文件登记了一处既有命中，而当前扫描多出一处未登记的命中（或同文件换了一个新的悬空引用文本） | 闸只对未登记的那一处报红 ;; 既有 ADR-NNNN 仓 SHALL 行为逐字不变 | 未配置 `adr.namespaces` 时 SHALL 沿用 `ADR-<4 位数字>` 形态；既有相关测试 SHALL 全绿；旧格式 handoff 不新增跨树误报 | 缺省形态不变 | 项目未配置编号形态，且既有 ADR-NNNN 仓的测试运行 | 全部通过，且解析出的引用集合与改动前一致

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-28）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **P0** 事实错误：「三处硬编码」实为 ≥10 处；且 `write_arch_handoff._extract_ids` 仍硬编码 ⇒ 「文件发现半边已配置化」是错误前提 | **采纳**：范围列出全部硬编码点；AC-4 改为**限定运行时消费点集合**（`arch_quality_gate.py` / `arch_audit_check.py` / `adr_index_generator.py` / `write_arch_handoff.py`）的源码委派断言；Out of Scope 显式列出其余消费点（`change_alignment.py` / `docs_consistency.py` / `roadmap_md_integrity.py` / `propose_quality_check.py` / `tests/scripts/check_md_links.py` / `adr_catalog.py`）不纳入本次；`write_arch_handoff._extract_ids` 纳入 In Scope |
| M-2 **P0** 待裁决点 ① ② ⑤ 留白（伪留白）；多形态共存由 CppTLM 三族事实决定 | **采纳**：① 形态 = 前缀族列表 `{prefix, digits}`（`digits=0` 表示不零填充），允许多族共存；② 「扫描面非空」判定 = 形态无关探针 `ADR-[A-Za-z0-9-]+` 在扫描面（排除类之外）有命中；⑤ 指针解析并入 `arch_alignment` 同一扫描面（不另造第三套引用判据；独立 CLI 入口只是同一 resolve 的薄壳）。原「通用指针闸与 arch_alignment 合并 vs 并列」裁决点删除 |
| M-3 **P0** 缺 canonical ADR ID 接口约定与跨树兼容（`_discover_existing_adr_ids` 返回 `"0001"` vs `adr_id` 是 `"ADR-0001"`） | **采纳**：resolver 提供 canonical id（缺省 `ADR-0012`、系列 `ADR-CEP-0012`）与 `handoff_id()` 归一；`write_arch_handoff._extract_ids` 对缺省族输出保持既有 `"0012"` 形态（旧 handoff 逐字不变），系列族输出 `CEP-0012` 形式；`_collect_cross_tree_notices` 两侧经同一归一函数 ⇒ AC-13 钉住不新增误报 |
| M-4 **P0** AC-8（失明防护）循环依赖：用同一可配正则探测失明必然探不到；且与 AC-4「全仓只有一处定义编号正则」冲突 | **采纳**：失明探针 `ADR_TOKEN_PROBE = r"ADR-[A-Za-z0-9-]+"` 为**形态无关**独立探针，明示不属 AC-4 的编号正则；AC-2 拆为 (a) 失明 finding 存在（文案含「失明」）(b) 零 ADR 类文本不报失明 (c) 探针例外声明（AC-3 为负例） |
| M-5 **P0** AC-5 缺三项 guard（无基线/空基线 + findings ⇒ 必须失败；baseline key 含引用文本；缩表入口存在且拒绝增长 + 原子写） | **采纳**：AC-5 / AC-6 / AC-7 分别钉住；基线键 = `(file, canonical ref)` 计数；`--write-baseline` 唯一写入入口、拒绝增长、tmp + `os.replace` 原子写 |
| M-6 **P0** 配置落点悬空 + 既有四个配置面冲突（`adr.pattern` bash 当 glob / Python 当 regex；`adr_regex` / `SPEC_WORKFLOW_ADR_PATTERN`） | **采纳**：编号形态**单一落点** = `.rddf/project.yaml` 的 `adr.namespaces`；不复用 `adr.pattern`（glob/regex 语义冲突，无法表达多族 + canonical 归一），既有 `adr_pattern`/`adr_regex`/`SPEC_WORKFLOW_ADR_PATTERN` 只保留文件发现用途、本次不改（Out of Scope）；不再新增第五个文件发现配置面 |
| M-7 **P1** AC-3 条件不准（应「adr_files 非空但无一能被当前形态解析出编号」）；AC-7 须拆分；缺多族共存 / 排除类 / 默认扫描面 / 非法配置 fallback / 文档 AC | **采纳**：AC-9 多族共存 + `digits=0`；AC-8 排除类（相对 project root，排除优先于基线，不进基线）；AC-10 `arch_audit_check`；AC-11 缺省逐字不变；AC-12 `arch_alignment` 失明防护；AC-15 非法配置 fallback + 默认扫描面（未配置 = `roadmap_path` + `architecture_dir/*.md` 与现状等宽，扩展靠显式 `adr.pointer_scan`）；AC-16 文档 + 判别力 |
| M-8 **P1**「单一解析器」含混（glob 与 regex 不同形式语言）；`arch_alignment` 只返回 `(bool, severity)` 无消息通道 | **采纳**：语义要求改为「编号形态配置 + canonical 解析器共用」（文件发现 glob 不变）；`ArchQualityReport.detail[name]` 增 `message` 字段（从 ctx 取），AC-12 断言文案含「失明」 |
| M-9 **P2** AC-4 全仓单一断言会拖入无关脚本；AC-8 变异测试要引入框架 | **采纳**：AC-4 限定模块集合；AC-16 判别力用单测内 monkeypatch / 临时改 4 位形态（无新依赖）并在 verify 报告记录 |
| M-10 **P2** 边界：文档模板占位（`ADR-NNNN` / `ADR-CEP-NNNN`）、代码块内行内代码、同文件多引用、无零填充 `ADR-CEP-12`、前缀含数字 `ADR-3GPP-0012`、归档区/legacy 扫描面、性能、并发写基线 | **采纳**：AC-8/AC-15 夹具覆盖；模板占位文件（`*-0000-template.md`）与 `-0000-template` 不计入；扫描面默认与现状等宽；排除 glob 先剪枝；基线写原子 |
| M-11 **P1** 缺 `adr_fingerprint` / `completed_adr_ids` 跨树兼容 AC；缺 end-to-end 系列 fixture；缺既有 `test_arch_quality_gate.py:234/291` 影响声明 | **采纳**：AC-13（跨树兼容）、AC-11（既有 clean/缺 roadmap 用例仍绿）、AC-9 系列 fixture 同时覆盖 `ArchQualityReport.verify()` / `arch_audit_check` / 指针 CLI 三路径 |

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

**rdd-workflow 侧的 ADR 引用/编号解析硬编码点（实测 2026-12-28）**：

| 位置 | 现状 | 是否本次迁移 |
|---|---|---|
| `_lib/arch_quality_gate.py:49` `_ADR_REF_RE` | `r"\bADR-(\d{4})\b"` | ✅ 运行时消费点 |
| `_lib/adr_index_generator.py:30,186,189` | `ADR_PATTERN` / `findall(r"\bADR-(\d{4})\b")` / `glob("ADR-*.md")` | ✅ 运行时消费点 |
| `skills/rdd-doctor/scripts/checks/arch_audit_check.py:127` | `re.match(r"ADR-(\d{4})-", ...)` | ✅ 运行时消费点 |
| `skills/rdd-arch/scripts/write_arch_handoff.py:67-79` `_extract_ids` | `rf"^{prefix}-(\d{{4}})-"` | ✅ 纳入 In Scope |
| `_lib/adr_catalog.py:22`, `_lib/change_alignment.py:48`, `_lib/docs_consistency.py:269,277,302`, `_lib/roadmap_md_integrity.py:21`, `skills/propose/scripts/propose_quality_check.py:53`, `tests/scripts/check_md_links.py:54,345,541` | 各自硬编码 4 位 | ❌ Out of Scope（登记 `另案（backlog：adr-namespace-remaining-consumers）`） |

**两个既有缺陷（对系列命名仓必然命中）**：

1. **`arch_alignment` 假绿**：`_discover_existing_adr_ids`（`:95`）与 `_extract_adr_refs_in_file`（`:111`）**共用同一条正则** ⇒ 对系列命名仓，existing = ∅、referenced = ∅
   ⇒ `_check_arch_alignment`（`:639`）算出 `ghosts = ∅` ⇒ **报「绿」** —— 不是引用可解析，而是**看不见任何引用**（失明 ≠ 通过）。
2. **`arch_audit_check` 误导性摘要**：同样因 `ADR-(\d{4})-` 全 `continue` ⇒ `adr_numbers` 为空
   ⇒ 报 **`latest: ADR-0000, superseded: 0`**（实际该仓有数十份 ADR、若干已取代）。

**实测（2026-12-28，CppTLM spoke）**：`ls docs/adr | wc -l` = 64；`grep -cE '^ADR-[0-9]{4}-'` = **0**；该仓 64 份全为 `ADR-CEP-*` / `ADR-DGPU-*` / `ADR-X*` 三族。

**已有可复用范式**：`arch_quality_gate.py:460-557` 的 per-file × per-signal 机读基线（三道 guard：非空 / 只减不增 / 单一写入口）—— 指针闸基线沿用，不另造。

## 关键场景

- GIVEN 项目配置了 `adr.namespaces` 系列形态（如 `{prefix: "ADR-CEP-", digits: 4}`），仓内有一个指向不存在 ADR 的系列引用 `ADR-CEP-0099`
  WHEN 运行指针解析闸（CLI 或 `ArchQualityReport.verify()`）
  THEN 报出该未解析引用（含文件名）且退出码非零
- GIVEN 扫描面内存在 `ADR-ZZZ-0001` 而当前配置形态是 `ADR-CEP-` 4 位（解析零引用）
  WHEN 运行指针解析闸
  THEN 报出含「失明」字样的 finding，不得以「无悬空引用」结案
- GIVEN 未配置 `adr.namespaces` 的 `ADR-NNNN` 仓
  WHEN 运行 `arch_audit_check` / `arch_alignment` / `adr_index_generator.check_readme`
  THEN 输出与改动前逐字一致（`latest: ADR-0001` 等断言不变，不含 `ADR-0000` 的要求仅在无族匹配时成立）
- GIVEN `.gitignore` / 配置的排除类覆盖某路径，该路径下有悬空引用
  WHEN 运行指针解析闸
  THEN 无 finding、该路径不进基线

## Why

**不做的代价**：① 对系列命名仓，两个 ADR 工具给出**假绿**与**误导摘要** —— 「假绿」让「引用可解析」在错误前提下被当成已满足；
② 每个此类仓都自建一整套索引生成器 + 闸 ⇒ 双轨维护、通用件修复永远到不了这些仓。

**为什么是 P1**：假绿属「判据在错误前提下成立」，比「缺功能」更危险；且本条同时消掉一份使用方仓的重复实现。

## What Changes

1. **新模块 `_lib/adr_namespace.py`**（编号形态 + canonical 解析器单一真源）：
   - `load_namespaces(project_root)`：读 `.rddf/project.yaml` 的 `adr.namespaces`（`[{prefix, digits}]`，缺省单族 `ADR-`/4）；缺失/空/损坏/条目非法 ⇒ 回退缺省 + 显式告警（不静默失明）；
   - `canonical_id(prefix, number)`、`extract_reference_ids(text)`、`extract_id_from_filename(name)`、`resolve_existing_ids(...)`、`handoff_id(canonical)`（缺省族 → 裸数字 `"0012"`；系列族 → `"CEP-0012"`）；
   - `ADR_TOKEN_PROBE = r"ADR-[A-Za-z0-9-]+"`（**形态无关**失明探针，不属编号正则）。
2. **指针闸 `_lib/adr_pointer_gate.py`**（薄壳，复用 `adr_namespace`）：
   - 扫描面：默认 `=[roadmap_path, architecture_dir/*.md]`（与现状等宽），可配 `adr.pointer_scan`（glob 列表）；
   - 排除类：`adr.pointer_exclude`（glob 列表，相对 project root）；排除类**优先于**基线、不进基线、不触发失明；
   - 基线 `.rddf/config/adr-pointer-baseline.json`：`{(file, canonical_ref): count}`；缺/空 + findings ⇒ 失败；`--write-baseline` 唯一写入口（拒绝增长、`os.replace` 原子写）；闸自身不改写基线；
   - 失明防护（见 语义要求 第 2 条）；
   - CLI：`python3 -m _lib.adr_pointer_gate`，exit 0 通过 / 1 有违规（未解析引用 / 失明 / 基线缺失且已有 findings） / 2 用法或环境错。
3. **四个运行时消费点迁移**：`_lib/arch_quality_gate.py`（`_discover_existing_adr_ids` / `_extract_adr_refs_in_file` / `_check_arch_alignment`，含失明防护 + `ArchQualityReport.detail[name]["message"]` 通道）、`skills/rdd-doctor/scripts/checks/arch_audit_check.py`（摘要按 resolver；无族匹配时显式措辞，不出现 `ADR-0000`）、`_lib/adr_index_generator.py`（`scan_adrs` / `check_readme` 用 resolver；缺省形态行为逐字不变）、`skills/rdd-arch/scripts/write_arch_handoff.py::_extract_ids`（用 resolver + `handoff_id()`；缺省族输出逐字不变）。
4. **`_collect_cross_tree_notices` 跨树兼容**：`completed_adr_ids` / 本地 ID 两侧经同一归一函数（旧裸数字视作缺省族）⇒ 不新增误报。
5. **配置**：`.rddf/project.yaml` 增 `adr.namespaces` / `adr.pointer_scan` / `adr.pointer_exclude`（`_lib/schemas/config_schema.json` 的 `adr` 段同步）。
6. **文档**：`skills/rdd-arch/SKILL.md` / `USAGE.md` 补「ADR 编号形态（`adr.namespaces`）」与「指针闸（基线/排除类/失明防护）」。
7. **测试**：系列命名 fixture（`ArchQualityReport.verify()` / `arch_audit_check` / 指针 CLI 三路径）+ 失明正负例 + 基线三 guard + 排除类 + 多族共存 + 缺省逐字不变回归 + 判别力 + 跨树兼容。

- **In Scope**：
  1. 新模块 `_lib/adr_namespace.py` + `_lib/adr_pointer_gate.py`（含 CLI）。
  2. 四个运行时消费点迁移（见上表 ✅）。
  3. `adr.namespaces` / `adr.pointer_scan` / `adr.pointer_exclude` 配置 + schema。
  4. 跨树 ID 兼容归一。
  5. 文档与测试（见上）。
- **Out of Scope**：
  - ⛔ 不改任何**使用方仓**的 ADR 政策（三态分类 / 冻结面 / append-only / 跨仓核实）。
  - ⛔ 不强制任何仓给 ADR 改名；不要求使用方仓立刻退役其自建生成器 / 闸（那是使用方仓的后续动作，依赖本条落地）。
  - ⛔ 不改 `adr.pattern`（既有 glob/regex 双语义冲突）、`adr_regex`、`SPEC_WORKFLOW_ADR_PATTERN` 的既有文件发现行为（编号形态**不复用**它们；也不新增第五个文件发现配置面）。
  - ⛔ 不迁移上表 ❌ 的其余硬编码消费点 —— 登记 `另案（backlog：adr-namespace-remaining-consumers）`。
  - ⛔ 不改 `adr-index` / `gitignore-hard-protection` 等既有 capability 的 Requirement 文本（本条新 capability 承接；`**delta**` 头行只读第一条）。

## Acceptance

- [ ] **AC-1**：配置系列编号形态（`adr.namespaces: [{prefix: "ADR-CEP-", digits: 4}]`）后，仓内一个指向**不存在** ADR 的系列引用（如 `ADR-CEP-0099`）被指针闸报出（输出含该引用与文件名，exit 1）。
- [ ] **AC-2**：**失明防护** —— 扫描面（排除类之外）内存在形态无关探针命中的 ADR 类文本（如 `ADR-ZZZ-0001`）但当前形态解析零引用（配置 `ADR-CEP-`/4）⇒ 闸报出 finding 且文案含「失明」、exit 1；不得以「无悬空引用」结案。
- [ ] **AC-3**：失明负例 —— 扫描面内无 `ADR-` 类文本（探针零命中）或扫描面为空 ⇒ **不**报失明；常规无悬空引用仓仍通过。
- [ ] **AC-4**：**单一真源断言** —— 编号正则只在 `_lib/adr_namespace.py` 一处定义；四个运行时消费点（`arch_quality_gate.py` / `arch_audit_check.py` / `adr_index_generator.py` / `write_arch_handoff.py`）均引用该模块（源码级断言：这些文件不再含自造的 4 位 `ADR-(\d{4})` 匹配）；`ADR_TOKEN_PROBE` 明示为例外（不属编号正则）。
- [ ] **AC-5**：grandfather 基线**只减不增** —— 基线内既有命中不报红；基线外多出的命中必红；基线键含引用文本（同文件换一个新的悬空引用文本必红）；闸运行前后基线文件字节相同（闸不改写基线）。
- [ ] **AC-6**：基线 guard —— 基线缺失/为空且存在 findings ⇒ 闸失败（exit 1，报基线缺失/为空）；无 findings 时无基线不失败。
- [ ] **AC-7**：缩表入口 —— `python3 -m _lib.adr_pointer_gate --write-baseline` 为唯一写入口；新条目 ⊄ 旧条目 ⇒ exit 1 不写盘；删项后闸转通过；写入原子（tmp + `os.replace`）。
- [ ] **AC-8**：排除类生效 —— 排除类 glob 命中的路径不计入基线、不报红、不触发失明（夹具：排除类下悬空引用 ⇒ 无 finding 且基线 JSON 不含该路径）；排除相对 project root 匹配。
- [ ] **AC-9**：多族共存 + `digits=0` —— 同仓配置 `ADR-CEP-`（4 位）与 `ADR-DGPU-`（4 位）时两族引用与文件均被解析、不互相误报；`{prefix: "ADR-X", digits: 0}` 可解析无零填充 `ADR-X12`。
- [ ] **AC-10**：`arch_audit_check` —— `adr_files` 非空但无一能被当前形态解析出编号 ⇒ 摘要**不含** `ADR-0000`（显式措辞如 `no ADR id matched the configured namespace`）；缺省 `ADR-NNNN` 仓摘要 `latest: ADR-0001` / `ADR-0003` 等既有断言逐字不变。
- [ ] **AC-11**：既有 `ADR-NNNN` 仓逐字不变 —— 未配置 `adr.namespaces` 时引用/ID 集合与改动前一致；既有相关 pytest / bats 全绿（含 `test_arch_quality_gate.py` 的 clean / 缺 roadmap 用例）。
- [ ] **AC-12**：`arch_alignment` 失明防护 —— roadmap/theme docs 有 ADR 类文本但解析零引用 ⇒ `_check_arch_alignment` 不通过，`ArchQualityReport.detail["arch_alignment"]["message"]` 含「失明」；缺省形态下既有 clean 用例仍通过。
- [ ] **AC-13**：canonical ID + 跨树兼容 —— resolver 提供 canonical id（缺省 `ADR-0012` / 系列 `ADR-CEP-0012`）与 `handoff_id()`；`write_arch_handoff._extract_ids` 对缺省族输出保持既有 `"0012"` 形态（旧 handoff 逐字不变），系列族输出 `CEP-0012` 形式；`_collect_cross_tree_notices` 对旧格式 handoff（`["0001"]`）与新 resolver id 集合不新增误报（单测）。
- [ ] **AC-14**：`adr_index_generator.check_readme` 在 `ADR-NNNN` 仓逐字不变（索引块漂移 + 计数检查仍生效）；对系列命名仓 known 集合与引用检查改用 resolver（未配置形态时行为不变）。
- [ ] **AC-15**：配置非法/缺失 fallback + 默认扫描面 —— `adr.namespaces` 缺失/空/损坏/条目非法 ⇒ 回退缺省 `ADR-`/4 并显式告警（不静默失明）；未配置 `adr.pointer_scan` 时默认扫描面 = `roadmap_path` + `architecture_dir/*.md`（与现状等宽）；显式配置时按 glob 生效；模板占位文件（`*-0000-template.md`）不参与引用解析。
- [ ] **AC-16**：判别力 + 文档 + 门 —— 测试内将 resolver 退回硬编码 4 位（monkeypatch 或临时改动）后 AC-1 用例变红（记录于 verify 报告）；`skills/rdd-arch/SKILL.md` 与 `USAGE.md` 提及 `adr.namespaces` 与指针闸；相关 pytest / bats 与 `./test.sh --gates` 全绿。

## Capabilities

- **新增**：ADR **编号形态可配置**（`adr.namespaces` 前缀族列表 + canonical 解析器，四运行时消费点共用）。
- **新增**：**ADR 指针解析闸**（扫描面可配 + 排除类 + grandfather 基线只减不增）。
- **修复**：两个既有缺陷 —— `arch_alignment` 对系列命名仓的**假绿**、`arch_audit_check` 的 **`latest: ADR-0000`** 误导摘要。
- **可退役**：使用方仓的自建 ADR 索引生成器 / 闸（**依赖本条落地后**才可退役，非本条自动完成）。

## Impact

- **正面**：通用 ADR 工具对**任意**编号形态可用；假绿被显式拦下（判据只在真能判时成立）；
  使用方仓可退役一份重复实现；不再需要「每仓一套 marker + 词表 + 漂移判据」。
- **负面 / 风险**：编号形态放开 ⇒ 解析器复杂度上升（失明探针独立防「形态过宽 ⇒ 误把散文当引用」的假阴性）；
  排除类 vs 基线职责已钉死：排除类优先、不进基线、不触发失明。
  剩余硬编码消费点（10 处）不迁移 ⇒ 登记 `另案（backlog：adr-namespace-remaining-consumers）`。
- **对既有 capability 的影响**：`adr-index` capability 的既有 Requirement **文本不变且仍成立**
  （其检查对 `ADR-NNNN` 仓逐字不变），但**检测面扩大**（本条新 capability 承接）——
  ⚠ 若 planner 判定需同时产出 `adr-index` 的 MODIFIED delta，须另开一次立项（`**delta**` 头行只读第一条）。
- **跨仓说明**：本条改的是 rdd-workflow 仓；使用方仓需 ① 落配置 ② 用本仓生成的指针闸替换其自建闸 ③ 退役自建生成器 ——
  其中 ③ **必须在本条落地之后**，否则会先失守再补。
