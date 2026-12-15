---

优先级: P2
来源: 2026-12-04 ADR-0065 收口（V-1~V-9 回填）时实测 —— 活的主题文档 `docs/architecture/workflow-phases.md` 与 `docs/architecture/v4-pipeline-data-flow.md` 仍按被取代的 ADR-0049 Decision 4 描述 P0 数据源，且与本篇 E2 冲突（**2026-12-14 planner 复核：ADR-0065 挂点表登记为 P3，复核上调为 P2，差异已在「planner 复核」表登记**）
阶段: phase-1
分类: quality-gate
类型: fix

主题: 2026-08-26 文档与代码一致性审计后续修复
roadmap_ref:
  project_id: 2026-08-26 文档与代码一致性审计后续修复
  phase: phase-1
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-14 · planner 批次审查通过 + 优先级由 P3 上调为 P2（理由见 planner 复核表）· metis 已审）"

---

**优先级**: P2 | **来源**: 2026-12-04 ADR-0065 收口实测（2026-12-14 planner 复核由 P3 上调，理由见「planner 复核」表） | **阶段**: phase-1 | **分类**: quality-gate | **类型**: fix

**主题**: 2026-08-26 文档与代码一致性审计后续修复

## metis 结论（planner 阶段固定审查者 · 1 轮 · 覆盖本稿）

| # | metis finding | 处置 |
|---|---|---|
| A-1 **理由太弱** | 我初稿的理由是「超本次收口范围」—— metis 指出真正成立的是另三条：① **ADR-0065 自己的挂点表已登记本项**（`:127`），本轮直接改等于推翻一篇**已采纳 ADR** 的挂点登记；② 同类先例（`fix-schema-version-label-drift-in-theme-docs.md`）走的是完整改进项（17 处清单 + 机械判据 + 接线 `test.sh`/CI），实施期还多扫出 2 处清单外漂移 ⇒ 证明「只改文档不建判据」会留复发口；③ 本稿自带**门面色**改动（新守卫接进质量门） | **全部采纳**：Why 段改写为这三条（保留「成本对比」一句作补充，不再作主理由） |
| A-2 被忽略的省事选项 | `rdd-quick`（ADR-0047 旁路）确实更省事，但两个理由使其不适用：① ADR-0065 挂点表已登记为改进项，改走 rdd-quick 要先回写 ADR；② 守卫接线 `test.sh`/CI 超出 rdd-quick「纯就地小改」的常规面 | **采纳**：明确「维持改进项路径」，并在 Why 段点出 rdd-quick 不适用的两条理由（不做模糊表述） |
| A-3 等待代价未写 | P3 pending 在 340+ 改进项里可能长期躺平，漂移继续活着 | **采纳**：Impact 段明写「批准前 4 处契约漂移 + 2 处状态标签失真持续存在，且无任何门会报告」 |
| A-4 **In Scope 自相矛盾** | 「只动 `:195-215`」与同文件残留漂移矛盾：实测 `:175`（AC 计数写成 improvement 是 primary data source）、`:217`（v4.0.2.1 的 stale `(planned)`）也是同类漂移且守卫抓不到（`:175` 不引用被取代条款 ⇒ 属语义型漂移） | **采纳**：In Scope 扩到 **6 处**（workflow-phases.md 5 处 + v4-pipeline-data-flow.md 1 行）；实测确认 `multi-session.md` / `overview.md` **无漂移**（multi-session.md:113 引用生效中的 ADR-0064 Decision 5；overview.md 无 ADR-0049/0050 引用）⇒ Out Scope 不再是「留口子」而是「已核干净」 |
| A-5 **过度承诺** | Out Scope 原写「其余段落漂移由本稿的判据在 CI 中暴露后另案处理（backlog：主题文档语义型漂移守护）」—— 但判据只抓「被取代条款引用」，抓不到语义型漂移（如 `v4-pipeline-data-flow.md:618` 与 E2 冲突却不点名 Decision 4 ⇒ 守卫永不报它）⇒ 「另案处理」无触发器 | **采纳**：该句**删除**；`v4-pipeline-data-flow.md:618` 改为**纳入 In Scope**（AC-1 #6） |
| A-6 **阶段字段错位** | `阶段: phase-3` 与 roadmap 不一致 —— `roadmap.md:9` 把该主题挂在 **phase-1**（active）；先例 `fix-schema-version-label-drift` 同病，但按 phase 过滤会错位 | **采纳**：`阶段: phase-1` + `roadmap_ref.phase: phase-1`（已核 `roadmap.md:9`） |
| A-7 **AC-2 是 slop** | AC-2 自称「逐值一致」实为关键词存在性断言；断言字符串与文档散文都由实施者写 ⇒ 自己写文档再抄进测试，必然绿、零判别力。先例的 AC1 强得多：17 行「现写法 → 应为」对照表 | **采纳**：AC-1 改为**六行「现写法 → 应为」对照表**（每行须整行消失 + 目标存在），并**按锚点文本定位、不按行号**（修复本身会增删行 ⇒ 行号引用立即腐烂）；原 AC-2 的「该 P0 段」边界问题一并消解 |
| A-8 **What Changes 与 AC-1 互相打架（阻塞级）** | What Changes 要求改写时「并注明原 Decision 4 已被取代」⇒ 若照 `SKILL.md:110` 的措辞写进文档，AC-1 的 grep `ADR-0049[^ ]* ?Decision ?4` **必然命中自己刚写的修复文本** ⇒ AC-1 永红 | **采纳（二选一 + 显式白名单）**：① 文档修复文本**不逐字写出**「ADR-0049 Decision 4」（改写为「(per ADR-0065 Decision 1)」即可，不点名被取代条款）；② 守卫**按引用形态区分**（叙述标记 取代/Supersedes/已被 ⇒ 放行）+ **显式逐条白名单**（文件 + 稳定子串，不用行号）⇒ 修法本身与守卫互不触发；原 AC-4 的「目录限定 docs/architecture/** 与 skills/**」**删除**（它保护不了 `skills/**` 内的必要叙述 ⇒ 按原规格守卫一上线即红） |
| A-9 **守卫落点选错** | 守卫若做成独立 bats，**不在 `--gates` 里**（只在 bats recursive 阶段跑）⇒ 原 AC-5 声称的门绿并不 exercise 本稿的核心交付物；先例（`--schema-labels`）是接进 `check_md_links.py` 的 | **采纳**：守卫落点改为 `tests/scripts/check_md_links.py` 新增 mode `--superseded-citations`，随 `test.sh:262-266` 与 `test.yml:111-115` 的既有链路进 `--gates` 与 CI；AC-4 改为「守卫已接线」判据；AC-7 明写「含新守卫被接线执行」 |
| A-10 **缺守卫判别力 AC** | 缺注入红→绿、缺白名单不误伤、缺 `files_scanned == 0` 不得报干净（`v4_residue_check.py` 的规矩：glob 写错时静默通过就是假通过） | **采纳**：AC-2 改为四条判据（注入红 / 移除即绿 / 白名单不误伤 / 反假绿），并在 AC-3 成文规则与排除理由 |
| A-11 **能力声明失实** | Capabilities 写「当前为该仓首条此类的 grep 守卫」失实 —— `check_md_links.py --schema-labels`（2026-12-01 落地，已接 `test.sh:266` + `test.yml:115`）就是同类文档漂移守卫 | **采纳**：改为「首条针对**被取代条款引用**的守卫（与既有 `--schema-labels` 同机制、不同轴）」 |
| A-12 引用形态漏检 | 该文档自身含裸 `(Decision 1)`/`(Decision 5)`（`:206/:211/:256/:261`，靠段标题上下文补全 ADR 号）⇒ 若漂移以裸形态复发，守卫抓不到；另：模式 2（ADR-0050 Decision 5）与模式 3（`:139-141`）当前**零命中**（已实测），并列陈述会掩盖「当前只有 1 个活命中」的事实 | **采纳**：Out Scope 明写「裸 `(Decision N)` 形态**不覆盖**（显式记录为已知盲区）」+ AC-6 要求该盲区成文；AC-3 明写后两条模式是「防未来形态的规则，不是现状描述」 |
| A-13 **守卫集合腐化** | 被取代条款集合硬编码 ⇒ 下一篇 ADR 取代新条款时守卫不知情；Out Scope 拒绝了通用机制（正确）但未指定**谁维护集合** | **采纳**：新增 **AC-5（集合不腐化）**—— 遍历 `docs/adr/*.md` 的 `> **Supersedes**` 行提取三元组，断言每个都在守卫集合里 ⇒ 忘更新即报红 |
| A-14 边界：新增文件 / 行号漂移 / CI | `check_md_links.py` 的 `SCAN_ROOTS = ("docs","skills","openspec/specs")` 自动覆盖新增文件 ⇒ 无遗漏风险；行号引用会随修复腐烂 ⇒ 断言必须锚定段标题文本；`docs/` 未被 gitignore ⇒ 无先行门冲突 | **采纳**：AC-1 明写「按锚点文本定位，不按行号」；守卫落在 python 侧（段提取比 bash 稳） |
| A-15 过度承诺（守卫覆盖面） | 原 Out Scope 的「另案（backlog：主题文档语义型漂移守护）触发器 = 判据暴露」已被 A-5 覆盖；metis 另核实 `multi-session.md` / `overview.md` 的豁免本身没问题 | **采纳**：与 A-4 合并处理 —— 这两处**已核干净**，写进 Out Scope 作为「实测无漂移」的结论 |

## planner 复核（2026-12-14 · batch review）

| # | 复核发现 | 处置 |
|---|---|---|
| R1 · 优先级 | ADR-0065 的「后续挂点登记」表（`:145`/`:147`）把本项登记为 **P3**（该表记录的是 2026-12-04 登记当时的判定）。planner 复核后**上调为 P2**，理由：① 6 处漂移陈述的是**与被强制执行的契约相反**的内容（E2），不是「缺失」而是「相反」；② 读方是 agent 与人（`docs/architecture/` 是本仓 agent 的指定阅读面）⇒ 照旧契约准备 P0 输入会走错流程；③ 成本有界（6 处文档锚点 + 1 个 guard mode + 1 条 bats），有同机制先例（`--schema-labels`）；④ **无任何门会报告它** ⇒ 不会自愈。⚠ 本次上调与 ADR-0065 登记表里的 P3 **不一致**，此处显式记录该差异（ADR 记录的是登记日快照，不回改） | **采纳**：优先级 P3 → **P2**；ADR 侧不回改，差异在本表登记 |
| R2 · 坐标核实 | ✅ `workflow-phases.md:211`（AC 数量行）、`:231`（`### v4.0.2 (planned)`）、`:235`（`**LLM 数据源** (per ADR-0049 Decision 4)`）、`:239`（FALLBACK）、`:253`（`### v4.0.2.1 (planned)`）；✅ `v4-pipeline-data-flow.md:626`（P0 行为行，原稿 metis 记 `:618`，**实际 :626**）；✅ `multi-session.md` / `overview.md` 均**无** ADR-0049/0050 引用（Out Scope 的「已核干净」成立）；✅ `skills/rdd-builder/SKILL.md:114`（不是原稿的 `:110`）已是「Decision 1,2；数据源契约 per ADR-0065 Decision 1，取代原 ADR-0049 Decision 4」；✅ `phase0_approval.sh` 输出 `AC count: N (from proposal.md ## 验收标准)` + ADR-0065 Decision 1 的骨架回落注释 ⇒ E2 语义与实现一致；✅ `check_md_links.py --schema-labels` 已接 `test.sh:266` + `.github/workflows/test.yml:115` ⇒ 同机制先例与接线链路成立；✅ ADR-0065 挂点表在 `:145`（`:147` 表），确含本项且状态为「待立项」 | 全部坐标属实，AC-1 的「按锚点文本定位」判据成立；**行号引用一律不进 AC**（修复本身会增删行） |
| R3 · 范围 | 与既有 ADR 的关系成立：ADR-0065 的挂点表已把本项登记为**待立项** ⇒ 「本轮直接改文档」会绕过一篇已采纳 ADR 的挂点登记 ⇒ 维持「改进项」路径，rdd-quick 不适用 | 维持原判 |

## 架构依据

[ADR-0065](../docs/adr/ADR-0065-p0-input-contract.md) 已于 2026-12-03 实施并取代
[ADR-0049](../docs/adr/ADR-0049-rdd-builder-phase0-llm-integration.md) Decision 4（LLM 数据源）与
`:139-141`（缺失即失败），其 Decision 1 定「数据源按**用途**分治」：

| 用途 | 真源 | 生效契约 |
|---|---|---|
| **生成真源** | improvement 的 5 段 | 一条 improvement 可派生多个 change ⇒ 来源**四级解析**：`--from-improvement` > handoff `improvement_name` > basename 回落 > **fail-loud** |
| **AC 计数源** | `proposal.md` 存在则**优先** | E2：`proposal.md` 存在 ⇒ 不再要求 improvement（planner attach / 手工预置是合法主流程） |

实现侧（`skills/rdd-builder/scripts/phase0_approval.sh:137-152`）与之逐值一致：proposal 存在时优先计数；
仅当 proposal 是**骨架（0 条 AC）**且 improvement 有 AC 时才回落生成真源；两源都缺 ⇒ E1 报错（判定在 auto-pick **之前**）。

但**活的主题文档**仍按旧契约描述该段。已实测的 4 处契约漂移（按锚点文本定位，行号会漂）：

| # | 文档位置 | 现写法 | 与生效契约的冲突 |
|---|---|---|---|
| 1 | `workflow-phases.md` § `### v4.0.2 (planned) — LLM-augmented P0` 的引用行 | `**LLM 数据源** (per ADR-0049 Decision 4)` | 引用**已被取代**的条款 ⇒ 读者按它去找输入契约会落到失效条款上 |
| 2 | 同段的 FALLBACK 条目 | `**FALLBACK**: openspec/changes/<change>/proposal.md (仅当 improvement 缺失)` | 与 E2 **相反** —— 实现是 proposal 存在即**优先**计数（骨架时才回落），不是「improvement 缺失才用 proposal」 |
| 3 | 同文件 § `### v4.0.1 — P0 5-option` 代码块内的 AC 数量行 | `AC 数量: N 个 (from .rddf/improvements/<change>.md ## Acceptance, primary data source)` | 与 Decision 1 **相反** —— 把 improvement 写成 AC 计数的「primary data source」；实现输出是 `AC count: N (from proposal.md ## 验收标准)` |
| 4 | `v4-pipeline-data-flow.md` 的 P0 行为表行 | `rdd-builder P0 (per ADR-0049): improvement file missing \| AI agent reports missing primary data source \| user must run `rddf planner attach <change>` first` | 与 E2 冲突 —— 只在 **proposal.md 也缺失**时才「必须先跑 planner attach」；proposal 存在时是合法主流程（E2），无需 improvement |

另有两处**状态标签**失真（同族、同类）：

| # | 文档位置 | 现写法 | 真相 |
|---|---|---|---|
| 5 | `### v4.0.2 (planned) — LLM-augmented P0` 段标题 | `(planned)` | v4.0.2 的 LLM-augmented P0 **已实施**（ADR-0049 于 2026-12-03 追认 as-built；ADR-0065 已实施并归档 `fix-p0-improvement-change-name-coupling`） |
| 6 | `### v4.0.2.1 (planned) — 全自动决策模式` 段标题 | `(planned)` | auto-pick **已实施且默认 ON**（`phase0_approval.sh:49` auto-pick 模式 + `SKILL.md` 阶段 0.0.5「全自动决策逻辑 (NEW, 默认 ON)」） |

**为什么这类漂移会静默**：仓内没有任何门比对「主题文档陈述」与「生效 ADR 契约」——
`adr_index_generator.py --check` 只派生索引与计数，ADR 形态门只判行数/章节/Status 行长度，
`rdd-doctor` 无主题文档引用有效性巡检 ⇒ 旧契约引用可无限期存活。
（现有 `tests/scripts/check_md_links.py --schema-labels` 是**同类但不同轴**的守卫：它抓「schema 散文版本名被当载荷字段值」，不抓「被取代的条款引用」。）

## 范围

- **In Scope**:
  - `docs/architecture/workflow-phases.md` 的上表 #1~#3、#5~#6 五处（逐条锚点见「架构依据」）；
  - `docs/architecture/v4-pipeline-data-flow.md` 的上表 #4 一行；
  - `tests/scripts/check_md_links.py` 新增 mode `--superseded-citations`（守卫），
    并接入 `test.sh` 的 markdown drift 步骤与 `.github/workflows/test.yml`（随既有 `--schema-labels` 的同一条链路）；
- **Out Scope**（逐名豁免，防 scope creep 也防「以为修了其实没修」）：
  - `docs/architecture/` 的**其余**段落：`multi-session.md`（已核：`:113` 引用的是**生效中**的 ADR-0064 Decision 5）、
    `overview.md`（已核：无 ADR-0049/0050 引用）—— 本稿**实测确认这两处无漂移**，不是「留口子」；
  - `docs/adr/**`：ADR 语料**必然**叙述被取代关系（`Supersedes` 元数据行、被取代 ADR 自身的 Status 注记），
    守卫按目录排除，**不是**靠「扫不到」蒙混；
  - `openspec/changes/archive/**`：已归档 change 工件合法引用旧条款；
  - ADR-0049 / ADR-0050 的正文（已由 ADR-0065 Decision 6 完成归置，不得改写其决策内容）；
  - `skills/rdd-builder/SKILL.md` 的 P0 契约段（**已在 ADR-0065 收口时对齐**，含 `:110` 的
    「per ADR-0049 Decision 1,2,4」→「Decision 1,2；数据源契约 per ADR-0065 Decision 1，取代原 ADR-0049 Decision 4」修正）；
  - `skills/rdd-builder/scripts/phase0_approval.sh` 的实现（实现侧契约正确，本稿是文档侧对齐）；
  - 主题文档与 ADR 之间的**通用**同步机制（不造框架；只加一条针对「被取代条款引用」的定向守卫）；
  - 裸 `(Decision N)` 形态的引用（`workflow-phases.md` 的 `:206/:211/:256/:261` 靠段标题上下文补全 ADR 号）——
    本稿的守卫**不覆盖**该形态（无法在不引入上下文解析的前提下判别），显式记录为已知盲区。

## Why

ADR-0065 的立项动机就是「**契约缺失/漂移导致静默链**」：P0 的输入从哪来、读不到怎么办，
在没有生效契约时走了两条静默链（两源都缺 ⇒ auto-pick 落 case 5 绕过 P1–P3；
0 条 checkbox ⇒ `"0\n0"` ⇒ 数值比较报错 ⇒ 产出 0-AC proposal ⇒ 一路绿到归档）。

ADR-0065 把契约**立起来了**，但**主题文档还在讲旧契约**。这形成一个新的漂移面：

- 读主题文档的人（而不是读 SKILL.md / ADR 的人）会按「proposal.md 只是 fallback」去准备输入
  ⇒ 在 planner attach / 手工预置 proposal 的**正常流程**里误以为必须先建 improvement；
- 行为表里「improvement missing ⇒ 必须先跑 `rddf planner attach`」会把用户导到不必要的步骤；
- 段标题的 `(planned)` 让读者以为整段尚未实现 ⇒ 可能重复实现已落地的 P0 契约。

**为什么不本轮直接改掉那几行**：① **ADR-0065 的「后续挂点登记」表已把本项登记为改进项**
（`docs/adr/ADR-0065-p0-input-contract.md:127`），本轮直接改等于推翻一篇**已采纳 ADR** 的挂点登记；
② 同类先例（`fix-schema-version-label-drift-in-theme-docs.md`）走的是**完整改进项**（17 处清单 + 机械判据 +
接线 `test.sh`/CI），不是「顺手改掉」；③ 本稿要新增一条守卫并接进质量门 ⇒ 属**门面色**改动，值得一次批准。
（`rdd-quick` 旁路虽更省事，但不适用：改走它要先回写 ADR 的挂点登记，且守卫接线超出「纯就地小改」的常规面。）

**成本对比**：文档修正量约 10 行；不修的代价是「文档口径与生效契约相反」长期存在，
且**没有任何现有门会报告它**。

## What Changes

- `docs/architecture/workflow-phases.md`：按「现写法 → 应为」对照表改 5 处（对照表见 AC-1）；
- `docs/architecture/v4-pipeline-data-flow.md`：改 1 行行为表（AC-1 #6）；
- `tests/scripts/check_md_links.py`：新增 mode `--superseded-citations`，规则见 AC-3；
- `test.sh` 的 markdown drift 步骤 + `.github/workflows/test.yml`：各加 1 行调用该 mode（AC-4）。

## Acceptance

- [ ] **AC-1（六处逐条改到位，对照表断言）** 下表每行的「现写法」**整行不再存在**、
      「应为」**存在** ⇒ `tests/integration/test_theme_doc_p0_contract.bats` 逐行断言
      （**按锚点文本定位，不按行号** —— 修复本身会增删行）：

  | # | 锚点（定位用的稳定文本） | 现写法（必须消失） | 应为（必须出现） |
  |---|---|---|---|
  | 1 | `### v4.0.2` 段标题 | `### v4.0.2 (planned) — LLM-augmented P0` | `### v4.0.2 — LLM-augmented P0` + 段内含「已实施」 |
  | 2 | 该段 `**LLM 数据源**` 行 | `(per ADR-0049 Decision 4)` | `(per ADR-0065 Decision 1)` |
  | 3 | 该段 FALLBACK 条目 | `**FALLBACK**: openspec/changes/<change>/proposal.md (仅当 improvement 缺失)` | `**AC 计数源**: openspec/changes/<change>/proposal.md` + 「存在则优先」+ 「骨架」回落说明 |
  | 4 | `### v4.0.1` 代码块内 AC 数量行 | `AC 数量: N 个 (from .rddf/improvements/<change>.md ## Acceptance, primary data source)` | `AC 数量: N 个 (from openspec/changes/<change>/proposal.md ## 验收标准` + 骨架回落说明 |
  | 5 | `### v4.0.2.1` 段标题 | `### v4.0.2.1 (planned) — 全自动决策模式` | `### v4.0.2.1 — 全自动决策模式` |
  | 6 | `v4-pipeline-data-flow.md` 的 P0 行 | `improvement file missing \| AI agent reports missing primary data source \| user must run `rddf planner attach <change>` first` | 该行含 `proposal.md`（两源都缺才 E1）+ 不再断言「必须先跑 planner attach」 |

- [ ] **AC-2（判别力：守卫红→绿 + 白名单不误伤 + 反假绿）** 新 mode `--superseded-citations` 满足：
      ① **注入红**：在 `docs/architecture/` 临时造一行 `per ADR-0049 Decision 4` ⇒ 该 mode **报红**并指名文件与行；
      ② **移除即绿**：删掉该行 ⇒ 报绿；
      ③ **白名单不误伤**：对 `skills/rdd-builder/SKILL.md`（含「取代原 ADR-0049 Decision 4」的必要叙述）
      与 `docs/adr/ADR-0065-p0-input-contract.md` 的 `Supersedes` 元数据行 ⇒ **必须绿**；
      ④ **反假绿**：扫描集合为空（glob 写错）时**必须报红**（不得输出「无问题」）
      ⇒ 四条判据在 `tests/integration/test_theme_doc_p0_contract.bats` 中实现（用临时目录造注入样本）
- [ ] **AC-3（守卫的判定口径可机读，不靠人读）** 守卫规则成文且可复核：被取代条款集合
      = {ADR-0049 Decision 4, ADR-0050 Decision 5, ADR-0049 `:139-141`}（**当前后两者在
      `docs/architecture/` + `skills/` 下零命中** —— 已实测 ⇒ 是防未来形态的规则，不是现状描述）；
      判定 = 「同行同时出现被取代条款引用」且「该行不含叙述标记（取代 / Supersedes / 已被）」且「不在显式白名单」；
      白名单**逐条列出**（文件 + 稳定子串，不用行号）；目录排除项 = `docs/adr/**` + `openspec/**`
      （排除理由成文，不靠「扫不到」蒙混）⇒ 规则写成具名常量并被断言引用
- [ ] **AC-4（守卫已接线，不是摆设）** `--superseded-citations` 在 `test.sh` 的 markdown drift 步骤与
      `.github/workflows/test.yml` 中各被调用 1 次 ⇒ 断言两处文件均含该 mode 调用
      （否则守卫只在全量阶段才跑，漂移发现延迟一个数量级）
- [ ] **AC-5（集合不腐化）** 守卫的被取代条款集合与 ADR 语料里的 `Supersedes` 声明**一致**：
      遍历 `docs/adr/*.md` 的 `> **Supersedes**` 行，提取其中「ADR-xxxx + Decision N / `:N-M`」三元组，
      断言每个三元组都在守卫的条款集合里 ⇒ 下一篇 ADR 写 `Supersedes` 时若忘了更新守卫集合，
      本条**报红**
- [ ] **AC-6（已知盲区显式化）** 裸 `(Decision N)` 形态的盲区与 `docs/adr/**` 的目录排除**成文**
      （写进 `docs/architecture/` 或守卫的 `--help`），且**不**被 AC-2 的「不误伤」判据当作静默通过
- [ ] **AC-7（门绿 + 无新增失败）** `./test.sh --gates` ✅ ALL PASSED（**含新守卫被接线执行**，
      见 AC-4 ⇒ 新守卫在 `--gates` 阶段真的跑了，不是只在全量阶段）；
      `bash tests/scripts/report_regression.sh` **新增失败 0**

## Capabilities

- **主题文档与生效 ADR 契约对齐**（**行为变化**：读者按主题文档准备的 P0 输入不再与实现相反；
  行为表不再把用户导到不必要的 `planner attach` 步骤）；
- **「被取代条款引用」的机械判据**（`check_md_links.py --superseded-citations`）—— 覆盖
  `docs/architecture/**` + `skills/**`，随既有 markdown drift 链路进 `--gates` 与 CI；
  这是该仓**首条针对「被取代条款引用」**的守卫（与既有的 `--schema-labels` 同机制、不同轴）；
- **守卫集合的自检**（AC-5）⇒ 被取代条款集合不随 ADR 增补而腐化；
- **不引入**通用同步机制（不造框架）。

## Impact

- **影响面**：`docs/architecture/workflow-phases.md`（5 处）、`docs/architecture/v4-pipeline-data-flow.md`（1 行）、
  `tests/scripts/check_md_links.py`（新增 1 个 mode + 条款集合/白名单常量）、
  `test.sh` + `.github/workflows/test.yml`（各 1 行）、`tests/integration/`（1 个新 bats）。
- **行为变更风险**：低 —— 文档 + 新守卫；不改实现、不改 ADR 正文、不改 skill 契约段。
  守卫的**误报**风险由 AC-2③（白名单不误伤）与 AC-3（叙述标记放行）双向约束；
  **漏报**风险由 AC-5（集合自检）约束。已知盲区：裸 `(Decision N)` 形态（AC-6 已显式记录）。
- **等待的代价**（明写）：本项在**批准前**，上述 4 处契约漂移与 2 处状态标签失真**持续存在**，
  且**没有任何门会报告它**（ADR-0065 挂点表提供唯一可见性）。
- **不做的事**：不改 `phase0_approval.sh`；不改 ADR-0049/0050 正文；不造主题文档↔ADR 的通用同步器；
  不追改 `docs/adr/**` 与 `openspec/changes/archive/**`；不覆盖裸 `(Decision N)` 形态。
- **回滚**：文档改动可单点回退；守卫可单点回退（去掉 mode + 2 行接线）⇒ 回滚即恢复
  「主题文档讲旧契约 + 无门报告」的现状，回滚说明必须写明该代价。
