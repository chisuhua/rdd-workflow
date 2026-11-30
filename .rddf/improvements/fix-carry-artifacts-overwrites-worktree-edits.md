---
优先级: P2
来源: 2026-11-30 change `fix-worktree-archive-artifact-integrity` 实施期实测（critic 第 2 轮 SHOULD_FIX S3）—— P2 重跑会静默毁掉 worktree 内的编辑
阶段: phase-3
分类: quality-gate
类型: fix
状态: 待审查
主题: '_carry_artifacts` 无条件覆盖 worktree 同名文件 ⇒ P2 重跑把 worktree 内已改好的 delta/design/tasks 覆盖回主仓的陈旧副本（静默丢失编辑）'
---

**优先级**: P2 | **来源**: change `fix-worktree-archive-artifact-integrity` 实施期实测（critic S3） | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: `_carry_artifacts` 无条件覆盖 worktree 同名文件 ⇒ P2 重跑静默毁掉 worktree 内的编辑

## 架构依据

`skills/rdd-builder/scripts/phase2_execute.sh:98-115` 的 `_carry_artifacts` 把主仓的 change artifacts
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
2. agent 在 **worktree 内**修改 `openspec/changes/<name>/specs/<cap>/spec.md`（或 `design.md` / `tasks.md`）；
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
| ≠ 基线 | == 基线 | **fail-closed**（主仓被第三方改过 ⇒ 指名） |
| ≠ 基线 | ≠ 基线 | **fail-closed**（两侧都动过 ⇒ 指名） |

「worktree ≠ 基线」这个前提**要求** worktree 的内容不被 carry 悄悄改写 ⇒ 若 carry 覆盖了 worktree，
基线与 worktree 的关系就被破坏（worktree 变回基线态 ⇒ 「两侧都没改」⇒ 归档时**不覆盖**主仓 ⇒
worktree 里的真实实现被丢弃）。⇒ **修 carry 的覆盖语义时，必须同时复核基线的时效与幂等**。

## 范围

**In Scope**：

- `_carry_artifacts` 在目标文件**已存在且内容不同**时不静默覆盖：要么跳过并报告，
  要么先备份原文件（`.rddf/state/carry-backup/<change>/…`）再覆盖；
- 报告里点名到文件（与「冲突一律 fail-closed 并指名」的既有约定一致）；
- 回归用例：worktree 内改文件 ⇒ 重跑 carry ⇒ 文件内容**仍在**（或被指名）。

**Out of Scope**：

- 不改 carry 的**方向**（仍是主仓 → worktree 单向搬入；反向同步是
  `fix-worktree-archive-artifact-integrity` 的归档期机制）；
- 不改 `fix-worktree-archive-artifact-integrity` 已交付的四格真值表与基线幂等语义；
- 不引入三方合并工具（成本远大于收益）。

## 关键场景

1. worktree 内改了 delta ⇒ 重跑 P2 ⇒ 该文件内容**未丢**（或被明确指名）；
2. worktree 内**未**改任何文件 ⇒ 重跑 P2 ⇒ 行为与首次一致（无多余告警）；
3. worktree 内新增了主仓没有的文件 ⇒ 重跑 P2 ⇒ 保留（不因 `cp -R` 语义被清掉）。

## 技术约束

- 判定用 sha256 比对（与归档期同步同一判据），不比 mtime；
- 任何覆盖都必须可观测（点名到文件），不得静默；
- 若选择「跳过 + 报告」，不得让 P2 因此失败退出（覆盖不是致命错误，**丢失**才是）。

## 验收标准

- [ ] **AC1（红→绿）** fixture：worktree 内改文件 ⇒ 重跑 `_carry_artifacts` ⇒ 该文件内容仍在
      （或被指名报告）；现状红（内容被覆盖）；
- [ ] **AC2（新增文件）** worktree 内新增主仓没有的文件 ⇒ 重跑后仍在；
- [ ] **AC3（无改动不打扰）** worktree 内无改动 ⇒ 重跑不产生任何告警；
- [ ] **AC4（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）；
      `openspec validate --all` 0 failed。

## Capabilities

- MUST: carry 不得静默丢弃 worktree 内已有内容。
- MUST: 任何覆盖或跳过都要点名到文件。
- MUST NOT: 为让门绿而放宽「冲突指名」的既有约定。

## Impact

| 面 | 影响 |
|---|---|
| `skills/rdd-builder/scripts/phase2_execute.sh::_carry_artifacts` | 覆盖语义 + 报告 |
| `skills/rdd-builder/scripts/phase2_execute.sh`（P2 重跑路径） | 报告落点 |
| `.rddf/state/carry-backup/<change>/…`（可选备份） | 新增目录（若选「备份后覆盖」） |
| `fix-worktree-archive-artifact-integrity` 的基线语义 | **需同步复核**（见「与已修机制的耦合」） |
