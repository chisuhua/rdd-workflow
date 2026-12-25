#!/usr/bin/env bats
# archive alignment gate (ADR-0068 D2/D3/D6/D7) — behaviour through the real
# archive_gate_check entry point.

setup() {
  REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
  export REPO_ROOT
  TEST_TMP="$(mktemp -d)"
  cd "$TEST_TMP"
  git init -q
  git config user.email "t@t"
  git config user.name "T"
  mkdir -p openspec/changes/ch-x .rddf/state
  echo "- [x] task" > openspec/changes/ch-x/tasks.md
  printf '## Acceptance Criteria\n- AC-1: works\n' > openspec/changes/ch-x/proposal.md
  git add . && git commit -q -m init
  git branch openspec/ch-x
}

teardown() {
  rm -rf "$TEST_TMP"
}

@test "alignment-gate: missing design.md is a skipped warning (default) + 引用为空（分列）" {
  SKIP_AC_VERIFICATION=yes RDDF_AC_VERIFY_BYPASS_REASON='test: AC 由 cache 覆盖' run bash -c \
    "source '$REPO_ROOT/_lib/archive.sh' && archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 0 ]
  [[ "$output" == *"引用为空"* ]]
  [[ "$output" == *"design.md"* ]]
  [[ "$output" != *"missing design.md / tasks.md"* ]]
}

@test "alignment-gate: missing design.md blocks under STRICT_CHANGE_GATE=yes" {
  STRICT_CHANGE_GATE=yes SKIP_AC_VERIFICATION=yes RDDF_AC_VERIFY_BYPASS_REASON='test: AC 由 cache 覆盖' run bash -c \
    "source '$REPO_ROOT/_lib/archive.sh' && archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 1 ]
}

@test "alignment-gate: FORCE_ARCHIVE_INCOMPLETE leaves a bypass-audit row" {
  FORCE_ARCHIVE_INCOMPLETE=yes run bash -c \
    "source '$REPO_ROOT/_lib/archive.sh' && archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 0 ]
  [ -f "$TEST_TMP/.rddf/state/.bypass-audit.jsonl" ]
  grep -q "FORCE_ARCHIVE_INCOMPLETE" "$TEST_TMP/.rddf/state/.bypass-audit.jsonl"
}

_seed_zero_ac_cache() {
  local extra="$1"
  local sha
  sha=$(git rev-parse openspec/ch-x)
  mkdir -p .rddf/state/verifier
  printf '{"schema_version":3,"change":"ch-x","codebase_commit":"%s","verdict":[]%s}\n' \
    "$sha" "$extra" > .rddf/state/verifier/.ac-verdict-ch-x.json
}

@test "0-AC: archive gate fails closed (complete=False)" {
  printf '## Why\n\nno acceptance criteria\n' > openspec/changes/ch-x/proposal.md
  git add . && git commit -q -m "drop ac"
  git branch -f openspec/ch-x HEAD
  _seed_zero_ac_cache ''
  SKIP_AC_VERIFICATION=no run bash -c \
    "source '$REPO_ROOT/_lib/archive.sh' && archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 1 ]
  [[ "$output" == *"incomplete"* ]]
  [[ "$output" == *"0 AC"* ]]
}

@test "0-AC: explicit exemption (ac_source=none + reason) allows + audits" {
  printf '## Why\n\nno acceptance criteria\n' > openspec/changes/ch-x/proposal.md
  git add . && git commit -q -m "drop ac"
  git branch -f openspec/ch-x HEAD
  _seed_zero_ac_cache ',"ac_source":"none","ac_source_reason":"no AC by design"'
  run bash -c \
    "source '$REPO_ROOT/_lib/archive.sh' && archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 0 ]
  [[ "$output" == *"0-AC explicit exemption accepted"* ]]
  grep -q "AC_SOURCE_NONE" "$TEST_TMP/.rddf/state/.bypass-audit.jsonl"
}

@test "alignment-gate: worktree copy is authoritative (dual-root V-6)" {
  WT="$BATS_TMPDIR/wt-align-$$"
  git worktree add -q "$WT" -b openspec/wt-change
  mkdir -p "$WT/openspec/changes/wt-change" "$WT/docs/adr"
  printf '## Acceptance Criteria\n- AC-1: x\n' > "$WT/openspec/changes/wt-change/proposal.md"
  echo "- [x] task" > "$WT/openspec/changes/wt-change/tasks.md"
  printf '依据 ADR-0001。\n' > "$WT/openspec/changes/wt-change/design.md"
  printf '# ADR-0001\n\n> **状态**: 已采纳\n\n## Context\n\nno verification\n' \
    > "$WT/docs/adr/ADR-0001-x.md"
  # main repo copy has a clean design (no ADR refs) — the worktree wins.
  mkdir -p openspec/changes/wt-change
  printf 'clean design, no refs\n' > openspec/changes/wt-change/design.md
  echo "- [x] task" > openspec/changes/wt-change/tasks.md
  SKIP_AC_VERIFICATION=yes RDDF_AC_VERIFY_BYPASS_REASON='test: AC 由 cache 覆盖' run bash -c \
    "source '$REPO_ROOT/_lib/archive.sh' && archive_gate_check wt-change '$TEST_TMP'"
  [ "$status" -eq 0 ]
  [[ "$output" == *"missing_verification: ADR-0001"* ]]
  git worktree remove --force "$WT" 2>/dev/null || true
}
