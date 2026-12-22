---
优先级: P1
priority: P1
来源: "2026-12-20/21 change wire-review-debt-gate-phase25 实施期实测（noted feedback）"
阶段: phase-2
分类: quality-gate
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-22 归档） · 原记录：待审查"
生成时间: 2026-12-21
主题: 阶段步骤化执行
依赖: ADR-0014, ADR-0027
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# share-review-debt-exemption-policy

**主题**: 阶段步骤化执行

## 审稿记录

### 决策回填轮（2026-12-21，不占 metis 预算）

architect 经 oracle + critic 双审在 `ADR-0014` 决策 6 里裁了两条，本稿据此改三处：

1. **动作 5 原写法自相矛盾**（oracle 与 critic 都点到，我复核确认）：它把「豁免条目不得指向生产源码」
   同时施加于 `.rddf/review-debt-exemptions.txt` **与** `_VOCABULARY_FILES`，而后者现存 6 个键
   **6/6 全是生产路径**（实测 `review_debt_check.py:56-63`）⇒ 该结构测试上线即红。
   已改为**分级授权**：禁令只落仓级逃生舱；代码级词表改受「非空 reason + stale 清扫 + 变更走评审」约束。
2. **动作 4 的「需 architect 批准」已失效**：决策 6 边界 2 明确**保留输入面差异并文档化**，
   理由（统一会把 ADR-0027 语言集拖进 advisory 全仓扫或砍窄门覆盖面）已写进该条。
3. **补两条 AC**：stale 清扫的可判反证、以及「同一动作写进词表合法、写进豁免清单即红」的分级不串味断言。

`phase2_5_review.sh` 是否该进词表，本会话按 critic 的判据自验过：其 2 处命中确为门自身的阻断文案与
解释注释，与既有条目 `"…review_debt_check.py": "this check itself"` 同类同因 ⇒ 判为正当归类。
**未再跑 metis**（该 improvement 预算总计 1 轮已用尽；本轮判据引自已双审的 ADR 文本）。
⚠ 改动量超原文件 1/3 ⇒ 若要补审需你明确批准。

### metis 第 1 轮（2026-12-21，两份合并，本份 1 轮在预算内）

- **采纳 P0（AC-1 的「0」是愿望不是断言）**：实测 wire diff 重放应为 **2**，不是 0——
  `skills/rdd-doctor/scripts/checks/review_debt_check.py` 的 `_VOCABULARY_FILES` 只有 6 项，
  **不含** `skills/rdd-builder/scripts/phase2_5_review.sh`，而该脚本的阻断文案含 2 处「TODO」字样。
  已改为两段式判据（先 2、把该脚本作为带 reason 的词表条目纳入后为 0）。
- **采纳 P0（符号清单不完整 ⇒「单一真源」到底搬什么不定）**：doctor 侧参与判定的不止豁免三件套，
  还有 `_SKIP_PATH_PREFIXES`、`_is_excluded()`、`_is_ticketed()`、`_PLACEHOLDER_PATTERN`，
  以及配置项 `_read_vendor_dirs()`（读 `.rddf/project.yaml::doctor.review_debt.vendor_dirs`）。
  本稿改为「上提**判定**，保留**配置**」：`vendor_dirs` 属 doctor 的仓级配置，不上提，
  改为写进「允许差异表」。
- **采纳 P0（AC-4 不限定域则必红）**：doctor 只扫 `.py/.sh/.bats`，门扫 18 种扩展；两侧 skip 目录集合
  也不同。已加限定域 + 反向断言（`.go` 里的裸标记 doctor 不报、门报 ⇒ 差异须文档化而非被判为不一致）。
- **采纳 P0（AC-6 的 grep 会恒红）**：import 之后 doctor 仍**调用** `_load_exemptions(...)` ⇒
  `grep -rn "_load_exemptions" skills/rdd-doctor` 必命中。已改为结构断言（`inspect.getsource` 不含 `def`）。
- **采纳 P1（行号漂移）**：wire change 未归档（`.rddf/state/builder/wire-review-debt-gate-phase25.json`
  仍 `phase-2.5` / `archive_status: pending`），master 上的 `_lib/review_debt_checker.py`
  **还没有** `_TICKETED_PATTERN` 与 `scan_root/debt_root/diff_base` ⇒ 本稿一律改用**符号名**引用，
  并在 Impact 写明「须在该 change 归档后实施」。
- **采纳 P1（MUST NOT 需要机制防线）**：新增「豁免条目不得指向生产源码目录」的可判结构测试，
  防止为实现「found_count=0」而把源码文件写进豁免清单。
- **采纳 P1（AC-1 缺 verdict 契约）**：`ReviewDebtVerdict` 只有 `persisted/reason/found_count/new_todos`，
  「stderr 说明豁免了几条、来自哪个清单」必须先定字段 ⇒ 本稿钉死 `exempted_count` + `exemption_sources`。
- **补测（metis 未做的部分由本会话补做）**：按同一排除口径全仓扫描，真实命中 **0**
  （我第一版量法把 `.opencode/node_modules` 漏算成 55，因只查了首层目录 ⇒ 已修正为逐层判定）。
  该数字进 AC 作「政策未掩盖真实债务」的反证。

## 架构依据

`ADR-0014` 要求 P2.5 阻断「未登记的遗留标记」，`ADR-0027` 定义 18 种语言扫描范围。
但**豁免与降噪策略只存在于 doctor 一侧**（`add-review-debt-vocabulary-config` 已归档，2026-12-15）：

| doctor 侧真源符号（`skills/rdd-doctor/scripts/checks/review_debt_check.py`） | 作用 |
|---|---|
| `_VOCABULARY_FILES` | 6 项「按设计含词表」的文件，每条带 reason（有结构测试要求 reason 非空） |
| `_PLACEHOLDER_PATTERN` | `<TODO>` 尖括号是模板占位符，不是待办 |
| `_TICKETED_PATTERN` | `TODO(RDDF-1)` 是已登记工作（本符号已在 wire change 上提到 `_lib`） |
| `_SKIP_PATH_PREFIXES` / `_is_excluded()` | `tests/**` 等目录级排除 |
| `_load_exemptions()` / `_is_valid_exemption()` | 读 `.rddf/review-debt-exemptions.txt`；拒绝对路径、`\`、`..`（fail-closed） |
| `_read_vendor_dirs()` | 仓级配置 `.rddf/project.yaml::doctor.review_debt.vendor_dirs` |

P2.5 门（`_lib/review_debt_checker.py`）只做了 `_SKIP_TOP_DIRS` 与 ticket 两项，其余一概没有。

**现场证据（实测）**：wire change 自己的 diff 被判 `found=38`——测试夹具 19 + doctor 词表文件 9 +
checker 自身 8 + `phase2_5_review.sh` 文案 2，**真实待办 0**。doctor 的 docstring 早已写下教训
「A diagnostic that is 100% noise gets ignored」；门把一个**阻断级**判定建在未去噪的词表上，
后果更重：人会习惯性 `SKIP_REVIEW_DEBT`，审计与判定双双失效。

## 范围

- In Scope: 把「什么算遗留债务」的**判定**上提到 `_lib` 单一真源；doctor 改 import；P2.5 门套用同一判定；
  钉死豁免计数的输出契约；建立「豁免不得扩张」的机制性防线。
- Out Scope: 不改 `ADR-0014` 的「记录或显式 skip」二元出路；不改 debt 文件命名与 mtime 判定；
  不改 18 种语言范围（`ADR-0027`）；**不**上提 `vendor_dirs` 配置（属 doctor 的仓级配置，进差异表）；
  不动 doctor `review-debt` 的 advisory 定位。

## Why

同一个问题现在有两套答案：advisory 那套知道词表与夹具不该算，阻断那套不知道。
于是「触碰检测器自身或其测试」的 change 会被自己的词表卡住——即 wire change 的现场。
门的可信度取决于噪声比，不取决于 `found_count` 变小。

## What Changes

1. **上提判定到 `_lib/review_debt_checker.py`**：`_VOCABULARY_FILES`（保留「每条必须带非空 reason」约束）、
   `_PLACEHOLDER_PATTERN`、`_SKIP_PATH_PREFIXES`、`_is_excluded()`、`_load_exemptions()`、
   `_is_valid_exemption()`，并新增一个统一入口（如 `classify_marker(line, rel_path, exemptions) -> "debt" | "exempt:<来源>"`）。
   doctor 改为 import 这些符号、删除本地定义（沿用 wire change 对 `_TICKETED_PATTERN` 做过的同类上提）。
2. **补词表条目**：`skills/rdd-builder/scripts/phase2_5_review.sh` 以「阻断文案含 TODO 字样」为 reason
   进 `_VOCABULARY_FILES`——这是文案词表，不是生产待办。**这是把 2 降到 0 的唯一正当路径**。
3. **输出契约**：`ReviewDebtVerdict` 新增 `exempted_count: int` 与 `exemption_sources: tuple[str, ...]`
   （来源取值 ∈ `vocabulary` / `path-prefix` / `placeholder` / `ticket` / `repo-exemptions-file`），
   门在阻断文案里打印「豁免 N 条，来源分布」⇒ 「说明豁免了几条」才可判。
4. **允许差异表**：把两侧**故意不同**的东西写进 `docs/architecture/improvement-check-mechanisms.md`
   （扫描语言集合、skip 目录集合、`vendor_dirs`、stale-exemption 报告、扫描根），
   并配一条结构测试断言该表存在且列出上述五维。
   差异**保留不统一**——已由 `ADR-0014` 决策 6 边界 2 裁决：语言集合（18 种 per `ADR-0027` vs
   doctor 的 `.py/.sh/.bats`）与扫描根（diff 限定 vs 全仓 + `vendor_dirs`）属**输入面契约差异**，
   统一只会把 ADR-0027 的语言集拖进 advisory 全仓扫、或砍窄门的覆盖面；真正的漂移是
   「判定谓词两份实现」，恰由动作 1 上治疗。
5. **机制性防线（把 MUST NOT 变可判，且不自相矛盾）**：防线按**两类不同权限**分级——原稿把路径禁令
   同时施加于词表是错的（`_VOCABULARY_FILES` 现存 6 个键 **6/6 全是生产路径**，那样写测试上线即红）：
   - **仓级豁免清单** `.rddf/review-debt-exemptions.txt`（用户逃生舱）：断言条目**不得**指向检查机械
     自身（`_lib/`、`skills/rdd-builder/`、`skills/rdd-doctor/`），并沿用 `_is_valid_exemption` 的
     fail-closed（绝对路径 / `\` / `..` 判无效）；
   - **代码级词表** `_VOCABULARY_FILES`（按定义指向生产源码）：**不设**路径禁令，改三条不变量——
     (i) 每条携带非空 reason（既有结构测试保留，断言对象改为 `_lib`）；(ii) **stale 清扫**：
     条目所指文件若已不含词表字样 ⇒ 报「可清理」，复用 `review_debt_check.py:191-202` 的
     stale-exemption 同型机制；(iii) 词表变更即代码 diff，走评审可见，不得静默生效。
   「为让 `found_count` 归零而走捷径」的判据因此落在逃生舱上，而不是落在它要保护的分类词表上。
6. 本仓创建 `.rddf/review-debt-exemptions.txt`（仅注释头 + 说明），路径已在 layout manifest 注册
   （`_lib/core/rddf_layout.py` 的 `review-debt-exemptions.txt` 条目、`docs/architecture/rddf-layout.md`）
   ⇒ **无需新增布局条目**。豁免文件的**读根钉为 `debt_root`**（与债务记录同根，避免双根不同步）。

## Acceptance

以下 `found_count` 数字均为本会话实测基线，不得由实现者另行「预计」。

- [ ] **重放判据**：对 wire change 的 diff 调 `check_review_debt_recorded(..., scan_root=worktree, debt_root=主仓, diff_base="HEAD")`
      ⇒ 动作 2 之前 `found_count == 2`（余 36 条被豁免）、动作 2 之后 `== 0`；若结果 >0，
      必须逐条列出文件与行号，**不得**通过新增豁免条目使其归零
- [ ] **噪声归因**：同一调用的 `exempted_count == 38`（动作 2 后）且 `exemption_sources` 至少覆盖
      `path-prefix`、`vocabulary`、`placeholder` 三类，门 stderr 打印该分布
- [ ] **政策未掩盖真债务**：按同一排除口径全仓扫描（18 种扩展、排除 `tests/**`、`docs/`、`openspec/`、
      `.rddf/`、依赖目录、6+1 项词表、`<TODO>` 占位符）⇒ 真实命中维持本会话实测的 **0**
- [ ] **反例仍被抓**：在 `_lib/` 下非词表文件写 `# TODO: real leftover` ⇒ 门 `exit 8`；把该文件写进
      `.rddf/review-debt-exemptions.txt` ⇒ 放行，且动作 5 的结构测试**同时**变红（防走捷径）
- [ ] **一致性（限定域）**：给定 fixture 仅含 `.py/.sh/.bats`、位于非排除目录、未配置 `vendor_dirs`
      ⇒ doctor 与门给出同一「是否算债务」判定；**反向**：`.go` 文件里的裸标记 doctor 不报、门报，
      该差异须出现在差异表里（不得被当作 bug 修）
- [ ] **fail-closed 不回归**：豁免条目为绝对路径 / 含 `\` / 含 `..` ⇒ 判无效并忽略（沿用 doctor 现语义）；
      豁免文件不存在或不可读 ⇒ 退回「无豁免」而非「全部豁免」
- [ ] **空豁免文件等价**：仓内无 `.rddf/review-debt-exemptions.txt` 时，门对 `tests/**`、词表、
      `<TODO>` 的判定与有文件时一致，且不产生 stale-exemption 类告警
- [ ] **单一真源（结构断言，不用 grep 调用点）**：`inspect.getsource(doctor 模块)` 不含
      `def _load_exemptions` / `def _is_valid_exemption` / `^_VOCABULARY_FILES =`；
      `_lib/review_debt_checker` 为这些符号的定义处
- [ ] **reason 约束迁移**：原「每条词表必须带非空 reason」的结构测试断言对象改为 `_lib` 且仍有效（不得删测试）
- [ ] **stale 清扫生效**：把某词表条目指向一个**已不含**任何 TODO 字样的文件 ⇒ 门/doctor 报「条目可清理」
      （复用 `review_debt_check.py:191-202` 同型机制）；这正是「条目是否为变绿而塞」的可判反证
- [ ] **分级不串味**：把生产源码路径写进 `_VOCABULARY_FILES` ⇒ 合法（须带 reason）；写进
      `.rddf/review-debt-exemptions.txt` ⇒ 结构测试红。两个方向各一条断言，防止把禁令错施加到词表上
- [ ] `bats tests/integration/test_ship_review_phase25_helper.bats` 8/8 不回归；`./test.sh --gates` 绿；
      `./test.sh --quick` 绿（含 `test_generate_full_proposal_corpus`，防语料再次漂移）

## Capabilities

- **MUST**：门与 doctor 共用同一份「什么算遗留债务」判定（词表、路径前缀、占位符、ticket、仓级清单）。
- **MUST**：豁免必须可归因（计数 + 来源），否则等同隐藏。
- **MUST NOT**：不得为让 `found_count` 归零而把生产源码路径写入仓级豁免清单（有结构测试）。
- **MUST NOT**：不得统一两侧的语言集合/跳过目录/vendor_dirs——差异是设计，须文档化而非抹平。

## Impact

- 触及：`_lib/review_debt_checker.py`、`skills/rdd-doctor/scripts/checks/review_debt_check.py`、
  `tests/unit/test_review_debt_checker.py`、`tests/unit/test_doctor_review_debt_check.py`（改断言对象）、
  新文件 `.rddf/review-debt-exemptions.txt`、`docs/architecture/improvement-check-mechanisms.md`。
- **前置顺序**：本项须待 `wire-review-debt-gate-phase25` **归档后**实施——该 change 未归档前，
  master 上的 checker 还没有 `_TICKETED_PATTERN` 与三个 kwargs，本项引用的符号不存在。
  又因两者同改 `_lib/review_debt_checker.py` ⇒ 与 `debt-record-path-corpus-collision` **不得并行分派**。
- 风险：豁免范围一旦膨胀，门退化为「只抓别人」⇒ AC-4 的反例与 AC-8 的结构断言是本项的核心判别力，
  缺任一即视为未实现。
- 核验限制：P2.5 门**不在 CI 路径**（`phase2_5_review.sh` 不被 test.yml 调用）⇒ 「gates 绿」不能证明门行为正确，
  真判据只有上述单测 + bats。
