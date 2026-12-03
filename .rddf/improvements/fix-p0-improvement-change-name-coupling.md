---
优先级: P2
来源: 2026-12-03 change-2 立项实测（ADR-0064 的「一 improvement 拆 2 change」在 P0 无法表达）
阶段: phase-2
分类: core-impl
类型: bugfix
状态: pending
主题: 编排能力完善
依赖: ADR-0049, ADR-0050, ADR-0064
roadmap_ref:
  project_id: 编排能力完善
  phase: phase-2
---

**优先级**: P2 | **来源**: 2026-12-03 立项实测 | **阶段**: phase-2 | **分类**: core-impl | **类型**: bugfix

**主题**: 编排能力完善

**delta**: ADDED `p0-improvement-source-resolution`（本稿新增能力；另需 **ADR-0049 增补 + Status Update** 作为 AC-1 前置，见 What Changes）

## metis 结论（planner 阶段固定审查者，本稿单独 1 轮）

| # | metis finding | 处置 |
|---|---|---|
| 隐藏意图 | 真痛点不是「查找键耦合」，而是「**13 条 AC 如何在 2 个 change 间分配**」；初稿「条数相等」的判据恰好**固化错误**（change-2 背上 change-1 已交付的 10 条） | **采纳**：AC-2 改为「`## Acceptance` **段内**条数一致 + 声明全量共享是有意决策」；「AC 子集分配 / verifier 按 change 过滤」登记为后续挂点 |
| 定性纠正 | 初稿把「缺失即报错」当**本稿引入的新契约**；实际 ADR-0049 `:59`「P0 入口一定存在」、`:141`「若文件不存在 → 立即报错」⇒ 是 `phase0_approval.sh:213-214` 的骨架降级**偏离 ADR** | **采纳（已复核 ADR 原文）**：定性改为「实现回归 ADR-0049 + 契约扩展」；ADR-0049 Status Update 写为 **AC-1 前置**，删掉初稿「先补说明再定 delta」的过软措辞 |
| 事实修正 | metis 称「缺 improvement + advisory=simple ⇒ 静默 auto-pick case 5（ac_count 0）」 | **部分采纳，以本仓实测为准**：两文件都缺 ⇒ `AC_COUNT` 为空 ⇒ `[ "" -le 2 ]` 比较报错为假 ⇒ 回落 **case 1 approve + 出骨架**；**improvement 存在但 0 条 AC** 时才走 **case 5 dispatch-quick** 且 `ac_count: 0` 落 rdd-quick-context。两种静默形态分别由 AC-4① / AC-4② 覆盖 |
| 歧义 | 失败时机未定，与 auto-pick / rdd-quick 有交互 | **采纳**：判定放在 **case 1（approve）路径内部**；case 5 与 `--dispatch-quick` **显式豁免**（AC-3） |
| 歧义 | CLI 参数无状态 ⇒ revise 重入即断 | **采纳**：来源**持久化进 builder handoff**（`improvement_name`）；先例 `_lib/feedback_resolver.py:1-6` 已有 `explicit_ref > frontmatter change: > basename` 优先级 |
| 事实补全 | 「三处硬编码」实为**四处**：漏 `_lib/archive.sh:758`（file-presence guard 按 `<change>.md` 找 improvement，缺失 ⇒ `if [ -f ]` 为假 ⇒ **守卫整体静默跳过**） | **采纳（已复核）**：第 4 处进 In Scope（AC-6）；grep 判据范围扩到 `_lib/` + `skills/` |
| 事实纠正 | 初稿称需让 `generate_full_proposal.py` 接受分离入参 —— **它已经接受**（`:648` 读 `IMPROVEMENTS_PATH`，`:651` 缺失即 ERROR）；缺口在 bash 调用侧 | **采纳**：删除该项与对应 py 测试要求；只修 `:3` 的 docstring 表述 |
| 歧义 | ADR 间口径矛盾未登记：ADR-0049（improvement 主源）vs **ADR-0050:88-89（Primary proposal.md / Fallback improvement）**，实现跟 0050 | **采纳（已复核两份原文）**：写进架构依据 + Impact 后续挂点，并由 ADR-0049 增补裁决 |
| 歧义 | frontmatter 方案与已在用的**单数** `change:` 字段（`feedback_resolver.py:5`）冲突；`changes: []` 方向相反需全目录扫描 + 冲突裁决 | **采纳**：方案取舍写明「推荐 CLI + handoff 持久化」；frontmatter 降为备选并列出必答三问（挂 Impact） |
| slop | AC-5「收敛为一个函数 + 允许清单」形式大于语义，且判据只扫 `skills/rdd-builder/` 看不到 `_lib/archive.sh` ⇒ 可能绿着漏修 | **采纳**：撤销允许清单式判据；改为「显式入参 + 四处调用统一走它」，grep 覆盖 `_lib/` 与 `skills/`（AC-6） |
| slop | AC-4「AC 文本不跨文件重复」必误报（`**AC-13** ./test.sh --full --regression` 几乎每份都有） | **采纳**：改为「`.rddf/improvements/` 文件数不变 + AC 段逐字节一致」（AC-2 / AC-9） |
| slop | 两个 `p0-` 前缀 capability 属实现层命名 | **采纳**：合并为单一 `p0-improvement-source-resolution` |
| 缺 AC | 豁免 / archive 守卫 / 重入 / 0 条 AC / 路径穿越 / 同名幂等 均无判据 | **采纳**：分别落 AC-3 / AC-6 / AC-5 / AC-4② / AC-7 |
| 边界 | `rddf planner attach` 的 `roadmap_ref` 单值 ⇒ 两 change 共享 improvement 时被强制同 project/phase | **采纳**：写进 Impact 约束声明 |

## 架构依据

- **前提失效**：ADR-0049 的 P0 数据源契约按 **change 名**定位 improvement（`:22`、`:55`、`:59`、`:139-141`），并断言「P0 入口 improvement 一定存在」。本仓现行提案实践是「**一个 improvement 拆多个 change**」（实测 `.rddf/improvements/align-rddf-session-delegate-identity.md` 的「拆分方案（2 个 change）」段）⇒ 第二个 change 名无同名 improvement，前提直接失效。
- **四处按名硬编码**（实测）：`skills/rdd-builder/scripts/phase0_approval.sh:56`、`:147`；`_lib/archive.sh:758`；`generate_full_proposal.py:3`（docstring —— **代码 `:648` 已支持 `IMPROVEMENTS_PATH` env 且 `:651` 缺失即 ERROR** ⇒ 缺口在 bash 调用侧）。
- **两条静默降级链**（实测，非推断）：
  1. proposal.md 与 improvement **都缺** ⇒ `AC_COUNT` 为空 ⇒ `:132` 的 `[ "" -le 2 ]` 报错为假 ⇒ 默认 `choice=1 approve` ⇒ `:213-214` 仅打一行 `⚠️ … not found; leaving proposal.md as skeleton` ⇒ **流程报成功、proposal 无 AC**；
  2. improvement **存在但 0 条 checkbox** ⇒ `AC_COUNT=0` ⇒ advisory=simple 时 auto-pick **case 5 dispatch-quick**，`ac_count: 0` 落 rdd-quick-context；verifier 侧「0 个 AC ⇒ pass-through」⇒ 与「无验收标准」同构地静默放行。
- **ADR 互相矛盾**：ADR-0049 定 improvement 为主源、proposal.md 为 fallback；`ADR-0050:88-89` 写「Primary: proposal.md（如存在）/ Fallback: improvements」。实现（`phase0_approval.sh:57-65` 先判 proposal.md）跟的是 ADR-0050。
- 本稿非理论整理：ADR-0064 已把改名决策与 AC-11 写进同一 improvement，按现契约 **change-2 无法立项**（要么吃骨架，要么复制 improvement ⇒ AC 双真源）。

## 范围

- **In Scope**
  - **前置（不可跳）**：ADR-0049 增补 + Status Update —— ① 确认原契约（缺失即报错）；② 登记实现漂移史（骨架降级）；③ 裁决 0049 与 0050 的主备顺序；④ 扩展契约允许「一 improvement 派生多 change」并定义来源解析优先级。
  - P0 显式来源通道 `--from-improvement <name>`，解析结果**持久化进 builder handoff**（`improvement_name`）。
  - 回归 ADR 的失败语义：仅在 **case 1（approve）路径内**，若既无 proposal.md 又解析不到 improvement ⇒ exit≠0 + 指名缺失路径 + 两个出口；「improvement 存在但 `## Acceptance` 段 0 条」并入同一失败集。
  - `_lib/archive.sh:758` 的 guard 改用同一解析（取不到来源时**报告**而非静默跳过）；`generate_full_proposal.py:3` docstring 修正。
  - 测试：立项序列 / 豁免 / 重入 / 边界（bats）。
- **Out Scope**
  - **不实施** change-2 本身（改名是独立 change）。
  - 不做「检测到拆分就自动复制 improvement」的隐式行为。
  - 不改 `.rddf/improvements/` 7 段格式与 `pre_create_brainstorm_check.sh` 判据。
  - 不改 rdd-quick 的输入契约（它本就不需要 improvement 文件）。
  - 不改「一 change 一同名 improvement」的常规路径行为。

## Why

- 静默降级的代价不对称：P0 报成功后，下游**每一环都不报错** —— 骨架 proposal 无 AC ⇒ verifier 按「0 个 AC ⇒ pass-through」放行 ⇒ 归档门绿。本类「登记/查找键耦合 ⇒ 信息无声丢失」已由 `add-deferral-registration-guard` 记过一次，本稿是同一根因的另一面。
- 定性必须是「回归 ADR」：否则本稿会被当成一次纯契约扩张评审，而真正要修的是实现漂移 + 两份 ADR 的主备顺序互相矛盾。
- 不持久化来源等于没修：P0 会被重入（case 4 revise ⇒ exit 1 ⇒ 重跑），无状态参数会让第二次进入重新落回缺失分支。

## What Changes

- `docs/adr/ADR-0049-*`：增补段 + Status Update（**前置交付物**，含 0049/0050 优先级裁决）。
- `skills/rdd-builder/scripts/phase0_approval.sh`：来源解析（CLI 参数 > handoff 持久化值 > 同名回落）、case 1 内 fail-loud、case 5 / `--dispatch-quick` 豁免、解析结果写 handoff。
- `skills/rdd-builder/scripts/generate_full_proposal.py`：仅 docstring 修正。
- `_lib/archive.sh`：file-presence guard 接入同一解析；无来源时输出可见告警。
- `skills/rdd-builder/SKILL.md`：P0 输入契约与多 change 用法。
- `tests/integration/`：新增 bats（立项序列 / 豁免 / 重入 / 边界）。

## Acceptance

- [ ] **AC-1** 前置在案：ADR-0049 增补 + Status Update 已落库（含与 ADR-0050 的主备顺序裁决），实现与之一致；缺前置则本稿不得进 P0。
- [ ] **AC-2** 同 improvement 派生的第二个 change 可立项：proposal.md 的 **`## Acceptance` 段内** checkbox 条数 == 源 improvement 同段条数（段内计数，非全文），两段内容逐字节一致；且 proposal.md 内以注释显式声明「AC 全量共享为有意决策」，不静默暗示 change-2 欠了已交付的 AC。
- [ ] **AC-3** 豁免不回归：无 improvement 时 `--dispatch-quick` 与 case 5（advisory=simple）仍 exit 0；rdd-quick 路径测试全绿。
- [ ] **AC-4** fail-loud 覆盖两种静默形态：① case 1 路径下 proposal.md 与 improvement 均缺 ⇒ exit≠0 + stderr 指名缺失路径与两个出口（不再出现「skeleton」静默成功）；② improvement 存在但 `## Acceptance` 段 0 条 ⇒ 同样 exit≠0。
- [ ] **AC-5** 重入存活：P0 成功后 handoff 含 `improvement_name`；case 4 revise ⇒ 重跑 P0（不带 CLI 参数）仍解析到同一来源，不落回缺失分支。
- [ ] **AC-6** 第 4 处收敛：`_lib/archive.sh` 的 guard 在显式来源下能 cross-check change-2 的 What Changes 文件表；取不到来源时输出**可见告警**。判据：`grep -rnE 'improvements/\$\{|improvements/\$[A-Za-z]' _lib/ skills/` 的命中全部落在「解析函数本体 + handoff 读写」允许位置（其余改为调用该函数）。
- [ ] **AC-7** 边界：`--from-improvement ../../etc/passwd` 被拒（复用 `_lib/planner_attach.py` 的 path traversal 先例）；`--from-improvement` 传入与 change 同名值时与无参**幂等等价**。
- [ ] **AC-8** 既有行为不回归：`./test.sh --gates` 绿；`bash tests/scripts/report_regression.sh` 无新增失败；既有 phase0 相关 bats（pipeline / iteration_register / auto_approve / auto_pick / llm / partial_artifact）逐条给出「不受影响」或「已按新语义更新」的结论表。
- [ ] **AC-9** 不产生 improvement 副本：实施前后 `.rddf/improvements/` **文件数不变**（机判；放弃初稿「AC 文本跨文件不重复」这种必误报判据）。

## Capabilities

- `p0-improvement-source-resolution`（新增：P0 来源解析优先级 —— 显式参数 > handoff 持久化 > 同名回落 > fail-loud；含多 change 派生与豁免路径）

## Impact

- **影响面**：`docs/adr/ADR-0049`（增补 + Status）、`docs/adr/ADR-0050`（被裁决引用）、`skills/rdd-builder/`（脚本 + SKILL.md）、`_lib/archive.sh`、`tests/integration/`。
- **直接解锁**：change-2 `rename-rdd-session-bootstrap-to-boot-brief` 的立项（当前被堵）。
- **行为变更风险**：AC-4 把静默骨架改为失败 ⇒ 会打断依赖该静默路径的既有用法（手工预置 proposal.md + 无 improvement；advisory=simple 的空 AC 流）。实施前必须枚举调用点并在 PR 中逐条给结论；**不得**用 `--auto-approve` 绕过。
- **约束声明**：`rddf planner attach` 的 `roadmap_ref` 为单值 ⇒ 两 change 共享同一 improvement 时被强制同 project/phase；跨 phase 拆分本稿表达不了（当前两 change 同属「完整多会话支持」，无碍）。
- **后续挂点登记（不留悬空）**：
  1. **AC 子集分配 / verifier 按 change 过滤 AC** —— 本稿有意全量共享，change-2 的 verifier 会看到 change-1 已交付的 10 条 ⇒ 建议名 `split-improvement-ac-by-change`（P2，关联 `verifier-lifecycle` 活规范）。
  2. 若 0049/0050 主备顺序裁决为「保留 ADR-0050」，则 ADR-0049 的 `:55/:59/:139-141` 需改写（属 ADR 决策变更 ⇒ 走 architect 双审）。
  3. 若后续转 frontmatter 方案，须先回答：与已在用单数 `change:` 字段的共存语义、全目录扫描的冲突裁决、`pre_create_brainstorm_check.sh` / `planner_attach` / 语料快照三处守卫同步（先例 `fix-improvement-frontmatter-field-pollution`）。
- **回滚**：CLI 参数与 handoff 字段是增量能力，回滚即恢复同名硬编码 + 骨架降级 —— 但会重新引入本稿所述静默失效，回滚说明必须标注该点。
