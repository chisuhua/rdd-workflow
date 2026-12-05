# ADR-0065: rdd-builder P0 输入契约 —— 数据源用途分治、来源解析与缺失即失败

> **Status**: 已采纳，已实施（2026-12-03 决策生效；change `fix-p0-improvement-change-name-coupling` 已归档落地，验收 10/10 pass）
> **Date**: 2026-12-03
> **Author**: architect
> **Amends**: [ADR-0048 决策 3](ADR-0048-v4-stage-merge-revision.md)（5-option HARD pause 的输入侧）
> **Supersedes**: [ADR-0049](ADR-0049-rdd-builder-phase0-llm-integration.md) Decision 4 与 `:139-141`；[ADR-0050](ADR-0050-rdd-builder-auto-pick-mode.md) Decision 5
> **取代性质**: 被取代的两条出自**待采纳**候选稿 ⇒ 本篇是首次立契，不是推翻生效契约；归置次序见 Decision 6（同批先追认、再取代）
> **不动**: ADR-0049 Decision 1/2/3/5、ADR-0050 Decision 1-4（本次只裁「P0 的输入从哪来、缺了怎么办」）
> **关联 change**: `fix-p0-improvement-change-name-coupling`（**已归档** 2026-12-03 = `openspec/changes/archive/2026-12-03-fix-p0-improvement-change-name-coupling/`；验收 10/10 pass，报告 `.rddf/reviews/fix-p0-improvement-change-name-coupling-verify.md`）；实施后解锁 change-2 `rename-rdd-session-bootstrap-to-boot-brief`
> **AC 映射**: 各 V 项对应的 change AC 见该 V 行内标注 —— V-1→AC-4/AC-10、V-2→AC-3、V-3→AC-8、V-4→AC-5/AC-2、V-5→AC-7、V-6→AC-2、V-7→AC-10/AC-9；V-8/V-9 为 ADR 侧直接取证（无 change AC 对应，证据见行内）。对应 change = `fix-p0-improvement-change-name-coupling`（归档 2026-12-03）
> **审稿报告**: `.rddf/reviews/adr-0065-p0-input-contract.md`

## 背景

`rdd-builder` Phase 0 决定一个 change 走 approve / revise / dispatch-quick 哪条路，其**输入从哪个文件读、读不到怎么办**至今没有生效契约：

- 唯一**已采纳**的 P0 决策是 [ADR-0048 决策 3](ADR-0048-v4-stage-merge-revision.md)，它只定义 5 选项与 case 5 的触发条件，**未规定数据源**。
- 两份候选 ADR 都是**待采纳**（2026-09-10 至今），且互相矛盾：ADR-0049 `:55/:59/:141` 定 improvement 为主源并要求「缺失立即报错」；ADR-0050 `:88-89` 定 **Primary = proposal.md / Fallback = improvement**，而其 `:86` 标题又自称「per ADR-0049 Decision 4」——引用与内容相反，说明双待采纳状态已在作者侧造成实际转写错误。
- 实现同时跟随两者的**不同条款**：`phase0_approval.sh:57-65` 的 AC 计数按 0050 顺序，`:151-211` 的 proposal 生成只认 improvement（按 0049）。`SKILL.md:98` 记的是 0049 的 D1/D2/D4，`:102-110` 与 `:86-89` 又与实现不完全一致。

实测的三条静默链（`phase0_approval.sh:50-66` + `:132`，已逐条复跑）：

| 形态 | `AC_COUNT` 实测 | 结果 |
|---|---|---|
| proposal.md 与 improvement 都缺 | `0`（`:54` 初值） | `[ 0 -le 2 ]` 为真 ⇒ advisory=simple 时 **auto-pick case 5 dispatch-quick**，`ac_count: 0` 写入 rdd-quick-context ⇒ **绕过 P1-P3，最危险** |
| 文件存在但 0 条 checkbox | `"0\n0"`（`grep -c` 无命中时打印 0 且 exit 1，`\|\| echo 0` 再追加一行） | `[ "$AC_COUNT" -le 2 ]` 报 `integer expression expected` ⇒ 条件假 ⇒ **case 1** ⇒ 产出 0-AC proposal ⇒ verifier「0 个 AC ⇒ pass-through」⇒ 一路绿到归档 |
| 正常 N 条 | `N` | 按预期 |

另有两处同源缺口：`phase0_approval.sh:56`/`:147` 与 `_lib/archive.sh:758` 把 improvement 路径按 **change 名硬编码**，缺失时 `_lib/archive.sh:759` 的 `if [ -f ]` 为假 ⇒ **整个 file-presence 守卫静默跳过**。既有 `test_rdd_builder_phase0_auto_pick.bats` 全部经 `write_proposal_ac_count`（`:85`）预置 proposal ⇒ 上表两条链**零测试覆盖**。

触发场景是现实的：本仓 improvement `align-rddf-session-delegate-identity` 明文拆 2 个 change，change-1 已归档，change-2 的名字没有同名 improvement 文件 ⇒ 按现契约**无法立项**（要么吃静默骨架，要么复制 improvement 造成 AC 双真源）。

**机制不会自愈**：`adr_index_generator.py --check` 只派生索引与计数、ADR-0060 形态门只判行数/章节/Status 行长度、`rdd-doctor` 无 ADR 状态时效巡检 ⇒ 「待采纳长期悬空」不可见。因此本篇**必须同批归置** 0049/0050 的状态，否则同一矛盾会第三次复发。

## 决策

### Decision 1 — 数据源按用途分治（矛盾的正确解法是拆用途，不是选边）

- **生成真源 = improvement**：case 1 从 improvement 的 5 段生成 proposal.md。理由：proposal 不能是自己的源；且 improvement 是唯一经 planner 质量门（`pre_create_brainstorm_check.sh` 的 7 段 + ≥3 checkbox）的工件。
- **AC 计数源 = proposal.md 优先，缺失时回落 improvement**：预置/手工编辑的 proposal 代表用户最后一次编辑，且既有 24 条 bats 钉死该顺序；改序即真回归。
- 据此裁定：ADR-0049 Decision 4 与 ADR-0050 Decision 5 **立法对象不同**（生成 vs 计数），其「矛盾」是范畴错误 + `:86` 转写笔误，不是两种竞争方案。

### Decision 2 — 来源解析四级优先级

```
① CLI 显式参数  --from-improvement <improvement-name>
② builder handoff 持久化值  .rddf/state/builder/<change>.json::improvement_name
③ basename 回落            .rddf/improvements/<change>.md（现行约定，常规路径零影响）
④ 解析不到 ⇒ 交 Decision 3 判定（不再静默出骨架）
```

- ① 与 ② 冲突时 **fail-loud 指名冲突**，不择一。
- ② 使 revise（case 4 ⇒ exit 1）与 P2 回退后的**重入 P0** 不再丢来源；`.rddf/state/` 是 runtime-only（`.gitignore:9-10`）⇒ 全新克隆缺 ②，落 ③ 或 loud 失败，可接受。
- `builder_handoff_schema.json:8` 为 `additionalProperties: true` ⇒ 新增字段零 schema 成本。
- **不整体复用** `_lib/feedback_resolver.py` 的优先级：其 `change:` 字段基数方向是 improvement→change（1:1），本篇需要 change→improvement（N:1），方向相反表达不了多 change 派生；只沿用其「显式 > 声明 > 约定」的形状。
- 来源名必须做 path traversal 校验（复用 `_lib/planner_attach.py:52-58` 的 resolve + parent 先例）。

### Decision 3 — 缺失即失败，且豁免只认「工件存在性」

设 `HAS_PROPOSAL` / `HAS_IMPROVEMENT`（经 Decision 2 解析）。路由集合：执行路由 = {1, 5}（**任何触发方式**，含 auto-pick 落入）；反馈路由 = {2, 3, 4}。

- **E1（源要求，无豁免）**：执行路由 ∧ ¬HAS_PROPOSAL ∧ ¬HAS_IMPROVEMENT ⇒ `exit != 0` + stderr 指名两个缺失路径 + 两个出口（指定来源 / 先建 improvement）。`--dispatch-quick`、`--auto-approve`、`RDDF_LLM_DECISION`、auto-pick 自动落入 case 5 **一律同等适用**——flag 只表达路由意图，不能凭空制造 rdd-quick 的执行输入。**豁免是（路由 × 工件存在性）的属性，不是「路由由谁触发」的属性。**
- **E2（proposal 豁免 improvement 要求）**：`HAS_PROPOSAL` ⇒ 执行路由不再要求 improvement；case 1 跳过重生成并保留既有 proposal，`:214` 的「skeleton」措辞改为如实通告。
- **E3（case 5 的输入要求）**：case 5 另要求 `HAS_PROPOSAL`；仅有 improvement 时拒绝并指示先走 case 1（现实现对「仅 improvement + case 5」同样静默悬空派发，与「都缺」同构，一并钉死）。
- **E4（反馈路由豁免）**：路由 ∈ {2,3,4} 不受 E1/E3 阻断——拒绝或推迟一个畸形 change 是合法逃生口，反馈体正可引用缺失源作为理由。
- **落点在脚本入口（auto-pick 之前）**，不放 case 内部：否则「都缺 + advisory=simple」会从 auto-pick 直接溜进 case 5。

### Decision 4 — `AC_COUNT` 数值归一（独立 bug，同批修）

根修 `:58/:62` 的 `$(grep -cE … \|\| echo 0)` 双打印（改 `\|\| true` + `${AC_COUNT:-0}`），并以 `[[ "$AC_COUNT" =~ ^[0-9]+$ ]] \|\| AC_COUNT=0` 作纵深防御。归一后「0 条 checkbox」由 E1/Decision 3 接管，不再伪装成可路由状态。

### Decision 5 — 多 change 派生的 AC 语义：全量共享 + 机读标记

- 派生 change 的 proposal.md `## Acceptance` **全量继承**源 improvement 的 AC 段（段内逐字节一致），并 MUST 在 proposal 头部发射**机读字段**：`**ac_sharing**: full`、`**source_improvement**: <name>`、`**siblings**: [...]`。`siblings` 元素结构在此定死：`{change: <openspec change 名>, archived_at: <ISO 8601>, commit: <归档落地 commit>}`，未归档的兄弟只填 `change`（`archived_at`/`commit` 省略）。
- 拒绝「只靠散文注释」：无机读标记时 verifier 对已交付 AC 的检查会退化为仪式性通过（注意力稀释 + 归档记录把交付记到错误的 change 名下，bisect 归因错位）。
- 机读字段需**新增发射逻辑**：`generate_full_proposal.py` 当前无 `ac_sharing` / `source_improvement` / `siblings` 的任何发射代码（其 `:135/:153` 的 “siblings” 是缩进解析注释，与本字段无关）；`IMPROVEMENTS_PATH` 入参已存在（`:648`）只说明**源可读**，不等于能发射。⇒ 实施缺口在**两侧**：python 侧新增发射 + bash 侧把 improvement 名与兄弟 change 传进去。
- **按 change 分配 AC 子集**（需 improvement 侧新增映射结构）不在本篇范围，登记为后续挂点。

#### D5 补充 —— 兄弟条目 `commit` 字段的语义（2026-12-05 裁决，已实施）

`siblings[].commit` = 该 change 的**实现分支 tip**（= `openspec/<change>` 分支的 tip），
与 [ADR-0064](ADR-0064-session-layering-contract.md) 的「implementation commit = openspec 分支 tip」
**同一概念** —— verifier 的判决锚点与归属链用同一个可机判值。

取值来源 = 该 change 的判决缓存 `codebase_commit`（`.rddf/state/verifier/.ac-verdict-<change>.json`），
写入 iteration 条目的 **`implementation_commit_sha`** 字段（两个归档入口同源 ⇒ 逐值相等；
沿用「仅当缺省才写」的幂等模式 ⇒ 重跑不覆盖）。

**为什么不用 `archive_commit_sha`**：该字段在 `tracked=false` 下恒为空（归档的目录移动永不进
commit），在 `tracked=true` 下指「归档自动提交后的 HEAD」⇒ 同一字段在两种仓配置下含义不同。
兄弟条目改用 `implementation_commit_sha` 后，**两种仓配置含义一致**；`archive_commit_sha`
的既有语义**不动**（tracked=true 的防回归断言见本 change 的 AC-5）。

降级形态（**省略键**，不是 `commit: unknown`）：

| 情形 | 条目形态 | 语义 |
|---|---|---|
| 兄弟已归档且有实现提交 | `{change, archived_at, commit}` | `commit` = 实现分支 tip |
| 兄弟已归档但拿不到实现提交（历史条目：分支已删、sha 不可 reconstruct） | `{change, archived_at}` | **省略 `commit` 键** |
| 兄弟未归档 | `{change}` | **省略 `archived_at` 与 `commit`** |

两种省略的**条目形态本身无法区分**（「已归档缺 sha」与「未归档」）⇒ 语义区别只存在于本段文档。

### Decision 6 — 0049 / 0050 状态同批归置

- ADR-0049 → **已采纳**，注记「Decision 4 及 `:139-141` 缺失语义被 ADR-0065 取代」。已实施证据逐条：D1/D2 → `skills/rdd-builder/SKILL.md:98`（阶段 0.0 标头即记 per Decision 1,2,4）；D3 → `SKILL.md:150`（同名标题「Conflict 兜底：planner advisory 优先」）；D5 → `SKILL.md:257`、`:295` + `phase0_approval.sh:316-349`（读 `dispatch_quick_review`）+ `tests/integration/test_rdd_builder_phase0_llm.bats`。D4 不在「已实施」清单内，由本篇取代。
- ADR-0050 → **已采纳**，注记「Decision 5 被 ADR-0065 取代；`:86` 标题为转写笔误」。
- 归置与本篇**同一 change 完成**，不另案；否则 docs/adr 下继续留存互相矛盾的待采纳 P0 契约文档。
- 若实施面未逐条核尽，使用 README 生命周期词表中既有的「已采纳，状态待核实」，不得自造状态词。

## 备选方案

| 方案 | 结论 | 理由 |
|---|---|---|
| **A. 新增本篇首次立契 + 同批归置 0049/0050**（选中） | 采用 | 契约此前不存在（两份候选都待采纳）⇒ 只能首次立，不能「回归」；按用途分治可同时保住 0049 的生成语义与 0050 的计数语义与既有 24 条测试；状态归置落库后 docs/adr 不再有互相矛盾的待采纳稿 |
| B. 增补 ADR-0049 并推进到已采纳，0050 加注记 | 否 | 翻 State 等于**顺带批准**未经评审的 D1/D2/D3/D5；契约被埋进 LLM-integration 文档（按「P0 输入契约」检索不到）；0050 变永久待采纳僵尸；且 `0050:86` 的自相矛盾需先「解释」——解释本身就是一次无记录的新决策 |
| C. 不动 ADR，只改实现 | 否 | 「待采纳长期悬空」不被任何现有机制捕获（索引门只判计数、形态门只判行数/章节、doctor 无 ADR 时效巡检）⇒ 实现成为无记录的事实契约，下一个读到 `0049:141` 的人会再把实现往 0049 修（本次债务提案初稿的「回归」定性就是这个反射的实例） |
| D. improvement frontmatter 加 `changes: []` 做映射 | 否（本期） | 与已在用的**单数** `change:` 字段（`feedback_resolver.py:5`）方向相反且共存语义未定义；change→improvement 需全目录扫描 + 同 change 被两文件声明的冲突裁决；要同步 add-improve 守卫 / planner_attach / 语料快照三处。本仓 change 名即目录名且稳定，CLI + handoff 已够 |
| E. 复制 improvement 给 change-2 使用 | 否 | 13 条 AC 变两处真源，各自漂移且无门可查——正是本篇要消灭的失效 |
| F. 入口无条件 fail-loud（含路由 2/3/4） | 否 | 堵死「拒绝/推迟一个畸形 change」的逃生口（E4），使坏输入无法被正常拒收 |
| G. 只修 `:132` 的数字归一 | 否 | 消除比较报错，但「都缺 ⇒ case 5 静默派发」依旧（Decision 3 的 E1 未落地），不充分 |

## 后果 / 代价

**正面**

- P0 的输入契约首次成为**已采纳**决策，两份待采纳 ADR 的矛盾被用途分治消解（而非选边压制），既有 24 条 auto-pick 测试与生成侧实现都不必推翻。
- 两条静默降级链转为可判失败；`grep -c \|\| echo 0` 的双打印 bug 一并修掉。
- 「一 improvement 派生多 change」获得正式表达通道（CLI + handoff），change-2 的立项不再需要绕行。

**负面**

- fail-loud 会打断**依赖静默骨架**的既有用法（手工预置空 AC 的 proposal、advisory=simple 且无 improvement 的流）。实施前必须枚举调用点并在 PR 中逐条给结论，不得用 `--auto-approve` 绕过。
- 状态归置等于承认 0049/0050「已被采纳」，而它们的实施面并非全部核实过；未核实项须用既有词表「已采纳，状态待核实」标注，不得粉饰。
- 来源解析新增一层（四级），比原先「按名取文件」复杂，且 handoff 值是 runtime-only（新克隆行为不同）。

**风险与边界情况**

- **AC 全量共享的长期假绿**：change-2 先于 change-1 合入验收时，10 条已交付 AC 实为不可判 ⇒ 靠 `ac_sharing` + 归属 commit 缓解，根治要等「按 change 分配 AC 子集」（后续挂点）。
- 派生数量增长时，每个派生 change 的 verdict cache（SHA-bound）都会对同一批 AC 重跑启发式判决 ⇒ 假阳机会随派生数单调增加。
- `--from-improvement` 若未做 path 校验即成穿越入口（Decision 2 已要求）。
- E3 把「仅 improvement + case 5」改为拒绝：若有人依赖「生成后即派发」，本篇未提供该路径（须显式两步），这是有意收紧。

## 后续挂点登记（不留悬空）

| 挂点 | 来源 | 状态 |
|---|---|---|
| `split-improvement-ac-by-change`（按 change 分配 AC 子集 + verifier 按标注过滤） | 本篇 Decision 5 | 待立项（关联 `verifier-lifecycle`）；**实测必要性已确认** —— change-1 与 change-2 各自携带同一 improvement 的全量 13 条 AC，验收只能靠人工在报告里写归属表，机器无法按 change 过滤 |
| doctor 新增 ADR 状态时效巡检（「待采纳超 N 天」告警） | 背景·机制盲区 | 待立项，独立于本篇 |
| SKILL.md `:86-89` 与 `:102-110` 的内部不一致顺手对齐 | 背景·四方漂移 | **已实施**（随 P0 实施 change 落地）：`:86-89` 改为 ADR-0065 的四级来源解析 + AC 计数源 + E1–E4 判据；`:102-110` 残留的「per ADR-0049 Decision 1,2,4」引用改为「Decision 1,2；数据源契约 per ADR-0065 Decision 1，取代原 ADR-0049 Decision 4」 |
| 主题文档仍按旧契约描述 P0 数据源（`docs/architecture/workflow-phases.md` + `v4-pipeline-data-flow.md`） | 背景·四方漂移（主题文档侧） | **待立项**：实测 6 处 —— ① `**LLM 数据源** (per ADR-0049 Decision 4)`（引用被取代条款）② `FALLBACK: proposal.md（仅当 improvement 缺失）` ⇒ 与本篇 E2（`proposal.md` 存在即优先）相反 ③ 同文件 AC 数量行把 improvement 写成 primary data source ④ `v4-pipeline-data-flow.md` 的 P0 行为行断言「必须先跑 `rddf planner attach`」⇒ 与 E2 冲突 ⑤⑥ 两处段标题仍标 `(planned)`（v4.0.2 LLM-augmented P0、v4.0.2.1 auto-pick **均已实施**）。已登记为改进项 `fix-theme-doc-p0-source-contract-drift`（P3；含「被取代条款引用」守卫落进 `check_md_links.py --superseded-citations` 并接 `--gates`/CI） |

## Verification

- [x] **V-1** 两条静默链各有 bats 覆盖且当前即红（先红后绿）：① 两文件都缺 + advisory=simple ⇒ 断言**不再** auto-pick case 5 而是 exit≠0；② 文件存在但 0 条 checkbox ⇒ 断言 `AC_COUNT` 归一后走 fail-loud。 —— 已实施（AC-4 / AC-10）：`tests/integration/test_rdd_builder_phase0_missing_source.bats` 7/7（两链各有用例，先红后绿已落地）；实测 ① 两文件都缺 ⇒ rc=2 且 stderr 指名两个缺失路径与两个出口（无 `leaving proposal.md as skeleton` 式静默成功）、② 0 条 checkbox ⇒ `AC count: 0`（归一后）⇒ rc=2（无 `integer expression expected`）
- [x] **V-2** 豁免矩阵可判：`HAS_PROPOSAL` 为真时，case 1/case 5/`--dispatch-quick`/auto-pick 四路全部 exit 0（E2/E3）；`HAS_PROPOSAL` 为假且无 improvement 时，四路全部 exit≠0（E1，**含 auto-pick 落入 case 5**）。 —— 已实施（AC-3）：`HAS_PROPOSAL` 真 ⇒ 四路全 exit 0（默认 auto-pick→case 5 / `--auto-approve`→case 1 / `--dispatch-quick`→case 5 / 无 planner-handoff→case 1）；`HAS_PROPOSAL` 假且无 improvement ⇒ 四路全 rc=2（含 advisory=simple 时本会落 case 5 的那条）
- [x] **V-3** 反馈路由不被阻断：源缺失 + 路由 2/3/4 ⇒ 仍正常 `rddf feedback add` 并 exit 按既有语义（E4）。 —— 已实施（AC-8）：源缺失 + 路由 2/3/4 ⇒ 分别 `rejected` rc=0 / `deferred` rc=0 / `revising` rc=1（ADR-0048 原退出码不变式），feedback add 均被调用；对照路由 1/5 被 E1 拦 rc=2。落点 `phase0_approval.sh:178-185`（E4 豁免）+ `:265-269`（交互路径只对 1/5 判门）
- [x] **V-4** 来源解析四级成立：`--from-improvement` 生效并写入 handoff `improvement_name`；不带参数重入 P0 仍解析到同一来源（case 4 revise 后重跑）；① 与 ② 冲突 ⇒ fail-loud 指名冲突；与 change 同名时与无参幂等等价。 —— 已实施（AC-5 / AC-2）：落点 `phase0_approval.sh:76`（`_validate_improvement_name`）+ `:105-127`（cli > handoff > basename > fail-loud）+ `:100`（冲突指名）；实测 P0 成功后 `handoff.improvement_name` 已写、无参重跑 ⇒ `Improvement source: handoff (ev)` rc=0、CLI 与 handoff 冲突 ⇒ rc=2「improvement 来源冲突」不择一
- [x] **V-5** path traversal 被拒：`--from-improvement ../../etc/passwd` 非零退出，无文件被读。 —— 已实施（AC-7）：`../../etc/passwd` 与 `/etc/passwd` 均 rc=2「名称非法（不得含路径分隔符 / 空格 / shell 特殊字符）」（形状沿用 `_lib/planner_attach` 的 resolve+parent 先例）
- [x] **V-6** 多 change 派生落地：change-2 从同一 improvement 立项，proposal.md 的 `## Acceptance` 段与源段逐字节一致，且头部含 `ac_sharing: full` / `source_improvement` / `siblings` 机读字段（bats 断言，非散文）。 —— 已实施（AC-2）：change-2 `rename-rdd-session-bootstrap-to-boot-brief` 经 `--from-improvement align-rddf-session-delegate-identity` 立项 exit 0，Acceptance 段与源段逐字节相同（两侧 sha `00ae9daf7945`）；头部机读字段 `ac_sharing: full` / `source_improvement` / `siblings` 齐备。该 change 已归档 2026-12-04（验收 13/13 pass）
- [x] **V-7** 既有行为不回归：24 条 auto-pick bats、pipeline / iteration_register / auto_approve / llm / partial_artifact 逐条给出「不受影响」或「已按新语义更新」的结论表；`./test.sh --gates` 与 `report_regression.sh` 无新增失败。 —— 已实施（AC-10 / AC-9）：逐条结论表见该 change 的 `design.md` S8（仅 1 条既有 auto-pick 用例按 E3 新语义更新并补一条拒绝用例，其余 12 条语义未动、仍绿）；`test_rdd_builder_phase0_auto_pick.bats` 37/37；`./test.sh --gates` ✅ ALL PASSED；`report_regression.sh` 245/245、新增失败 0；pytest unit 3935 passed / integration 201 passed；`.rddf/improvements/` 文件数实施前后均为 340（零副本）
- [x] **V-8** 状态归置完成：docs/adr 下不再有「待采纳」的 P0 契约文档，0049/0050 各带被取代条款的注记，`python3 _lib/adr_index_generator.py --check` rc=0。 —— 已实施（ADR 侧直接取证，随本 change 交付）：ADR-0049 Status = 「已采纳（2026-12-03 追认 as-built；Decision 4 与 `:139-141` 被 ADR-0065 取代）」、ADR-0050 Status = 「已采纳（2026-12-03 追认 as-built；Decision 5 被 ADR-0065 取代）」⇒ P0 契约文档无「待采纳」残留；`python3 _lib/adr_index_generator.py --check` ⇒ `OK … index block, ADR refs and counts are consistent`（rc=0）
- [x] **V-9** 本篇自身过 ADR-0060 形态门（行数预算 / 备选表结论列 / 独立 Verification 章 / Status 行长度 / 无过程日志标题）。 —— 已实施（ADR 侧直接取证）：`bash skills/rdd-arch/scripts/adr_shape_check.sh --all --diff-baseline` ⇒ 「✓ ADR 形态增量门通过（存量 163 项已冻结，新增 0）」；逐篇核 `adr_shape_findings()` 对 ADR-0065 / ADR-0064 各 **0 findings**（含正文行数 ≤250、备选表 ≥3 行且有「结论」列、独立 Verification 章、Status 行 ≤200、无过程日志标题）
