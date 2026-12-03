# fix-archive-artifact-sync-false-conflict Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 `sync_worktree_artifacts` 在「主仓与 worktree 两侧内容逐字节相同」时判为**无分歧**并 no-op 放行，而不是判成冲突中止归档。

**Architecture:** 冲突判定在 `_lib/archive.sh::sync_worktree_artifacts` 内嵌的 python 块里。现状只看「每一侧各自是否偏离 `artifact_baseline`」，**从不比较两侧彼此是否相同** ⇒ 主仓照归档提示 `merge --no-ff` 之后（内容与 worktree 逐字节相同）「两侧都偏离 baseline」恒成立 ⇒ 判冲突 ⇒ exit 1。修法是在四格判定**之前**加一条「两侧 sha 相同 ⇒ 无分歧 ⇒ no-op 放行」的前置（不动既有四格语义，真分歧仍 exit 1）。

**Tech Stack:** bash（`_lib/archive.sh` 内嵌 python3 块）、bats（`tests/integration/`）、openspec（活规范 delta 在 P3 归档时自动应用）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/archive.sh` | `sync_worktree_artifacts` 的四格冲突判定 —— 本 change 唯一的生产代码改动点（加一条「两侧相同 ⇒ 无分歧」前置） |

### Tests

| File | Responsibility |
|---|---|
| `tests/integration/test_archive_artifact_sync_identical.bats` | 新增：假冲突复现门 + 四条对偶门（真分歧仍拒 / 无基线路径不回归 / 单侧语义 / worktree 目录缺失仍 fail-closed） |
| `tests/integration/test_archive_worktree_artifact_sync.bats` | 既有：四格真值表的既有断言 —— **不得回归**（本 change 只放宽「两侧相同」这一格） |

---

### Task 1: 复现门 —— 两侧逐字节相同却判冲突

**Files:**
- Create: `tests/integration/test_archive_artifact_sync_identical.bats`
- Modify: `_lib/archive.sh:1151-1163`（`sync_worktree_artifacts` 内的四格判定循环）

- [x] **Step 1: Write the failing test**

创建 `tests/integration/test_archive_artifact_sync_identical.bats`，内容如下（**逐字照抄**）：

```bash
#!/usr/bin/env bats
# tests/integration/test_archive_artifact_sync_identical.bats
#
# fix-archive-artifact-sync-false-conflict：
# 主仓与 worktree 两侧内容**逐字节相同**时，sync_worktree_artifacts SHALL 判为
# 「无真实分歧」并 no-op 放行（不再因「两侧都偏离 artifact_baseline」而判冲突中止归档）。
#
# 根因：原判定只看「每一侧各自是否偏离 baseline」，从不比较两侧彼此是否相同
# ⇒ 主仓照归档提示 merge 过之后（内容与 worktree 相同）⇒「两侧都偏离 baseline」恒成立 ⇒ exit 1。
#
# 复现序列（AC-1）：P2 后在 worktree 改 artifacts → 主仓 merge（内容变相同）→ 重跑归档。

load ../test_helper

setup() {
    TEST_TMP=$(mktemp -d)
    mkdir -p "$TEST_TMP/openspec/changes/demo" \
             "$TEST_TMP/.rddf/plans" \
             "$TEST_TMP/wt/openspec/changes/demo" \
             "$TEST_TMP/wt/.rddf/plans"
    printf '# proposal\n' > "$TEST_TMP/openspec/changes/demo/proposal.md"
    printf '## Tasks\n\n- [x] task one\n' > "$TEST_TMP/openspec/changes/demo/tasks.md"
    printf '# plan\n' > "$TEST_TMP/.rddf/plans/demo.md"
    cp -R "$TEST_TMP/openspec/changes/demo/." "$TEST_TMP/wt/openspec/changes/demo/"
    cp "$TEST_TMP/.rddf/plans/demo.md" "$TEST_TMP/wt/.rddf/plans/demo.md"
}

teardown() {
    cd /
    rm -rf "$TEST_TMP"
}

_record_baseline() {
    bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && record_artifact_baseline '$TEST_TMP' demo '$TEST_TMP/wt'" >/dev/null
}

_sync() {
    bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && sync_worktree_artifacts '$TEST_TMP' '$TEST_TMP/wt' demo"
}

# AC-1 复现门：worktree 改过 artifacts 后，主仓 merge 到**同一内容** ⇒ 不再判冲突。
@test "AC-1: both sides identical after a merge => no conflict, sync succeeds (no-op)" {
    _record_baseline
    # worktree 侧改动（P2 的 tick）
    printf '## Tasks\n\n- [x] task one\n' > "$TEST_TMP/wt/openspec/changes/demo/tasks.md"
    printf '# plan ticked\n' > "$TEST_TMP/wt/.rddf/plans/demo.md"
    # 主仓 merge 之后：内容与 worktree **逐字节相同**（两侧都偏离 baseline）
    cp "$TEST_TMP/wt/openspec/changes/demo/tasks.md" "$TEST_TMP/openspec/changes/demo/tasks.md"
    cp "$TEST_TMP/wt/.rddf/plans/demo.md" "$TEST_TMP/.rddf/plans/demo.md"

    run _sync
    [ "$status" -eq 0 ]
    [[ "$output" != *"冲突"* ]]
}

# AC-1 的第二形态：两侧都偏离 baseline 且**内容不同** ⇒ 仍须 exit 1（真分歧不被误放行）。
@test "AC-2: both sides changed but DIFFERENT => still refused, naming the file" {
    _record_baseline
    printf 'worktree side\n' >> "$TEST_TMP/wt/openspec/changes/demo/proposal.md"
    printf 'main side\n' >> "$TEST_TMP/openspec/changes/demo/proposal.md"
    run _sync
    [ "$status" -ne 0 ]
    [[ "$output" == *"proposal.md"* ]]
    [[ "$output" == *"冲突"* ]]
}

# AC-3：无 baseline 时仍走「worktree 权威覆盖 + 可见警告」路径（既有 fail-open 不变）。
@test "AC-3: no baseline => worktree wins with a visible warning (unchanged)" {
    printf 'worktree-new\n' >> "$TEST_TMP/wt/openspec/changes/demo/proposal.md"
    run _sync
    [ "$status" -eq 0 ]
    [[ "$output" == *"基线"* ]]
    grep -q 'worktree-new' "$TEST_TMP/openspec/changes/demo/proposal.md"
}

# AC-4 单侧语义：m 存在而 w 缺失（主仓被手改）⇒ 判冲突（**不**被「两侧不同就放行」误伤）。
@test "AC-4: main has a file the worktree lacks => still refused (single-sided divergence)" {
    _record_baseline
    printf 'only-in-main\n' > "$TEST_TMP/openspec/changes/demo/main-only.md"
    run _sync
    [ "$status" -ne 0 ]
    [[ "$output" == *"main-only.md"* ]]
}

# AC-5：worktree 侧 change 目录整体缺失 ⇒ 仍 fail-closed（不批量删除主仓 artifacts）。
@test "AC-5: worktree change dir missing => still fail-closed (no bulk delete)" {
    _record_baseline
    rm -rf "$TEST_TMP/wt/openspec/changes/demo"
    run _sync
    [ "$status" -ne 0 ]
    [ -f "$TEST_TMP/openspec/changes/demo/proposal.md" ]
    [ -f "$TEST_TMP/openspec/changes/demo/tasks.md" ]
}
```

- [x] **Step 2: Run test to verify it fails**

Run:
```bash
bats tests/integration/test_archive_artifact_sync_identical.bats
```
Expected: **至少 AC-1 失败**（输出含 `❌ 归档中止：主仓与 worktree 的 change artifacts 冲突`，`$status` 非 0）；AC-2~AC-5 通过。

- [x] **Step 3: Write minimal implementation**

修改 `_lib/archive.sh`，在 `sync_worktree_artifacts` 内嵌 python 块的判定循环里，把

```python
    main_changed = (m != b) if b else bool(m)
    wt_changed = (w != b) if b else bool(w)
    if wt_changed and main_changed:
```

改为

```python
    main_changed = (m != b) if b else bool(m)
    wt_changed = (w != b) if b else bool(w)
    # 两侧逐字节相同（含两侧同缺）⇒ **无真实分歧** ⇒ no-op 放行。
    # 原判定只看「每一侧各自是否偏离 baseline」，从不比较两侧彼此是否相同
    # ⇒ 主仓照归档提示 merge 过（内容与 worktree 逐字节相同）后「两侧都偏离 baseline」恒成立
    # ⇒ 被误判成冲突并中止归档（流程给出的解锁步骤自己触发了拒绝）。
    # ⚠ 不放宽真分歧：m != w 时仍走下面的四格判定（真冲突仍 exit 1 并点名文件）。
    if m == w:
        continue
    if wt_changed and main_changed:
```

（只加这一条前置，四格语义与「worktree 侧目录缺失 ⇒ fail-closed」的前置分支**都不动**。）

- [x] **Step 4: Run test to verify it passes**

Run:
```bash
bats tests/integration/test_archive_artifact_sync_identical.bats
```
Expected: 5/5 全绿（AC-1 由红转绿；AC-2~AC-5 不变）。

- [x] **Step 5: Run the existing suite to confirm no regression**

Run:
```bash
bats tests/integration/test_archive_worktree_artifact_sync.bats
```
Expected: 全绿（既有四格真值表断言不得回归；特别是「main changed + worktree unchanged ⇒ refuse」与「both changed ⇒ refuse」两条**仍须红**——它们的两侧内容不同，不受新前置影响）。

---

### Task 2: 既有判据的不回归 —— 两侧同缺与「worktree 删、主仓留」

**Files:**
- Modify: `tests/integration/test_archive_artifact_sync_identical.bats`

- [x] **Step 1: Write the failing test**

在 `tests/integration/test_archive_artifact_sync_identical.bats` 末尾追加两条用例（**逐字照抄**）：

```bash
# AC-4 第二形态：两侧**同缺**该文件（baseline 有、两侧都被删）⇒ 无分歧、不报警、不删任何文件。
@test "AC-4b: both sides missing the same baseline file => no divergence, no alarm" {
    _record_baseline
    rm "$TEST_TMP/openspec/changes/demo/tasks.md"
    rm "$TEST_TMP/wt/openspec/changes/demo/tasks.md"
    run _sync
    [ "$status" -eq 0 ]
    [[ "$output" != *"冲突"* ]]
    [ -f "$TEST_TMP/openspec/changes/demo/proposal.md" ]
}

# 真分歧的另一种形态：worktree 删了它、**主仓也改过它** ⇒ 仍须 exit 1。
# ⚠ 只在「主仓也被手改」时才是冲突：主仓**未改**时，worktree 的删除是权威的
# ⇒ 走既有「删除语义」（主仓副本被删除，既有 bats 已钉住，见
# test_archive_worktree_artifact_sync.bats 的 "file deleted in the worktree"）。
@test "AC-2b: worktree deleted it AND main was hand-edited => still refused" {
    _record_baseline
    rm "$TEST_TMP/wt/openspec/changes/demo/tasks.md"
    printf 'hand-edited in main\n' >> "$TEST_TMP/openspec/changes/demo/tasks.md"
    run _sync
    [ "$status" -ne 0 ]
    [[ "$output" == *"tasks.md"* ]]
}
```

- [x] **Step 2: Run test to verify it fails**

Run:
```bash
bats tests/integration/test_archive_artifact_sync_identical.bats
```
Expected: 两条新增用例在 **Step 1 之前**的状态下 AC-4b 会失败（原判定把「两侧同缺」算成「两侧都偏离 baseline」⇒ 冲突）⇒ 这正是要修的第二个形态；AC-2b 在修复后应通过。

> 若 AC-4b 此时已通过（说明 Task 1 的实现已顺带覆盖），在 Step 4 的记录里注明「Task 1 的前置已覆盖该形态，本步仅补断言」，**不得**据此删除该用例。

- [x] **Step 3: Write minimal implementation**

无需改生产代码（Task 1 的 `if m == w: continue` 已覆盖「两侧同缺」）。若 Step 2 显示 AC-4b 仍红，则检查 `sha()` 对缺失路径返回 `""`（`OSError` 分支）且 `main_files` / `wt_files` 都不含该键 ⇒ `m == w == ""` ⇒ 命中前置 ⇒ 放行；若不成立，说明实现里 `m` / `w` 的取值路径与本计划假设不同，**按实际代码修实现，不得改测试判据**。

- [x] **Step 4: Run test to verify it passes**

Run:
```bash
bats tests/integration/test_archive_artifact_sync_identical.bats
```
Expected: 7/7 全绿。

- [x] **Step 5: Run the neighboring archive suites**

Run:
```bash
bats tests/integration/test_archive_worktree_artifact_sync.bats tests/integration/test_archive_gate_tracked_false.bats
```
Expected: 全绿。

---

### Task 3: AC-6 —— `archive_premerge_check` 指引文案与修复后行为的一致性核对

**Files:**
- Modify: `.rddf/plans/fix-archive-artifact-sync-false-conflict.md`（本文件：在「偏离声明」段记录核对结论）

- [x] **Step 1: Write the failing test**

不新增测试（本 Task 是**一致性核对**，AC-6 允许结论为「无需改」）。核对依据是 `_lib/archive.sh::_premerge_refuse` 与 `archive_premerge_check` 的文案：

```bash
grep -n "合入命令\|两步：①\|再合入" _lib/archive.sh
```

- [x] **Step 2: Run the command to collect the guidance text**

Expected: 文案为「两步：① 先提交：git -C '<wt>' add -A && git -C '<wt>' commit -m '...' ② 再合入：git -C '<main>' merge --no-ff '<branch>'」与「合入命令：git -C '<main>' merge --no-ff '<branch>'」。

- [x] **Step 3: Record the conclusion**

把下列结论写进本 plan 文件末尾的「偏离声明」段（**逐字照抄**）：

```
### AC-6 核对结论（无需改文案）

`archive_premerge_check` 的两条指引（「① 先提交 … ② 再合入：`git merge --no-ff`」与「合入命令：
`git merge --no-ff`」）在**修复后**与实际行为一致 —— 它们承诺的路径（主仓 merge ⇒ 主仓副本与
worktree 副本内容相同）现在**不再**触发 `sync_worktree_artifacts` 的冲突中止（AC-1 已证）。
⇒ 文案**不改**。

改动前的错配正是本缺陷的成因：文案让用户 merge（正确动作），而当时的判定把「merge 后的相同」
读成「两侧都偏离 baseline ⇒ 冲突」⇒ **流程给出的解锁步骤自己触发了拒绝**。
```

- [x] **Step 4: Verify the recorded conclusion matches the code**

Run:
```bash
grep -c "AC-6 核对结论" .rddf/plans/fix-archive-artifact-sync-false-conflict.md
```
Expected: `1`。

- [x] **Step 5: Confirm no wording change was made to archive.sh in this Task**

Run:
```bash
git diff --stat -- _lib/archive.sh
```
Expected: 只含 Task 1 的判定前置改动（`+` 行数 = Task 1 Step 3 插入的注释与 `if m == w:` 行），**不含** `_premerge_refuse` / `archive_premerge_check` 区域的改动。

---

### Task 4: 门与回归

**Files:**
- Modify: `openspec/changes/fix-archive-artifact-sync-false-conflict/tasks.md`（勾选框由 P2 收尾时统一更新）

- [x] **Step 1: Run the local gates**

Run:
```bash
./test.sh --gates
```
Expected: `✅ ALL PASSED`。

- [x] **Step 2: Run the regression comparison**

Run:
```bash
bash tests/scripts/report_regression.sh
```
Expected: `新增失败: 0`。

- [x] **Step 3: Run the python unit suite**

Run:
```bash
python3 -m pytest tests/unit -q
```
Expected: 全绿（无新增 failed）。

- [x] **Step 4: Verify the new bats file is picked up by the regression scope**

Run:
```bash
bash tests/scripts/report_regression.sh 2>&1 | grep -c "test_archive_artifact_sync_identical"
```
Expected: `1`（文件在 `tests/integration/*.bats` 作用域内 ⇒ 被评估）。

- [x] **Step 5: Record the gate evidence in the plan**

在「偏离声明」段追加一行：`门：./test.sh --gates ✅ ALL PASSED；report_regression 新增失败 0；pytest tests/unit 全绿。`

---

## 偏离声明（实施期填写）

### AC-6 核对结论（无需改文案）

`archive_premerge_check` 的两条指引（「① 先提交 … ② 再合入：`git merge --no-ff`」与「合入命令：
`git merge --no-ff`」）在**修复后**与实际行为一致 —— 它们承诺的路径（主仓 merge ⇒ 主仓副本与
worktree 副本内容相同）现在**不再**触发 `sync_worktree_artifacts` 的冲突中止（AC-1 已证）。
⇒ 文案**不改**。

改动前的错配正是本缺陷的成因：文案让用户 merge（正确动作），而当时的判定把「merge 后的相同」
读成「两侧都偏离 baseline ⇒ 冲突」⇒ **流程给出的解锁步骤自己触发了拒绝**。

### D-1 **plan 缺陷更正**：AC-2b 的断言写错了形态（实施期发现）

plan 的 Task 2 Step 1 把 AC-2b 写成「worktree 删了它、主仓**未改** ⇒ 仍须 exit 1」。
实施时该用例**如期红**（`status` 为 0），但那是**断言写错**，不是实现缺陷：

- 主仓未改 ⇒ `main_changed=False`、`wt_changed=True` ⇒ 走既有四格的「删除语义」分支
  （worktree 删了 ⇒ 删主仓副本）⇒ **这是仓库既有且被既有 bats 钉住的行为**
  （`test_archive_worktree_artifact_sync.bats` 的 "file deleted in the worktree ⇒ main copy
  deleted (deletion semantics)"）；
- improvement 的 AC-4 原文写的是「`m` 存在而 `w` 缺失（**主仓被手改**）⇒ 判冲突」⇒
  冲突形态要求**主仓也被手改**（`main_changed=True` 且 `wt_changed=True`）。

⇒ 已把 AC-2b 改为「worktree 删了它**且主仓也被手改** ⇒ 仍须 exit 1」（用例注释同时写明
「主仓未改时走删除语义，既有 bats 已钉住」）。**改的是 plan 的断言（plan 写错），
不是实现的判据**；实现未因此放宽任何一格。

### 门与回归证据

`./test.sh --gates` ✅ ALL PASSED；`bash tests/scripts/report_regression.sh` 新增失败 0；
`python3 -m pytest tests/unit -q` 全绿。定向：新 bats 7/7；既有
`test_archive_worktree_artifact_sync.bats` 17/17、`test_archive_gate_tracked_false.bats` 4/4、
`test_archive_gate.bats` 14/14、`test_archive_on_main.bats` 7/7。
