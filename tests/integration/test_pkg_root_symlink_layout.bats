#!/usr/bin/env bats
# tests/integration/test_pkg_root_symlink_layout.bats
#
# fix-phase2-scripts-pkg-root-global-install:
# 阶段脚本的包根解析必须是 readlink -f 物理解析 —— 全局安装 symlink 布局下
# `~/.agents/skills/<skill>` → `<pkg>/skills/<skill>`，逻辑路径的 `../../..`
# 会落到 `~/.agents`（缺 `_lib/worktree.sh`）。
#
# 判别三要素（AC-1）：(a) PROJECT_ROOT 未设 (b) 经 symlink 路径调用
# (c) 目标项目无 `_lib/`；并且从目标项目的 linked worktree cwd 调用，
# 让 state root 必须由 `main_repo_root`（canonical）决定而不是 `pwd`。

load ../test_helper

setup() {
    unset PROJECT_ROOT STATE_ROOT RDDF_PROJECT_ROOT

    TMP="$(mktemp -d "${BATS_TMPDIR:-${TMPDIR:-/tmp}}/pkgsym.XXXXXX")"
    REAL_HOME="${HOME:-/nonexistent}"
    export HOME="$TMP/home"
    mkdir -p "$HOME/.agents/skills"

    # 全局安装 symlink 布局：skills/<skill> + skills/_lib（install.sh 同款）
    ln -s "$REPO_ROOT/skills/rdd-builder" "$HOME/.agents/skills/rdd-builder"
    ln -s "$REPO_ROOT/skills/rdd-planner" "$HOME/.agents/skills/rdd-planner"
    ln -s "$REPO_ROOT/_lib" "$HOME/.agents/skills/_lib"

    # 目标项目：main 仓 + linked worktree；无 `_lib/`
    MAIN="$TMP/proj"
    WT="$TMP/proj-wt"
    mkdir -p "$MAIN"
    git -C "$MAIN" init -q -b main
    git -C "$MAIN" -c user.email=t@t -c user.name=t commit -q --allow-empty -m init
    git -C "$MAIN" worktree add -q -b feat-x "$WT" main
    [ ! -f "$MAIN/_lib/worktree.sh" ]

    # change 工件（canonical 侧）
    mkdir -p "$MAIN/.rddf/state/builder" "$MAIN/openspec/changes/c1"
    cat > "$MAIN/.rddf/state/builder/c1.json" <<'JSON'
{
  "schema": "builder-handoff-v1",
  "change_name": "c1",
  "current_phase": "phase-2",
  "execution_status": "running",
  "execution_mode_decision": {"mode": "worktree"}
}
JSON
    printf -- '- [x] a\n- [x] b\n' > "$MAIN/openspec/changes/c1/tasks.md"

    cd "$WT"
}

teardown() {
    cd / 2>/dev/null || true
    rm -rf "$TMP"
    if [ -n "${REAL_HOME:-}" ] && [ "$REAL_HOME" != "/nonexistent" ]; then
        export HOME="$REAL_HOME"
    fi
}

# AC-1/AC-2: 三要素 + symlink 路径调用 → pkg root 为真实包根（PKG_ROOT import 成功），
# state root = canonical main（不是 pwd=worktree）。
@test "AC-1/AC-2: global symlink layout resolves pkg root + canonical state root" {
    run bash "$HOME/.agents/skills/rdd-builder/scripts/phase2_5_review.sh" c1 --auto-approve
    [ "$status" -eq 0 ]
    [[ "$output" != *"No module named"* ]]
    [[ "$output" != *"RDD_PKG_ROOT_UNRESOLVED"* ]]
    [[ "$output" == *"实现状态：tasks 2/2"* ]]
    # state 落在 canonical main，不是 worktree cwd
    python3 -c "
import json
d=json.load(open('$MAIN/.rddf/state/builder/c1.json'))
assert d.get('review_status')=='merge', d
"
    [ ! -f "$WT/.rddf/state/builder/c1.json" ]
}

# AC-1: phase2_execute.sh 同样从 symlink 路径解析包根 + canonical state root
@test "AC-1: phase2_execute resolves canonical state root from linked worktree via symlink" {
    run bash "$HOME/.agents/skills/rdd-builder/scripts/phase2_execute.sh" c1
    [[ "$output" != *"RDD_PKG_ROOT_UNRESOLVED"* ]]
    # state 不落 worktree（canonical 是 main）
    [ ! -e "$WT/.rddf/state/builder/c1.json" ]
    # 不在 worktree 下再嵌套 worktree
    run bash -c "git -C '$MAIN' worktree list --porcelain | grep -F '$WT/' | grep -v '^worktree $WT$'"
    [ "$status" -ne 0 ]
}

# AC-4: 项目本地 .opencode/skills/rdd-workflow 布局同样解析到脚本所属包
@test "AC-4: project-local .opencode/skills/rdd-workflow layout resolves" {
    mkdir -p "$MAIN/.opencode/skills"
    ln -s "$REPO_ROOT" "$MAIN/.opencode/skills/rdd-workflow"
    run bash "$MAIN/.opencode/skills/rdd-workflow/skills/rdd-builder/scripts/phase2_5_review.sh" c1 --auto-approve
    [ "$status" -eq 0 ]
    [[ "$output" != *"RDD_PKG_ROOT_UNRESOLVED"* ]]
    [[ "$output" == *"实现状态：tasks 2/2"* ]]
}

# AC-5: 包根无法定位 ⇒ 保持既有 fallback 行为（不新增退出码）+ stderr token
@test "AC-5: unresolvable package root emits RDD_PKG_ROOT_UNRESOLVED token" {
    FAKE_PKG="$TMP/brokenpkg"
    mkdir -p "$FAKE_PKG/skills/rdd-builder/scripts"
    cp "$REPO_ROOT/skills/rdd-builder/scripts/phase2_5_review.sh" \
        "$FAKE_PKG/skills/rdd-builder/scripts/phase2_5_review.sh"
    run bash "$FAKE_PKG/skills/rdd-builder/scripts/phase2_5_review.sh" c1 --auto-approve
    [[ "$output" == *"RDD_PKG_ROOT_UNRESOLVED"* ]]
}

# AC-3: 9 个点位 source 级断言（readlink -f 物理解析；不再有裸 dirname/../../..）
@test "AC-3: all 9 root-resolution points use readlink -f" {
    local files=(
        skills/rdd-builder/scripts/phase0_approval.sh
        skills/rdd-builder/scripts/phase1_plan.sh
        skills/rdd-builder/scripts/phase1_5_deps.sh
        skills/rdd-builder/scripts/phase2_execute.sh
        skills/rdd-builder/scripts/phase2_5_review.sh
        skills/rdd-builder/scripts/phase3_archive.sh
        skills/rdd-planner/scripts/planner_stage_entry.sh
        skills/rdd-planner/scripts/planner_stage_exit.sh
    )
    for f in "${files[@]}"; do
        grep -q 'readlink -f' "$REPO_ROOT/$f" || { echo "missing readlink -f: $f"; return 1; }
        # 不再有裸逻辑路径包根推导
        if grep -qE 'dirname "\$\{BASH_SOURCE\[0\]:-\$0\}"\)/\.\./\.\./\.\.' "$REPO_ROOT/$f"; then
            echo "bare logical ../../.. remains: $f"; return 1
        fi
    done
}
