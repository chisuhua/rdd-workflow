---
优先级: P2
来源: 2026-11-30 change `fix-worktree-archive-artifact-integrity` 实施期实测（critic 第 2 轮 SHOULD_FIX S3）—— P2 重跑会静默毁掉 worktree 内的编辑
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已实施（2026-11-30）
主题: '_carry_artifacts` 用 `cp -R` 无条件覆盖 worktree 同名文件 ⇒ P2 重跑把 worktree 内的编辑覆盖回主仓陈旧副本；其中 `.rddf/plans/<name>.md` 的 checkbox 必然被毁（完成度回退），delta/design/tasks 同样静默丢失'
---

**优先级**: P2 | **来源**: change `fix-worktree-archive-artifact-integrity` 实施期实测（critic S3） | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: `_carry_artifacts` 无条件覆盖 worktree 同名文件 ⇒ P2 重跑静默毁掉 worktree 内的编辑（**`.rddf/plans/<name>.md` 的 checkbox 必然被毁 ⇒ 完成度回退；delta/design/tasks 同样丢失**）

## 架构依据

`skills/rdd-builder/scripts/phase2_execute.sh` 的 `_carry_artifacts` 把主仓的 change artifacts
**搬进** worktree（单向）：

```bash
if [ -d "$_src" ]; then
    mkdir -p "$_dst"
    cp -R "$_src/." "$_dst/"      # ← 无条件覆盖同名文件
else
    cp -R "$_src" "$_dst"
fi
```

`cp -R` 覆盖同名文件 ⇒ **worktree 内已经改好的内容被主仓副本顶掉**，且**没有任何提示**。

### 失效路径（可复现）

1. P2 首次执行：主仓 → worktree 拷贝 artifacts（此时两边一致）；
2. agent 在 **worktree 内**修改 `.rddf/plans/<name>.md`（勾选 checkbox）、
   `openspec/changes/<name>/specs/<cap>/spec.md`、`design.md` 或 `tasks.md`；
3. P2 因故**重跑**（例如前置检查失败后重试、或续跑同一 change）⇒ `_carry_artifacts` 再执行一次
   ⇒ worktree 内的新内容被主仓那份（未改过的）覆盖 ⇒ **编辑静默丢失**。

实测记录：2026-11-30，change `fix-worktree-archive-artifact-integrity` 的 critic 第 2 轮指出本点；
该 change 只让**基线记录幂等**（已有基线不重记），**没有**修覆盖行为本身。

### 与已修机制的耦合（修本条时必须一起考虑）

`fix-worktree-archive-artifact-integrity` 的四格真值表依赖「P2 carry 时刻」的 per-file sha256 基线：

| 主仓副本 | worktree 副本 | 归档时的动作 |
|---|---|---|
| == 基线 | == 基线 | 无差异 ⇒ 不动 |
| == 基线 | ≠ 基线 | 覆盖主仓（worktree 赢） |
| != 基线 | == 基线 | **fail-closed**（主仓被第三方改过 ⇒ 指名） |
| != 基线 | != 基线 | **fail-closed**（两侧都动过 ⇒ 指名） |

若 carry 覆盖了 worktree，基线与 worktree 的关系就被破坏（worktree 变回基线态 ⇒ 归档时算「两侧都没改」
⇒ worktree 里的真实实现被丢弃）。⇒ 修 carry 时**必须**保证它不改变归档期的三角关系。

**本次改动对基线的硬约束**：`_carry_artifacts` **不刷新、不依赖基线的覆盖决策**（基线只用于归档期
三角判据 + 报告分级）；`record_artifact_baseline` 的幂等语义（非空不重记）**保持不变**。

## 范围

**In Scope**：

- `_carry_artifacts` 改为「**只补齐缺失、绝不覆盖**」：目标文件不存在 ⇒ 拷贝；已存在且内容相同 ⇒ 跳过（不告警）；
  已存在且内容不同 ⇒ **不覆盖 + 点名到 stderr**（覆盖决策与基线无关，无基线时同样安全，消灭 fail-open）；
- 人读信息一律走 **stderr**（stdout 是 P2 的结构化输出契约），点名格式与归档期一致：`- <rel>`；
- 回归用例：目录形态（`openspec/changes/<name>/` 下的 delta）与单文件形态（`.rddf/plans/<name>.md`
  的 checkbox）各一条；「无改动不打扰」一条；「主仓被改过而 worktree 干净（M≠B & W==B）⇒ 不覆盖 + 点名」一条。

**Out of Scope**：

- 不改 carry 的**方向**（仍是主仓 → worktree 单向搬入；反向同步是归档期机制）；
- 不改 `fix-worktree-archive-artifact-integrity` 已交付的四格真值表与 `record_artifact_baseline` 幂等语义；
- **不引入备份目录**（`.rddf/state/carry-backup/` 只写不读、无清理、无恢复入口 ⇒ 是负担不是保险）；
- **不改 lightweight 路径**（`_carry_artifacts` 只在两个 worktree 分支被调用，lightweight 下 `src==dst`
  guard 命中即 `continue`；不要为它新增分支）；
- 不引入配置开关（`CARRY_OVERWRITE` 等）与三方合并工具。

## 报告契约（可机判）

- 只写 **stderr**；不得写入 stdout（下游按 stdout 解析 P2 结果）。
- 每个被 skip（已存在且不同）的文件点名一行：`- <相对 PROJECT_ROOT 的路径>`。
- 未冲突的文件**不得**出现在输出里（负向断言：不能靠「把所有文件名打印一遍」蒙过）。
- P2 仍 `exit 0`（覆盖不是致命错误，**丢失**才是）；stdout 仍含 `Phase 2 worktree setup complete`。

## 关键场景

1. worktree 内改了 delta / plan checkbox ⇒ 重跑 P2 ⇒ 该文件内容**未丢**（在 stderr 被点名）；
2. worktree 内**未**改任何文件 ⇒ 重跑 P2 ⇒ 无 `⚠️`/`❌`（`ℹ️ 基线已存在…` 属既有信息，不算告警）；
3. worktree 内新增了主仓没有的文件 ⇒ 重跑 P2 ⇒ 保留（carry 只遍历源侧文件，不删不碰 dst 独有文件）；
4. 主仓被第三方改过、worktree 保持基线（M≠B & W==B）⇒ 重跑 P2 ⇒ **不**用主仓覆盖 worktree，点名到文件
   （归档期仍能按四格 fail-closed，行为不被 carry 提前改写）。

## 技术约束

- 判定用逐字节比较（`cmp -s`，等价于 sha256 比对、与归档期同一判据），不比 mtime；
- 任何覆盖或跳过都要可观测（点名到文件），不得静默；
- 「跳过 + 报告」不得让 P2 因此失败退出；
- 边界处置：符号链接不炸即可（`find -type f` 会 follow，落一条不炸用例）；空目录按 per-file 判定
  （不专门建空目录）；源/目标形态冲突（一侧文件一侧目录）⇒ 点名报告，不 `exit 3`；carry 仍是单进程假设
  （不加锁，注释标注）。

## 验收标准

- [x] **AC1（目录形态，红→绿）** fixture：worktree 内改 `openspec/changes/<name>/specs/<cap>/spec.md`
      ⇒ 重跑 `_carry_artifacts` ⇒ 该文件内容仍在，且其相对路径出现在 stderr；现状红（被覆盖）；
- [x] **AC2（单文件形态，红→绿，最高价值）** fixture：worktree 内 `sed` 把 `.rddf/plans/<name>.md` 的
      checkbox 勾成 `[x]` ⇒ 重跑 P2 ⇒ 仍是 `[x]`（完成度不回退），且文件名出现在 stderr；现状红；
- [x] **AC3（无改动不打扰）** worktree 内无改动 ⇒ 重跑 ⇒ stderr 无 `P2 carry` 告警（既有的
      `ℹ️ 基线已存在…` 与 build hint 的 `⚠️` 不算），`exit 0`，且 `artifact_baseline` JSON 前后完全一致
      （锁死「本次不刷新基线」）；
- [x] **AC4（M≠B & W==B）** 主仓改、worktree 不动 ⇒ 重跑 ⇒ worktree 内容**不变**（不被主仓覆盖），点名到文件；
- [x] **AC5（新增文件，回归保护 · 现状已绿）** worktree 内新增主仓没有的文件 ⇒ 重跑后仍在；
- [x] **AC6（负向断言）** 干净重跑时，未冲突文件的相对路径**不**出现在 stderr；
- [x] **AC7（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）；`openspec validate --all` 0 failed。

## Capabilities

- MUST: carry 不得静默丢弃 worktree 内已有内容（只补齐缺失，不覆盖不同内容）。
- MUST: 任何覆盖或跳过都要点名到文件，且只写 stderr。
- MUST: 本次改动不刷新 artifact_baseline（保持归档期三角判据的输入前提）。
- MUST NOT: 为让门绿而放宽「冲突指名」的既有约定。
- MUST NOT: 引入备份目录 / 配置开关 / 改动 lightweight 路径。

## Impact

| 面 | 影响 |
|---|---|
| `skills/rdd-builder/scripts/phase2_execute.sh::_carry_artifacts` | 覆盖语义 → 只补齐；注释升级为可重入契约 |
| `skills/rdd-builder/scripts/phase2_execute.sh`（P2 重跑路径） | stderr 报告落点 |
| `fix-worktree-archive-artifact-integrity` 的基线语义 | **不刷新、不依赖**（归档期四格不变） |

## 审稿记录（metis 2026-11-30，1 轮）

采纳（逐条）：
- **P0-1** 用「只补齐缺失、永不覆盖已存在且不同」方案，明确否掉 carry-backup（只写不读的目录是负担）⇒ 已写入 Scope/AC1/AC2。
- **P0-2** 输出契约写死：仅 stderr、复用 `- <rel>` 格式、负向断言防「全打印蒙测」⇒ 新增「报告契约（可机判）」段。
- **P0-3** AC1 拆成目录形态 + 单文件形态（plan checkbox 标为最高价值）⇒ 主题行与 AC1/AC2。
- **P0-4** 补 M≠B & W==B 用例与条款（carry 只观测、不改变归档期三角）⇒ AC4 + 关键场景 4。
- **P1-1** 基线不对称规则显式化 + 「本次不刷新基线」⇒ 架构依据段 + AC3 断言基线 JSON 不变。
- **P1-2** AC2 旧「新增文件」改性质为回归保护（现状已绿）⇒ AC5。
- **P1-3** 符号链接 / 空目录 / 形态冲突处置 ⇒ 技术约束段。
- **P2-1** 不改 lightweight（函数不被调用）⇒ Out of Scope。
- **P2-2** 注释升级为「可重入/幂等契约」⇒ 实现要求。

## 实施记录（2026-11-30）

- `skills/rdd-builder/scripts/phase2_execute.sh`：新增 `_carry_one`，`_carry_artifacts` 改为「只补齐缺失、
  不覆盖已存在且不同」；冲突只写 stderr 点名；注释升级为可重入契约。覆盖决策不读基线 ⇒ 无基线也不 fail-open，
  且不刷新 `artifact_baseline`（归档期四格输入不变）。
- `tests/integration/test_phase2_carry_artifacts.bats`（新增 6 用例）：AC1/AC2/AC4 **实测红→绿**（对 HEAD
  版本复跑得 not ok，对新实现得 ok）；AC3/AC5/AC6 回归保护。
- 语料快照随 improvement 改动刷新（`tests/fixtures/proposals_corpus_snapshot.json`）。
- 门：`./test.sh --gates` ✅ / `--quick` ✅ / `--full --regression` 全绿（已知失败 4、新增失败 0）；
  `openspec validate --all` 170 passed 0 failed。
