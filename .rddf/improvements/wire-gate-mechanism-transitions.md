---
优先级: P1
priority: P1
来源: "2026-12-20 验收覆盖缺口审计 G-4（.rddf/reviews/verify-gap-audit-2026-12-20.md）"
阶段: phase-2
分类: quality-gate
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-22 归档） · 原记录：待审查"
生成时间: 2026-12-20
主题: 阶段步骤化执行
依赖: ADR-0068, ADR-0007, ADR-0019, ADR-0048, ADR-0057, ADR-0066
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# wire-gate-mechanism-transitions

**主题**: 阶段步骤化执行

## 审稿记录

metis 1 轮（2026-12-20，四份合并，本份 1 轮在预算内）。逐条处置（承重结论已本会话复核）：

- **采纳 P0-1（AC-2 恒真）**：原 grep 未排除 `_lib/gate.py` 自身 ⇒ 命中的正是 `:448` 定义体与 `:528` 内部调用，
  **今天已非空**，不可判别。已换口径（排除自身与注释行），并补 (c) 分支的替代断言。
- **采纳 P0-2（AC-4 自我豁免）**：原文「必须为真或红」＝红绿都算通过。已改为「空豁免清单时对本仓当前状态**必红**」
  （可预判：17 项 check 的生产调用点为 0），并写死守卫键来源 `GateMechanism().get_registered_check_names()`（`:437`）。
- **采纳 P0-3（候选缺事实）**：核实 `_check_tests_pass`（`:331-337`）在 check 内部
  `subprocess.run(["python3","-m","pytest","tests/unit/",...])` 且**不传 cwd** ⇒ 走 (a) 等于在归档前夕跑一整轮 pytest，
  成本远高于「薄封装子命令」；核实 checks 取根为 `ctx.get("project_root", ".")`（**6 处**）⇒ 不传即随 cwd 漂；
  核实 `verify_transition` 在 state vector 读失败时只 `logger.warning`（`:455-462`）＝**fail-open**，
  worktree 内「接了但恒通过」会重演本稿要修的失联。三条已写进候选说明。
- **采纳 P0-4（(c) 连带测试清单）**：核实这些断言真实存在
  （`tests/integration/test_gate_transition.py:193,212-213` 断言 `get_registered_check_names()` 含 `tests_pass`/`adr_exists`；
  另有 `tests/unit/test_gate.py` 465 行、`tests/unit/test_change_alignment.py` 496 行、
  `tests/unit/test_gate_no_review_debt.py` 18 行）⇒ 已写成 AC。
- **采纳 P0-5（重复接入造第二真源）**：核实 `openspec validate` 在 CI 已有执行点
  （`.github/workflows/test.yml:159` `Spec contract validation gate`）⇒ (a) 明确「只接当前无执行点的项」。
- **采纳 P1（AC-1/AC-3 不可机判）**：AC-1 改为含 `chosen: a|b|c` 的可 grep 小节；AC-3 补 stdout 含 check 名的字面判据。
- **采纳 P1（CI 镜像契约）**：改 `test.yml` 命令/名会打红 `tests/unit/test_ci_local_mirror.py`
  （双向核查 `:38,62-64`）⇒ 已补 AC。
- **采纳 P1（范围不一致）**：原「待 architect #2」把 `_lib/plugins/` 拉进来但 AC 未覆盖 ⇒ 已补第 3 条决策项与对应 AC。
- **采纳 P1（基线脚本长出第三套）**：已加与 `adr_shape_check.sh --diff-baseline` / G-3 账本共用约定的决策项。

### 决策回填轮（2026-12-20，不占 metis 预算）

本稿后半部按 `ADR-0068` 的结论重写（原「三选一」段落与其 AC 在 D1 落地后自相矛盾：
AC 要求存在的 `get_registered_check_names()` 正是被删对象）。**未再跑 metis**，理由：
本轮判据全部引自已过 oracle + critic 双审的 `ADR-0068` V-*，属决策回填而非重新做 gap 分析
（治理面 metis 预算为该 improvement 总计 1 轮，已用尽）。
⚠ 改动量已超过原文件 1/3 ⇒ 若你认为该阈值必须触发再审，说一声我再补一轮（需你明确批准）。

## 架构依据

ADR-0007 定义 `GateMechanism`（阶段转换校验），ADR-0019 在其上注册 change↔ADR 三项对齐检查。
两者都在代码里，**都不在流程上**：

- `_lib/gate.py:378-408` 注册 `arch_done`(4) / `plan_done`(10) / `ship_done`(3) 共 **17 项**，
  含 `change_adr_refs_valid`(`:392`) / `change_no_contradiction`(`:393`) / `change_task_traceability`(`:394`，阈值 0.8)。
- 生产调用点为 **0**：`grep -rn "GateMechanism\|verify_transition" --include=*.py --include=*.sh --include=*.md _lib skills docs`
  只命中 `_lib/gate.py` 自身（定义 + `:528` 内部调用）、`_lib/plugins/README.md:48,66`、
  `docs/architecture/gates-and-quality.md:28` —— 全是文档示例。
- 聚合入口 `ChangeAlignmentReport.verify()`（`_lib/change_alignment.py:269`）只被 `tests/unit/test_change_alignment.py` 直接调用。
- `find . -name "plan_done_gate.sh"` → 空。
- `arch_done` 的**实际**门是另一套：`skills/rdd-arch/scripts/arch_done_gate.sh:26-70` 的「单门控 ADR ≥ 1」
  （`:40` 注释 `per ADR-0048`），由 `skills/rdd-arch/SKILL.md:509` 调用。
- 归档侧无架构回看：`grep -in "adr" _lib/archive.sh` 命中全是注释。

**两个 CI step 名与实效不符**（最误导人的一点）：

| step | 实际命令 | 拿本仓数据判定？ |
|---|---|---|
| `Arch quality gate (strict mode)`（`test.yml:99-103`） | `pytest tests/unit/test_arch_quality_gate.py` | **否** |
| `Change alignment gate (strict mode)`（`test.yml:132-137`） | `pytest tests/unit/test_change_alignment.py` | **否** |
| `ADR shape gate (incremental, frozen baseline)`（`test.yml:125-131`） | `adr_shape_check.sh --all --diff-baseline` | **是**（对照样板） |

## 范围

> **决策已回填**：architect 已裁决 `chosen: c`（见 `docs/adr/ADR-0068-gate-aggregator-single-source.md` D1）。
> 原「(a)/(b)/(c) 三选一」不再是本稿待办；本稿范围随之**收窄为 ADR-0068 D8 的前半部分**
> （change `retire-gate-mechanism-registry`）；D2/D3/D6/D7（change `align-gate-at-archive`）不在本稿。

- In Scope: 退役 `_lib/gate.py` 的注册层（`_DEFAULT_CHECKS` + `GateMechanism` + 插件注册面）、
  建「聚合器可达」守卫、让两个 CI step 名实一致。
- Out Scope: 不改任何单项检查的**判据本身**（0.8 阈值、关键词表、80% 追溯算法一律不动）；
  不改 `ADR shape gate`（已正确）；不重排 `_DEFAULT_CHECKS` 条目顺序（避免连累镜像契约测试）；
  **不**在本稿接线 ADR-0019 三项（归 `align-gate-at-archive`）；**不**新增聚合器。

## Why

「有门」与「门在流程上」是两件事。今天读代码的人会以为 ADR-0019 的对齐检查在把关，
实际它只在自测里被跑过。目标状态只有一条判据：**每个检查只剩一个聚合层归属，且该层有调用点；
没有调用点的必须在豁免清单里显式承认。**

## What Changes

1. **退役注册层**（ADR-0068 D1）：删除 `_lib/gate.py` 的 `_DEFAULT_CHECKS`（`:378-408`）、
   `GateMechanism`（`:411-529`）、插件注册面（`register_gate_check:53` + `_PLUGIN_REGISTRY`），
   连带处置 `_lib/plugins/README.md` 与 `sample_detector.py`（该扩展点经核实零消费者、无 loader）。
   **检查实现一律保留**在各自真源（`_lib/change_alignment.py`、`_lib/arch_quality_gate.py`）。
2. **17 项逐项处置按 ADR-0068 的处置表执行**，其中两项如实记为**覆盖损失**、不得伪装成等价迁移：
   `deps_analyzed`（读机器全局态 `.deps-output.md`）与 `plan_review_dismissed`（读 state vector，
   而本仓 `.rddf/state/state-vector.json` 不存在）—— 两者过去也从未产生可观测拦截。
3. **聚合器可达守卫**（D4）：键集合取自三个**活**聚合器（`ArchQualityReport.verify:857-860`、
   `ChangeAlignmentReport.verify:274-276`、doctor 的 `_GATES`），豁免清单落
   `.rddf/config/gate-check-exemptions.txt`（该目录不在 `.gitignore` 排除项内，可跟踪）。
   ⚠ **不得**以 `GateMechanism.get_registered_check_names()` 为键源——动作 1 落地后该方法即不存在，
   守卫会自杀（这是原稿的自相矛盾处，本次回填消除）。
4. **CI step 名实一致**（D5）：`test.yml:99-103`、`:132-137` 改名含 `(unit tests only)`，
   并同步 `test.sh` 的 `NOT_MIRRORED`（否则反向核查 `tests/unit/test_ci_local_mirror.py:18-22` 会红）。
5. **文档关系面**已由 architect 在 ADR-0068 收口时完成（ADR-0007 转已替代、ADR-0019:90 与
   ADR-0014:113,128 加载体注、ADR-0011:343 加归属更新）⇒ 本稿只**验证一致性**，不重做。

## Acceptance

判据直接引 `ADR-0068` 的 V-*（该 ADR 已过 oracle + critic 双审，可判别性经审），本稿只引用、不新设判据。

- [ ] **V-1**：`grep -rn "class GateMechanism\|_DEFAULT_CHECKS\|register_gate_check\|_PLUGIN_REGISTRY" _lib skills` 无命中，
      且 `_lib/plugins/README.md` 与 `sample_detector.py` 已处置（删除或改指活聚合器）⇒ 不留纸面契约
- [ ] **V-3**：聚合器可达守卫在**空豁免清单**下对本仓当前状态必**红**（预判：ADR-0019 三项当时无调用点，
      属 `align-gate-at-archive` 的收口面 ⇒ 本稿落地后该项进豁免清单并转绿，豁免理由必须写进清单行）；
      键源为活聚合器，**不得**硬编码名单、**不得**用 `get_registered_check_names()`
- [ ] 守卫失败输出可定位到聚合器/check 名（断言 stdout 含 `<name>:` 字面）
- [ ] 测试面：动刀前先跑 `python3 -m pytest tests/unit/test_gate.py tests/integration/test_gate_transition.py tests/unit/test_gate_no_review_debt.py -q` 留基线输出，确认这三份（+ conftest 的 identity-merge 引用）就是全部依赖面，再处理；`./test.sh --full --regression` 无 KNOWN_FAILURES 之外新增失败
- [ ] **V-9**：`test.yml` 两个 step 名含 `(unit tests only)`，且 `python3 -m pytest tests/unit/test_ci_local_mirror.py -q` 绿
- [ ] **V-10（只验证不重做）**：`ADR-0007` 为 `已替代为 ADR-0068`；`ADR-0019`/`ADR-0014` 状态未变且各有载体注；
      `ADR-0011` 门控关系段已更新；`python3 _lib/adr_index_generator.py --check` 绿
- [ ] **范围守卫（防顺手接线）**：本 change 的 diff 不得出现对 `archive_gate_check` 的新增调用（归 `align-gate-at-archive`）；出现即判越界
- [ ] `ARCH_SHAPE_CHECK=yes bash skills/rdd-arch/scripts/adr_shape_check.sh --all --diff-baseline` 仍报「新增 0」

## Capabilities

- 把「一个检查属于哪个聚合层」从四处并存收敛到一处，并让「有注册无调用」这类漂移机械可查。
- 新增「聚合器可达」守卫形态（键源 = 活聚合器）；与 `wire-review-debt-gate-phase25` 的
  「门必须有可 grep 的调用点」结构断言同族，可复用。
- ADR-0019 三项本身不变（仍休眠），其接线由 `align-gate-at-archive` 承接 —— 本稿只保证
  「退役后不再有第二处假装在把关」。

## Impact

- 触及：`_lib/gate.py`（退役，含插件注册面）、`_lib/plugins/`、`.github/workflows/test.yml`、`test.sh`
  （`NOT_MIRRORED`）、新文件 `.rddf/config/gate-check-exemptions.txt`、上列测试文件、
  `docs/architecture/gates-and-quality.md`（其中 `GateMechanism` 的描述需同步，否则文档指向已删对象）。
- **不**触及：`_lib/change_alignment.py` 的语义改造与 `_lib/archive.sh` 的接线（归 `align-gate-at-archive`）。
- 风险：删除面较大（约 755 行测试 + 注册层）；若与 D2 混进同一 change，「守卫先红后绿」的判别力证据
  无法留档 ⇒ ADR-0068 D8 已明令分两个 change。
- 顺序约束：本项与 `add-test-coverage-baseline-gate` 同改 `.github/workflows/test.yml`，
  与 `wire-review-debt-gate-phase25` 同改 `_lib/gate.py` ⇒ **三者不得并行分派**。

## 决策回填（原「待 architect 定夺」，2026-12-20 闭合）

| 原待决项 | 结论 | 落点 |
|---|---|---|
| 1. (a)/(b)/(c) 三选一 | **`chosen: c`**（定向退役注册层，保留实现）。(b) 被否决：`openspec/changes/` 被 `.gitignore:47` 排除 ⇒ CI 上输入面是空集，只会造出恒绿空跑 step | `ADR-0068` D1 |
| 2. `_lib/plugins/` 扩展点是否一并退役 | **是**：`register_gate_check` + `_PLUGIN_REGISTRY` + README/sample 一并处置（零消费者、无 loader、目录不存在的引用） | D1 + V-1 |
| 3. 冻结基线是否与 G-3 共用形态 | **是**，共用「账本 + 只拦新增」的比较脚本约定；且**禁止**把新家族塞进 `docs/adr/.adr-shape-baseline.json`（冻结基线已把 163 项形态债永久化） | D6-4 + Out Scope + V-8 |
| 4. `verify_transition` 的 fail-open 是否改 fail-closed | **不改该类**（随 D1 删除）。规则改为：缺输入判 `skipped-missing-input`，默认计入报告、**不计入通过**，`STRICT_CHANGE_GATE=yes` 时阻断；落点在活聚合器 | D3（归 `align-gate-at-archive`） |
| 5. ADR-0019 三项的接线时点 | **归档时点、change 粒度**；`root = authoritative_root(project_root, change_name)`；且调用必须早于 `FORCE_ARCHIVE_INCOMPLETE` 早退（该变量为裸 `return 0` 不写审计） | D2（归 `align-gate-at-archive`） |
