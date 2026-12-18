#!/usr/bin/env bats
# tests/integration/test_merge_untracked_conflict_check.bats
#
# fix-worktree-merge-untracked-p0p1-artifacts:
# 归档 merge 前的只读预检 `_merge_untracked_conflict_check` + 两处接线
#   - 调用点 1 (tracked=true): `merge_feature_branch` 在 git merge 之前拒绝
#     （不产生 MERGE_HEAD）+ TOCTOU 失败后重跑预检
#   - 调用点 2 (tracked=false): `_premerge_refuse` 的 unmerged 指引附同一份诊断
#
# 覆盖 AC-1..AC-5：双路径诊断、同内容拒绝、只读、gitignored 不触发、降级放行、TOCTOU。

load ../test_helper

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    export REPO_ROOT
    TEST_TMP="$(mktemp -d)"
    export TEST_TMP
    MAIN="$TEST_TMP/main"
    WT="$TEST_TMP/wt"
    REAL_GIT="$(command -v git)"
    export REAL_GIT
    mkdir -p "$MAIN"
    git -C "$MAIN" init -q -b main
    git -C "$MAIN" config user.email t@t.invalid
    git -C "$MAIN" config user.name tester
    printf 'base\n' > "$MAIN/base.txt"
    git -C "$MAIN" add -A
    git -C "$MAIN" commit -q -m init
    git -C "$MAIN" worktree add -q "$WT" -b openspec/demo
    # P0/P1 artifacts carried into the worktree + committed on the branch
    mkdir -p "$WT/openspec/changes/demo" "$WT/.rddf/plans"
    printf -- '- [x] task\n' > "$WT/openspec/changes/demo/tasks.md"
    printf -- '### Task 1\n' > "$WT/.rddf/plans/demo.md"
    git -C "$WT" add -A
    git -C "$WT" commit -q -m "artifacts"
    source "$REPO_ROOT/_lib/archive.sh"
}

teardown() {
    rm -rf "$TEST_TMP"
}

# _commit_on_branch <path> <content> — add a file on the impl branch
_commit_on_branch() {
    mkdir -p "$WT/$(dirname "$1")"
    printf '%s\n' "$2" > "$WT/$1"
    git -C "$WT" add "$1"
    git -C "$WT" commit -q -m "add $1"
}

# _untracked_in_main <path> <content> — an untracked file in the main repo
_untracked_in_main() {
    mkdir -p "$MAIN/$(dirname "$1")"
    printf '%s\n' "$2" > "$MAIN/$1"
}

# ── AC-1: tracked=true — merge 前 block + 路径/分类诊断 ─────────────────────

@test "AC-1: merge_feature_branch refuses BEFORE merge and prints classified diagnosis" {
    _commit_on_branch "impl.py" "impl"
    _untracked_in_main "impl.py" "local impl"
    _untracked_in_main "openspec/changes/demo/tasks.md" "- [x] task"
    local before
    before=$(git -C "$MAIN" rev-parse HEAD)

    run merge_feature_branch "$MAIN" "openspec/demo" "main" "demo"
    [ "$status" -eq 1 ]
    [[ "$output" == *"merge 预检"* ]]
    [[ "$output" == *'"impl.py"'* ]]
    [[ "$output" == *'"openspec/changes/demo/tasks.md"'* ]]
    [[ "$output" == *"（change 产物）"* ]]
    [[ "$output" == *"（其它未跟踪 —— 不要代删）"* ]]
    [[ "$output" == *"处置："* ]]
    # no MERGE_HEAD was created and the merge never happened
    [ ! -e "$MAIN/.git/MERGE_HEAD" ]
    [ "$(git -C "$MAIN" rev-parse HEAD)" = "$before" ]
}

# ── AC-2: 同内容也拒绝（fail-closed）───────────────────────────────────────

@test "AC-2: untracked file byte-identical to branch content is still refused" {
    _commit_on_branch "same.txt" "identical content"
    _untracked_in_main "same.txt" "identical content"

    run merge_feature_branch "$MAIN" "openspec/demo" "main" "demo"
    [ "$status" -eq 1 ]
    [[ "$output" == *"merge 预检"* ]]
    [[ "$output" == *'"same.txt"'* ]]
}

# ── AC-3: tracked=false — unmerged guidance carries the same diagnosis ──────

@test "AC-3: archive_premerge_check unmerged refusal includes the conflict diagnosis" {
    _commit_on_branch "impl.py" "impl"
    _untracked_in_main "impl.py" "local impl"

    run archive_premerge_check "$MAIN" "openspec/demo" "main" "$WT"
    [ "$status" -eq 1 ]
    [[ "$output" == *"尚未合入"* ]]
    [[ "$output" == *"merge --no-ff 'openspec/demo'"* ]]
    [[ "$output" == *"merge 预检"* ]]
    [[ "$output" == *'"impl.py"'* ]]
}

# ── AC-4: 只读 ─────────────────────────────────────────────────────────────

@test "AC-4: preflight is read-only (sha256 unchanged, nothing deleted)" {
    _commit_on_branch "keep.txt" "branch content"
    _untracked_in_main "keep.txt" "local content"
    local before_sum before_list
    before_sum=$(sha256sum "$MAIN/keep.txt")
    before_list=$(cd "$MAIN" && git ls-files --others --exclude-standard | sort)

    run _merge_untracked_conflict_check "$MAIN" "openspec/demo" "main"
    [ "$status" -eq 1 ]
    [ -f "$MAIN/keep.txt" ]
    [ "$(sha256sum "$MAIN/keep.txt")" = "$before_sum" ]
    [ "$(cd "$MAIN" && git ls-files --others --exclude-standard | sort)" = "$before_list" ]
}

# ── AC-4: gitignored 不触发 ────────────────────────────────────────────────

@test "AC-4: gitignored path never triggers the preflight" {
    printf 'ignored.txt\n' > "$MAIN/.gitignore"
    git -C "$MAIN" add .gitignore
    git -C "$MAIN" commit -q -m "ignore"
    _commit_on_branch "ignored.txt" "branch side"
    _untracked_in_main "ignored.txt" "local side"

    run _merge_untracked_conflict_check "$MAIN" "openspec/demo" "main"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}

# ── AC-4: 降级放行（非 git / 分支不存在 / detached）─────────────────────────

@test "AC-4: degrades (rc=0) on non-git dir, missing branch, detached HEAD" {
    mkdir -p "$TEST_TMP/notgit"
    run _merge_untracked_conflict_check "$TEST_TMP/notgit" "openspec/demo" "main"
    [ "$status" -eq 0 ]
    [ -z "$output" ]

    _untracked_in_main "impl.py" "local"
    run _merge_untracked_conflict_check "$MAIN" "openspec/nope" "main"
    [ "$status" -eq 0 ]

    _commit_on_branch "impl.py" "impl"
    git -C "$MAIN" checkout -q --detach HEAD
    run _merge_untracked_conflict_check "$MAIN" "openspec/demo" "main"
    [ "$status" -eq 0 ]
}

# ── AC-5: TOCTOU 兜底 — merge 失败后重跑预检打印同一份诊断 ─────────────────

@test "AC-5: merge failure re-runs the preflight and prints the same diagnosis" {
    _commit_on_branch "late.txt" "branch"
    # Synthetic TOCTOU: a git wrapper that creates the conflicting untracked
    # file at the moment `git merge` is invoked (after the preflight passed).
    mkdir -p "$TEST_TMP/bin"
    cat > "$TEST_TMP/bin/git" <<EOF
#!/usr/bin/env bash
if [ "\${1:-}" = "merge" ] && [ -n "\${TOCTOU_FILE:-}" ]; then
  printf 'late conflict\n' > "\$TOCTOU_FILE"
fi
exec "$REAL_GIT" "\$@"
EOF
    chmod +x "$TEST_TMP/bin/git"

    local orig_path="$PATH"
    export TOCTOU_FILE="$MAIN/late.txt"
    export PATH="$TEST_TMP/bin:$PATH"
    run merge_feature_branch "$MAIN" "openspec/demo" "main" "demo"
    export PATH="$orig_path"

    [ "$status" -eq 1 ]
    [[ "$output" == *"merge 失败"* ]]
    [[ "$output" == *"merge 预检"* ]]
    [[ "$output" == *'"late.txt"'* ]]
}
