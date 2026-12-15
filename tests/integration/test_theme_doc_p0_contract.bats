#!/usr/bin/env bats
# tests/integration/test_theme_doc_p0_contract.bats
# fix-theme-doc-p0-source-contract-drift — AC-1 ~ AC-6
#
# AC-1: the six superseded-clause / stale-status drifts in the theme docs are fixed
#       (asserted by anchor text, never by line number).
# AC-2: the --superseded-citations guard is discriminating (inject red, remove green,
#       whitelisted narrative green, zero-scan red).
# AC-3: the guard's rule set is machine-readable named constants.
# AC-4: the guard is wired into test.sh + CI.
# AC-5: the guard set stays in sync with the ADR corpus Supersedes lines.
# AC-6: the known blind spot (bare `(Decision N)`) and the docs/adr exclusion
#       are documented (--help).

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    CHECK="$REPO_ROOT/tests/scripts/check_md_links.py"
    WF="$REPO_ROOT/docs/architecture/workflow-phases.md"
    FLOW="$REPO_ROOT/docs/architecture/v4-pipeline-data-flow.md"
    TMP="$(mktemp -d)"
}

teardown() {
    rm -rf "$TMP"
}

# ---- AC-1: six rows -------------------------------------------------------

@test "AC-1 row1: v4.0.2 heading is no longer (planned) and says 已实施" {
    ! grep -qF '### v4.0.2 (planned) — LLM-augmented P0' "$WF"
    grep -qF '### v4.0.2 — LLM-augmented P0' "$WF"
    grep -qF '已实施' "$WF"
}

@test "AC-1 row2: LLM 数据源 cites ADR-0065 Decision 1 (not ADR-0049 Decision 4)" {
    ! grep -qF '**LLM 数据源** (per ADR-0049 Decision 4)' "$WF"
    grep -qF '**LLM 数据源** (per ADR-0065 Decision 1)' "$WF"
}

@test "AC-1 row3: FALLBACK line replaced by AC 计数源 (proposal first, skeleton fallback)" {
    ! grep -qF '**FALLBACK**: `openspec/changes/<change>/proposal.md` (仅当 improvement 缺失)' "$WF"
    grep -qF '**AC 计数源**: `openspec/changes/<change>/proposal.md`' "$WF"
    grep -qF '存在则优先' "$WF"
    grep -qF '骨架' "$WF"
}

@test "AC-1 row4: AC count line sources proposal.md ## 验收标准" {
    ! grep -qF 'AC 数量: N 个 (from .rddf/improvements/<change>.md ## Acceptance, primary data source)' "$WF"
    grep -qF 'AC 数量: N 个 (from openspec/changes/<change>/proposal.md ## 验收标准' "$WF"
    grep -qF '骨架' "$WF"
}

@test "AC-1 row5: v4.0.2.1 heading is no longer (planned)" {
    ! grep -qF '### v4.0.2.1 (planned) — 全自动决策模式' "$WF"
    grep -qF '### v4.0.2.1 — 全自动决策模式' "$WF"
}

@test "AC-1 row6: v4-pipeline P0 row mentions proposal.md and no longer requires planner attach first" {
    ! grep -qF 'improvement file missing | AI agent reports missing primary data source | user must run `rddf planner attach <change>` first' "$FLOW"
    grep -qF 'proposal.md 与 improvement 均缺失' "$FLOW"
    grep -qF 'rdd-builder P0 (per ADR-0065)' "$FLOW"
}

# ---- AC-2: guard discrimination -------------------------------------------

@test "AC-2 ①: injected superseded citation makes the guard red (names file + line)" {
    printf 'see per ADR-0049 Decision 4 for details\n' > "$TMP/injected.md"
    run python3 "$CHECK" --superseded-citations "$TMP/injected.md"
    [ "$status" -ne 0 ]
    echo "$output" | grep -qF 'injected.md:1'
    echo "$output" | grep -qF 'superseded'
}

@test "AC-2 ②: removing the injected line makes the guard green" {
    printf 'see the current contract for details\n' > "$TMP/clean.md"
    run python3 "$CHECK" --superseded-citations "$TMP/clean.md"
    [ "$status" -eq 0 ]
}

@test "AC-2 ③: whitelisted narrative files are not false positives" {
    run python3 "$CHECK" --superseded-citations
    [ "$status" -eq 0 ]
    grep -qF '取代原 ADR-0049 Decision 4' "$REPO_ROOT/skills/rdd-builder/SKILL.md"
    grep -qF 'Supersedes' "$REPO_ROOT/docs/adr/ADR-0065-p0-input-contract.md"
}

@test "AC-2 ④: zero files scanned must be red (anti false-green)" {
    run python3 "$CHECK" --superseded-citations "$TMP/does-not-exist.md"
    [ "$status" -ne 0 ]
    echo "$output" | grep -qF '0 files scanned'
}

# ---- AC-3: rule set is named constants ------------------------------------

@test "AC-3: superseded clause set is a named constant with the three terms" {
    python3 - "$REPO_ROOT" <<'PY'
import sys
sys.path.insert(0, sys.argv[1] + "/tests/scripts")
import check_md_links as m
assert set(m.SUPERSEDED_TERMS) == {
    ("ADR-0049", "Decision 4"),
    ("ADR-0050", "Decision 5"),
    ("ADR-0049", ":139-141"),
}, m.SUPERSEDED_TERMS
assert m.SUPERSEDED_NARRATIVE_MARKERS
assert m.SUPERSEDED_EXCLUDED_PREFIXES == ("docs/adr/", "openspec/")
assert m.SUPERSEDED_WHITELIST
PY
}

# ---- AC-4: guard is wired into gates + CI ---------------------------------

@test "AC-4: --superseded-citations is wired into test.sh and the CI workflow" {
    grep -qF 'check_md_links.py --superseded-citations' "$REPO_ROOT/test.sh"
    grep -qF 'check_md_links.py --superseded-citations' "$REPO_ROOT/.github/workflows/test.yml"
}

# ---- AC-5: set stays in sync with ADR corpus ------------------------------

@test "AC-5: ADR corpus Supersedes triples all exist in the guard set" {
    python3 - "$REPO_ROOT" <<'PY'
import sys
sys.path.insert(0, sys.argv[1] + "/tests/scripts")
import check_md_links as m
claims = m._adr_superseded_claims()
assert claims, "no Supersedes claims parsed from docs/adr"
missing = claims - set(m.SUPERSEDED_TERMS)
assert not missing, missing
PY
}

# ---- AC-6: documented blind spot ------------------------------------------

@test "AC-6: --help documents the bare (Decision N) blind spot and docs/adr exclusion" {
    run python3 "$CHECK" --help
    echo "$output" | grep -qF '(Decision N)'
    echo "$output" | grep -qF 'docs/adr/**'
}
