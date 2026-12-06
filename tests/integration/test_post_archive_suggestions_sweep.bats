#!/usr/bin/env bats
# tests/integration/test_post_archive_suggestions_sweep.bats
# `fix-planner-stage-exit-awaiting-and-suggestions-sweep`: the stale-suggestion
# sweep existed but had NO caller ⇒ the suggestions table kept rows for
# proposals that were already approved/implemented (28 such rows measured on
# 2026-12-06). The archive cleanup is the natural caller: it already runs
# sweep_implemented_proposals for the approved index.

load test_helper

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    export REPO_ROOT
    FIXTURE="$(mktemp -d)"
    mkdir -p "$FIXTURE/.rddf"
    cd "$FIXTURE"
    git init -q -b master
    git config user.email "t@t.invalid"
    git config user.name tester
    cat > .rddf/improvement-approved.md <<'MD'
## 已批准提案

| 提案 | 优先级 | 批准时间 | 批准者 |
|------|--------|----------|--------|
| [demo-change](improvements/demo-change.md) | P1 | 2026-12-01 | 已批准 |

## 已实施
MD
    cat > .rddf/improvement-suggestions.md <<'MD'
## 待审查提案

| 提案 | 优先级 | 来源 | 日期 | 状态 |
|------|--------|------|------|------|
| [demo-change](improvements/demo-change.md) | P1 | 已进入 approved 索引 | 2026-12-01 | 待审查 |
| [other-change](improvements/other-change.md) | P2 | 仍在提案池 | 2026-12-01 | 待审查 |
MD
    git add -A
    git commit -q -m fixture
}

teardown() {
    cd /
    rm -rf "$FIXTURE"
}

@test "post_archive_cleanup removes suggestion rows already in the approved index" {
    run bash -c "source '$REPO_ROOT/_lib/post_archive_cleanup.sh'; post_archive_cleanup '$FIXTURE' demo-change"
    [ "$status" -eq 0 ]
    # the ghost row is gone …
    run grep -c "demo-change" "$FIXTURE/.rddf/improvement-suggestions.md"
    [ "$output" = "0" ]
    # … while a genuinely pending suggestion survives
    run grep -c "other-change" "$FIXTURE/.rddf/improvement-suggestions.md"
    [ "$output" = "1" ]
}

@test "post_archive_cleanup is idempotent (second run changes nothing)" {
    bash -c "source '$REPO_ROOT/_lib/post_archive_cleanup.sh'; post_archive_cleanup '$FIXTURE' demo-change" >/dev/null 2>&1
    local before
    before="$(cat "$FIXTURE/.rddf/improvement-suggestions.md")"
    run bash -c "source '$REPO_ROOT/_lib/post_archive_cleanup.sh'; post_archive_cleanup '$FIXTURE' demo-change"
    [ "$status" -eq 0 ]
    [ "$(cat "$FIXTURE/.rddf/improvement-suggestions.md")" = "$before" ]
}
