#!/usr/bin/env bats
# tests/integration/test_arch_state_root_alignment.bats
#
# align-arch-state-root-in-worktree（段 A）：state-only 入口在 linked worktree 下
# 必须把 state 写 canonical、artifact 读 cwd；change worktree 必须拒绝。
#
# 判据 = ADR-0066 Decision 1/2：
#   state_root  = _resolve_project_root()（worktree ⇒ canonical）
#   artifact_root = cwd 的 --show-toplevel（物理路径）
#   change worktree = <state_root>/.rddf/wt/ 前缀，或 linked worktree 且 branch openspec/*，
#                     或 linked worktree 且树内有与 branch 同名的 openspec/changes/<c>/

load ../test_helper
load "$BATS_TEST_DIRNAME/../e2e/_lib/worktree_cwd"

ARCH_ENTRIES_DIR="$REPO_ROOT/skills/rdd-arch/scripts"

setup() {
    TMP="$(mktemp -d "${BATS_TMPDIR:-${TMPDIR:-/tmp}}/archstate.XXXXXX")"
    worktree_cwd::setup "$TMP" demo
    # 持久 worktree：不在 <main>/.rddf/wt/ 下、branch 不是 openspec/* —— 这是
    # 「(b) 持久 linked worktree」形态（fixture 自带的 $WT 是 change worktree）。
    PWT="$TMP/persistent-wt"
    git -C "$MAIN" worktree add -q -b feature-x "$PWT" main
    mkdir -p "$MAIN/docs/adr" "$MAIN/docs/architecture"
    printf '# ADR-9901 demo\n\n> **Status**: Accepted\n> **Date**: 2026-12-08\n\n## Context\n\nx\n\n## Decision\n\ny\n\n## Consequences\n\nz\n' \
        >"$MAIN/docs/adr/ADR-9901-demo.md"
}

teardown() {
    [ -n "${TMP:-}" ] && [ -d "$TMP" ] && worktree_cwd::teardown "$TMP"
}

# 在 dir 里 source 两入口并调用；env 可透传
_run_entries_in() {
    local dir="$1"
    shift
    local rc=0
    ( cd "$dir" && "$@" bash -c '
        set -u
        source "$1/skills/rdd-arch/scripts/write_arch_handoff.sh"
        write_arch_handoff || exit $?
        source "$1/skills/rdd-arch/scripts/arch_quality_report.sh"
        run_arch_quality_report || exit $?
      ' _ "$REPO_ROOT" >"$TMP/entries.out" 2>&1 ) || rc=$?
    return "$rc"
}

@test "self-check: fixture 是真实 linked worktree" {
    [ "$(git -C "$WT" rev-parse --show-toplevel)" = "$(cd "$WT" && pwd -P)" ]
    [ "$(git -C "$WT" rev-parse --absolute-git-dir)" != \
      "$(cd "$(git -C "$WT" rev-parse --git-common-dir)" && pwd -P)" ]
}

@test "Task1: 持久 worktree => 四个 state 文件落 canonical，worktree 侧为零" {
    local rc=0
    _run_entries_in "$PWT" env -u PROJECT_ROOT -u STATE_ROOT -u RDDF_PROJECT_ROOT \
        || rc=$?
    [ "$rc" -eq 0 ] || { echo "entries rc=$rc"; cat "$TMP/entries.out"; false; }
    if [ ! -f "$MAIN/.rddf/state/.arch-handoff.json" ]; then
        echo "--- entries.out ---"; cat "$TMP/entries.out"
        echo "--- handoff locations ---"; find "$MAIN" "$WT" -name '.arch-handoff.json' 2>/dev/null
    fi
    [ -f "$MAIN/.rddf/state/.arch-handoff.json" ]
    [ -f "$MAIN/.rddf/state/.arch-quality-report.json" ]
    [ -f "$MAIN/.rddf/state/.planner-feedback.json" ]
    # reflect-friction.log 只在有 friction 事件时产生（引擎语义）⇒ 不断言存在，
    # 只断言「绝不落 worktree」+「若产生则落 canonical」。
    [ ! -e "$WT/.rddf/state/reflect-friction.log" ]
    [ ! -e "$WT/.rddf/state/.arch-handoff.json" ]
    [ ! -e "$WT/.rddf/state/.arch-quality-report.json" ]
    [ ! -e "$WT/.rddf/state/.planner-feedback.json" ]
}

@test "Task1: handoff 记录 artifact_root = worktree 物理路径" {
    local rc=0
    _run_entries_in "$PWT" env -u PROJECT_ROOT -u STATE_ROOT -u RDDF_PROJECT_ROOT \
        || rc=$?
    [ "$rc" -eq 0 ]
    python3 - "$MAIN/.rddf/state/.arch-handoff.json" "$(cd "$PWT" && pwd -P)" <<'PY'
import json, sys
data = json.load(open(sys.argv[1]))
assert data.get("artifact_root") == sys.argv[2], data.get("artifact_root")
PY
}

@test "Task1: write_arch_handoff_env.py 只设 PROJECT_ROOT 时行为不变" {
    # 在 worktree 根跑：cwd 若在主仓会先导入主仓的旧 skills 包（sys.path[0]=''）。
    local rc=0
    ( cd "$REPO_ROOT" && env -u STATE_ROOT PROJECT_ROOT="$MAIN" \
        python3 "$ARCH_ENTRIES_DIR/write_arch_handoff_env.py" \
        >"$TMP/env.out" 2>&1 ) || rc=$?
    [ "$rc" -eq 0 ] || { cat "$TMP/env.out"; false; }
    [ -f "$MAIN/.rddf/state/.arch-handoff.json" ]
}

# ── Task 3：形态分治 + 函数化拒绝 ──────────────────────────────────────────

@test "Task3: change worktree => 拒绝 + token + 两侧零写入" {
    local before_main before_wt rc=0
    before_main="$(cd "$MAIN" && find .rddf -path .rddf/wt -prune -o -type f -print0 | sort -z | xargs -0 sha256sum)"
    before_wt="$(cd "$WT" && find . -type f -print0 | sort -z | xargs -0 sha256sum)"
    _run_entries_in "$WT" env -u PROJECT_ROOT -u STATE_ROOT -u RDDF_PROJECT_ROOT || rc=$?
    [ "$rc" -eq 3 ] || { echo "rc=$rc"; cat "$TMP/entries.out"; false; }
    grep -q "change worktree" "$TMP/entries.out"
    grep -q "$(cd "$MAIN" && pwd -P)" "$TMP/entries.out"
    # 拒绝发生在任何写入之前：两侧 .rddf 无新增
    [ "$(cd "$MAIN" && find .rddf -path .rddf/wt -prune -o -type f -print0 | sort -z | xargs -0 sha256sum)" = "$before_main" ]
    [ -z "$(cd "$WT" && find . -name '.arch-handoff.json' -o -name '.arch-quality-report.json' 2>/dev/null)" ]
}

@test "Task3: change worktree + RDDF_ALLOW_WORKTREE_STATE=1 => 仍拒绝（无例外）" {
    local rc=0
    _run_entries_in "$WT" env -u PROJECT_ROOT -u STATE_ROOT -u RDDF_PROJECT_ROOT \
        RDDF_ALLOW_WORKTREE_STATE=1 || rc=$?
    [ "$rc" -eq 3 ]
    grep -q "change worktree" "$TMP/entries.out"
}

@test "Task3: 持久 worktree + STATE_ROOT 就地 + 开关 => 放行" {
    local rc=0
    _run_entries_in "$PWT" env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT \
        STATE_ROOT="$PWT" RDDF_ALLOW_WORKTREE_STATE=1 || rc=$?
    [ "$rc" -eq 0 ] || { echo "rc=$rc"; cat "$TMP/entries.out"; false; }
    [ -f "$PWT/.rddf/state/.arch-handoff.json" ]
}

@test "Task3: RDDF_PROJECT_ROOT 指向 worktree => state root is not canonical" {
    local rc=0
    _run_entries_in "$PWT" env -u PROJECT_ROOT -u STATE_ROOT \
        RDDF_PROJECT_ROOT="$PWT" || rc=$?
    [ "$rc" -eq 3 ] || { echo "rc=$rc"; cat "$TMP/entries.out"; false; }
    grep -q "state root is not canonical" "$TMP/entries.out"
}

@test "Task3: 主仓根 + openspec 分支 + 树内 change 目录 => 不拒绝（判据 2/3 合取）" {
    # 用不占用工作树的新分支（openspec/demo 已被 fixture 的 change worktree 占用），
    # 并在树内放同名 change 目录 —— 两条判据同时命中，但 cwd 是主仓根 ⇒ 必须放行。
    git -C "$MAIN" checkout -q -b openspec/main-demo
    mkdir -p "$MAIN/openspec/changes/main-demo"
    local rc=0
    _run_entries_in "$MAIN" env -u PROJECT_ROOT -u STATE_ROOT -u RDDF_PROJECT_ROOT || rc=$?
    [ "$rc" -eq 0 ] || { echo "rc=$rc"; cat "$TMP/entries.out"; false; }
    [ -f "$MAIN/.rddf/state/.arch-handoff.json" ]
}

@test "Task3: 假阳反向 —— 项目自身 clone 在 /.rddf/wt/foo 且 cwd 是仓根 => 放行" {
    local proj="$TMP/proj/.rddf/wt/foo"
    mkdir -p "$proj"
    git -C "$proj" init -q -b main
    git -C "$proj" config user.email t@t.invalid
    git -C "$proj" config user.name t
    printf 'x\n' >"$proj/x.txt"
    git -C "$proj" add -A && git -C "$proj" commit -q -m init
    mkdir -p "$proj/docs/adr"
    local rc=0
    ( cd "$proj" && env -u PROJECT_ROOT -u STATE_ROOT -u RDDF_PROJECT_ROOT \
        bash -c '
            set -u
            source "$1/skills/rdd-arch/scripts/write_arch_handoff.sh"
            write_arch_handoff
            echo "NO_GUARD_TRIGGER" >"$2/guard.out"
        ' _ "$REPO_ROOT" "$TMP" >"$TMP/proj.out" 2>&1 ) || rc=$?
    [ "$rc" -eq 0 ] || { echo "rc=$rc"; cat "$TMP/proj.out"; false; }
    ! grep -q "change worktree" "$TMP/proj.out"
}

@test "Task3: 拒绝时后续命令不执行（函数化拒绝契约）" {
    local rc=0
    ( cd "$WT" && env -u PROJECT_ROOT -u STATE_ROOT -u RDDF_PROJECT_ROOT \
        bash -c '
            source "$1/skills/rdd-arch/scripts/write_arch_handoff.sh"
            write_arch_handoff || exit 3
            echo HOOK_RAN
        ' _ "$REPO_ROOT" >"$TMP/hook.out" 2>&1 ) || rc=$?
    [ "$rc" -eq 3 ]
    ! grep -q "HOOK_RAN" "$TMP/hook.out"
}

@test "Task3: 写失败不回落 —— canonical .rddf/state 被普通文件占位 => 非零且不写 worktree" {
    local pwt="$TMP/persistent-wt2"
    git -C "$MAIN" worktree add -q -b feature-y "$pwt" main
    # 用普通文件占住 <main>/.rddf/state（目录不可创建 ⇒ 写必失败，与 uid 无关）
    rm -rf "$MAIN/.rddf/state"
    printf 'blocked\n' >"$MAIN/.rddf/state"
    local rc=0
    _run_entries_in "$pwt" env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT || rc=$?
    [ "$rc" -ne 0 ]
    [ ! -e "$pwt/.rddf/state/.arch-handoff.json" ]
}

@test "Task3: 陈旧副本告警 —— worktree 侧残留旧 handoff => 一行告警（不阻断）" {
    mkdir -p "$PWT/.rddf/state"
    printf '{"version": 3, "stale": true}\n' >"$PWT/.rddf/state/.arch-handoff.json"
    local rc=0
    _run_entries_in "$PWT" env -u PROJECT_ROOT -u STATE_ROOT -u RDDF_PROJECT_ROOT || rc=$?
    [ "$rc" -eq 0 ]
    grep -q "残留旧 handoff" "$TMP/entries.out"
}

@test "AC-14: 全局安装布局（~/.agents/skills symlink）下 source 可用" {
    local global="${HOME}/.agents/skills/rdd-workflow"
    [ -f "$global/skills/rdd-arch/scripts/write_arch_handoff.sh" ] || skip "no global install here"
    # 只有全局安装指向**本工作树**时这条才有判别力；指向主仓时测的是另一份代码。
    [ "$(readlink -f "$global")" = "$(readlink -f "$REPO_ROOT")" ] \
        || skip "global install points to another checkout"
    local rc=0
    ( cd "$PWT" && env -u PROJECT_ROOT -u STATE_ROOT -u RDDF_PROJECT_ROOT \
        bash -c '
            set -u
            source "$1/skills/rdd-arch/scripts/write_arch_handoff.sh"
            write_arch_handoff
        ' _ "$global" >"$TMP/global.out" 2>&1 ) || rc=$?
    [ "$rc" -eq 0 ] || { echo "rc=$rc"; cat "$TMP/global.out"; false; }
    [ -f "$MAIN/.rddf/state/.arch-handoff.json" ]
}

@test "Task3: 幂等 —— 持久 worktree 连跑两次 => 同一 canonical 文件 + revision 单调" {
    local rc=0
    _run_entries_in "$PWT" env -u PROJECT_ROOT -u STATE_ROOT -u RDDF_PROJECT_ROOT || rc=$?
    [ "$rc" -eq 0 ]
    local rev1 rev2
    rev1="$(python3 -c "import json;print(json.load(open('$MAIN/.rddf/state/.arch-handoff.json')).get('arch_complete_revision',0))")"
    rc=0
    _run_entries_in "$PWT" env -u PROJECT_ROOT -u STATE_ROOT -u RDDF_PROJECT_ROOT || rc=$?
    [ "$rc" -eq 0 ]
    rev2="$(python3 -c "import json;print(json.load(open('$MAIN/.rddf/state/.arch-handoff.json')).get('arch_complete_revision',0))")"
    [ "$rev2" -ge "$rev1" ]
    [ ! -e "$PWT/.rddf/state/.arch-handoff.json" ]
}
