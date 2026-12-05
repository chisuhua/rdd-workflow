#!/usr/bin/env bats
# cwd = linked worktree: the 6 entry points an agent reaches inside the tree
# (proposal add-worktree-script-smoke-matrix).
#
# Judgement (proposal 「判据收敛为 3 条」):
#   ① exit ∈ the scenario's expected-result table (recorded below);
#   ② stderr contains no doubled path matching /.rddf/wt/[^/]+/.rddf/wt/;
#   ③ post-state contains only the declared differences.
# The helper unsets PROJECT_ROOT/RDDF_PROJECT_ROOT and runs with cwd=$WT —
# see tests/e2e/_lib/worktree_cwd.bash for why that is mandatory.

setup() {
    load "$BATS_TEST_DIRNAME/../_lib/worktree_cwd"
    REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/../../.." && pwd)"
    TMP="$(mktemp -d "${BATS_TMPDIR:-${TMPDIR:-/tmp}}/wtcwd.XXXXXX")"
}

teardown() {
    worktree_cwd::teardown "$TMP"
}

# --- Task 1: harness self-check ---------------------------------------------

@test "harness: fixture is a real linked worktree" {
    worktree_cwd::setup "$TMP" demo
    [ -d "$WT" ]
    [ "$(git -C "$WT" rev-parse --show-toplevel)" = "$(cd "$WT" && pwd -P)" ]
    [ -z "$(git -C "$WT" rev-parse --show-superproject-working-tree)" ]
    [ "$(git -C "$WT" rev-parse --abbrev-ref HEAD)" = "openspec/demo" ]
}

# --- Task 2: S-1 phase3_archive.sh ------------------------------------------

@test "S-1: phase3 from worktree cwd — no doubled path" {
    worktree_cwd::setup "$TMP" demo
    local rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-builder/scripts/phase3_archive.sh" demo || rc=$?

    # ① expected-result table: 0 = archived, 3 = precondition refusal.
    case "$rc" in
        0|3) ;;
        *) echo "unexpected exit: $rc"; cat "$WT_ERR"; return 1 ;;
    esac

    # ② no doubled path (bats `run`: a bare `!` is not a reliable negation
    #    inside a @test body — it printed the match yet still reported ok).
    run grep -E '/\.rddf/wt/[^/]+/\.rddf/wt/' "$WT_ERR"
    [ "$status" -ne 0 ]

    # ③ declared post-state: the fixture worktree still exists (P3 did not
    #    silently archive the wrong thing).
    [ -d "$WT" ]
}

# --- Task 3: S-2 phase2_execute.sh ------------------------------------------

@test "S-2: phase2 from worktree cwd — no nested worktree" {
    worktree_cwd::setup "$TMP" demo
    mkdir -p "$MAIN/openspec/changes/demo2"
    printf '# proposal\n' > "$MAIN/openspec/changes/demo2/proposal.md"
    printf '## Tasks\n\n- [ ] t\n' > "$MAIN/openspec/changes/demo2/tasks.md"
    printf '# plan\n' > "$MAIN/.rddf/plans/demo2.md"

    local rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-builder/scripts/phase2_execute.sh" demo2 || rc=$?

    # ① expected-result table: 0 = tree prepared, 3 = fail-closed precondition.
    case "$rc" in
        0|3) ;;
        *) echo "unexpected exit: $rc"; cat "$WT_ERR"; return 1 ;;
    esac

    # ② no worktree whose path starts with the CURRENT worktree's real path
    #    (trailing slash: `demo` must not match `demo2`).
    local wt_phys
    wt_phys="$(cd "$WT" && pwd -P)"
    run bash -c "git -C '$MAIN' worktree list --porcelain | grep -E '^worktree ' | grep -F '$wt_phys/'"
    [ "$status" -ne 0 ]

    # no doubled path in stderr either
    run grep -E '/\.rddf/wt/[^/]+/\.rddf/wt/' "$WT_ERR"
    [ "$status" -ne 0 ]
}

# --- Task 4: S-3 phase2_5_review.sh -----------------------------------------

@test "S-3: phase2_5 review writes state to the main repo" {
    worktree_cwd::setup "$TMP" demo
    mkdir -p "$MAIN/.rddf/state/builder"
    printf '{"execution_mode_decision":{"mode":"worktree"},"implementation_status":"in_progress"}\n' \
        > "$MAIN/.rddf/state/builder/demo.json"

    local rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh" \
        demo --auto-approve || rc=$?
    [ "$rc" -eq 0 ]

    # ③ declared post-state: review_status lands in the MAIN repo; the
    #    worktree's gitignored .rddf/state/ must not gain a builder handoff.
    run python3 -c "import json; print(json.load(open('$MAIN/.rddf/state/builder/demo.json')).get('review_status'))"
    [ "$output" = "merge" ]
    [ ! -f "$WT/.rddf/state/builder/demo.json" ]
}

# --- Task 5: S-4 read side under cwd=worktree -------------------------------

@test "S-4: read side under cwd=worktree" {
    worktree_cwd::setup "$TMP" demo
    # The registry lives in the MAIN repo; a linked worktree never carries it
    # (.rddf/state/ is gitignored).
    printf '{"version":7,"updated_at":"2026-12-05T00:00:00+00:00","current_phase":"default","changes":[]}\n' \
        > "$MAIN/.rddf/state/iteration.json"
    # A task-complete change on the worktree side (artifacts authority).
    mkdir -p "$WT/openspec/changes/demo3"
    printf '# proposal\n' > "$WT/openspec/changes/demo3/proposal.md"
    printf '## Tasks\n\n- [x] done\n' > "$WT/openspec/changes/demo3/tasks.md"

    # AC-4: scan_queue must NAME the eligible change (rc=0 + empty = false green)
    local rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-verifier/scripts/scan_queue.sh" || rc=$?
    [ "$rc" -eq 0 ]
    run grep -q "demo3" "$WT_OUT"
    [ "$status" -eq 0 ]

    rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-doctor/scripts/doctor.sh" --gate structural || rc=$?

    # ① documented exit set: 0 = no findings, 1 = warnings only.
    case "$rc" in
        0|1) ;;
        *) echo "unexpected doctor exit: $rc"; cat "$WT_ERR"; return 1 ;;
    esac
    # no crash on the read side
    run grep -E 'Traceback|unbound variable|command not found' "$WT_ERR"
    [ "$status" -ne 0 ]
    # ③ the state category reads the main repo registry ⇒ no CRITICAL there
    run grep -E 'state \(critical=0' "$WT_OUT"
    [ "$status" -eq 0 ]
    # the read side must not have written into the worktree copy
    [ ! -f "$WT/.rddf/state/.doctor-report.json" ]
}

# --- Task 6: run_verification.sh regression lock -----------------------------

@test "S-5: run_verification stages context in the MAIN repo from worktree cwd" {
    worktree_cwd::setup "$TMP" demo

    local rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-verifier/scripts/run_verification.sh" demo || rc=$?

    # ① expected-result table: 0 = context staged, 2 = proposal without ACs.
    case "$rc" in
        0|2) ;;
        *) echo "unexpected exit: $rc"; cat "$WT_ERR"; return 1 ;;
    esac
    # ③ staged context lands in the MAIN repo state root, never the worktree copy
    [ ! -f "$WT/.rddf/state/verifier/rdd-verify-context-demo.json" ]
    if [ "$rc" -eq 0 ]; then
        [ -f "$MAIN/.rddf/state/verifier/rdd-verify-context-demo.json" ]
    fi
}

# --- Task 6: resolver parity (the regression lock) --------------------------

@test "S-6: bash and python resolvers agree on the MAIN root in a worktree" {
    worktree_cwd::setup "$TMP" demo
    local main_phys
    main_phys="$(cd "$MAIN" && pwd -P)"

    run bash -c "cd '$WT' && env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT bash -c 'source \"$REPO_ROOT/skills/_lib/orchestrator_entry.sh\"; _resolve_project_root'"
    [ "$status" -eq 0 ]
    local got
    got="$(printf '%s' "$output" | head -1)"
    [ "$(cd "$got" && pwd -P)" = "$main_phys" ]

    run bash -c "cd '$WT' && env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT python3 -c \"import sys; sys.path.insert(0,'$REPO_ROOT'); from _lib.cli.__main__ import resolve_project_root; print(resolve_project_root())\""
    [ "$status" -eq 0 ]
    got="$(printf '%s' "$output" | head -1)"
    [ "$(cd "$got" && pwd -P)" = "$main_phys" ]
}

# --- Task 7: zero pollution --------------------------------------------------

@test "S-7: scenarios leave the real repo untouched" {
    load "$BATS_TEST_DIRNAME/../_lib/isolation"
    REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/../../.." && pwd)"
    local before="$TMP/before.snapshot"
    isolation::snapshot_repo_state "$before"

    worktree_cwd::setup "$TMP/fixture" demo
    local rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-builder/scripts/phase3_archive.sh" demo || rc=$?
    rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-verifier/scripts/scan_queue.sh" || rc=$?
    rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-doctor/scripts/doctor.sh" --gate structural || rc=$?

    isolation::verify_zero_pollution "$before"
}
