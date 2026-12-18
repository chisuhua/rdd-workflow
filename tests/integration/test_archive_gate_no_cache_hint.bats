#!/usr/bin/env bats
# tests/integration/test_archive_gate_no_cache_hint.bats
#
# fix-archive-gate-role-switch-guidance:
# no-valid-verdict-cache 分支提示必须给出本仓真实可执行下一步：
#   - 带 change 名的 `rddf rdd-verify <name>`
#   - 真实 SKILL 节名 `## LLM Verification Protocol (v2.0 新增 — 核心)`
#   - 保留既有 3 条出路（verdict cache 路径 / SKIP_RDD_VERIFIER + reason）
#   - 不写 opencode role-switch 等本仓不存在的命令
# 两条 gate root 路径（tracked=false 主仓 / tracked=true worktree）都要看到该提示。

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    export REPO_ROOT
    TEST_TMP="$(mktemp -d "${BATS_TMPDIR:-${TMPDIR:-/tmp}}/gatehint.XXXXXX")"
    MAIN="$TEST_TMP/main"
    mkdir -p "$MAIN/openspec/changes/test-change" "$MAIN/.rddf/state"
    git -C "$MAIN" init -q
    git -C "$MAIN" config user.email t@t
    git -C "$MAIN" config user.name t
    printf 'git:\n  openspec_tracked: false\n' > "$MAIN/.rddf/project.yaml"
    echo "- [x] task" > "$MAIN/openspec/changes/test-change/tasks.md"
    printf '%s\n' "## 验收标准" "- AC-1: works" > "$MAIN/openspec/changes/test-change/proposal.md"
    git -C "$MAIN" add . && git -C "$MAIN" commit -q -m init
    git -C "$MAIN" branch openspec/test-change
    ln -s "$REPO_ROOT/skills" "$MAIN/skills"
    cd "$MAIN"
}

teardown() {
    rm -rf "$TEST_TMP"
}

_check_hint() {
    run archive_gate_check test-change "$1"
    [ "$status" -eq 1 ]
    [[ "$output" == *"no valid verdict cache"* ]]
    # 带 change 名的可执行命令
    [[ "$output" == *"rddf rdd-verify test-change"* ]]
    # 真实节名
    [[ "$output" == *"LLM Verification Protocol (v2.0 新增 — 核心)"* ]]
    # 既有出路保留
    [[ "$output" == *".ac-verdict-test-change.json"* ]]
    [[ "$output" == *"SKIP_RDD_VERIFIER=yes"* ]]
    [[ "$output" == *"RDDF_VERIFIER_BYPASS_REASON"* ]]
    # 不引入不存在的治理面命令
    [[ "$output" != *"role-switch"* ]]
}

@test "AC-1..AC-3: tracked=false gate root (main) prints actionable hint" {
    source "$REPO_ROOT/_lib/archive.sh"
    _check_hint "$MAIN"
}

@test "AC-4: tracked=true gate root (worktree) prints the same hint" {
    WT="$TEST_TMP/wt"
    git -C "$MAIN" worktree add -q "$WT" openspec/test-change
    ln -s "$REPO_ROOT/skills" "$WT/skills"
    source "$REPO_ROOT/_lib/archive.sh"
    _check_hint "$WT"
}
