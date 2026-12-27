#!/usr/bin/env bats
# tests/integration/test_rdd_builder_phase0_source_resolution.bats
# ADR-0065 Decision 2: improvement 来源四级解析（CLI > handoff > basename > fail-loud）
# 与「一个 improvement 派生多个 change」的立项场景。

load test_helper

setup() {
    PHASE0="$REPO_ROOT/skills/rdd-builder/scripts/phase0_approval.sh"
    WORK_TMP="$(mktemp -d)"
    cd "$WORK_TMP"
    git init -q .
    mkdir -p openspec/changes/change-b .rddf/state/builder .rddf/improvements
    # 源 improvement 属于兄弟 change-a；change-b 是它的派生 change（无同名 improvement）
    cat > .rddf/improvements/change-a.md <<'EOF'
---
name: change-a
priority: P2
---

## Why
shared rationale

## What Changes
- skills/x.sh

## 关键场景

- GIVEN x WHEN y THEN z

## Acceptance
- [ ] AC-1 done
- [ ] AC-2 done

## Capabilities
MUST: resolve source explicitly
EOF
    cat > .rddf/state/.planner-handoff.json <<'EOF'
{"schema":"planner-handoff-v1","version":1,"owner":"rdd-planner","recommended_route":"complex"}
EOF
}

teardown() {
    rm -rf "$WORK_TMP"
}

run_p0() {
    run env PROJECT_ROOT="$WORK_TMP" bash "$PHASE0" "$@"
}

@test "ADR-0065 D2: 无同名 improvement 的派生 change 可用 --from-improvement 立项" {
    run_p0 change-b --from-improvement change-a --auto-approve
    [ "$status" -eq 0 ]
    [[ "$output" == *"Improvement source: cli (change-a)"* ]]
    [[ "$output" == *"AC count: 2"* ]]
    [ -f openspec/changes/change-b/proposal.md ]
    grep -q "AC-1 done" openspec/changes/change-b/proposal.md
}

@test "ADR-0065 D2: --from-improvement=X 等号形式等价" {
    run_p0 change-b --from-improvement=change-a --auto-approve
    [ "$status" -eq 0 ]
    [[ "$output" == *"Improvement source: cli (change-a)"* ]]
}

@test "ADR-0065 D2: handoff 的 improvement_name 在无 CLI 参数时生效（P0 重入）" {
    cat > .rddf/state/builder/change-b.json <<'EOF'
{"schema":"builder-handoff-v1","version":1,"owner":"rdd-builder","change_name":"change-b","improvement_name":"change-a"}
EOF
    run_p0 change-b --auto-approve
    [ "$status" -eq 0 ]
    [[ "$output" == *"Improvement source: handoff (change-a)"* ]]
    [[ "$output" == *"AC count: 2"* ]]
}

@test "ADR-0065 D2: CLI 与 handoff 冲突时 fail-loud，不静默择一" {
    cat > .rddf/state/builder/change-b.json <<'EOF'
{"schema":"builder-handoff-v1","version":1,"owner":"rdd-builder","change_name":"change-b","improvement_name":"other-src"}
EOF
    run_p0 change-b --from-improvement change-a --auto-approve
    [ "$status" -ne 0 ]
    [[ "$output" == *"来源冲突"* ]]
    [[ "$output" == *"change-a"* ]]
    [[ "$output" == *"other-src"* ]]
}

@test "ADR-0065 D2: basename 回落保持现行约定（同名 improvement）" {
    cp .rddf/improvements/change-a.md .rddf/improvements/change-b.md
    run_p0 change-b --auto-approve
    [ "$status" -eq 0 ]
    [[ "$output" == *"Improvement source: basename (change-b)"* ]]
}

@test "ADR-0065 D2: --from-improvement 指向不存在的 improvement ⇒ fail-loud 不静默回落" {
    run_p0 change-b --from-improvement no-such-src --auto-approve
    [ "$status" -ne 0 ]
    [[ "$output" == *"指向的 improvement 不存在"* ]]
}

@test "ADR-0065 D2: 路径穿越被拒（绝对路径 / .. / 分隔符）" {
    run_p0 change-b --from-improvement ../../etc/passwd --auto-approve
    [ "$status" -ne 0 ]
    [[ "$output" == *"名称非法"* ]]
    run_p0 change-b --from-improvement "/etc/passwd" --auto-approve
    [ "$status" -ne 0 ]
}

@test "ADR-0065 D2: P0 成功后 improvement_name 写进 builder handoff（重入凭据）" {
    run_p0 change-b --from-improvement change-a --auto-approve
    [ "$status" -eq 0 ]
    run grep -o '"improvement_name": "change-a"' .rddf/state/builder/change-b.json
    [ "$status" -eq 0 ]
}

@test "ADR-0065 D2: 同名（--from-improvement == change 名）与无参幂等等价" {
    cp .rddf/improvements/change-a.md .rddf/improvements/change-b.md
    run_p0 change-b --from-improvement change-b --auto-approve
    [ "$status" -eq 0 ]
    [[ "$output" == *"Improvement source: cli (change-b)"* ]]
}

# ── ADR-0065 Decision 5: 机读归属字段 ──────────────────────────────────────
@test "ADR-0065 D5: 派生 proposal 头部发射 ac_sharing / source_improvement / siblings" {
    # 兄弟 change-a 需已在 builder handoff 里登记过同一 improvement 才会进 siblings
    cat > .rddf/state/builder/change-a.json <<'EOF'
{"schema":"builder-handoff-v1","version":1,"change_name":"change-a","improvement_name":"change-a"}
EOF
    run_p0 change-b --from-improvement change-a --auto-approve
    [ "$status" -eq 0 ]
    grep -q '^\*\*ac_sharing\*\*: full$' openspec/changes/change-b/proposal.md
    grep -q '^\*\*source_improvement\*\*: change-a$' openspec/changes/change-b/proposal.md
    grep -qE '^\*\*siblings\*\*: \[\{change: change-a' openspec/changes/change-b/proposal.md
}

@test "ADR-0065 D5: 已归档兄弟带 archived_at 与 commit（结构 {change, archived_at, commit}）" {
    # 2026-12-05 裁决：兄弟条目的 `commit` = 该 change 的**实现提交**
    # （= implementation_commit_sha，ADR-0064 的 openspec 分支 tip）⇒ 取值来源
    # 由 `archive_commit_sha` 改为 `implementation_commit_sha`（两者在两种仓配置下
    # 含义不同；归属字段必须统一语义）。断言的**结构与强度不变**。
    cat > .rddf/state/builder/change-a.json <<'EOF'
{"schema":"builder-handoff-v1","version":1,"change_name":"change-a","improvement_name":"change-a"}
EOF
    cat > .rddf/state/iteration.json <<'EOF'
{"version":6,"updated_at":"2026-12-03T00:00:00+00:00","current_phase":"v2.1","changes":[
 {"name":"change-a","status":"archived","archived_at":"2026-12-02T13:00:00+00:00","implementation_commit_sha":"60752bd6","tasks_done":10,"tasks_total":10},
 {"name":"change-b","status":"in_worktree","tasks_done":0,"tasks_total":1}]}
EOF
    run_p0 change-b --from-improvement change-a --auto-approve
    [ "$status" -eq 0 ]
    grep -q 'archived_at: 2026-12-02, commit: 60752bd6}' openspec/changes/change-b/proposal.md
}

@test "ADR-0065 D5: 兄弟条目的 commit 取实现提交，不取 archive_commit_sha" {
    # 防「两处取值混用」：iteration 条目里两个字段都存在时，归属字段必须取
    # implementation_commit_sha（archive_commit_sha 在 tracked=true 下指归档提交）。
    cat > .rddf/state/builder/change-a.json <<'EOF'
{"schema":"builder-handoff-v1","version":1,"change_name":"change-a","improvement_name":"change-a"}
EOF
    cat > .rddf/state/iteration.json <<'EOF'
{"version":6,"updated_at":"2026-12-03T00:00:00+00:00","current_phase":"v2.1","changes":[
 {"name":"change-a","status":"archived","archived_at":"2026-12-02T13:00:00+00:00","implementation_commit_sha":"aaaaaaa1","archive_commit_sha":"bbbbbbb2","tasks_done":10,"tasks_total":10},
 {"name":"change-b","status":"in_worktree","tasks_done":0,"tasks_total":1}]}
EOF
    run_p0 change-b --from-improvement change-a --auto-approve
    [ "$status" -eq 0 ]
    grep -q 'commit: aaaaaaa1}' openspec/changes/change-b/proposal.md
    # ⚠ 用 run + 显式判「未命中」：写成 `grep … && { false; }` 会在「没找到」时
    # 短路成 rc=1 ⇒ 整条测试被判红（bats 以最后一条命令的退出码为准）。
    run grep -q 'bbbbbbb2' openspec/changes/change-b/proposal.md
    [ "$status" -ne 0 ]
}

@test "ADR-0065 D5: 同名主 change（旧 handoff 无 improvement_name）也进 siblings" {
    # 旧 change 的 handoff 早于本特性 ⇒ 没有 improvement_name 字段；但 change 名
    # == improvement 名（1:1 主 change）⇒ 派生 change 仍须认到它，否则 siblings 为空
    # ⇒ AC 共享的归属信息丢失（verifier 无法区分谁交付了哪条 AC）。
    cat > .rddf/state/builder/change-a.json <<'EOF'
{"schema":"builder-handoff-v1","version":1,"change_name":"change-a"}
EOF
    run_p0 change-b --from-improvement change-a --auto-approve
    [ "$status" -eq 0 ]
    grep -qE '^\*\*siblings\*\*: \[\{change: change-a' openspec/changes/change-b/proposal.md
}

@test "ADR-0065 D5: 派生 proposal 的 Acceptance 段与源 improvement 段一致" {
    run_p0 change-b --from-improvement change-a --auto-approve
    [ "$status" -eq 0 ]
    run grep -c '^- \[[ x]\]' openspec/changes/change-b/proposal.md
    [ "$output" = "2" ]
    grep -q 'AC-1 done' openspec/changes/change-b/proposal.md
    grep -q 'AC-2 done' openspec/changes/change-b/proposal.md
}

@test "ADR-0065 AC-2: 派生 proposal 的 Acceptance 段与源 improvement 逐字节相同" {
    run_p0 change-b --from-improvement change-a --auto-approve
    [ "$status" -eq 0 ]
    # 逐字节比对两个 '## Acceptance' 段的正文（含尾部空行）⇒ 防止「条数一致但内容被改写」
    run python3 -c '
import re, sys
def sec(path):
    t = open(path, encoding="utf-8").read()
    m = re.search(r"^## Acceptance\s*$(.*?)(?=^## |\Z)", t, re.M | re.S)
    return m.group(1) if m else ""
a = sec(".rddf/improvements/change-a.md")
b = sec("openspec/changes/change-b/proposal.md")
sys.exit(0 if a and a == b else 1)
'
    [ "$status" -eq 0 ]
}

@test "ADR-0065 D5: 字段注入幂等（重跑不重复出现 ac_sharing）" {
    run_p0 change-b --from-improvement change-a --auto-approve
    [ "$status" -eq 0 ]
    run_p0 change-b --auto-approve        # 第二次走 handoff 持久化来源
    [ "$status" -eq 0 ]
    [ "$(grep -c '^\*\*ac_sharing\*\*' openspec/changes/change-b/proposal.md)" = "1" ]
}
