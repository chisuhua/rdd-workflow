---
优先级: P1
priority: P1
来源: 2026-12-20 验收覆盖缺口审计 G-2（.rddf/reviews/verify-gap-audit-2026-12-20.md）
阶段: phase-2
分类: bugfix
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-21 归档） · 原记录：待审查"
生成时间: 2026-12-20
主题: 阶段步骤化执行
依赖: ADR-0014, ADR-0027, ADR-0068
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
last_feedback_id: feedback-20261220-003
last_feedback_at: '2026-12-20T14:10:08+00:00'
feedback_status: noted
---

# wire-review-debt-gate-phase25

**主题**: 阶段步骤化执行

## 审稿记录

metis 1 轮（2026-12-20，四份合并调用，本份 1 轮在预算内）。逐条处置（metis 的结论是**材料**，
下表每条都经本会话 grep/sed 复核后才采纳）：

- **采纳 P0-1（含糊定位）**：原写「在聚合 commit 决策之前」不实——`phase2_5_review.sh` 自身不做 commit，
  已改为「在 4 选项 HARD pause（`:93`）之前」。
- **采纳 P0-2（根歧义）**：核实 `phase2_5_review.sh:24` 的 `PROJECT_ROOT` 是 **state root**，
  `:64-67` 才取 `authoritative_root(...)`。已写死用后者并加 AC 断言。
- **采纳 P0-3（虚构既有物）**：本 checker **没有任何 skip 出口**（全文无 `os.environ`），
  「复用既有文案 / 沿用既有 skip 出口」是虚构 ⇒ 已改成明确交付物（新造变量名 + 调
  `_lib/bypass_audit.sh::audit_bypass_log`，签名见 `:48`，四参数形态参照 `test.sh:136`）。
- **采纳 P0-4（AC-2 当前不可满足）**：核实 `_lib/review_debt_checker.py:37` 的
  `_TODO_PATTERN` **无 ticket 豁免**，`TODO(RDDF-1)` 照样命中 ⇒ 原 AC-2 与 Out Scope 直接互斥。
  处置：不采纳「删掉 AC」，改选「把 ticket 豁免纳入 In Scope」——理由是本仓已有第二真源
  `skills/rdd-doctor/scripts/checks/review_debt_check.py:44-46` 的 `_TICKETED_PATTERN`，
  上提复用即可消除两套判定，属对齐而非新增语义。Out Scope 已相应改写。
- **采纳 P0-5（接了但恒绿）**：核实 checker 用 `project_root.glob(f"*{ext}")`（`:104`）**非递归**
  ⇒ 本仓 TODO 都在 `_lib/`、`skills/` 子目录，接入后**零命中**；且它**不做 diff**（docstring 与实现不符），
  他人/顶层文件的标记会被算成本 change 的债。已把「改成本 change 触及文件集合」写进 What Changes 并配 AC。
- **采纳 P1（缺 skip / 时间源 / 退出码 / 判别力 / grep 范围）**：全部补进 Acceptance。
  其中 `execute_finished_at` 经核实**全仓无生产来源**（只有 doctor docstring 提过该参数名）⇒ 列为本项交付物。
- **采纳 P1（与 G-4 撞 `_lib/gate.py`）**：已在 Impact 写明执行顺序约束。
- **未采纳**：metis 建议「AC-5 删掉『纳入增量回归基线』」——保留但改为可执行形态（`bats <file>` 绿），
  因 `report_regression.sh` 判的是基线差分而非「纳入」动作，原文确不可判 ⇒ 按建议实质修正。

## 架构依据

ADR-0014 规定：变更引入未记 ticket 的 `TODO/FIXME/HACK/WORKAROUND` 时，必须落
`.rddf/improvements/cleanup-<change>-debt.md` 或显式 skip。该决策由
`_lib/review_debt_checker.py::check_review_debt_recorded` 实现，**单元测试全绿**，但**没有生产调用方**：

- `_lib/review_debt_checker.py:1-13` 自述调用点是 `skills/guide-ship/scripts/ship_review.sh`（P2.5 聚合 commit 前）。
  `guide-ship` 在 v4 改名 `rdd-builder`（ADR-0043）⇒ `find . -name "ship_review*.sh"` → **空**。
- 现役 P2.5 脚本 `skills/rdd-builder/scripts/phase2_5_review.sh` 内 `grep review_debt` → **零命中**。
- 旧注册点 `_lib/gate.py:340-341` 自标 `@deprecated`，且未出现在 `_DEFAULT_CHECKS` 任何转换里（`:378-408`）。

**为什么 CI 两年没发现**：`tests/integration/test_ship_review_phase25_helper.bats:1` 的 `@test` 标题写着
「ship_review.sh Phase 2.5 **invokes** review_debt_checker」，而 `:11` 注释立刻改口
「Run helper directly (avoid full ship_review orchestration)」——它 `python3 -c` 直调函数，**不测调用关系**。
绿灯把「调用方存在」这个已失效假设固化住了。

`.rddf/improvements/fix-review-debt-recorded-gate.md`（P2，2026-08-24 归档）修的是「门跑在 commit 之后 ⇒ diff 恒空」，
本项是它的**回归**，非重复立项。

## 范围

- In Scope: P2.5 接回 checker（含根选择、时间源、skip 出口、退出码）；ticket 豁免对齐 doctor 真源；
  扫描对象收窄到「本 change 触及的文件」；bats 改测调用关系。**不触碰 `_lib/gate.py`**
  （其死函数 `_check_review_debt_recorded` 的删除随 `retire-gate-mechanism-registry`，见 Impact 决策回填）。
- Out Scope: 不改 ADR-0014 的判据语义（debt 文件命名规则、mtime 晚于 `execute_finished_at` 的 Scenario E 判定不动）；
  不动 `rdd-doctor --category review-debt` 的 advisory 定位与豁免清单（`tests/**`、词汇文件）。

## Why

一个「实现完整 + 单测全绿 + CI 绿」的门，可以在调用方蒸发后长期无人发现。
本项真正的交付不是「P2.5 多调一次函数」，而是**门有可 grep 的调用点 + 断言能守住调用点存在**。

## What Changes

1. `skills/rdd-builder/scripts/phase2_5_review.sh`：在 4 选项 HARD pause（`:93`）**之前**调用
   `check_review_debt_recorded(...)`；`project_root` 传 **`authoritative_root(PROJECT_ROOT, CHANGE_NAME)`**
   的返回（与 `:64-67` 读 tasks 同根），**不是** `:24` 的 state root——理由：新引入的 TODO 在 worktree，
   debt 文件在主仓 `.rddf/improvements/`；两者不同时满足是本项要显式处理的前提，
   故 checker 需拆成 `scan_root`（代码所在）与 `debt_root`（improvements 所在）两个入参。
2. 定义 `execute_finished_at` 的**生产来源**（现全仓无）：取 builder handoff 的 P2 完成时间戳；
   字段缺失时按「冷启动 = 本轮 now」处理并打印一条 INFO，且必须带 tz（naive datetime 与
   `datetime.fromtimestamp(..., tz=timezone.utc)` 比较会 TypeError）。
3. ticket 豁免对齐：把 `_TICKETED_PATTERN` 从 `skills/rdd-doctor/scripts/checks/review_debt_check.py:44-46`
   **上提到 `_lib/review_debt_checker.py`** 作单一真源，doctor 改为 import；checker 命中前先过该模式。
4. 扫描对象改为「本 change 触及的源文件」：`git diff --name-only <base>`（base 取简报/迭代记录声明的基线，
   缺失则回退全树递归 `rglob` 并在文案里标注「未做 diff，可能计入他人债务」）；
   顺带修掉非递归 `glob(f"*{ext}")`（`:104`）。
5. skip 出口：阻断文案给出 `SKIP_REVIEW_DEBT` 与 `SKIP_REVIEW_DEBT_REASON`（无理由 ⇒ fail closed），
   放行时调 `audit_bypass_log "SKIP_REVIEW_DEBT" "<reason>" "" "phase2.5-review"`（**不新造审计落点**）。
6. 阻断退出码新增并文档化：P2.5 现有 0/2（`:114-140`）。原稿取 **6**，实施期实测该位在
   `skills/rdd-builder/SKILL.md:510` 的既有表里已被 **deps gate** 占用（7 = archive gate），
   故改用 **8**（唯一未占用位），并在同表追加 `8 (review-debt gate, ADR-0014)`。
   原稿「该文件目前 grep `phase2_5` 零命中」也已过时——实施时已补 P2.5 小节。
7. `tests/integration/test_ship_review_phase25_helper.bats` 改为经 P2.5 入口触发
   （用 `AUTO_APPROVE=1` 或 `--auto-approve`（`:26-28,93-95`），并喂 stdin），
   另加一条结构断言：P2.5 脚本必须引用该 checker。
8. **不删除** `_lib/gate.py:340` 的 `_check_review_debt_recorded`——该删除已由 `ADR-0068` D1
   移交 `retire-gate-mechanism-registry`（载体 `.rddf/improvements/wire-gate-mechanism-transitions.md`）。
   本项只负责两件事：`_lib/review_debt_checker.py` 的模块 docstring 不再指名已失效的旧调用方（已做），
   以及**不得新增对该死函数的引用**（由 bats 的结构断言守）。
   `docs/architecture/improvement-check-mechanisms.md` 的提及随退役 change 一并清。

## Acceptance

- [ ] 临时 fixture：worktree 内含裸 `// TODO: x`、主仓无 debt 文件 ⇒ 经 P2.5 入口跑 ⇒ exit 8，stderr 含 `cleanup-<change>-debt.md`
- [ ] 同一 fixture 标成 `TODO(RDDF-1)` ⇒ P2.5 放行（ticket 语法判定与 doctor 的 `_TICKETED_PATTERN` 同源；单测断言两处结果一致）
- [ ] debt 文件 mtime 晚于 `execute_finished_at` ⇒ 放行（ADR-0014 Scenario E 不回归）；mtime 早于 ⇒ 仍阻断
- [ ] `SKIP_REVIEW_DEBT=yes` 无 REASON ⇒ 阻断；带 REASON ⇒ 放行且 `.rddf/state/.bypass-audit.jsonl` 新增一行 `SKIP_REVIEW_DEBT`
- [ ] 本仓实测：`check_review_debt_recorded(scan_root=<工作根>, ...)` 的 `found_count` 数字写进实施记录；
      若 >0，先统计并列出存量（防「接上即恒红」或「接上即恒绿」两种失效）
- [ ] 判别力：注释掉 P2.5 里的调用行 ⇒ 新 bats 必红（实测记录留档）
- [ ] `grep -rn "_check_review_debt_recorded" skills/rdd-builder _lib/review_debt_checker.py` → 空（本 change 不得新增对该函数的引用；函数本体随 `retire-gate-mechanism-registry` 删除）
- [ ] `bats tests/integration/test_ship_review_phase25_helper.bats` 绿；`./test.sh --gates` 绿（ruff + mypy strict）

## Capabilities

- 恢复 ADR-0014 的**强制入口**（此前仅 advisory 可见）。
- 消除 TODO ticket 语法的两套真源（checker 与 doctor 归一）。
- 新增可复用的守卫形态：**「门必须有可 grep 的调用点」结构断言**。

## Impact

- 触及：`skills/rdd-builder/scripts/phase2_5_review.sh`、`skills/rdd-builder/SKILL.md`（退出码段）、
  `_lib/review_debt_checker.py`、`skills/rdd-doctor/scripts/checks/review_debt_check.py`（改 import）、
  `_lib/gate.py`（删函数）、`docs/architecture/improvement-check-mechanisms.md`、上述 bats。
- 行为变化：P2.5 从「只出报告」变成「能阻断」⇒ 在飞 change 若带裸 TODO 会停下。缓解：exit 8 + 显式 skip 出口 + 审计。
- 已知限制（写清防 surprise）：根选择依赖 `authoritative_root`；无 base 记录时回退全树扫描会**可能计入他人债务**，
  回退路径必须在 stderr 标注；无 tty 时不得因阻断退化成 exit 2。
- 顺序约束：本项**不再触碰** `_lib/gate.py`（死函数删除移交 `retire-gate-mechanism-registry`）
  ⇒ 与该项的并行限制解除；但**仍不得并行**的是 `wire-gate-mechanism-transitions` 与
  `debt-record-path-corpus-collision`——两者都改 `_lib/gate.py` / `_lib/review_debt_checker.py`。
  执行次序：本 change 归档 → `retire-gate-mechanism-registry`（删注册层与死函数）→ 其余。
- **决策回填（2026-12-20）**：`ADR-0068` D1 已定「退役注册层」⇒ 本稿 What Changes 第 8 条（删
  `_check_review_debt_recorded`）与 `retire-gate-mechanism-registry` 的删除面重叠 ⇒ 执行次序为
  **先 retire、后本项**，届时该条动作随 retire change 一并完成、本稿只保留「不得复活该函数」的断言。
  `ADR-0014:113,128` 的注册载体已加修订注，执行点即本稿的 `phase2_5_review.sh` 直调（与 ADR-0014 决策 5 一致）。

## Feedback

### feedback-20261220-001

- **source**: rdd-builder
- **kind**: noted
- **created_at**: 2026-12-20T13:17:41+00:00
- **resolution**: open

#### Body

生成器段名候选序与 add-improve 的 7 段 HARD-GATE 冲突：generate_full_proposal.py:365 的 scope 候选为 ['范围','What Changes','Scope'] 且取靠前者并丢弃其余，而 pre_create_brainstorm_check.sh:102-104 强制两段同时存在 ⇒ 实测语料 385 份中 93 份同时有两段（动作清单静默丢失），26 份只有 What Changes 可正常映射。本次 wire-review-debt-gate-phase25 的 8 条动作改由 design.md+tasks.md 承载绕过。根治应在生成器侧：并列取两段（范围=边界、What Changes=动作），或候选歧义时 fail-loud 而非取首个。

### feedback-20261220-002

- **source**: rdd-builder
- **kind**: noted
- **created_at**: 2026-12-20T13:56:45+00:00
- **resolution**: open

#### Body

实施期两处发现（不阻断本 change，已按 ADR-0014 登记 debt 文件绕过噪声）：① 退出码冲突——改进项原写 P2.5 债务门用 exit 6，实测 skills/rdd-builder/SKILL.md 的退出码表中 6 已被 deps gate 占用（0/1/2/3/4/5/6/7 均有主）⇒ 本 change 改用 8，脚本+bats+SKILL.md 三处已同步，请回填改进项 What Changes 第 6 条。② 豁免策略未共享——债务门与 doctor 的 review-debt 类别面对同一类噪声（检测器自身正则字面量、夹具里的裸 TODO），doctor 有三项豁免（tests/**、_VOCABULARY_FILES、<TODO> 占位符）而门没有 ⇒ 任何触碰检测器或其测试的 change 会被自己的词表卡住：本 change 实测 found=38，其中夹具 19 + doctor 词表 9 + checker 自身 8 + 文案 2，零真实待办。根治=把豁免策略共享到 _lib 单一真源，属判据变更，需 planner/architect 定。

### feedback-20261220-003

- **source**: rdd-builder
- **kind**: noted
- **created_at**: 2026-12-20T14:10:08+00:00
- **resolution**: open

#### Body

命名约定冲突（本 change 落地时实测）：ADR-0014 规定的债务登记路径 .rddf/improvements/cleanup-<change>-debt.md 与 improvement 语料同目录，而 tests/fixtures/refresh_proposals_corpus_snapshot.py 的 tracked_improvements() 取 .rddf/improvements/*.md 全集 ⇒ debt 记录被当作 improvement 计入（本次语料从 385 变 386），后果是「每登记一次债务就得刷一次 golden 快照」，且 commit-gate 会因快照缺项直接拒提交（实测两次）。planner 侧的扫描（planner_feedback._scan_improvements 等）同样按目录 glob，debt 记录可能被误判为待审提案。根治二选一：把债务登记挪到 .rddf/state/debt/ 或 .rddf/improvements/debt/ 子目录，或给 corpus/planner 扫描加 cleanup-*-debt.md 排除。涉及 checker 路径契约（_lib/review_debt_checker.py:125）与 doctor review-debt 的同类 glob，属判据变更 ⇒ 请 architect 定，不在本 change 顺手改。
