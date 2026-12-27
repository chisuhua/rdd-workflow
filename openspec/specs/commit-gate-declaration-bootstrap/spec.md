# commit-gate-declaration-bootstrap Specification

## Purpose
TBD - created by archiving change add-commit-gate-declaration-bootstrap. Update Purpose after archive.

## Requirements

### Requirement: A project SHALL be able to generate a non-trivial commit-gate declaration

`rddf commit-gate init` SHALL only auto-derive verification commands that are statically known to run tests, and SHALL refuse — with a copy-pasteable explicit-argv template and a dedicated exit code — when it cannot; a refusal MUST NOT write, stage or commit anything. It SHALL auto-derive `ctest --test-dir build --output-on-failure` for a repository whose `CMakeLists.txt` (root or any nested one, excluding `.git` / `build`) contains a non-comment `add_test(`, preferring that candidate over `pyproject.toml`; it SHALL accept `--timeout-ms <N>` and write `timeout_ms` only when given; it SHALL write only the top-level keys `verify_commands` and (optionally) `timeout_ms`

#### Scenario: A project with a test entry point gets a declaration
- **WHEN** a repository has a `test.sh` whose argument-less run prints help and exits 0, carries no declaration, and `rddf commit-gate init` runs
- **THEN** the command exits with the dedicated refusal code, `.rddf/commit-gate.json` is not written, and the output contains the explicit-argv template

#### Scenario: A toolchain entry point without test files is refused
- **WHEN** a repository has `go.mod` / `Cargo.toml` / `pyproject.toml` but no test files for that tool
- **THEN** the command refuses with the same dedicated exit code and does not write a declaration

#### Scenario: An existing valid declaration is reused
- **WHEN** `.rddf/commit-gate.json` already declares a non-shell `verify_commands` and `rddf commit-gate init --force` runs
- **THEN** the declaration keeps that argv verbatim and the output states that it was not re-derived

#### Scenario: A CMake project gets a ctest declaration

- **WHEN** a repository has a `CMakeLists.txt` with a non-comment `add_test(` and `rddf commit-gate init` runs
- **THEN** the command writes `.rddf/commit-gate.json` whose `verify_commands` is `[["ctest", "--test-dir", "build", "--output-on-failure"]]`, keeps only the `verify_commands` (+ optional `timeout_ms`) top-level keys, and prints a hint that the build directory must be configured first (`cmake -B build`)

### Requirement: rdd doctor SHALL report unusable commit-gate declarations

`rddf doctor --category commit-gate` SHALL report a WARNING for each of five faces, checked in order and mutually exclusive (at most one finding): missing declaration, shell declaration, untracked declaration, bare script entry, and a declaration whose commands are auto-derived non-cmake toolchain candidates while the repository has CMake test evidence (a non-comment `add_test(` in a `CMakeLists.txt`) and no declared `ctest` command. The mismatch/shell/untracked faces SHALL name `.rddf/commit-gate.json`; a missing declaration SHALL name the expected path

#### Scenario: A shell declaration is reported
- **WHEN** `.rddf/commit-gate.json` declares a single `true` command and `rddf doctor --category commit-gate` runs
- **THEN** a WARNING names the file and calls the declaration a shell

#### Scenario: A declaration missing the in-repo ctest entry is reported

- **WHEN** a repository has a `CMakeLists.txt` with a non-comment `add_test(` and `.rddf/commit-gate.json` declares only `python3 -m pytest`, and `rddf doctor --category commit-gate` runs
- **THEN** one WARNING names `.rddf/commit-gate.json` and mentions `ctest --test-dir build --output-on-failure`
