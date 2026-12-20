# ADR-0068: 门控聚合层单一真源收敛 + 架构判据的验收边界

> **状态**: 已采纳
> **日期**: 2026-12-20
> **审稿报告**: `.rddf/reviews/ADR-0068-gate-aggregator-single-source.md`
> **决策者**: architect
> **关联 change**: `backlog: retire-gate-mechanism-registry`（D1/D4/D5）、`backlog: align-gate-at-archive`（D2/D3/D6/D7）
> **AC 映射**: 暂缺 —— 两个后续 change 尚未立项，AC 编号由 rdd-builder P0 生成后回填（本 ADR 的 V-* 是决策前瞻判据，不是 feature AC）
> **被替代 / 被修订**: 替代 `ADR-0007`；修订 `ADR-0019:90`、`ADR-0014:113,128` 的注册载体条款；使 `ADR-0011:9,61,70,343` 的门控关系段失效

## Context

一次验收覆盖缺口审计（`.rddf/reviews/verify-gap-audit-2026-12-20.md`）留下两个待决问题：

1. **G-4**：`_lib/gate.py:378-408` 注册了 17 项阶段检查，`GateMechanism.verify_transition` 无生产调用点
   ⇒ 读者以为 ADR-0019 的 change↔ADR 对齐检查在把关，实际只在自测里被跑过。CI 的两个同名 step
   （`.github/workflows/test.yml:99-103,132-137`）只跑 `pytest`，不拿本仓数据判定。
2. **G-1**：验收判据唯一来源是 proposal（`_lib/verifier/protocol.py::parse_acs`），ADR 的 `## Verification` 章
   无任何代码读取；「0 个 AC」在 `SKILL.md:319`（pass-through）、`_lib/cli/rdd_verify_cmd.py:299-308`（pending）、
   `:395-405`（空集 ⇒ `complete=True` 放行）三处语义互不一致。

**既有约束（不是本决策新立的）**

| 约束 | 位置 | 作用 |
|---|---|---|
| ADR-0019 三检查在 `STRICT_CHANGE_GATE=yes` 时应为 error | `ADR-0019:76-82` | 接归档门是该 ADR 已写过的意图 |
| 存量形态债「不追溯」+「存量收敛前不得接入 CI」 | `ADR-0060:52,86,93` | 任何 ADR 侧新校验只能是增量 |
| arch-done 已降为单门控（ADR ≥ 1） | `ADR-0048:53-59` | 不宜再叠一层门 |
| 治理面已裁决 `AC 映射` 与判据来源第 4 项 | `build.md:271,294-299,379,565` | 产品侧解析命中 0（`grep -rn "AC 映射" _lib skills docs/architecture`），属已定未落地 |

**实测事实**（本会话自行复核）

- `openspec/changes/` 被 `.gitignore:47` 排除 ⇒ `git ls-files` = **0**；`.rddf/state` 跟踪 1 个文件；
  `.rddf/state/state-vector.json` **不存在**。同仓已有恒绿空跑先例（`test.yml:139-154`）。
- `arch_done` 4 项已有活执行点：3 项与 `ArchQualityReport.verify`（`_lib/arch_quality_gate.py:857-860`）共用同一批
  函数对象，路径 `skills/rdd-arch/SKILL.md:591-593` → `scripts/arch_quality_report.sh`；`adr_exists` 由
  `arch_done_gate.sh:49-56` 覆盖。`propose_quality_checks` 有活路径（`propose_quality_hook.py:20`）。
- 真缺口只有 ADR-0019 三项：`ChangeAlignmentReport.verify`（`_lib/change_alignment.py:269`）仅被单测调用。
- `GateMechanism` 有 13 处 `return (True, None)` 早退 + state vector 读失败只 warning（`gate.py:455-462`）；
  `register_gate_check` 零生产调用方，`_lib/plugins/` 只有 README 与 sample_detector。
- `_lib/change_alignment.py` 现为 defensive-pass：缺 `design.md`/`tasks.md` ⇒ `(True, None)`（`:221-222,:243-244`），
  且 `:184` 的理由引用了将被 D1 退役的 `artifacts_complete`；`ChangeAlignmentReport` 无 skipped 字段（`:259-266`）。
- 归档侧旁路：`archive_gate_check` 在 `FORCE_ARCHIVE_INCOMPLETE=yes` 时直接 `return 0`（`_lib/archive.sh:778-780`），
  **不写任何审计**；`check_tasks_completion` 缺 `tasks.md` 时 no-op 放行（`:140-142`），且自带 `SKIP_TASKS_GATE`。
- 存量：归档 proposal 451 / 含 AC 段头 336 / 零 checkbox 238；ADR 67 份中写 `AC 映射` 9、写 `关联 change` 11；
  形态债 163 项（`missing_verification` 56、`verification_section_empty` 2）。当前无活跃 change、无 worktree。
- 存在性判据已含「非空」（`_verification_findings:306-313`）⇒ 空壳章已被拦，残余风险只剩「填一条无意义勾选项」。

## Decision

### D1（G-4 结论）`chosen: c` —— 定向退役**注册层**，不退役**检查实现**

删除 `_lib/gate.py` 的 `_DEFAULT_CHECKS`（`:378-408`）、`GateMechanism`（`:411-529`）与插件注册面
（`register_gate_check:53`、`_PLUGIN_REGISTRY`，连带处置 `_lib/plugins/README.md` 与 `sample_detector.py`）。
`ADR-0007` 状态改 `已替代为 ADR-0068`；`ADR-0019:90` 与 `ADR-0014:113,128` 的注册载体条款加修订注（两 ADR 的
Decision 与判据继续有效）；`ADR-0011:9,61,70,343` 的门控关系段需同步改写。

**17 项逐项处置**

| # | check（transition） | 现有执行点 | 处置 |
|---|---|---|---|
| 1 | `adr_exists` (arch) | `arch_done_gate.sh:49-56` | 删注册，实现保留 |
| 2-4 | `arch_alignment` / `adr_no_placeholders` / `arch_handoff_actionable` (arch) | `ArchQualityReport.verify:857-860`（同函数对象，活） | 删注册 |
| 5 | `arch_handoff_exists` (plan) | rdd-planner 阶段入口自检（非同名门） | 删注册；由 D4 守卫登记为豁免 |
| 6 | `changes_committed` (plan) | `check_worktree_commits`（`archive.sh:95`）**仅 `openspec_tracked=true` 路径** | 删注册，标注路径限定 |
| 7 | `artifacts_complete` (plan) | `check_tasks_completion:129` —— **语义不等价**：gate 版是 proposal/design/tasks 存在性 error（`gate.py:182-191`），归档版是 checkbox 比率且缺 `tasks.md` 即 no-op（`:140-142`） | 删注册；存在性缺口由 D6 的引用非空校验部分补回 |
| 8 | `openspec_validate` (plan) | `test.yml:159` | 删注册 |
| 9 | `deps_analyzed` (plan) | **无**（仅 `gate.py:194` 定义 + `:390` 注册） | **删**（不迁移，见下） |
| 10 | `plan_review_dismissed` (plan) | **无**；且判据读 state vector `plan_side.review_validation_override`（`gate.py:284`），本仓无 `state-vector.json` | **删**（不迁移，见下） |
| 11 | `propose_quality_checks` (plan) | `propose_quality_hook.py:20` | 删注册 |
| 12-14 | ADR-0019 三项 | 仅单测 | **接进归档门**（D2），保留 `ChangeAlignmentReport` |
| 15 | `worktrees_empty` (ship) | 归档清理链，`openspec_tracked=true` 路径 | 删注册，标注路径限定 |
| 16 | `archive_empty` (ship) | 同上 | 删注册 |
| 17 | `tests_pass` (ship) | CI pytest steps | 删注册（连带消除：不传 `cwd` 且口径 `tests/unit/` 与文档写的 `pytest tests/ -v` 不符） |

**#9/#10 的处置理由（不是零损失，如实记）**：两项均无 change 粒度可迁移的输入面——`deps_analyzed` 读机器全局态
（`.deps-output.md`），`plan_review_dismissed` 读 state vector；由于 `verify_transition` 从来没有调用点、
且 state vector 文件不存在，这两项**过去也从未产生过任何可观测拦截**。故按「删除」而非「迁移」处置，
真实覆盖损失记入 Consequences 与后续待办，不伪装成等价覆盖。

### D2 真缺口按 change 粒度、归档时点接线

`archive_gate_check`（`_lib/archive.sh:773`）调 `ChangeAlignmentReport.verify(root, change_name)`，其中
**`root` 取 `authoritative_root(project_root, change_name)`**（worktree 优先，回退主仓）——理由：`design.md`/`tasks.md`
在双根常态下可能只存在于 worktree 一侧，单根签名会重演 `ADR-0066:21-28` 记载的 arch 门假绿/假红。
级别沿用 ADR-0019 矩阵：默认 warning，`STRICT_CHANGE_GATE=yes` 升 error（`change_alignment.py:271,283` 已实现），
**首次落地一个月只警告**。

**旁路对称性**：该调用必须放在 `FORCE_ARCHIVE_INCOMPLETE` 早退（`:778-780`）**之前**，使新判定不可被该变量无痕绕过；
同时给 `FORCE_ARCHIVE_INCOMPLETE=yes` 补一行 `audit_bypass_log`，与 D7 的豁免路径同一纪律。

### D3 缺输入判 `skipped-missing-input`（定义到作用层，不做全局翻转）

**禁止**「无 state vector ⇒ 所有门红」（本仓根本没有该文件）。规则与落点：

| 条件 | 默认级别 | `STRICT_CHANGE_GATE=yes` | 报告字段 | 退出码 |
|---|---|---|---|---|
| 检查声明需要的输入缺失（`design.md`/`tasks.md` 不存在） | 不阻断 | 计入 `failed_checks` ⇒ 阻断 | 进 `warnings` + `detail[name].severity="skipped"` | `archive_gate_check` 沿用既有 0/1 |

这同时意味着把现有 defensive-pass（`:221-222,:243-244` 的 `(True, None)`）**改造**为该三态之一，
并改写 `:184` 引用 `artifacts_complete` 的过期理由。因此 `_lib/change_alignment.py` 属**实质改动面**，
不只是调用方适配（见影响范围）。

### D4 「聚合器可达」守卫取代「注册即可达」守卫

守卫键集合取自三个**活**聚合器——`ArchQualityReport.verify` 列表、`ChangeAlignmentReport.verify:274-276`、
doctor 的 `_GATES`；豁免清单 `.rddf/config/gate-check-exemptions.txt`（该目录不在 `.gitignore` 排除项内）。
不得以 `GateMechanism.get_registered_check_names()` 为键源：D1 落地后该方法即不存在，守卫会自杀。

### D5 CI step 名实一致（改名，不加命令）

`test.yml:99-103`、`:132-137` 改名含 `(unit tests only)`，并同步 `test.sh` 的 `NOT_MIRRORED`；
否则 `tests/unit/test_ci_local_mirror.py:18-22` 的反向核查会红——该测试正是现成的防漂移机制。

### D6（G-1 结论）`chosen: exclude + 映射闭合` —— ADR 判据不并入 AC 集

verdict 条目集仍只来自 proposal（`parse_acs` 保持单源）。归档门增量校验：

1. 本 change 引用的 ADR（复用 `_extract_adr_ids_in_change`，读 `design.md`，**不新造** change 级字段）
   其 `## Verification` 章必须非空且 ≥1 条可勾选——**复用** `_verification_findings` 的口径，不新写第二套存在性判据。
2. 该章每条判据要么带 `AC 映射 → change AC 编号`，要么在 proposal AC 段反向标注来源 ADR 条目。
3. 缺映射 ⇒ 报 **`unmapped_verification`**，与 `missing_verification` 是两个信号，不得合并计数；
   级别沿用 D2 矩阵（默认 warning，strict 升 error）。
4. **计算落点限定**：`unmapped_verification` **只在归档门的 D2 调用点算**，不得写进 `_verification_findings`
   或任何 shape 判定函数——否则它会随 `adr_shape_check --all` 进 CI 增量门，与 V-8「不入冻结基线」构成两难。

**不并入 AC 集的理由**：① `classify.py:14,42` 的启发式针对「AC 与实现不符」，ADR 级判据失败天然含
`missing`/`absent` ⇒ 必被误判 `implementation_gap` ⇒ 白烧 ADR-0034 的 3 轮额度；② AC 集扩容会让已落盘的
`schema_version: 2` cache 立刻被判不完整；③ 把决策前瞻判据降格为 feature AC 违反 `build.md:565` 落点纪律。

### D7 「0 个 AC」统一为 pending + 归档门 fail-closed（仅新归档动作）

改 `SKILL.md:319` 的 pass-through 行，保留 CLI 的 `pending`，并让 `validate_cache_for_archive` 在
`len(acs) == 0` 时返回 `complete=False`。显式豁免写 `ac_source: "none"` + 理由并调
`_lib/bypass_audit.sh::audit_bypass_log` 记一行。存量 238 份零 checkbox 的归档 proposal **不追溯**。
旁路担忧不成立：旁路已有机判审计，而「静默 pass」才是今天最不透明的路径。

### D8 后续拆两个 change，不得合并

`retire-gate-mechanism-registry`（D1/D4/D5，纯删 + 改名）与 `align-gate-at-archive`（D2/D3/D6/D7，纯加）。
混在一个 diff 里会让 D4 守卫「先红后绿」的判别力证据无法留档。

### 影响范围

- **In Scope**: `_lib/gate.py`（退役，含插件注册面）、`_lib/plugins/`（README + sample 处置）、
  `_lib/archive.sh`（新增调用点 + 旁路审计）、**`_lib/change_alignment.py`（defensive-pass 改三态 + 过期理由改写，属实质改动）**、
  `.github/workflows/test.yml` + `test.sh`、`skills/rdd-verifier/SKILL.md`、`_lib/cli/rdd_verify_cmd.py`、
  `_lib/verifier/cache.py`、`docs/adr/ADR-0007|0011|0014|0019`（状态与修订注）。
- **Out Scope**: 不改 ADR-0019 的阈值与关键词表；不批量补 56 份 ADR 的章；不实现 Tier 2（`ADR-0019:95-97`）；
  不改 `classify_failure` 关键词表；**不**把 `unmapped_verification` 塞进 `docs/adr/.adr-shape-baseline.json`
  ——冻结基线的「只拦新增」已把 163 项形态债永久化（`test.yml:120-124` 自述「永远清不完」），
  新家族入基线即复制同一失败；存量收敛另立 convergence change。

### 备选方案

| 备选 | 结论 | 理由 |
|---|---|---|
| (b) 把 17 项接进 CI | **拒绝** | 输入面在 CI 上是空集（`openspec/changes/` 被 `.gitignore:47` 排除），只会复刻恒绿空跑 step 并造出第三处注册 |
| (a) 保留 `GateMechanism` 接流程 | **拒绝** | 与 `ArchQualityReport`/`ChangeAlignmentReport`/`archive_gate_check`/`rddf validate` 四套并存；`ADR-0007:301-306` 六条待办全未勾、接线目标阶段名已随 ADR-0043/0044/0063 消失 |
| (c) 整族退役（含实现） | **拒绝** | 会把唯一真缺口（ADR-0019 三项）一并删掉。采 D1+D2 组合 |
| #9/#10 迁到 change 粒度 | **拒绝** | 两者输入面是机器全局态与 state vector，本仓不存在；伪造「已迁移」会把死判据换个地方继续死。改为如实标「删」并记损失 |
| 全局 fail-closed（缺 state vector 即全红） | **拒绝** | 本仓无 `state-vector.json`，字面执行 = 任何一次门调用必红。改为 D3 三态 |
| G-1 include（并入 AC 集） | **拒绝** | 见 D6 三条理由 |
| G-1 exclude 纯形态（降人工参考） | **拒绝** | 需反转已生效治理面契约（`build.md:271,294-299`），且对 56 份缺章零压力 |
| D1 定向退役 + D2 归档接线 + D6 映射闭合 | **接受** | 活路径已在 ⇒ 零功能损失（#9/#10 除外，已如实记）；真缺口补最后一根线；不引入第二 AC 源；不动存量 |

## Consequences

### 正面

- 每个检查只剩一个聚合层归属，「注册了但无人调用」被 D4 守卫机械可查。
- ADR-0019 从「已采纳但不在流程上」变成在归档时点真跑，`STRICT_CHANGE_GATE` 首次被兑现。
- 「验收通过」不再蕴含「AC 集为空也通过」，且不把架构判据塞进 feature 层造成路由失真。

### 负面 / 风险

- **已知覆盖损失**：#9 `deps_analyzed`、#10 `plan_review_dismissed` 随 D1 消失，无等价替代（过去也从未生效）；
  #7 的存在性判定在归档侧只剩 D6 的部分覆盖，且 `openspec_tracked=false` 路径本就少这些步骤（`ADR-0061:143` 明文不修）。
- 删除 `GateMechanism` 需连带处理测试（`tests/unit/test_gate.py` 465 行、`tests/integration/test_gate_transition.py` 273 行、
  `tests/unit/test_gate_no_review_debt.py` 17 行）与 conftest 的 identity-merge 引用 ⇒ 必须与 D2 分 change，否则红绿无法归因。
- D3 把 defensive-pass 改三态是**语义改造**，会让今天静默通过的 change 变成 warning 可见 ⇒ 首月量级未测。
- D6 要求新 ADR 写 `AC 映射`，现网仅 9/67 写过 ⇒ 迁移期 WARNING 密集，已用「首月只警告 + 不入基线」压住。

### 后续待办

- [ ] 立项 D8 两个 change，并回填本 ADR 的 `关联 change` 与 `AC 映射`
- [ ] `暂不修复`：`deps_analyzed` / `plan_review_dismissed` 若将来需要，须先设计 change 粒度输入面（不沿用全局态）
- [ ] 治理面移交：核对 `build.md:294-299` 与新口径的措辞对齐（属另一仓，本决策不代改）
- [ ] `未来参考`：56 份缺章 ADR 的存量收敛，单立 convergence change

## Verification

- [ ] **V-1** `grep -rn "class GateMechanism\|_DEFAULT_CHECKS\|register_gate_check\|_PLUGIN_REGISTRY" _lib skills` 无命中，
      且 `_lib/plugins/` 的 README 与 sample 已处置 ⇒ 退役完整，不留纸面契约
- [ ] **V-2** `grep -rn "ChangeAlignmentReport.verify" _lib/archive.sh` 命中，且调用点行号**早于** `FORCE_ARCHIVE_INCOMPLETE` 早退 ⇒ 新门不可被无痕绕过
- [ ] **V-3** D4 守卫在空豁免清单下对当前仓库状态必**红**（预判：ADR-0019 三项当时无调用点），D2 落地后转**绿**；键集合来自活聚合器
- [ ] **V-4** fixture「Verification 章只有一条 `- [ ] 略` 且无 `AC 映射`」⇒ 报 `unmapped_verification`；
      fixture「章完全缺失」⇒ 报 `missing_verification`；两信号计数相互独立
- [ ] **V-5** fixture「tasks 全勾 + proposal 无 AC 段」⇒ 归档拒绝且文案指出豁免路径；带理由豁免 ⇒ 放行且 `.bypass-audit.jsonl` 多一行；
      `FORCE_ARCHIVE_INCOMPLETE=yes` ⇒ 放行且同样留下审计行
- [ ] **V-6** fixture 在 worktree 模式下归档 ⇒ D2 读到的是 worktree 根的 `design.md`/`tasks.md`（断言不是主仓副本）
- [ ] **V-7** `skipped-missing-input` 三态可判：缺 `design.md` 时默认不阻断但出现在 `warnings` 与 `detail.severity`；
      `STRICT_CHANGE_GATE=yes` 时进 `failed_checks` ⇒ 归档返回 1
- [ ] **V-8** `docs/adr/.adr-shape-baseline.json` 中不存在 `unmapped_verification` 键；且该信号不出现在 `adr_shape_check.sh --all` 的输出里（证明未混入 shape 判定）
- [ ] **V-9** `test.yml` 两个 step 名含 `(unit tests only)` 且 `python3 -m pytest tests/unit/test_ci_local_mirror.py -q` 绿
- [ ] **V-10** 关系面闭合：`ADR-0007` 状态为 `已替代为 ADR-0068`；`ADR-0019`/`ADR-0014` 状态未变且各有修订注；
      `ADR-0011` 的门控关系段已改写；`python3 _lib/adr_index_generator.py --check` 绿
- [ ] **V-11** 不追溯存量：238 份零 checkbox 的归档 proposal 在新语义下无一条被重判失败

## References

- 证据台账与可重放命令：`.rddf/reviews/verify-gap-audit-2026-12-20.md`
- 待决改进项：`.rddf/improvements/wire-gate-mechanism-transitions.md`、`.rddf/improvements/fix-verifier-ac-source-adr-gap.md`
- 相关决策：`ADR-0007`（被替代）、`ADR-0011`/`ADR-0014`/`ADR-0019`（载体或关系条款被修订）、
  `ADR-0034`（3 轮额度）、`ADR-0045`、`ADR-0048`（单门控）、`ADR-0057`、`ADR-0060`（存量不追溯）、
  `ADR-0061:143`（false 路径少四步）、`ADR-0066:21-28`（双根签名教训）
- 存量计数口径（采集于 2026-12-20）：归档 proposal 451 / 含 AC 段头 336 / 零 checkbox 238
  （正则 `^[[:space:]]*[-*][[:space:]]*\[[ xX]\]` 逐文件计数）；ADR 67（不含模板）/ `AC 映射` 9 / `关联 change` 11；
  形态债 163（`missing_verification` 56、`verification_section_empty` 2）
