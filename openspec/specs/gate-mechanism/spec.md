# gate-mechanism Specification

## Purpose
TBD - created by archiving change v2-core-foundation. Update Purpose after archive.

> **已退役（2026-12-21, retire-gate-mechanism-registry / ADR-0068 D1）**：本 spec 的
> `GateMechanism` 注册层（`_DEFAULT_CHECKS` / `register_gate_check` / 插件 API）已从
> `_lib/gate.py` 删除 —— 它在生产路径上零调用点；检查实现保留在各自活真源
> （`ArchQualityReport` / `ChangeAlignmentReport` / `arch_done_gate.sh` / `archive.sh` / CI）。
> `_lib/gate.py` 仅保留 `_read_arch_handoff_paths`。以下 Requirements 保留作历史记录。

## Requirements
### Requirement: gate-mechanism-phase-transition

> **已退役（2026-12-21, retire-gate-mechanism-registry）**：`GateMechanism` 已删除（ADR-0068 D1）。

The system SHALL validate phase transitions using a gate mechanism before allowing them.

Phase transitions SHALL be validated against a checklist of `Check` objects, each with a name, condition (lambda), message, and severity (`error` or `warning`).

#### Scenario: Error-severity check fails
- **WHEN** a phase transition is attempted and an error-severity check fails
- **THEN** transition is rejected
- **AND** failure event is recorded to event log

#### Scenario: Warning-severity check fails
- **WHEN** a phase transition is attempted and only warning-severity checks fail
- **THEN** transition proceeds with warning logged
- **AND** warning event is recorded to event log

#### Scenario: Force transition
- **WHEN** user explicitly forces a transition despite gate failure
- **THEN** transition proceeds
- **AND** force_transition event is recorded
- **AND** user confirmation is required

### Requirement: gate-mechanism-default-checks

> **已退役（2026-12-21, ADR-0068 D1）**：`_DEFAULT_CHECKS` 已删除，17 项按 ADR-0068 处置表处置。

The system SHALL provide default gate checks for `arch_done`, `plan_done`, and `ship_done` transitions.

- `arch_done`: adr_exists (error), roadmap_defined (error), gap_analysis_complete (warning)
- `plan_done`: changes_committed (error), artifacts_complete (error), deps_analyzed (warning)
- `ship_done`: worktrees_empty (error), archive_empty (error), tests_pass (error)

#### Scenario: arch_done gate blocks missing ADR
- **WHEN** user attempts arch → plan transition
- **AND** no ADR exists in `docs/adr/`
- **THEN** transition is rejected with message "ADR required before planning"

### Requirement: gate-mechanism-plugin-api

> **已退役（2026-12-21, retire-gate-mechanism-registry）**：`register_gate_check` / `_PLUGIN_REGISTRY`
> 与 `_lib/plugins/` 已删除（ADR-0068 D1）。

The system SHALL allow extension via plugins loaded from `.rdd-workflow/plugins/`.

The plugin API SHALL provide `register_gate_check(check: Check)` to add custom checks.

#### Scenario: Plugin gate check loaded
- **WHEN** a plugin file exists in `.rdd-workflow/plugins/`
- **THEN** its registered gate checks are added to the default checklist

### Requirement: gate-mechanism-actionable-suggestions

> **已退役（2026-12-21, retire-gate-mechanism-registry）**：随 `GateMechanism` 删除（ADR-0068 D1）。

The system SHALL provide actionable fix suggestions when gate checks fail.

Each gate check SHALL include a suggestion string with concrete commands the user can run.

#### Scenario: Suggestion includes command
- **WHEN** a gate check fails
- **THEN** the error message includes a suggestion with at least one shell command
