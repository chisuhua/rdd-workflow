# verdict-cache-ac-fingerprint Specification

## Purpose
TBD - created by archiving change verdict-cache-ac-text-fingerprint. Update Purpose after archive.

## Requirements

### Requirement: verdict-cache-ac-text-fingerprint

The system SHALL record an **optional** AC-text fingerprint in the verdict
cache, and SHALL treat a verdict as stale only when the cached fingerprint and
the current proposal's fingerprint are BOTH known and DIFFER. A missing
fingerprint on either side means "unknown" and SHALL NOT make it stale.

The fingerprint SHALL be derived from the single AC parser (`parse_acs`) and
SHALL be path-independent: the same AC text yields the same value wherever it
is read.

#### Scenario: a verdict whose AC text was edited is stale

- **GIVEN** a verdict cache that carries an AC-text fingerprint
- **WHEN** the proposal's `## Acceptance` text changes while the code and the
  branch tip stay the same
- **THEN** the cache is reported as stale
- **AND** the AC ids may be unchanged — the text alone is enough

#### Scenario: an old cache without a fingerprint stays fresh

- **GIVEN** a verdict cache written before the fingerprint existed
- **WHEN** the freshness of that cache is judged
- **THEN** the judgement degrades to the branch-tip rule
- **AND** no warning is emitted
- **AND** the cache's `schema_version` is unchanged

#### Scenario: an archived proposal keeps its verdict valid

- **GIVEN** a proposal with a given AC text
- **WHEN** the same text is read from the archived location
- **THEN** the computed fingerprint is identical
