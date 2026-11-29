# fix-worktree-archive-artifact-integrity Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 解除 worktree 模式归档的两个死锁 —— 归档读陈旧 artifacts（面 B）+ 归档门读错根导致「勾完 tasks 仍被拒」（面 C）。

**Architecture:** 权威副本 = **worktree**（被实现、被验证的那一份）；基线 = **P2 carry 时的 per-file sha256**（记进 builder handoff）。
同步只挂在 `archive_change` 的 tracked=false 分支、**`archive_gate_check` 之前** ⇒ 门读主仓副本时已是最新 ⇒ **面 C 一并解决**
（门的 tasks_root 语义不动，verifier cache 的根解析不动）。差异判定用 sha256，四格真值表冲突 **fail-closed 并指名**。
delta 守卫查 **delta 内部**的场景名唯一性（同名替代是合法形态，不查跨副本交集），并在应用 delta 前备份目标 spec。

**Tech Stack:** bash（BATS）、python 3.12（pytest）、openspec 1.14.3、git worktree。

**参考：** `openspec/changes/fix-worktree-archive-artifact-integrity/design.md`（D-1…D-6）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/archive.sh` | 三个新函数：`record_artifact_baseline` / `sync_worktree_artifacts` / `archive_spec_preflight`；`archive_change` 的 tracked=false 分支接入同步与 preflight |
| `skills/rdd-builder/scripts/phase2_execute.sh` | `_carry_artifacts` 之后调用 `record_artifact_baseline` |

### Tests

| File | Responsibility |
|---|---|
| `tests/integration/test_archive_worktree_artifact_sync.bats` | 四格真值表 + 删除语义 + 面 C（门读到完成态）+ delta 守卫 + 备份 |

---

### Task 1: 基线记录（carry 时记 per-file sha256）

**Files:**
- Modify: `_lib/archive.sh`（新增 `record_artifact_baseline`）
- Modify: `skills/rdd-builder/scripts/phase2_execute.sh`（`_carry_artifacts` 之后调用）
- Test: `tests/integration/test_archive_worktree_artifact_sync.bats`

- [ ] **Step 1: 写失败用例**

```bash
@test "record_artifact_baseline records per-file sha256 of the carried artifacts" {
    mkdir -p "$TEST_TMP/openspec/changes/demo" "$TEST_TMP/.rddf/plans"
    printf '# proposal\n' > "$TEST_TMP/openspec/changes/demo/proposal.md"
    printf '## Tasks\n\n- [ ] t\n' > "$TEST_TMP/openspec/changes/demo/tasks.md"
    printf '# plan\n' > "$TEST_TMP/.rddf/plans/demo.md"
    mkdir -p "$TEST_TMP/wt"
    cp -R "$TEST_TMP/openspec/changes/demo" "$TEST_TMP/wt/openspec_changes_demo" 2>/dev/null || true
    run bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && record_artifact_baseline '$TEST_TMP' demo '$TEST_TMP/wt'"
    [ "$status" -eq 0 ]
    [ -f "$TEST_TMP/.rddf/state/builder/demo.json" ]
    run python3 -c "
import json,sys
d=json.load(open('$TEST_TMP/.rddf/state/builder/demo.json'))
b=d.get('artifact_baseline') or {}
assert b, b
assert all(len(v)==64 for v in b.values()), b
"
    [ "$status" -eq 0 ]
}
```

- [ ] **Step 2: 跑它，确认红**

Run: `bats tests/integration/test_archive_worktree_artifact_sync.bats`
Expected: FAIL（`record_artifact_baseline` 不存在）

- [ ] **Step 3: 实现**

`_lib/archive.sh` 新增：

```bash
# --- worktree artifacts: 基线记录 + 归档前同步（面 B）------------------------
# 权威副本 = worktree（被实现、被验证的那一份）；基线 = carry 时刻的 per-file sha256。
# 四格真值表见 design D-3；冲突 fail-closed 并指名到文件。

#: 参与同步的两个相对路径（与 phase2_execute.sh::_carry_artifacts 的清单一致）
_artifact_rel_paths() {
    local change_name="$1"
    printf '%s\n' "openspec/changes/$change_name" ".rddf/plans/$change_name.md"
}

_artifact_sha256() {
    local f="$1"
    [ -f "$f" ] || { echo ""; return; }
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$f" | awk '{print $1}'
    else
        shasum -a 256 "$f" | awk '{print $1}'
    fi
}

# record_artifact_baseline <project_root> <change_name> <exec_dir>
# 把 exec_dir（worktree）里那两个相对路径下的**每个文件**的 sha256 记进 builder handoff。
record_artifact_baseline() {
    local project_root="$1" change_name="$2" exec_dir="$3"
    local rel f sha
    local baseline=""
    baseline="$(python3 - "$project_root" "$change_name" "$exec_dir" <<'PY'
import hashlib, json, os, pathlib, sys
project_root, change_name, exec_dir = sys.argv[1:4]
exec_dir_p = pathlib.Path(exec_dir)
rels = [f"openspec/changes/{change_name}", f".rddf/plans/{change_name}.md"]
out = {}
for rel in rels:
    base = exec_dir_p / rel
    files = []
    if base.is_dir():
        files = [p for p in base.rglob("*") if p.is_file()]
    elif base.is_file():
        files = [base]
    for p in files:
        rel_path = str(p.relative_to(exec_dir_p))
        out[rel_path] = hashlib.sha256(p.read_bytes()).hexdigest()
print(json.dumps(out, ensure_ascii=False, sort_keys=True))
PY
)"
    [ -n "$baseline" ] || return 0
    PROJECT_ROOT="$project_root" CHANGE_NAME="$change_name" BASELINE="$baseline" python3 - <<'PY'
import json, os, sys
sys.path.insert(0, os.environ.get("PROJECT_ROOT") or ".")
from _lib.builder_handoff import update_builder_handoff
update_builder_handoff(
    os.environ["PROJECT_ROOT"], os.environ["CHANGE_NAME"],
    artifact_baseline=json.loads(os.environ["BASELINE"]),
)
print("artifact baseline recorded")
PY
}
```

`phase2_execute.sh` 的 `_carry_artifacts` 之后调用：

```bash
    # 基线：carry 完成后记录每个文件的 sha256（面 B 的四格真值表靠它区分
    # 「主仓被改过」与「worktree 被改过」）。
    if command -v sha256sum >/dev/null 2>&1 || command -v shasum >/dev/null 2>&1; then
        PKG_ROOT="$PKG_ROOT" PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" \
        bash -c 'source "$PKG_ROOT/_lib/archive.sh" 2>/dev/null && record_artifact_baseline "$PROJECT_ROOT" "$CHANGE_NAME" "$EXEC_DIR"' || true
    fi
```

- [ ] **Step 4: 跑它，确认绿**

Run: `bats tests/integration/test_archive_worktree_artifact_sync.bats`
Expected: 该用例 PASS

- [ ] **Step 5: Defer commit**

---

### Task 2: 同步器 + 四格真值表（面 B）

**Files:**
- Modify: `_lib/archive.sh`（新增 `sync_worktree_artifacts`）
- Test: `tests/integration/test_archive_worktree_artifact_sync.bats`

- [ ] **Step 1: 写失败用例（4 格 + 删除语义 + 无差异）**

```bash
# --- 四格真值表 -------------------------------------------------------------
@test "sync: worktree changed + main unchanged => main overwritten" {
    _fixture_change demo
    _baseline demo
    printf 'changed\n' >> "$TEST_TMP/openspec/changes/demo/proposal.md"
    run bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && sync_worktree_artifacts '$TEST_TMP' '$TEST_TMP/wt' demo"
    [ "$status" -eq 0 ]
    grep -q 'changed' "$TEST_TMP/openspec/changes/demo/proposal.md"
}

@test "sync: main changed + worktree unchanged => refuse naming the file" {
    _fixture_change demo
    _baseline demo
    printf 'third-party\n' >> "$TEST_TMP/openspec/changes/demo/proposal.md"
    run bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && sync_worktree_artifacts '$TEST_TMP' '$TEST_TMP/wt' demo"
    [ "$status" -ne 0 ]
    [[ "$output" == *"proposal.md"* ]]
}

@test "sync: both changed => refuse naming the file" {
    _fixture_change demo
    _baseline demo
    printf 'a\n' >> "$TEST_TMP/openspec/changes/demo/proposal.md"
    printf 'b\n' >> "$TEST_TMP/wt/openspec/changes/demo/proposal.md"
    run bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && sync_worktree_artifacts '$TEST_TMP' '$TEST_TMP/wt' demo"
    [ "$status" -ne 0 ]
    [[ "$output" == *"proposal.md"* ]]
}

@test "sync: file deleted in worktree => main copy deleted (deletion semantics)" {
    _fixture_change demo
    _baseline demo
    rm "$TEST_TMP/wt/openspec/changes/demo/tasks.md"
    run bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && sync_worktree_artifacts '$TEST_TMP' '$TEST_TMP/wt' demo"
    [ "$status" -eq 0 ]
    [ ! -f "$TEST_TMP/openspec/changes/demo/tasks.md" ]
}

@test "sync: nothing changed => no write (main copy untouched)" {
    _fixture_change demo
    _baseline demo
    local before; before="$(sha256sum "$TEST_TMP/openspec/changes/demo/proposal.md" | awk '{print $1}')"
    run bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && sync_worktree_artifacts '$TEST_TMP' '$TEST_TMP/wt' demo"
    [ "$status" -eq 0 ]
    [ "$before" = "$(sha256sum "$TEST_TMP/openspec/changes/demo/proposal.md" | awk '{print $1}')" ]
}
```

- [ ] **Step 2: 跑它，确认红**

Expected: 前 4 个红（`sync_worktree_artifacts` 不存在）

- [ ] **Step 3: 实现**

`_lib/archive.sh` 新增 `sync_worktree_artifacts <main_root> <wt_path> <change_name>`：
读 handoff 的 `artifact_baseline` ⇒ 逐文件算 wt/main 的 sha256 ⇒ 按四格真值表决定
「无操作 / 覆盖 / 拒绝并指名」；worktree 侧缺失而基线里有 ⇒ 删除主仓副本。

- [ ] **Step 4: 跑它，确认绿**

Run: `bats tests/integration/test_archive_worktree_artifact_sync.bats`
Expected: 5 个 PASS

- [ ] **Step 5: Defer commit**

---

### Task 3: 接入 `archive_change` + 面 C（门读到最新 tasks）

**Files:**
- Modify: `_lib/archive.sh`（tracked=false 分支：同步 + preflight 在 gate 之前）
- Test: `tests/integration/test_archive_worktree_artifact_sync.bats`

- [ ] **Step 1: 写失败用例**

```bash
@test "worktree mode: tasks checked in the worktree are seen by the gate (面 C)" {
    _fixture_change demo
    _baseline demo
    # worktree 内勾完 tasks；主仓副本仍是陈旧的 0/1
    printf '## Tasks\n\n- [x] task one\n' > "$TEST_TMP/wt/openspec/changes/demo/tasks.md"
    run bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && sync_worktree_artifacts '$TEST_TMP' '$TEST_TMP/wt' demo"
    [ "$status" -eq 0 ]
    grep -q '\[x\]' "$TEST_TMP/openspec/changes/demo/tasks.md"
}
```

- [ ] **Step 2: 跑它，确认红/绿**

Expected: 修复前红（同步器不存在）⇒ 修复后绿

- [ ] **Step 3: 实现**

`_lib/archive.sh::archive_change` 的 tracked=false 分支，在 `archive_gate_check` **之前**：

```bash
    # 面 B/C：先把 worktree 的 artifacts 同步回主仓（权威副本 = worktree）⇒
    # 门随后读主仓副本时已是最新（面 C：勾完 tasks 不再被拒）。
    if [ -n "$wt_path" ] && [ "$wt_path" != "$main_root" ] && [ -d "$wt_path" ]; then
        sync_worktree_artifacts "$main_root" "$wt_path" "$name" || return 1
    fi
```

- [ ] **Step 4: 跑它，确认绿**

- [ ] **Step 5: Defer commit**

---

### Task 4: delta 场景唯一性守卫 + spec 备份

**Files:**
- Modify: `_lib/archive.sh`（新增 `archive_spec_preflight`）
- Test: `tests/integration/test_archive_worktree_artifact_sync.bats`

- [ ] **Step 1: 写失败用例**

```bash
@test "preflight: a delta with a duplicated scenario name is refused and named" {
    mkdir -p "$TEST_TMP/openspec/changes/demo/specs/cap"
    cat > "$TEST_TMP/openspec/changes/demo/specs/cap/spec.md" <<'MD'
## MODIFIED Requirements

### Requirement: some-req

body

#### Scenario: dup

- **WHEN** a
- **THEN** b

#### Scenario: dup

- **WHEN** c
- **THEN** d
MD
    run bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && archive_spec_preflight '$TEST_TMP' demo"
    [ "$status" -ne 0 ]
    [[ "$output" == *"dup"* ]]
}

@test "preflight: the target spec is backed up before the delta is applied" {
    mkdir -p "$TEST_TMP/openspec/specs/cap" "$TEST_TMP/openspec/changes/demo/specs/cap"
    printf '# cap spec\n' > "$TEST_TMP/openspec/specs/cap/spec.md"
    printf '## ADDED Requirements\n\n### Requirement: r\n\nbody\n\n#### Scenario: s\n\n- **WHEN** a\n- **THEN** b\n' \
        > "$TEST_TMP/openspec/changes/demo/specs/cap/spec.md"
    run bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && archive_spec_preflight '$TEST_TMP' demo"
    [ "$status" -eq 0 ]
    [ -f "$TEST_TMP/.rddf/state/spec-backup/demo/cap/spec.md" ]
}
```

- [ ] **Step 2: 跑它，确认红**

- [ ] **Step 3: 实现**

`archive_spec_preflight <main_root> <change_name>`：
1. 遍历 `openspec/changes/<name>/specs/*/spec.md`；对每个 requirement 检查**内部**场景名唯一性 ⇒ 重复则拒绝并指名；
2. 对每个 delta 的目标 capability（目录名）把主 spec 复制到 `.rddf/state/spec-backup/<change>/<cap>/spec.md`。

- [ ] **Step 4: 跑它，确认绿**

- [ ] **Step 5: Defer commit**

---

### Task 5: 门 + 清扫 + 收口

**Files:**
- Modify: `tests/fixtures/proposals_corpus_snapshot.json`

- [ ] **Step 1: 语料快照刷新 + improvement 入库**

- [ ] **Step 2: 跑门**

```bash
./test.sh --gates
openspec validate --all
python3 -m pytest tests/unit/ -q
bats tests/integration/test_archive_gate_tracked_false.bats tests/integration/test_archive_gate.bats
```

- [ ] **Step 3: 全量回归**

```bash
./test.sh --full --regression
```

- [ ] **Step 4: 遗留清扫**

- [ ] **Step 5: 勾选 tasks + 收口 commit**（`openspec/specs/**` 归档后需显式提交）

- [ ] **Step 6: 写验收报告** `.rddf/reviews/fix-worktree-archive-artifact-integrity-verify.md`
