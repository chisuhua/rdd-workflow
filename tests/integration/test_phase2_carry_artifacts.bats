#!/usr/bin/env bats
# tests/integration/test_phase2_carry_artifacts.bats
#
# P2 `_carry_artifacts` 的可重入契约（fix-carry-artifacts-overwrites-worktree-edits）：
#   carry 只「补齐缺失」、永不覆盖「已存在且内容不同」的目标（worktree 是权威副本）。
#   P2 重跑不得静默把 worktree 内的编辑顶回主仓陈旧副本 —— 其中 `.rddf/plans/<name>.md`
#   的 checkbox 必然被毁（完成度回退）是最有业务价值的一条。
#
# 断言只针对 carry 自身输出（"P2 carry"），不把既有的 build hint `⚠️` / `ℹ️ 基线已存在` 算进来。

load ../test_helper

setup() {
  TEST_REPO=$(mktemp -d)
  cd "$TEST_REPO"
  git init -q -b master
  git config user.email "test@test"
  git config user.name "test"
  echo x > a
  git add a
  git commit -q -m init
  mkdir -p .rddf/plans .rddf/state/builder openspec/changes/add-x/specs/cap
  printf '## Plan\n\n- [ ] step one\n' > .rddf/plans/add-x.md
  printf '## Tasks\n\n- [ ] task one\n' > openspec/changes/add-x/tasks.md
  printf '## ADDED Requirements\n\n### Requirement: r\n' > openspec/changes/add-x/specs/cap/spec.md
  git add -A
  git commit -q -m artifacts
  BASE_SHA="$(git rev-parse HEAD)"
  cat > .rddf/state/builder/add-x.json <<JSON
{
  "schema": "builder-handoff-v1",
  "version": 1,
  "owner": "rdd-builder",
  "change_name": "add-x",
  "current_phase": "phase-1",
  "execution_mode_decision": {"mode": "worktree", "branch_base_sha": "$BASE_SHA"}
}
JSON
  WT="$TEST_REPO/.rddf/wt/add-x"
}

teardown() {
  cd /
  rm -rf "$TEST_REPO"
}

_run_phase2() {
  PROJECT_ROOT="$TEST_REPO" bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_execute.sh" add-x
}

# ---------------------------------------------------------------------------
# AC1 — 目录形态（delta）worktree 编辑在重跑后仍保留
# ---------------------------------------------------------------------------
@test "carry: worktree delta edit survives a P2 re-run and is named on stderr" {
  run _run_phase2
  [ "$status" -eq 0 ]
  [ -f "$WT/openspec/changes/add-x/specs/cap/spec.md" ]

  printf '## ADDED Requirements\n\n### Requirement: r EDITED\n' \
    > "$WT/openspec/changes/add-x/specs/cap/spec.md"

  run _run_phase2
  [ "$status" -eq 0 ]
  # 内容仍在（未被主仓副本覆盖）
  grep -q "r EDITED" "$WT/openspec/changes/add-x/specs/cap/spec.md"
  # 被点名到 stderr（相对路径）
  [[ "$output" == *"P2 carry"* ]]
  [[ "$output" == *"openspec/changes/add-x/specs/cap/spec.md"* ]]
}

# ---------------------------------------------------------------------------
# AC2 — 单文件形态（plan checkbox）在重跑后仍为 [x]
# ---------------------------------------------------------------------------
@test "carry: plan checkbox ticked in worktree is NOT reverted by a P2 re-run" {
  run _run_phase2
  [ "$status" -eq 0 ]

  sed -i 's/- \[ \] step one/- [x] step one/' "$WT/.rddf/plans/add-x.md"
  grep -q '\- \[x\] step one' "$WT/.rddf/plans/add-x.md"

  run _run_phase2
  [ "$status" -eq 0 ]
  # 完成度不回退
  grep -q '\- \[x\] step one' "$WT/.rddf/plans/add-x.md"
  ! grep -q '\- \[ \] step one' "$WT/.rddf/plans/add-x.md"
  [[ "$output" == *".rddf/plans/add-x.md"* ]]
}

# ---------------------------------------------------------------------------
# AC3 — 无改动不打扰：重跑无 carry 告警，且基线 JSON 前后一致
# ---------------------------------------------------------------------------
@test "carry: clean re-run emits no carry warning and leaves the baseline unchanged" {
  run _run_phase2
  [ "$status" -eq 0 ]

  local before after
  before="$(python3 -c "import json;print(json.dumps(json.load(open('$TEST_REPO/.rddf/state/builder/add-x.json')).get('artifact_baseline')))")"

  run _run_phase2
  [ "$status" -eq 0 ]
  # 无 carry 相关告警（build hint / 基线信息属既有，不算）
  [[ "$output" != *"P2 carry"* ]]

  after="$(python3 -c "import json;print(json.dumps(json.load(open('$TEST_REPO/.rddf/state/builder/add-x.json')).get('artifact_baseline')))")"
  [ "$before" = "$after" ]
}

# ---------------------------------------------------------------------------
# AC4 — 主仓被改、worktree 保持基线（M≠B & W==B）⇒ 不覆盖 + 点名
# ---------------------------------------------------------------------------
@test "carry: a main-repo-only change does NOT overwrite the clean worktree copy" {
  run _run_phase2
  [ "$status" -eq 0 ]
  local wt_before
  wt_before="$(cat "$WT/openspec/changes/add-x/specs/cap/spec.md")"

  # 只改主仓副本（未提交）
  printf '## ADDED Requirements\n\n### Requirement: r MAIN-EDIT\n' \
    > "$TEST_REPO/openspec/changes/add-x/specs/cap/spec.md"

  run _run_phase2
  [ "$status" -eq 0 ]
  # worktree 未被主仓覆盖（仍等于基线态）
  [ "$(cat "$WT/openspec/changes/add-x/specs/cap/spec.md")" = "$wt_before" ]
  ! grep -q "MAIN-EDIT" "$WT/openspec/changes/add-x/specs/cap/spec.md"
  [[ "$output" == *"openspec/changes/add-x/specs/cap/spec.md"* ]]
}

# ---------------------------------------------------------------------------
# AC5 — worktree 独有新增文件在重跑后保留（回归保护）
# ---------------------------------------------------------------------------
@test "carry: a worktree-only new file is preserved across a P2 re-run" {
  run _run_phase2
  [ "$status" -eq 0 ]

  printf 'note\n' > "$WT/openspec/changes/add-x/specs/cap/extra.md"

  run _run_phase2
  [ "$status" -eq 0 ]
  [ -f "$WT/openspec/changes/add-x/specs/cap/extra.md" ]
  grep -q "note" "$WT/openspec/changes/add-x/specs/cap/extra.md"
}

# ---------------------------------------------------------------------------
# AC6 — 负向断言：干净重跑不点名未冲突文件
# ---------------------------------------------------------------------------
@test "carry: clean re-run does not name untouched files on stderr" {
  run _run_phase2
  [ "$status" -eq 0 ]

  run _run_phase2
  [ "$status" -eq 0 ]
  [[ "$output" != *"openspec/changes/add-x/tasks.md"* ]]
  [[ "$output" != *".rddf/plans/add-x.md"* ]]
}
