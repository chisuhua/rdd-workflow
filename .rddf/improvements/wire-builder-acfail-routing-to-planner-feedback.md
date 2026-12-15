---
优先级: P2
来源: 2026-12-14 追踪 planner→arch 反馈通道时实测 —— ADR-0043 §5 记载的 builder→arch ac-fail 路由三处断链；
  oracle 第 1 轮 REJECT 后查明真正障碍是「词表不含 ac-fail」+「recompute 会删掉外部追加的 open 条目」
阶段: phase-3
分类: governance
类型: feature
主题: 流程定制层
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-15 · planner 批次审查通过 + oracle/metis 各 1 轮 · D1 已裁决（planner VALID_KINDS 增 ac-fail）；实装 --accept-builder-source + 修 router 写入形态 + 接线 rddf feedback add · rdd-builder P0 approve → openspec change 立项，P1.5 mode=worktree）"
依赖: 需在 `add-planner-feedback-schema-and-doctor`（含保留规则 D2）与 `add-planner-feedback-lifecycle-drive`
  之后
roadmap_ref:
  project_id: 流程定制层
  phase: phase-3
---

**优先级**: P2 | **来源**: 2026-12-14 通道追踪实测 | **阶段**: phase-3 | **分类**: governance | **类型**: feature

**主题**: 「builder 的 ac-fail 上报给 architect」是三处断链 + 两个未定的前置契约，接线前必须先裁决

## 前置裁决（D1 · 已裁决）

**裁决（2026-12-14，用户）**：采用候选 **① 扩展 planner 侧 `VALID_KINDS`，直接加 `ac-fail`**。

理由（裁决依据）：
- ADR-0043 §5 字面写的就是 `--kind ac-fail`，加同一字面值 = **实现既有决策**，不是新决策；
- `_lib/feedback_appender.py:35` 的 `VALID_KINDS` 已用 `ac-fail` ⇒ 两个命名空间在这一点上统一，少一层映射；
- 候选 ②（`builder_ac_fail` + CLI 别名）多一层映射且引入双名；候选 ③（映射到 `unmapped_proposal`）**否决** —— 语义不同（「实施期发现已签批 ADR 不成立」≠「提案没绑主题」）。

**裁决落点**（本提案实施时）：
1. `_lib/planner_feedback.py:45` 的 `VALID_KINDS` 增 `"ac-fail"`（**只增不删**，现有 4 种不动）；
2. `_lib/cli/planner_cmd.py:69-70` 的 `--kind choices` 改为**从 `VALID_KINDS` 派生**（不手抄）；
3. `_lib/schemas/planner_feedback_schema.json` 的 `kind.enum` 从 `VALID_KINDS` 生成 ⇒ 自动含新值（`add-planner-feedback-schema-and-doctor` 的 AC-2 已锁该等式）；
4. ADR-0043 是否需要回写增补段由 architect 判断（本提案不改 ADR 文本）。

## oracle 审查（第 1 轮 · REJECT · 已逐条复核）

| # | oracle finding（planner 已回源码复核） | 处置 |
|---|---|---|
| O3-1 | **失效形态判轻了**：不是「列表与计数不一致」，是**崩溃或静默丢数据**。① `_lib/planner_feedback.py:494` 用 `{e["fingerprint"]: e for e in prior["feedbacks"]}` 直接索引键 ⇒ router 写出的条目缺 `fingerprint` 时 **KeyError**；hook 侧被 `safe_recompute_planner_feedback`（`:378-395`）吞掉 ⇒ 文件从此不更新且无报错；`--recompute`（`planner_cmd.py:255-258`）不走 wrapper ⇒ **traceback**。② `_lib/cli/rdd_arch_cmd.py:66-69` 直接 `e['severity']` / `e['status']` / `e['proposal']` ⇒ router 形态条目让 `rddf arch feedback` **KeyError traceback** | **采纳**：Why 重写为「三处断链 + 两个必须的形态修正 + 一条保留规则」；AC 增加「`rddf arch feedback` / `rddf planner feedback --recompute` 在存在 builder 条目时**不抛异常**」 |
| O3-2 | **最关键且原稿一条没提**：保留规则（D2）不修 ⇒ 即使把写入形态全部修正，效果仍是「写进去 → 下次 recompute → 消失」 | **采纳**：升为**前置裁决 D2** |
| O3-3 | **AC-2 按原写法不可能满足**：`route_feedback` 只提升 `kind == "ac-fail"`（`_lib/builder_feedback_router.py:17`），而 `FeedbackEntry` 不接受 `ac-fail` ⇒ `FeedbackEntry(**e)` 必抛 `ValueError`；且原稿明写「不改 `VALID_KINDS`」⇒ 与 `add-planner-feedback-kind-checks` 边界互斥 | **采纳**：升为**前置裁决 D1**；AC-2 改为「按 D1 裁决结果二选一，并写死」 |
| O3-4 | **AC-5 真空**：原稿接线时传 `current_change=<ref_change>` ⇒ `builder_feedback_router.py:19` 的比较**恒真**，任何 `ref_change` 都会被路由 | **采纳**：AC-5 改为「接线点必须从 `openspec/changes/` 推导**真实**当前活跃 change」，并用两个 change 的 fixture 验证 |
| O3-5 | `accept_builder_source` 落 `.planner-feedback.json` 顶层会被**抹掉**：`compute_planner_feedback` 的返回是固定键全集（`:605-617`） | **采纳**：方案改为「该键必须由 compute **透传保留**」——与 D2 在同一处修改；否则改落 `.rddf/project.yaml` |
| O3-6 | 4 处 `[FeedbackEntry(**e) for e in ...]` **无 try/except**（`:196` / `:216` / `:236` / `:251`）⇒ 一条畸形条目让 `--acknowledge` / `--resolve` / `--dismiss` / `--prune-resolved` **全部 traceback** | **采纳**：收敛到带计数的 `_safe_summary()`，**归入 `add-planner-feedback-schema-and-doctor`**（同一文件同一类缺陷），本提案只依赖它 |
| O3-7 | 既有测试需同步：`tests/unit/test_builder_feedback_router.py` **10 个测试 / 33 条断言**锁住了当前写入形态（含 `test_route_marks_from_builder`、`test_route_preserves_schema`） | **采纳**：列入 Impact「必须同批更新」 |
| A17 | **第三份词表副本**：`_lib/cli/planner_cmd.py:69-70` 的 `--kind choices` 是**硬编码字面量**（`["unmapped_proposal","coverage_gap","adr_drift","roadmap_staleness"]`）。D1 扩词表后不同步 ⇒ `rddf planner feedback --kind ac-fail` 直接 argparse exit 2 | **采纳**：`--kind choices` 改为从 `VALID_KINDS` 派生；列入「必须同批更新」 |
| A18 | **第四份词表，同名不同义**：`_lib/feedback_appender.py:35 VALID_KINDS = {needs-revision, ac-fail, rejected, blocked, noted}`（hyphen 风格）。D1 说「扩展 `VALID_KINDS`」**指哪一个**？P1 的 AC-2 隐含「只存在一份」 | **采纳**：D1 表述改为「**planner 侧** `VALID_KINDS`」，并明写两套命名空间独立；新增**另案（backlog：planner-feedback-kind-vocabulary-single-source）** |
| A20 | AC 里的 `221 + 1 = 222` 是跨提案硬编码（P3 落地后 227；P2 清账后又变） | **采纳**：改相对断言（执行前后 +1，且 status 计数与列表行数对账一致） |
| E6 | **双根写错文件**：`_append_to_planner_feedback` 直接写 `project_root/.rddf/state`（`:31`），不看 `STATE_ROOT` | **采纳**：列入边界（与 lifecycle 提案同一 backlog：planner-feedback-state-root-dual-root） |

## Why

### 三处断链（每处有读数）

**① 文档承诺**（`docs/adr/ADR-0043-rdd-workflow-v4-stage-merge.md:80-83` §5）：

> 新增通道: `rdd-builder → rdd-arch` (Phase 2 ADR-drift detection → `rddf feedback add --kind ac-fail` → `_lib/builder_feedback_router.py` 路由至 `.planner-feedback.json`)
> - Architect 读 advisory via `rddf arch feedback`
> - 默认 ON; architect opt-in via `rddf planner feedback --accept-builder-source {yes|no}` (Wave 2 引入)

同样约定写在 `skills/rdd-planner/SKILL.md:150-159` 与 `skills/rdd-builder/SKILL.md:512-515`。

**② CLI 没有这个 flag**：`_lib/cli/planner_cmd.py:66-82` 只有 `--status/--kind/--json/--recompute/--acknowledge/--resolve/--dismiss/--prune-resolved`。

**③ 函数没有调用方**：`_lib/builder_feedback_router.py::route_feedback`（`:10-35`）全仓只有定义 + 单测 + spec 提及，**无生产调用方**；`rddf feedback add --from rdd-builder --kind ac-fail`（`_lib/cli/feedback_cmd.py:41-47`）只写 `.rddf/improvements/<x>.md` 的 `## Feedback` 段。

### 即使接上，现状会崩或丢（这才是主体）

`_append_to_planner_feedback`（`_lib/builder_feedback_router.py:37-58`）写裸 dict：多 `from_builder` 键、缺 `fingerprint`/`computed_from`/`created_at`，`summary.open_info += 1` 无视 severity。后果链：

1. 下一次 recompute 在 `:494` 直接 `e["fingerprint"]` ⇒ **KeyError** ⇒ hook 吞掉 ⇒ **反馈文件永久停止更新且无任何报错**
2. `rddf arch feedback` 在 `rdd_arch_cmd.py:66-69` 直接索引键 ⇒ **traceback**
3. 即使补上 `fingerprint`，`D2` 的保留规则仍会把它当「本轮未产出」删掉（只留 resolved/dismissed）
4. 即使前三条都过，`kind='ac-fail'` 仍不在 `VALID_KINDS` ⇒ `FeedbackEntry(**e)` 抛 `ValueError` ⇒ 计数被 `:595-600` 的 `continue` 静默吞掉（列表有、计数无）

⇒ 「接线」不是一个 flag 的事，是**四条契约同时要成立**。

## What Changes

（D1 = 扩展词表（已裁决，加 `ac-fail`）；D2 = 改保留规则，已归入 `add-planner-feedback-schema-and-doctor` W#6）

1. **修 `_append_to_planner_feedback`**：不再手拼 dict —— 复用 `compute_fingerprint` / `_current_*` 三元组 / UTC ISO 构造**完整 `FeedbackEntry`**；去掉 `from_builder` 键（溯源落 `message` 前缀 `[from_builder:<change>]`）；`summary` 改用 `compute_summary(全体)` 全量重算；写前按 `fingerprint` 查重（命中只更新 `last_seen_at`）。
2. **实装 `rddf planner feedback --accept-builder-source {yes|no}`**：值落 `.planner-feedback.json` 顶层 `accept_builder_source: bool`（默认 `true`，per ADR-0043「默认 ON」）；**必须**由 `compute_planner_feedback` 在返回时**透传保留**（原返回是固定键全集，不透传即被抹，见 O3-5）。
3. **接线点（唯一）**：`_lib/cli/feedback_cmd.py` 的 `add` 分支 —— `--from rdd-builder` + `--kind ac-fail` 时，写完成 improvement 的 `## Feedback` 段后调 `route_feedback(...)`，`current_change` **从 `openspec/changes/` 推导真实活跃 change**（不得传 `ref_change` 自身，见 O3-4）。best-effort：失败只 stderr 一行警告，不改 `rddf feedback add` 退出码。
4. **不动**：`.rddf/improvements/<x>.md` 的 `## Feedback` 段写入（ADR-0037 单一写者）、`rddf arch feedback` 的只读语义、`compute_planner_feedback` 的 `unmapped_proposal` 检测。

## 否决的备选（Rejected alternatives）

- **R1：`rddf feedback add` 里复制一份路由逻辑**。否决：两套写入逻辑必漂移，漂移的正是「schema 合法性」这件事。
- **R2：在 builder 的 P2/P3 脚本里直接调 router（不经 CLI）**。否决：`ref_change` 匹配语义在脚本层更难保证，且 CLI 是单一写入口（ADR-0037）。
- **R3：把 `from_builder` 加进 `FeedbackEntry`**。否决：`kind='ac-fail'` 的合法性由 D1 解决（裁决 = 扩词表）；`from_builder` 本身不需要成为 dataclass 字段 —— 加字段只扩大契约面而无收益。
- **R4：本提案顺带做 lifecycle（谁 ack / resolve 这些新条目）**。否决：属 `add-planner-feedback-lifecycle-drive` 的 scope；混在一起 AC 无法逐条判定。
- **R5：`accept_builder_source` 落 `.rddf/project.yaml`**。保留为**备选**（若不愿在 compute 里做透传）：project.yaml 天然不被 compute 重写，但引入新配置键的 schema 义务。裁决时二选一。

## 验收标准

- [ ] **AC-1（flag 存在且落盘且存活）** `rddf planner feedback --help` 含 `--accept-builder-source`；`--accept-builder-source no` 后文件顶层为 `false`；**再跑一次 `rddf planner feedback --recompute` 后仍为 `false`**（O3-5 的判别力）。
- [ ] **AC-2（条目合法，D1 = 扩展词表已定）** fixture：`rddf feedback add <proposal> --from rdd-builder --kind ac-fail` ⇒ `.planner-feedback.json` 新增 1 条，且该条目 **`FeedbackEntry(**e)` 构造成功**（直接断言）；`summary` 按 severity 正确归类（**不得**是 `open_info`）；`rddf planner feedback --kind ac-fail` 可查询（argparse 不 exit 2）。
- [ ] **AC-3（存活）** 紧接着跑一次 `rddf planner sync --apply`（触发 recompute）⇒ 该条目**仍在**、`status` 仍 `open`、`feedback_id` 不变。⚠ 依赖 `add-planner-feedback-schema-and-doctor` 的 W#6（保留规则）；那条 AC-9 已用 `unmapped_proposal` 独立验证过，本条只验证 `ac-fail` 在新 kind 下同样存活。
- [ ] **AC-4（不崩）** 在存在 builder 条目的文件上：① `rddf arch feedback` 退出码 0 且表格含该条；② `rddf planner feedback --recompute` 退出码 0（不 traceback）；③ `rddf planner feedback --acknowledge <该 id>` 退出码 0。
- [ ] **AC-5（真实 current_change，定义写死）** 「当前活跃 change」的定义 = `openspec/changes/*/` 中**不含 `archive` 子目录、非 `.lock` 文件、且存在 `proposal.md`** 的目录名；**多活跃 change 时取 `--ref-change` 之外的那一个** 才构成「不匹配」用例。fixture：活跃 change `A` 与 `B` 同时存在 ⇒ `--ref-change A` 时以 `B` 为 `current_change` 必须**不路由**；只有一个活跃 change `A` ⇒ `--ref-change A` **路由**。（接线点不得传 `ref_change` 自身 —— 否则 `builder_feedback_router.py:19` 的比较恒真，断言真空。）
- [ ] **AC-6（opt-out 且不影响另一通道）** `accept_builder_source=false` 时同一次 `rddf feedback add` ⇒ `.planner-feedback.json` 条目数不变，但 `.rddf/improvements/<x>.md` 的 `## Feedback` 段**仍然写入**。
- [ ] **AC-7（去重）** 同一 `proposal + kind + ref_change` 连续两次 ⇒ 条目数 +1（fingerprint 命中只更新 `last_seen_at`）。
- [ ] **AC-8（一致性对账，相对断言）** 执行前后对比：① `rddf arch status` 的 open 计数 **+1**；② 该计数 == `rddf arch feedback` 的行数（不写 `222` 这类跨提案硬编码 —— P3 落地后基数会变）。
- [ ] **AC-9（判别力自证）** 把 `_append_to_planner_feedback` 还原成裸 append ⇒ AC-2 / AC-4 红。⚠ 本批**唯一**的完整判别力自证清单在 `add-planner-feedback-schema-and-doctor` 的 AC-13，本条只验本提案。

## Capabilities

- `rddf planner feedback --accept-builder-source {yes|no}`（补齐 ADR-0043 §5 承诺）。
- `rddf feedback add --from rdd-builder --kind ac-fail` 首次真正把 builder 在实施期发现的架构冲突送进 arch 的 advisory 池，且**能存活过一次 recompute**。
- **不改**：improvement `## Feedback` 段的写入、`rddf arch feedback` 的只读语义、`compute_planner_feedback` 的 `unmapped_proposal` 检测。

## Impact

- **正面**：ADR-0043 §5 / 两份 SKILL.md 的承诺从「文档」变「可运行」；`rddf arch feedback` 不再因一条 builder 条目而 traceback。
- **负面 / 风险（必须一并处理）**：
  - 接线后反馈池会真增长，而现状是 **221 条全 open、ack/resolved 各 0** ⇒ **`add-planner-feedback-lifecycle-drive` 必须先于或同批于本提案**，否则只是把 221 变成 230。
  - `kind` 是**跨模块契约**（planner 词表 + 三处 CLI `choices` + 未来的 schema enum）⇒ 实施前**建议补一轮 critic（arch 档）**，本提案只过了 oracle + metis。
- **必须同批更新**（A17/A18：词表有 **3 处现存量 + 1 处未来量**）：
  - `_lib/cli/planner_cmd.py:69-70` 的 `--kind choices`（**改为从 `VALID_KINDS` 派生**，别再手抄）
  - `tests/unit/test_builder_feedback_router.py`（**10 个测试 / 33 条断言**，其中 `test_route_marks_from_builder` 与 `test_route_preserves_schema` 直接锁当前形态）
  - `tests/unit/test_planner_feedback_*` 中与 kind 枚举 / 保留规则相关的用例
  - `_lib/feedback_appender.py:35` 的 `VALID_KINDS`（**另一套命名空间**：`{needs-revision, ac-fail, rejected, blocked, noted}`，hyphen 风格）—— 本提案**不改**它，但 D1 的表述必须区分二者，见**另案（backlog：planner-feedback-kind-vocabulary-single-source）**
- **边界**：不改 ADR-0042/0043 的决策文本（D1 裁决后由 architect 回写 ADR 增补段）；不做 lifecycle 自动化；不改 `.planner-feedback.json` 的 owner（仍 rdd-planner）；**双根仓不支持** —— `_append_to_planner_feedback` 直接写 `project_root/.rddf/state`（`:31`），不看 `STATE_ROOT`，与 lifecycle 提案同一 **另案（backlog：planner-feedback-state-root-dual-root）**。
