---
优先级: P1
来源: 2026-11-30 change `fix-worktree-archive-artifact-integrity` 实施期登记 —— P2 主 worktree 分支在 `git worktree add` 失败时回落主仓执行，却仍把执行模式记为 worktree
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已落地（2026-11-30 · 用户直接指令执行 · 未走 openspec change：P2 主 worktree 分支建树失败由「回落主仓继续」改为 **fail-closed**（exit 3 + 指名分支 + 给出解除办法），与降级分支的既有约束对齐）
主题: P2 主 worktree 分支建树失败时回落主仓继续执行，handoff 仍声称 worktree 模式 ⇒ 实现位置与记录不一致（语义失真）
---

**优先级**: P1 | **来源**: change `fix-worktree-archive-artifact-integrity` 实施期登记 | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: P2 主 worktree 分支建树失败时回落主仓执行，handoff 仍声称 worktree 模式

## 架构依据

`skills/rdd-builder/scripts/phase2_execute.sh:160-180`（主 worktree 分支）：

```bash
if [ ! -d "$WT_PATH" ]; then
    _p2_prereq_check
    git worktree add "$WT_PATH" -b "$BRANCH" 2>/dev/null || {
        echo "worktree creation failed at $WT_PATH (branch may already exist)" >&2
        WT_PATH="$PROJECT_ROOT"  # fallback to main repo      ← :166
    }
fi
EXEC_DIR="$WT_PATH"          # ⇒ 实际在主仓执行
_carry_artifacts             # ⇒ 主仓 → 主仓（自我拷贝，被 :104 的同址判断跳过）
record_artifact_baseline …   # ⇒ 基线记的是主仓自己的内容
```

⇒ **实现实际发生在主仓**，但 builder handoff 仍写 `execution_mode = worktree`、
`worktree_path = <PROJECT_ROOT>`（主仓路径本身）。

### 为什么这比「直接失败」更糟

**降级分支（lightweight → worktree 失败）明确禁止这种形态**（同文件 `:255-275`）：
建树失败 ⇒ `exit 3`，并明确写道「a worktree that cannot be created must not silently degrade
into 'run in the main repo', because the handoff would then claim a mode that the execution does not use」。

⇒ 同一条约束在**降级路径**上被强制，在**主路径**上被违反。

### 后果

1. **记录失真**：handoff / iteration 里写着「在 worktree 里实现」，实际改动落在主仓工作区
   ⇒ 任何依赖「worktree 是权威副本」的机制（`fix-worktree-archive-artifact-integrity` 的
   归档前同步、四格真值表）都会按错误前提工作；
2. **脏工作区**：实现直接落在主仓 ⇒ 与其它 change 的改动混在一起，`git status` 无法区分归属；
3. **分支语义**：实现内容落在主仓分支上，而 handoff 声称分支 `openspec/<name>` 是实现载体
   ⇒ 归档时的「分支有本 change 的提交」检查与实际不符。

## 范围

**In Scope**：

- 主 worktree 分支的建树失败处置改为**与降级分支一致**：**fail-closed**（`exit 3` + 指名原因
  + 提示如何解除：删/改残留分支），**不**回落主仓继续；
- 或：若产品决定保留回落，则必须**同步改写** handoff（`execution_mode` / `worktree_path` /
  `EXEC_MODE_REASON`）并让下游（归档期同步 / iteration）能识别「实际在主仓」——
  两条路线**必须择一**，不得各改一半。

**Out of Scope**：

- 不改 lightweight → worktree 的降级判定本身（已 fail-closed）；
- 不改 `fix-worktree-archive-artifact-integrity` 的归档期同步机制；
- 不动 `_carry_artifacts` 的搬运方向。

## 关键场景

1. `openspec/<name>` 分支已被占用 ⇒ 建树失败 ⇒ **中止**（现状：静默回落主仓继续）；
2. 建树失败后 handoff 不得声称 worktree 模式（无论走哪条路线）；
3. 正常路径不受影响（worktree 建起来 ⇒ 行为不变）。

## 技术约束

- 失败必须**可诊断**：指名失败原因（分支已存在 / 路径占用 / git 错误）与解除办法；
- 与降级分支的失败语义保持一致（同一条约束不得两套实现）；
- 任何残留分支的清理提示要给具体命令。

## 验收标准

- [ ] **AC1（红→绿）** fixture：预先占用 `openspec/<name>` 分支 ⇒ 跑 P2 ⇒ **非零退出**且
      输出指名原因；现状红（静默回落并继续）；
- [ ] **AC2（无失真）** 失败后 handoff 不得声称 worktree 模式（或该 change 根本没有 handoff）；
- [ ] **AC3（正常路径不回归）** 未占用分支时 P2 行为不变；
- [ ] **AC4（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）。

## Capabilities

- MUST: 执行位置与执行模式的记录**一致**。
- MUST: 建树失败必须 fail-closed（与降级分支同一条约束）。
- MUST NOT: 静默降级到「在主仓里跑但记录说是 worktree」。

## Impact

| 面 | 影响 |
|---|---|
| `skills/rdd-builder/scripts/phase2_execute.sh:160-180` | 失败处置改为 fail-closed |
| `skills/rdd-builder/scripts/phase2_execute.sh`（降级分支） | 参照实现（已 fail-closed） |
| builder handoff / iteration 记录 | 不再出现失真条目 |
| `fix-worktree-archive-artifact-integrity` 的归档期同步 | 前提更可靠（不再依赖失真记录） |

## 实施记录（2026-11-30 · 用户直接指令执行 · 未走 openspec change）

| AC | 判定 | 证据 |
|---|---|---|
| AC1（红→绿） | **pass** | `bats tests/integration/test_phase2_worktree_creation_fail_closed.bats` ⇒ 3/3 绿。**变异**：把 fail-closed 临时退回旧的回落逻辑 ⇒ 前 2 条**变红**（判别力已验证），随后按 sha 校验恢复原文件 |
| AC2（无失真） | **pass** | 同一用例断言：中止后**没有**建出 worktree（`.rddf/wt/add-x` 不存在）、artifacts 没被搬进主仓、handoff 的 `execution_mode_decision.mode` 仍是 `worktree`（没有被伪装成「已在主仓执行」） |
| AC3（正常路径不回归） | **pass** | 同一文件第 3 条：分支名可用时 P2 照旧建出 worktree 且分支为 `openspec/add-x` |
| AC4（门） | **pass** | `./test.sh --full --regression` ⇒ 新增失败 0 |

**改法**（`skills/rdd-builder/scripts/phase2_execute.sh` 的主 worktree 分支）：

```bash
git worktree add "$WT_PATH" -b "$BRANCH" 2>/dev/null || {
    echo "❌ P2 中止：无法在 '$WT_PATH' 创建 worktree（分支 '$BRANCH' 可能已被占用或指向其它提交）" >&2
    echo "   请先删除或改名残留分支 '$BRANCH'，然后重跑 P2。" >&2
    echo "   （不回落主仓：handoff 声称的 worktree 模式必须与实际执行位置一致）" >&2
    exit 3
}
```

**为什么 exit 3 而不是别的码**：与降级分支（`lightweight → worktree` 建树失败）**同码同语义** ——
两者都是「前置条件不满足 ⇒ 需要人工解除残留分支」，调用方（`rdd-builder` P2 / skill 编排）
按同一分支处理。

**注意（与本次实施相关的一处耦合）**：`phase2_execute.sh` 的**降级分支**本来就 fail-closed，
且 `tests/integration/test_lightweight_branch_and_archive.bats` 里已有用例
「an existing branch pointing elsewhere fails closed to worktree」⇒ 本次把主分支对齐到同一行为，
**没有**新增语义类别。
