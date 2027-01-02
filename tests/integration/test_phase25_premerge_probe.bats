#!/usr/bin/env bats
# test_phase25_premerge_probe.bats
#
# AC-1（fix-archive-chain-guardrails）：合入前置可见（visibility only）。
# P2.5 在 review 决策之前跑一个只读探针（复用 archive_premerge_check 三态）：
#   rc==1（未合入/拒绝态）⇒ P2.5 输出含可复制命令 + builder handoff 写 needs_manual_merge*
#   rc==2（无法判定）      ⇒ 只打印「无法判定」，**不写** needs_manual_merge
#   rc==0（已合入）        ⇒ 不写（并清除陈旧字段）
# 不跑 P3 也可见（AC-1 的核心）。

load ../test_helper

setup() {
  TEST_REPO=$(mktemp -d)
  cd "$TEST_REPO"
  git init -q -b master
  git config user.email t@t.invalid
  git config user.name tester
  mkdir -p .rddf/state/builder openspec/changes/c1
  ln -s "$REPO_ROOT/_lib" _lib
  ln -s "$REPO_ROOT/skills" skills
  printf -- '- [x] a\n' > openspec/changes/c1/tasks.md
  cat > .rddf/state/builder/c1.json <<'JSON'
{
  "schema": "builder-handoff-v1",
  "version": 1,
  "owner": "rdd-builder",
  "change_name": "c1",
  "current_phase": "phase-2",
  "execution_status": "running",
  "execution_mode_decision": {"mode": "lightweight", "reason": "fixture"}
}
JSON
  git add -A
  git commit -q -m fixture
  git checkout -q -b openspec/c1
  echo impl > impl.py
  git add impl.py
  git commit -q -m "feat(c1): impl"
  git checkout -q master
}

teardown() {
  cd /
  rm -rf "$TEST_REPO"
}

_run() {
  PROJECT_ROOT="$TEST_REPO" bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh" "$@"
}

_read_handoff() {
  python3 - <<PY
import json
d=json.load(open("$TEST_REPO/.rddf/state/builder/c1.json"))
print(json.dumps(d, ensure_ascii=False))
PY
}

@test "AC-1: unmerged branch at P2.5 prints copyable command and records needs_manual_merge" {
  run _run c1 --auto-approve
  [ "$status" -eq 0 ]
  [[ "$output" == *"merge --no-ff"* ]]
  [[ "$output" == *"openspec/c1"* ]]
  python3 - <<PY
import json
d=json.load(open("$TEST_REPO/.rddf/state/builder/c1.json"))
assert d.get("needs_manual_merge") is True, d
assert "openspec/c1" in str(d.get("needs_manual_merge_branch")), d
assert "merge --no-ff" in str(d.get("needs_manual_merge_command")), d
PY
}

@test "AC-1: cannot-decide (archive_premerge_check rc=2) does NOT write needs_manual_merge" {
  rm -rf "$TEST_REPO/.git"
  run _run c1 --auto-approve
  [ "$status" -eq 0 ]
  [[ "$output" == *"无法判定"* ]]
  python3 - <<PY
import json
d=json.load(open("$TEST_REPO/.rddf/state/builder/c1.json"))
assert "needs_manual_merge" not in d, d
PY
}

@test "AC-1: merged branch clears/does not write needs_manual_merge" {
  # run once while unmerged to seed the field, merge, then re-run: field must be gone
  run _run c1 --auto-approve
  [ "$status" -eq 0 ]
  python3 -c "import json;d=json.load(open('$TEST_REPO/.rddf/state/builder/c1.json'));assert d.get('needs_manual_merge') is True"
  git -C "$TEST_REPO" merge -q --no-ff -m "merge c1" openspec/c1
  run _run c1 --auto-approve
  [ "$status" -eq 0 ]
  python3 - <<PY
import json
d=json.load(open("$TEST_REPO/.rddf/state/builder/c1.json"))
assert "needs_manual_merge" not in d, d
assert "needs_manual_merge_branch" not in d, d
assert "needs_manual_merge_command" not in d, d
PY
}

@test "AC-1 (worktree mode): probe reports the same unmerged state and records needs_manual_merge" {
  # worktree mode: the probe passes wt_path to archive_premerge_check; a clean
  # unmerged worktree still yields state 1 → same output + handoff field.
  git -C "$TEST_REPO" worktree add -q "$TEST_REPO/.rddf/wt/c1" openspec/c1
  python3 - <<PY
import json
p = "$TEST_REPO/.rddf/state/builder/c1.json"
d = json.load(open(p))
d["execution_mode_decision"] = {"mode": "worktree", "reason": "fixture"}
json.dump(d, open(p, "w"), indent=2)
PY
  run _run c1 --auto-approve
  [ "$status" -eq 0 ]
  [[ "$output" == *"merge --no-ff"* ]]
  [[ "$output" == *"openspec/c1"* ]]
  python3 - <<PY
import json
d=json.load(open("$TEST_REPO/.rddf/state/builder/c1.json"))
assert d.get("needs_manual_merge") is True, d
assert "openspec/c1" in str(d.get("needs_manual_merge_branch")), d
PY
}
