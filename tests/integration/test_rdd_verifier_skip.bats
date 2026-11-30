#!/usr/bin/env bats
# test_rdd_verifier_skip.bats — SKIP_RDD_VERIFIER + cost guardrail tests
#
# Per ADR-0034 §7.3: SKIP env var + MAX_CHANGES cost guardrail.
load test_helper

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    export REPO_ROOT
    TEST_TMP="$(mktemp -d)"
    export TEST_TMP
    unset PROJECT_ROOT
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
# 发现逻辑已是 **disk 派生**（_lib/verifier/discovery.py::discover_eligible）：
# eligible 由 `openspec/changes/<name>/tasks.md` 决定，iteration.json 不再参与
# ⇒ 只写 iteration.json 的 fixture 恒空队列。
_mk_change() {
    local name="$1" total="${2:-1}" done="${3:-1}" i
    mkdir -p "openspec/changes/$name"
    {
        echo "## Tasks"
        echo
        for ((i = 1; i <= total; i++)); do
            if [ "$i" -le "$done" ]; then echo "- [x] task $i"; else echo "- [ ] task $i"; fi
        done
    } > "openspec/changes/$name/tasks.md"
}

@test "skip: SKIP_RDD_VERIFIER=yes returns exit 3 (fail closed bypass)" {
    # v4 ADR-0034 §7.1 amended by ADR-0045: SKIP without RDDF_VERIFIER_BYPASS_REASON
    # is fail-closed (exit 3, requires audited bypass reason). v3 expected exit 2.
    SKIP_RDD_VERIFIER=yes run python3 "$REPO_ROOT/_lib/cli/rdd_verify_cmd.py"
    [ "$status" -eq 3 ]
    [[ "$output" == *"SKIP_RDD_VERIFIER"* ]]
    [[ "$output" == *"RDDF_VERIFIER_BYPASS_REASON"* ]]
}

@test "skip: SKIP_RDD_VERIFIER=yes overrides --max-changes and other args" {
    cat > .rddf/state/iteration.json <<'EOF'
{"changes": [{"name": "a", "status": "completed", "tasks_done": 1, "tasks_total": 1}]}
EOF
    SKIP_RDD_VERIFIER=yes run python3 "$REPO_ROOT/_lib/cli/rdd_verify_cmd.py" --max-changes 5
    [ "$status" -eq 3 ]
    [[ "$output" == *"SKIP_RDD_VERIFIER"* ]]
}

@test "skip: SKIP_RDD_VERIFIER=yes with BYPASS_REASON exits 0" {
    # v4 fail-closed bypass: when SKIP_RDD_VERIFIER=yes AND RDDF_VERIFIER_BYPASS_REASON
    # is set, the verifier logs an audited bypass and returns 0 (no work to verify).
    cat > .rddf/state/iteration.json <<'EOF'
{"changes": [{"name": "a", "status": "completed", "tasks_done": 1, "tasks_total": 1}]}
EOF
    SKIP_RDD_VERIFIER=yes RDDF_VERIFIER_BYPASS_REASON="Wave X2 test" \
        run python3 "$REPO_ROOT/_lib/cli/rdd_verify_cmd.py"
    [ "$status" -eq 0 ]
}

@test "skip: empty iteration.json returns 0 (no work to do)" {
    echo '{"changes": []}' > .rddf/state/iteration.json
    run python3 "$REPO_ROOT/_lib/cli/rdd_verify_cmd.py"
    [ "$status" -eq 0 ]
    [[ "$output" == *"No eligible"* ]]
}

@test "skip: --max-changes 2 limits scan output to 2 changes" {
    # disk 派生：5 个 change 目录，tasks.md 全部已勾 ⇒ 5 个 eligible ⇒ 取前 2 个
    _mk_change c1; _mk_change c2; _mk_change c3; _mk_change c4; _mk_change c5
    run python3 "$REPO_ROOT/_lib/cli/rdd_verify_cmd.py" --dry-run --max-changes 2
    [ "$status" -eq 0 ]
    # v4 dry-run output: "[dry-run] Would verify N change(s):" then "  - <name>"
    [[ "$output" == *"Would verify 2 change"* ]]
    [[ "$output" == *"  - c1"* ]]
    [[ "$output" == *"  - c2"* ]]
    [[ ! "$output" == *"  - c3"* ]]
    [[ ! "$output" == *"  - c5"* ]]
}

@test "skip: RDDF_VERIFIER_MAX_CHANGES env var honored as default" {
    _mk_change x1; _mk_change x2; _mk_change x3
    RDDF_VERIFIER_MAX_CHANGES=2 run python3 "$REPO_ROOT/_lib/cli/rdd_verify_cmd.py" --dry-run
    [ "$status" -eq 0 ]
    [[ "$output" == *"Would verify 2 change"* ]]
    [[ "$output" == *"  - x1"* ]]
    [[ "$output" == *"  - x2"* ]]
    [[ ! "$output" == *"  - x3"* ]]
}

@test "skip: --max-changes CLI flag overrides env var" {
    _mk_change y1; _mk_change y2; _mk_change y3
    RDDF_VERIFIER_MAX_CHANGES=5 run python3 "$REPO_ROOT/_lib/cli/rdd_verify_cmd.py" \
        --dry-run --max-changes 1
    [ "$status" -eq 0 ]
    [[ "$output" == *"Would verify 1 change"* ]]
    [[ "$output" == *"  - y1"* ]]
    [[ ! "$output" == *"  - y2"* ]]
    [[ ! "$output" == *"  - y3"* ]]
}

@test "skip: --help shows expected flags" {
    run python3 "$REPO_ROOT/_lib/cli/rdd_verify_cmd.py" --help
    [ "$status" -eq 0 ]
    [[ "$output" == *"--dry-run"* ]]
    [[ "$output" == *"--max-changes"* ]]
    [[ "$output" == *"--loop"* ]]
}