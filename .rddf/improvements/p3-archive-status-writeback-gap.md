---
优先级: P2
priority: P2
来源: 2026-12-21 change wire-review-debt-gate-phase25 归档后暴露（本会话实测）
阶段: phase-2
分类: governance
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-22 归档） · 原记录：待审查"
生成时间: 2026-12-21
主题: 阶段步骤化执行
依赖: 无
objective_ref: objective-proposal-lifecycle-truth
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# p3-archive-status-writeback-gap

**主题**: 阶段步骤化执行

## 审稿记录（2026-12-21）

- **metis 1 轮**（用户点名，审的是「是否该起草 + 草案内容」）。采纳的 P0 结论有两处：
  ① **根因被推翻重写**——原写「sweep 缺第三条路径」是错的，实测 `apply_terminal_status`
  唯一调用点在 `_lib/quick_closeout.sh:176,188`，而 `_lib/archive.sh` / `post_archive_cleanup.sh`
  命中 0 ⇒ 真缺口是 P3 归档缺写回步，sweep 该保持只读（已落 §架构依据 与 What Changes）；
  ② **两条 AC 不可判被删除**——`doctor --strict` 参数不存在、CRITICAL 措辞空头
  （`improvement-status` 不在 `_GATES`，实测确认）。
- **oracle 未成**：额度耗尽（`Allocated quota exceeded`），按纪律不重试；
  该轮的「是否立项 / 形态 / 优先级」结论由主会话自查给出并已在报告中标注**不构成独立证据**。
- 本 improvement 的 metis 预算 1 轮已用尽；正文若发生 ≥1/3 重写需补审须另行批准。

## 架构依据

rdd-quick 与 rdd-builder P3 是**两条并行实现的收尾路径**，但只有一条写回提案终态：

```
_lib/cli/migrate_improvement_status_cmd.py:162   def apply_terminal_status(...)   ← 单一实现
_lib/quick_closeout.sh:176,188                    ← 唯一调用点（rdd-quick 收尾步 improvement-status）
_lib/archive.sh                                   ← grep 命中 0
_lib/post_archive_cleanup.sh                      ← grep 命中 0
```

`wire-review-debt-gate-phase25` 走的是 **worktree 模式的 P3 归档**（非 quick），归档结果为
`iteration.json: status=archived / tasks 5-5 / verification.state=passed`，
而源 improvement 至今 `状态: 待审查`、且不在 `.rddf/improvement-approved.md`。

**这不是清扫器缺路径**。`_lib/state.sh:495-541` 的 `sweep_implemented_proposals` 有两条路径
（approved 表行匹配归档目录 / front matter 已是终态词），设计上它是**补账器**：
读既有账本、把已批准且已归档的行移入「已实施」。让它写终态会同时违反两条已签批契约——
`objective-proposal-lifecycle-truth` §5 反例（不要为让状态好看而自动回填 improvement 状态行），
以及 `migrate_improvement_status_cmd.py:20-36` 的显式安全契约（默认只读、`--apply` 才写、保留「原记录：…」）。

## 范围

- In Scope: P3 归档流程接上**既有**的 `apply_terminal_status`；sweep 保持只读补账；
  归档缺账本行时可见（诊断），不自动补齐。
- Out Scope: 不改 `TERMINAL_MARKERS` 词表（`_lib/dashboard/improvement_status.py:33-38` 是公开口径，
  `rddf status --help` 从常量渲染）；不把 `improvement-status` 塞进 `_GATES`
  （实测不在 structural/advisory 任一表，塞进去等于把诊断升格为阻断）；
  不改 rdd-quick 收尾路径；不批量回填历史 improvement。

## Why

「quick 有、P3 没有」是流程不对称：同一个终态动作在两条路径上实现了一份、漏了另一份。
不接线就会在**每一次 worktree 模式归档**复发「change 已归档、提案账本仍说待审查」，
而这类账本与事实的矛盾正是本仓最贵的一类缺陷——它让下一次立项的判断输入失真。

## What Changes

1. 在 P3 归档成功之后（`post_archive_cleanup` 内或 `archive_change_for_mode` 的归档成功分支）
   调用 `apply_terminal_status(project_root, name, source="archived", date=<ISO>)`，
   **复用单一实现**，不新写第二份终态写入逻辑。
2. improvement 名解析**必须复用** `_lib/archive.sh:836-865` 的既有顺序
   （handoff 的 `improvement_name` → change 名回落 → 找不到就显式提示），
   否则 worktree 模式下会静默跳过——`:862` 已有「未找到 ⇒ 守卫未执行」的同类先例。
3. 写回失败不得让归档「半成功」：与 `quick_closeout.sh:390-393` 同构，
   **记账成功才算该步完成**，失败时 stderr 显式报，不静默。
4. 保留既有字段：本例 improvement 带 `last_feedback_id` / `feedback_status`
   （`wire-review-debt-gate-phase25.md:15-17`），写终态不得丢字段、
   也不得把 `feedback_status` 当终态判据。
5. 可见性补一类：`_lib/dashboard/__init__.py:566-584` 的 `divergence_warnings`
   现只覆盖「approved 行 + 归档目录都在」，新增「**归档目录存在但账本无任何行**」。
6. 存量那 1 例（`wire-review-debt-gate-phase25`）由现成命令修：
   `rddf migrate-improvement-status --apply`——**不手改文件**，也用它反证「只修数据不修机制」不够。

## Acceptance

- [ ] **写侧归属（核心判据）**：临时仓跑一次完整 P3 归档（worktree 模式）⇒ 零手工命令，
      improvement `状态` 自动成终态，且 `improvement-approved.md` 出现对应「已实施」行
- [ ] **清扫器不当作者（反例）**：构造「已归档 + 非终态 + 无账本行」的 fixture，
      只跑 `sweep_implemented_proposals` ⇒ improvement 文件 sha256 **不变**，
      并输出一条可机读的「未登记终态」提示
- [ ] **单一写侧**：`grep -rn "apply_terminal_status" _lib skills` 的调用点从 1 处变 2 处，
      且 `post_archive_cleanup` 侧不得出现第二份写终态实现（`inspect.getsource` 无本地 `def`）
- [ ] **rdd-quick 不回归**：`quick_closeout.sh` 的 `improvement-status` 步仍调同一函数（调用点断言）
- [ ] **存量修复走命令**：`rddf migrate-improvement-status --apply` 后读回该 improvement，
      `状态` 为终态且 `last_feedback_id` / `feedback_status` 两个字段仍在
- [ ] **诊断面（数字一律实施时重测，不得写死）**：`rddf-doctor --category improvement-status` 的
      findings 数 == 重测基线；「已归档但 improvement 非终态」的计数 == 实施前实测 − 1
      （**不得**写「== 0」——那要求改用户数据，与 objective §5 反例冲突）
- [ ] **不升格为阻断**：`improvement-status` 仍不在 `doctor_main.py` 的 `_GATES` 任一表（结构断言）
- [ ] `./test.sh --gates` 绿；`bats` 相关 closeout 用例不回归

## Capabilities

- **MUST**：终态写回只由 `apply_terminal_status` 一处实现；P3 归档与 rdd-quick 收尾共用同一语义。
- **MUST**：归档后账本缺行必须**可见**（诊断），不得静默。
- **MUST NOT**：清扫器/补账器不得改写 improvement 的 `状态` 字段。
- **MUST NOT**：不得为让计数归零而扩豁免、跳过「无账本行」的归档、或改 `TERMINAL_MARKERS` 词表。

## Impact

- 触及：`_lib/post_archive_cleanup.sh` 或 `_lib/archive.sh`（归档成功分支）、
  `_lib/dashboard/__init__.py`（divergence 分类）、对应 bats/pytest 用例。
- 不受影响：`_lib/quick_closeout.sh`（已是正确形态，作参照）、`improvement-approved.md` 的两段语义
  （`_lib/parse_approved.py:3-12`）。
- 风险：本仓 `openspec_tracked=false` ⇒ 归档目录不入 git，**任何用 `git log`/`git show`
  判「归档已发生」的实现恒假**；判定只能靠文件系统存在性。
- 优先级说明：实测样本仅 **1 例 / 456 个归档 change**，故定 P2（机制缺口而非存量腐坏）；
  若后续统计上升应重估。
