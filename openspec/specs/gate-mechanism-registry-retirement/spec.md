# gate-mechanism-registry-retirement Specification

## Purpose
TBD - created by archiving change retire-gate-mechanism-registry. Update Purpose after archive.

## Requirements

### Requirement: gate-mechanism-registry-retired

The retired `GateMechanism` registration layer (`_DEFAULT_CHECKS`, `GateMechanism`,
`register_gate_check`, `_PLUGIN_REGISTRY`) SHALL be absent from `_lib/` and `skills/`,
and the `_lib/plugins/` gate-plugin extension point SHALL be disposed. Check
implementations SHALL remain in their live sources (`ArchQualityReport.verify`,
`ChangeAlignmentReport.verify`, `arch_done_gate.sh`, `archive.sh`, CI).

#### Scenario: registration layer is gone

- **WHEN** searching `_lib/` and `skills/` for `class GateMechanism`, `_DEFAULT_CHECKS`,
  `register_gate_check`, `_PLUGIN_REGISTRY`
- **THEN** there are zero hits
- **AND** `_lib/gate.py` still exposes `_read_arch_handoff_paths` for its live callers

### Requirement: aggregator-reachability-guard

Every check name exposed by a live aggregator (`ArchQualityReport.verify`,
`ChangeAlignmentReport.verify`, doctor `_GATES`) SHALL either have a production call
point or be listed with a non-empty reason in `.rddf/config/gate-check-exemptions.txt`.
The guard's key set SHALL be derived from the live aggregators, never hardcoded and
never from the retired `get_registered_check_names()`.

#### Scenario: an unreachable aggregator check fails the guard

- **WHEN** an aggregator has no production call point and one of its check names is not
  in the exemption list
- **THEN** the guard fails and names the offending check as `<name>: ...`

#### Scenario: exempted check passes the guard

- **WHEN** an unreachable aggregator's check name has an exemption line with a non-empty
  reason in `.rddf/config/gate-check-exemptions.txt`
- **THEN** the guard passes
