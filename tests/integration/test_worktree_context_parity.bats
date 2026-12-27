#!/usr/bin/env bats
# tests/integration/test_worktree_context_parity.bats
#
# P2 上下文子树 carry + parity（change add-worktree-context-parity-check）：
#   `.rddf/project.yaml` 的 `git.context_paths` 声明「被 gitignore 但被仓内判据依赖」
#   的子树 ⇒ 建 worktree 时只补缺失、不覆盖、不删除；parity 缺失可检出；
#   `RDDF_CONTEXT_CARRY=0` 仅测试开关（判别力）。

load ../test_helper

setup() {
  TEST_REPO=$(mktemp -d "$BATS_TMPDIR/wtctx-XXXXXX")
  cd "$TEST_REPO"
  git init -q -b master
  git config user.email "t@t"
  git config user.name "T"
  echo x > a
  git add a
  git commit -q -m init
  mkdir -p .rddf/plans .rddf/state/builder openspec/changes/add-x/specs/cap
  printf '## Tasks\n\n- [ ] task one\n' > openspec/changes/add-x/tasks.md
  printf '## ADDED Requirements\n\n### Requirement: r\n' > openspec/changes/add-x/specs/cap/spec.md
  printf '## Plan\n\n- [ ] step one\n' > .rddf/plans/add-x.md
  cat > .rddf/project.yaml <<'YAML'
git:
  openspec_tracked: false
YAML
  printf 'openspec/changes/archive/\n' > .gitignore
  mkdir -p openspec/changes/archive/2026-01-01-old
  printf 'old archive doc\n' > openspec/changes/archive/2026-01-01-old/note.md
  printf 'second doc\n' > openspec/changes/archive/2026-01-01-old/extra.md
  git add -A
  git commit -q -m artifacts
  BASE_SHA="$(git rev-parse HEAD)"
  cat > .rddf/state/builder/add-x.json <<JSON
{
  "schema": "builder-handoff-v1",
  "version": 1,
  "owner": "rdd-builder",
  "change_name": "add-x",
  "current_phase": "phase-1",
  "execution_mode_decision": {"mode": "worktree", "branch_base_sha": "$BASE_SHA"}
}
JSON
  WT="$TEST_REPO/.rddf/wt/add-x"
}

teardown() {
  cd /
  rm -rf "$TEST_REPO"
}

# Declare the ignored archive subtree as a context path in the MAIN repo
# (uncommitted is fine — P2 reads the main working tree).
_declare_context_paths() {
  cat > "$TEST_REPO/.rddf/project.yaml" <<'YAML'
git:
  openspec_tracked: false
  context_paths:
    - openspec/changes/archive
YAML
}

_run_phase2() {
  PROJECT_ROOT="$TEST_REPO" bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_execute.sh" add-x
}

@test "context: declared subtree is carried into a fresh worktree (file set equals main)" {
  _declare_context_paths
  run _run_phase2
  [ "$status" -eq 0 ]
  [ -f "$WT/openspec/changes/archive/2026-01-01-old/note.md" ]
  [ -f "$WT/openspec/changes/archive/2026-01-01-old/extra.md" ]
  main_list="$(cd "$TEST_REPO/openspec/changes/archive" && find . -type f | sort)"
  wt_list="$(cd "$WT/openspec/changes/archive" && find . -type f | sort)"
  [ "$main_list" = "$wt_list" ]
}

@test "context: no declaration => no copy and no context output (negative precondition)" {
  run _run_phase2
  [ "$status" -eq 0 ]
  [ ! -d "$WT/openspec/changes/archive" ]
  [[ "$output" != *"上下文"* ]]
  [[ "$output" != *"context"* ]]
}

@test "context: RDDF_CONTEXT_CARRY=0 skips carry (discrimination / mutation)" {
  _declare_context_paths
  run env RDDF_CONTEXT_CARRY=0 PROJECT_ROOT="$TEST_REPO" \
    bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_execute.sh" add-x
  [ "$status" -eq 0 ]
  [ ! -f "$WT/openspec/changes/archive/2026-01-01-old/note.md" ]
  # default (unset) carries
  run _run_phase2
  [ "$status" -eq 0 ]
  [ -f "$WT/openspec/changes/archive/2026-01-01-old/note.md" ]
}

@test "context: P2 re-run keeps worktree edits, restores missing, never overwrites" {
  _declare_context_paths
  run _run_phase2
  [ "$status" -eq 0 ]
  printf 'wt-edited\n' > "$WT/openspec/changes/archive/2026-01-01-old/note.md"
  rm "$WT/openspec/changes/archive/2026-01-01-old/extra.md"
  run _run_phase2
  [ "$status" -eq 0 ]
  grep -q "wt-edited" "$WT/openspec/changes/archive/2026-01-01-old/note.md"
  [ -f "$WT/openspec/changes/archive/2026-01-01-old/extra.md" ]
  [[ "$output" == *"openspec/changes/archive/2026-01-01-old/note.md"* ]]
}

@test "context: context output goes to stderr only, stdout stays clean" {
  _declare_context_paths
  run bash -c "PROJECT_ROOT='$TEST_REPO' bash '$REPO_ROOT/skills/rdd-builder/scripts/phase2_execute.sh' add-x >'$TEST_REPO/out' 2>'$TEST_REPO/err'"
  [ "$status" -eq 0 ]
  ! grep -q "上下文" "$TEST_REPO/out"
  ! grep -q "context" "$TEST_REPO/out"
  grep -q "上下文 carry" "$TEST_REPO/err"
}

@test "context: invalid declared path is named on stderr and does not abort" {
  cat > "$TEST_REPO/.rddf/project.yaml" <<'YAML'
git:
  openspec_tracked: false
  context_paths:
    - openspec/changes/archive
    - does-not-exist-ctx
YAML
  run _run_phase2
  [ "$status" -eq 0 ]
  [[ "$output" == *"does-not-exist-ctx"* ]]
  [[ "$output" == *"无效"* ]]
  [ -f "$WT/openspec/changes/archive/2026-01-01-old/note.md" ]
}
