# align-gate-at-archive Specification

## Purpose
TBD - created by archiving change align-gate-at-archive. Update Purpose after archive.

## Requirements

### Requirement: archive-gate-change-alignment

The archive gate SHALL run `ChangeAlignmentReport.verify` on the authoritative
artifact root (worktree first, main repo fallback) and SHALL do so before the
`FORCE_ARCHIVE_INCOMPLETE` early return; that bypass SHALL be audited.
Missing `design.md` / `tasks.md` SHALL be reported as `skipped` (visible in
`warnings` + `detail.severity="skipped"`, escalated to a block under
`STRICT_CHANGE_GATE=yes`) with an stderr notice containing 「引用为空」.

#### Scenario: missing input is visible, not a silent pass

- **GIVEN** a change with no `design.md`
- **WHEN** the archive alignment gate runs
- **THEN** the check reports `severity="skipped"` and stderr says 「引用为空」
- **AND** under `STRICT_CHANGE_GATE=yes` the archive gate returns 1

### Requirement: adr-verification-mapping-closure

For every ADR referenced by a change's `design.md`, the archive gate's alignment
check SHALL require its `## Verification` chapter to exist with at least one
checkbox criterion (reusing `_verification_findings`) and each criterion to be
mapped via `AC 映射 → AC-N` (or a reverse ADR pointer in the proposal AC
section). Missing mapping SHALL report `unmapped_verification`, independent of
`missing_verification`; `parse_acs` SHALL remain the only AC source.

#### Scenario: unmapped criterion is reported separately

- **GIVEN** a referenced ADR whose Verification chapter has `- [ ] 略` without
  any `AC 映射`
- **WHEN** mapping closure is evaluated
- **THEN** `unmapped_verification` lists that ADR and `missing_verification` is empty

### Requirement: zero-ac-fails-closed

A proposal with no acceptance criteria SHALL be `pending` (never pass-through),
and `validate_cache_for_archive` SHALL return `complete=False` when `len(acs)==0`
unless the cache carries `ac_source="none"` plus a non-empty `ac_source_reason`
(which is audited via `audit_bypass_log`).

#### Scenario: explicit exemption with a reason is audited

- **GIVEN** a 0-AC proposal and a cache with `ac_source="none"` and a reason
- **WHEN** the archive gate runs
- **THEN** the archive is allowed and `.rddf/state/.bypass-audit.jsonl` gains a row
