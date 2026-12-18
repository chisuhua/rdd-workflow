#!/usr/bin/env bats
# test_phase25_refreshes_task_snapshot.bats
#
# fix-iteration-tasks-snapshot-midflow: P2.5 refreshes iteration.json task
# snapshot (post-P2 / pre-review checkpoint) so rddf iteration / AUTO-SPRINT
# are not stale. Must use authoritative (worktree) tasks root and be fail-open.

load ../test_helper

setup() {
  TEST_REPO=$(mktemp -d)
  cd "$TEST_REPO"
  mkdir -p .rddf/state/builder openspec/changes/c1
  ln -s "$REPO_ROOT/_lib" "$TEST_REPO/_lib"
  ln -s "$REPO_ROOT/skills" "$TEST_REPO/skills"
  printf -- '- [x] a\n- [x] b\n- [x] c\n- [ ] d\n- [ ] e\n' > openspec/changes/c1/tasks.md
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
  # iteration.json with stale 0/5
  REPO_ROOT="$REPO_ROOT" TEST_REPO="$TEST_REPO" python3 - <<'PY'
import sys, os
sys.path.insert(0, os.environ["REPO_ROOT"])
from skills._lib import iteration as it
data = it.create_empty("phase-2")
data = it.add_or_update_change(data, name="c1", status="in_worktree", tasks_done=0, tasks_total=5)
it.save(os.environ["TEST_REPO"], data)
PY
}

teardown() {
  cd /
  rm -rf "$TEST_REPO"
}

_run() {
  PROJECT_ROOT="$TEST_REPO" bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh" "$@"
}

_read_snapshot() {
  python3 - <<PY
import json
d=json.load(open("$TEST_REPO/.rddf/state/iteration.json"))
c=[x for x in d["changes"] if x["name"]=="c1"][0]
print(c.get("tasks_done"), c.get("tasks_total"), c.get("status"))
PY
}

# AC-1: P2.5 前刷新 snapshot
@test "phase2.5: refreshes iteration task snapshot before review" {
  run _run c1 --auto-approve
  [ "$status" -eq 0 ]
  result="$(_read_snapshot)"
  [ "$result" = "3 5 in_worktree" ]
}

# AC-2: worktree 权威根
@test "phase2.5: refresh uses authoritative worktree tasks copy" {
  # make TEST_REPO a git repo and create a real worktree
  cd "$TEST_REPO"
  git init -q
  git config user.email t@t.com
  git config user.name t
  printf '_lib\nskills\n' > .gitignore
  git add -A
  git commit -q -m init
  git worktree add -q -b openspec/c1 "$TEST_REPO/wt-c1"
  mkdir -p "$TEST_REPO/wt-c1/openspec/changes/c1"
  # main repo stays 0/5
  printf -- '- [ ] a\n- [ ] b\n- [ ] c\n- [ ] d\n- [ ] e\n' > openspec/changes/c1/tasks.md
  # worktree has 3/5
  printf -- '- [x] a\n- [x] b\n- [x] c\n- [ ] d\n- [ ] e\n' > "$TEST_REPO/wt-c1/openspec/changes/c1/tasks.md"
  run _run c1 --auto-approve
  [ "$status" -eq 0 ]
  result="$(_read_snapshot)"
  [ "$result" = "3 5 in_worktree" ]
}

# AC-3: no iteration.json / missing entry / no tasks.md / no checkboxes => fail-open
@test "phase2.5: snapshot refresh is fail-open when iteration entry missing" {
  # remove c1 from iteration.json (direct write to bypass merge-on-save)
  TEST_REPO="$TEST_REPO" python3 - <<'PY'
import json, os
p=os.path.join(os.environ["TEST_REPO"], ".rddf/state/iteration.json")
d=json.load(open(p))
d["changes"]=[c for c in d["changes"] if c["name"]!="c1"]
open(p,'w').write(json.dumps(d))
PY
  run _run c1 --auto-approve
  [ "$status" -eq 0 ]
  [[ "$output" == *"review=merge"* ]]
  [[ "$output" == *"⚠️"* ]]
}

@test "phase2.5: snapshot refresh is fail-open when no tasks.md" {
  rm -f openspec/changes/c1/tasks.md
  run _run c1 --auto-approve
  [ "$status" -eq 0 ]
  [[ "$output" == *"review=merge"* ]]
}

# AC-4: idempotent / monotonic max (writer semantics)
@test "phase2.5: snapshot refresh keeps monotonic max (writer semantics)" {
  # first run records 3/5
  run _run c1 --auto-approve
  [ "$status" -eq 0 ]
  # now shrink disk count to 2/5
  printf -- '- [x] a\n- [x] b\n- [ ] c\n- [ ] d\n- [ ] e\n' > openspec/changes/c1/tasks.md
  run _run c1 --auto-approve
  [ "$status" -eq 0 ]
  result="$(_read_snapshot)"
  # writer keeps max(previous_done=3, done=2)=3
  [ "$result" = "3 5 in_worktree" ]
}
