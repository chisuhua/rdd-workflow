#!/usr/bin/env bats
load ../test_helper

setup() {
    export TEST_TMPDIR="$(mktemp -d)"
    export PROJECT_ROOT="$TEST_TMPDIR"
    mkdir -p "$PROJECT_ROOT/.rddf/state"
}
teardown() { rm -rf "$TEST_TMPDIR"; }

@test "close hook 落 phase_completed（单条，context 含 owner/end_reason）" {
    run bash -c "
set -e
export PROJECT_ROOT='$PROJECT_ROOT' OPENCODE_SESSION_ID='ses_A' RDDF_EVENTS_LOG_ENABLED=yes
source '$REPO_ROOT/skills/rddf-session/scripts/rddf_session_hooks.sh'
rddf_session_hook_entry 'stage_builder' 'rdd-builder' 'b' 'o'
rddf_session_hook_close 'stage_builder' 'phase-3-archive' 'rdd-builder'
"
    [ "$status" -eq 0 ]
    python3 - "$PROJECT_ROOT/.rddf/state" <<'PY'
import json, sys, pathlib
d = pathlib.Path(sys.argv[1])
sid = json.loads((d / "sessions.json").read_text())["sessions"][0]["session_id"]
evs = [json.loads(l) for l in (d / "events.jsonl").read_text().splitlines() if l.strip()]
done = [e for e in evs if e.get("event_type") == "phase_completed"
        and (e.get("context") or {}).get("session_id") == sid]
assert len(done) == 1, done
ctx = done[0]["context"]
assert ctx["kind"] == "stage_builder"
assert ctx["owner_opencode_session_id"] == "ses_A"
assert ctx["end_reason"] == "phase-3-archive"
PY
}

@test "stage_verify 无 active stage_builder ⇒ parent_missing:true + stdout 可见提示" {
    run bash -c "
set -e
export PROJECT_ROOT='$PROJECT_ROOT' OPENCODE_SESSION_ID='ses_A' RDDF_EVENTS_LOG_ENABLED=yes
source '$REPO_ROOT/skills/rddf-session/scripts/rddf_session_hooks.sh'
rddf_session_hook_entry 'stage_verify' 'rdd-verifier' 'v' 'o'
"
    [ "$status" -eq 0 ]
    [[ "$output" == *"parent_missing"* ]]
    python3 - "$PROJECT_ROOT/.rddf/state/events.jsonl" <<'PY'
import json, sys
evs = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
started = [e for e in evs if e.get("event_type") == "phase_started" and e["context"].get("kind") == "stage_verify"]
assert started, evs
assert started[-1]["context"].get("parent_missing") is True, started[-1]
PY
}

@test "stage_verify 有 active stage_builder ⇒ 不标 parent_missing" {
    run bash -c "
set -e
export PROJECT_ROOT='$PROJECT_ROOT' OPENCODE_SESSION_ID='ses_A' RDDF_EVENTS_LOG_ENABLED=yes
source '$REPO_ROOT/skills/rddf-session/scripts/rddf_session_hooks.sh'
rddf_session_hook_entry 'stage_builder' 'rdd-builder' 'b' 'o'
rddf_session_hook_entry 'stage_verify' 'rdd-verifier' 'v' 'o'
"
    [ "$status" -eq 0 ]
    python3 - "$PROJECT_ROOT/.rddf/state/events.jsonl" <<'PY'
import json, sys
evs = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
started = [e for e in evs if e.get("event_type") == "phase_started" and e["context"].get("kind") == "stage_verify"]
assert started[-1]["context"].get("parent_session_id") is not None, started[-1]
assert started[-1]["context"].get("parent_missing") is not True, started[-1]
PY
}

@test ".rddf/state/ 仍被 gitignore + SKILL.md P4 写明流程状态类判别力走 fixtures 片段" {
    run git -C "$REPO_ROOT" check-ignore .rddf/state/events.jsonl
    [ "$status" -eq 0 ]
    grep -q 'tests/fixtures' "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -qE '流程状态|流程类' "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
}
