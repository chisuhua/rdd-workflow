# improvement-status-migration Specification

## Purpose

Give the "delivered improvement whose front-matter 状态 does not record a terminal marker"
diagnostic a **reusable fix**: a read-only doctor category that reports it and a
dedicated `rddf migrate-improvement-status` command that writes the terminal
marker — both reading the SAME verdict, so the finding and the fix cannot drift.

## Requirements

### Requirement: improvement status migration command

The `rddf` CLI SHALL expose a `migrate-improvement-status` subcommand that writes the terminal `状态` marker of **delivered** improvements (an archived change, or a row in the approval ledger's `## 已实施` section). It SHALL be read-only unless `--apply` is given.

#### Scenario: the command reports without writing by default

- **WHEN** `rddf migrate-improvement-status` runs without `--apply`
- **THEN** the command prints the plan (which improvements would be rewritten, with which marker)
- **AND** no file under `.rddf/improvements/` is modified

#### Scenario: the command is registered in the CLI routing table

- **WHEN** `rddf --help` runs
- **THEN** stdout lists `migrate-improvement-status`
- **AND** `rddf migrate-improvement-status --help` exits 0 and documents `--apply`

### Requirement: improvement status marker derivation

The marker written by `rddf migrate-improvement-status --apply` SHALL be derived from on-disk facts only: the archive directory name for an archived change, the ledger's completion time for a `## 已实施` row. An existing status line SHALL be preserved by prefixing the terminal marker and keeping the old text. A proposal that is approved but not yet implemented SHALL be skipped.

#### Scenario: the marker is derived from on-disk facts

- **GIVEN** an improvement whose change is archived under `openspec/changes/archive/<date>-<name>/`
- **WHEN** `rddf migrate-improvement-status --apply` runs
- **THEN** its front matter records `状态: "✅ **已完成并归档**（<date> 归档）"`
- **AND** an improvement listed in the ledger's `## 已实施` section records `状态: "✅ **已实施**（<completion-date> 完成）"`

#### Scenario: an existing status line is preserved

- **GIVEN** a delivered improvement whose front matter records a non-terminal status
- **WHEN** `rddf migrate-improvement-status --apply` runs
- **THEN** the written value starts with the terminal marker
- **AND** the previous text is preserved after `· 原记录：`

#### Scenario: an approved but not implemented proposal is skipped

- **GIVEN** an improvement listed in the ledger's `## 已批准提案` section (approved, not implemented)
- **WHEN** `rddf migrate-improvement-status --apply` runs
- **THEN** the improvement is reported as skipped
- **AND** its front matter is NOT modified

#### Scenario: a nested front matter stays parseable

- **GIVEN** an improvement whose front matter carries a nested mapping (e.g. `roadmap_ref:` with indented children)
- **WHEN** `rddf migrate-improvement-status --apply` runs
- **THEN** the rewritten front matter still parses as a YAML mapping
- **AND** the nested mapping is intact

#### Scenario: the migration is idempotent

- **WHEN** `rddf migrate-improvement-status --apply` runs twice
- **THEN** the second run reports that there is nothing to do
- **AND** the files are byte-identical to the state after the first run
