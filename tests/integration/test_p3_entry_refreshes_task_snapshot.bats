#!/usr/bin/env bats
# test_p3_entry_refreshes_task_snapshot.bats
#
# AC-3（fix-archive-chain-guardrails）：tasks_done 刷新点与 P2.5 解耦。
# 不跑 P2.5、worktree tasks.md 为 7/7 时，P3 入口（archive_gate_check，两条归档
# 路径共用）必须从 **worktree 权威根** 读 tasks.md 刷新 iteration.json；
# change 不在 iteration.json 时保留既有 warning 语义（不静默）。

load ../test_helper

setup() {
  TEST_REPO=$(mktemp -d)
  cd "$TEST_REPO"
  git init -q -b master
  git config user.email t@t.invalid
  git config user.name tester
  mkdir -p .rddf/state/builder .rddf/state/verifier openspec/changes/c1
  ln -s "$REPO_ROOT/_lib" _lib
  ln -s "$REPO_ROOT/skills" skills
  printf '# c1\n' > openspec/changes/c1/proposal.md
  printf -- '- [ ] t1\n- [ ] t2\n- [ ] t3\n- [ ] t4\n- [ ] t5\n- [ ] t6\n- [ ] t7\n' \
    > openspec/changes/c1/tasks.md
  printf '{"execution_mode_decision":{"mode":"worktree"}}\n' \
    > .rddf/state/builder/c1.json
  git add -A
  git commit -q -m fixture
  git worktree add -q -b openspec/c1 "$TEST_REPO/.rddf/wt/c1" 2>/dev/null || {
    mkdir -p "$TEST_REPO/.rddf/wt"
    git worktree add -q -b openspec/c1 "$TEST_REPO/.rddf/wt/c1"
  }
  # main repo stays 0/7, worktree is 7/7 (the authoritative copy)
  printf -- '- [x] t1\n- [x] t2\n- [x] t3\n- [x] t4\n- [x] t5\n- [x] t6\n- [x] t7\n' \
    > "$TEST_REPO/.rddf/wt/c1/openspec/changes/c1/tasks.md"
  REPO_ROOT="$REPO_ROOT" TEST_REPO="$TEST_REPO" python3 - <<'PY'
import os, sys
sys.path.insert(0, os.environ["REPO_ROOT"])
from skills._lib import iteration as it
data = it.create_empty("phase-2")
data = it.add_or_update_change(data, name="c1", status="in_worktree", tasks_done=0, tasks_total=7)
it.save(os.environ["TEST_REPO"], data)
PY
}

teardown() {
  cd /
  git -C "$TEST_REPO" worktree remove --force "$TEST_REPO/.rddf/wt/c1" >/dev/null 2>&1 || true
  git -C "$TEST_REPO" worktree prune >/dev/null 2>&1 || true
  rm -rf "$TEST_REPO"
}

@test "AC-3: P3 entry refreshes tasks_done from the authoritative worktree root without P2.5" {
  run bash -c "cd '$TEST_REPO' && source '$REPO_ROOT/_lib/archive.sh' && archive_gate_check c1 '$TEST_REPO/.rddf/wt/c1'"
  python3 - <<PY
import json
d=json.load(open("$TEST_REPO/.rddf/state/iteration.json"))
c=[x for x in d["changes"] if x["name"]=="c1"][0]
assert c["tasks_done"] == 7, c
assert c["tasks_total"] == 7, c
PY
}

@test "AC-3 (lightweight mode): P3 entry refreshes from the main repo copy when no worktree exists" {
  git -C "$TEST_REPO" worktree remove --force "$TEST_REPO/.rddf/wt/c1"
  git -C "$TEST_REPO" branch -D openspec/c1 >/dev/null
  printf -- '- [x] t1\n- [x] t2\n- [x] t3\n- [x] t4\n- [x] t5\n- [x] t6\n- [x] t7\n' \
    > "$TEST_REPO/openspec/changes/c1/tasks.md"
  run bash -c "cd '$TEST_REPO' && source '$REPO_ROOT/_lib/archive.sh' && archive_gate_check c1 '$TEST_REPO'"
  python3 - <<PY
import json
d=json.load(open("$TEST_REPO/.rddf/state/iteration.json"))
c=[x for x in d["changes"] if x["name"]=="c1"][0]
assert c["tasks_done"] == 7, c
PY
}

@test "AC-3: change missing from iteration.json keeps the existing warning" {
  python3 - <<PY
import json
p="$TEST_REPO/.rddf/state/iteration.json"
d=json.load(open(p))
d["changes"]=[c for c in d["changes"] if c["name"]!="c1"]
open(p,"w").write(json.dumps(d))
PY
  run bash -c "cd '$TEST_REPO' && source '$REPO_ROOT/_lib/archive.sh' && archive_gate_check c1 '$TEST_REPO/.rddf/wt/c1' 2>&1"
  [[ "$output" == *"not in iteration.json"* ]]
}
