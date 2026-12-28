---
issue_ref: 16
gh_repo: chisuhua/rdd-workflow
---
# close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16

**优先级**: TBD | **来源**: from-issue (chisuhua/rdd-workflow#16)
**issue_ref**: 16
**gh_repo**: chisuhua/rdd-workflow
**类型**: feature
**主题**: [完整多会话支持, 定时循环与事件触发, 提案生成阶段 — 自动跨仓分析]

## 架构依据

_待 brainstorm 填写 (上游 issue: https://github.com/chisuhua/rdd-workflow/issues/16)_

## 范围

- **In Scope**: _待 brainstorm 确认_
- **Out Scope**: _待 brainstorm 确认_

## 关键场景

- GIVEN _待 brainstorm 填写_
  WHEN _
  THEN _

## 技术约束

- MUST _
- MUST NOT _
- SHOULD _

## Why

_待 brainstorm 填写_

## What Changes

- **In Scope**: _待 brainstorm 确认_
- **Out Scope**: _待 brainstorm 确认_

## Capabilities

- MUST _

## Impact

- MUST NOT _

## Acceptance

- [ ] _
- [ ] _
- [ ] _

## 上游 Issue 原文

**title**: close hook 恒 no-op：issue_refs 无写入方 ⇒ 关联 issue 归档后永不被自动关闭

<!-- 引用自 https://github.com/chisuhua/rdd-workflow/issues/16 (2026-12-28) -->

## 现象

上游「issue → 改进提案 → 归档 → 自动关闭 issue」这条闭环（ADR-0027 §6）**在归档那一步断掉**：与 change 关联的 GitHub issue 归档后**永不被自动关闭**。

## 事实链（逐条可核）

1. **close hook 已实现且已接上**（2026-08-24 的 `fix-adr-0027-close-hook-dead-code` 修过「读 pre-move 路径」那个死代码）：
   - `_lib/archive.sh:1589` → `close_issues_for_change_hook "$name" "$main_root" || true`
   - `_lib/archive.sh:1902` → `_lib/close_issues.py:46 close_issues_for_change()`
   - 读 `openspec/changes/<name>/roadmap-meta.yaml` 的 **`issue_refs`**（复数）+ `gh_repo`
     （`_lib/close_issues.py:129 _load_issue_refs`，带 archive 后日期前缀路径兜底）
2. **但 `issue_refs` 没有任何写入方**：
   - `roadmap-meta.yaml` 的**唯一**写入方是 `skills/propose/scripts/propose_change.py`（`:299` 骨架分支 / `:434` 完整分支），两处都只写 `roadmap:` 块 —— `phase / category / priority / change_type / gate_checklist / cross_phase_deps / manual_deps / manual_blocks / …`，**没有 `issue_refs`**。
   - 全仓 `grep -rn "issue_refs"` 只命中**读方**（`_lib/close_issues.py`、`skills/add-improve/scripts/from_issue.py` 的 dedup 扫描）与文档 / 测试。
3. **issue↔提案的关联只存在于 improvement 稿的 frontmatter，且是单数字段**：
   - `skills/add-improve/scripts/from_issue.py:196` 写 `issue_ref: {issue_num}` + `gh_repo: {gh_repo}`（落在 `.rddf/improvements/<name>.md` frontmatter）
   - close hook 读的是 **change 层**的**复数** `issue_refs` —— **字段名不同、层级不同**，中间**没有任何一跳做这个传播**。
4. ⇒ 归档时 `_load_issue_refs` 恒返回 `[]` ⇒ close hook 恒 no-op ⇒ **issue 永不被关闭**。
   ⇒ 这对**所有** issue 驱动的 change 都成立（`add-improve --from-issue` 这条标准路径同样如此），不是某条支线的缺陷。

## 影响

- issue 永久挂 open：上游 `issue-auto-handler` 给它加了 `triage-in-progress` 标签，但**不移除 `auto-reported`** ⇒ 每 6h 的 cron 兜底会反复扫到它（dedup 保证不重复建稿，但 issue 状态永不变）。
- 「提案已实施 ⇒ issue 自动关闭」这条**用户可感知**的闭环缺失：提 issue 的人一直收不到"已解决"的信号。
- 第三方仓更糟：`_load_issue_refs` 的 `gh_repo` 缺省是**硬编码** `chisuhua/rdd-workflow` ⇒ 即使有 `issue_refs`，也会去**错误的仓**尝试 close。

## 建议改法

**a. 补那一跳传播（核心）**

写 `roadmap-meta.yaml` 时，若来源 improvement 的 frontmatter 带 `issue_ref` / `gh_repo` ⇒ 一并写进去。

- 落点：`skills/propose/scripts/propose_change.py`（`roadmap-meta.yaml` 的唯一写入方，两处 write 都要改）。
  该文件 `:299` 附近**已经在读** `.rddf/improvements/<name>.md` 取 `**类型**`（change_type）⇒ 同一处扩展读 `issue_ref` / `gh_repo` 即可。
- ⚠ **字段位置**：`_load_issue_refs` 用的是 `data.get("issue_refs")` / `data.get("gh_repo")` ⇒ 必须是 **yaml 顶层**键（与 `roadmap:` **平级**），写进 `roadmap:` 块里读不到。
- close hook 已有实现 + 权限探测（当前 gh 对目标仓无写权限时降级为「请手工关闭」提示）⇒ 传播一到位即自动闭环。

**b. 标签收敛（次生）**

`tools/issue_auto_handler.py` 处理完把 `auto-reported` **摘掉**（`triage-in-progress` 已加）⇒ issue 不再被 6h cron 反复扫。

## 复现 / 验证口径

- 造一个带 `issue_ref: N` frontmatter 的 `.rddf/improvements/<name>.md` → 用 `add-improve --from-issue N` 或 `propose` 立项 → 检查生成的 `openspec/changes/<name>/roadmap-meta.yaml` **顶层**有没有 `issue_refs` ⇒ 当前必然没有。
- 归档该 change ⇒ 观察 `gh issue view N --repo <target>` 的 state ⇒ 当前必然仍是 OPEN。
- 修完后：同一流程 ⇒ 顶层出现 `issue_refs: [N]` + `gh_repo: <target>` ⇒ 归档后 issue 变 CLOSED（无写权限时给出「请手工关闭」提示）。

## 备注

本 issue 由 `~/.config/opencode` 的 issue→提案通道起草（该通道只补全 CI 已建的占位稿；关联信息落在 improvement 稿 frontmatter 的 `issue_ref` / `gh_repo`）。

