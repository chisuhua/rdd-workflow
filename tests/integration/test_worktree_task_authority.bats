#!/usr/bin/env bats
# tests/integration/test_worktree_task_authority.bats
#
# fix-worktree-task-authority-readside：worktree 模式下的**读侧**权威副本。
# 布景：主仓的 openspec/changes/<c>/tasks.md = 0/8（P1 carry 的旧副本），
#       worktree 的同名文件 = 8/8（被实施、被验证的那一份）。
# 断言三处读侧都按 8/8 判定：① scan_queue / discover_eligible ② P2 task 快照
#       ③ P2.5 的实现态显示；外加一条**接线**断言（P2 脚本确实把权威根传下去）。

load ../test_helper

setup() {
    TEST_TMP=$(mktemp -d)
    MAIN="$TEST_TMP/main"
    WT="$TEST_TMP/wt"
    mkdir -p "$MAIN"
    git -C "$MAIN" init -q .
    git -C "$MAIN" -c user.email=t@t -c user.name=t commit -q --allow-empty -m init
    git -C "$MAIN" worktree add -q -b openspec/demo "$WT"

    for base in "$MAIN" "$WT"; do
        mkdir -p "$base/openspec/changes/demo"
        printf '# proposal\n' > "$base/openspec/changes/demo/proposal.md"
    done
    # 主仓：carry 旧副本（0/8）
    printf '## Tasks\n\n' > "$MAIN/openspec/changes/demo/tasks.md"
    for i in $(seq 1 8); do printf -- '- [ ] t%d\n' "$i" >> "$MAIN/openspec/changes/demo/tasks.md"; done
    # worktree：被实施的那一份（8/8）
    printf '## Tasks\n\n' > "$WT/openspec/changes/demo/tasks.md"
    for i in $(seq 1 8); do printf -- '- [x] t%d\n' "$i" >> "$WT/openspec/changes/demo/tasks.md"; done
}

teardown() {
    cd /
    rm -rf "$TEST_TMP"
}

@test "AC-1: discover_eligible lists the change (main copy is 0/8, worktree is 8/8)" {
    run python3 -c "
import sys
sys.path.insert(0, '$REPO_ROOT')
from _lib.verifier.discovery import discover_eligible
print(discover_eligible('$MAIN'))
"
    [ "$status" -eq 0 ]
    [[ "$output" == *"demo"* ]]
}

@test "AC-1b: scan_queue.sh output contains the change name" {
    # `PROJECT_ROOT` must be **pinned to the fixture**: test_helper exports it
    # to the real checkout, and scan_queue honours the env var over
    # `git rev-parse` ⇒ without the pin it would scan the real repo.
    run bash -c "cd '$MAIN' && PROJECT_ROOT='$MAIN' bash '$REPO_ROOT/skills/rdd-verifier/scripts/scan_queue.sh' 2>/dev/null"
    [ "$status" -eq 0 ]
    [[ "$output" == *"demo"* ]]
}

@test "AC-3: implementation_state reports 8/8 (reads the authoritative copy)" {
    run python3 -c "
import sys
sys.path.insert(0, '$REPO_ROOT')
from _lib.builder_handoff import implementation_state
s = implementation_state('$MAIN', 'demo')
print(s.tasks_done, s.tasks_total)
"
    [ "$status" -eq 0 ]
    [ "$output" = "8 8" ]
}

@test "AC-2: the P2 snapshot records 8/8 while the main copy still says 0/8" {
    mkdir -p "$MAIN/.rddf/state"
    # iteration.json must be **schema-valid** (version / updated_at / current_phase
    # / changes) — a hand-written partial doc is treated as corrupt and gets
    # backed up, which would silently skip the snapshot.
    printf '{"version": 6, "updated_at": "2026-12-04T00:00:00+00:00", "current_phase": "phase-2", "changes": [{"name": "demo", "status": "in_worktree"}]}\n' \
        > "$MAIN/.rddf/state/iteration.json"
    run python3 -c "
import sys
sys.path.insert(0, '$REPO_ROOT')
# The shim import path — a direct '_lib.iteration.writer' import re-enters the
# package initialisation and trips the known circular ImportError
# (see _lib/iteration/writer.py's own note; phase2_execute.sh imports it the
# same way).
from skills._lib.iteration.writer import record_tasks_snapshot
print(record_tasks_snapshot('$MAIN', 'demo', phase='execute', tasks_root='$WT'))
"
    [ "$status" -eq 0 ]
    run python3 -c "
import json
d = json.load(open('$MAIN/.rddf/state/iteration.json'))
e = next(c for c in d['changes'] if c['name'] == 'demo')
print(e.get('tasks_done'), e.get('tasks_total'))
"
    [ "$status" -eq 0 ]
    [ "$output" = "8 8" ]
}

@test "wiring: phase2_execute.sh passes the authoritative root (EXEC_DIR) to the P2 snapshot" {
    # 接线判据：库有 `tasks_root` 参数还不够 —— P2 脚本必须真的把权威根传下去，
    # 否则 AC-2 在真实流程里仍然是 0/8（参数存在但没人用）。
    run python3 -c "
from pathlib import Path
t = Path('$REPO_ROOT/skills/rdd-builder/scripts/phase2_execute.sh').read_text(encoding='utf-8')
assert 'tasks_root=os.environ.get(\"EXEC_DIR\")' in t, 'P2 snapshot does not receive EXEC_DIR'
assert 'EXEC_DIR=\"\$EXEC_DIR\" python3 - <<' in t, 'EXEC_DIR is not exported to the snapshot block'
"
    [ "$status" -eq 0 ]
}
