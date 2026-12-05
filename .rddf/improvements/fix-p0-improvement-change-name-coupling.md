---
优先级: P2
来源: 2026-12-03 change-2 立项实测 + ADR-0065 立契后的实施载体
阶段: phase-2
分类: core-impl
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-03 归档） · 原记录：已批准（2026-12-03 · 实施 ADR-0065）"
主题: 编排能力完善
依赖: ADR-0065, ADR-0049, ADR-0050
roadmap_ref:
  project_id: 编排能力完善
  phase: phase-2
---

**优先级**: P2 | **来源**: 2026-12-03 立项实测 | **阶段**: phase-2 | **分类**: core-impl | **类型**: bugfix

**主题**: 编排能力完善

**delta**: ADDED p0-improvement-source-resolution

**语义要求**: p0-improvement-source-resolution | 系统 SHALL 按四级优先级解析 P0 的 improvement 来源（CLI `--from-improvement` > builder handoff `improvement_name` > basename 回落 > 失败），并在执行路由（case 1 / case 5，含 auto-pick 自动落入）既无 proposal.md 又解析不到 improvement 时非零退出且指名缺失路径与两个出口；豁免 MUST 只取决于工件存在性而非路由触发方式。 | 一个 improvement 派生两个 change | change-1 已归档、change-2 无同名 improvement 文件、以 `--from-improvement` 指向源 improvement 进 P0 | 系统 SHALL 生成 `## Acceptance` 段与源 improvement 逐字节一致的 proposal.md，并 MUST 在头部发射机读字段 `ac_sharing: full` / `source_improvement` / `siblings`；AND 解析结果 SHALL 写入 builder handoff 供 P0 重入复用

## metis 结论（planner 阶段固定审查者，本稿单独 1 轮）

| # | metis finding | 处置 |
|---|---|---|
| 隐藏意图 | 真痛点是「13 条 AC 如何在 2 个 change 间分配」；初稿「条数相等」的判据恰好固化错误 | **采纳**：改为「`## Acceptance` **段内**条数一致 + 机读归属字段」（AC-2），子集分配登记后续挂点 |
| 定性纠正 | 初稿写「实现回归 ADR-0049」——但 0049/0050 均为**待采纳**，不构成契约 | **采纳，且已由 ADR-0065 定论**：本稿定性改为「**契约此前缺席**，现由 ADR-0065 首次立契；本稿是该决策的实施载体」。⚠ 补充纠正：**分支归属我此前两次写反**，最终实测见「架构依据」表（都缺 ⇒ case 5；0 条 checkbox ⇒ case 1） |
| 事实补全 | 硬编码是四处不是三处（漏 `_lib/archive.sh:758-759` 的守卫整体静默跳过） | **采纳**：进 In Scope（AC-6） |
| 事实纠正 | `generate_full_proposal.py:648` 已支持 `IMPROVEMENTS_PATH`；但 critic 进一步核实**该脚本无任何 `ac_sharing` 发射逻辑** | **采纳**：实施缺口写为「python 侧新增发射 + bash 侧传参」两侧（AC-2 / What Changes） |
| 歧义 | CLI 无状态 ⇒ revise 重入即断 | **采纳**：来源持久化进 builder handoff（`builder_handoff_schema.json:8` 为 `additionalProperties: true` ⇒ 零 schema 成本），AC-5 锁重入 |
| 歧义 | 失败时机与 auto-pick 的交互 | **采纳**：判定放**脚本入口、auto-pick 之前**（ADR-0065 Decision 3），否则「都缺」从 case 5 溜走；AC-4 覆盖全矩阵 |
| slop | 「AC 文本跨文件不重复」必误报（72/340 份 improvement 含同形 `AC-13 全量回归`） | **采纳**：改为「`.rddf/improvements/` 文件数不变 + AC 段逐字节一致」（AC-9） |
| slop | 「收敛为一个函数 + 允许清单」形式大于语义，且原 grep 只扫 `skills/rdd-builder/` 看不到 `_lib/` | **采纳**：grep 判据范围扩到 `_lib/` + `skills/`（AC-6） |
| 缺 AC | 豁免 / 重入 / 0 条 AC / 路径穿越 / 同名幂等 / 既有 bats 回归 均无判据 | **采纳**：分别落 AC-3 / AC-5 / AC-4② / AC-7 / AC-7 / AC-8 |

## 架构依据

ADR-0065 已把 P0 输入契约定为**已采纳**（决策记录与审稿见 `.rddf/reviews/adr-0065-p0-input-contract.md`）。本稿只做实施，不新增决策。

需要修的实测现状（ADR-0065 背景段的同一批证据）：

| 形态 | `AC_COUNT` 实测 | 现行为（均为静默） |
|---|---|---|
| proposal.md 与 improvement 都缺 | `0`（`phase0_approval.sh:54` 初值） | advisory=simple ⇒ **auto-pick case 5 dispatch-quick**，`ac_count: 0` 写入 rdd-quick-context ⇒ 绕过 P1-P3 |
| 文件存在但 0 条 checkbox | `"0\n0"`（`grep -c` 无命中打印 0 且 exit 1，`\|\| echo 0` 追加） | `:132` 比较报 `integer expression expected` ⇒ 条件假 ⇒ **case 1 approve** ⇒ 产出 0-AC proposal ⇒ verifier「0 AC ⇒ pass-through」 |
| 正常 N 条 | `N` | 正常 |

四处按名硬编码：`phase0_approval.sh:56`、`:147`；`_lib/archive.sh:758-759`（守卫整体静默跳过）；`generate_full_proposal.py:3`（docstring；其代码 `:648` 已支持 `IMPROVEMENTS_PATH`）。既有 `test_rdd_builder_phase0_auto_pick.bats:85` 全部预置 proposal ⇒ 上表两条链**零测试覆盖**。

## 范围

- **In Scope**（对应 ADR-0065 Decision 1-6）
  - 四级来源解析（Decision 2）：CLI `--from-improvement` > handoff `improvement_name` > basename > fail-loud；① ② 冲突 ⇒ 指名冲突。
  - 入口 fail-loud 与豁免 E1-E4（Decision 3），落点在脚本入口、auto-pick **之前**。
  - `AC_COUNT` 数值归一（Decision 4）：根修 `:58/:62` 的 `|| echo 0` 双打印，另加 `^[0-9]+$` 纵深防御。
  - 派生 change 的机读归属字段（Decision 5）：python 侧新增发射 + bash 侧传参。
  - `_lib/archive.sh:758` 的 guard 接入同一解析；无来源时输出可见告警。
  - `generate_full_proposal.py:3` docstring 修正；`skills/rdd-builder/SKILL.md:86-89` 与 `:102-110` 的内部不一致顺手对齐。
- **Out Scope**
  - 不实施 change-2 `rename-rdd-session-bootstrap-to-boot-brief` 的改名（本稿完成后才能立项）。
  - 不做 AC 子集分配（ADR-0065 已定为「全量共享 + 机读标记」，子集分配是其后续挂点）。
  - 不改 rdd-quick 输入契约、不改 improvement 7 段格式与 `pre_create_brainstorm_check.sh` 判据。

## Why

- 静默降级让「无验收标准」一路伪装成成功：P0 报成功 → proposal 无 AC → verifier pass-through → 归档门绿。它比红更坏，因为没有任何一环会告警。
- 现网用法（24 条 auto-pick bats + planner attach 主流程）全部依赖「proposal.md 已存在」这一形态 ⇒ 契约定为「豁免只认工件存在性」既能堵住空源，又不推翻存量主流程。
- 本稿是 ADR-0065 落地的唯一前置：不修它，「一 improvement 拆多 change」的立项继续被堵。

## What Changes

- `skills/rdd-builder/scripts/phase0_approval.sh`：入口解析 + E1-E4 判定 + `AC_COUNT` 归一 + handoff 写入 `improvement_name`。
- `skills/rdd-builder/scripts/generate_full_proposal.py`：新增机读归属字段发射（两侧缺口的 python 半边）。
- `_lib/archive.sh`：file-presence guard 接入同一来源解析。
- `_lib/builder_handoff.py`：`improvement_name` 读写（沿用 `update_builder_handoff` 的 merge 语义）。
- `skills/rdd-builder/SKILL.md`：P0 输入契约段与两处不一致对齐。
- `tests/integration/`：新增 bats 覆盖两条静默链 + 豁免矩阵 + 重入 + 边界。

## Acceptance

- [ ] **AC-1** 决策一致性：实现与 ADR-0065 Decision 1-6 逐条对应（PR 描述列出 Decision→落点映射表）；本稿不引入 ADR 之外的新契约。
- [ ] **AC-2** 派生立项可用：change-2 以 `--from-improvement align-rddf-session-delegate-identity` 立项成功；proposal.md 的 **`## Acceptance` 段内**条数与源 improvement 同段一致且**逐字节相同**；头部含机读字段 `ac_sharing: full` / `source_improvement: <name>` / `siblings: [{change, archived_at, commit}]`（未归档兄弟只填 `change`）——bats 断言字段存在与结构，不接受散文注释。
- [ ] **AC-3** 豁免矩阵（键在工件存在性）：`HAS_PROPOSAL` 为真 ⇒ case 1 / case 5 / `--dispatch-quick` / auto-pick 四路均 exit 0；`HAS_PROPOSAL` 为假且无 improvement ⇒ 四路均非零退出，**含 auto-pick 自动落入 case 5**（这是当前最危险的绕过链）。
- [ ] **AC-4** 两种静默形态各自被接管：① 都缺 ⇒ 非零退出 + stderr 指名两个缺失路径与两个出口，不再出现 `leaving proposal.md as skeleton` 式静默成功；② 文件存在但 `## Acceptance` 段 0 条 ⇒ 归一后同样非零退出。
- [ ] **AC-5** 重入存活：P0 成功后 handoff 含 `improvement_name`；case 4 revise ⇒ 重跑 P0 不带 CLI 参数仍解析到同一来源；①②冲突 ⇒ fail-loud 指名冲突，不择一。
- [ ] **AC-6** 第 4 处收敛：`_lib/archive.sh` 的 file-presence guard 在显式来源下能 cross-check 派生 change 的 What Changes 文件表；取不到来源时输出**可见告警**而非静默跳过。判据：`grep -rnE 'improvements/\$\{|improvements/\$[A-Za-z]' _lib/ skills/` 命中全部落在「解析函数本体 + handoff 读写」允许位置。
- [ ] **AC-7** 边界：`--from-improvement ../../etc/passwd` 被拒（复用 `_lib/planner_attach.py:52-58` 的 resolve+parent 先例）；传入与 change 同名的值 ⇒ 与无参**幂等等价**。
- [ ] **AC-8** 反馈路由不被阻断：源缺失 + 路由 2/3/4 ⇒ 仍按 ADR-0048 `:153-155` 的既有退出码语义正常反馈（E4）。
- [ ] **AC-9** 零 improvement 副本：实施前后 `.rddf/improvements/` 文件数不变。
- [ ] **AC-10** 既有行为不回归：先写「两文件都缺 ⇒ 当前走 case 5」「0 条 checkbox ⇒ 当前走 case 1 出 0-AC」两条 bats（现状红、修复后绿）；24 条 auto-pick bats 与 pipeline / iteration_register / auto_approve / llm / partial_artifact 逐条给出「不受影响」或「已按新语义更新」的结论表；`./test.sh --gates` 与 `bash tests/scripts/report_regression.sh` 无新增失败。

## Capabilities

- `p0-improvement-source-resolution`（新增：P0 输入来源解析与缺失即失败的契约实现，含多 change 派生与豁免集合）

## Impact

- **影响面**：`skills/rdd-builder/`（脚本 + SKILL.md）、`_lib/archive.sh`、`_lib/builder_handoff.py`、`tests/integration/`；活规范新增能力 `p0-improvement-source-resolution`。
- **决策依赖**：ADR-0065（已采纳）；ADR-0048 决策 3 的反馈路由退出码必须保持（AC-8）。
- **行为变更风险**：AC-3/AC-4 会打断「空源仍继续」的既有用法（手工预置 0-AC proposal、advisory=simple 且无 improvement）。实施前枚举调用点并在 PR 中逐条给结论，**不得**用 `--auto-approve` 绕过。
- **后续挂点登记（不留悬空）**：
  1. `split-improvement-ac-by-change`（AC 子集分配 + verifier 按标注过滤）—— ADR-0065 Decision 5 的根治项。
  2. doctor 巡检：派生 proposal 缺 `ac_sharing` 或其源 AC 段漂移 ⇒ WARNING。
  3. doctor 的 ADR 状态时效巡检（「待采纳超 N 天」告警）——独立于本稿。
- **回滚**：来源解析与 handoff 字段是增量能力，可单点回退；但回滚即恢复两条静默链，回滚说明必须写明该代价（ADR-0065 后果段同此）。
