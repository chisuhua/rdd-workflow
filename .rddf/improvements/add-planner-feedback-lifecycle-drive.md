---
优先级: P2
来源: 2026-12-14 追踪 planner→arch 反馈通道时实测 —— 221 条反馈全部 open、acknowledged/resolved/ dismissed
  各 0（最早条目 2026-09-22）；生命周期只能手敲 CLI，没有任何阶段读它或推动它。 oracle + metis 两轮后：砍掉投机性 scope（--prune-stale）、改正接线方式与双根盲区
阶段: phase-3
分类: governance
类型: feature
主题: 流程定制层
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-15 · planner 批次审查通过 + oracle/metis 各 1 轮 · 可见性两件（arch 环境检查 + planner stage exit 打印）；不做阻断门、不做自动 ack、不新增清理命令 · rdd-builder P0 approve → openspec change 立项，P1.5 mode=worktree）"
roadmap_ref:
  project_id: 流程定制层
  phase: phase-3
---

**优先级**: P2 | **来源**: 2026-12-14 通道追踪实测 | **阶段**: phase-3 | **分类**: governance | **类型**: feature

**主题**: advisory 反馈池只进不出 —— 没有阶段必然读它，也没有任何机制推动状态迁移

## 审查记录（oracle 第 1 轮 + metis 第 1 轮 · 已逐条复核后收敛）

| # | finding（planner 已回源码复核） | 处置 |
|---|---|---|
| O4-1 / A7 | **接线方式会变成恒静默**：`arch_env_check.sh` 里**没有** `_resolve_project_root`（`:39` 只有 `PROJECT_ROOT=$(orchestrator_run git rev-parse --show-toplevel 2>/dev/null \|\| pwd)`）⇒ 命令替换失败得空串 ⇒ `--project-root ""` ⇒ `Path("").resolve()` = 调用者 cwd ⇒ **读错仓**，且 `\|\| true` 吞掉 ⇒ 与 import 不可达是**同一种病** | **采纳**：直接用已 export 的 `$PROJECT_ROOT`；不加未定义函数 |
| A8 | **双根盲区（本批最具体的假绿）**：arch-done 的 recompute 走 `state_root`（`write_arch_handoff.sh:111` 传 `STATE_ROOT`），而 `_lib/rdd_arch_status.py:20-21` 的 `_feedback_path` 只认 `project_root/.rddf/state`；`rddf planner feedback` / `rddf arch status` 同理 ⇒ 双根仓里摘要行**永远** `No planner feedback`，而单根 fixture 的 AC 不会红 | **采纳**：本提案**限定单根仓**并在边界写明；双根支持属**另案（backlog：planner-feedback-state-root-dual-root）**。AC-1 增加「单根前置断言」（`PROJECT_ROOT == STATE_ROOT` 时才算通过，否则 skip 并打印原因） |
| A9 + slop#1 | **`--prune-stale` 是投机性 scope 且判据永不命中**：`stale` 只在 `prior_match` 分支被赋值（`:579-587`）；保留分支把旧 dict **原样 append**、不重算 stale；compute 新产出条目 `stale=False` ⇒ 「外部追加 + 已终态」条目（唯一适用面）`stale` 永不为 true ⇒ **可清 0 条**。且现状 221 条全 open、终态 0 条 ⇒ 它今天没有任何输入 | **采纳，删除** `--prune-stale` 整件（What Changes 第 3 条、AC-3/4/5、Capabilities 首条一并删）。理由：现状可清 0 条，唯一输入依赖被阻塞的接线提案，删除不损失任何目标 |
| O4-3 | **`resolve` 不是持久处置**：下一轮 compute 把 `resolved` 复活成 `open`（`_lib/planner_feedback.py:558-562`，`tests/unit/test_planner_feedback_resolved_revival.py:70-90`）⇒ 对 compute 产出的 4 种 kind，只有 **`dismiss`** 是持久处置 | **采纳**：写进 Impact 清账口径 |
| O4-2 | **原 AC-5 恒真**（本仓今天 0、改完仍 0） | **采纳**：随 prune-stale 一起删除 |
| E5 | **时序未定义**：`run_arch_env_check` 在 Phase 1 早期跑（早于 `write_arch_handoff`）⇒ 读到的是**上一轮** arch-done 写的反馈；`planner_stage_exit.sh` 与 `planner sync --apply` 的先后也未定 | **采纳**：AC-1 与 AC-2 各加一句「值取执行时刻的磁盘状态」；Impact 写明这是**陈旧可见**而非实时 |

## Why

### 现状读数（2026-12-14）

```
$ rddf planner feedback --json | 统计
total: 221 | by status: {'open': 221} | acknowledged/resolved/dismissed = 0
最早条目: pf-20260922-001（2026-09-22）— 近 3 个月零处置
```

### 三个导致"只进不出"的结构性缺口

1. **迁移只能手敲**：`open → acknowledged → resolved/dismissed` 的唯一入口是 `rddf planner feedback --acknowledge|--resolve|--dismiss`（`_lib/cli/planner_cmd.py:82-88` → `_lib/planner_feedback.py:182-253`）。全仓 grep：**没有任何脚本调用** `acknowledge_feedback` / `resolve_feedback`（只有 `planner_feedback.py` 自己的 `__all__` 提及）⇒ 没有阶段推动迁移。
2. **读取靠"看运气"**：`rddf arch status`（`_lib/rdd_arch_status.py`）**没有任何脚本调用方**（全仓 grep 只命中 CLI 自身）。唯一接线是 `skills/rdd-arch/SKILL.md` Phase 1 的自然语言步骤「**Stage 3 行为（per ADR-0042）**: 入口后展示 rdd-arch 状态 + planner 反馈摘要」⇒ 执行者不照做就不可见。
3. **阶段门不消费**：`skills/rdd-planner/scripts/planner_stage_exit.sh:87-110` 的双门控是「`roadmap.md` 存在」+「`recommended_route != unknown`」，之后写 handoff、刷 objectives 哨兵 —— **不读也不打印反馈池**。

ADR-0042 §Consequences 记的风险是「累积大量 acknowledged/resolved/dismissed 条目 → 需定期清理」，但现实是**连第一步（acknowledged）都没发生过** ⇒ 真失效形态是**没人看**，不是没清理。

## What Changes（两件，**不引入阻断门**、不新增清理命令）

1. **arch 侧强制可见**：`skills/rdd-arch/scripts/arch_env_check.sh` 的 `run_arch_env_check` 末尾追加一行摘要 —— 用该脚本**已算出并 export** 的 `$PROJECT_ROOT`：

   ```bash
   rddf arch status --project-root "$PROJECT_ROOT" 2>/dev/null || true
   ```

   - 这是**把已有可见性接到必然执行的路径**上：`skills/rdd-arch/SKILL.md:158-165` 已要求 `run_arch_env_check || exit 1`，该函数必跑。
   - ⚠ **不得**用 `python3 -c "from _lib.rdd_arch_status import ..."`（`_lib` 可达性取决于 `.pth` / 包根布局，spoke 与 fixture 里多半不可达 ⇒ `|| true` 变恒静默）。
   - ⚠ **不得**写 `$(_resolve_project_root)` —— 该函数在本脚本里不存在（见 A7）。
2. **planner 侧出口可见**：`planner_stage_exit.sh` 在双门控通过之后、写 handoff 之前，打印一行 `Planner feedback: N open (X critical)`（**只 stderr**，不写 `.planner-handoff.json` —— 避免改 handoff schema）。

## 否决的备选（Rejected alternatives）

- **R1：在 `arch_done_gate.sh` 加「`open_critical > 0` 则失败」的阻断门**。否决：与 `skills/rdd-arch/SKILL.md:156`「planner 反馈**仅 advisory**，不阻断 arch-done 门控」**正面冲突**；本仓现存 150 条 critical 会让 arch-done 永久红。改该边界属 ADR 决策 —— **另案（backlog：planner-feedback-gating-policy）**。
- **R2：自动 ack/resolve（compute 时把 stale 自动标 acknowledged）**。否决：`acknowledged` 语义是「人看过并接单」，机器代签让状态面失去意义；且「必须 ack 才能过门」的软门会退化成批量代签，门本身制造假状态。
- **R3：把计数写进 `.planner-handoff.json`（让 builder 也看到）**。否决：改 handoff schema 是跨阶段契约（`_lib/schemas/planner_handoff_schema.json`）—— **另案（backlog：planner-feedback-in-handoff）**。
- **R4：把存量 221 条一次性自动 dismiss**。否决：其中确有真问题（`unmapped_proposal` 指向的提案仍未 attach）；批量代签与人代签同样是伪造状态。
- **R5（新增）：新增 `--prune-stale`**。否决：见 A9 —— 判据在现有数据流下**永不命中**（`stale` 只对「本轮产出过的条目」赋值，而唯一适用面是外部追加条目），属为对称性凑的第三件。

## 验收标准

- [ ] **AC-1（arch 环境检查必然可见，且真的跑到了）** 单根 fixture（`PROJECT_ROOT == STATE_ROOT`；否则该用例 skip 并打印原因 —— 双根见边界）里放 2 条 open 反馈 ⇒ 跑 `run_arch_env_check` 的输出含 `Planner:` 摘要行，**且数字是 2 而不是 0**（防「命令不可达 + `|| true` ⇒ 永远静默」的假绿）。删掉 `.planner-feedback.json` ⇒ 输出 `No planner feedback`、**退出码不变**。断言摘要行的值取**执行时刻**的磁盘状态（不缓存）。
- [ ] **AC-2（stage exit 可见且不改 handoff）** fixture（有 `roadmap.md` + `recommended_route=complex`）跑 `planner_stage_exit.sh` ⇒ stdout/stderr 含 `Planner feedback:` 与 open 计数；且 `.planner-handoff.json` 的**键集合 == `_lib/schemas/planner_handoff_schema.json` 的 properties 集合**（显式断言，防偷偷加字段；不用「相对上次运行」这种随实现漂移的基准）。
- [ ] **AC-3（判别力自证）** 删掉本提案的两处改动 ⇒ AC-1 / AC-2 全红。⚠ 本批的**唯一**判别力自证 AC 在 `add-planner-feedback-schema-and-doctor`（AC-13），本条只验本提案。

## Capabilities

- `run_arch_env_check` 多一行 advisory 输出（不改退出码、不新增阻断）。
- `planner_stage_exit.sh` 多一行 stderr 输出（不改门控、不改 handoff schema）。
- **不改**：`arch_done_gate.sh` 的阻断语义（advisory 就是 advisory）、`acknowledge/resolve/dismiss` 的手动语义、`.planner-handoff.json` schema、反馈条目的产生与合并规则（分别属 kind-checks 与 schema-and-doctor）。

## Impact

- **正面**：advisory 通道第一次有"必然发生"的读点 —— 而且是在 arch 每次进阶段都会跑的环境检查里。
- **负面 / 风险**：
  - **本仓现存 150 critical** ⇒ 新可见面首屏是一行长期红灯。**清账口径有两个坑**：① `resolve` **不是**持久处置（下一轮 compute 复活成 `open`，`:558-562`）⇒ 对 compute 产出的 4 种 kind **只有 `dismiss`（接纳为「豁免/主动忽略」）能清掉**；② 本提案**不提供任何清理命令**（`--prune-stale` 已删），清账是人工作业。
  - **陈旧可见**：`run_arch_env_check` 在 Phase 1 早期跑，读到的是**上一轮** arch-done 写的反馈（E5）⇒ 这一行是「上次的状态」，不是实时。
- **边界（必须明写）**：**仅单根仓**。双根（`STATE_ROOT != PROJECT_ROOT`）下 `_lib/rdd_arch_status.py:20-21` 只读 `project_root/.rddf/state`，会恒显示 `No planner feedback` —— **另案（backlog：planner-feedback-state-root-dual-root）**。**本批不承诺清账**：交付后池子仍是 221 open，收益是「看得见 + 能清（dismiss）+ 清完不再复活」，不是「已清零」—— 若要可度量收益，需另立一条「把 open_critical 从 150 降到 X」的清账任务（登记 backlog），本提案不含。不做阻断门（R1 backlog）；不做自动 ack（R2）；不改 handoff schema（R3）；不批量代签（R4）；不新增清理命令（R5）。
