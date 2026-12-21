# review-debt-recording Specification

## Purpose
TBD - created by archiving change fix-review-debt-recorded-gate. Update Purpose after archive.

## Requirements

### Requirement: fix-review-debt-recorded-gate

The system SHALL invoke `_lib/review_debt_checker.check_review_debt_recorded` from
`skills/rdd-builder/scripts/phase2_5_review.sh` **before** the 4-option review decision, and SHALL
block that phase with exit code `8` when TODO markers introduced by the current change are not
registered in a fresh debt record. Ticket-referenced markers and paths covered by the shared
exemption policy are not counted.

#### Scenario: scenario-1

- **WHEN** Phase 2.5 reaches the point just before the 4-option prompt
- **THEN** `phase2_5_review.sh` calls the checker (NOT `ship_review.sh`, which was removed by the v4 rename)
- **AND** the scan covers the 18 supported language extensions recursively under the worktree root
- **AND** it probes whether `.rddf/improvements/cleanup-<change>-debt.md` exists with mtime later than `execute_finished_at`
- **AND** if absent, the script exits `8` and names the expected debt file
- **AND** if present and fresh, the gate passes silently

#### Scenario: scenario-2

- **WHEN** the helper executes
- **THEN** `scan_root` resolves to the authoritative worktree root and `debt_root` to the state root,
  passed as absolute paths and never read from `cwd`
- **AND** `Path(debt_root) / ".rddf/improvements"` resolves correctly
- **AND** when a `diff_base` is available, only files touched by the change are scanned, including untracked new files
- **AND** when no `diff_base` is available, the scan falls back to a recursive walk and the verdict `reason`
  states that the diff was not applied, so it never passes silently
- **AND** `execute_finished_at` is a timezone-aware UTC datetime, so comparing it against an aware file
  mtime never raises `TypeError`

#### Scenario: scenario-3

- **GIVEN** `.rddf/improvements` cannot be read (permission or filesystem error)
- **WHEN** the helper executes
- **THEN** it records a concrete stderr message `cannot read .rddf/improvements: <reason>`
- **AND** the gate does not pass silently: P2.5 exits `8` unless a recorded bypass is supplied
- **AND** the failure is reported as a warning-class verdict in the returned `ReviewDebtVerdict.reason`

#### Scenario: ticket-referenced markers are exempt

- **GIVEN** a source file containing `TODO(<PREFIX>-123)` matching the ticket grammar
- **WHEN** `check_review_debt_recorded` scans it
- **THEN** the marker is not counted in `new_todos`
- **AND** the grammar comes from the single source `_lib.review_debt_checker._TICKETED_PATTERN`
- **AND** `rdd-doctor`'s `review-debt` category imports the same symbol instead of redefining it

#### Scenario: bypass is possible only with a recorded reason

- **GIVEN** unregistered TODO markers were found
- **WHEN** `SKIP_REVIEW_DEBT=yes` is set without `SKIP_REVIEW_DEBT_REASON`
- **THEN** the script still exits `8` (fail closed)
- **WHEN** both variables are set
- **THEN** the script proceeds and appends one line to `.rddf/state/.bypass-audit.jsonl` via `audit_bypass_log`

#### Scenario: stale debt file does not clear the gate

- **GIVEN** a debt file whose mtime predates `execute_finished_at`
- **WHEN** the checker evaluates freshness
- **THEN** the verdict is not persisted and P2.5 exits `8`
