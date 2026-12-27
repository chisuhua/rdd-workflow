#!/usr/bin/env bats
# tests/integration/test_p0_delta_carrier_form.bats
#
# fix-p0-delta-carrier-form-classifier：P0 的 delta 载体判定。
#   - 显式声明「无 delta」⇒ 正常立项（不生成 delta、不产 specs/ 目录）
#   - 非法取值 ⇒ 报错指名该字段 + 合法取值清单（**不得**说「缺少语义要求」）

load ../test_helper

setup() {
    TEST_TMP=$(mktemp -d)
    mkdir -p "$TEST_TMP/.rddf/improvements" "$TEST_TMP/.rddf/state"
    printf '{"version": 6, "updated_at": "2026-12-04T00:00:00+00:00", "current_phase": "phase-1", "changes": []}\n' \
        > "$TEST_TMP/.rddf/state/iteration.json"
}

teardown() {
    cd /
    rm -rf "$TEST_TMP"
}

_write_improvement() {
    local name="$1" delta_value="$2"
    {
        printf -- '---\n优先级: P2\n状态: pending\n---\n\n## Why\nx\n\n## What Changes\nx\n\n'
        printf -- '## 关键场景\n\n- GIVEN x WHEN y THEN z\n\n## Capabilities\nx\n\n## Impact\nx\n\n## Acceptance\n\n- [ ] AC-1 demo\n- [ ] AC-2 demo\n\n'
        if [ -n "$delta_value" ]; then printf -- '**delta**: %s\n\n' "$delta_value"; fi
    } > "$TEST_TMP/.rddf/improvements/$name.md"
}

@test "AC-1: an explicit 'no delta' improvement is accepted (P0 exits 0, no specs/ dir)" {
    _write_improvement no-delta-demo "无（恢复既有契约的可达性）"
    run bash -c "cd '$TEST_TMP' && PROJECT_ROOT='$TEST_TMP' bash '$REPO_ROOT/skills/rdd-builder/scripts/phase0_approval.sh' no-delta-demo --from-improvement no-delta-demo"
    [ "$status" -eq 0 ]
    # 不是「输出里不能出现『语义要求』四个字」——「如需 delta 请提供 … 与 **语义要求**」
    # 是**提示文案**，合法出现；要断言的是**报错**那句不出现。
    [[ "$output" != *"缺少 **语义要求**"* ]]
    # 判据是「**没有产出 delta**」，不是「specs/ 目录不存在」：
    # P0 会先 `mkdir -p` 落点目录再调生成器 ⇒ 无 delta 时留下一个**空目录**
    # （已登记的 L4 半成品缺陷，本稿 Out Scope 明确不动它）。
    [ -z "$(find "$TEST_TMP/openspec/changes/no-delta-demo/specs" -name 'spec.md' 2>/dev/null)" ]
    [ -f "$TEST_TMP/openspec/changes/no-delta-demo/proposal.md" ]
}

@test "AC-2: an illegal delta value is refused with the field named (and NOT 'missing 语义要求')" {
    _write_improvement bad-demo "行为不变：修的是日志"
    run bash -c "cd '$TEST_TMP' && PROJECT_ROOT='$TEST_TMP' bash '$REPO_ROOT/skills/rdd-builder/scripts/phase0_approval.sh' bad-demo --from-improvement bad-demo"
    [ "$status" -ne 0 ]
    [[ "$output" == *"delta"* ]]
    [[ "$output" == *"added"* ]]
    [[ "$output" != *"缺少 **语义要求**"* ]]
}

@test "AC-2: malformed semantic carrier is refused and leaves no partial delta" {
    {
        printf -- '---\n优先级: P2\n状态: pending\n---\n\n## Why\nx\n\n## What Changes\nx\n\n'
        printf -- '## 关键场景\n\n- GIVEN x WHEN y THEN z\n\n## Capabilities\nx\n\n## Impact\nx\n\n## Acceptance\n\n- [ ] AC-1 demo\n- [ ] AC-2 demo\n\n'
        printf -- '**delta**: added malformed-cap\n'
        printf -- '**语义要求**: req | body | scenario | WHEN x THEN y\n'
    } > "$TEST_TMP/.rddf/improvements/malformed-demo.md"
    run bash -c "cd '$TEST_TMP' && PROJECT_ROOT='$TEST_TMP' bash '$REPO_ROOT/skills/rdd-builder/scripts/phase0_approval.sh' malformed-demo --from-improvement malformed-demo --auto-approve"
    [ "$status" -ne 0 ]
    [[ "$output" == *"第 1 条"* ]]
    [[ "$output" == *"4 段"* ]]
    [ -z "$(find "$TEST_TMP/openspec/changes/malformed-demo/specs" -name 'spec.md' 2>/dev/null)" ]
}
