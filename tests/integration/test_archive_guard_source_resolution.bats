#!/usr/bin/env bats
# tests/integration/test_archive_guard_source_resolution.bats
# ADR-0065 Decision 2（第 4 处按名硬编码）+ Decision 3 可见性：
# archive 的 file-presence guard 必须认得「派生 change 的 improvement 源」，
# 且两者都取不到时要**报出来**，而不是让 `if [ -f ]` 为假把整个 guard 静默跳过。

load ../test_helper

setup() {
    TMP="$(mktemp -d)"
    export TMP
    mkdir -p "$TMP/openspec/changes/derived-x" "$TMP/.rddf/improvements" "$TMP/.rddf/state/builder"
    # tasks 全勾，避免被更早的 incomplete 判据拦下（本测试只关心 guard）
    printf -- '- [x] Task 1\n- [x] Task 2\n' > "$TMP/openspec/changes/derived-x/tasks.md"
}

teardown() {
    rm -rf "$TMP"
}

@test "guard: 派生 change 通过 handoff 的 improvement_name 找到源并 cross-check" {
    cat > "$TMP/.rddf/improvements/sibling-src.md" <<'EOF'
# sibling-src

## What Changes

| 文件 | 类型 |
|---|---|
| `skills/definitely-missing-file.sh` | 新 |
EOF
    cat > "$TMP/.rddf/state/builder/derived-x.json" <<'EOF'
{"schema":"builder-handoff-v1","version":1,"change_name":"derived-x","improvement_name":"sibling-src"}
EOF
    run bash -c "source '$REPO_ROOT/_lib/archive.sh' && cd '$TMP' && RDDF_REQUIRE_FILES_PRESENT=yes archive_gate_check 'derived-x'"
    # 命中缺失文件 ⇒ guard 必须真的跑起来（BLOCK 或至少点名该路径）
    [[ "$output" == *"definitely-missing-file.sh"* ]]
}

@test "guard: 完全取不到 improvement 源时给出可见告警（不再静默跳过）" {
    run bash -c "source '$REPO_ROOT/_lib/archive.sh' && cd '$TMP' && archive_gate_check 'derived-x'"
    [[ "$output" == *"file-presence guard 本次未执行"* ]]
    [[ "$output" == *"derived-x"* ]]
}

@test "guard: 同名 improvement 仍然生效（basename 回落不回归）" {
    cat > "$TMP/.rddf/improvements/derived-x.md" <<'EOF'
# derived-x

## What Changes

| 文件 | 类型 |
|---|---|
| `skills/also-missing.py` | 改 |
EOF
    run bash -c "source '$REPO_ROOT/_lib/archive.sh' && cd '$TMP' && archive_gate_check 'derived-x'"
    [[ "$output" == *"also-missing.py"* ]]
}
