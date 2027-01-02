# fix-archive-chain-guardrails Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 归档链上 4 处护栏缺位收口：P2.5 可见合入前置（只读探针 + `needs_manual_merge`）、P3 入口 tasks_done 刷新（传 worktree 权威根、在 `mark_iteration_archived` 之前）、cleanup 只暂存 sweep 自己的改动、归档后 spec 体量门（复用 `_very_long_for`，点名 spec/requirements[N]/字符数）。

**Architecture:** 4 处都挂在既有归档链上，不新增开关、不改 ADR-0061 默认口径：① `phase2_5_review.sh` 复用 `archive_premerge_check` 三态只读探针 → 写 builder handoff；② `archive_gate_check`（两条归档路径共用）入口调 `record_tasks_snapshot(..., tasks_root=authoritative_root(...))`；③ `post_archive_cleanup.sh` 在 sweep 前快照白名单文件、只暂存 sweep 增量（3-way merge 写 index）；④ 新增 `_lib/spec_length_gate.py` 在 `openspec archive` 成功后跑，`archive_change`（tracked/false 两分支）与 `phase3_archive.sh` lightweight 同形调用。

**Tech Stack:** bash（`_lib/archive.sh` / `post_archive_cleanup.sh` / `phase2_5_review.sh` / `phase3_archive.sh`）、Python 3（`_lib/spec_length_gate.py`，复用 `tests/unit/test_spec_requirement_length.py::_very_long_for`）、bats + pytest。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rdd-builder/scripts/phase2_5_review.sh` | P2.5 只读合入探针：调 `archive_premerge_check`（三态）→ rc 1 时输出可复制命令 + 写 handoff `needs_manual_merge*`；rc 2 不写 |
| `_lib/builder_handoff.py` | 新增 `remove_builder_handoff_fields`（合并后清除陈旧 `needs_manual_merge*` 字段） |
| `_lib/archive.sh` | ① `refresh_tasks_snapshot_at_p3` + `archive_gate_check` 入口调用；② `archive_change` 两个分支在 `openspec archive` 成功后调 `spec_length_gate` 并按 rc 返回 9 |
| `_lib/post_archive_cleanup.sh` | sweep 前快照白名单文件（pre-dirty + 内容）；sweep 后 pre-dirty 且未改动 ⇒ 不暂存 + 告警；pre-dirty 且改动 ⇒ 3-way merge 只把 sweep 增量写入 index；冲突 ⇒ 不暂存 + 告警 |
| `skills/rdd-builder/scripts/phase3_archive.sh` | lightweight 分支 `openspec archive` 后调 `spec_length_gate`；rc 1 ⇒ 完成剩余步骤后 exit 9；worktree 分支把 `archive_change` rc 9 → exit 9 |
| `_lib/spec_length_gate.py` | 新增：加载 `tests/unit/test_spec_requirement_length.py`，调 `_very_long_for` 对比 `FROZEN_VERY_LONG`，命中点名 spec id + `requirements[N]` + 当前字符数 + 冻结清单更新指引；CLI 缺失/非 JSON/模块缺失 ⇒ 可见 skip（rc 2） |
| `skills/rdd-builder/SKILL.md` | P3 exit code 表补 9（archived but spec-length gate red）+ P2.5 探针说明 |
| `docs/architecture/gates-and-quality.md` | 门清单补「归档后 spec 体量门」+ P2.5 探针（若该文件列了门清单） |

### Tests

| File | Responsibility |
|---|---|
| `tests/integration/test_phase25_premerge_probe.bats` | AC-1：未合入 ⇒ P2.5 输出含可复制命令 + handoff `needs_manual_merge`；rc 2（非 git）⇒ 不写字段；已合入 ⇒ 不写字段 |
| `tests/integration/test_p3_entry_refreshes_task_snapshot.bats` | AC-3：不跑 P2.5、worktree tasks 7/7 ⇒ `iteration.json` `tasks_done` 7；change 不在 `iteration.json` ⇒ 既有 warning |
| `tests/integration/test_post_archive_cleanup_staging_scope.bats` | AC-4：① 仅他人改 ⇒ 不入索引 + 告警；② 他人改一行 + sweep 改一行 ⇒ 索引只含 sweep 那行；冲突 ⇒ 不暂存 + 告警 |
| `tests/integration/test_post_archive_tracked_false_index_clean.bats` | AC-5：tracked=false 完整 P3 ⇒ 索引干净（真实 `git merge --no-ff` 不被挡）+ 下次人工提交不含他人未提交改动 |
| `tests/unit/test_spec_length_gate.py` | AC-6：命中点名（spec id + requirements[N] + 字符数 + 指引）、pass、CLI 缺失/非 JSON/模块缺失 ⇒ 可见 skip 不静默 pass |
| `tests/integration/test_archive_spec_length_gate.bats` | AC-6/AC-7：worktree 路径与 lightweight 路径各跑：命中 ⇒ exit 9 + 点名 + 归档已落库；重跑 ⇒ 不重复归档；两路径同形 |

---

### Task 1: P2.5 合入可见探针（AC-1）

**Files:**
- Modify: `skills/rdd-builder/scripts/phase2_5_review.sh`（在实现状态输出之后、review-debt 门之前插入探针块）
- Modify: `_lib/builder_handoff.py`（新增 `remove_builder_handoff_fields`）
- Test: `tests/integration/test_phase25_premerge_probe.bats`

- [ ] **Step 1: Write the failing test**

```bash
cat > tests/integration/test_phase25_premerge_probe.bats <<'BATS'
#!/usr/bin/env bats
load ../test_helper

setup() {
  TEST_REPO=$(mktemp -d); cd "$TEST_REPO"
  git init -q -b master; git config user.email t@t.invalid; git config user.name tester
  mkdir -p .rddf/state/builder openspec/changes/c1
  ln -s "$REPO_ROOT/_lib" _lib
  ln -s "$REPO_ROOT/skills" skills
  printf -- '- [x] a\n' > openspec/changes/c1/tasks.md
  cat > .rddf/state/builder/c1.json <<'JSON'
{"schema":"builder-handoff-v1","version":1,"owner":"rdd-builder","change_name":"c1",
 "current_phase":"phase-2","execution_status":"running",
 "execution_mode_decision":{"mode":"lightweight","reason":"fixture"}}
JSON
  git add -A; git commit -q -m fixture
  git checkout -q -b openspec/c1
  echo impl > impl.py; git add impl.py; git commit -q -m "feat: impl"
  git checkout -q master
}

teardown() { cd /; rm -rf "$TEST_REPO"; }

@test "AC-1: unmerged branch at P2.5 prints copyable command and records needs_manual_merge" {
  run env PROJECT_ROOT="$TEST_REPO" bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh" c1 --auto-approve
  [ "$status" -eq 0 ]
  [[ "$output" == *"git -C '$TEST_REPO' merge --no-ff 'openspec/c1'"* ]]
  python3 - <<PY
import json
d=json.load(open("$TEST_REPO/.rddf/state/builder/c1.json"))
assert d.get("needs_manual_merge") is True, d
assert "openspec/c1" in str(d.get("needs_manual_merge_branch")), d
assert "merge --no-ff" in str(d.get("needs_manual_merge_command")), d
PY
}

@test "AC-1: cannot-decide (archive_premerge_check rc=2) does NOT write needs_manual_merge" {
  rm -rf .git   # non-git → archive_premerge_check returns 2
  run env PROJECT_ROOT="$TEST_REPO" bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh" c1 --auto-approve
  [ "$status" -eq 0 ]
  [[ "$output" == *"无法判定"* ]]
  python3 - <<PY
import json
d=json.load(open("$TEST_REPO/.rddf/state/builder/c1.json"))
assert "needs_manual_merge" not in d, d
PY
}

@test "AC-1: merged branch does NOT write needs_manual_merge" {
  git checkout -q master
  git merge -q --no-ff -m "merge c1" openspec/c1
  run env PROJECT_ROOT="$TEST_REPO" bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh" c1 --auto-approve
  [ "$status" -eq 0 ]
  python3 - <<PY
import json
d=json.load(open("$TEST_REPO/.rddf/state/builder/c1.json"))
assert "needs_manual_merge" not in d, d
PY
}
BATS
bats tests/integration/test_phase25_premerge_probe.bats
```

Expected: FAIL（探针未实现 ⇒ 无 merge 命令输出 / 无 handoff 字段）。

- [ ] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_phase25_premerge_probe.bats`
Expected: FAIL — `unmerged branch at P2.5`（output 无 merge 命令；handoff 无字段）。

- [ ] **Step 3: Write minimal implementation**

`_lib/builder_handoff.py` 末尾加：

```python
def remove_builder_handoff_fields(project_root: str, change_name: str, *fields: str) -> dict:
    """Remove partial fields from an existing handoff (FileLock + atomic write)."""
    existing = read_builder_handoff(project_root, change_name)
    if not existing:
        return {}
    changed = False
    for f in fields:
        if f in existing:
            existing.pop(f, None)
            changed = True
    if not changed:
        return existing
    existing.setdefault("schema", "builder-handoff-v1")
    existing.setdefault("version", 1)
    existing.setdefault("owner", "rdd-builder")
    existing.setdefault("change_name", change_name)
    existing["updated_at"] = datetime.now(timezone.utc).isoformat()
    handoff_path = _handoff_path(project_root, change_name)
    handoff_path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(handoff_path) + ".lock", timeout=10):
        atomic_write_json(str(handoff_path), existing)
    return existing
```

`skills/rdd-builder/scripts/phase2_5_review.sh` 在实现状态 python 块之后（`# --- Review-debt gate` 之前）插入只读探针：

```bash
# --- Pre-merge visibility probe (visibility only; ADR-0061 default untouched) ---
# Reuse archive_premerge_check's three states (0 allow / 1 refuse / 2 cannot decide).
# rc==1 → copyable command + handoff needs_manual_merge*; rc==2 → print only, never write.
if [ -f "$PKG_ROOT/_lib/archive.sh" ]; then
    # shellcheck source=/dev/null
    . "$PKG_ROOT/_lib/archive.sh" 2>/dev/null || true
    BRANCH="openspec/$CHANGE_NAME"
    DEFAULT_BRANCH=$(find_default_branch 2>/dev/null || true)
    [ -z "$DEFAULT_BRANCH" ] && DEFAULT_BRANCH="master"
    EXEC_MODE=$(BH="$PROJECT_ROOT/.rddf/state/builder/$CHANGE_NAME.json" python3 - <<'PY' 2>/dev/null || echo worktree
import json, os
try:
    d = json.load(open(os.environ["BH"], encoding="utf-8"))
    print((d.get("execution_mode_decision") or {}).get("mode") or "worktree")
except Exception:
    print("worktree")
PY
)
    WT_PATH=""
    if [ "$EXEC_MODE" = "worktree" ]; then
        WT_PATH=$(wt_path_for_branch "$CHANGE_NAME" 2>/dev/null || true)
        [ -z "$WT_PATH" ] && [ -d "$PROJECT_ROOT/.rddf/wt/$CHANGE_NAME" ] && WT_PATH="$PROJECT_ROOT/.rddf/wt/$CHANGE_NAME"
    fi
    _probe_rc=0
    archive_premerge_check "$PROJECT_ROOT" "$BRANCH" "$DEFAULT_BRANCH" "$WT_PATH" || _probe_rc=$?
    MERGE_CMD="git -C '$PROJECT_ROOT' merge --no-ff '$BRANCH'"
    if [ "$_probe_rc" -eq 1 ]; then
        echo "⚠️  合入前置：'$BRANCH' 尚未合入 '$DEFAULT_BRANCH'（归档时会被拒绝）"
        echo "   可复制命令：$MERGE_CMD"
        PKG_ROOT="$PKG_ROOT" PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" \
          BRANCH="$BRANCH" MERGE_CMD="$MERGE_CMD" python3 - <<'PY' || true
import os, sys
sys.path.insert(0, os.environ["PKG_ROOT"])
from _lib.builder_handoff import update_builder_handoff
update_builder_handoff(
    os.environ["PROJECT_ROOT"], os.environ["CHANGE_NAME"],
    needs_manual_merge=True,
    needs_manual_merge_branch=os.environ["BRANCH"],
    needs_manual_merge_command=os.environ["MERGE_CMD"],
)
PY
    elif [ "$_probe_rc" -eq 2 ]; then
        echo "⚠️  合入前置：无法判定 '$BRANCH' 是否已合入 '$DEFAULT_BRANCH'（不写 needs_manual_merge）"
    else
        PKG_ROOT="$PKG_ROOT" PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" python3 - <<'PY' || true
import os, sys
sys.path.insert(0, os.environ["PKG_ROOT"])
from _lib.builder_handoff import remove_builder_handoff_fields
remove_builder_handoff_fields(
    os.environ["PROJECT_ROOT"], os.environ["CHANGE_NAME"],
    "needs_manual_merge", "needs_manual_merge_branch", "needs_manual_merge_command",
)
PY
    fi
fi
```

- [ ] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_phase25_premerge_probe.bats`
Expected: 3/3 PASS。再跑 `bats tests/integration/test_phase25_noninteractive.bats`（既有用例，status 0，`output` 含 `--auto-approve`）与 `bats tests/integration/test_phase25_shows_implementation_state.bats`。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；聚合 commit 在 P2.5 之后做（`feat(builder): P2.5 pre-merge visibility probe`）。

---

### Task 2: P3 入口 tasks_done 刷新（AC-3）

**Files:**
- Modify: `_lib/archive.sh`（新增 `refresh_tasks_snapshot_at_p3`；`archive_gate_check` 入口调用）
- Test: `tests/integration/test_p3_entry_refreshes_task_snapshot.bats`

- [ ] **Step 1: Write the failing test**

```bash
cat > tests/integration/test_p3_entry_refreshes_task_snapshot.bats <<'BATS'
#!/usr/bin/env bats
load ../test_helper

setup() {
  TEST_REPO=$(mktemp -d); cd "$TEST_REPO"
  git init -q -b master; git config user.email t@t.invalid; git config user.name tester
  mkdir -p .rddf/state/builder openspec/changes/c1 .rddf/state/verifier
  ln -s "$REPO_ROOT/_lib" _lib; ln -s "$REPO_ROOT/skills" skills
  printf '# c1\n' > openspec/changes/c1/proposal.md
  printf -- '- [ ] t1\n- [ ] t2\n- [ ] t3\n- [ ] t4\n- [ ] t5\n- [ ] t6\n- [ ] t7\n' > openspec/changes/c1/tasks.md
  echo '{"execution_mode_decision":{"mode":"worktree"}}' > .rddf/state/builder/c1.json
  git add -A; git commit -q -m fixture
  git worktree add -q -b openspec/c1 "$TEST_REPO/.rddf/wt/c1"
  # worktree tasks 7/7; main repo stays 0/7
  printf -- '- [x] t1\n- [x] t2\n- [x] t3\n- [x] t4\n- [x] t5\n- [x] t6\n- [x] t7\n' > "$TEST_REPO/.rddf/wt/c1/openspec/changes/c1/tasks.md"
  REPO_ROOT="$REPO_ROOT" TEST_REPO="$TEST_REPO" python3 - <<'PY'
import json, os, sys
sys.path.insert(0, os.environ["REPO_ROOT"])
from _lib.iteration import store
data = store.load(os.environ["TEST_REPO"])
data = store.add_or_update_change(data, name="c1", status="in_worktree", tasks_done=0, tasks_total=7)
store.save(os.environ["TEST_REPO"], data)
PY
  git worktree list >/dev/null
}

teardown() {
  cd /
  git -C "$TEST_REPO" worktree remove --force "$TEST_REPO/.rddf/wt/c1" 2>/dev/null || true
  git -C "$TEST_REPO" worktree prune 2>/dev/null || true
  rm -rf "$TEST_REPO"
}

_read() { python3 -c "import json;d=json.load(open('$TEST_REPO/.rddf/state/iteration.json'));c=[x for x in d['changes'] if x['name']=='c1'][0];print(c.get('tasks_done'),c.get('tasks_total'))"; }

@test "AC-3: P3 entry refreshes tasks_done from authoritative worktree root without P2.5" {
  run bash -c "cd '$TEST_REPO' && source '$REPO_ROOT/_lib/archive.sh' && archive_gate_check c1 '$TEST_REPO/.rddf/wt/c1'"
  # gate itself may refuse (no verdict cache) — the refresh must still have happened
  python3 - <<PY
import json
d=json.load(open("$TEST_REPO/.rddf/state/iteration.json"))
c=[x for x in d["changes"] if x["name"]=="c1"][0]
assert c["tasks_done"] == 7, c
PY
}

@test "AC-3: change missing from iteration.json keeps the existing warning" {
  python3 - <<'PY'
import json
p=".rddf/state/iteration.json"
d=json.load(open(p)); d["changes"]=[c for c in d["changes"] if c["name"]!="c1"]
open(p,"w").write(json.dumps(d))
PY
  run bash -c "cd '$TEST_REPO' && source '$REPO_ROOT/_lib/archive.sh' && archive_gate_check c1 '$TEST_REPO/.rddf/wt/c1' 2>&1"
  [[ "$output" == *"not in iteration.json"* ]]
}
BATS
bats tests/integration/test_p3_entry_refreshes_task_snapshot.bats
```

Expected: FAIL（`tasks_done` 恒 0；无 `not in iteration.json` 警告）。

- [ ] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_p3_entry_refreshes_task_snapshot.bats`
Expected: FAIL（第一例 `tasks_done` 0 ≠ 7）。

- [ ] **Step 3: Write minimal implementation**

`_lib/archive.sh` 在 `archive_gate_check` 定义前加：

```bash
# refresh_tasks_snapshot_at_p3 <change_name> [tasks_root]
#   P3 入口的 tasks_done 刷新点（与 P2.5 解耦）：必须传 worktree 权威根，
#   且必须跑在 mark_iteration_archived 之前（writer 对 archived 是 no-op）。
#   fail-open：记账失败不得阻断归档。
refresh_tasks_snapshot_at_p3() {
  local change_name="${1:-}" tasks_root="${2:-}"
  [[ -z "$change_name" ]] && return 0
  [ -z "$tasks_root" ] && tasks_root="$PWD"
  local pkg_root project_root
  pkg_root="$(cd "$_LIB_DIR/.." 2>/dev/null && pwd)"
  project_root=$(cd "$tasks_root" 2>/dev/null && main_repo_root 2>/dev/null || echo "$tasks_root")
  PKG_ROOT="$pkg_root" PROJECT_ROOT="$project_root" CHANGE_NAME="$change_name" python3 - <<'PYEOF' 2>&1 >/dev/null || true
import os, sys
pkg = os.environ.get("PKG_ROOT", "")
for r in (pkg, os.environ.get("PROJECT_ROOT", "")):
    if r and r not in sys.path:
        sys.path.insert(0, r)
try:
    from _lib.worktree_paths import authoritative_root
    from skills._lib.iteration.writer import record_tasks_snapshot
    project_root = os.environ["PROJECT_ROOT"]
    name = os.environ["CHANGE_NAME"]
    root = authoritative_root(project_root, name)
    msg = record_tasks_snapshot(project_root, name, phase="execute", tasks_root=root)
    if msg:
        print(f"  ⚠️  {msg}", file=sys.stderr)
except Exception as e:  # noqa: BLE001 - bookkeeping is fail-open
    print(f"  ⚠️  task snapshot refresh failed: {e}", file=sys.stderr)
PYEOF
  return 0
}
```

并在 `archive_gate_check()` 函数体最前（`local change_name...` 之后、任何 return 之前）：

```bash
  # P3 入口刷新 tasks_done（两条归档路径共用；在 mark_iteration_archived 之前）
  refresh_tasks_snapshot_at_p3 "$change_name" "$tasks_root"
```

⚠ 注意 heredoc 的 `2>&1 >/dev/null` 写法会把 stderr 导向旧 stdout；改为只保留 stderr：`PYEOF` 前用 `python3 - <<'PYEOF' || true`，stdout 保持（warning 走 stderr 即可），不要重定向吞掉 stderr。

- [ ] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_p3_entry_refreshes_task_snapshot.bats`
Expected: 2/2 PASS。再跑 `bats tests/integration/test_archive_gate.bats` 等既有 gate 用例。

- [ ] **Step 5: Defer commit**

---

### Task 3: cleanup 只暂存 sweep 自己的改动（AC-4）

**Files:**
- Modify: `_lib/post_archive_cleanup.sh`
- Test: `tests/integration/test_post_archive_cleanup_staging_scope.bats`

- [ ] **Step 1: Write the failing test**

```bash
cat > tests/integration/test_post_archive_cleanup_staging_scope.bats <<'BATS'
#!/usr/bin/env bats
load ../test_helper

setup() {
  TEST_TMP=$(mktemp -d); cd "$TEST_TMP"
  git init -q -b master; git config user.email t@t.invalid; git config user.name tester
  mkdir -p .rddf/improvements openspec/changes/archive/2026-01-01-demo
  ln -s "$REPO_ROOT/_lib" _lib
  cat > .rddf/improvement-approved.md <<'MD'
# 已批准提案

## 已批准提案

| 提案 | 优先级 | 批准时间 | 批准者 |
|------|--------|----------|--------|
| [demo](.rddf/improvements/demo.md) | P1 | 2026-01-01 | rdd-planner |

## 已实施

| 提案 | 优先级 | 实现时间 | 状态 |
|------|--------|----------|------|
MD
  cat > .rddf/improvement-suggestions.md <<'MD'
# 改进建议

| 提案 | 优先级 | 提出时间 |
|------|--------|----------|
| [old](.rddf/improvements/old.md) | P2 | 2026-01-01 |
| [other](.rddf/improvements/other.md) | P2 | 2026-01-01 |
MD
  printf 'demo\n' > .rddf/improvements/demo.md
  git add -A; git commit -q -m fixture
}

teardown() { cd /; rm -rf "$TEST_TMP"; }

@test "AC-4①: file only modified by another session → not staged + explicit warning" {
  # other session adds a line to suggestions (sweep does not touch it: no ghost rows)
  printf '| [new-session-row](.rddf/improvements/new.md) | P2 | 2026-01-02 |\n' >> .rddf/improvement-suggestions.md
  run bash -c "source '$REPO_ROOT/_lib/post_archive_cleanup.sh'; post_archive_cleanup '$TEST_TMP' demo"
  [ "$status" -eq 0 ]
  [[ "$output" == *".rddf/improvement-suggestions.md"* ]]
  [[ "$output" == *"留待人工处理"* ]]
  # not in index: git diff --cached for that path must be empty
  run git diff --cached --name-only -- .rddf/improvement-suggestions.md
  [ -z "$output" ]
  # other's line is still in worktree only
  grep -q "new-session-row" .rddf/improvement-suggestions.md
  ! git show :.rddf/improvement-suggestions.md 2>/dev/null | grep -q "new-session-row"
}

@test "AC-4②: same file other-session line + sweep line → index carries only the sweep line" {
  # sweep removes the stale row 'old' (already in approved? add old to approved):
  sed -i 's|^| |; s|^ ||' .rddf/improvement-suggestions.md
  printf '\n| [old](.rddf/improvements/old.md) | P2 | 2026-01-01 |\n' >> .rddf/improvement-approved.md
  git add .rddf/improvement-approved.md && git commit -q -m "approved old"
  # other session modifies a line in suggestions (adds 'other-session-line' text)
  sed -i 's|\[other\]|[other-renamed-by-session]|' .rddf/improvement-suggestions.md
  run bash -c "source '$REPO_ROOT/_lib/post_archive_cleanup.sh'; post_archive_cleanup '$TEST_TMP' demo"
  [ "$status" -eq 0 ]
  # index: sweep delta present (old row removed), other's line NOT present
  ! git show :.rddf/improvement-suggestions.md | grep -q "other-renamed-by-session"
  ! git show :.rddf/improvement-suggestions.md | grep -q "\[old\]"
  grep -q "other-renamed-by-session" .rddf/improvement-suggestions.md
}
BATS
bats tests/integration/test_post_archive_cleanup_staging_scope.bats
```

Expected: FAIL（当前实现整份 `git add` ⇒ 他人改动入索引）。

- [ ] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_post_archive_cleanup_staging_scope.bats`
Expected: FAIL（`git diff --cached` 非空 / index 含 `new-session-row`）。

- [ ] **Step 3: Write minimal implementation**

`_lib/post_archive_cleanup.sh`：在 `cd "$project_root"` 之后、任何 sweep 调用之前，记录白名单文件的 pre-sweep 状态 + 内容快照（`mktemp -d`，退出前清理）：

```bash
  # --- pre-sweep snapshot (AC-4): distinguish "sweep changed it" from "already dirty"
  local _pac_pre_dir _pac_pre_dirty=()
  _pac_pre_dir="$(mktemp -d "${BATS_TEST_TMPDIR:-/tmp/opencode}/pac-pre.XXXXXX" 2>/dev/null || mktemp -d)"
  while IFS= read -r _line; do
    _p="${_line:3}"
    [ -z "$_p" ] && continue
    if _matches_prefix "$_p" "${_WHITELIST_MODIFIED_PATTERNS[@]}"; then
      _pac_pre_dirty+=("$_p")
      if [ -f "$project_root/$_p" ]; then
        cp "$project_root/$_p" "$_pac_pre_dir/$(printf '%s' "$_p" | tr '/' '_')" 2>/dev/null || true
      fi
    fi
  done < <(git -C "$project_root" status --porcelain --untracked-files=no 2>/dev/null || true)
```

sweep 之后、`git add` 之前按 pre-dirty 分流：

```bash
  # for each candidate from git status (same XY classification as before):
  #   not pre-dirty  → plain `git add` (unchanged behavior)
  #   pre-dirty + content unchanged from snapshot → skip + warn
  #   pre-dirty + sweep changed it → 3-way merge (index=I / base=P / theirs=Q)
  #     → git merge-file -p; clean ⇒ hash-object -w + update-index --cacheinfo
  #     → conflict/no index blob ⇒ skip + warn
```

（实现落 `_pac_stage_sweep_only <path>` helper：读 `git show :path`、快照文件、当前 worktree 内容，`git merge-file -p` 后 `git hash-object -w --stdin` + `git update-index --cacheinfo 100644,<sha>,<path>`；冲突 rc≠0 ⇒ 打印 `⚠️  未暂存 <path>：含 sweep 前已有改动且无法仅暂存 sweep 增量，留待人工处理` 并返回 0。最后 `rm -rf "$_pac_pre_dir"`。）

- [ ] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_post_archive_cleanup_staging_scope.bats`
Expected: 2/2 PASS。既有 cleanup 用例回归：`bats tests/integration/test_post_archive_cleanup_guard.bats tests/integration/test_post_archive_cleanup_changes.bats tests/integration/test_post_archive_cleanup_changes_e2e.bats tests/integration/test_post_archive_cleanup_hook.bats tests/integration/test_post_archive_proposal_sync.bats tests/integration/test_post_archive_suggestions_sweep.bats`。

- [ ] **Step 5: Defer commit**

---

### Task 4: tracked=false 完整 P3 索引干净 + 下次人工提交不含他人改动（AC-5）

**Files:**
- Modify: （无新增实现，验证 Task 3 的端到端；若失败回 Task 3 修）
- Test: `tests/integration/test_post_archive_tracked_false_index_clean.bats`

- [ ] **Step 1: Write the failing test**

复用 `tests/integration/test_lightweight_branch_and_archive.bats` 的 fixture 套路（openspec CLI stub、project.yaml `openspec_tracked: false`、handoff、verdict cache），再：
- 在 whitelisted 文件 `.rddf/improvement-suggestions.md` 里放他人未提交改动（sweep 不碰它：无 ghost 行）。
- 跑 `phase3_archive.sh demo`（worktree 或 lightweight 均需覆盖，先 lightweight）。
- 断言：① 归档后 `git diff --cached --name-only` 为空（索引干净）+ 在 main 上 `git merge --no-ff openspec/demo` 成功（真实合并一次）；② 失败情形：若实现不修，staged 会含他人改动 ⇒ 合并被挡/断言红。

```bash
cat > tests/integration/test_post_archive_tracked_false_index_clean.bats <<'BATS'
#!/usr/bin/env bats
load ../test_helper
# fixture：见 test_lightweight_branch_and_archive.bats（setup 复制所需最小部分）
# ... setup() 略（见实现步骤 Step 3 内联 fixture）

@test "AC-5: tracked=false full P3 leaves index clean and manual merge succeeds" {
  # setup fixture + other-session dirty whitelisted file
  # run phase3_archive.sh demo
  # assert index clean + git merge --no-ff openspec/demo succeeds
}

@test "AC-5: next human commit does not contain the other session's change" {
  # assert git show <human-commit> does not include the other-session line
}
BATS
```

⚠ 实现步骤 Step 3 里把完整 fixture 内联（按上述清单），先跑确认 FAIL。

- [ ] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_post_archive_tracked_false_index_clean.bats`
Expected: FAIL（他人改动被 `git add` ⇒ 索引脏；`git merge --no-ff` 报 `Your local changes... would be overwritten`）。

- [ ] **Step 3: Write minimal implementation**

（预期 Task 3 的实现已覆盖——无需新代码。若失败：修 `post_archive_cleanup.sh` 使 pre-dirty untouched 文件不入索引。）

- [ ] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_post_archive_tracked_false_index_clean.bats`
Expected: 2/2 PASS。

- [ ] **Step 5: Defer commit**

---

### Task 5: spec 体量门库 + 单测（AC-6 前半）

**Files:**
- Create: `_lib/spec_length_gate.py`
- Test: `tests/unit/test_spec_length_gate.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_spec_length_gate.py
import json, subprocess, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from _lib import spec_length_gate as g

def test_names_spec_requirement_and_char_count(tmp_path, capsys):
    # fixture: openspec/specs/demo/spec.md with one >500 requirement；
    # tests/unit/test_spec_requirement_length.py with FROZEN_VERY_LONG={}；
    # openspec stub outputs validate JSON with very long requirements[0]
    rc = g.run_spec_length_gate(tmp_path)
    out = capsys.readouterr().out
    assert rc == 1
    assert "demo" in out and "requirements[0]" in out and "字符" in out
    assert "FROZEN_VERY_LONG" in out

def test_pass_when_frozen_matches(tmp_path, capsys):
    ... rc == 0

def test_missing_openspec_cli_is_visible_skip(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("PATH", "/nonexistent")
    rc = g.run_spec_length_gate(tmp_path)
    assert rc == 2 and "跳过" in capsys.readouterr().out

def test_non_json_stdout_is_visible_skip(tmp_path, capsys):
    # stub openspec prints "not json"
    rc = g.run_spec_length_gate(tmp_path)
    assert rc == 2 and "跳过" in capsys.readouterr().out
```

Expected: FAIL（模块不存在）。

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_spec_length_gate.py -q`
Expected: FAIL（`ModuleNotFoundError`）。

- [ ] **Step 3: Write minimal implementation**

`_lib/spec_length_gate.py`：
- `run_spec_length_gate(project_root: str | Path, *, change_name: str = "") -> int`
  - 定位项目 `openspec/specs/` 与 `test_spec_requirement_length.py`（顺序：`project_root/tests/unit/...` → `<pkg>/tests/unit/...`；pkg = 本文件上级）。缺任一 ⇒ 打印可见 skip（`⚠️ spec 体量门: 跳过（<原因>）`）返回 2。
  - `shutil.which("openspec")` 缺失 ⇒ 可见 skip rc 2。
  - 用 `importlib.util.spec_from_file_location` 加载测试模块，取 `_very_long_for` + `FROZEN_VERY_LONG` + `_strip_injected`（**不重写解析**）。
  - 调 `_very_long_for(specs_dir)`；异常（含 `pytest.fail` 的 `BaseException` 子类、JSONDecodeError）⇒ 可见 skip rc 2（打印原因）。
  - 对比 `current` 与 `FROZEN_VERY_LONG`：对 `current` 中新增条目逐条打印 `❌ spec 体量门: <spec> <requirements[N]> 当前 <chars> 字符（>500 阈值）` + 指引（更新 `tests/unit/test_spec_requirement_length.py::FROZEN_VERY_LONG` 并说明新增 very long 是否可接受）。
  - 字符数 = 与 openspec 同口径的 requirement 文本长度（对 spec.md 取 `### Requirement:` 块与该 `requirements[N]` 对应，规则见实现注释）。
  - 有新增 ⇒ rc 1；否则 rc 0。
- `if __name__ == "__main__": sys.exit(run_spec_length_gate(sys.argv[1] if len(sys.argv)>1 else "."))`

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_spec_length_gate.py -q`
Expected: 4 passed。

- [ ] **Step 5: Defer commit**

---

### Task 6: spec 体量门接入归档链两条路径 + 退出码语义（AC-6 后半 + AC-7）

**Files:**
- Modify: `_lib/archive.sh`（`archive_change` tracked=false 与 tracked=true 两个分支，`openspec archive` 成功后调门，末尾 rc 1 ⇒ `return 9`）
- Modify: `skills/rdd-builder/scripts/phase3_archive.sh`（worktree `case` 加 `9)`；lightweight `openspec archive` 后调门、末尾 exit 9）
- Modify: `skills/rdd-builder/SKILL.md`（exit code 表 + 门说明）
- Test: `tests/integration/test_archive_spec_length_gate.bats`

- [ ] **Step 1: Write the failing test**

```bash
cat > tests/integration/test_archive_spec_length_gate.bats <<'BATS'
#!/usr/bin/env bats
load ../test_helper
# setup: lightweight fixture (同 test_lightweight_branch_and_archive.bats 最小集)
#   openspec stub: archive 把 change 搬进 archive/2026-01-01-demo 并写一个
#   >500 字符的 openspec/specs/demo/spec.md；validate --all --json 输出
#   {"items":[{"id":"demo","type":"spec","issues":[{"level":"WARNING",
#     "path":"requirements[0]","message":"Requirement text is very long (>500 characters). ..."}]}]}
#   tests/unit/test_spec_requirement_length.py: FROZEN_VERY_LONG = {} （可导入）

@test "AC-6: archive that pushes a requirement over 500 → exit 9 + named + archive already landed" {
  run env PROJECT_ROOT="$TEST_TMP" PATH="$TEST_TMP/bin:$PATH" bash "$REPO_ROOT/skills/rdd-builder/scripts/phase3_archive.sh" demo
  [ "$status" -eq 9 ]
  [[ "$output" == *"demo"* && "$output" == *"requirements[0]"* && "$output" == *"字符"* ]]
  [ -d "openspec/changes/archive/2026-01-01-demo" ]
  python3 -c "import json;d=json.load(open('.rddf/state/iteration.json'));c=[x for x in d['changes'] if x['name']=='demo'][0];assert c['status']=='archived',c"
}

@test "AC-6: re-running P3 on an already archived change does not archive twice" {
  run env PROJECT_ROOT="$TEST_TMP" PATH="$TEST_TMP/bin:$PATH" bash "$REPO_ROOT/skills/rdd-builder/scripts/phase3_archive.sh" demo
  run env PROJECT_ROOT="$TEST_TMP" PATH="$TEST_TMP/bin:$PATH" bash "$REPO_ROOT/skills/rdd-builder/scripts/phase3_archive.sh" demo
  [ "$status" -ne 0 ]
  [ "$(ls -d openspec/changes/archive/*-demo | wc -l)" -eq 1 ]
}

@test "AC-7: worktree path same behaviour (exit 9, archive landed, named)" { ... }
BATS
bats tests/integration/test_archive_spec_length_gate.bats
```

Expected: FAIL（当前退出 0，无点名）。

- [ ] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_archive_spec_length_gate.bats`
Expected: FAIL（status 0 ≠ 9 / 无点名）。

- [ ] **Step 3: Write minimal implementation**

- `_lib/archive.sh` 新增 `spec_length_gate_run <main_root>`：

```bash
spec_length_gate_run() {
  local main_root="${1:-}" pkg_root
  pkg_root="$(cd "$_LIB_DIR/.." 2>/dev/null && pwd)"
  PKG_ROOT="$pkg_root" PROJECT_ROOT="$main_root" python3 - <<'PYEOF' || return 2
import os, sys
sys.path.insert(0, os.environ["PKG_ROOT"])
from _lib.spec_length_gate import run_spec_length_gate
raise SystemExit(run_spec_length_gate(os.environ["PROJECT_ROOT"]))
PYEOF
}
```

- `archive_change` 两分支：`openspec archive` 成功后 `_spec_len_rc=0; spec_length_gate_run "$main_root" || _spec_len_rc=$?`；做完剩余步骤（cleanup / mark_iteration_archived / post_archive_cleanup）后：`[ "$_spec_len_rc" -eq 1 ] && { echo "❌ spec 体量门报红（归档已完成，更新冻结清单后重跑测试）"; return 9; }`。
- `phase3_archive.sh` worktree `case` 加 `9) echo "❌ 归档已完成，但 spec 体量门报红：$CHANGE_NAME" >&2; exit 9 ;;`；lightweight 分支在 `openspec archive` 后记 `_spec_len_rc`，末尾同样 `exit 9`（放在 handoff 更新之后）。
- `skills/rdd-builder/SKILL.md` exit code 表加 `9 (archived but spec-length gate red)`。

- [ ] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_archive_spec_length_gate.bats`
Expected: 3/3 PASS。既有 phase3 委托用例回归：`bats tests/integration/test_phase3_archive_delegation.bats tests/integration/test_lightweight_branch_and_archive.bats`。

- [ ] **Step 5: Defer commit**

---

### Task 7: 文档同步 + 回归门（AC-8）

**Files:**
- Modify: `skills/rdd-builder/SKILL.md`（P2.5 探针 / P3 刷新点 / 体量门 / exit 9）
- Modify: `docs/architecture/gates-and-quality.md`（若列门清单 ⇒ 补 4 项）
- Test: 既有回归套件

- [ ] **Step 1: 更新文档**

在 `skills/rdd-builder/SKILL.md` P2.5 / P3 段写明探针、刷新点、体量门与 exit 9；`docs/architecture/gates-and-quality.md` 补门清单条目。

- [ ] **Step 2: 跑目标测试**

Run: `./test.sh --gates`
Expected: PASS（隔离门 / ruff / mypy strict / doctor structural）。

- [ ] **Step 3: 跑本次相关 bats**

Run: `bats tests/integration/test_phase25_premerge_probe.bats tests/integration/test_p3_entry_refreshes_task_snapshot.bats tests/integration/test_post_archive_cleanup_staging_scope.bats tests/integration/test_post_archive_tracked_false_index_clean.bats tests/integration/test_archive_spec_length_gate.bats tests/integration/test_commit_archive_moves.bats tests/integration/test_archive_amend_guard.bats tests/unit/test_spec_requirement_length.py`
Expected: PASS。

- [ ] **Step 4: 全量回归**

Run: `./test.sh --full --regression`
Expected: ALL PASSED（或仅 `tests/KNOWN_FAILURES.txt` baseline 已知失败）。

- [ ] **Step 5: Defer commit**

---

## 边界与顺序约束（实现时不得违反）

- `needs_manual_merge` 三态消费：`archive_premerge_check` 返回 2 ⇒ **不写**该字段（且不写 false 字段）。
- tasks 刷新必须 `tasks_root=authoritative_root(...)` + 必须在 `mark_iteration_archived` 之前。
- cleanup pre-dirty 快照必须在 sweep **之前**取（顺序错 ⇒ 判据恒 false）。
- 体量门必须在 `openspec archive` 成功后跑，且**不得回滚已发生的归档**（归档目录/iteration 状态保留）。
- 任何既有断言不得删改（只追加）；`tests/unit/test_spec_requirement_length.py` 的阈值/冻结值不动。
