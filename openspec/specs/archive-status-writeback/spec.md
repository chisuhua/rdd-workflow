# archive-status-writeback Specification

## Purpose
TBD - created by archiving change p3-archive-status-writeback-gap. Update Purpose after archive.

## Requirements

### Requirement: archive-terminal-status-writeback

The system SHALL write the terminal 「状态」 marker of the source improvement
whenever an OpenSpec change is archived through the P3 archive path, by
**reusing** the single existing implementation
`_lib/cli/migrate_improvement_status_cmd.py::apply_terminal_status`.
The system SHALL NOT introduce a second implementation of the terminal-status
write, and SHALL NOT let the ledger sweep (`sweep_implemented_proposals`)
rewrite an improvement's `状态` field.

#### Scenario: archived change writes the terminal status of its improvement

- **GIVEN** an improvement whose front matter `状态` is not terminal
- **WHEN** the change is archived and the post-archive cleanup runs
- **THEN** the improvement's `状态` reads back as a terminal marker
- **AND** the write went through `apply_terminal_status` (single implementation)
- **AND** the improvement's other front-matter fields (e.g. `last_feedback_id`,
  `feedback_status`) are preserved

#### Scenario: the improvement name is resolved like the file-presence guard does

- **GIVEN** the change was derived from an improvement with a different name
  (the builder handoff records `improvement_name`)
- **WHEN** the post-archive cleanup writes the terminal status
- **THEN** it resolves the name in this order: handoff `improvement_name` →
  change name fallback
- **AND** when neither resolves to an existing improvement file, it reports that
  explicitly instead of silently skipping

#### Scenario: a failed write-back is visible and fails the step

- **GIVEN** the improvement file cannot be rewritten
- **WHEN** the post-archive cleanup runs
- **THEN** it prints an explicit error on stderr
- **AND** the cleanup step returns a non-zero code (bookkeeping success is a
  precondition of the step being complete)

#### Scenario: the ledger sweep never writes an improvement status

- **GIVEN** a change that is archived, whose improvement is not terminal, and
  whose ledger has no row at all
- **WHEN** `sweep_implemented_proposals` runs
- **THEN** the improvement file's content hash is unchanged
- **AND** the sweep prints one machine-readable hint naming the unregistered
  terminal state

#### Scenario: an archive directory without any ledger row is visible

- **GIVEN** a change that is archived, whose improvement exists and is not
  terminal, and whose ledger has no row in either section
- **WHEN** the dashboard collects its divergence warnings
- **THEN** a warning naming the change is reported
