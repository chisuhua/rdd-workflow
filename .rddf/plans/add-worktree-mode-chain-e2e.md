# add-worktree-mode-chain-e2e Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 给 `tests/integration/test_lightweight_branch_and_archive.bats` 补 worktree 模式的 E-1（主路径）/ E-2（拒绝路径）两条连续链路回归锁，把「P2 建树 → worktree 内提交 → P3 merge → 归档」串成一条有证据的链。

**Architecture:** 纯测试提案——不改产品脚本。复用文件内既有 helper（`setup` / `_handoff_worktree` / `_phase2` / `_phase3` / `_write_cache` / `_project_yaml_tracked_false`），新增 `_seed_iteration`；断言只认文件系统与 git 事实。变红演练（实施记录要求）临时改 `_lib/archive.sh` 的两处调用点后**必须回滚**。

**Tech Stack:** bats、真 git、`bin/openspec` stub（fixture 内）、python3（JSON 断言）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| （无） | 本 change 不改产品脚本；演练临时改 `_lib/archive.sh` 后回滚 |

### Tests

| File | Responsibility |
|---|---|
| `tests/integration/test_lightweight_branch_and_archive.bats` | 追加 E-1 / E-2 用例 + `_seed_iteration` helper + setup 的 `pwd -P` 归一 + 头注释一行 |
| `openspec/changes/add-worktree-mode-chain-e2e/design.md` | 链路设计 + 变红演练记录（命令 + 失败断言名） |

## 关键事实（实现前必读，均已实测）

- `_carry_one` 是 **copy**（`cp -p`，phase2_execute.sh:139-164）⇒ 主仓的 `openspec/changes/demo` 在 P2 后**仍在**，P3 可在主仓归档；setup 已提交这些文件 ⇒ worktree（从 HEAD 建）自带同内容副本，carry 走「same content skip」。
- P2 写回（phase2_execute.sh:407-447）：`current_phase=phase-2`、`execution_status=running`、`worktree_path=$EXEC_DIR`（= `$PROJECT_ROOT/.rddf/wt/demo`）、`branch=openspec/demo`；`BRANCH_BASE_SHA` 空 ⇒ **不写** `branch_base_sha`。
- 演练落点：`_lib/archive.sh:1294`（`archive_premerge_check` 调用）、`:1350`（`merge_feature_branch` 调用）。
- `_phase2`/`_phase3` 现有 helper 均注入 `PROJECT_ROOT="$TEST_TMP"` 且非交互（phase2 无 `read -p`）。
- 存储/断言同源：setup 必须把 `TEST_TMP` 归一到 `pwd -P`（否则 P2 写入的 `worktree_path` 与断言侧在 macOS 必不等）。

---

### Task 1: setup 路径归一 + 头注释（约束落地，不改语义）

**Files:**
- Modify: `tests/integration/test_lightweight_branch_and_archive.bats`（setup 第 30 行附近 + 文件头注释）

- [ ] **Step 1: 先跑一遍基线，记录当前用例数**

Run: `bats tests/integration/test_lightweight_branch_and_archive.bats | tail -1`
Expected: `1..N` 全 ok（既有套是绿的基线）

- [ ] **Step 2: 修改 setup 归一 + 头注释**

```bash
    TEST_TMP="$(mktemp -d)"
    TEST_TMP="$(cd "$TEST_TMP" && pwd -P)"   # 存储值与断言值同源（提案技术约束）
    export TEST_TMP
```

头注释末尾追加一行：

```
# Also covers the worktree mode chain (E-1 main path / E-2 unmerged refusal),
# added by add-worktree-mode-chain-e2e — the file locks BOTH execution modes.
```

- [ ] **Step 3: 重跑全文件，确认归一无回归**

Run: `bats tests/integration/test_lightweight_branch_and_archive.bats`
Expected: 全部 ok（用例数不变）

- [ ] **Step 4: 确认 KNOWN_* 未动**

Run: `git diff --stat tests/KNOWN_FAILURES.txt tests/KNOWN_UNEVALUATED.txt`
Expected: 空输出

- [ ] **Step 5: Defer commit**

按仓库约定统一在 archive 阶段提交（本 change 在 worktree 内实施时随实施 commit 一起）。

### Task 2: E-1 主路径回归锁（AC-1 / AC-2 / AC-4）

**Files:**
- Modify: `tests/integration/test_lightweight_branch_and_archive.bats`（新增 `_seed_iteration` + 一条 `@test`）

- [ ] **Step 1: 写 E-1（含 seed helper 与边界留痕注释）**

在 helpers 区追加：

```bash
_seed_iteration() {
    mkdir -p .rddf/state
    cat > .rddf/state/iteration.json <<'JSON'
{"version": 7, "updated_at": "2026-01-01T00:00:00Z", "current_phase": "phase-2",
 "changes": [{"name": "demo", "status": "in_worktree", "phase": "phase-2",
              "category": "general", "priority": "P1", "added_at": "2026-01-01T00:00:00Z",
              "tasks_done": 1, "tasks_total": 1, "roadmap_ref": "seed-marker-xyz"}]}
JSON
}
```

在「e2e: the whole lifecycle」段后追加（AC-6 边界留痕写进注释）：

```bash
# ── worktree e2e（add-worktree-mode-chain-e2e）────────────────────────────
# 边界：本用例不验证 agent 行为（跨仓、默认 skip，见 rdd-workflow-e2e），
# 也不覆盖 cwd=worktree 的根解析（另案：add-worktree-script-smoke-matrix）。
@test "worktree e2e: P2 → worktree commit → P3 merge → archived" {
    local wt="$PROJECT_ROOT/.rddf/wt/demo"
    local wt_before
    wt_before=$(git worktree list --porcelain | grep -c '^worktree ')

    _seed_iteration
    _handoff_worktree
    _phase2
    [ "$status" -eq 0 ]

    # AC-2: P2 写回与实物一致（worktree 模式不写 branch_base_sha，不断言它）
    [ "$(_handoff_field worktree_path)" = "$wt" ]
    [ "$(_handoff_field branch)" = "openspec/demo" ]
    [ "$(_handoff_field execution_status)" = "running" ]
    [ "$(_handoff_field current_phase)" = "phase-2" ]
    [ -d "$wt" ]
    [ "$(git -C "$wt" branch --show-current)" = "openspec/demo" ]

    # execute 的活：在 worktree 内实现并提交
    echo impl > "$wt/impl.py"
    git -C "$wt" add impl.py
    git -C "$wt" commit -q -m "feat(demo): implementation"

    # cache 写主仓（.rddf/state 不进 worktree），锚在分支新 tip
    _write_cache "$(git -C "$wt" rev-parse HEAD)"

    _phase3
    [ "$status" -eq 0 ]

    # 链路结果：主干有实现、树与分支消失、change 入归档
    run git ls-tree --name-only master
    [[ "$output" == *"impl.py"* ]]
    [ ! -d "$wt" ]
    run git branch --list openspec/demo
    [ -z "$output" ]
    [ ! -d openspec/changes/demo ]
    [ -d openspec/changes/archive/2026-01-01-demo ]

    # AC-4: worktree 登记回到测试开始时基线
    local wt_after
    wt_after=$(git worktree list --porcelain | grep -c '^worktree ')
    [ "$wt_after" -eq "$wt_before" ]

    # iteration：archived + 真实 sha + seed 字段存活（update 而非 force 自愈）
    run python3 -c "
import json
c = [x for x in json.load(open('.rddf/state/iteration.json'))['changes'] if x['name'] == 'demo'][0]
print(c['status'], bool(c.get('archive_commit_sha')), c.get('roadmap_ref'))
"
    [[ "$output" == "archived True seed-marker-xyz" ]]
}
```

- [ ] **Step 2: 跑 E-1，确认作为回归锁应为绿**

Run: `bats tests/integration/test_lightweight_branch_and_archive.bats -f "worktree e2e: P2"`
Expected: PASS。若 FAIL ⇒ 这是真实链路缺陷信号：按「实施阶段的新发现」分类（不改产品脚本 = Out of Scope ⇒ findings + 交回），不得改断言凑绿。

- [ ] **Step 3: 检查用例隔离（mktemp + teardown 自清理）**

Run: `bash tests/scripts/check_test_isolation.sh && git worktree list --porcelain | grep -c '^worktree '`
Expected: isolation 通过；本仓 worktree 数不因跑测试而变化（fixture 全部在 $TEST_TMP 里）

- [ ] **Step 4: 跑全文件确认 E-1 与既有用例共存绿**

Run: `bats tests/integration/test_lightweight_branch_and_archive.bats`
Expected: 全部 ok

- [ ] **Step 5: Defer commit**

### Task 3: E-2 拒绝路径（AC-3 / AC-4 后半）

**Files:**
- Modify: `tests/integration/test_lightweight_branch_and_archive.bats`（新增一条 `@test`）

- [ ] **Step 1: 写 E-2**

```bash
@test "worktree e2e: unmerged branch + tracked=false → exit 3, no residue" {
    local wt="$PROJECT_ROOT/.rddf/wt/demo"
    local wt_before head_before
    wt_before=$(git worktree list --porcelain | grep -c '^worktree ')

    _project_yaml_tracked_false   # 已提交（setup 的仓是 tracked 布局）
    _seed_iteration
    head_before=$(git rev-parse master)

    _handoff_worktree
    _phase2
    [ "$status" -eq 0 ]

    echo impl > "$wt/impl.py"
    git -C "$wt" add impl.py
    git -C "$wt" commit -q -m "feat(demo): implementation"

    # 刻意不合入、不写 cache：tracked=false 分支的 premerge 在 AC gate 之前
    _phase3
    [ "$status" -eq 3 ]

    # 全部保留、主仓分毫不动
    [ -d "$wt" ]
    git show-ref --verify --quiet refs/heads/openspec/demo
    [ -d openspec/changes/demo ]
    [ ! -d openspec/changes/archive/2026-01-01-demo ]
    [ "$(git rev-parse master)" = "$head_before" ]
    run python3 -c "
import json
c = [x for x in json.load(open('.rddf/state/iteration.json'))['changes'] if x['name'] == 'demo'][0]
print(c['status'])
"
    [ "$output" = "in_worktree" ]

    # AC-4: 保留的树 = 基线+1，路径恰为预期位置且无第二段 /.rddf/wt/（防嵌套）
    local wt_after kept
    wt_after=$(git worktree list --porcelain | grep -c '^worktree ')
    [ "$wt_after" -eq $((wt_before + 1)) ]
    kept=$(git worktree list --porcelain | grep '^worktree ' | grep "wt/demo")
    [ "${kept#worktree }" = "$wt" ]
    [[ "$kept" != *"/.rddf/wt/"*".rddf/wt/"* ]]
}
```

- [ ] **Step 2: 跑 E-2**

Run: `bats tests/integration/test_lightweight_branch_and_archive.bats -f "worktree e2e: unmerged"`
Expected: PASS。若 FAIL ⇒ 同 Task 2 Step 2 处置（分类交回，不改断言凑绿）。

- [ ] **Step 3: 跑全文件（两条新用例 + 既有全绿）**

Run: `bats tests/integration/test_lightweight_branch_and_archive.bats`
Expected: 全部 ok

- [ ] **Step 4: 隔离门复查**

Run: `bash tests/scripts/check_test_isolation.sh`
Expected: 通过（teardown `rm -rf $TEST_TMP` 带走 fixture worktree，无登记残留）

- [ ] **Step 5: Defer commit**

### Task 4: 变红演练 ×3（实施记录要求，不进 AC）

**Files:**
- Modify: `openspec/changes/add-worktree-mode-chain-e2e/design.md`（新增「实施记录」段）
- Temp: `_lib/archive.sh:1294` / `:1350`（演练后 `git checkout --` 回滚）

- [ ] **Step 1: 演练 A——摘掉 merge，E-1 必须红在实现断言**

```bash
# 临时注释 _lib/archive.sh:1350 的 merge_feature_branch 调用行
bats tests/integration/test_lightweight_branch_and_archive.bats -f "worktree e2e: P2" 
git checkout -- _lib/archive.sh
```
Expected: 红在第 33-34 行 `run git ls-tree --name-only master` + `[[ "$output" == *"impl.py"* ]]`（`bats -j` 输出行号即断言名），**不是**红在退出码。把命令 + 失败断言名 + 关键输出行贴进 design.md「实施记录」。

- [ ] **Step 2: 演练 B——摘掉 premerge，E-2 应先撞 AC gate（rc=7）**

```bash
# 临时注释 _lib/archive.sh:1294 的 archive_premerge_check 调用行
bats tests/integration/test_lightweight_branch_and_archive.bats -f "worktree e2e: unmerged"
git checkout -- _lib/archive.sh
```
Expected: 红在 `[ "$status" -eq 3 ]` 且实测 status=7 —— 证明「无 cache 也能走到拒绝」靠的是 premerge 在 AC gate **之前**，记录时写明这是路径判别力而非演练失败。

- [ ] **Step 3: 演练 C——cache 写进 worktree，E-1 应红在 AC gate**

临时把 E-1 里 `_write_cache` 改成先 `cd "$wt"` 再调用（写入 worktree 的 `.rddf/state/verifier/`）：
```bash
bats tests/integration/test_lightweight_branch_and_archive.bats -f "worktree e2e: P2"
git checkout -- tests/integration/test_lightweight_branch_and_archive.bats 2>/dev/null || true  # 手工改回
```
Expected: 红在 `[ "$status" -eq 0 ]`（_phase3，AC gate 拒绝）。改回后 E-1 恢复绿。⚠ 此步回滚必须用 `git diff` 核对（该行是新写内容，`checkout` 会删掉整个用例 ⇒ 改回后重跑 Step「跑 E-1」确认绿）。

- [ ] **Step 4: 三条演练记录齐全后，跑文件级全绿确认回滚干净**

Run: `bats tests/integration/test_lightweight_branch_and_archive.bats && git diff --stat`
Expected: 全 ok；`_lib/archive.sh` 无 diff

- [ ] **Step 5: Defer commit**

### Task 5: 全量门 + 无新增豁免（AC-5 / AC-6）

**Files:**
- Modify: `openspec/changes/add-worktree-mode-chain-e2e/tasks.md`（勾选）

- [ ] **Step 1: 本文件 + 相邻套件**

Run: `bats tests/integration/test_lightweight_branch_and_archive.bats tests/integration/test_phase2_worktree_creation_fail_closed.bats tests/integration/test_phase3_archives_in_main_repo.bats tests/_lib/test_worktree.bats tests/e2e/script/test_worktree_cwd_scripts.bats`
Expected: 全部 ok

- [ ] **Step 2: 本地门**

Run: `./test.sh --gates`
Expected: 全绿（隔离 / ruff / mypy / doctor structural / markdown drift / ADR shape）

- [ ] **Step 3: KNOWN_* 未增长**

Run: `git diff tests/KNOWN_FAILURES.txt tests/KNOWN_UNEVALUATED.txt`
Expected: 空

- [ ] **Step 4: 提案 Out Scope 边界留痕复核（AC-6）**

Run: `grep -c "不验证 agent 行为\|根解析" tests/integration/test_lightweight_branch_and_archive.bats`
Expected: ≥1（E-1 注释已写）；proposal.md 的 Out Scope 段已含同句（P0 生成自带）

- [ ] **Step 5: Defer commit**

### Task 6: design.md 定稿 + 全量回归 + P2 实施提交

**Files:**
- Modify: `openspec/changes/add-worktree-mode-chain-e2e/design.md`
- Create: `openspec/changes/add-worktree-mode-chain-e2e/.openspec.yaml`（如 P1 后仍缺）

- [ ] **Step 1: design.md 定稿**

含：链路时序（P2 写回字段 → execute commit → cache tip 锚定 → P3 顺序）、carry=copy 事实、演练 A/B/C 记录（Task 4 贴入）、per-root 边界引用（与 add-worktree-script-smoke-matrix 的分工）。

- [ ] **Step 2: `.openspec.yaml`（纯测试 change，显式 skip_specs）**

```yaml
schema: spec-driven
skip_specs: true
goal: Lock the worktree-mode P2 → commit → P3 merge → archive chain with two integration e2e cases.
affected_areas:
  - tests/integration
```

Run: `openspec validate add-worktree-mode-chain-e2e --type change`
Expected: valid（skip_specs INFO 可接受）

- [ ] **Step 3: 全量回归**

Run: `BATS_TIMEOUT=120 BATS_TIMEOUT_RETRY=240 ./test.sh --full --regression`
Expected: 0 新增失败；pytest unit/integration 全绿

- [ ] **Step 4: worktree 内实施 commit（P2 分支上）**

Run: `git add tests/integration/test_lightweight_branch_and_archive.bats .rddf/plans/add-worktree-mode-chain-e2e.md && git commit -m "test(worktree): P2→worktree 提交→P3 merge→归档的连续链路回归锁（E-1/E-2）"`
Expected: commit 成功（commit-gate 绿）

- [ ] **Step 5: 进入 P2.5 review**

Run: `bash skills/rdd-builder/scripts/phase2_5_review.sh add-worktree-mode-chain-e2e`
Expected: 呈现 tasks 完成度并进入 review 选项
