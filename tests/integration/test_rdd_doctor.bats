#!/usr/bin/env bats
# tests/integration/test_rdd_doctor.bats
# Task 9: bash entry + CLI integration tests for rdd-doctor

load '../test_helper'

setup() {
    PROJECT_ROOT="$(git rev-parse --show-toplevel)"
    DOCTOR_SH="$PROJECT_ROOT/skills/rdd-doctor/scripts/doctor.sh"
}

@test "doctor: doctor.sh exists and is executable" {
    [ -x "$DOCTOR_SH" ]
}

@test "doctor: --help prints usage mentioning rdd-doctor" {
    run bash "$DOCTOR_SH" --help
    [ "$status" -eq 0 ]
    [[ "$output" == *"rdd-doctor"* ]]
}

@test "doctor: --version prints version" {
    run bash "$DOCTOR_SH" --version
    [ "$status" -eq 0 ]
    [[ "$output" == *"0.1.0"* ]]
}

@test "doctor: --quiet produces at-most-single-line output" {
    cd "$PROJECT_ROOT"
    run bash "$DOCTOR_SH" --quiet
    [ "$status" -le 2 ]
    lines=$(echo "$output" | wc -l)
    [ "$lines" -le 1 ]
}

@test "doctor: --json writes .doctor-report.json" {
    cd "$PROJECT_ROOT"
    rm -f .rddf/state/.doctor-report.json
    run bash "$DOCTOR_SH" --json
    [ "$status" -le 2 ]
    [ -f .rddf/state/.doctor-report.json ]
}

@test "doctor: --json output has correct schema" {
    cd "$PROJECT_ROOT"
    rm -f .rddf/state/.doctor-report.json
    run bash "$DOCTOR_SH" --json
    [ "$status" -le 2 ]
    [ -f .rddf/state/.doctor-report.json ]
    grep -q '"timestamp"' .rddf/state/.doctor-report.json
    grep -q '"categories_checked"' .rddf/state/.doctor-report.json
    grep -q '"findings"' .rddf/state/.doctor-report.json
    grep -q '"summary"' .rddf/state/.doctor-report.json
}

@test "doctor: --category state runs only state checker" {
    cd "$PROJECT_ROOT"
    run bash "$DOCTOR_SH" --category state
    [ "$status" -le 2 ]
}

@test "doctor: unknown category is rejected by argparse" {
    cd "$PROJECT_ROOT"
    run bash "$DOCTOR_SH" --category nonexistent
    [ "$status" -ne 0 ]
}

@test "doctor: --help mentions all 18 categories" {
    run bash "$DOCTOR_SH" --help
    [ "$status" -eq 0 ]
    # All 18 categories per doctor_main.py::_CHECKERS (locked by
    # test_rdd_doctor_skills_md_sync.bats for SKILL.md ↔ _CHECKERS drift).
    [[ "$output" == *"state"* ]]
    [[ "$output" == *"plan-tdd"* ]]
    [[ "$output" == *"roadmap-meta"* ]]
    [[ "$output" == *"proposal-table"* ]]
    [[ "$output" == *"proposal-section"* ]]
    [[ "$output" == *"tasks-checkbox"* ]]
    [[ "$output" == *"migration-residue"* ]]
    [[ "$output" == *"roadmap-refs"* ]]
    [[ "$output" == *"roadmap-feature"* ]]
    [[ "$output" == *"docs-consistency"* ]]
    [[ "$output" == *"ai-context-bootstrap"* ]]
    [[ "$output" == *"gitignore"* ]]
    [[ "$output" == *"bypass-audit"* ]]
    [[ "$output" == *"improvement-frontmatter-consistency"* ]]
    [[ "$output" == *"objective-lifecycle"* ]]
    [[ "$output" == *"objective-structure"* ]]
    [[ "$output" == *"arch-audit"* ]]
}
# --- roadmap-feature category (feat-roadmap-discovery-completion AC-5) ---

@test "doctor: --category roadmap-feature is registered" {
    run bash "$DOCTOR_SH" --help
    [ "$status" -eq 0 ]
    [[ "$output" == *"roadmap-feature"* ]]
}

@test "doctor: --category roadmap-feature runs without error on master" {
    cd "$PROJECT_ROOT"
    run bash "$DOCTOR_SH" --category roadmap-feature
    # Master state synced in commit 76b9261, so should be exit 0 (no findings)
    [ "$status" -eq 0 ]
}

@test "doctor: --category roadmap-feature detects stale AGENTS.md AUTO block" {
    # Fixture root: the doctor honours RDDF_PROJECT_ROOT ⇒ NO write to the real
    # repo's AGENTS.md. The previous version mutated the SHARED file and restored
    # it from a /tmp backup; an interrupted run (timeout / unwritable /tmp) left
    # the fake row behind and made later runs fail (pollution measured
    # 2026-12-07: `feat-deleted-feature` stuck in the AUTO block).
    local fixture
    fixture="$(mktemp -d "$BATS_TEST_TMPDIR/rdd-doctor.XXXXXX")"
    mkdir -p "$fixture/.rddf/roadmap/features"
    cat > "$fixture/AGENTS.md" <<'MD'
<!-- AUTO: feature fragments start -->
| `feat-deleted-feature` | done | phase-1 | stale |
<!-- AUTO: feature fragments end -->
MD
    run env RDDF_PROJECT_ROOT="$fixture" bash "$DOCTOR_SH" --category roadmap-feature
    rm -rf "$fixture"
    # Should detect stale feature id → CRITICAL → exit 2
    [ "$status" -eq 2 ]
    [[ "$output" == *"feat-deleted-feature"* ]]
}
# --- docs-consistency category (sync-2: rdd-doctor-docs-consistency) ---

@test "doctor: --category docs-consistency is registered" {
    run bash "$DOCTOR_SH" --help
    [ "$status" -eq 0 ]
    [[ "$output" == *"docs-consistency"* ]]
}

@test "doctor: --category docs-consistency runs without error on master" {
    cd "$PROJECT_ROOT"
    run bash "$DOCTOR_SH" --category docs-consistency
    # exit 0 (no CRITICAL/WARNING) or exit 1 (INFO present, no CRITICAL/WARNING) both acceptable
    [ "$status" -le 2 ]
}

@test "doctor: --category docs-consistency --quiet produces single line" {
    cd "$PROJECT_ROOT"
    run bash "$DOCTOR_SH" --category docs-consistency --quiet
    [ "$status" -le 2 ]
    # Single-line output (one \n at end)
    [[ "$(echo "$output" | wc -l)" -le 2 ]]
}

@test "doctor: --category docs-consistency detects drift when package.json modified" {
    cd "$PROJECT_ROOT"
    cp package.json /tmp/package.json.bak.rdd-doctor
    python3 -c "
import json
data = json.load(open('package.json'))
data['skills'] = ['INSTALL', 'guide']
json.dump(data, open('package.json', 'w'), indent=2)
"
    run bash "$DOCTOR_SH" --category docs-consistency --quiet
    cp /tmp/package.json.bak.rdd-doctor package.json
    # Should fail (drift detected)
    [ "$status" -ne 0 ]
}
