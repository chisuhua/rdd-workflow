---
优先级: P3
来源: 2026-11-30 change `fix-worktree-archive-artifact-integrity` 归档后实测 —— 归档完成的条目在 iteration.json 里仍显示 `tasks_done=0`
阶段: phase-3
分类: quality-gate
类型: fix
状态: 待审查
主题: 归档后 iteration.json 的 tasks_done 仍是立项时的 0（"已存在则不覆盖"）⇒ 已归档条目显示 0/N（实测 382 条 archived 中 78 条同形）
---

**优先级**: P3 | **来源**: change `fix-worktree-archive-artifact-integrity` 归档后实测 | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: 归档后 iteration.json 的 `tasks_done` 仍是立项时的 0 ⇒ 已归档条目显示 0/N

## 架构依据

`_lib/iteration/post_archive.py::sync_iteration_after_archive`（`:224-231`）：

```python
counts = count_tasks_file(tasks_file) if tasks_file else None
if counts is not None:
    done, total = counts
    if "tasks_done" not in existing:      # ← 已存在则不覆盖
        fields["tasks_done"] = done
    if "tasks_total" not in existing:
        fields["tasks_total"] = total
```

代码**已经**从归档目录正确数出了 `(done, total)`（还专门优先读 `tasks.md.archived-snapshot`，
因为归档时 `tasks.md` 会被替换成骨架 —— 见 `:87-91`），但**只在字段不存在时才写入**。

条目在**立项时**就被登记（那时任务还没勾 ⇒ `tasks_done=0, tasks_total=N`）⇒ 归档时的正确计数
被这条「幂等保护」挡掉 ⇒ 归档完成后仍显示 `0/N`。

### 实测（2026-11-30）

- 本 change 归档后：`.rddf/state/iteration.json` 显示 `tasks_done=0, tasks_total=5`，
  而 tasks.md 归档时 **5/5 全勾**（归档门自己读的是 tasks.md，因此门通过、记录失真）；
- 全仓规模：`status=archived` 的条目 **382 条**，其中 **78 条** `tasks_done=0` 而 `tasks_total>0`。

### 影响面

- **功能：无**。`discover_eligible` 只看 `status ∈ {in_worktree, completed}` 与磁盘 tasks.md，
  不读 `tasks_done` ⇒ 归档门、验证队列都不受影响；
- **展示：有**。`rddf status` / dashboard / iteration 视图对已归档条目显示 `0/N` ⇒
  「完成度」列整体失真，长期会让这些数字失去参考价值。

## 范围

**In Scope**：

- 归档同步时**以磁盘计数为准**覆盖 `tasks_done` / `tasks_total`
  （幂等保护应只挡住「重复调用不改值」，而不是「挡住正确值写进去」——
  判据：只有当磁盘计数与现值**不同**且磁盘计数可解析时覆盖，并打印一行改名说明）；
- 或：若坚持「登记值优先」，则补一条 doctor 检测项（archived 且 `tasks_done != tasks_total` ⇒ WARNING）
  并提供一次性修复命令；
- 一并考虑存量 78 条的**批量回填**（可由上述命令完成）。

**Out of Scope**：

- 不改 `tasks_done` 的**语义**（仍表示「已勾任务数」）；
- 不改 `iteration.json` 的单写约定（仍由 `rddf` CLI 写 ⇒ 不手改状态文件）；
- 不动其它字段的幂等保护（`archived_at` / `archive_commit_sha` / `plan_path` 保持「已存在则保留」）。

## 关键场景

1. 归档一个 5/5 全勾的 change ⇒ iteration.json 显示 `5/5`（现状：`0/5`）；
2. 重复跑一次归档同步 ⇒ 值不变（幂等仍成立）；
3. 磁盘上找不到该 change 的归档 tasks 文件 ⇒ 保留现值（不写 0/0）。

## 技术约束

- 覆盖必须**可观测**（打印一行：`tasks_done 0 → 5`），避免静默改状态；
- 计数来源与现有实现一致（优先 `tasks.md.archived-snapshot`）；
- 不得手改 `iteration.json`（单写约定）⇒ 修复走 `rddf` CLI / store API。

## 验收标准

- [ ] **AC1（红→绿）** fixture：登记一个 `tasks_done=0` 的条目 ⇒ 归档 5/5 的 change ⇒
      记录变为 `5/5`；现状红（仍 `0/5`）；
- [ ] **AC2（幂等）** 第二次同步 ⇒ 值不变；
- [ ] **AC3（无归档文件）** 磁盘无该 change 的归档 tasks ⇒ 保留现值；
- [ ] **AC4（存量回填）** 提供一次性回填命令，78 条存量条目可被修正（或明确记录「不修存量」的理由）；
- [ ] **AC5（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）。

## Capabilities

- MUST: iteration.json 里的完成度与磁盘事实一致。
- MUST: 任何覆盖都有可观测记录。
- MUST NOT: 手改 `iteration.json`（保持单写约定）。

## Impact

| 面 | 影响 |
|---|---|
| `_lib/iteration/post_archive.py::sync_iteration_after_archive` | 覆盖语义 |
| `.rddf/state/iteration.json` | 展示失真修正（存量 78 条） |
| 归档门 / 验证队列 | **不受影响**（不读该字段） |
| `rddf status` / dashboard 视图 | 完成度列恢复可信 |
