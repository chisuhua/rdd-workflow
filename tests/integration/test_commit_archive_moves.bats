#!/usr/bin/env bats

# test_commit_archive_moves.bats — verify archive auto-commit helper
#
# Per ADR-0036 M3 + complete-project-yaml-config-gaps spec
# §archive-openspec-tracked-skip-git L246-262: when
# `.rddf/project.yaml` sets `git.openspec_tracked: false`,
# commit_archive_moves SHALL short-circuit (defense-in-depth).

load ../test_helper

setup() {
    cd "$BATS_TEST_TMPDIR"
    rm -rf .git openspec .rddf _lib 2>/dev/null || true
}

@test "commit_archive_moves: stages 3 paths and produces 1 commit" {
    cd "$BATS_TEST_TMPDIR"
    git init -q
    git config user.email "t@t.t"
    git config user.name "t"

    # Simulate state BEFORE openspec archive: active change + new spec already created
    mkdir -p openspec/changes/my-change/specs/my-cap
    mkdir -p openspec/specs/my-cap
    echo "original" > openspec/changes/my-change/.openspec.yaml
    echo "spec" > openspec/changes/my-change/specs/my-cap/spec.md
    git add openspec/
    git commit -q -m "add my-change skeleton"

    # Simulate openspec archive effect: move files
    mkdir -p openspec/changes/archive/2026-07-15-my-change/specs/my-cap
    mv openspec/changes/my-change/.openspec.yaml openspec/changes/archive/2026-07-15-my-change/
    mv openspec/changes/my-change/specs/my-cap/spec.md openspec/changes/archive/2026-07-15-my-change/specs/my-cap/
    rmdir openspec/changes/my-change/specs/my-cap
    rmdir openspec/changes/my-change/specs
    rmdir openspec/changes/my-change

    # Working tree is now dirty. Call helper.
    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    [ "$status" -eq 0 ]

    # Verify exactly 1 new commit
    NEW_COMMITS=$(git log --oneline | wc -l)
    [ "$NEW_COMMITS" -eq 2 ]

    # Verify message
    SUBJECT=$(git log -1 --format=%s)
    [[ "$SUBJECT" == "archive(my-change): archive completed" ]]

    # Working tree now clean
    [ -z "$(git status --porcelain)" ]
}

@test "commit_archive_moves: SKIP_ARCHIVE_AUTO_COMMIT=yes skips" {
    cd "$BATS_TEST_TMPDIR"
    git init -q
    git config user.email "t@t.t"
    git config user.name "t"
    mkdir -p openspec/changes/my-change
    echo "x" > openspec/changes/my-change/.openspec.yaml
    git add openspec/
    git commit -q -m "init"

    export SKIP_ARCHIVE_AUTO_COMMIT=yes
    source "$REPO_ROOT/_lib/archive.sh"
    commit_archive_moves "my-change" "$(pwd)"

    # No new commit
    [ "$(git log --oneline | wc -l)" -eq 1 ]
}

@test "commit_archive_moves: idempotent on already-committed archive" {
    cd "$BATS_TEST_TMPDIR"
    git init -q
    git config user.email "t@t.t"
    git config user.name "t"

    # Pre-committed clean state
    mkdir -p openspec/changes/archive/2026-07-15-done
    echo "x" > openspec/changes/archive/2026-07-15-done/.openspec.yaml
    git add openspec/
    git commit -q -m "init"

    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "done" "$(pwd)"
    [ "$status" -eq 0 ]

    # Still just 1 commit
    [ "$(git log --oneline | wc -l)" -eq 1 ]
}

@test "commit_archive_moves: git.openspec_tracked=false skips (defense-in-depth)" {
    cd "$BATS_TEST_TMPDIR"
    git init -q
    git config user.email "t@t.t"
    git config user.name "t"
    # project_yaml_get reads PROJECT_ROOT (env) — point at bats temp dir
    export PROJECT_ROOT="$(pwd)"

    # Simulate mixed-state: openspec/ files were previously tracked
    mkdir -p openspec/changes/my-change
    mkdir -p openspec/changes/archive/2026-09-10-my-change
    mkdir -p openspec/specs/my-cap
    echo "tracked-change" > openspec/changes/my-change/.openspec.yaml
    echo "archived" > openspec/changes/archive/2026-09-10-my-change/.openspec.yaml
    echo "spec" > openspec/specs/my-cap/spec.md
    git add openspec/
    git commit -q -m "tracked openspec skeleton"

    # Simulate openspec archive effect: move tracked file
    rm openspec/changes/my-change/.openspec.yaml
    rmdir openspec/changes/my-change 2>/dev/null || true
    # After move: working tree dirty with deleted tracked + new untracked

    # Configure project.yaml: openspec_tracked=false
    mkdir -p .rddf
    cat > .rddf/project.yaml <<'EOF'
git:
  openspec_tracked: false
EOF
    # Symlink _lib for project_config.sh
    mkdir -p _lib
    ln -sfn "$REPO_ROOT/_lib/project_config.sh" _lib/project_config.sh
    git add .rddf/project.yaml _lib/project_config.sh
    git commit -q -m "add project.yaml with openspec_tracked=false"

    PRE_LOG_COUNT=$(git log --oneline | wc -l)

    # Invoke helper directly (NOT via archive_change)
    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    [ "$status" -eq 0 ]

    # No new commit
    POST_LOG_COUNT=$(git log --oneline | wc -l)
    [ "$POST_LOG_COUNT" -eq "$PRE_LOG_COUNT" ]

    # Stdout contains SKIPPED + openspec_tracked=false
    [[ "$output" == *"SKIPPED"* ]]
    [[ "$output" == *"openspec_tracked=false"* ]]
}

@test "commit_archive_moves: openspec_tracked=false takes precedence over dirty tree" {
    cd "$BATS_TEST_TMPDIR"
    git init -q
    git config user.email "t@t.t"
    git config user.name "t"
    # project_yaml_get reads PROJECT_ROOT (env) — point at bats temp dir
    export PROJECT_ROOT="$(pwd)"

    # No tracked openspec files at all — greenfield false-mode
    mkdir -p .rddf
    cat > .rddf/project.yaml <<'EOF'
git:
  openspec_tracked: false
EOF
    mkdir -p _lib
    ln -sfn "$REPO_ROOT/_lib/project_config.sh" _lib/project_config.sh
    git add .rddf/ _lib/
    git commit -q -m "init"

    # Even with completely dirty working tree, openspec_tracked=false wins
    mkdir -p openspec/changes/my-change
    echo "dirty" > openspec/changes/my-change/.openspec.yaml

    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    [ "$status" -eq 0 ]
    [[ "$output" == *"SKIPPED"* ]]

    # No new commit created
    [ "$(git log --oneline | wc -l)" -eq 1 ]
}

@test "commit_archive_moves: change dir never tracked -> archive commit still produced" {
    cd "$BATS_TEST_TMPDIR"
    git init -q
    git config user.email "t@t.t"
    git config user.name "t"
    mkdir -p openspec/changes/my-change openspec/specs openspec/changes/archive
    echo "tracked" > openspec/specs/my-cap.md
    echo "untracked" > openspec/changes/my-change/tasks.md
    git add openspec/specs
    git commit -q -m "init"
    # simulate openspec archive: change dir moved away (never tracked)
    mkdir -p openspec/changes/archive/2026-07-15-my-change
    mv openspec/changes/my-change/tasks.md openspec/changes/archive/2026-07-15-my-change/
    rmdir openspec/changes/my-change

    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    [ "$status" -eq 0 ]
    [ "$(git log -1 --format=%s)" = "archive(my-change): archive completed" ]
    git ls-files --error-unmatch openspec/changes/archive/2026-07-15-my-change/tasks.md
    [ -z "$(git status --porcelain)" ]
}

@test "commit_archive_moves: no openspec/specs dir -> still commits" {
    cd "$BATS_TEST_TMPDIR"
    git init -q
    git config user.email "t@t.t"
    git config user.name "t"
    mkdir -p openspec/changes/my-change openspec/changes/archive
    echo "x" > openspec/changes/my-change/tasks.md
    git add openspec/
    git commit -q -m "init"
    mkdir -p openspec/changes/archive/2026-07-15-my-change
    mv openspec/changes/my-change/tasks.md openspec/changes/archive/2026-07-15-my-change/
    rmdir openspec/changes/my-change

    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    [ "$status" -eq 0 ]
    [ "$(git log -1 --format=%s)" = "archive(my-change): archive completed" ]
    [ -z "$(git status --porcelain)" ]
}

@test "commit_archive_moves: gitignored archive path -> failure names the path" {
    cd "$BATS_TEST_TMPDIR"
    git init -q
    git config user.email "t@t.t"
    git config user.name "t"
    printf 'openspec/changes/\n' > .gitignore
    mkdir -p openspec/changes/my-change openspec/changes/archive
    echo "x" > openspec/changes/my-change/tasks.md
    git add .gitignore
    git commit -q -m "init"
    mkdir -p openspec/changes/archive/2026-07-15-my-change
    mv openspec/changes/my-change/tasks.md openspec/changes/archive/2026-07-15-my-change/
    rmdir openspec/changes/my-change

    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    # failure must be visible: the offending pathspec is named
    [[ "$output" == *"openspec/changes/archive/"* ]]
    # failure must not leave a commit behind
    [ "$(git log --oneline | wc -l)" -eq 1 ]
}

@test "commit_archive_moves: emits ARCHIVE_COMMIT_SHA on success" {
    cd "$BATS_TEST_TMPDIR"
    git init -q
    git config user.email "t@t.t"
    git config user.name "t"
    mkdir -p openspec/changes/archive openspec/specs
    echo "x" > openspec/specs/my-cap.md
    git add openspec/
    git commit -q -m "init"
    echo "y" > openspec/specs/other.md

    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    [ "$status" -eq 0 ]
    [[ "$output" == *"ARCHIVE_COMMIT_SHA="* ]]
    local sha
    sha="$(printf '%s\n' "$output" | sed -n 's/^ARCHIVE_COMMIT_SHA=//p' | tail -n1)"
    [ "$sha" = "$(git rev-parse HEAD)" ]
}

@test "commit_archive_moves: no ARCHIVE_COMMIT_SHA when skipped" {
    cd "$BATS_TEST_TMPDIR"
    git init -q
    git config user.email "t@t.t"
    git config user.name "t"
    mkdir -p openspec/changes/my-change
    echo "x" > openspec/changes/my-change/.openspec.yaml
    git add openspec/
    git commit -q -m "init"
    export SKIP_ARCHIVE_AUTO_COMMIT=yes
    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    [[ "$output" != *"ARCHIVE_COMMIT_SHA="* ]]
}

@test "commit_archive_moves: dirty check uses main_root (caller CWD is a subdir)" {
    cd "$BATS_TEST_TMPDIR"
    git init -q
    git config user.email "t@t.t"
    git config user.name "t"
    mkdir -p openspec/changes/archive openspec/specs sub
    echo "x" > openspec/specs/my-cap.md
    git add openspec/
    git commit -q -m "init"
    # 调用方 CWD 是子目录，且子目录脏（main 仓干净 ⇒ 无事可做）
    echo "dirty" > sub/local.txt
    cd sub
    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$BATS_TEST_TMPDIR"
    [ "$(git -C "$BATS_TEST_TMPDIR" log --oneline | wc -l)" -eq 1 ]
}

@test "source guard: the single git-add with 3 pathspecs is gone (per-path staging)" {
    # 旧退化形态：一条 `git add` 带 3 个 pathspec（pathspec 全有或全无 ⇒ 整条失败）
    ! grep -qE 'git add \\$' "$REPO_ROOT/_lib/archive.sh"
    # 逐路径 add 的形态必须在场
    grep -q 'git add -- "$_rel"' "$REPO_ROOT/_lib/archive.sh"
}

@test "commit_archive_moves: an unrelated active change's dirty file is NOT in the archive commit" {
    cd "$BATS_TEST_TMPDIR"
    git init -q
    git config user.email "t@t.t"
    git config user.name "t"
    mkdir -p openspec/changes/other-change openspec/specs openspec/changes/archive
    echo "tracked" > openspec/specs/my-cap.md
    echo "other" > openspec/changes/other-change/tasks.md
    git add openspec/
    git commit -q -m "init"
    # 另一个 active change 的脏改动（未跟踪 + 已修改各一）
    echo "dirty-untracked" > openspec/changes/other-change/new-dirty.md
    echo "dirty-modified" >> openspec/changes/other-change/tasks.md
    # 模拟 openspec archive：本次 change 的归档副本就位
    mkdir -p openspec/changes/archive/2026-07-15-my-change
    echo "archived" > openspec/changes/archive/2026-07-15-my-change/tasks.md

    source "$REPO_ROOT/_lib/archive.sh"
    run commit_archive_moves "my-change" "$(pwd)"
    [ "$status" -eq 0 ]

    # 归档提交只含本次归档产物：无关 change 的脏文件不在其中
    git show --name-only --format="" HEAD | grep -q "openspec/changes/archive/2026-07-15-my-change/tasks.md"
    ! git show --name-only --format="" HEAD | grep -q "other-change"
}
