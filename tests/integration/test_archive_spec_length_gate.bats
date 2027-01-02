#!/usr/bin/env bats
# test_archive_spec_length_gate.bats
#
# AC-6 / AC-7（fix-archive-chain-guardrails）：归档后 spec 体量门。
# - 归档把某 Requirement 推过 500 ⇒ 门点名（spec id + requirements[N] + 字符数）
#   + 冻结清单更新指引；**归档已完成（不回滚）**；
# - change 已归档后重跑 ⇒ 不重复归档；
# - worktree 路径与 lightweight 路径同形。

load ../test_helper

setup() {
  REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
  export REPO_ROOT
  TEST_TMP="$(mktemp -d)"
  export TEST_TMP
  cd "$TEST_TMP"
  git init -q -b master
  git config user.email t@t.invalid
  git config user.name tester

  mkdir -p .rddf/state/builder .rddf/state/verifier .rddf/plans openspec/changes/demo bin tests/unit _lib
  ln -sfn "$REPO_ROOT/_lib/project_config.sh" _lib/project_config.sh
  # mirrors this repo's shape: openspec/ + .rddf/state/ are not tracked
  cat > .gitignore <<'GI'
openspec/
.rddf/state/
_lib/
GI
  printf '# demo\n\n## Acceptance\n\n- [ ] AC one\n' > openspec/changes/demo/proposal.md
  printf '## Tasks\n\n- [x] task one\n' > openspec/changes/demo/tasks.md
  # frozen guard fixture: _very_long_for reports one very-long requirement (no CLI).
  cat > tests/unit/test_spec_requirement_length.py <<'PY'
FROZEN_VERY_LONG = {}
def _very_long_for(specs_dir):
    return {"demo": ["requirements[0]"]}
PY
  # openspec stub: archive moves the change dir and writes a >500-char spec
  cat > bin/openspec <<'SH'
#!/bin/sh
case "$1" in
  archive)
    name="${2:-}"
    dest="openspec/changes/archive/2026-01-01-${name}"
    mkdir -p "$dest" "openspec/specs/${name}"
    if [ -d "openspec/changes/${name}" ]; then
      for f in openspec/changes/"${name}"/*; do
        [ -e "$f" ] && mv "$f" "$dest/"
      done
      rmdir "openspec/changes/${name}" 2>/dev/null || true
    fi
    {
      printf '# %s\n\n## Requirements\n\n### Requirement: R0\n' "$name"
      i=0
      while [ "$i" -lt 501 ]; do printf 'x'; i=$((i + 1)); done
      printf '\n\n#### Scenario: s\n- **WHEN** w\n- **THEN** t\n'
    } > "openspec/specs/${name}/spec.md"
    ;;
  *)
    exit 0
    ;;
esac
exit 0
SH
  chmod +x bin/openspec
  git add -A
  git commit -q -m fixture
  export PROJECT_ROOT="$TEST_TMP"
  export PATH="$TEST_TMP/bin:$PATH"
}

teardown() {
  cd /
  git -C "$TEST_TMP" worktree prune >/dev/null 2>&1 || true
  rm -rf "$TEST_TMP"
}

_handoff() {
  local mode="$1"
  cat > .rddf/state/builder/demo.json <<JSON
{
  "schema": "builder-handoff-v1", "version": 1, "owner": "rdd-builder",
  "change_name": "demo", "current_phase": "phase-1",
  "execution_mode_decision": {"mode": "$mode", "reason": "fixture"}
}
JSON
}

_seed_iteration() {
  cat > .rddf/state/iteration.json <<'JSON'
{"version": 7, "updated_at": "2026-01-01T00:00:00Z", "current_phase": "phase-2",
 "changes": [{"name": "demo", "status": "in_worktree", "phase": "phase-2",
              "category": "general", "priority": "P1", "added_at": "2026-01-01T00:00:00Z",
              "tasks_done": 1, "tasks_total": 1}]}
JSON
}

_write_cache() {
  local sha="$1"
  mkdir -p .rddf/state/verifier
  SHA="$sha" python3 - <<'PY'
import json, os
json.dump({
    "schema_version": 2, "version": 2, "change": "demo",
    "codebase_commit": os.environ["SHA"],
    "verdict": [{"ac_id": "AC-1", "description": "a", "status": "pass",
                 "confidence": 0.9, "evidence": [], "reasoning": "fixture"}],
    "verification_state": "passed", "failed_acs": [],
}, open(".rddf/state/verifier/.ac-verdict-demo.json", "w"))
PY
}

_fixture_lightweight() {
  _handoff lightweight
  _seed_iteration
  local base
  base=$(git rev-parse master)
  git checkout -q -b openspec/demo master
  echo impl > impl.py
  git add impl.py
  git commit -q -m "feat(demo): implementation"
  git checkout -q master
  BASE_SHA="$base" python3 - <<'PY'
import json, os
p = ".rddf/state/builder/demo.json"
d = json.load(open(p))
d.setdefault("execution_mode_decision", {})["branch_base_sha"] = os.environ["BASE_SHA"]
json.dump(d, open(p, "w"), indent=2)
PY
  _write_cache "$(git rev-parse openspec/demo)"
}

_fixture_worktree() {
  _handoff worktree
  _seed_iteration
  local wt="$TEST_TMP/.rddf/wt/demo"
  git worktree add -q -b openspec/demo "$wt" master
  mkdir -p "$wt/openspec/changes/demo"
  cp openspec/changes/demo/proposal.md "$wt/openspec/changes/demo/"
  cp openspec/changes/demo/tasks.md "$wt/openspec/changes/demo/"
  echo impl > "$wt/impl.py"
  git -C "$wt" add impl.py openspec/changes/demo/proposal.md openspec/changes/demo/tasks.md 2>/dev/null || true
  git -C "$wt" commit -q -m "feat(demo): implementation" --allow-empty
  _write_cache "$(git -C "$wt" rev-parse HEAD)"
}

_phase3() {
  run env PROJECT_ROOT="$TEST_TMP" SKIP_VERIFIER_CONTRACT=yes \
    bash "$REPO_ROOT/skills/rdd-builder/scripts/phase3_archive.sh" demo
}

@test "AC-6 lightweight: requirement pushed over 500 → exit 9 + named + archive already landed" {
  _fixture_lightweight
  _phase3
  [ "$status" -eq 9 ]
  [[ "$output" == *"demo"* ]]
  [[ "$output" == *"requirements[0]"* ]]
  [[ "$output" == *"501"* ]]
  [[ "$output" == *"字符"* ]]
  [[ "$output" == *"FROZEN_VERY_LONG"* ]]
  # the archive itself is complete and NOT rolled back
  [ -d openspec/changes/archive/2026-01-01-demo ]
  [ ! -d openspec/changes/demo ]
  run python3 -c "
import json
c=[x for x in json.load(open('.rddf/state/iteration.json'))['changes'] if x['name']=='demo'][0]
print(c['status'])
"
  [ "$output" = "archived" ]
  run python3 -c "
import json
d=json.load(open('.rddf/state/builder/demo.json'))
print(d.get('archive_status'), d.get('current_phase'))
"
  [ "$output" = "archived phase-3" ]
}

@test "AC-6: re-running P3 on an already archived change does not archive twice" {
  _fixture_lightweight
  _phase3
  [ "$status" -eq 9 ]
  _phase3
  [ "$status" -ne 0 ]
  run bash -c "ls -d openspec/changes/archive/*-demo | wc -l"
  [ "$(echo "$output" | tr -d ' ')" -eq 1 ]
}

@test "AC-7 worktree: same behaviour (exit 9, named, archive landed)" {
  _fixture_worktree
  _phase3
  [ "$status" -eq 9 ]
  [[ "$output" == *"requirements[0]"* ]]
  [[ "$output" == *"501"* ]]
  [ -d openspec/changes/archive/2026-01-01-demo ]
  run python3 -c "
import json
c=[x for x in json.load(open('.rddf/state/iteration.json'))['changes'] if x['name']=='demo'][0]
print(c['status'])
"
  [ "$output" = "archived" ]
  run python3 -c "
import json
d=json.load(open('.rddf/state/builder/demo.json'))
print(d.get('archive_status'))
"
  [ "$output" = "archived" ]
}

@test "AC-6: gate passes (exit 0) when the frozen list already contains the very-long entry" {
  _fixture_lightweight
  cat > tests/unit/test_spec_requirement_length.py <<'PY'
FROZEN_VERY_LONG = {"demo": ["requirements[0]"]}
def _very_long_for(specs_dir):
    return {"demo": ["requirements[0]"]}
PY
  _phase3
  [ "$status" -eq 0 ]
  [[ "$output" != *"spec 体量门报红"* ]]
}
