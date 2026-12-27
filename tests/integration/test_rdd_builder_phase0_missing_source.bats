#!/usr/bin/env bats
# tests/integration/test_rdd_builder_phase0_missing_source.bats
# ADR-0065 Decision 3/4: P0 的输入缺失必须是可判失败，而不是静默降级。
#
# 覆盖两条实测过的静默链（修复前这两条必须红）：
#   链①  proposal.md 与 improvement 都缺 ⇒ AC_COUNT 取初值 0 ⇒ advisory=simple 时
#        auto-pick 直接落 case 5 dispatch-quick（绕过 P1-P3），exit 0。
#   链②  源文件存在但 `## Acceptance` 段 0 条 ⇒ `grep -c || echo 0` 双打印成
#        "0\n0" ⇒ :132 比较报错为假 ⇒ case 1 生成 0-AC proposal ⇒ verifier pass-through。
# 期望（ADR-0065）：两条都非零退出，且 stderr 指名缺失物与出口。

load test_helper

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    PHASE0="$REPO_ROOT/skills/rdd-builder/scripts/phase0_approval.sh"
    WORK_TMP="$(mktemp -d)"
    cd "$WORK_TMP"
    git init -q .
    mkdir -p openspec/changes/no-source .rddf/state/builder .rddf/improvements
}

teardown() {
    rm -rf "$WORK_TMP"
}

write_handoff_route() {
    cat > .rddf/state/.planner-handoff.json <<EOF
{"schema":"planner-handoff-v1","version":1,"owner":"rdd-planner","recommended_route":"$1"}
EOF
}

run_p0() {
    run env PROJECT_ROOT="$WORK_TMP" bash "$PHASE0" "$@"
}

# ── 链①：两文件都缺 ────────────────────────────────────────────────────────
@test "ADR-0065 E1: 无 proposal 无 improvement 时 P0 非零退出（不再静默落 case 5）" {
    write_handoff_route simple
    run_p0 no-source
    [ "$status" -ne 0 ]
}

@test "ADR-0065 E1: 缺失时报错指名两个缺失路径，便于人工补救" {
    write_handoff_route simple
    run_p0 no-source
    [[ "$output" == *"openspec/changes/no-source/proposal.md"* ]]
    [[ "$output" == *".rddf/improvements/no-source.md"* ]]
}

@test "ADR-0065 E1: 缺失时给出两个出口（指定来源 / 先建 improvement）" {
    write_handoff_route simple
    run_p0 no-source
    [[ "$output" == *"--from-improvement"* ]]
}

@test "ADR-0065 E1: 显式 --dispatch-quick 也不得凭空派发无源 change" {
    write_handoff_route simple
    run_p0 no-source --dispatch-quick
    [ "$status" -ne 0 ]
    [ ! -f .rddf/state/rdd-quick-context.json ]
}

@test "ADR-0065 E1: --auto-approve 不得绕过无源判定" {
    write_handoff_route complex
    run_p0 no-source --auto-approve
    [ "$status" -ne 0 ]
}

# ── 链②：源存在但 0 条 AC ──────────────────────────────────────────────────
@test "ADR-0065 E1: improvement 存在但 Acceptance 段 0 条 ⇒ 非零退出" {
    write_handoff_route complex
    cat > .rddf/improvements/zero-ac.md <<'EOF'
---
name: zero-ac
priority: P3
---

## Why
nothing to assert

## What Changes
- docs/README.md

## 关键场景

- GIVEN x WHEN y THEN z

## Acceptance

## Capabilities
MUST: nothing
EOF
    mkdir -p openspec/changes/zero-ac
    run env PROJECT_ROOT="$WORK_TMP" bash "$PHASE0" zero-ac
    [ "$status" -ne 0 ]
    [ ! -f openspec/changes/zero-ac/proposal.md ]
}

@test "ADR-0065 D4: AC_COUNT 数值归一后不再出现 integer expression expected" {
    write_handoff_route complex
    cat > .rddf/improvements/noisy.md <<'EOF'
---
name: noisy
priority: P3
---

## Why

x

## What Changes

- docs/README.md

## 关键场景

- GIVEN x WHEN y THEN z

## Acceptance

## Capabilities
MUST: nothing
EOF
    mkdir -p openspec/changes/noisy
    run env PROJECT_ROOT="$WORK_TMP" bash "$PHASE0" noisy
    [[ "$output" != *"integer expression expected"* ]]
}
