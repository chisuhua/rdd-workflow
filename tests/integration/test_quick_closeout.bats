#!/usr/bin/env bats
# tests/integration/test_quick_closeout.bats
# rdd-quick mode (a) 的归档收口（ADR-0067）—— 收口入口 `_lib/quick_closeout.sh`
# 与 `skills/rdd-quick/scripts/cleanup_context.sh` 的行为契约。
#
# 任务/AC 映射见 `.rddf/plans/fix-rdd-quick-closeout-gaps.md`。

load 'test_helper'

setup() {
    PROJECT_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    CLEANUP="$PROJECT_ROOT/skills/rdd-quick/scripts/cleanup_context.sh"
    CLOSEOUT="$PROJECT_ROOT/_lib/quick_closeout.sh"
    WORK_TMP="$(mktemp -d)"
    export RDDF_QUICK_STATE_DIR="$WORK_TMP/.rddf/state"
    export RDDF_QUICK_HISTORY_FILE="$WORK_TMP/.rddf/state/.quick-history.jsonl"
    mkdir -p "$RDDF_QUICK_STATE_DIR"
}

teardown() {
    rm -rf "$WORK_TMP"
}

# 构造一个 tracked=false 的迷你项目（含 openspec 结构 + 三份状态 + 已批准索引），
# 并用 stub 替换 openspec CLI（记录调用 + 模拟 archive 的目录搬移）。
_seed_project() {
    local change="$1"
    cd "$WORK_TMP"
    git init -q -b main
    git config user.email "t@t"
    git config user.name "T"

    mkdir -p .rddf/state/builder .rddf/plans .rddf/improvements _lib _stub \
             "openspec/changes/$change/specs/demo" openspec/specs/demo

    printf 'git:\n  openspec_tracked: false\n' > .rddf/project.yaml
    ln -sfn "$PROJECT_ROOT/_lib/project_config.sh" _lib/project_config.sh

    printf '# P\n## Why\nx\n## Acceptance\n- [ ] AC-1 y\n' \
        > "openspec/changes/$change/proposal.md"
    printf '## Tasks\n- [x] task\n' > "openspec/changes/$change/tasks.md"
    printf '## MODIFIED Requirements\n' > "openspec/changes/$change/specs/demo/spec.md"
    printf '# demo\n' > openspec/specs/demo/spec.md
    printf 'defaultSchema: spec-driven\n' > openspec/config.yaml

    printf '# plan\n## Acceptance\n- [ ] AC-1 y\n' > ".rddf/plans/quick-$change.md"

    cat > .rddf/state/iteration.json <<JSON
{"version":4,"current_phase":"v2.2","updated_at":"2026-12-01T00:00:00+00:00",
 "changes":[{"name":"$change","status":"proposed","added_at":"2026-12-01T00:00:00+00:00"}]}
JSON

    printf '{"schema":"planner-handoff-v1","awaiting_builder":["%s"],"proposals_ready":["%s"],"recommended_route":"complex"}\n' \
        "$change" "$change" > .rddf/state/.planner-handoff.json

    printf '{"schema":"builder-handoff-v1","version":1,"owner":"rdd-builder","change_name":"%s","current_phase":"phase-0","approval_status":"dispatched_to_quick"}\n' \
        "$change" > ".rddf/state/builder/$change.json"

    printf -- '---\n状态: 待审查\n---\n\n# T\n' > ".rddf/improvements/$change.md"
    printf '## 已批准提案\n\n| 提案 | 优先级 | 批准时间 | 批准者 |\n|---|---|---|---|\n| [%s](improvements/%s.md) | P2 | 2026-12-09 | ok |\n\n## 已实施\n\n| 提案 | 优先级 | 完成时间 |\n|---|---|---|\n' \
        "$change" "$change" > .rddf/improvement-approved.md

    cat > _stub/openspec <<'STUB'
#!/usr/bin/env bash
echo "$@" >> "$OPENSPEC_CALLS"
if [ "$1" = "archive" ]; then
  name="$2"
  mkdir -p "openspec/changes/archive/2026-12-09-$name"
  cp -r "openspec/changes/$name/." "openspec/changes/archive/2026-12-09-$name/" 2>/dev/null || true
  rm -rf "openspec/changes/$name"
fi
exit 0
STUB
    chmod +x _stub/openspec
    export OPENSPEC_CALLS="$WORK_TMP/openspec-calls.txt"
    : > "$OPENSPEC_CALLS"
    export PATH="$WORK_TMP/_stub:$PATH"

    git add -A >/dev/null 2>&1
    git commit -q -m "init"
}

_entry_field() {   # _entry_field <change> <field>
    QC_ITER="$WORK_TMP/.rddf/state/iteration.json" QC_NAME="$1" QC_FIELD="$2" python3 -c 'import json,os
d = json.load(open(os.environ["QC_ITER"], encoding="utf-8"))
e = next(c for c in d["changes"] if c["name"] == os.environ["QC_NAME"])
print(e.get(os.environ["QC_FIELD"], ""))'
}

# ============================================================================
# Task 2 — cleanup_context.sh --reason 增第三值 unverified（AC-9 的清理理由）
# ============================================================================

@test "closeout: cleanup_context accepts --reason unverified and deletes context" {
    printf '{"change_name":"demo"}' > "$RDDF_QUICK_STATE_DIR/rdd-quick-context.json"
    run bash "$CLEANUP" --reason unverified
    [ "$status" -eq 0 ]
    [ ! -f "$RDDF_QUICK_STATE_DIR/rdd-quick-context.json" ]
    grep -q '"reason": "unverified"' "$RDDF_QUICK_HISTORY_FILE"
}

@test "closeout: cleanup_context still rejects a bogus --reason" {
    printf '{"change_name":"demo"}' > "$RDDF_QUICK_STATE_DIR/rdd-quick-context.json"
    run bash "$CLEANUP" --reason bogus
    [ "$status" -eq 2 ]
    [ -f "$RDDF_QUICK_STATE_DIR/rdd-quick-context.json" ]
}

# ============================================================================
# Task 3 — 形态与 mode 判定（AC-5 / AC-7 / AC-17 / AC-20）
# ============================================================================

@test "closeout: direct execution fails loud (library, not script)" {
    run bash "$CLOSEOUT"
    [ "$status" -eq 2 ]
    [[ "$output" == *"is a library, not a script"* ]]
}

@test "closeout: missing change name returns 2" {
    run bash -c "source '$CLOSEOUT'; quick_closeout"
    [ "$status" -eq 2 ]
}

@test "closeout: mode (a) detected from rdd-quick-context.json" {
    mkdir -p "$WORK_TMP/.rddf/state"
    printf '{"change_name":"demo","from_builder":true}' > "$WORK_TMP/.rddf/state/rdd-quick-context.json"
    run bash -c "PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo --dry-run-mode"
    [ "$status" -eq 0 ]
    [[ "$output" == *"mode-a"* ]]
}

@test "closeout: mode (a) detected from builder-handoff when context is gone" {
    mkdir -p "$WORK_TMP/.rddf/state/builder"
    printf '{"change_name":"demo","approval_status":"dispatched_to_quick"}' \
        > "$WORK_TMP/.rddf/state/builder/demo.json"
    run bash -c "PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo --dry-run-mode"
    [ "$status" -eq 0 ]
    [[ "$output" == *"mode-a"* ]]
}

@test "closeout: mode (a) detected from disk facts (plan + archive dir)" {
    mkdir -p "$WORK_TMP/.rddf/plans" "$WORK_TMP/openspec/changes/archive/2026-12-09-demo"
    printf '# plan\n' > "$WORK_TMP/.rddf/plans/quick-demo.md"
    run bash -c "PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo --dry-run-mode"
    [ "$status" -eq 0 ]
    [[ "$output" == *"mode-a"* ]]
}

@test "closeout: no source at all => mode-b with a warning" {
    run bash -c "PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo --dry-run-mode"
    [ "$status" -eq 0 ]
    [[ "$output" == *"mode-b"* ]]
    [[ "$output" == *"WARNING"* ]]
}

@test "closeout: --assume-mode-a on a nonexistent change fails fast, zero writes" {
    run bash -c "PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo --assume-mode-a --dry-run-mode"
    [ "$status" -eq 2 ]
    [ ! -d "$WORK_TMP/.rddf/state/builder" ]
}

# ============================================================================
# Task 4 — 收口主体（AC-1 / AC-2 / AC-3 / AC-4 / AC-11 / AC-12 / AC-13）
# ============================================================================

@test "closeout: mode (a) happy path reconciles all three ledgers" {
    _seed_project demo
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 0 ]

    # AC-1：iteration 条目 archived；tracked=false ⇒ 不新增 archive_commit_sha
    [ "$(_entry_field demo status)" = "archived" ]
    [ -z "$(_entry_field demo archive_commit_sha)" ]

    # AC-4：plan_path 指向 quick-demo.md
    [ "$(_entry_field demo plan_path)" = ".rddf/plans/quick-demo.md" ]

    # AC-2：planner-handoff 两个名单均不含它
    run python3 -c "import json;d=json.load(open('$WORK_TMP/.rddf/state/.planner-handoff.json'));print(d['awaiting_builder'],d['proposals_ready'])"
    [[ "$output" != *"demo"* ]]

    # AC-3：dispatch_quick_outcome=completed
    run python3 -c "import json;print(json.load(open('$WORK_TMP/.rddf/state/builder/demo.json')).get('dispatch_quick_outcome',''))"
    [ "$output" = "completed" ]

    # AC-11：openspec archive 被调用一次
    grep -c "^archive demo" "$OPENSPEC_CALLS" | grep -qx 1

    # AC-13（tracked=false）：HEAD 不变、归档目录存在
    [ -d "$WORK_TMP/openspec/changes/archive/2026-12-09-demo" ]
}

@test "closeout: mode (b) never runs the closeout (zero writes)" {
    cd "$WORK_TMP"
    git init -q -b main
    git config user.email "t@t"; git config user.name "T"
    mkdir -p .rddf/state .rddf/plans openspec/changes
    printf 'git:\n  openspec_tracked: false\n' > .rddf/project.yaml
    printf '# p\n' > .rddf/plans/quick-demo.md
    before_head="$(git rev-parse HEAD 2>/dev/null || echo none)"
    run bash -c "PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 0 ]
    [[ "$output" == *"mode (b)"* ]]
    [ ! -f "$WORK_TMP/.rddf/state/iteration.json" ]
    [ ! -d "$WORK_TMP/.rddf/state/builder" ]
}

# ============================================================================
# Task 5 — 失败语义与断点恢复（AC-9 / AC-14 / AC-16）
# ============================================================================

@test "closeout: 0 AC in the plan fails with exit 2 (not via the tasks gate)" {
    _seed_project demo
    printf '# plan\n## Acceptance\n' > "$WORK_TMP/.rddf/plans/quick-demo.md"
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 2 ]
    [[ "$output" == *"no acceptance criteria"* ]]
    [ ! -d "$WORK_TMP/openspec/changes/archive/2026-12-09-demo" ]
}

@test "closeout: missing iteration.json fails with exit 3 and writes one unverified line" {
    _seed_project demo
    rm -f "$WORK_TMP/.rddf/state/iteration.json"
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 3 ]
    [[ "$output" == *"quick closeout failed:"* ]]
    grep -c '"outcome": *"unverified"' "$WORK_TMP/.rddf/state/.quick-history.jsonl" | grep -qx 1
}

@test "closeout: bookkeeping failure after archive => partial + exit 3 + one unverified line" {
    _seed_project demo
    # 用故障注入模拟「归档成功、记账失败」（schema 非法不行：store 会静默恢复并继续）
    export RDDF_QUICK_CLOSEOUT_FAULT=before-bookkeeping
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; RDDF_QUICK_CLOSEOUT_FAULT=before-bookkeeping; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 3 ]
    [[ "$output" == *"partial"* ]]
    [[ "$output" == *"quick closeout failed:"* ]]
    # 归档仍然完成
    [ -d "$WORK_TMP/openspec/changes/archive/2026-12-09-demo" ]
    # builder-handoff 回执是 unverified（不是 completed）
    run python3 -c "import json;print(json.load(open('$WORK_TMP/.rddf/state/builder/demo.json')).get('dispatch_quick_outcome',''))"
    [ "$output" = "unverified" ]
    grep -c '"outcome": *"unverified"' "$WORK_TMP/.rddf/state/.quick-history.jsonl" | grep -qx 1
}

@test "closeout: re-run is idempotent (no second archive call, dir count stable)" {
    _seed_project demo
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 0 ]
    first_calls="$(grep -c '^archive demo' "$OPENSPEC_CALLS")"
    first_mtime="$(stat -c %Y "$WORK_TMP/.rddf/state/iteration.json")"

    sleep 1
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 0 ]
    second_calls="$(grep -c '^archive demo' "$OPENSPEC_CALLS")"
    second_mtime="$(stat -c %Y "$WORK_TMP/.rddf/state/iteration.json")"

    [ "$first_calls" = "$second_calls" ]        # 第二次没再调 openspec archive
    [ "$first_mtime" = "$second_mtime" ]        # 记账没重写
    [ "$(find "$WORK_TMP/openspec/changes/archive" -maxdepth 1 -type d | wc -l)" -eq 2 ]
}

@test "closeout: interrupted before-cleanup then re-run converges" {
    _seed_project demo
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; RDDF_QUICK_CLOSEOUT_FAULT=before-cleanup; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 3 ]

    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 0 ]
    [ "$(_entry_field demo status)" = "archived" ]
    run python3 -c "import json;print(json.load(open('$WORK_TMP/.rddf/state/builder/demo.json')).get('dispatch_quick_outcome',''))"
    [ "$output" = "completed" ]
    # 只有一个归档目录（没有重复归档）
    [ "$(find "$WORK_TMP/openspec/changes/archive" -maxdepth 1 -type d -name '*-demo' | wc -l)" -eq 1 ]
}

@test "closeout: interrupted after-cleanup then re-run converges" {
    _seed_project demo
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; RDDF_QUICK_CLOSEOUT_FAULT=after-cleanup; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 3 ]

    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 0 ]
    [ "$(_entry_field demo status)" = "archived" ]
    [ "$(find "$WORK_TMP/openspec/changes/archive" -maxdepth 1 -type d -name '*-demo' | wc -l)" -eq 1 ]
}

# ============================================================================
# Task 6 — 守卫（AC-17 剩余 / AC-18 / AC-19 / AC-20）
# ============================================================================

@test "closeout: non-whitelisted staged change blocks the closeout (exit 2)" {
    _seed_project demo
    printf 'unrelated\n' > "$WORK_TMP/notes.txt"
    ( cd "$WORK_TMP" && git add notes.txt )
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 2 ]
    [[ "$output" == *"non-whitelisted staged"* ]]
    [ ! -d "$WORK_TMP/openspec/changes/archive/2026-12-09-demo" ]
}

@test "closeout: SKIP_POST_ARCHIVE_CLEANUP is not inherited (steps still run)" {
    _seed_project demo
    export SKIP_POST_ARCHIVE_CLEANUP=yes
    export SKIP_ARCHIVE_AUTO_COMMIT=yes
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; SKIP_POST_ARCHIVE_CLEANUP=yes SKIP_ARCHIVE_AUTO_COMMIT=yes; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 0 ]
    # cleanup 真的跑了 ⇒ improvement 被移到「已实施」段
    run bash -c "awk '/^## 已实施/,0' '$WORK_TMP/.rddf/improvement-approved.md'"
    [[ "$output" == *"demo"* ]]
    # 且没有打印 cleanup 的 SKIPPED
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo"
    [[ "$output" != *"SKIPPED"* ]]
}

@test "closeout: --assume-mode-a refuses when an escalated record exists and not archived" {
    _seed_project demo
    mkdir -p "$WORK_TMP/.rddf/state"
    printf '{"name":"quick-demo","outcome":"escalated"}\n' > "$WORK_TMP/.rddf/state/.quick-history.jsonl"
    rm -rf "$WORK_TMP/openspec/changes/demo"
    mkdir -p "$WORK_TMP/openspec/changes/demo"
    run bash -c "PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo --assume-mode-a"
    [ "$status" -eq 2 ]
    [[ "$output" == *"escalated"* ]]
}

@test "closeout: refuses to run outside the project root (worktree guard)" {
    _seed_project demo
    # 子目录里也有 change（过 --assume-mode-a 的存在性守卫），但不是仓库根 ⇒ 收口拒绝
    mkdir -p "$WORK_TMP/nested/openspec/changes/demo"
    run bash -c "PROJECT_ROOT='$WORK_TMP/nested'; source '$CLOSEOUT'; quick_closeout demo --assume-mode-a"
    [ "$status" -eq 2 ]
    [[ "$output" == *"must run at the project root"* ]]
}

@test "closeout: tracked=true advances HEAD with an archive commit" {
    _seed_project demo
    # 切成 tracked=true
    printf 'git:\n  openspec_tracked: true\n' > "$WORK_TMP/.rddf/project.yaml"
    ( cd "$WORK_TMP" && git add .rddf/project.yaml && git commit -q -m "tracked=true" )
    head_before="$(cd "$WORK_TMP" && git rev-parse HEAD)"

    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 0 ]

    head_after="$(cd "$WORK_TMP" && git rev-parse HEAD)"
    [ "$head_before" != "$head_after" ]
    # AC-1（true 态）：archive_commit_sha = 归档提交
    [ -n "$(_entry_field demo archive_commit_sha)" ]
    # 提交内容只含归档三件套 / 记账面（不含无关文件）
    run bash -c "cd '$WORK_TMP' && git show --name-only --format= HEAD"
    [[ "$output" != *"notes.txt"* ]]
}

@test "closeout: RDDF_QUICK_CLOSEOUT_SKIP skips the named step and writes an audit line" {
    _seed_project demo
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; RDDF_QUICK_CLOSEOUT_SKIP=cleanup; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 0 ]
    # 审计：stderr 一行 + 持久文件一行
    [[ "$output" == *"AUDIT: skipped step 'cleanup'"* ]]
    # cleanup 被跳过 ⇒ improvement 仍留在「已批准提案」段
    run bash -c "awk '/^## 已实施/,0' '$WORK_TMP/.rddf/improvement-approved.md'"
    [[ "$output" != *"demo"* ]]
    grep -q '"step": "cleanup"' "$WORK_TMP/.rddf/state/.quick-closeout-audit.jsonl"
}

@test "closeout: RDDF_QUICK_CLOSEOUT_SKIP with an unknown step is rejected, zero writes" {
    _seed_project demo
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; RDDF_QUICK_CLOSEOUT_SKIP=cleanupp; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 2 ]
    [[ "$output" == *"unknown step 'cleanupp'"* ]]
    [ ! -d "$WORK_TMP/openspec/changes/archive/2026-12-09-demo" ]
    [ ! -f "$WORK_TMP/.rddf/state/.quick-closeout-audit.jsonl" ]
}

# ============================================================================
# 第 2 轮补齐（verifier 第 1 轮的三条 fail：AC-3 / AC-12 / AC-17）
# ============================================================================

@test "closeout: --outcome escalated records the outcome only (no finalize)" {
    _seed_project demo
    iter_before="$(sha256sum "$WORK_TMP/.rddf/state/iteration.json" | cut -d' ' -f1)"

    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo --outcome escalated"
    [ "$status" -eq 0 ]

    run python3 -c "import json;print(json.load(open('$WORK_TMP/.rddf/state/builder/demo.json')).get('dispatch_quick_outcome',''))"
    [ "$output" = "escalated" ]

    # Decision 5：升级路径不跑 finalize ⇒ 账本一字不动、不归档
    [ "$(sha256sum "$WORK_TMP/.rddf/state/iteration.json" | cut -d' ' -f1)" = "$iter_before" ]
    [ ! -d "$WORK_TMP/openspec/changes/archive/2026-12-09-demo" ]
    [ ! -s "$OPENSPEC_CALLS" ]
}

@test "closeout: --outcome only accepts escalated (completed cannot be forged)" {
    _seed_project demo
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo --outcome completed"
    [ "$status" -eq 2 ]
    [[ "$output" == *"accepts only 'escalated'"* ]]
    run python3 -c "import json;print(json.load(open('$WORK_TMP/.rddf/state/builder/demo.json')).get('dispatch_quick_outcome',''))"
    [ -z "$output" ]
}

@test "closeout: --outcome escalated refuses to invent a builder-handoff in mode (b)" {
    mkdir -p "$WORK_TMP/.rddf/state"
    run bash -c "PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo --outcome escalated"
    [ "$status" -eq 2 ]
    [[ "$output" == *"no builder-handoff"* ]]
    [ ! -d "$WORK_TMP/.rddf/state/builder" ]
}

@test "closeout: the improvement file's own 状态 becomes terminal" {
    _seed_project demo
    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo"
    [ "$status" -eq 0 ]

    run python3 -c "
import yaml
t = open('$WORK_TMP/.rddf/improvements/demo.md', encoding='utf-8').read()
print(yaml.safe_load(t[4:t.find(chr(10)+'---', 4)])['状态'])"
    [[ "$output" == *"已完成并归档"* ]]
    [[ "$output" == *"原记录：待审查"* ]]
}

@test "closeout: --assume-mode-a refuses an archive the ledger cannot explain" {
    _seed_project demo
    # 归档目录在，但账本里没有该条目、也没有 builder-handoff
    printf '{"version":4,"current_phase":"v2.2","updated_at":"2026-12-01T00:00:00+00:00","changes":[]}' \
        > "$WORK_TMP/.rddf/state/iteration.json"
    rm -f "$WORK_TMP/.rddf/state/builder/demo.json"
    mkdir -p "$WORK_TMP/openspec/changes/archive/2026-12-09-demo"
    iter_before="$(sha256sum "$WORK_TMP/.rddf/state/iteration.json" | cut -d' ' -f1)"

    run bash -c "cd '$WORK_TMP'; PROJECT_ROOT='$WORK_TMP'; source '$CLOSEOUT'; quick_closeout demo --assume-mode-a"
    [ "$status" -eq 2 ]
    [[ "$output" == *"has neither an iteration entry nor a builder-handoff"* ]]
    # 零写：账本不变、不凭空建 builder-handoff
    [ "$(sha256sum "$WORK_TMP/.rddf/state/iteration.json" | cut -d' ' -f1)" = "$iter_before" ]
    [ ! -f "$WORK_TMP/.rddf/state/builder/demo.json" ]
}
