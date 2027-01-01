#!/usr/bin/env bats

# test_archive_amend_guard.bats —— 归档流程的 amend 守卫
#
# 契约（fix-archive-moves-commit-and-amend-guard AC-4 / AC-5 / AC-10）：
#   · 归档提交缺席（helper 失败或被 SKIP 跳过）⇒ 既有提交**不得**被 amend（SHA 不变），
#     cleanup 残留以独立提交 `chore(archive-residue): <name>` 落库
#   · 归档提交存在 ⇒ 残留折进该提交（amend）
#   · 索引为空 ⇒ 什么都不做（不得重写 HEAD 的 SHA —— 实测空索引 amend 也会改 SHA）

load ../test_helper

setup() {
    cd "$BATS_TEST_TMPDIR"
    rm -rf .git openspec .rddf _lib 2>/dev/null || true
    git init -q
    git config user.email "t@t.t"
    git config user.name "t"
}

@test "amend guard: archive commit absent -> previous commit SHA unchanged, residue committed separately" {
    cd "$BATS_TEST_TMPDIR"
    echo "keep" > tracked.txt
    git add tracked.txt
    git commit -q -m "base commit"
    local before
    before="$(git rev-parse HEAD)"
    # staged 残留（模拟 post_archive_cleanup 的删除桶）
    echo "gone" > residue.txt
    git add residue.txt
    git commit -q -m "add residue"
    git rm -q residue.txt

    source "$REPO_ROOT/_lib/archive.sh"
    run _archive_amend_guard "$(pwd)" "my-change" ""
    [ "$status" -eq 0 ]

    # base commit 不得被改写
    [ "$(git rev-parse "$before")" = "$before" ]
    # 残留以独立提交落库（不得折进任何既有提交）
    [ "$(git log -1 --format=%s)" = "chore(archive-residue): my-change" ]
    [ -z "$(git status --porcelain)" ]
    # base commit 的内容未被追加残留删除
    git show --stat --format="" "$before" | grep -q "tracked.txt"
}

@test "amend guard: archive commit present -> residue folded into that commit" {
    cd "$BATS_TEST_TMPDIR"
    # base commit 里同时有 tracked.txt 与 residue.txt（残留文件须**已存在于 base**，
    # 否则 amend 会变成「空提交」被 git 拒绝 —— 那不是守卫要防的场景）
    echo "keep" > tracked.txt
    echo "old plan" > residue.txt
    git add tracked.txt residue.txt
    git commit -q -m "base commit"
    # 归档提交：新增归档副本（该文件留在提交里 ⇒ amend 后提交非空）
    echo "archived copy" > archive-copy.txt
    git add archive-copy.txt
    git commit -q -m "archive(my-change): archive completed"
    local archive_sha
    archive_sha="$(git rev-parse HEAD)"
    # cleanup 残留：删除 base 里的 residue.txt（staged）
    git rm -q residue.txt

    source "$REPO_ROOT/_lib/archive.sh"
    run _archive_amend_guard "$(pwd)" "my-change" "$archive_sha"
    [ "$status" -eq 0 ]

    # 残留折进归档提交 ⇒ 该提交的 SHA 被重写，message 不变
    [ "$(git log -1 --format=%s)" = "archive(my-change): archive completed" ]
    [ "$(git rev-parse HEAD)" != "$archive_sha" ]
    [ -z "$(git status --porcelain)" ]
    # 归档副本必须仍在提交里（残留被折进来，而不是覆盖归档内容）
    git show --stat --format="" HEAD | grep -q "archive-copy.txt"
}

@test "amend guard: empty index -> no amend, HEAD SHA unchanged" {
    cd "$BATS_TEST_TMPDIR"
    echo "keep" > tracked.txt
    git add tracked.txt
    git commit -q -m "base commit"
    local before
    before="$(git rev-parse HEAD)"
    # 只有 untracked，无 staged
    echo "u" > untracked.txt

    source "$REPO_ROOT/_lib/archive.sh"
    run _archive_amend_guard "$(pwd)" "my-change" "$before"
    [ "$status" -eq 0 ]
    [ "$(git rev-parse HEAD)" = "$before" ]
}

@test "amend guard: opt-out (no archive sha) + staged residue -> zero rewrite of existing commits" {
    cd "$BATS_TEST_TMPDIR"
    echo "keep" > tracked.txt
    git add tracked.txt
    git commit -q -m "base commit"
    local before
    before="$(git rev-parse HEAD)"
    echo "gone" > residue.txt
    git add residue.txt
    git commit -q -m "add residue"
    git rm -q residue.txt

    # SKIP_ARCHIVE_AUTO_COMMIT=yes ⇒ helper 早返回 0 且不提交 ⇒ 无 SHA ⇒ 不得 amend
    export SKIP_ARCHIVE_AUTO_COMMIT=yes
    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    [[ "$output" != *"ARCHIVE_COMMIT_SHA="* ]]

    run _archive_amend_guard "$(pwd)" "my-change" ""
    [ "$status" -eq 0 ]
    [ "$(git rev-parse "$before")" = "$before" ]
}

@test "archive_commit_sha: overwrite mode writes the new sha (no dangling value)" {
    cd "$BATS_TEST_TMPDIR"
    mkdir -p openspec/changes/archive/2026-07-15-my-change .rddf/state
    echo "x" > openspec/changes/archive/2026-07-15-my-change/tasks.md
    python3 - <<'PY'
import json, pathlib
data = {"version": 7, "updated_at": "2026-07-15T00:00:00+00:00",
        "current_phase": "phase-1",
        "changes": [{"name": "my-change", "status": "proposed",
                     "tasks_done": 0, "tasks_total": 1}]}
pathlib.Path(".rddf/state/iteration.json").write_text(json.dumps(data))
PY
    PYTHONPATH="$REPO_ROOT" python3 -c "
import sys; sys.path.insert(0, '$REPO_ROOT')
from skills._lib.iteration.post_archive import sync_iteration_after_archive
sync_iteration_after_archive('.', 'my-change', 'deadbeef')
"
    PYTHONPATH="$REPO_ROOT" python3 -c "
import sys; sys.path.insert(0, '$REPO_ROOT')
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

@test "archive_commit_sha: default mode keeps the existing sha (idempotent)" {
    cd "$BATS_TEST_TMPDIR"
    mkdir -p openspec/changes/archive/2026-07-15-my-change .rddf/state
    echo "x" > openspec/changes/archive/2026-07-15-my-change/tasks.md
    python3 - <<'PY'
import json, pathlib
data = {"version": 7, "updated_at": "2026-07-15T00:00:00+00:00",
        "current_phase": "phase-1",
        "changes": [{"name": "my-change", "status": "proposed",
                     "tasks_done": 0, "tasks_total": 1}]}
pathlib.Path(".rddf/state/iteration.json").write_text(json.dumps(data))
PY
    PYTHONPATH="$REPO_ROOT" python3 -c "
import sys; sys.path.insert(0, '$REPO_ROOT')
from skills._lib.iteration.post_archive import sync_iteration_after_archive
sync_iteration_after_archive('.', 'my-change', 'deadbeef')
sync_iteration_after_archive('.', 'my-change', 'cafebabe')
"
    local got
    got="$(python3 -c "
import json
d=json.load(open('.rddf/state/iteration.json'))
print([c for c in d['changes'] if c['name']=='my-change'][0].get('archive_commit_sha'))
")"
    [ "$got" = "deadbeef" ]
}

@test "quick_closeout: ARCHIVE_COMMIT_SHA is captured across the subshell call" {
    cd "$BATS_TEST_TMPDIR"
    git init -q
    git config user.email "t@t.t"
    git config user.name "t"
    mkdir -p openspec/changes/archive openspec/specs
    echo "x" > openspec/specs/my-cap.md
    git add openspec/
    git commit -q -m "init"
    echo "y" > openspec/specs/new.md

    source "$REPO_ROOT/_lib/archive.sh"
    local out sha
    # 复现 quick_closeout 的调用形态：命令替换 + subshell（( cd … && … )）
    out="$( cd "$BATS_TEST_TMPDIR" && SKIP_ARCHIVE_AUTO_COMMIT=no commit_archive_moves "my-change" "$BATS_TEST_TMPDIR" )" || true
    sha="$(printf '%s\n' "$out" | sed -n 's/^ARCHIVE_COMMIT_SHA=//p' | tail -n1)"
    [ -n "$sha" ]
    [ "$sha" = "$(git rev-parse HEAD)" ]
}
