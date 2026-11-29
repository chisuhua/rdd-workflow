#!/usr/bin/env bats
# Verify skills/_lib/orchestrator_entry.sh::_resolve_project_root satisfies
# the contract defined in _lib/_resolve_project_root_contract.yaml
# (per consolidate-resolve-project-root-helpers).
#
# All 4 contract invariants tested:
#   - invariant_env_override (RDDF_PROJECT_ROOT env var)
#   - invariant_git_probe (canonical root: main repo root for a main repo AND
#     for a linked worktree; the submodule's own root inside a submodule —
#     per ADR-0033. NOT the raw `git rev-parse --show-toplevel` output)
#   - invariant_cwd_fallback (cwd as-is when no git repo)
#   - invariant_function_signature (returns absolute path string)
#
# Strategy: source orchestrator_entry.sh in isolated env, invoke
# _resolve_project_root, assert return value matches contract.
#
# Expected value comes from $CANONICAL_ROOT (test-side independent derivation
# in tests/test_helper.bash) — NOT from ${PROJECT_ROOT}, which is the checkout
# path (a linked worktree when the suite runs inside one) and was the reason
# this file locked the wrong expectation. See fix-worktree-root-resolver-contract.

load "../test_helper"

HELPER_FILE="${PROJECT_ROOT}/skills/_lib/orchestrator_entry.sh"

# Helper: source the helper file in a clean env (per add-skill-layer
# test pollution discovery: some tests leak RDDF_PROJECT_ROOT via
# cli_main.main()'s os.environ.setdefault at _lib/cli/__main__.py:203).
source_helper() {
    # shellcheck disable=SC1090
    ( unset RDDF_PROJECT_ROOT; source "${HELPER_FILE}" )
}

@test "bash helper: invariant_env_override returns env var path" {
    # Contract: if RDDF_PROJECT_ROOT env var set, return its value.
    run bash -c "
        export RDDF_PROJECT_ROOT='/explicit/override/path'
        source '${HELPER_FILE}'
        _resolve_project_root
    "
    [ "$status" -eq 0 ]
    [ "$output" = "/explicit/override/path" ]
}

@test "bash helper: invariant_git_probe returns canonical root" {
    # Contract: if env var unset and cwd in git repo, return the canonical root
    # (main repo root — also when the cwd is a linked worktree).
    # Run in a known git repo (this checkout).
    run bash -c "
        unset RDDF_PROJECT_ROOT
        cd '${PROJECT_ROOT}'
        source '${HELPER_FILE}'
        _resolve_project_root
    "
    [ "$status" -eq 0 ]
    [ "$output" = "${CANONICAL_ROOT}" ]
}

@test "bash helper: invariant_cwd_fallback returns cwd when not in git" {
    # Contract: if env var unset and cwd NOT in git repo, return cwd as-is.
    # Use a fresh temp dir (never /tmp — on CI / in a worktree /tmp may well
    # be inside a git repo).
    OUTSIDE="$(mktemp -d)"
    run bash -c "
        unset RDDF_PROJECT_ROOT
        cd '${OUTSIDE}'
        source '${HELPER_FILE}'
        _resolve_project_root
    "
    [ "$status" -eq 0 ]
    [ "$output" = "${OUTSIDE}" ]
    rm -rf "${OUTSIDE}"
}

@test "bash helper: invariant_function_signature returns absolute path string" {
    # Contract: returns string (non-empty) representing an absolute path.
    # Use git probe to get a known absolute path.
    run bash -c "
        unset RDDF_PROJECT_ROOT
        cd '${PROJECT_ROOT}'
        source '${HELPER_FILE}'
        _resolve_project_root
    "
    [ "$status" -eq 0 ]
    [ -n "$output" ]
    [[ "$output" == /* ]]  # starts with / (absolute path)
}
