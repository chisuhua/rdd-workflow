#!/usr/bin/env bats
# tests/integration/test_archive_planner_handoff_prune.bats
# `fix-archive-prune-log-escape`: the planner-handoff prune used to report a
# SUCCESS as a failure (bash quote escape ⇒ NameError ⇒ "剪枝跳过"), so the
# three states were indistinguishable. This file pins all three.

load test_helper

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    export REPO_ROOT
    FIXTURE="$(mktemp -d)"
    mkdir -p "$FIXTURE/.rddf/state"
}

teardown() {
    cd /
    rm -rf "$FIXTURE"
}

_write_handoff() {
    printf '{"awaiting_builder": [%s]}\n' "$1" > "$FIXTURE/.rddf/state/.planner-handoff.json"
}

@test "prune: a real prune reports success on stdout and no NameError on stderr" {
    _write_handoff '"demo-change"'
    run bash -c "source '$REPO_ROOT/_lib/archive.sh'; prune_planner_handoff_change demo-change '$FIXTURE'"
    [ "$status" -eq 0 ]
    [[ "$output" == *"已从 awaiting_builder / proposals_ready 移除 demo-change"* ]]
    [[ "$output" != *"is not defined"* ]]
    [[ "$output" != *"剪枝跳过"* ]]
    # the name is really gone from the handoff (not just logged)
    run grep -q "demo-change" "$FIXTURE/.rddf/state/.planner-handoff.json"
    [ "$status" -ne 0 ]
}

@test "prune: nothing to prune says nothing (no failure, no fake success)" {
    _write_handoff '"other-change"'
    run bash -c "source '$REPO_ROOT/_lib/archive.sh'; prune_planner_handoff_change demo-change '$FIXTURE'"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}

@test "prune: a real failure is greppable and never says 剪枝跳过" {
    # Inject a real failure: source a COPY of archive.sh from a directory whose
    # _lib/ is a REGULAR package (has __init__.py) without planner_handoff.py
    # ⇒ the import inside the payload fails (the globally installed _lib on
    # site-packages is shadowed by the regular package).
    mkdir -p "$FIXTURE/pkg/_lib"
    : > "$FIXTURE/pkg/_lib/__init__.py"
    cp "$REPO_ROOT/_lib/archive.sh" "$FIXTURE/pkg/_lib/archive.sh"
    run bash -c "cd '$FIXTURE' && source '$FIXTURE/pkg/_lib/archive.sh'; prune_planner_handoff_change demo-change '$FIXTURE'"
    [ "$status" -eq 0 ]
    [[ "$output" == *"剪枝失败"* ]]
    [[ "$output" != *"剪枝跳过"* ]]
    [[ "$output" != *"已从 awaiting_builder / proposals_ready 移除"* ]]
}
