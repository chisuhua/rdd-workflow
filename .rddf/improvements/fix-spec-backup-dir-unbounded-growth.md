---
优先级: P3
来源: 2026-11-30 change `fix-worktree-archive-artifact-integrity` 实施期登记（critic 第 1 轮 SHOULD_FIX S6）—— 目标 spec 的备份目录无清理策略
阶段: phase-3
分类: quality-gate
类型: fix
状态: 待审查
主题: 归档前的目标 spec 备份（`.rddf/state/spec-backup/<change>/<cap>/spec.md`）无清理策略 ⇒ 每次归档留一份，长期只增不减
---

**优先级**: P3 | **来源**: change `fix-worktree-archive-artifact-integrity` 实施期登记 | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: 归档前的目标 spec 备份目录无清理策略，只增不减

## 架构依据

`_lib/archive.sh::archive_spec_preflight`（约 `:1155-1210`）在应用 delta 前把目标 spec 复制到：

```
.rddf/state/spec-backup/<change>/<capability>/spec.md
```

理由充分：`openspec/` 在本仓**未入库**（`git.openspec_tracked=false`）⇒ 没有 `git revert` 兜底，
备份是唯一的恢复手段。

但**没有任何地方回收它**：

- 归档成功后不删（也许想留作审计）；
- 归档失败后不删（这是要留的）；
- 没有 TTL、没有数量上限、没有「同一 capability 只保留最近 N 份」的裁剪。

⇒ `.rddf/state/spec-backup/` 随归档次数**单调增长**。`.rddf/state/` 本身是 gitignored ⇒ 不进版本库，
但它是**本地磁盘占用**；长期跑（本仓已归档 380+ change）会让这个目录变成无人敢删的垃圾堆。

### 为什么先不做（本次仅登记）

1. 备份是**恢复手段**：删早了，可能正是某次失败归档唯一的还原点；
2. 保留策略属于「审计留存」政策，需要产品侧决定保留期（7 天 / 最近 N 次 / 归档成功即删）；
3. 本 change（`fix-worktree-archive-artifact-integrity`）刚引入该备份，立刻给它加清理策略
   ⇒ 清理规则与新机制同时落地，出错时难以区分是谁的问题。

## 范围

**In Scope**：

- 定一条**明确的**留存规则并实现（建议：归档**成功**后保留最近 N 份 / 或按 capability 只留最新一份；
  归档**失败**的一律保留）；
- 规则可配置、有上限、清理动作**可观测**（打印删了什么）；
- 清理只删 `.rddf/state/spec-backup/` 下属路径，不越界。

**Out of Scope**：

- 不删失败归档的备份（那是恢复点）；
- 不把备份目录挪出 `.rddf/state/`（避免与「state 由 rddf CLI 单写」的约定冲突）；
- 不改 `fix-worktree-archive-artifact-integrity` 已交付的备份**位置**与**时机**。

## 关键场景

1. 连续归档 N 个 change ⇒ `spec-backup/` 大小有界（不超过规则给的上限）；
2. 某次归档失败 ⇒ 该次备份**仍在**（可还原）；
3. 清理动作有日志（删了哪些路径、释放了多少）。

## 技术约束

- 清理前必须确认目标 change 已归档成功（读 `iteration.json` 的 status 或归档目录存在）；
- 清理只在本仓自己的路径下进行，禁止路径穿越；
- 不在归档的关键路径上做「顺手清理」⇒ 清理独立于 `openspec archive` 成功判定之后的**可失败步骤**。

## 验收标准

- [ ] **AC1（有界）** fixture：连续归档 N 次 ⇒ `spec-backup/` 下的份数不超过规则上限；
- [ ] **AC2（失败保留）** 归档失败后该次备份仍在；
- [ ] **AC3（可观测）** 清理动作输出删除了哪些路径；
- [ ] **AC4（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）。

## Capabilities

- MUST: 备份目录大小有界，且保留规则明确可查。
- MUST: 失败归档的备份不被清理。
- MUST NOT: 在归档关键路径上引入可能失败的清理动作（清理失败不得让归档失败）。

## Impact

| 面 | 影响 |
|---|---|
| `_lib/archive.sh::archive_spec_preflight`（备份写入点） | 不改 |
| 新增清理步骤（归属：归档后清理 或 `rddf cleanup`） | 新增 |
| `.rddf/state/spec-backup/**` | 从「只增」变为「有界」 |
| `fix-worktree-archive-artifact-integrity` 已交付机制 | 不改 |
