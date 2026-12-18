#!/usr/bin/env bats
# test_phase25_review_noninteractive.bats
#
# fix-phase2-5-review-noninteractive: non-interactive EOF must fail fast with
# an actionable hint (exit 2) and must NOT write review_status. Pipe input and
# --auto-approve must keep working.

load ../test_helper

setup() {
  TEST_REPO=$(mktemp -d)
  cd "$TEST_REPO"
  mkdir -p .rddf/state/builder openspec/changes/c1
  # Make _lib importable for the handoff-writing python block.
  ln -s "$REPO_ROOT/_lib" "$TEST_REPO/_lib"
  printf -- '- [ ] a\n- [ ] b\n' > openspec/changes/c1/tasks.md
  cat > .rddf/state/builder/c1.json <<'JSON'
{
  "schema": "builder-handoff-v1",
  "version": 1,
  "owner": "rdd-builder",
  "change_name": "c1",
  "current_phase": "phase-2",
  "execution_status": "running"
}
JSON
}

teardown() {
  cd /
  rm -rf "$TEST_REPO"
}

_run() {
  PROJECT_ROOT="$TEST_REPO" bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh" "$@"
}

# AC-1: EOF 无输入 -> 快速失败 exit 2 + 提示 + 保留实现状态输出 + 不写 review_status
@test "phase2.5 noninteractive: EOF fails fast with hint and does not write review_status" {
  run _run c1 < /dev/null
  [ "$status" -eq 2 ]
  [[ "$output" == *"实现状态：tasks 0/2"* ]]
  [[ "$output" == *"--auto-approve"* ]]
  # review_status must not be written
  python3 -c "import json; d=json.load(open('$TEST_REPO/.rddf/state/builder/c1.json')); assert 'review_status' not in d, d"
}

# AC-2: 管道输入 1/2/3/4 保留
@test "phase2.5 noninteractive: pipe choice 1 merges (exit 0)" {
  run bash -c 'printf "1\n" | PROJECT_ROOT="'"$TEST_REPO"'" bash "'"$REPO_ROOT"'/skills/rdd-builder/scripts/phase2_5_review.sh" c1'
  [ "$status" -eq 0 ]
  [[ "$output" == *"review=merge"* ]]
  run python3 -c "import json; print(json.load(open('$TEST_REPO/.rddf/state/builder/c1.json'))['review_status'])"
  [ "$output" = "merge" ]
}

@test "phase2.5 noninteractive: pipe choice 2 revise (exit 5)" {
  run bash -c 'printf "2\n" | PROJECT_ROOT="'"$TEST_REPO"'" bash "'"$REPO_ROOT"'/skills/rdd-builder/scripts/phase2_5_review.sh" c1'
  [ "$status" -eq 5 ]
  [[ "$output" == *"review=revise"* ]]
  run python3 -c "import json; print(json.load(open('$TEST_REPO/.rddf/state/builder/c1.json'))['review_status'])"
  [ "$output" = "revise" ]
}

@test "phase2.5 noninteractive: pipe choice 3 abandon (exit 5)" {
  run bash -c 'printf "3\n" | PROJECT_ROOT="'"$TEST_REPO"'" bash "'"$REPO_ROOT"'/skills/rdd-builder/scripts/phase2_5_review.sh" c1'
  [ "$status" -eq 5 ]
  [[ "$output" == *"review=abandon"* ]]
}

@test "phase2.5 noninteractive: pipe choice 4 archive (exit 0)" {
  run bash -c 'printf "4\n" | PROJECT_ROOT="'"$TEST_REPO"'" bash "'"$REPO_ROOT"'/skills/rdd-builder/scripts/phase2_5_review.sh" c1'
  [ "$status" -eq 0 ]
  [[ "$output" == *"review=archive"* ]]
}

# AC-3: --auto-approve 不读 stdin
@test "phase2.5 noninteractive: --auto-approve merges even with /dev/null" {
  run _run c1 --auto-approve < /dev/null
  [ "$status" -eq 0 ]
  [[ "$output" == *"review=merge"* ]]
}

# AC-4: 空行/非法输入 -> exit 2；缺 change 名 -> exit 2
@test "phase2.5 noninteractive: invalid choice exits 2" {
  run bash -c 'printf "x\n" | PROJECT_ROOT="'"$TEST_REPO"'" bash "'"$REPO_ROOT"'/skills/rdd-builder/scripts/phase2_5_review.sh" c1'
  [ "$status" -eq 2 ]
  [[ "$output" == *"invalid choice"* ]]
}

@test "phase2.5 noninteractive: empty choice exits 2" {
  run bash -c 'printf "\n" | PROJECT_ROOT="'"$TEST_REPO"'" bash "'"$REPO_ROOT"'/skills/rdd-builder/scripts/phase2_5_review.sh" c1'
  [ "$status" -eq 2 ]
}

@test "phase2.5 noninteractive: missing change name exits 2" {
  run _run
  [ "$status" -eq 2 ]
  [[ "$output" == *"requires <change-name>"* ]]
}
