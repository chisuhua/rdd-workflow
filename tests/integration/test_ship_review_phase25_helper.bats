#!/usr/bin/env bats
# wire-review-debt-gate-phase25 — Phase 2.5 review-debt gate.
#
# Two layers on purpose:
#   * behaviour through the REAL entry point (phase2_5_review.sh), so the gate
#     cannot be green while nothing calls it;
#   * a structural guard, because this gate lost its caller once already when
#     `guide-ship` became `rdd-builder` and nobody noticed for two months.

REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
P25="$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh"

setup() {
    TMP="$(mktemp -d)"
    cd "$TMP"
    git init -q
    git config user.email "t@t"
    git config user.name "t"
    mkdir -p .rddf/improvements _lib
    echo 'x = 1' > _lib/clean.py
    git add -A
    git commit -qm base
    # P2.5 runs BEFORE the aggregate commit, so this change's own file is
    # untracked here — exactly what `diff HEAD` + `ls-files --others` catches.
    echo 'x = 1  # TODO: leftover' > _lib/mod.py
}

teardown() {
    rm -rf "$TMP"
}

@test "phase2_5: blocks with exit 8 on an unregistered TODO" {
    run bash -c "PROJECT_ROOT='$TMP' CHANGE_NAME=chg bash '$P25' chg --auto-approve"
    [ "$status" -eq 8 ]
    [[ "$output" == *"reviews/debt/chg.md"* ]]
    [[ "$output" == *"cleanup-chg-debt.md"* ]]
}

@test "phase2_5: new-path debt receipt (.rddf/reviews/debt/<change>.md) clears the gate" {
    mkdir -p .rddf/state/builder
    printf '{"change_name":"chg","updated_at":"2020-01-01T00:00:00+00:00"}\n' \
        > .rddf/state/builder/chg.json
    mkdir -p .rddf/reviews/debt
    : > .rddf/reviews/debt/chg.md
    run bash -c "PROJECT_ROOT='$TMP' CHANGE_NAME=chg bash '$P25' chg --auto-approve"
    [ "$status" -ne 8 ]
}

@test "phase2_5: stale new-path debt receipt still blocks (exit 8)" {
    mkdir -p .rddf/reviews/debt
    : > .rddf/reviews/debt/chg.md
    touch -d "2000-01-01" .rddf/reviews/debt/chg.md
    mkdir -p .rddf/state/builder
    printf '{"change_name":"chg","updated_at":"2020-01-01T00:00:00+00:00"}\n' \
        > .rddf/state/builder/chg.json
    run bash -c "PROJECT_ROOT='$TMP' CHANGE_NAME=chg bash '$P25' chg --auto-approve"
    [ "$status" -eq 8 ]
}

@test "phase2_5: stderr reports exempted count and source distribution" {
    printf 'x = 1\n' > _lib/mod.py
    mkdir -p tests
    printf '# TODO: fixture marker\n' > tests/x.py
    run bash -c "PROJECT_ROOT='$TMP' CHANGE_NAME=chg bash '$P25' chg --auto-approve"
    [ "$status" -ne 8 ]
    [[ "$output" == *"exempted=1"* ]]
    [[ "$output" == *"path-prefix"* ]]
}

@test "phase2_5: ticket-referenced TODO does not block" {
    echo 'x = 1  # TODO(RDDF-1): tracked' > _lib/mod.py
    run bash -c "PROJECT_ROOT='$TMP' CHANGE_NAME=chg bash '$P25' chg --auto-approve"
    [ "$status" -ne 8 ]
}

@test "phase2_5: debt freshness is measured against the handoff's execute time" {
    # ADR-0014 Scenario E: the debt file must be recorded AFTER execute finished.
    # Without a handoff the gate falls back to "now", which would make every
    # pre-written debt file stale — so the handoff is the real time source.
    mkdir -p .rddf/state/builder
    printf '{"change_name":"chg","updated_at":"2020-01-01T00:00:00+00:00"}\n' \
        > .rddf/state/builder/chg.json

    : > .rddf/improvements/cleanup-chg-debt.md          # mtime = now, after 2020
    run bash -c "PROJECT_ROOT='$TMP' CHANGE_NAME=chg bash '$P25' chg --auto-approve"
    [ "$status" -ne 8 ]

    touch -d "2000-01-01" .rddf/improvements/cleanup-chg-debt.md   # before execute end
    run bash -c "PROJECT_ROOT='$TMP' CHANGE_NAME=chg bash '$P25' chg --auto-approve"
    [ "$status" -eq 8 ]
}

@test "phase2_5: skip requires a reason and fails closed without it" {
    run bash -c "PROJECT_ROOT='$TMP' SKIP_REVIEW_DEBT=yes CHANGE_NAME=chg bash '$P25' chg --auto-approve"
    [ "$status" -eq 8 ]
}

@test "phase2_5: skip with a reason proceeds and writes the bypass audit" {
    mkdir -p .rddf/state
    run bash -c "PROJECT_ROOT='$TMP' SKIP_REVIEW_DEBT=yes SKIP_REVIEW_DEBT_REASON='tracked in RDDF-9' CHANGE_NAME=chg bash '$P25' chg --auto-approve"
    [ "$status" -ne 8 ]
    [ -f .rddf/state/.bypass-audit.jsonl ]
    grep -q "SKIP_REVIEW_DEBT" .rddf/state/.bypass-audit.jsonl
}

@test "structural guard: phase2_5_review.sh must call the checker" {
    grep -q "check_review_debt_recorded" "$P25"
}

@test "P2.5 exit code 8 and the skip vars are documented in SKILL.md" {
    local doc="$REPO_ROOT/skills/rdd-builder/SKILL.md"
    grep -q "8 (review-debt gate" "$doc"
    grep -q "SKIP_REVIEW_DEBT=yes" "$doc"
    grep -q "SKIP_REVIEW_DEBT_REASON" "$doc"
    grep -q "reviews/debt/<change>.md" "$doc"
    grep -q "cleanup-<change>-debt.md" "$doc"
}

@test "structural guard: the retired gate.py check is not revived here" {
    run grep -rn "_check_review_debt_recorded" "$REPO_ROOT/skills/rdd-builder" "$REPO_ROOT/_lib/review_debt_checker.py"
    [ "$status" -ne 0 ]
}
