# coverage-baseline-gate Specification

## Purpose
TBD - created by archiving change add-test-coverage-baseline-gate. Update Purpose after archive.

## Requirements

### Requirement: python-coverage-baseline-ratchet

The project SHALL collect Python coverage for `_lib` and `skills` on the merged
`./test.sh --python` path and in CI, and SHALL enforce a per-file floor ledger
`tests/KNOWN_COVERAGE.txt` (`<relative path>\t<floor>`). `floor` is measured
coverage floored to 0.1 percentage point; `actual < floor` SHALL exit 1. A file
present in coverage but absent from the ledger SHALL fail (no silent pass); a
ledger row whose file is missing SHALL fail; and two coverage keys resolving to
the same physical file SHALL fail.

#### Scenario: a file drops below its floor

- **GIVEN** a ledger floor and a coverage report showing coverage below it
- **WHEN** `check_coverage_baseline.py` runs
- **THEN** it exits 1 and names the file, measured value and floor

#### Scenario: single-step run collects without comparing

- **WHEN** only `./test.sh --unit` or `./test.sh --integration` runs
- **THEN** coverage is collected
- **AND** the baseline comparison is skipped with a stderr notice

### Requirement: coverage-gate-bypass-audited

`SKIP_COVERAGE=1` SHALL require a non-empty `SKIP_COVERAGE_REASON` and SHALL
write an `audit_bypass_log` row. CI SHALL have a counter-step that fails when
`SKIP_COVERAGE` is set in CI, and the new CI gate step SHALL be covered by the
local↔CI mirror contract.

#### Scenario: bypass without a reason fails closed

- **GIVEN** `SKIP_COVERAGE=1` and an empty `SKIP_COVERAGE_REASON`
- **WHEN** the coverage gate step runs
- **THEN** it fails closed
- **AND** with a non-empty reason it writes a `SKIP_COVERAGE` audit row
