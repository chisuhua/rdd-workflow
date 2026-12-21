#!/usr/bin/env bats
# tests/integration/test_review_phase.bats
#
# Cover the Phase 2.5 review section added in ADR-0014.
# Locks structural presence of review phase, type field, status enum,
# and gate check so future refactors don't accidentally remove them.
#
# Run: bats tests/integration/test_review_phase.bats

load ../test_helper

setup() {
    cd "$REPO_ROOT"
}

@test "review_phase: live debt check is in review_debt_checker (gate.py registration retired)" {
    grep -q "def check_review_debt_recorded" "_lib/review_debt_checker.py"
    ! grep -q "review_debt_recorded" "_lib/gate.py"
}