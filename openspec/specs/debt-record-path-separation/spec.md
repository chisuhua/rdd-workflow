# debt-record-path-separation Specification

## Purpose
TBD - created by archiving change debt-record-path-corpus-collision. Update Purpose after archive.

## Requirements

### Requirement: debt-receipt-path-separation

A P2.5 debt receipt SHALL live at `.rddf/reviews/debt/<change>.md` (execution-time evidence
namespace, ADR-0014 decision 6) and SHALL NOT enter the proposal namespace
(`.rddf/improvements/`). The checker SHALL permanently dual-read three candidate paths from a
single source `debt_candidates`: the new path plus the two legacy forms
`.rddf/improvements/cleanup-<change>-debt.md` and `.rddf/improvements/<change>-debt.md`.

#### Scenario: new debt receipt does not disturb the proposal corpus

- **GIVEN** a debt receipt at `.rddf/reviews/debt/<change>.md`
- **WHEN** the proposal corpus, recommender, state reader, doctor improvement checks, or
  frontmatter migration scan the project
- **THEN** their results are unchanged by the receipt

#### Scenario: legacy debt receipt still clears the gate

- **GIVEN** a legacy debt receipt at `.rddf/improvements/cleanup-<change>-debt.md` newer than
  execute_finished_at
- **WHEN** `check_review_debt_recorded` runs
- **THEN** `persisted` is True

### Requirement: deferral-scan-keeps-debt-receipts

The deferral scanner SHALL continue to scan `.rddf/reviews/debt/` documents (no exclusion
branch); unregistered deferral wording there SHALL still be reported. Noise is handled only
through `.rddf/deferral-exemptions.txt`.

#### Scenario: unregistered deferral in debt receipt is reported

- **GIVEN** a document under `.rddf/reviews/debt/` containing a bare deferral wording
- **WHEN** the deferral scan runs
- **THEN** a finding is reported for that path
