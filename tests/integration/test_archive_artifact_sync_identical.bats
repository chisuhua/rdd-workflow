#!/usr/bin/env bats
# tests/integration/test_archive_artifact_sync_identical.bats
#
# fix-archive-artifact-sync-false-conflict：
# 主仓与 worktree 两侧内容**逐字节相同**时，sync_worktree_artifacts SHALL 判为
# 「无真实分歧」并 no-op 放行（不再因「两侧都偏离 artifact_baseline」而判冲突中止归档）。
#
# 根因：原判定只看「每一侧各自是否偏离 baseline」，从不比较两侧彼此是否相同
# ⇒ 主仓照归档提示 merge 过之后（内容与 worktree 相同）⇒「两侧都偏离 baseline」恒成立 ⇒ exit 1。
#
# 复现序列（AC-1）：P2 后在 worktree 改 artifacts → 主仓 merge（内容变相同）→ 重跑归档。

load ../test_helper

setup() {
    TEST_TMP=$(mktemp -d)
    mkdir -p "$TEST_TMP/openspec/changes/demo" \
             "$TEST_TMP/.rddf/plans" \
             "$TEST_TMP/wt/openspec/changes/demo" \
             "$TEST_TMP/wt/.rddf/plans"
    printf '# proposal\n' > "$TEST_TMP/openspec/changes/demo/proposal.md"
    printf '## Tasks\n\n- [ ] task one\n' > "$TEST_TMP/openspec/changes/demo/tasks.md"
    printf '# plan\n' > "$TEST_TMP/.rddf/plans/demo.md"
    cp -R "$TEST_TMP/openspec/changes/demo/." "$TEST_TMP/wt/openspec/changes/demo/"
    cp "$TEST_TMP/.rddf/plans/demo.md" "$TEST_TMP/wt/.rddf/plans/demo.md"
}

teardown() {
    cd /
    rm -rf "$TEST_TMP"
}

_record_baseline() {
    bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && record_artifact_baseline '$TEST_TMP' demo '$TEST_TMP/wt'" >/dev/null
}

_sync() {
    bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && sync_worktree_artifacts '$TEST_TMP' '$TEST_TMP/wt' demo"
}

# AC-1 复现门：worktree 改过 artifacts 后，主仓 merge 到**同一内容** ⇒ 不再判冲突。
@test "AC-1: both sides identical after a merge => no conflict, sync succeeds (no-op)" {
    _record_baseline
    # worktree 侧改动（P2 的 tick）
    printf '## Tasks\n\n- [x] task one\n' > "$TEST_TMP/wt/openspec/changes/demo/tasks.md"
    printf '# plan ticked\n' > "$TEST_TMP/wt/.rddf/plans/demo.md"
    # 主仓 merge 之后：内容与 worktree **逐字节相同**（两侧都偏离 baseline）
    cp "$TEST_TMP/wt/openspec/changes/demo/tasks.md" "$TEST_TMP/openspec/changes/demo/tasks.md"
    cp "$TEST_TMP/wt/.rddf/plans/demo.md" "$TEST_TMP/.rddf/plans/demo.md"

    run _sync
    [ "$status" -eq 0 ]
    [[ "$output" != *"冲突"* ]]
}

# AC-1 的第二形态：两侧都偏离 baseline 且**内容不同** ⇒ 仍须 exit 1（真分歧不被误放行）。
@test "AC-2: both sides changed but DIFFERENT => still refused, naming the file" {
    _record_baseline
    printf 'worktree side\n' >> "$TEST_TMP/wt/openspec/changes/demo/proposal.md"
    printf 'main side\n' >> "$TEST_TMP/openspec/changes/demo/proposal.md"
    run _sync
    [ "$status" -ne 0 ]
    [[ "$output" == *"proposal.md"* ]]
    [[ "$output" == *"冲突"* ]]
}

# AC-3：无 baseline 时仍走「worktree 权威覆盖 + 可见警告」路径（既有 fail-open 不变）。
@test "AC-3: no baseline => worktree wins with a visible warning (unchanged)" {
    printf 'worktree-new\n' >> "$TEST_TMP/wt/openspec/changes/demo/proposal.md"
    run _sync
    [ "$status" -eq 0 ]
    [[ "$output" == *"基线"* ]]
    grep -q 'worktree-new' "$TEST_TMP/openspec/changes/demo/proposal.md"
}

# AC-4 单侧语义：m 存在而 w 缺失（主仓被手改）⇒ 判冲突（**不**被「两侧不同就放行」误伤）。
@test "AC-4: main has a file the worktree lacks => still refused (single-sided divergence)" {
    _record_baseline
    printf 'only-in-main\n' > "$TEST_TMP/openspec/changes/demo/main-only.md"
    run _sync
    [ "$status" -ne 0 ]
    [[ "$output" == *"main-only.md"* ]]
}

# AC-5：worktree 侧 change 目录整体缺失 ⇒ 仍 fail-closed（不批量删除主仓 artifacts）。
@test "AC-5: worktree change dir missing => still fail-closed (no bulk delete)" {
    _record_baseline
    rm -rf "$TEST_TMP/wt/openspec/changes/demo"
    run _sync
    [ "$status" -ne 0 ]
    [ -f "$TEST_TMP/openspec/changes/demo/proposal.md" ]
    [ -f "$TEST_TMP/openspec/changes/demo/tasks.md" ]
}

# AC-4 第二形态：两侧**同缺**该文件（baseline 有、两侧都被删）⇒ 无分歧、不报警、不删任何文件。
@test "AC-4b: both sides missing the same baseline file => no divergence, no alarm" {
    _record_baseline
    rm "$TEST_TMP/openspec/changes/demo/tasks.md"
    rm "$TEST_TMP/wt/openspec/changes/demo/tasks.md"
    run _sync
    [ "$status" -eq 0 ]
    [[ "$output" != *"冲突"* ]]
    [ -f "$TEST_TMP/openspec/changes/demo/proposal.md" ]
}

# 真分歧的另一种形态：worktree 删了它、**主仓也改过它** ⇒ 仍须 exit 1。
# ⚠ 只在「主仓也被手改」时才是冲突：主仓**未改**时，worktree 的删除是权威的
# ⇒ 走既有「删除语义」（主仓副本被删除，既有 bats 已钉住，见
# test_archive_worktree_artifact_sync.bats 的 "file deleted in the worktree"）。
@test "AC-2b: worktree deleted it AND main was hand-edited => still refused" {
    _record_baseline
    rm "$TEST_TMP/wt/openspec/changes/demo/tasks.md"
    printf 'hand-edited in main\n' >> "$TEST_TMP/openspec/changes/demo/tasks.md"
    run _sync
    [ "$status" -ne 0 ]
    [[ "$output" == *"tasks.md"* ]]
}
