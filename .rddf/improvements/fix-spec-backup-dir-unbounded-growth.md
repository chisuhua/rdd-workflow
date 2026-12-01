---
优先级: P3
来源: 2026-11-30 change `fix-worktree-archive-artifact-integrity` 实施期登记（critic 第 1 轮 SHOULD_FIX S6）—— 目标 spec 的备份目录无清理策略
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已推迟（2026-12-01 复核：机制已生效、累积量当前为 0；**重估条件** = 累计备份 ≥10 个 change 目录 / 单份达 MB 级 / 出现磁盘占满导致的归档失败）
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

### 2026-12-01 复核：机制已生效，累积尚未开始（原「为什么先不做」的第 3 条已失效）

实测（逐条核实）：

| 事实 | 核实 |
|---|---|
| 备份机制**确实写盘** | 复现 `archive_spec_preflight` 的备份段（`change` 目录在 `openspec/changes/` 时）⇒ 目标 spec 被复制到 `.rddf/state/spec-backup/<change>/<cap>/spec.md` ✅ |
| 本仓 `.rddf/state/spec-backup/` **当前不存在** | 因为备份机制与它的**首次**归档 change 是**同一个 commit**（`55a895bf`，2026-11-30）⇒ 那次归档时备份代码尚未落地 ⇒ 目录为空是**历史一次性状态**，不是机制失效 |
| 备份的**触发条件** | `_lib/archive.sh:1199` `if target.is_file()` ⇒ 仅当 delta 的**目标 capability spec 已存在**才备份（ADDED 新能力不备份）⇒ 增长速率 ≈ 「改既有 capability 的归档次数」，低于「归档总次数」 |
| 清理逻辑 | **全仓无**（`grep spec-backup` 只有写入点 3 处 + 注释）⇒ 确认只增不减 |

⇒ 原「为什么先不做」的第 3 条（"刚引入就加清理 ⇒ 归因困难"）**已失效**：机制已稳定落地一次，
且此后每次归档都会累积。

### 为什么仍然推迟（本次仅登记 · 2026-12-01 更新）

1. 备份是**恢复手段**：删早了，可能正是某次失败归档唯一的还原点；
2. 保留策略属于「审计留存」政策，需要产品侧决定保留期（7 天 / 最近 N 次 / 归档成功即删）；
3. **当前累积量 = 0** ⇒ 没有任何磁盘压力，也没有可复现的存量样本来验证清理规则
   ⇒ 现在实现一条清理规则，只能对着「空目录」写测试，判别力接近零。

**重估条件（触发即重开本稿）**：
- `.rddf/state/spec-backup/` 下累计备份 **≥ 10 个 change 目录**，**或**
- 单份备份体积逼近 MB 级（spec 变大），**或**
- 出现「因磁盘占用导致归档失败」的实例。

### 2026-12-01 复核时同时发现的两处相邻事实（记录，不在本稿范围）

- 本仓 `openspec/specs/` 有 **171** 个 capability，每个 `spec.md` 几 KB ⇒ 单份备份量级是 KB，
  不是 MB ⇒ 上面的「MB 级」触发条件在本仓短期内不会命中（触发条件按**通用**形态写，不针对本仓调参）。
- 备份**位置**在 `.rddf/state/` 下 ⇒ 与「state 由 rddf CLI 单写」的约定一致
  ⇒ 清理动作也**必须**走 `rddf` CLI（不得手删），这是实现时的硬约束。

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
- **清理必须走 `rddf` CLI**（备份在 `.rddf/state/` 下 ⇒ 沿用「state 由 rddf CLI 单写」的约定）
  ⇒ 不得手删状态目录；
- 不在归档的关键路径上做「顺手清理」⇒ 清理独立于 `openspec archive` 成功判定之后的**可失败步骤**。

## 验收标准

- [ ] **AC1（有界）** fixture：连续归档 N 次 ⇒ `spec-backup/` 下的份数不超过规则上限；
- [ ] **AC2（失败保留）** 归档失败后该次备份仍在；
- [ ] **AC3（可观测）** 清理动作输出删除了哪些路径；
- [ ] **AC4（单写约定）** 清理只经 `rddf` CLI 触发，无任何直写 `.rddf/state/` 的路径；
- [ ] **AC5（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）。

## Capabilities

- MUST: 备份目录大小有界，且保留规则明确可查。
- MUST: 失败归档的备份不被清理。
- MUST NOT: 在归档关键路径上引入可能失败的清理动作（清理失败不得让归档失败）。
- MUST NOT: 手改 `.rddf/state/`（清理走 CLI，保持单写约定）。

## Impact

| 面 | 影响 |
|---|---|
| `_lib/archive.sh::archive_spec_preflight`（备份写入点） | 不改 |
| 新增清理步骤（归属：归档后清理 或 `rddf cleanup`） | 新增（走 CLI） |
| `.rddf/state/spec-backup/**` | 从「只增」变为「有界」 |
| `fix-worktree-archive-artifact-integrity` 已交付机制 | 不改 |
