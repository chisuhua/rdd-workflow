# 验收阶段覆盖缺口审计 —— 架构验收项 / 遗留清扫 / 覆盖率 / 架构债务（2026-12-20）

> 触发：用户追问「验收阶段是否会检查 ① 对应架构内容的验收项 ② 遗漏 / 遗留 / 测试覆盖 ③ 架构债务与代码债务」。
> 方法：只读调查（本会话 `read` / `grep` / `find` / 实跑 `adr_shape_check.sh`），每条结论带 `file:line`，
> 复核命令见文末第六节。本文档**不做判定、不改代码**，只登记缺口与既有覆盖情况。
>
> 一句话结论：`rdd-verifier` 是「**proposal 的 AC ↔ 实现证据**」一致性门，不是质量门、不是债务门。
> 三问里它只覆盖「遗漏」一项（且有机械守卫）；其余三项要么**前移到别的阶段**、要么**实现存在但未接线**、
> 要么**根本没有采集**。

---

## 一、结论速览

| 用户关切 | 验收阶段查吗 | 实际落点 | 是否阻断 |
|---|---|---|---|
| ADR 的 Verification 章（架构验收项） | **不查** | 无人读（G-1）；ADR 侧 58 个 ADR 本就缺该章 | 否 |
| AC 是否被漏判 | **查** | `validate_verdict_completeness()` | 是（归档门 fail-closed） |
| 遗留（TODO/FIXME/HACK/WORKAROUND） | **不查** | 实现存在但**无调用方**（G-2）；仅 doctor advisory | 否 |
| 测试覆盖率 | **不查** | 无采集配置（G-3）；CI 只有 pass/fail + shrink-only 基线 | 否 |
| 架构对齐 / 架构债务 | **不查** | 前移 `arch_done`/`plan_done`，但**注册未接线**（G-4） | 见 G-4 |
| 归档残留 / 旁路滥用 | 不在验收，在归档 | `post_archive_cleanup.sh` + `.bypass-audit.jsonl` | 部分（有月度阈值） |

---

## 二、四项缺口

### G-1　架构验收项零接入 —— AC 唯一来源是 proposal.md，且三处口径互不一致

**现象**

- `_lib/verifier/protocol.py::parse_acs(proposal_path)` 的入参就是单个 proposal 文件；段头只认
  `## 验收标准 | Acceptance Criteria | Acceptance(可选括注)`（`protocol.py:36-40`）与表格式 `| AC-N |`
  （`protocol.py:44-47`）。
- `grep -n "adr\|ADR" _lib/verifier/*.py` 全部命中都是**注释里的 ADR 编号引用**（ADR-0034/0045/0033），
  **没有一条读 `docs/adr/ADR-*.md` 的代码路径**。
- 治理面（`~/.config/opencode/prompts/build.md`「verifier 产出契约」判据来源第 4 项）要求 verifier 看
  「ADR 的 Verification 章（经元数据 AC 映射）」——**机器侧无实现**，纯靠人工自觉。

**后果量化（实测，非推断）**

```
bash skills/rdd-arch/scripts/adr_shape_check.sh --all --summary
→ ⚠️ ADR 形态越界（163 项）：missing_verification: 56 / verification_section_empty: 2
```

即 **58 个 ADR 没有可用的验收判据**（56 个无章 + 2 个空章），且这批存量已冻结进
`docs/adr/.adr-shape-baseline.json`，CI 的 ADR shape gate 走 `--diff-baseline` 只拦新增
（`.github/workflows/test.yml:125-131`）⇒ **存量永远不会因为验收而被清**。
即使补齐了章，验收阶段也不会去读——两侧都缺。

**三处口径互不一致（真正的风险点）**

| 位置 | 对「0 个 AC」的处理 | 证据 |
|---|---|---|
| `SKILL.md` 给 agent 的指令 | `exit 0`（pass-through，「视为无 AC 提案，跳过验证」） | `skills/rdd-verifier/SKILL.md:319` |
| CLI 聚合层 | 映射为 `pending` + `archive_ready=False`（**不**是 pass，也**不**是 halted） | `_lib/cli/rdd_verify_cmd.py:299-308` |
| 归档门完整性判定 | `acs == []` 时 `validate_verdict_completeness([], [])` 返回**无 problems** ⇒ `complete=True` ⇒ 放行 | `_lib/cli/rdd_verify_cmd.py:395-405`、`_lib/verifier/protocol.py:319-331` |

⇒ 归档门对「空 AC 集 + 空 verdict 的 cache」**不 fail-closed**。守卫的设计目标是防
「5-AC 提案只判 1 条」（`protocol.py:328-330` 原文），对「0-AC」这条退化路径没有断言。

**第四道兜底也是软的**：`_lib/archive.sh::verifier_contract_check` 在 `iteration.json`
**没有 verification 元数据**时返回 0、理由记 `verification-missing`（legacy fallback），
需 `RDDF_REQUIRE_VERIFIER_CONTRACT=yes` 才严格阻断（`_lib/archive.sh:719-723`、调用点 `:789-793`）。

**既有覆盖情况（避免误读）**

- 历史上锁定 pass-through 语义的断言**已 skip**：`tests/integration/test_rdd_verifier_self_contained.bats:131-141`
  原文「this test's pass-through assertion no longer has a working code path. Tracked as legacy test, not deleted」
  ⇒ **`SKILL.md:319` 那句话目前既无测试覆盖，又与 CLI 侧 `pending` 语义冲突**。
- 上游曾修过「AC 段为空」的一个子集：`.rddf/improvements/fix-proposal-ac-section-mapping.md`
  （2026-08-27 已归档，修的是 `generate_full_proposal.py` 段头不匹配导致 proposal 写空 AC）
  ⇒ 它管「立项时 AC 段有没有内容」，**不管**「验收时能不能读 ADR 判据」，不重叠。

**最小修复方向（需 architect 决策，不是 planner 拍板）**

1. `parse_acs` 增加第二来源：经 ADR 元数据的 AC 映射并入 AC 集（去重、标 `source: adr`）。
2. 把「0 AC」从 pass-through 改成**显式 `needs-revision`**（或至少让归档门对 `len(acs)==0` fail-closed），
   三处口径统一到一条。
3. 与 ADR-0060 的 `missing_verification` 基线联动：新增 ADR 若缺 Verification 章 ⇒ 其关联 change 不可归档。
   ⚠ 这会**反转 ADR-0060「存量不追溯」的既有决策**的一半语义 ⇒ 属 design_drift 面，须走 ADR。

---

### G-2　遗留清扫门「实现 + 单测全绿，但没有调用方」

**现象**

- `_lib/review_debt_checker.py:1-13` 的 docstring 自述调用方是
  `skills/guide-ship/scripts/ship_review.sh`（Phase 2.5 单次聚合 commit 之前）——
  `guide-ship` 在 v4 已改名 `rdd-builder`，且**全仓找不到该脚本**：
  `find . -name "ship_review*.sh"` → 空。
- 现役的 P2.5 脚本 `skills/rdd-builder/scripts/phase2_5_review.sh` 内**无任何 `review_debt` 引用**（grep 零命中）。
- 旧的注册点 `_lib/gate.py:340-341` 自己标了 `@deprecated: Replaced by _lib/review_debt_checker.py`，
  且该 check **未注册进 `_DEFAULT_CHECKS` 的任何转换**（`gate.py:378-408` 三个 key 里没有它）。
- 全仓搜 `check_review_debt_recorded` 的引用者：`_lib/gate.py`（deprecated 注释）、
  doctor 的 `review_debt_check.py:7`（明写「Does NOT wrap」，只复用 `_TODO_PATTERN` 常量）、
  以及两个测试文件。⇒ **生产路径零调用**。

**测试为什么没发现（这是关键教训）**

`tests/integration/test_ship_review_phase25_helper.bats:1` 的 `@test` 标题是
「**ship_review.sh Phase 2.5 invokes review_debt_checker before commit**」，
但 `:11` 的注释立刻改口「Run helper directly (avoid full ship_review orchestration)」——
它直接 `python3 -c` 调函数，**没有断言任何调用关系**。
⇒ CI 绿≠门生效。这个绿灯反而把「调用方存在」的假设固化在测试标题里。

**后果**：ADR-0014 要求的「发现未记 ticket 的 TODO ⇒ 必须落
`.rddf/improvements/cleanup-<change>-debt.md` 或显式 skip」**没有强制入口**。
唯一活着的可见性是 `rdd-doctor --category review-debt`（advisory WARNING，且豁免 `tests/**` 与词汇文件，
见 `skills/rdd-doctor/scripts/checks/review_debt_check.py:14-25`）。

**最小修复方向**（纯执行面，不涉决策）：把 `check_review_debt_recorded` 接进
`phase2_5_review.sh`（在聚合 commit 之前），并把上面那条 bats 改成**真调用 P2.5 入口**、
或改名并补一条「P2.5 必须引用该 checker」的结构断言；顺带删除 `_lib/gate.py::_check_review_debt_recorded`。

---

### G-3　测试覆盖率：无采集、无基线、无阈值

**现象**

- 未发现任何 coverage 配置：`ls .coveragerc setup.cfg` → 不存在；`requirements.txt` 无 coverage 依赖；
  `test.sh` 与 `.github/workflows/test.yml` 无 `--cov` / `pytest-cov` 命中。
- 验收阶段本身不跑测试——`SKILL.md` Step 2 只要求「用工具收集证据」，跑不跑由 agent 自觉
  （`skills/rdd-verifier/SKILL.md:186-203`）。
- 跑测试的机械门在别处，且只判 pass/fail：`_lib/gate.py:406` 的 `ship_done.tests_pass`
  （命令 `pytest tests/ -v`，error 级）——但它同属 G-4 的「未接线」集合。
- 归档前的全量回归 `./test.sh --full --regression` 是**行为约束**：`AGENTS.md` 自己写明
  「当前 `rdd-builder` 的 `archive_gate_check()` 只检查 `tasks.md` 完成度，**未自动化强制回归门**」。

**可复用的既有做法**：CI 已用 **shrink-only 基线**管两类债务
（`.github/workflows/test.yml:220` `KNOWN_UNEVALUATED.txt`、`:242` `KNOWN_FAILURES.txt`），
以及 ADR shape 的 `--diff-baseline`（`:125-131`）。覆盖率门不必追求绝对阈值，
按同一形态做「**基线只准缩、不准涨**」最省事、也与仓库习惯一致。

**最小修复方向**：采 `pytest --cov` + 落一份 per-module 基线（进 `tests/` 账本目录），
新 change 拉低覆盖率 ⇒ WARNING→CRITICAL 分两步收紧。属**执行面 + 少量配置**，不需要新 ADR，
但要评估 CI 时长（现全量 `--full --regression` 实测约 15min，见 `AGENTS.md` 快速命令段）。

---

### G-4　架构债务/对齐门：检查器实现完整，但**注册了却无人触发**；两个 CI step 名不副实

**现象**

- `_lib/gate.py:378-408` 定义了 `arch_done`(4 项) / `plan_done`(10 项) / `ship_done`(3 项) 三套 `_DEFAULT_CHECKS`，
  含 ADR-0019 的三项对齐检查：`change_adr_refs_valid`（`:392`）、`change_no_contradiction`（`:393`）、
  `change_task_traceability`（`:394`，**<80% task 追溯到 ADR**）。
- 但 `GateMechanism.verify_transition` 在**生产路径上没有调用方**：
  `grep -rn "GateMechanism\|verify_transition" --include=*.py --include=*.sh --include=*.md _lib skills docs`
  只命中 `_lib/gate.py` 自身（定义 + `:528` 内部调用）、`_lib/plugins/README.md:48,66`、
  `docs/architecture/gates-and-quality.md:28` —— **全是文档示例，无脚本/skill 调用点**。
  `ChangeAlignmentReport.verify()` 这个聚合入口同样只被 `tests/unit/test_change_alignment.py` 直接调。
- `arch_done` 的**实际执行门**是另一套：`skills/rdd-arch/scripts/arch_done_gate.sh:26-70` 只做
  「单门控 ADR ≥ 1」（`:40` 注释 `per ADR-0048: 单门控`），由 `skills/rdd-arch/SKILL.md:509` 调用；
  `:62-66` 明写 roadmap 检查已移出、gap-analysis 已删。
  ⇒ 全仓找不到 `plan_done_gate.sh`（`find` 只命中一个同名 bats），plan_done 那 10 项**无流程入口**。
- 两个 CI step 的名字与内容不符（易被当成「已在把关」）：

| CI step | 实际执行的命令 | 是否拿本仓真数据判定 |
|---|---|---|
| `Arch quality gate (strict mode)`（`test.yml:99-103`） | `pytest tests/unit/test_arch_quality_gate.py` | **否**，只测检查器代码 |
| `Change alignment gate (strict mode)`（`test.yml:132-137`） | `pytest tests/unit/test_change_alignment.py` | **否**，只测检查器代码 |
| `ADR shape gate (incremental, frozen baseline)`（`test.yml:125-131`） | `adr_shape_check.sh --all --diff-baseline` | **是**（这才是真跑的形态门） |

**已被真正接线的架构面（对照，别一并当成缺口）**

- `skills/rdd-arch/SKILL.md:591-593`：`run_arch_quality_report || exit 3` →
  `skills/rdd-arch/scripts/arch_quality_report.sh:48-49` 调 `ArchQualityReport.verify()` —— arch 阶段有活路径。
- ADR shape 增量门：CI 真跑（见上表第三行）。
- 归档时的 ADR 相关判定只剩 `check_worktree_commits`（ADR-0061），`_lib/archive.sh` 里
  `grep -in "adr"` 命中的全是注释引用（`:339/:348/:363/:663/:767/:833/:892/:1029`）
  ⇒ **归档阶段没有任何架构面对齐回看**。

**债务可见性靠旁路，且多数 advisory**：`rdd-doctor` 的 `--category` 枚举共 30 类
（`skills/rdd-doctor/SKILL.md:26`），与债务直接相关的四类及其强度：

| category | 判据 | 原文级别 |
|---|---|---|
| `arch-audit` | ADR inventory / superseded / status 漂移 + `.arch-handoff.json` sanity | `SKILL.md:75`「**advisory only，不阻断任何 gate**」 |
| `v4-residue` | 契约面残留 v3 skill 名（R1–R4） | `:93`「属 advisory gate ⇒ R4 的 WARNING **不会**拖红 CI」，且 `scan_specs` 默认 `false` |
| `review-debt` | 源码 unticketed TODO/FIXME/HACK | WARNING |
| `deferral-registration` | defer 类措辞（触发词清单以 `_lib/deferral_registration.py` 为准，本表不复述以免被自己的检查命中）无登记目标 ⇒ WARNING；`SCAN_DIRS`（`:44-47`）只扫 `.rddf/improvements` + `.rddf/reviews`，且两者均为**递归**扫描 | WARNING |
| `bypass-audit` | `.rddf/state/.bypass-audit.jsonl` 月度统计 | **有阈值**：ARCHIVE_ON_MAIN >3/月 WARNING、>6/月 CRITICAL |

⚠ `deferral-registration` 的扫描范围说明值得注意：**代码注释里的 deferral 归 `review-debt` 管**，
而后者正处在 G-2 的失联状态 ⇒ 「半截决策留在代码里」目前既不被文档门管、也不被代码门强制。

**最小修复方向**：给 `_DEFAULT_CHECKS` 找真实调用点（三条候选，代价递增，需 planner/architect 选）：
(a) 让 `skills/rdd-builder/scripts/phase1_*.sh` / `phase3_archive.sh` 在转换前调 `rddf validate` 的扩展子命令；
(b) 把 CI 的两个 step 从「跑 pytest」改成「拿本仓真数据跑聚合器」，与 `ADR shape gate` 对齐；
(c) 若确认 `_DEFAULT_CHECKS` 已被 ADR-0048 的单门控思路取代 ⇒ **删掉**，并把 ADR-0007/0019 标注 superseded。
    （本仓有先例：gap-analysis 工件已 per ADR-0057 删除，见 `arch_done_gate.sh:64-65`。）

---

## 三、验收阶段确实做对的部分（勿一并否定）

| 机制 | 证据 | 强度 |
|---|---|---|
| verdict 完整性：长度/缺失/未知/重复 `ac_id` 全部判问题 | `_lib/verifier/protocol.py:319-331` | 归档门 fail-closed（`_lib/archive.sh:993`） |
| 每条 AC 必须 ≥1 条工具证据（防「凭 AC 文本推断存在」） | `protocol.py:65`（`evidence` `minItems: 1`）；`SKILL.md:199-203` 反模式清单 | schema 级 |
| verdict 锚点 = `openspec/<change>` 分支 tip（根无关） | `SKILL.md:282-289`；`_lib/verifier/archive_gate.py:19-26` | 防 stale 误判 |
| 无 cache ⇒ 拒绝归档；failed AC 在 `STRICT_AC_GATE=yes` 下拒绝 | `_lib/archive.sh:1053`、`:1006-1020` | 默认只 WARNING（需开 strict） |
| 旁路必须带理由 + 写审计 | `_lib/archive.sh:539-547`（旧行号）/ `AGENTS.md` Bypass 审计段 | 有月度阈值告警 |
| 失败分类不二次调 LLM + 保守默认 | `_lib/verifier/classify.py:14`；`SKILL.md:256-260` | 3 轮上限后 `halted`（exit 4） |

---

## 四、重复立项核查（已确认不重叠）

逐条查过 `.rddf/improvements/`，以下同名相邻项**均已归档/已实施**，本次不重复：

- `fix-review-debt-recorded-gate.md`（P2，2026-08-24 归档）—— 当时修的是 `_lib/gate.py` 版门「跑在 commit 之后 ⇒ diff 恒空」，
  **没解决**今天发现的「改名后调用方消失」。G-2 是它的**回归**，不是重复。
- `fix-p3-verifier-gate.md`（P1，2026-11-16 归档）—— 修 P3 调既有的 `archive_gate_check` + bypass 缺口，**未触及 AC 来源**。
- `fix-proposal-ac-section-mapping.md`（P1，2026-08-27 归档）—— 见 G-1「既有覆盖情况」。
- `fix-verifier-gate-cache-root.md`（P1，2026-11-17 implemented）—— 只管根与锚点，不管判据来源。
- `add-cli-coverage-rdd-doctor-roadmap-rdd-hub.md`（P1，2026-08-20 归档）—— 这里的 "coverage" 指
  **CLI 子命令覆盖**（补 3 个薄 wrapper），与测试覆盖率无关。

---

## 五、建议立项（下一步交 planner）

| 改进项 slug | 优先级 | 类型 | 是否需新 ADR | 依赖 |
|---|---|---|---|---|
| `fix-verifier-ac-source-adr-gap`（G-1） | P1 | bugfix + 决策 | **需**（与 ADR-0060「存量不追溯」/ ADR-0034 AC 语义相关 ⇒ 属 design_drift 面） | 建议先由 architect 定「ADR 判据是否进入 AC 集」这条决策 |
| `wire-review-debt-gate-phase25`（G-2） | P1 | bugfix | 不需要（回归修复，ADR-0014 决策不变） | 无 |
| `add-test-coverage-baseline-gate`（G-3） | P2 | feature | 不需要（沿用 shrink-only 基线既有做法） | CI 时长评估 |
| `wire-gate-mechanism-transitions`（G-4） | P1 | bugfix + 清理 | **需**（若走 (c) 删除路径，要 supersede ADR-0007/0019） | 需先定「(a)/(b)/(c) 三选一」 |

**建议顺序**：G-2 → G-3 → G-4 → G-1。
理由：G-2/G-3 是纯执行面、当天可验；G-4 要先做架构决策；G-1 依赖 G-4 的决策结论 + 58 个 ADR 的补章工作量，
把它放最后可避免「先接管道再发现没水」。

---

## 六、复核命令（全部只读）

```bash
# G-1：AC 来源 + 0-AC 三处口径
grep -n "AC_SECTION_HEADERS\|def parse_acs" _lib/verifier/protocol.py
grep -n "adr" _lib/verifier/*.py                      # 全是注释，无文件读取
sed -n 317,322p skills/rdd-verifier/SKILL.md           # exit 0 pass-through
sed -n 296,312p _lib/cli/rdd_verify_cmd.py             # exit 2 → pending
sed -n 390,405p _lib/cli/rdd_verify_cmd.py             # acs=[] → complete=True
sed -n 715,725p _lib/archive.sh                        # verification-missing legacy fallback

# G-1 量化：缺 Verification 章的 ADR 数量
bash skills/rdd-arch/scripts/adr_shape_check.sh --all --summary | tail -12

# G-2：遗留门失联
find . -name "ship_review*.sh"                         # 空
grep -n "review_debt" skills/rdd-builder/scripts/phase2_5_review.sh   # 空
sed -n 1,13p _lib/review_debt_checker.py               # docstring 里的幽灵调用方
sed -n 338,344p _lib/gate.py                           # @deprecated
sed -n 1,12p tests/integration/test_ship_review_phase25_helper.bats   # 标题 vs 注释

# G-3：无覆盖率采集
ls .coveragerc setup.cfg 2>&1; grep -rn "\-\-cov" test.sh .github/workflows/test.yml requirements.txt

# G-4：注册未接线
grep -rn "GateMechanism\|verify_transition" --include=*.py --include=*.sh --include=*.md _lib skills docs
find . -name "plan_done_gate.sh"                        # 空
sed -n 26,70p skills/rdd-arch/scripts/arch_done_gate.sh # 单门控 ADR≥1
sed -n 99,137p .github/workflows/test.yml               # 两个 step 只跑 pytest
```

---

## 七之补　勘误（2026-12-20，ADR-0068 决策过程中发现）

本文档 G-4 节的「**17 项全无执行点**」是**过度陈述**，更正如下（原判据「`verify_transition` 无生产调用点」
仍然成立，但「17 项」这个总体结论把两类不同状态混成了一类）：

| 项 | 本文原述 | 更正 | 证据 |
|---|---|---|---|
| `arch_done` 的 3 项（`arch_alignment` / `adr_no_placeholders` / `arch_handoff_actionable`） | 无执行点 | **有活路径**：`gate.py:381-383` 与 `_lib/arch_quality_gate.py:857-860` 引用的是**同一批函数对象**，后者经 `skills/rdd-arch/SKILL.md:591-593` → `scripts/arch_quality_report.sh` 被调用且可 `exit 3` | 两条 grep 已复核 |
| `adr_exists` | 无执行点 | **有活门**：`skills/rdd-arch/scripts/arch_done_gate.sh:49-56`（单门控 ADR ≥ 1） | 同上 |
| `propose_quality_checks` | 无执行点 | **有活路径**：`skills/propose/scripts/propose_quality_hook.py:20` | 同上 |
| `deps_analyzed` / `plan_review_dismissed` | 与其余项同列为「未接线」 | 更强：**输入面在本仓不存在**（后者读 state vector，而 `.rddf/state/state-vector.json` 不存在；`_lib/gate.py` 内 `return (True, None)` 早退有 **13 处**）⇒ 过去也从未产生可观测拦截 | `ls` + `grep -c` 实测 |
| ADR-0019 三项 | 无执行点 | **成立，且这才是唯一真缺口**（`ChangeAlignmentReport.verify` 仅被单测调用） | 不变 |

另有两处数量更正：

- 零 checkbox 的归档 proposal：本文未给数，ADR-0068 采用 **238 / 451**（含 AC 段头 336）；
  计数正则 `^[[:space:]]*[-*][[:space:]]*\[[ xX]\]`，逐文件循环。
- ADR 总数 **67**（不含模板），其中写 `AC 映射` 的仅 **9** 份、写 `关联 change` 的 **11** 份
  ⇒「验收阶段不读 ADR 判据」与「ADR 普遍没写映射」是**同一处的两个症状**，治理面
  `build.md:271,294-299` 已裁决该口径、产品侧解析命中为 0（`grep -rn "AC 映射" _lib skills docs/architecture` ⇒ 空）。

结论方向不变（G-4 仍是缺口），但缺口的性质从「17 项都没接线」更正为
「**注册层整体无人调用，其中少数几项另有活路径、2 项输入面不存在、真缺口只有 3 项**」。
据此定的口径见 `docs/adr/ADR-0068-gate-aggregator-single-source.md` D1 的逐项处置表。

## 八、遗留与免责

- 本文档由**主会话只读调查**产出，未跑 `rdd-verifier` skill（G-1~G-4 都是「门本身是否生效」的问题，
  跑门来审门是循环论证），因此**没有 AC 判定、没有 verdict**。
- 未纳入本次范围（本仓历史遗留，只记录不趁势清理）：`tests/unit/__pycache__/*.pyc` 被仓库保留、
  `docs/ONBOARDING.md:128,245` 记的 `gate.py` 行数（249）与现文件规模已不符——属文档漂移面，
  已由 `Markdown drift gate`（`test.yml:109-123`）覆盖，不在验收缺口内。
- 下一步（用户已指示）：切 `planner` 按第五节立项，立项前按治理面配对跑 metis（1 轮，四份合并）。
