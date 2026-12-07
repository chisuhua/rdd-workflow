#!/usr/bin/env bats
# tests/integration/test_verifier_context_anchor.bats
#
# fix-verifier-staged-context-anchor — the staged verification context must
# carry the implementation BRANCH TIP as `codebase_commit`, because that is
# the anchor the archive gate compares against (`_lib/archive.sh` resolves
# `openspec/<change>`). A HEAD value (e.g. a merge commit) is never accepted
# by that gate, so handing HEAD to the agent makes it write a cache the gate
# rejects as stale.
#
# Cases:
#   1. --stage without an implementation branch → codebase_commit is null
#      (NOT HEAD) + a visible warning
#   2. --stage with a branch → codebase_commit == branch tip, no warning
#   3. end-to-end: the context's codebase_commit is ACCEPTED by
#      archive_gate_check ("Reusing verifier verdict cache", not "stale");
#      the same fixture with a HEAD-valued cache MUST go stale (discriminating
#      power — otherwise the assertion is a fake green light)

load ../test_helper

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    export REPO_ROOT
    TEST_TMP="$(mktemp -d)"
    export TEST_TMP
    MAIN="$TEST_TMP/main"
    WT="$TEST_TMP/wt"
    export MAIN WT
    mkdir -p "$MAIN"
    git -C "$MAIN" init -q -b main
    git -C "$MAIN" config user.email t@t.invalid
    git -C "$MAIN" config user.name tester
    printf 'base\n' > "$MAIN/base.txt"
    git -C "$MAIN" add -A
    git -C "$MAIN" commit -q -m init
}

teardown() {
    rm -rf "$TEST_TMP"
}

# _artifacts <root> <change> — proposal (with an AC section) + tasks (one done)
_artifacts() {
    local root="$1" name="$2"
    mkdir -p "$root/openspec/changes/$name"
    printf '## Acceptance Criteria\n\n- AC-1: works\n' \
        > "$root/openspec/changes/$name/proposal.md"
    printf -- '## Tasks\n\n- [x] task one\n' > "$root/openspec/changes/$name/tasks.md"
}

# _seed_cache <root> <change> <sha>
_seed_cache() {
    local root="$1" name="$2" sha="$3"
    mkdir -p "$root/.rddf/state/verifier"
    CACHE="$root/.rddf/state/verifier/.ac-verdict-$name.json" SHA="$sha" python3 - <<'PY'
import json, os
json.dump({
    "schema_version": 2, "version": 2, "change": os.environ["CACHE"].split("/")[-1][len(".ac-verdict-"):-len(".json")],
    "codebase_commit": os.environ["SHA"],
    "verdict": [{"ac_id": "AC-1", "status": "pass", "confidence": 0.95,
                 "evidence": [{"tool": "Grep", "query": "x",
                               "result_summary": "y"}], "reasoning": "ok"}],
    "verification_state": "passed", "failed_acs": [],
}, open(os.environ["CACHE"], "w"))
PY
}

# _stage <root> <change> — drive the --stage entry point (no PATH dependency)
_stage() {
    local root="$1" name="$2"
    run env RDDF_PROJECT_ROOT="$root" python3 "$REPO_ROOT/_lib/cli/rdd_verify_cmd.py" --stage "$name"
}

# _context_sha <root> <change> — the codebase_commit the agent would copy
_context_sha() {
    local root="$1" name="$2"
    run python3 -c "
import json
d = json.load(open('$root/.rddf/state/verifier/rdd-verify-context-$name.json'))
print(d['codebase_commit'])
"
}

@test "anchor: --stage without an implementation branch → null (not HEAD) + a visible warning" {
    _artifacts "$MAIN" probe
    git -C "$MAIN" add -A
    git -C "$MAIN" commit -q -m "seed probe"

    _stage "$MAIN" probe
    [ "$status" -eq 0 ]
    [[ "$output" == *"openspec/probe"* ]]
    [[ "$output" == *"不存在"* ]]

    _context_sha "$MAIN" probe
    [ "$output" = "None" ]
}

@test "anchor: --stage with an implementation branch → branch tip, no warning" {
    _artifacts "$MAIN" probe
    git -C "$MAIN" add -A
    git -C "$MAIN" commit -q -m "seed probe"
    git -C "$MAIN" checkout -q -b openspec/probe
    printf 'impl\n' > "$MAIN/impl.txt"
    git -C "$MAIN" add -A
    git -C "$MAIN" commit -q -m "impl"
    local tip
    tip=$(git -C "$MAIN" rev-parse openspec/probe)
    git -C "$MAIN" checkout -q main

    _stage "$MAIN" probe
    [ "$status" -eq 0 ]
    [[ "$output" != *"不存在"* ]]

    _context_sha "$MAIN" probe
    [ "$output" = "$tip" ]
}

@test "anchor: the context's commit is ACCEPTED by archive_gate_check (and HEAD is not)" {
    # Real linked worktree on the implementation branch; the artifacts live in
    # the WORKTREE (= the gate root), the main repo gets one more commit so
    # HEAD != branch tip (otherwise the assertion has no discriminating power).
    git -C "$MAIN" worktree add -q "$WT" -b openspec/probe
    _artifacts "$WT" probe
    git -C "$WT" add -A
    git -C "$WT" commit -q -m "impl"
    local tip head
    tip=$(git -C "$MAIN" rev-parse openspec/probe)
    # main moves forward → HEAD != tip
    printf 'main move\n' > "$MAIN/main-move.txt"
    git -C "$MAIN" add -A
    git -C "$MAIN" commit -q -m "main move"
    head=$(git -C "$MAIN" rev-parse HEAD)
    [ "$tip" != "$head" ]
    # the main repo needs the proposal too (the --stage entry resolves it there)
    _artifacts "$MAIN" probe
    git -C "$MAIN" add -A
    git -C "$MAIN" commit -q -m "seed probe in main"

    # 1) the agent stages the context → reads codebase_commit from it
    _stage "$MAIN" probe
    [ "$status" -eq 0 ]
    _context_sha "$MAIN" probe
    [ "$output" = "$tip" ]

    # 2) the agent writes the cache with THAT value → the gate reuses it
    _seed_cache "$WT" probe "$tip"
    run bash -c "source '$REPO_ROOT/_lib/archive.sh' && archive_gate_check 'probe' '$WT'"
    [ "$status" -eq 0 ]
    [[ "$output" == *"Reusing verifier verdict cache"* ]]
    [[ "$output" != *"stale"* ]]

    # 3) discriminating power: the same fixture with a HEAD-valued cache is stale
    _seed_cache "$WT" probe "$head"
    run bash -c "source '$REPO_ROOT/_lib/archive.sh' && archive_gate_check 'probe' '$WT'"
    [[ "$output" == *"stale"* ]]
}

@test "anchor: --stage without a proposal → exit 2 and NO branch warning" {
    # Nothing was staged ⇒ there is no anchor to warn about; a branch warning
    # here would be misleading (the change does not even exist on disk).
    _stage "$MAIN" probe
    [ "$status" -eq 2 ]
    [[ "$output" != *"不存在"* ]]
}
