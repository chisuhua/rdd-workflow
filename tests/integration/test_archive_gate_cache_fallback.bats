#!/usr/bin/env bats
# verifier contract check ⇒ verdict-cache fallback (fix-archive-warning-signal-truth)

setup() {
  REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
  export REPO_ROOT
  TEST_TMP="$(mktemp -d)"
  cd "$TEST_TMP"
  git init -q
  git config user.email "t@t"
  git config user.name "T"
  mkdir -p openspec/changes/ch-x .rddf/state/verifier
  printf '## Acceptance\n- [ ] AC-1: a\n- [ ] AC-2: b\n' > openspec/changes/ch-x/proposal.md
  echo "- [x] task" > openspec/changes/ch-x/tasks.md
  git add . && git commit -q -m init
  git branch openspec/ch-x
  SHA=$(git rev-parse openspec/ch-x)
}

teardown() { rm -rf "$TEST_TMP"; }

_seed_cache() {  # $1 = codebase_commit, $2 = verdict json
  printf '{"schema_version":3,"change":"ch-x","codebase_commit":"%s","verdict":%s}\n' \
    "$1" "$2" > .rddf/state/verifier/.ac-verdict-ch-x.json
}

_run_contract() {
  # PROJECT_ROOT pins the python package root to THIS checkout (in a linked
  # worktree the global install symlinks to the main repo).
  local req="$1"
  run bash -c \
    "source '$REPO_ROOT/_lib/archive.sh' && PROJECT_ROOT='$REPO_ROOT' RDDF_REQUIRE_VERIFIER_CONTRACT='$req' verifier_contract_check ch-x '$TEST_TMP'"
}

@test "contract fallback: fresh complete cache ⇒ READY, no warning (default + strict)" {
  _seed_cache "$SHA" '[{"ac_id":"AC-1","status":"pass"},{"ac_id":"AC-2","status":"pass"}]'
  _run_contract no
  [ "$status" -eq 0 ]
  [ -z "$output" ]
  _run_contract yes
  [ "$status" -eq 0 ]
}

@test "contract fallback: no cache + no registry ⇒ exit 0 + warning in default, blocked in strict" {
  _run_contract no
  [ "$status" -eq 0 ]
  [[ "$output" == *"verification missing"* ]]
  _run_contract yes
  [ "$status" -ne 0 ]
}

@test "contract fallback: stale cache ⇒ blocked in strict, warns in default" {
  _seed_cache "0000000000000000000000000000000000000000" \
    '[{"ac_id":"AC-1","status":"pass"},{"ac_id":"AC-2","status":"pass"}]'
  _run_contract yes
  [ "$status" -ne 0 ]
  _run_contract no
  [ "$status" -eq 0 ]
  [[ "$output" == *"verification missing"* ]]
}

@test "contract fallback: incomplete cache is not READY" {
  _seed_cache "$SHA" '[{"ac_id":"AC-1","status":"pass"}]'
  _run_contract yes
  [ "$status" -ne 0 ]
}

@test "contract fallback: worktree gate root, cache in state root ⇒ READY" {
  WT="$TEST_TMP-wt"
  git worktree add -q -b openspec/wt-branch "$WT"
  mkdir -p "$WT/openspec/changes/ch-x"
  cp openspec/changes/ch-x/proposal.md "$WT/openspec/changes/ch-x/proposal.md"
  _seed_cache "$SHA" '[{"ac_id":"AC-1","status":"pass"},{"ac_id":"AC-2","status":"pass"}]'
  run bash -c \
    "source '$REPO_ROOT/_lib/archive.sh' && PROJECT_ROOT='$REPO_ROOT' RDDF_REQUIRE_VERIFIER_CONTRACT=yes verifier_contract_check ch-x '$WT'"
  [ "$status" -eq 0 ]
  rm -rf "$WT"
}
