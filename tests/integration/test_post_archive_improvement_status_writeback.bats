#!/usr/bin/env bats
# tests/integration/test_post_archive_improvement_status_writeback.bats
#
# p3-archive-status-writeback-gap — the P3 archive path must write the
# terminal 「状态」 of the source improvement, through the SINGLE existing
# implementation (`apply_terminal_status`), and the ledger sweep must never
# write that field (it only reports the gap).
#
# Background: `apply_terminal_status` had exactly ONE caller — the rdd-quick
# closeout. The P3 archive path (worktree mode via archive.sh, lightweight mode
# via phase3_archive.sh) never called it ⇒ every archived change left its
# improvement saying 「待审查」 (measured: 1 of 456 archived changes).
#
# Contract asserted here:
#   - the write-back runs on the post-archive cleanup (both archive modes)
#   - the improvement name resolves like the file-presence guard does
#     (handoff improvement_name → change name fallback)
#   - the other front-matter fields survive the rewrite
#   - the step is idempotent
#   - a failed write is loud (stderr) and fails the step (non-zero)
#   - the write side stays SINGLE (exactly two call sites)
#   - the ledger sweep never writes the 状态 field, but reports the gap with a
#     machine-readable hint

load ../test_helper

setup() {
    TEST_DIR=$(mktemp -d)
    mkdir -p "$TEST_DIR/.rddf/improvements" \
             "$TEST_DIR/.rddf/state/builder" \
             "$TEST_DIR/openspec/changes/archive/2026-12-22-demo-change"
    cd "$TEST_DIR"
    git init -q -b master
    git config user.email "t@t.invalid"
    git config user.name tester

    # The improvement the change was derived from (ADR-0065 Decision 2:
    # one improvement may derive several changes ⇒ the names differ).
    cat > "$TEST_DIR/.rddf/improvements/demo-improvement.md" <<'MD'
---
优先级: P1
priority: P1
状态: 待审查
last_feedback_id: feedback-20261222-001
feedback_status: noted
---
# demo-improvement
MD

    cat > "$TEST_DIR/.rddf/state/builder/demo-change.json" <<'JSON'
{"improvement_name": "demo-improvement"}
JSON

    # A ledger that knows NOTHING about this improvement (the "no row at all"
    # shape the diagnostic must surface).
    cat > "$TEST_DIR/.rddf/improvement-approved.md" <<'MD'
## 已批准提案

| 提案 | 优先级 | 批准时间 | 批准者 |
|------|--------|----------|--------|

## 已实施

| 提案 | 优先级 | 完成时间 | 状态 |
|------|--------|----------|------|
MD

    # shellcheck source=/dev/null
    source "$REPO_ROOT/_lib/state.sh"
    # shellcheck source=/dev/null
    source "$REPO_ROOT/_lib/post_archive_cleanup.sh"
}

teardown() {
    cd /
    rm -rf "$TEST_DIR"
}

@test "post_archive_cleanup: writes the terminal 状态 of the source improvement" {
    run post_archive_cleanup "$TEST_DIR" demo-change
    [ "$status" -eq 0 ]

    run grep -F "已完成并归档" "$TEST_DIR/.rddf/improvements/demo-improvement.md"
    [ "$status" -eq 0 ]
    # the old status text is preserved (the marker is prefixed, not a rewrite)
    run grep -F "原记录：待审查" "$TEST_DIR/.rddf/improvements/demo-improvement.md"
    [ "$status" -eq 0 ]
}

@test "post_archive_cleanup: the rewrite preserves the other front-matter fields" {
    post_archive_cleanup "$TEST_DIR" demo-change >/dev/null 2>&1

    run grep -F "last_feedback_id: feedback-20261222-001" "$TEST_DIR/.rddf/improvements/demo-improvement.md"
    [ "$status" -eq 0 ]
    run grep -F "feedback_status: noted" "$TEST_DIR/.rddf/improvements/demo-improvement.md"
    [ "$status" -eq 0 ]
}

@test "post_archive_cleanup: the name falls back to the change name without a handoff" {
    rm -f "$TEST_DIR/.rddf/state/builder/demo-change.json"
    cp "$TEST_DIR/.rddf/improvements/demo-improvement.md" \
       "$TEST_DIR/.rddf/improvements/demo-change.md"

    run post_archive_cleanup "$TEST_DIR" demo-change
    [ "$status" -eq 0 ]
    run grep -F "已完成并归档" "$TEST_DIR/.rddf/improvements/demo-change.md"
    [ "$status" -eq 0 ]
}

@test "post_archive_cleanup: a missing improvement file is reported, not silently skipped" {
    mkdir -p "$TEST_DIR/openspec/changes/archive/2026-12-22-other-change"

    run post_archive_cleanup "$TEST_DIR" other-change
    [ "$status" -eq 0 ]
    [[ "$output" == *"no improvement file"* ]]
}

@test "post_archive_cleanup: a failed write-back is loud and fails the step" {
    # An unparsable front matter ⇒ the single implementation refuses to write.
    cat > "$TEST_DIR/.rddf/improvements/demo-improvement.md" <<'MD'
---
状态: [broken
---
# demo-improvement
MD

    run post_archive_cleanup "$TEST_DIR" demo-change
    [ "$status" -eq 2 ]
    [[ "$output" == *"could not write the terminal 状态"* ]]
    # the failure is not swallowed by the cleanup step
    [[ "$output" == *"记账未完成"* ]]
}

@test "post_archive_cleanup: the write-back is idempotent" {
    post_archive_cleanup "$TEST_DIR" demo-change >/dev/null 2>&1
    local first
    first="$(cat "$TEST_DIR/.rddf/improvements/demo-improvement.md")"

    run post_archive_cleanup "$TEST_DIR" demo-change
    [ "$status" -eq 0 ]
    [ "$(cat "$TEST_DIR/.rddf/improvements/demo-improvement.md")" = "$first" ]
}

@test "the write side stays single: exactly two apply_terminal_status call sites" {
    run bash -c "grep -rn 'apply_terminal_status(' '$REPO_ROOT/_lib' '$REPO_ROOT/skills' \
        --include='*.sh' --include='*.py' | grep -v 'def apply_terminal_status'"
    [ "$status" -eq 0 ]
    [ "$(printf '%s\n' "$output" | grep -c 'apply_terminal_status(')" -eq 2 ]
}

@test "the rdd-quick closeout still calls the same single implementation" {
    run grep -c "apply_terminal_status(" "$REPO_ROOT/_lib/quick_closeout.sh"
    [ "$status" -eq 0 ]
    [ "$output" -ge 1 ]
}

@test "the ledger sweep never writes the 状态 field and reports the gap" {
    local before after
    before="$(sha256sum "$TEST_DIR/.rddf/improvements/demo-improvement.md" | cut -d' ' -f1)"

    run sweep_implemented_proposals "$TEST_DIR"
    [ "$status" -eq 0 ]

    after="$(sha256sum "$TEST_DIR/.rddf/improvements/demo-improvement.md" | cut -d' ' -f1)"
    [ "$before" = "$after" ]

    [[ "$output" == *"SWEEP_UNREGISTERED_TERMINAL"* ]]
    [[ "$output" == *"demo-improvement"* ]]
}

@test "the ledger sweep reports nothing once the ledger knows the improvement" {
    cat > "$TEST_DIR/.rddf/improvement-approved.md" <<'MD'
## 已批准提案

| 提案 | 优先级 | 批准时间 | 批准者 |
|------|--------|----------|--------|
| [demo-improvement](.rddf/improvements/demo-improvement.md) | P1 | 2026-12-01 | 已批准 |

## 已实施

| 提案 | 优先级 | 完成时间 | 状态 |
|------|--------|----------|------|
MD

    run sweep_implemented_proposals "$TEST_DIR"
    [ "$status" -eq 0 ]
    [[ "$output" != *"SWEEP_UNREGISTERED_TERMINAL"* ]]
}
