#!/usr/bin/env bats
# tests/integration/test_skill_description_convention.bats
# Enforce ADR-0051 skill description convention: ≤ 200 tokens / no anti-trigger / references role.boundaries

load test_helper

@test "every SKILL.md description is under 200 tokens" {
    local skill_count=0
    local fail_count=0
    for f in skills/*/SKILL.md skills/INSTALL.md; do
        [ -f "$f" ] || continue
        # INSTALL.md 是安装器、不是子技能：同样受 200 token 预算约束，但**不计入**
        # skill_count（与 `_count_skill_files()` 的语义一致）。旧版把它算进去再与硬编码
        # 的 27 比较 ⇒ 26 SKILL + 1 INSTALL = 27 恰好通过；新增第 27 个 skill 时
        # 变成 28 ⇒ 暴露潜伏 off-by-one。
        case "$f" in
            skills/INSTALL.md) ;;
            *) skill_count=$((skill_count + 1)) ;;
        esac
        local desc_tokens
        # awk: capture description block content only (YAML block scalar ends when indentation drops to 0)
        desc_tokens=$(awk '/^description: \|/{capture=1;next} capture && /^[^ ]/{exit} capture' "$f" | wc -w)
        if [ "$desc_tokens" -gt 200 ]; then
            echo "FAIL: $f has $desc_tokens tokens (>200)"
            fail_count=$((fail_count + 1))
        fi
    done
    # 反空跑守卫：glob 若坏掉（0 次迭代）必须报红，而不是空断言通过。
    local expected_count
    expected_count=$(ls -1 skills/*/SKILL.md 2>/dev/null | wc -l | tr -d ' ')
    [ "$expected_count" -gt 0 ]
    [ "$fail_count" -eq 0 ]
    [ "$skill_count" -eq "$expected_count" ]
}

@test "no SKILL.md description contains anti-trigger phrasing" {
    local hits
    hits=$(grep -rnE '\*\*DO NOT use\*\*|\*\*Prefer .* instead\*\*|\*\*Legacy entry\*\*' skills/*/SKILL.md skills/INSTALL.md 2>/dev/null | wc -l)
    [ "$hits" -eq 0 ]
}

@test "every SKILL.md description references role.boundaries" {
    local missing=0
    for f in skills/*/SKILL.md skills/INSTALL.md; do
        [ -f "$f" ] || continue
        if ! grep -qE 'role\.boundaries\.owns|see role\.boundaries|Boundary ownership' "$f"; then
            echo "MISSING: $f does not reference role.boundaries"
            missing=$((missing + 1))
        fi
    done
    [ "$missing" -eq 0 ]
}
