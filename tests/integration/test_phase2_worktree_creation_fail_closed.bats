#!/usr/bin/env bats
# tests/integration/test_phase2_worktree_creation_fail_closed.bats
#
# P2 主 worktree 分支：建树失败必须 **fail-closed**，不得回落主仓。
#
# 背景（fix-phase2-worktree-fallback-runs-in-main-repo）：
#   `phase2_execute.sh` 的主 worktree 分支在 `git worktree add` 失败时把
#   `WT_PATH` 回落成 `$PROJECT_ROOT` 并**继续执行** ⇒ 实现实际发生在主仓，
#   而 handoff 仍写 execution_mode=worktree ⇒ 实现位置与记录不一致。
#   降级分支（lightweight → worktree）对同一情形早已 fail-closed，并写明
#   「a worktree that cannot be created must not silently degrade into
#   'run in the main repo'」⇒ 同一条约束，主路径与降级路径必须一致。

load ../test_helper

setup() {
  TEST_REPO=$(mktemp -d)
  cd "$TEST_REPO"
  git init -q -b master
  git config user.email "test@test"
  git config user.name "test"
  echo x > a && git add a && git commit -q -m init
  mkdir -p .rddf/plans .rddf/state/builder openspec/changes/add-x
  echo "# plan" > .rddf/plans/add-x.md
  echo "# tasks" > openspec/changes/add-x/tasks.md
  git add -A && git commit -q -m artifacts
  BASE_SHA="$(git rev-parse HEAD)"
  write_handoff "$BASE_SHA"
}

teardown() {
  cd /
  rm -rf "$TEST_REPO"
}

write_handoff() {
  local base="${1:-}"
  cat > .rddf/state/builder/add-x.json <<JSON
{
  "schema": "builder-handoff-v1",
  "version": 1,
  "owner": "rdd-builder",
  "change_name": "add-x",
  "current_phase": "phase-1",
  "execution_mode_decision": {"mode": "worktree", "branch_base_sha": "$base"}
}
JSON
}

_run_phase2() {
  PROJECT_ROOT="$TEST_REPO" bash "$REPO_ROOT/skills/rdd-builder/scripts/phase2_execute.sh" add-x
}

@test "phase2 worktree: a taken branch name aborts P2 instead of running in the main repo" {
  # 残留分支占用了名字 ⇒ `git worktree add <path> -b openspec/add-x` 必然失败。
  git branch openspec/add-x master

  run _run_phase2
  [ "$status" -eq 3 ]
  # 指名原因 + 给出解除办法
  [[ "$output" == *"无法在"* ]]
  [[ "$output" == *"openspec/add-x"* ]]
  [[ "$output" == *"请先删除或改名残留分支"* ]]
  # 明确说明「不回落主仓」（实现位置与记录必须一致）
  [[ "$output" == *"不回落主仓"* ]]
}

@test "phase2 worktree: the aborted run leaves no worktree and no execution in the main repo" {
  git branch openspec/add-x master

  run _run_phase2
  [ "$status" -eq 3 ]
  # 没有建出 worktree
  [ ! -d "$TEST_REPO/.rddf/wt/add-x" ]
  # 没有把 artifacts 搬进主仓（carry 是主仓 → worktree 单向；这里等于什么都没做）
  [ -f "$TEST_REPO/openspec/changes/add-x/tasks.md" ]
  # handoff 仍描述「请求的」worktree 模式 —— 没有伪装成「已在主仓执行」
  run python3 -c "
import json
d = json.load(open('$TEST_REPO/.rddf/state/builder/add-x.json'))
mode = (d.get('execution_mode_decision') or {}).get('mode')
assert mode == 'worktree', mode
"
  [ "$status" -eq 0 ]
}

@test "phase2 worktree: the normal path still creates the worktree" {
  # 反向对照：分支名可用时，P2 必须照旧建出 worktree（不被新 fail-closed 误伤）。
  run _run_phase2
  [ "$status" -eq 0 ]
  [ -d "$TEST_REPO/.rddf/wt/add-x" ]
  [ "$(git -C "$TEST_REPO/.rddf/wt/add-x" rev-parse --abbrev-ref HEAD)" = "openspec/add-x" ]
}
