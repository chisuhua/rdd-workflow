#!/usr/bin/env bats
# test_rdd_verifier_helpers.bats — Integration tests for 4 bash helpers
#
# Per ADR-0034 §4.1: scan_queue / run_verification / classify_failure / route_loop
#
# CRITICAL: test_helper.bash exports PROJECT_ROOT=$REPO_ROOT globally.
# We must unset it in setup() so our scripts fall back to git toplevel
# (= TEST_TMP after setup's `cd $TEST_TMP` + `git init`) for proper isolation.
load test_helper

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    export REPO_ROOT
    TEST_TMP="$(mktemp -d)"
    export TEST_TMP
    unset PROJECT_ROOT  # Force fallback to git toplevel (= TEST_TMP)
    cd "$TEST_TMP"
    git init -q
    git config user.email "t@t"
    git config user.name "T"
    echo "x" > x.txt
    git add x.txt
    git commit -q -m "init"
    mkdir -p .rddf/state
}

teardown() {
    rm -rf "$TEST_TMP"
}

# --- disk 派生的 fixture 助手 ---------------------------------------------
# 发现逻辑已是 **disk 派生**（_lib/verifier/discovery.py::discover_eligible，
# fix-verifier-discovery-disk-derive 2026-11-27）：eligible 由
# `openspec/changes/<name>/tasks.md` 的勾选情况 + disk 状态决定，
# iteration.json 不再参与 ⇒ 只写 iteration.json 的 fixture 恒空队列。
#
# _mk_change <name> <total> <done>：建一个 change 目录，tasks.md 含 total 个
# 任务、其中 done 个已勾（勾选顺序在前 ⇒ 前 done 个是 [x]）。
_mk_change() {
    local name="$1" total="$2" done="$3" i line
    mkdir -p "openspec/changes/$name"
    {
        echo "## Tasks"
        echo
        for ((i = 1; i <= total; i++)); do
            if [ "$i" -le "$done" ]; then line="- [x] task $i"; else line="- [ ] task $i"; fi
            echo "$line"
        done
    } > "openspec/changes/$name/tasks.md"
}

# === scan_queue.sh ===

@test "scan_queue.sh: empty iteration.json returns empty stdout" {
    echo '{"changes": []}' > .rddf/state/iteration.json
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/scan_queue.sh"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}

@test "scan_queue.sh: filters implemented task-complete changes" {
    # disk 派生（fix-verifier-discovery-disk-derive，2026-11-27）：
    #   a = 2/2 已勾          ⇒ completed  ⇒ eligible
    #   b = 1/2 已勾          ⇒ planned    ⇒ 任务未全勾 ⇒ 不可验
    #   c = 3/3 已勾 + worktree ⇒ in_worktree ⇒ eligible
    #   d = 已归档            ⇒ 住在 openspec/changes/archive/ ⇒ 按构造排除
    _mk_change a 2 2
    _mk_change b 2 1
    _mk_change c 3 3
    # `in_worktree` 的判据是「有 worktree 停在 openspec/<name> 分支上」——
    # 与 tests/integration/test_rdd_verifier_self_contained.bats::_make_change 同一写法
    # （主 worktree 停在该分支上即可，git worktree list 会列出它）。
    git checkout -q -b openspec/c
    mkdir -p openspec/changes/archive/2026-01-01-d
    printf '## Tasks\n\n- [x] d1\n' > openspec/changes/archive/2026-01-01-d/tasks.md

    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/scan_queue.sh"
    [ "$status" -eq 0 ]
    [ "$output" = "a c" ]
}

@test "scan_queue.sh: missing iteration.json returns empty" {
    rm -f .rddf/state/iteration.json
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/scan_queue.sh"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}

@test "scan_queue.sh: honors RDDF_VERIFIER_MAX_CHANGES" {
    _mk_change a 1 1
    _mk_change b 1 1
    _mk_change c 1 1
    export RDDF_VERIFIER_MAX_CHANGES=2
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/scan_queue.sh"
    [ "$status" -eq 0 ]
    [ "$output" = "a b" ]
    unset RDDF_VERIFIER_MAX_CHANGES
}

# === run_verification.sh (v2.0 per ADR-0045) ===

@test "run_verification.sh: missing change_name exits 3 with usage" {
    # ADR-0045 v2.0: missing arg → exit 3 + usage hint (was exit 2 pre-v2.0).
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/run_verification.sh"
    [ "$status" -eq 3 ]
    [[ "$output" == *"usage"* ]]
}

@test "run_verification.sh: missing proposal.md (in TEST_TMP) exits 2" {
    # ADR-0045 v2.0: CLI backend resolves via script-relative path; if proposal.md
    # is absent, stage_verification_context returns None → exit 2 (skip).
    # Note: TEST_TMP has no repo layout so neither symlinked skills/ nor
    # ~/.agents path matters — the script's first lookup (SCRIPT_DIR/../../
    # _lib/cli/rdd_verify_cmd.py) finds the real repo CLI.
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/run_verification.sh" nonexistent-change
    [ "$status" -eq 2 ]
    [[ "$output" == *"proposal.md"* ]]
}

# === classify_failure.sh ===

@test "classify_failure.sh: missing cache exits 1" {
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/classify_failure.sh" no-cache-change
    [ "$status" -eq 1 ]
    [[ "$output" == *"verdict cache missing"* ]]
}

@test "classify_failure.sh: missing change_name exits 2" {
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/classify_failure.sh"
    [ "$status" -eq 2 ]
}

@test "classify_failure.sh: classifies 'missing' as implementation_gap" {
    mkdir -p .rddf/state/verifier
    cat > .rddf/state/verifier/.ac-verdict-test.json <<'EOF'
{"version":1,"change":"test","codebase_commit":"abc1234","verdict":[
  {"ac_id":"AC-1","status":"fail","confidence":0.9,"evidence":[],"reasoning":"Function is missing from codebase"}
],"ran_at":"2026-08-26T00:00:00Z","ran_by":"rdd-verifier"}
EOF
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/classify_failure.sh" test
    [ "$status" -eq 0 ]
    [ "$output" = "AC-1:implementation_gap" ]
}

@test "classify_failure.sh: classifies 'exists but' as proposal_drift" {
    mkdir -p .rddf/state/verifier
    cat > .rddf/state/verifier/.ac-verdict-test.json <<'EOF'
{"version":1,"change":"test","codebase_commit":"abc1234","verdict":[
  {"ac_id":"AC-1","status":"fail","confidence":0.9,"evidence":[],"reasoning":"Code exists but mismatches the AC"}
],"ran_at":"2026-08-26T00:00:00Z","ran_by":"rdd-verifier"}
EOF
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/classify_failure.sh" test
    [ "$status" -eq 0 ]
    [ "$output" = "AC-1:proposal_drift" ]
}

# === route_loop.sh ===

@test "route_loop.sh: missing args exits 2" {
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/route_loop.sh"
    [ "$status" -eq 2 ]
    [[ "$output" == *"usage"* ]]
}

@test "route_loop.sh: missing label exits 2" {
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/route_loop.sh" only-change
    [ "$status" -eq 2 ]
}

@test "route_loop.sh: implementation_gap routes to rdd-builder (P2)" {
    export RDDF_VERIFIER_MAX_LOOPS=3
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/route_loop.sh" route-gap-test implementation_gap
    [ "$status" -eq 0 ]
    [[ "$output" == *"rdd-builder"* ]]
    [[ "$output" == *"P2"* ]]
    [[ "$output" != *"guide-"* ]]
    unset RDDF_VERIFIER_MAX_LOOPS
}

@test "route_loop.sh: proposal_drift routes to rdd-builder (P1)" {
    export RDDF_VERIFIER_MAX_LOOPS=3
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/route_loop.sh" route-drift-test proposal_drift
    [ "$status" -eq 0 ]
    [[ "$output" == *"rdd-builder"* ]]
    [[ "$output" == *"P1"* ]]
    [[ "$output" != *"guide-"* ]]
    unset RDDF_VERIFIER_MAX_LOOPS
}

@test "route_loop.sh: halts after max_loops=2 (export env)" {
    export RDDF_VERIFIER_MAX_LOOPS=2
    bash "$REPO_ROOT/skills/rdd-verifier/scripts/route_loop.sh" halt-loop-test implementation_gap
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/route_loop.sh" halt-loop-test implementation_gap
    [ "$status" -eq 1 ]
    [[ "$output" == *"HALTED"* ]]
    unset RDDF_VERIFIER_MAX_LOOPS
}

@test "route_loop.sh: writes halted state to disk" {
    export RDDF_VERIFIER_MAX_LOOPS=1
    run bash "$REPO_ROOT/skills/rdd-verifier/scripts/route_loop.sh" halt-disk-test implementation_gap
    [ "$status" -eq 1 ]
    [ -f ".rddf/state/verifier/halt-disk-test.json" ]
    grep -q '"route": "halted"' .rddf/state/verifier/halt-disk-test.json
    unset RDDF_VERIFIER_MAX_LOOPS
}