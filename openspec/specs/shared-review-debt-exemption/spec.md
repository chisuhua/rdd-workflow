# shared-review-debt-exemption Specification

## Purpose
TBD - created by archiving change share-review-debt-exemption-policy. Update Purpose after archive.

## Requirements

### Requirement: shared-review-debt-predicate

The P2.5 review-debt gate (`_lib/review_debt_checker.py`) and rdd-doctor's
review-debt check SHALL share one judgement predicate (`classify_marker` plus
the vocabulary / skip-prefix / placeholder / ticket data), while their scan
surfaces (language set, skip dirs, `vendor_dirs`, stale report shape, scan
root) remain intentionally different and documented.

#### Scenario: one predicate, two consumers

- **GIVEN** a fixture limited to `.py`/`.sh`/`.bats` outside excluded dirs
- **WHEN** the gate and the doctor check judge the same markers
- **THEN** they agree on which markers count as debt
- **AND** a `.go` marker is gate-only (documented difference)

### Requirement: review-debt-exemption-attribution

A `ReviewDebtVerdict` SHALL report how many markers were exempted and which
sources exempted them (`exempted_count`, `exemption_sources`), and the gate's
stderr SHALL print that distribution.

#### Scenario: exempted markers are attributable

- **GIVEN** markers exempted by path prefix, vocabulary, placeholder, ticket and
  the repo exemption file plus one real debt marker
- **WHEN** the gate runs
- **THEN** `found_count == 1`, `exempted_count == 5`
- **AND** `exemption_sources` lists all five sources

### Requirement: repo-exemption-graded-authorization

`_VOCABULARY_FILES` SHALL allow production source paths but require a non-empty
reason and participate in stale-cleanup reporting. The repo-level exemption
list `.rddf/review-debt-exemptions.txt` SHALL NOT point at the checking
machinery (`_lib/`, `skills/rdd-builder/`, `skills/rdd-doctor/`) and SHALL stay
fail-closed for absolute paths / backslashes / `..`.

#### Scenario: forbidden repo exemption is ignored and reported

- **GIVEN** an exemption entry `_lib/forbidden.py` for a file containing a bare marker
- **WHEN** the gate and doctor check run
- **THEN** the marker is still reported as debt
- **AND** the doctor flags the forbidden exemption entry
