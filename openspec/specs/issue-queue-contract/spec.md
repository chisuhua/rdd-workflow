# issue-queue-contract Specification

## Purpose
TBD - created by archiving change close-issue-label-consumption-contract. Update Purpose after archive.

## Requirements

### Requirement: Enqueue label set SHALL be the single source

The handler SHALL derive the candidate label set from one code-side constant and SHALL NOT hardcode label literals in tests or duplicate the set across call sites. The triage-in-progress label MUST NOT be a member of the enqueue set.

#### Scenario: Code-side constant is the sole label source

- **WHEN** the handler builds issue-list queries and the test suite inspects the queried --label values
- **THEN** every --label value is a member of the code-side enqueue constant and no --label value contains a comma and triage-in-progress is never queried as an enqueue label

### Requirement: Candidate set SHALL be the deduped union of enqueue labels

The issue auto-handler SHALL build the candidate set as the deduped union of open issues carrying any enqueue label, queried as separate gh issue list --label <one> calls (number-ascending, no comma-joined --label AND).

#### Scenario: Union is deduped and globally number-ascending

- **WHEN** issue #1 carries only auto-reported, issue #2 carries only needs-proposal, and issue #3 carries both labels
- **THEN** the processed set equals [1, 2, 3] in number-ascending order and no single gh issue list call receives a comma-joined label value

### Requirement: Candidate fetch SHALL cover the full open set before applying the daily cap

The handler SHALL fetch the full open candidate set (not capped at 100 before dedup) before applying check_dedup and the daily cap, and a single-branch zero-result MUST be treated as an empty set (not a fatal run error).

#### Scenario: A new issue past the 100-item window is not starved

- **WHEN** 105 open candidates exist where #1-#101 already have an issue_ref scaffold and #102 carries only needs-proposal and #103 carries only auto-reported and the fake issue list enforces a strict --limit truncation
- **THEN** the processed result contains 102 and 103 and dedup-skipped items do not consume the daily cap and a zero-result branch does not raise

### Requirement: Enqueue ticket SHALL be consumed only after a successful push

The handler SHALL NOT remove needs-proposal before the scaffold is successfully pushed, SHALL NOT remove auto-reported ever, and SHALL only consume needs-proposal in a post-push step with a defined input source (step output or re-scan by landed issue_ref frontmatter).

#### Scenario: No pre-push consumption and no auto-reported removal

- **WHEN** the handler runs write_scaffold and posts the issue comment and then the workflow completes commit/push
- **THEN** no --remove-label needs-proposal call occurs inside the handler or before the push step and no --remove-label auto-reported call occurs anywhere in the run

### Requirement: Workflow SHALL not cancel in-flight runs and SHALL not drop built scaffolds

The workflow MUST set concurrency.cancel-in-progress: false and the commit step MUST use an always()/!cancelled()-class condition so a single-issue failure does not drop scaffolds already built in the same run.

#### Scenario: Single-issue failure does not abort the batch

- **WHEN** _post_comment or a label edit raises RuntimeError or subprocess.TimeoutExpired for one issue while other issues are ready
- **THEN** run() does not crash and the failed issue is recorded in result.failed and is absent from state["processed"] and the other issues are processed and their scaffold files still exist

### Requirement: Provenance comment SHALL be neutral

The handler SHALL NOT hardcode the (auto-reported) provenance string in issue comments and SHALL record neutral provenance that contains owner/repo#N.

#### Scenario: Needs-proposal-only issue gets a neutral comment

- **WHEN** an issue whose labels are only ["needs-proposal"] is handled in a non-dry-run
- **THEN** the posted comment body contains owner/repo#N for that issue and does not contain the literal string auto-reported in any form
