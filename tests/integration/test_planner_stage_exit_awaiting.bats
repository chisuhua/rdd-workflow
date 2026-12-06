#!/usr/bin/env bats
# tests/integration/test_planner_stage_exit_awaiting.bats
# `fix-planner-stage-exit-awaiting-and-suggestions-sweep`: the planner stage
# exit wrote `awaiting_builder` entries as "add-<change>" — for a change whose
# name already starts with "add-" that became "add-add-<name>", and for a name
# without the prefix it invented one. The builder P0 gate looks the change up
# by its EXACT name ⇒ the entry was never found.

load test_helper

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    export REPO_ROOT
    FIXTURE="$(mktemp -d)"
    mkdir -p "$FIXTURE/.rddf/state" "$FIXTURE/openspec/changes"
    printf '# roadmap\n' > "$FIXTURE/.rddf/roadmap.md"
    printf '{"recommended_route": "simple", "active_projects": []}\n' \
        > "$FIXTURE/.rddf/state/.planner-state.json"
}

teardown() {
    cd /
    rm -rf "$FIXTURE"
}

_run_stage_exit() {
    local name="$1"
    mkdir -p "$FIXTURE/openspec/changes/$name"
    # `python3 -m _lib.planner_handoff` resolves the package from the CWD ⇒
    # run it from the repo root, with PROJECT_ROOT pointing at the fixture.
    # `run` so that $status/$output belong to THIS invocation.
    run bash -c "cd '$REPO_ROOT' && PROJECT_ROOT='$FIXTURE' bash '$REPO_ROOT/skills/rdd-planner/scripts/planner_stage_exit.sh' '$name'"
}

_awaiting() {
    python3 -c "
import json
print(json.dumps(json.load(open('$FIXTURE/.rddf/state/.planner-handoff.json'))['awaiting_builder']))
"
}

@test "awaiting_builder keeps a change name that already starts with add-" {
    _run_stage_exit "add-worktree-mode-chain-e2e"
    [ "$status" -eq 0 ]
    run _awaiting
    [[ "$output" == *'"add-worktree-mode-chain-e2e"'* ]]
    [[ "$output" != *"add-add-"* ]]
}

@test "awaiting_builder keeps a change name without the add- prefix" {
    _run_stage_exit "own-planner-handoff-archive-prune"
    [ "$status" -eq 0 ]
    run _awaiting
    [[ "$output" == *'"own-planner-handoff-archive-prune"'* ]]
    [[ "$output" != *"add-own-planner"* ]]
}
