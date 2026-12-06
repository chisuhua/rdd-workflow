#!/usr/bin/env bats
# tests/integration/test_planner_handoff_archive_prune.bats
# `own-planner-handoff-archive-prune`: the planner handoff is the authority for
# stage recommendation; an ARCHIVED change must not stay in `proposals_ready`
# (nor in `awaiting_builder`) — the archive side is the single pruning site
# (ruling 2026-12-06).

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
    cat > "$FIXTURE/.rddf/state/.planner-handoff.json" <<JSON
{"schema": "planner-handoff-v1", "version": 1, "owner": "rdd-planner",
 "proposals_ready": ["demo-change", "demo-change-2", "live-change"],
 "awaiting_builder": ["demo-change"],
 "recommended_route": "complex"}
JSON
}

_read_lists() {
    python3 -c "
import json
d = json.load(open('$FIXTURE/.rddf/state/.planner-handoff.json'))
print(json.dumps({'ready': d.get('proposals_ready'), 'awaiting': d.get('awaiting_builder')}))
"
}

@test "archive side: both lists lose the archived change, similar names survive" {
    _write_handoff
    run bash -c "source '$REPO_ROOT/_lib/archive.sh'; prune_planner_handoff_change demo-change '$FIXTURE'"
    [ "$status" -eq 0 ]
    [[ "$output" == *"已从 awaiting_builder / proposals_ready 移除 demo-change"* ]]

    run _read_lists
    [ "$status" -eq 0 ]
    [[ "$output" == *'"ready": ["demo-change-2", "live-change"]'* ]]
    [[ "$output" == *'"awaiting": []'* ]]
}

@test "archive side: pruning is idempotent (no error, no state change)" {
    _write_handoff
    bash -c "source '$REPO_ROOT/_lib/archive.sh'; prune_planner_handoff_change demo-change '$FIXTURE'" >/dev/null
    local before
    before="$(cat "$FIXTURE/.rddf/state/.planner-handoff.json")"
    run bash -c "source '$REPO_ROOT/_lib/archive.sh'; prune_planner_handoff_change demo-change '$FIXTURE'"
    [ "$status" -eq 0 ]
    [ "$(cat "$FIXTURE/.rddf/state/.planner-handoff.json")" = "$before" ]
}

@test "write side: an archived change never lands in the handoff (self-heal)" {
    cat > "$FIXTURE/.rddf/state/iteration.json" <<'JSON'
{"version": 7, "changes": [{"name": "old-change", "status": "archived"},
                          {"name": "live-change", "status": "in_worktree"}]}
JSON
    run python3 -c "
import sys
sys.path.insert(0, '$REPO_ROOT')
from _lib.planner_handoff import write_planner_handoff
write_planner_handoff('$FIXTURE', ['old-change', 'live-change'], 1, [], 'sprint-x',
                       awaiting_builder=['old-change'])
"
    [ "$status" -eq 0 ]
    run python3 -c "
import json
d = json.load(open('$FIXTURE/.rddf/state/.planner-handoff.json'))
print(json.dumps({'ready': d['proposals_ready'], 'awaiting': d['awaiting_builder']}))
"
    [[ "$output" == *'"ready": ["live-change"]'* ]]
    [[ "$output" == *'"awaiting": []'* ]]
}

@test "recommender input: the archived change is not a ready candidate" {
    # AC-7: the handoff IS the recommender's input; an archived change must not
    # be listed there as a candidate.
    _write_handoff
    bash -c "source '$REPO_ROOT/_lib/archive.sh'; prune_planner_handoff_change demo-change '$FIXTURE'" >/dev/null
    run python3 -c "
import json
d = json.load(open('$FIXTURE/.rddf/state/.planner-handoff.json'))
ready = d.get('proposals_ready') or []
print('demo-change' in ready, len(ready))
"
    [ "$status" -eq 0 ]
    [[ "$output" == "False 2" ]]
}
