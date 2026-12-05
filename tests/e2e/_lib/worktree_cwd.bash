#!/usr/bin/env bash
# tests/e2e/_lib/worktree_cwd.bash
#
# Real linked-worktree fixture + non-interactive invoker for the
# `cwd = linked worktree` script scenarios (proposal
# add-worktree-script-smoke-matrix, per-root rule: state → main repo,
# artifacts → authoritative copy in the worktree).
#
# Contract enforced here:
#   - PROJECT_ROOT / RDDF_PROJECT_ROOT are UNSET for the invoked script
#     (`env -u`). tests/test_helper.bash exports PROJECT_ROOT=$REPO_ROOT by
#     default; leaving it set would make the script run against the real repo
#     while assertions look at the fixture (false green + pollution).
#   - cwd = the real linked worktree (`git rev-parse --show-toplevel` == it).
#   - `timeout` + `</dev/null`: an interactive `read -r -p` must hit EOF, not
#     hang the suite.
#
# Callers source this file through bats `load ../_lib/worktree_cwd`.

#: Seconds a single scenario may run before it is treated as a hang.
: "${WORKTREE_CWD_TIMEOUT:=120}"

# worktree_cwd::setup <tmp_root> <change>
#   Creates <tmp_root>/main (fake project, git repo) plus a REAL linked
#   worktree at <tmp_root>/main/.rddf/wt/<change> on branch openspec/<change>.
#   Sets MAIN and WT. Returns non-zero on any git failure (fail loud).
worktree_cwd::setup() {
    local tmp="$1" change="$2"
    MAIN="$tmp/main"
    WT="$MAIN/.rddf/wt/$change"

    mkdir -p "$MAIN/openspec/changes/$change" "$MAIN/openspec/specs" \
             "$MAIN/.rddf/state" "$MAIN/.rddf/plans"
    # The worktree path lives under .rddf/wt/ — ignore it or `git worktree add`
    # refuses to place the tree inside a tracked directory.
    printf '.rddf/wt/\n.rddf/state/\n' > "$MAIN/.gitignore"

    printf '# proposal\n' > "$MAIN/openspec/changes/$change/proposal.md"
    printf '## Tasks\n\n- [ ] task one\n' > "$MAIN/openspec/changes/$change/tasks.md"
    printf '# plan\n' > "$MAIN/.rddf/plans/$change.md"

    git -C "$MAIN" init -q -b main
    git -C "$MAIN" config user.email "e2e@test.local"
    git -C "$MAIN" config user.name "e2e test"
    git -C "$MAIN" add -A
    git -C "$MAIN" commit -q -m "e2e: fixture initial"

    git -C "$MAIN" worktree add -q -b "openspec/$change" "$WT" main
}

# worktree_cwd::teardown <tmp_root>
#   Removes the fixture; prunes stale worktree metadata so a failed scenario
#   does not pollute the next one's "no residue" assertion.
worktree_cwd::teardown() {
    local tmp="$1"
    [ -n "${MAIN:-}" ] && [ -d "$MAIN" ] && git -C "$MAIN" worktree prune 2>/dev/null || true
    [ -d "$tmp" ] && rm -rf "$tmp"
}

# worktree_cwd::run <script_abs_path> [args...]
#   Runs <script> with cwd=$WT and PROJECT_ROOT/RDDF_PROJECT_ROOT unset.
#   stdout/stderr are captured into $WT_OUT / $WT_ERR; returns the exit code.
worktree_cwd::run() {
    local script="$1"
    shift
    WT_OUT="$WT/.smoke.out"
    WT_ERR="$WT/.smoke.err"
    local rc=0
    ( cd "$WT" && env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT \
        timeout "$WORKTREE_CWD_TIMEOUT" bash "$script" "$@" \
        </dev/null >"$WT_OUT" 2>"$WT_ERR" ) || rc=$?
    return "$rc"
}

# worktree_cwd::diff_paths <main_repo> <worktree>
#   Prints "main:<n> worktree:<n>" for .rddf/state file counts — the semantic
#   assertion "state landed in the main repo, not the worktree copy".
worktree_cwd::state_file_count() {
    local dir="$1/.rddf/state"
    [ -d "$dir" ] || { echo 0; return; }
    find "$dir" -type f 2>/dev/null | wc -l | tr -d ' '
}
