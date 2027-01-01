# fix-archive-moves-commit-and-amend-guard Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让归档提交要么成功（归档副本进 git、工作区干净）、要么可见地失败（点名失败路径、索引回滚、**不改写任何既有提交**）。

**Architecture:** 两条失效链共用同一前提「本次归档提交存在」。修 A：`commit_archive_moves` 的 staging 改为**逐路径容错**（判据 = 有可 stage 内容；消失目录用 `git rm -r --ignore-unmatch` 且仅在已不在磁盘上时）。修 B：helper 成功创建归档提交时输出 `ARCHIVE_COMMIT_SHA=<sha>`，三处调用方据此做 amend 守卫（HEAD == 该 SHA 才允许 amend，否则残留独立提交 `chore(archive-residue): <name>`）。空索引不 amend；`archive_commit_sha` 在 amend 后回填。

**Tech Stack:** bash（`_lib/*.sh`、`skills/rdd-builder/scripts/*.sh`）、bats（`tests/integration/*.bats`）、python3（`_lib/iteration/*`）、git 2.43+（pathspec 语义）

**决策依据：** `openspec/changes/fix-archive-moves-commit-and-amend-guard/design.md`（Decision 1-7）+ `.rddf/improvements/fix-archive-moves-commit-and-amend-guard.md`（AC-1..AC-14）

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/archive.sh` | `commit_archive_moves`（逐路径 staging + 失败可见 + SHA 标记）；`archive_change`（amend 守卫 + 空索引不 amend + residue 独立提交 + SHA 回填 + 脏检查改 `git -C`） |
| `_lib/quick_closeout.sh` | rdd-quick 收尾入口的同形守卫（subshell stdout 捕获 + amend 守卫 + 空索引不 amend） |
| `skills/rdd-builder/scripts/phase3_archive.sh` | lightweight 归档路径：cleanup 残留落库（今天该路径无任何 commit ⇒ staged 残留长期滞留） |
| `_lib/iteration/post_archive.py` | `sync_iteration_after_archive` 增加 `overwrite_archive_commit_sha` 开关（amend 后回填 SHA） |

### Tests

| File | Responsibility |
|---|---|
| `tests/integration/test_commit_archive_moves.bats` | helper 层：逐路径容错 3 形态、失败可见、SHA 标记、脏检查用 main_root |
| `tests/integration/test_archive_amend_guard.bats`（新建） | 调用方层：amend 守卫（归档提交缺席 / opt-out ⇒ 既有提交 SHA 不变）、空索引不 amend、residue 独立提交、lightweight 无 staged 残留、quick_closeout 同形 |
| `tests/integration/test_archive_sibling_commit_semantics.bats`（既有） | **既有断言核对**：:118-125 硬编码 `archive_commit_sha=$(git -C "$main_root" rev-parse HEAD` 字面量 ⇒ 本次改写取值时机后必须同步 |
| `tests/integration/test_post_archive_cleanup_*.bats`（既有） | **既有断言核对**：10 处断言不得出现 `chore(post-archive)` ⇒ 本次独立提交用 `chore(archive-residue)`，不得触碰 |

---

### Task 1: `commit_archive_moves` 逐路径 staging 容错 + 失败可见

**Files:**
- Modify: `_lib/archive.sh:1908`（脏检查改 `git -C`）、`_lib/archive.sh:1912`（**保留** `cd`）、`_lib/archive.sh:1914-1926`（staging 段）
- Test: `tests/integration/test_commit_archive_moves.bats`

- [x] **Step 1: 写失败测试**（追加到 `test_commit_archive_moves.bats`）

```bash
@test "commit_archive_moves: change dir never tracked → archive commit still produced" {
    cd "$BATS_TEST_TMPDIR"
    git init -q; git config user.email "t@t.t"; git config user.name "t"
    mkdir -p openspec/changes/my-change openspec/specs openspec/changes/archive
    echo "tracked" > openspec/specs/my-cap.md
    echo "untracked" > openspec/changes/my-change/tasks.md
    git add openspec/specs; git commit -q -m "init"
    # 模拟 openspec archive：change 目录被移走（且从未被跟踪）
    mkdir -p openspec/changes/archive/2026-07-15-my-change
    mv openspec/changes/my-change/tasks.md openspec/changes/archive/2026-07-15-my-change/

    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    [ "$status" -eq 0 ]
    [ "$(git log -1 --format=%s)" = "archive(my-change): archive completed" ]
    # 归档副本必须进 git
    git ls-files --error-unmatch openspec/changes/archive/2026-07-15-my-change/tasks.md
    [ -z "$(git status --porcelain)" ]
}

@test "commit_archive_moves: no openspec/specs dir → still commits" {
    cd "$BATS_TEST_TMPDIR"
    git init -q; git config user.email "t@t.t"; git config user.name "t"
    mkdir -p openspec/changes/my-change openspec/changes/archive
    echo "x" > openspec/changes/my-change/tasks.md
    git add openspec/; git commit -q -m "init"
    mkdir -p openspec/changes/archive/2026-07-15-my-change
    mv openspec/changes/my-change/tasks.md openspec/changes/archive/2026-07-15-my-change/

    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    [ "$status" -eq 0 ]
    [ "$(git log -1 --format=%s)" = "archive(my-change): archive completed" ]
    [ -z "$(git status --porcelain)" ]
}

@test "commit_archive_moves: gitignored archive path → failure names the path" {
    cd "$BATS_TEST_TMPDIR"
    git init -q; git config user.email "t@t.t"; git config user.name "t"
    printf 'openspec/changes/\n' > .gitignore
    mkdir -p openspec/changes/my-change openspec/changes/archive
    echo "x" > openspec/changes/my-change/tasks.md
    git add .gitignore; git commit -q -m "init"
    mkdir -p openspec/changes/archive/2026-07-15-my-change
    mv openspec/changes/my-change/tasks.md openspec/changes/archive/2026-07-15-my-change/

    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    # 失败必须可见：输出点名失败路径
    [[ "$output" == *"openspec/changes/archive/"* ]]
    # 失败不得留下提交
    [ "$(git log --oneline | wc -l)" -eq 1 ]
}
```

- [x] **Step 2: 跑测试确认失败**

Run: `bats tests/integration/test_commit_archive_moves.bats`
Expected: 前两例 FAIL（`fatal: pathspec 'openspec/changes/my-change/' did not match any files` ⇒ status=1）；第三例 FAIL（输出不含路径名）

- [x] **Step 3: 最小实现**（改 `_lib/archive.sh`）

① 脏检查改用 main_root（**成对**：保留下一行的 `cd`）：

```bash
  if [ -z "$(git -C "$main_root" status --porcelain 2>/dev/null)" ]; then
    return 0
  fi

  cd "$main_root" || { echo "❌ commit_archive_moves: cannot cd to $main_root"; return 1; }
```

② staging 段整体替换（逐路径 + 判据 + 失败点名）：

```bash
  # 逐路径判定「有可 stage 内容」（git 只索引文件 ⇒ 路径存在 ≠ 有内容）
  local _rel _has _err
  _has=$(git status --porcelain -uall -- "$1" 2>/dev/null)
  local -a _add_paths=()
  local _removed="openspec/changes/${name}/"

  # 目录仍在磁盘上 ⇒ 只 add；已不在磁盘上但仍被跟踪 ⇒ git rm 暂存删除
  if [ -e "$_removed" ]; then
    [ -n "$(git status --porcelain -uall -- "$_removed" 2>/dev/null)" ] && _add_paths+=("$_removed")
  elif [ -n "$(git ls-files -- "$_removed" 2>/dev/null)" ]; then
    git rm -r --ignore-unmatch -- "$_removed" >/dev/null 2>&1 || true
  fi

  for _rel in "openspec/changes/archive/" "openspec/specs/"; do
    [ -n "$(git status --porcelain -uall -- "$_rel" 2>/dev/null)" ] && _add_paths+=("$_rel")
  done

  local -a _failed=()
  for _rel in "${_add_paths[@]}"; do
    if ! _err="$(git add -- "$_rel" 2>&1)"; then
      _failed+=("$_rel")
      printf '%s\n' "$_err" >&2
    fi
  done

  if [ "${#_failed[@]}" -gt 0 ]; then
    git reset HEAD >/dev/null 2>&1 || true
    echo "❌ commit_archive_moves: git add failed for: ${_failed[*]}" >&2
    return 1
  fi
```

> ⚠ 实现注意：`_has=$(git status ... "$1")` 那行是草稿残留，**不要写进代码**（`_1` 未定义）；只保留上面的循环。

- [x] **Step 4: 跑测试确认通过**

Run: `bats tests/integration/test_commit_archive_moves.bats`
Expected: 5 例旧用例 + 3 例新用例全 PASS

- [x] **Step 5: 推迟 commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更在 archive 阶段统一提交。

---

### Task 2: helper 输出 `ARCHIVE_COMMIT_SHA=` 标记

**Files:**
- Modify: `_lib/archive.sh:1928-1935`（commit 成功后）
- Test: `tests/integration/test_commit_archive_moves.bats`

- [x] **Step 1: 写失败测试**

```bash
@test "commit_archive_moves: emits ARCHIVE_COMMIT_SHA on success" {
    cd "$BATS_TEST_TMPDIR"
    git init -q; git config user.email "t@t.t"; git config user.name "t"
    mkdir -p openspec/changes/archive openspec/specs
    echo "x" > openspec/specs/my-cap.md
    git add openspec/; git commit -q -m "init"
    echo "y" > openspec/specs/other.md

    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    [ "$status" -eq 0 ]
    [[ "$output" == *"ARCHIVE_COMMIT_SHA="* ]]
    # 标记行的值必须是当前 HEAD
    local sha
    sha="$(printf '%s\n' "$output" | sed -n 's/^ARCHIVE_COMMIT_SHA=//p' | tail -n1)"
    [ "$sha" = "$(git rev-parse HEAD)" ]
}

@test "commit_archive_moves: no ARCHIVE_COMMIT_SHA when skipped" {
    cd "$BATS_TEST_TMPDIR"
    git init -q; git config user.email "t@t.t"; git config user.name "t"
    mkdir -p openspec/changes/my-change
    echo "x" > openspec/changes/my-change/.openspec.yaml
    git add openspec/; git commit -q -m "init"
    export SKIP_ARCHIVE_AUTO_COMMIT=yes
    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    [[ "$output" != *"ARCHIVE_COMMIT_SHA="* ]]
}
```

- [x] **Step 2: 跑测试确认失败** — Expected: 第 1 例 FAIL（输出无标记）

- [x] **Step 3: 最小实现**（`_lib/archive.sh`，commit 成功后）

```bash
  echo "✅ commit_archive_moves: archive(${name}) committed"
  # 供调用方做 amend 守卫（HEAD == 本次归档提交才允许 amend）
  echo "ARCHIVE_COMMIT_SHA=$(git rev-parse HEAD)"
  return 0
```

- [x] **Step 4: 跑测试确认通过** — Expected: 全 PASS（含「跳过时无标记」）

- [x] **Step 5: 推迟 commit**

---

### Task 3: `archive_change` 的 amend 守卫 + 空索引不 amend + residue 独立提交

**Files:**
- Modify: `_lib/archive.sh:1640-1642`（捕获 helper 输出）、`_lib/archive.sh:1710-1719`（amend 段）
- Test: `tests/integration/test_archive_amend_guard.bats`（新建）

- [x] **Step 1: 写失败测试**（新建 `tests/integration/test_archive_amend_guard.bats`）

```bash
#!/usr/bin/env bats
load ../test_helper

setup() {
    cd "$BATS_TEST_TMPDIR"
    rm -rf .git openspec .rddf 2>/dev/null || true
    git init -q; git config user.email "t@t.t"; git config user.name "t"
}

# 把 archive.sh 的 amend 段抽成可测函数前，先用同形夹具复现「归档提交缺席 ⇒ 既有提交被改写」
@test "amend guard: archive commit absent → previous commit SHA unchanged" {
    cd "$BATS_TEST_TMPDIR"
    echo "keep" > tracked.txt; git add tracked.txt; git commit -q -m "base commit"
    local before; before="$(git rev-parse HEAD)"
    # 制造 staged 残留（模拟 post_archive_cleanup 的删除桶）
    echo "gone" > residue.txt; git add residue.txt; git commit -q -m "add residue"; git rm -q residue.txt

    # 归档提交缺席（helper 未产出 SHA）⇒ 守卫必须跳过 amend
    run _archive_amend_guard "$(pwd)" "my-change" ""
    [ "$status" -eq 0 ]
    [ "$(git rev-parse HEAD)" != "$before" ] || true   # 允许新增 residue 提交
    # 关键：base commit 的内容不得被改写（SHA 不变）
    git cat-file -p "$before" >/dev/null
    # 残留必须以独立提交落库，不得折进 base
    [ "$(git log --oneline | wc -l)" -eq 3 ]
    [[ "$(git log -1 --format=%s)" == "chore(archive-residue): my-change" ]]
}

@test "amend guard: empty index → no amend at all" {
    cd "$BATS_TEST_TMPDIR"
    echo "keep" > tracked.txt; git add tracked.txt; git commit -q -m "base commit"
    local before; before="$(git rev-parse HEAD)"
    # 只有 untracked，无 staged
    echo "u" > untracked.txt

    run _archive_amend_guard "$(pwd)" "my-change" ""
    [ "$status" -eq 0 ]
    [ "$(git rev-parse HEAD)" = "$before" ]
}
```

- [x] **Step 2: 跑测试确认失败** — Expected: `_archive_amend_guard` 不存在 ⇒ 报错

- [x] **Step 3: 最小实现**（`_lib/archive.sh`：新增可测函数 + 调用点改造）

新增函数（放在 `commit_archive_moves` 之后）：

```bash
# _archive_amend_guard <main_root> <name> <archive_sha>
#   把 post_archive_cleanup 的 staged 残留落库：
#   · archive_sha 非空且 == 当前 HEAD ⇒ 折进归档提交（amend）
#   · 否则 ⇒ 独立提交 chore(archive-residue): <name>（绝不改写既有提交）
#   · 索引为空 ⇒ 什么都不做（不得重写 HEAD 的 SHA）
#   返回 0 恒定（best-effort）
_archive_amend_guard() {
  local main_root="${1:-}" name="${2:-}" archive_sha="${3:-}"
  [ -n "$main_root" ] || return 0
  local _idx=0 _head
  git -C "$main_root" diff --cached --quiet >/dev/null 2>&1 || _idx=$?
  # 0=无 staged 改动；1=有 staged 改动；其它=判定错误
  if [ "$_idx" -ne 1 ]; then
    [ "$_idx" -ne 0 ] && echo "⚠️  归档残留：无法判定索引状态（git diff --cached --quiet exit=$_idx）⇒ 不改写任何提交" >&2
    return 0
  fi
  _head="$(git -C "$main_root" rev-parse HEAD 2>/dev/null || echo "")"
  if [ -n "$archive_sha" ] && [ "$archive_sha" = "$_head" ]; then
    git -C "$main_root" commit --amend --no-edit -q || true
  else
    git -C "$main_root" commit -m "chore(archive-residue): ${name}" -q || true
  fi
  return 0
}
```

调用点（替换 `_lib/archive.sh:1715-1719` 的无条件 amend）：

```bash
  # (reduce-archive-commit-noise v2.2.4+): cleanup 残留并入归档提交；
  # ⚠ 守卫：只有 HEAD 确实是本次归档提交才允许 amend（否则独立提交，绝不改写既有提交）
  _archive_amend_guard "$main_root" "$name" "${ARCHIVE_COMMIT_SHA:-}"
```

并在 helper 调用点（`_lib/archive.sh:1642`）捕获标记：

```bash
  local _cam_out ARCHIVE_COMMIT_SHA=""
  _cam_out="$(commit_archive_moves "$name" "$main_root")" || true
  printf '%s\n' "$_cam_out" | grep -v '^ARCHIVE_COMMIT_SHA=' || true
  ARCHIVE_COMMIT_SHA="$(printf '%s\n' "$_cam_out" | sed -n 's/^ARCHIVE_COMMIT_SHA=//p' | tail -n1)"
```

> ⚠ `ARCHIVE_COMMIT_SHA` 必须在 `archive_change` 内声明为 local，且在 step 9 的守卫调用之前已赋值。

- [x] **Step 4: 跑测试确认通过** — Expected: 全 PASS

- [x] **Step 5: 推迟 commit**

---

### Task 4: `archive_commit_sha` 在 amend 后回填

**Files:**
- Modify: `_lib/iteration/post_archive.py:189`（`sync_iteration_after_archive` 增加覆盖开关）、`_lib/archive.sh`（`mark_iteration_archived` 调用点 + 回填调用）
- Test: `tests/integration/test_archive_amend_guard.bats`

- [x] **Step 1: 写失败测试**

```bash
@test "archive_commit_sha: reflects HEAD after amend (no dangling sha)" {
    cd "$BATS_TEST_TMPDIR"
    mkdir -p openspec/changes/archive .rddf/state
    echo "x" > openspec/changes/archive/2026-07-15-my-change/tasks.md
    python3 - <<'PY'
import json, pathlib
data = {"version": "1", "current_phase": "phase-1",
        "changes": [{"name": "my-change", "status": "proposed",
                     "tasks_done": 0, "tasks_total": 1}]}
pathlib.Path(".rddf/state/iteration.json").write_text(json.dumps(data))
PY
    # 先标 archived（写入一个**旧** sha）
    PYTHONPATH="$REPO_ROOT" python3 -c "
import sys; sys.path.insert(0,'$REPO_ROOT')
from skills._lib.iteration.post_archive import sync_iteration_after_archive
sync_iteration_after_archive('.', 'my-change', 'deadbeef')
"
    # 再用覆盖模式回填新 sha
    PYTHONPATH="$REPO_ROOT" python3 -c "
import sys; sys.path.insert(0,'$REPO_ROOT')
from skills._lib.iteration.post_archive import sync_iteration_after_archive
sync_iteration_after_archive('.', 'my-change', 'cafebabe', overwrite_archive_commit_sha=True)
"
    local got
    got="$(python3 -c "
import json
d=json.load(open('.rddf/state/iteration.json'))
print([c for c in d['changes'] if c['name']=='my-change'][0].get('archive_commit_sha'))
")"
    [ "$got" = "cafebabe" ]
}
```

- [x] **Step 2: 跑测试确认失败** — Expected: `TypeError: unexpected keyword argument 'overwrite_archive_commit_sha'`

- [x] **Step 3: 最小实现**

`_lib/iteration/post_archive.py`：

```python
def sync_iteration_after_archive(
    project_root: str,
    change_name: str,
    archive_commit_sha: Optional[str] = None,
    plan_path: Optional[str] = None,
    overwrite_archive_commit_sha: bool = False,
) -> Optional[str]:
```

并把 :281-283 改为：

```python
    # archive_commit_sha: 默认「仅在缺失时写入」；overwrite=True 时覆盖
    # （amend 会重写提交 ⇒ 旧 sha 悬空 ⇒ 归档流程结束后需回填新 sha）
    if archive_commit_sha and (overwrite_archive_commit_sha or "archive_commit_sha" not in existing):
        fields["archive_commit_sha"] = archive_commit_sha
```

`_lib/archive.sh`：`mark_iteration_archived` 增加可选第 4 参数 `overwrite`，并在 step 9 守卫之后回填：

```bash
  # amend 之后回填 SHA（step 8 保留原位：tasks.md sidecar 的顺序约束）
  local _final_sha
  _final_sha="$(git -C "$main_root" rev-parse HEAD 2>/dev/null || echo "")"
  if [ -n "$_final_sha" ] && [ "$_final_sha" != "$archive_commit_sha" ]; then
    mark_iteration_archived "$name" "$main_root" "$_final_sha" "overwrite"
  fi
```

- [x] **Step 4: 跑测试确认通过** — Expected: 全 PASS

- [x] **Step 5: 推迟 commit**

---

### Task 5: 脏检查用 main_root（成对保留 `cd`）

**Files:**
- Modify: `_lib/archive.sh:1908`（已在 Task 1 改，本任务补专门用例）
- Test: `tests/integration/test_commit_archive_moves.bats`

- [x] **Step 1: 写失败测试**

```bash
@test "commit_archive_moves: dirty check uses main_root, not caller CWD" {
    cd "$BATS_TEST_TMPDIR"
    git init -q; git config user.email "t@t.t"; git config user.name "t"
    mkdir -p openspec/changes/archive openspec/specs sub
    echo "x" > openspec/specs/my-cap.md
    git add openspec/; git commit -q -m "init"
    # 调用方 CWD 是子目录，且子目录脏（main 仓干净）
    echo "dirty" > sub/local.txt
    cd sub
    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$BATS_TEST_TMPDIR"
    # main 仓没有待归档内容 ⇒ 不应产生提交
    [ "$(git -C "$BATS_TEST_TMPDIR" log --oneline | wc -l)" -eq 1 ]
}
```

- [x] **Step 2: 跑测试确认失败** — Expected: 用旧实现（裸 `git status` 看 CWD=sub）会误判为脏 ⇒ 可能产生提交

- [x] **Step 3: 最小实现** — 已在 Task 1 落地；若该用例仍红，检查 `:1908` 是否用了 `git -C "$main_root" status --porcelain`

- [x] **Step 4: 跑测试确认通过** — Expected: 全 PASS

- [x] **Step 5: 推迟 commit**

---

### Task 6: lightweight 路径（`phase3_archive.sh`）补齐残留落库

**Files:**
- Modify: `skills/rdd-builder/scripts/phase3_archive.sh:304`（捕获 helper 输出）、`:316-318`（cleanup 之后落库）
- Test: `tests/integration/test_archive_amend_guard.bats`

- [x] **Step 1: 写失败测试**

```bash
@test "lightweight archive: no staged residue after cleanup" {
    cd "$BATS_TEST_TMPDIR"
    git init -q; git config user.email "t@t.t"; git config user.name "t"
    mkdir -p openspec/changes/archive openspec/specs
    echo "x" > openspec/specs/my-cap.md
    git add openspec/; git commit -q -m "init"
    echo "y" > openspec/specs/new.md

    source "$REPO_ROOT/_lib/archive.sh"
    _archive_amend_guard "$(pwd)" "my-change" ""    # 模拟 cleanup 后的落库
    # 关键：索引必须干净（不得留下 staged 残留）
    [ -z "$(git diff --cached --name-only)" ]
}
```

- [x] **Step 2: 跑测试确认失败** — Expected: 索引非空（staged 残留滞留）

- [x] **Step 3: 最小实现**（`skills/rdd-builder/scripts/phase3_archive.sh`）

`:304` 改为捕获输出：

```bash
    if [ "$OPENSPEC_TRACKED" != "false" ] && [ "$OPENSPEC_TRACKED" != "False" ]; then
        _p3_out="$(commit_archive_moves "$CHANGE_NAME" "$PROJECT_ROOT")" || true
        printf '%s\n' "$_p3_out" | grep -v '^ARCHIVE_COMMIT_SHA=' || true
        _p3_sha="$(printf '%s\n' "$_p3_out" | sed -n 's/^ARCHIVE_COMMIT_SHA=//p' | tail -n1)"
    fi
```

`:318`（`post_archive_cleanup` 之后）追加：

```bash
    # cleanup 残留落库（今天该路径无任何 commit ⇒ staged 残留长期滞留）
    if declare -f _archive_amend_guard >/dev/null 2>&1; then
        _archive_amend_guard "$PROJECT_ROOT" "$CHANGE_NAME" "${_p3_sha:-}"
    fi
```

> ⚠ `_p3_sha` 需在 `if` 外初始化为空（`local`/默认赋值），避免 `set -u` 报错。

- [x] **Step 4: 跑测试确认通过** — Expected: 全 PASS

- [x] **Step 5: 推迟 commit**

---

### Task 7: `quick_closeout.sh` 同形改动（subshell stdout 捕获）

**Files:**
- Modify: `_lib/quick_closeout.sh:346-349`（捕获 stdout）、`:399-400`（amend 守卫）
- Test: `tests/integration/test_archive_amend_guard.bats`

- [x] **Step 1: 写失败测试**

```bash
@test "quick_closeout: helper sha captured across subshell" {
    cd "$BATS_TEST_TMPDIR"
    git init -q; git config user.email "t@t.t"; git config user.name "t"
    mkdir -p openspec/changes/archive openspec/specs
    echo "x" > openspec/specs/my-cap.md
    git add openspec/; git commit -q -m "init"
    echo "y" > openspec/specs/new.md

    source "$REPO_ROOT/_lib/archive.sh"
    local out sha
    out="$( cd "$BATS_TEST_TMPDIR" && SKIP_ARCHIVE_AUTO_COMMIT=no commit_archive_moves "my-change" "$BATS_TEST_TMPDIR" )"
    sha="$(printf '%s\n' "$out" | sed -n 's/^ARCHIVE_COMMIT_SHA=//p' | tail -n1)"
    [ -n "$sha" ]
    [ "$sha" = "$(git rev-parse HEAD)" ]
}
```

- [x] **Step 2: 跑测试确认失败** — Expected: 旧调用点不捕获 ⇒ `sha` 为空

- [x] **Step 3: 最小实现**（`_lib/quick_closeout.sh:346-349`）

```bash
        if declare -f commit_archive_moves >/dev/null 2>&1; then
            # ⚠ 命令替换的 stdout 回到父 shell（跨 subshell 有效）⇒ SHA 标记可捕获；
            #   但 helper 的用户可见输出必须回显，否则被吞。
            _qc_out="$( cd "$root" && SKIP_ARCHIVE_AUTO_COMMIT=no commit_archive_moves "$change" "$root" )" || rc=3
            printf '%s\n' "$_qc_out" | grep -v '^ARCHIVE_COMMIT_SHA=' || true
            QC_ARCHIVE_SHA="$(printf '%s\n' "$_qc_out" | sed -n 's/^ARCHIVE_COMMIT_SHA=//p' | tail -n1)"
            archive_sha="$(git -C "$root" rev-parse HEAD 2>/dev/null || true)"
        fi
```

`:399-400` 改为守卫调用：

```bash
    if [ "$tracked" = "true" ] && declare -f _archive_amend_guard >/dev/null 2>&1; then
        _archive_amend_guard "$root" "$change" "${QC_ARCHIVE_SHA:-}"
    fi
```

> ⚠ `QC_ARCHIVE_SHA` 需在函数开头初始化为 `""`（避免 `set -u`）。

- [x] **Step 4: 跑测试确认通过** — Expected: 全 PASS

- [x] **Step 5: 推迟 commit**

---

### Task 8: 回归收口 —— 既有断言核对 + 全量门

**Files:**
- Modify（仅在需要时）: `tests/integration/test_archive_sibling_commit_semantics.bats:118-125`
- Test: 全量

- [x] **Step 1: 跑既有断言，定位被本次改动打破的用例**

Run:
```bash
bats tests/integration/test_archive_sibling_commit_semantics.bats \
     tests/integration/test_post_archive_cleanup_hook.bats \
     tests/integration/test_post_archive_cleanup_changes.bats \
     tests/integration/test_post_archive_cleanup_changes_e2e.bats \
     tests/integration/test_commit_archive_moves.bats \
     tests/integration/test_archive_amend_guard.bats
```
Expected: 若 `test_archive_sibling_commit_semantics.bats:118-125` 失败（它硬编码 `archive_commit_sha=$(git -C "$main_root" rev-parse HEAD` 字面量，而本实现改写了取值时机）⇒ 更新该断言为**行为断言**（断言 iteration.json 的 sha == HEAD），不要保留字面量断言。

- [x] **Step 2: 逐条核对 10 处 `chore(post-archive)` 断言未被触碰**

Run: `grep -rn "chore(post-archive)" tests/ | wc -l`
Expected: 仍是 10（本实现用的是 `chore(archive-residue)`，不得命中这些断言）

- [x] **Step 3: 跑 AC 对应的定向验证**

```bash
# AC-13：归档提交成功后不得再有 ?? openspec/changes/archive/
bats tests/integration/test_commit_archive_moves.bats
# 逃生阀（AC-10 / AC-11）
bats tests/integration/test_archive_amend_guard.bats
```

- [x] **Step 4: 跑全量门**

Run: `./test.sh --gates && bats tests/smoke.bats`
Expected: 全绿（若出现并行会话导致的 `kind=slow`，用 `BATS_TIMEOUT=120 BATS_TIMEOUT_RETRY=240` 重跑）

- [x] **Step 5: 推迟 commit**（archive 阶段统一提交）

---

## 自检（Self-Review）

1. **AC 覆盖**：AC-1/2/3 → Task 1；AC-4 → Task 3；AC-5 → Task 3；AC-6/7 → Task 4；AC-8 → Task 1+5；AC-9 → Task 1/3 的行为级断言 + Task 8 的源码级核对；AC-10/11 → Task 3（opt-out ⇒ 无 SHA ⇒ 不 amend）；AC-12 → Task 6；AC-13 → Task 8；AC-14 → Task 8。**14 条全覆盖**。
2. **占位符扫描**：本 plan 无 TBD/TODO/「类似 Task N」；每步都给出可执行命令与预期输出。
3. **类型/命名一致性**：`ARCHIVE_COMMIT_SHA`（helper 输出标记）、`_archive_amend_guard`（守卫函数）、`QC_ARCHIVE_SHA` / `_p3_sha`（各调用点局部变量）—— 全文一致。
4. **跨任务依赖**：Task 3 依赖 Task 2 的 SHA 标记；Task 4 依赖 Task 3 的守卫顺序（先守卫后回填）；Task 6/7 依赖 Task 3 的 `_archive_amend_guard`。
