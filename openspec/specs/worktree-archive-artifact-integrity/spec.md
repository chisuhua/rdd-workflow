# worktree-archive-artifact-integrity Specification

## Purpose
TBD - created by archiving change fix-worktree-archive-artifact-integrity. Update Purpose after archive.

## Requirements

### Requirement: worktree-artifacts-synced-before-archive

modifies: worktree-archive-artifact-integrity

In worktree mode with `openspec` untracked, the archive SHALL sync the artifacts (`openspec/changes/<name>`, `.rddf/plans/<name>.md`) from the worktree to the main repo first — the worktree copy is authoritative. The sync SHALL compare per-file sha256 against the carry-time baseline: both unchanged ⇒ no action; worktree changed ⇒ overwrite the main copy; any side changed ⇒ fail closed naming the files. It SHALL NOT run when `openspec` is tracked.

#### Scenario: worktree artifacts are synchronized before the archive

- **WHEN** a change was implemented in a worktree, `openspec` is untracked, and the archive runs
- **THEN** the main repo's copy of the change artifacts equals the worktree copy before `openspec archive` runs

### Requirement: archive-gate-sees-the-implementation-tasks-after-sync

modifies: worktree-archive-artifact-integrity

In worktree mode with `openspec` untracked, the archive SHALL synchronize the change artifacts from the worktree to the main repository BEFORE the archive gate runs, so the gate reads the implementation's up-to-date `tasks.md` — the worktree copy is the authoritative one — instead of the main repository's stale copy.

#### Scenario: the gate sees the implementation's completed tasks

- **WHEN** a change's tasks are checked in the worktree while the main repository's copy is stale
- **THEN** the archive gate reports the tasks as completed and does not refuse the archive

### Requirement: archive-backs-up-the-target-spec-before-applying-a-delta

modifies: worktree-archive-artifact-integrity

Before applying a change-local delta to a capability spec, the archive SHALL copy the target spec into the project state directory, so an interrupted or wrong archive can be restored when the spec tree is not under version control.

#### Scenario: the target spec is backed up before the delta is applied

- **WHEN** an archive applies a delta to a capability spec
- **THEN** a copy of the pre-archive spec exists in the project state directory

### Requirement: archive-refuses-a-delta-with-duplicate-scenario-names

modifies: worktree-archive-artifact-integrity

Before applying a change-local delta, the archive SHALL reject a delta that declares the same scenario name twice within one requirement, naming the duplicated scenario, because two same-named scenarios with different semantics are a silent contradiction that `openspec validate` does not report.

#### Scenario: a delta with a duplicated scenario name is refused

- **WHEN** a change-local delta declares the same scenario name twice within one requirement
- **THEN** the archive is refused naming the duplicated scenario, and the main spec is left unchanged

### Requirement: archive-sync-assumes-the-worktree-wins-when-no-baseline-was-recorded

modifies: worktree-archive-artifact-integrity

When no carry-time baseline was recorded, the archive SHALL still copy the worktree's change artifacts over the main repository's copies — overwrite only, never delete — and print a visible warning that conflict detection was unavailable, because the worktree copy is the authoritative one.

#### Scenario: the sync copies the worktree copy when no baseline exists

- **WHEN** a worktree implementation started through the downgrade path, so no baseline was ever recorded
- **THEN** the archive copies the worktree artifacts over the main repository's copies without deleting any, and warns that conflict detection was unavailable

### Requirement: archive-refuses-to-delete-main-artifacts-when-the-worktree-change-directory-is-gone

modifies: worktree-archive-artifact-integrity

When the worktree's change directory is missing or empty, the archive SHALL fail closed and name that directory, because every baselined file would otherwise look like a deliberate deletion and the main repository's artifacts would be bulk-deleted — the change tree is not under version control, so that deletion is unrecoverable.

#### Scenario: the sync fails closed when the worktree change directory is missing

- **WHEN** the worktree's openspec/changes/<name> directory is missing or empty at archive time
- **THEN** the archive is refused naming that directory and the main repository's artifacts are left intact

### Requirement: archive-refuses-an-added-requirement-that-already-exists-in-the-capability

modifies: worktree-archive-artifact-integrity

Before applying a delta, the archive SHALL reject a requirement declared under ADDED Requirements whose name already exists in the target capability spec, because from the delta alone it cannot tell whether that name replaces the existing requirement or duplicates it — an ambiguity that `openspec validate` does not report.

#### Scenario: an ADDED requirement that already exists is refused

- **WHEN** a delta declares under ADDED Requirements a requirement whose name already exists in the target capability spec
- **THEN** the archive is refused naming the requirement and the main spec is left unchanged
