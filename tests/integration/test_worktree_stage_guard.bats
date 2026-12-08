#!/usr/bin/env bats
# tests/integration/test_worktree_stage_guard.bats
#
# fix-worktree-state-write-target: the 5 upstream stage entries (P0 / P1 /
# P1.5 / planner entry / planner exit) must FAIL LOUD when cwd is a linked
# worktree and PROJECT_ROOT is unset. Otherwise `.rddf/state/**` lands in the
# worktree's gitignored copy and is silently lost — the main repo can never
# read `approval_status` / `execution_mode_decision` / the planner handoff.
#
# Judgement = `_lib/worktree.sh::guard_stage_script_cwd` (0 = pass, 3 = refuse,
# message already printed). It compares `git rev-parse --absolute-git-dir`
# against the resolved `--git-common-dir`: equal in the main repo *and in any
# subdirectory of it*, different in a linked worktree. Same predicate as the
# Python side (`_lib/cli/__main__.py::_is_in_worktree`). Fail-open everywhere
# else (git unavailable, helper unavailable, submodule, explicit PROJECT_ROOT).
#
# Why a guard and not a root split: these entries mix state writes with
# artifact reads/writes, so unifying the root would migrate artifacts into the
# main repo's stale copy (see the change's design.md).

load ../test_helper
load "$BATS_TEST_DIRNAME/../e2e/_lib/worktree_cwd"

ENTRIES=(
    "skills/rdd-builder/scripts/phase0_approval.sh"
    "skills/rdd-builder/scripts/phase1_plan.sh"
    "skills/rdd-builder/scripts/phase1_5_deps.sh"
    "skills/rdd-planner/scripts/planner_stage_entry.sh"
    "skills/rdd-planner/scripts/planner_stage_exit.sh"
)

setup() {
    GUARD_LIB="$REPO_ROOT/_lib/worktree.sh"
    export GUARD_LIB
    BASH_ABS="$(command -v bash)"
    TMP="$(mktemp -d "${BATS_TMPDIR:-${TMPDIR:-/tmp}}/stguard.XXXXXX")"
    PROBE="$BATS_TEST_TMPDIR/guard_probe.sh"
    cat >"$PROBE" <<'PROBE_BODY'
#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=/dev/null
. "$GUARD_LIB"
guard_stage_script_cwd
PROBE_BODY
    ENV_PROBE="$BATS_TEST_TMPDIR/env_probe.sh"
    cat >"$ENV_PROBE" <<'ENV_PROBE_BODY'
#!/usr/bin/env bash
printf '%s' "${PROJECT_ROOT:-UNSET}"
ENV_PROBE_BODY
}

teardown() {
    [ -n "${TMP:-}" ] && [ -d "$TMP" ] && worktree_cwd::teardown "$TMP"
}

# Run the probe with cwd=<dir>, PROJECT_ROOT/RDDF_PROJECT_ROOT unset.
# Returns rc; stdout+stderr land in $probe_out.
_probe_in() {
    local dir="$1"
    local rc=0
    probe_out="$(
        cd "$dir" && env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT GUARD_LIB="$GUARD_LIB" \
            timeout "$WORKTREE_CWD_TIMEOUT" "$BASH_ABS" "$PROBE" </dev/null 2>&1
    )" || rc=$?
    return "$rc"
}

# ── Task 1: 判据单元锁（三态 + fail-open + 子目录归一）────────────────────

@test "self-check: fixture is a real linked worktree (git-dir != git-common-dir)" {
    worktree_cwd::setup "$TMP" demo
    [ "$(git -C "$WT" rev-parse --show-toplevel)" = "$(cd "$WT" && pwd -P)" ]
    [ -z "$(git -C "$WT" rev-parse --show-superproject-working-tree)" ]
    # The harness self-check in test_worktree_cwd_scripts.bats only asserts
    # --show-toplevel; the predicate under test here needs the *dir* pair.
    [ "$(git -C "$WT" rev-parse --absolute-git-dir)" != \
      "$(cd "$(git -C "$WT" rev-parse --git-common-dir)" && pwd -P)" ]
}

@test "self-check: child env really has PROJECT_ROOT unset" {
    worktree_cwd::setup "$TMP" demo
    local rc=0
    worktree_cwd::run "$ENV_PROBE" || rc=$?
    [ "$rc" -eq 0 ]
    [ "$(cat "$WT_OUT")" = "UNSET" ]
}

@test "guard: main repo cwd => 0 (放行)" {
    worktree_cwd::setup "$TMP" demo
    local rc=0
    _probe_in "$MAIN" || rc=$?
    [ "$rc" -eq 0 ]
    [ -z "$probe_out" ]
}

@test "guard: linked worktree cwd => 3 + 消息含 main 根与 PROJECT_ROOT" {
    worktree_cwd::setup "$TMP" demo
    local rc=0
    _probe_in "$WT" || rc=$?
    [ "$rc" -eq 3 ]
    [[ "$probe_out" == *"$MAIN"* ]]
    [[ "$probe_out" == *"PROJECT_ROOT"* ]]
    # 只设 RDDF_PROJECT_ROOT 的用户会打转 ⇒ 消息必须点名本脚本读 PROJECT_ROOT
    [[ "$probe_out" == *"RDDF_PROJECT_ROOT"* ]]
}

@test "guard: 显式 PROJECT_ROOT => 0（覆盖优先）" {
    worktree_cwd::setup "$TMP" demo
    local rc=0
    ( cd "$WT" && env -u RDDF_PROJECT_ROOT PROJECT_ROOT="$MAIN" GUARD_LIB="$GUARD_LIB" \
        timeout "$WORKTREE_CWD_TIMEOUT" "$BASH_ABS" "$PROBE" </dev/null ) || rc=$?
    [ "$rc" -eq 0 ]
}

@test "guard: 非 git 目录 => 0" {
    mkdir -p "$TMP/nogit"
    local rc=0
    _probe_in "$TMP/nogit" || rc=$?
    [ "$rc" -eq 0 ]
}

@test "guard: git 不可得 => 0（fail-open，不崩在 set -e）" {
    mkdir -p "$TMP/nogit" "$TMP/nobin"
    local rc=0
    # PATH 被剥掉的是**子进程**的：`timeout` 仍用测试进程的正常 PATH 解析。
    ( cd "$TMP/nogit" && env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT GUARD_LIB="$GUARD_LIB" \
        timeout "$WORKTREE_CWD_TIMEOUT" env PATH="$TMP/nobin" \
        "$BASH_ABS" "$PROBE" </dev/null ) || rc=$?
    [ "$rc" -eq 0 ]
}

@test "guard: 主仓子目录 cwd => 3 + subdirectory token（cwd 身份必须是项目根）" {
    worktree_cwd::setup "$TMP" demo
    mkdir -p "$MAIN/sub/dir"
    local rc=0
    _probe_in "$MAIN/sub/dir" || rc=$?
    [ "$rc" -eq 3 ]
    [[ "$probe_out" == *"subdirectory of the project root"* ]]
    [[ "$probe_out" == *"$MAIN"* ]]
}

@test "guard: worktree 子目录 => 3 且理由优先报 subdirectory（不报 linked worktree）" {
    worktree_cwd::setup "$TMP" demo
    mkdir -p "$WT/sub"
    local rc=0
    _probe_in "$WT/sub" || rc=$?
    [ "$rc" -eq 3 ]
    [[ "$probe_out" == *"subdirectory of the project root"* ]]
    [[ "$probe_out" != *"linked worktree"* ]]
}

@test "guard: symlink 进主仓根 => 0（物理路径两侧归一）" {
    worktree_cwd::setup "$TMP" demo
    ln -s "$MAIN" "$TMP/link-main"
    local rc=0
    _probe_in "$TMP/link-main" || rc=$?
    [ "$rc" -eq 0 ]
    [ -z "$probe_out" ]
}

@test "guard: symlink 进 linked worktree => 3 + linked worktree token" {
    worktree_cwd::setup "$TMP" demo
    ln -s "$WT" "$TMP/link-wt"
    local rc=0
    _probe_in "$TMP/link-wt" || rc=$?
    [ "$rc" -eq 3 ]
    [[ "$probe_out" == *"linked worktree"* ]]
}

@test "guard: --separate-git-dir 仓根 => 0（旧谓词放行、新谓词不得假阳）" {
    local sep="$TMP/seprepo" gitdir="$TMP/sep-git"
    git init -q --separate-git-dir "$gitdir" -b main "$sep"
    git -C "$sep" config user.email t@t.invalid
    git -C "$sep" config user.name tester
    printf 'x\n' >"$sep/x.txt"
    git -C "$sep" add -A
    git -C "$sep" commit -q -m init
    local rc=0
    _probe_in "$sep" || rc=$?
    [ "$rc" -eq 0 ]
    [ -z "$probe_out" ]
}

@test "guard: bare 仓 cwd => 0（fail-open，不得写到仓外）" {
    local bare="$TMP/bare.git"
    git init -q --bare "$bare"
    local rc=0
    _probe_in "$bare" || rc=$?
    [ "$rc" -eq 0 ]
}

@test "guard: cwd 已删除 => 0（fail-open，不崩）" {
    local doomed="$TMP/doomed"
    mkdir -p "$doomed"
    local rc=0
    ( cd "$doomed" && rmdir "$doomed" && \
        env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT GUARD_LIB="$GUARD_LIB" \
        timeout "$WORKTREE_CWD_TIMEOUT" "$BASH_ABS" "$PROBE" </dev/null \
        >"$TMP/doomed.out" 2>&1 ) || rc=$?
    [ "$rc" -eq 0 ]
}

@test "guard: 单设 RDDF_PROJECT_ROOT => 3（守卫只读 PROJECT_ROOT，不读 RDDF_）" {
    worktree_cwd::setup "$TMP" demo
    local rc=0
    ( cd "$WT" && env -u PROJECT_ROOT RDDF_PROJECT_ROOT="$MAIN" GUARD_LIB="$GUARD_LIB" \
        timeout "$WORKTREE_CWD_TIMEOUT" "$BASH_ABS" "$PROBE" </dev/null \
        >"$TMP/rddf.out" 2>&1 ) || rc=$?
    [ "$rc" -eq 3 ]
    grep -q "RDDF_PROJECT_ROOT" "$TMP/rddf.out"
}

@test "guard: 双设且不同 => 0（PROJECT_ROOT 是唯一逃生阀）" {
    worktree_cwd::setup "$TMP" demo
    local rc=0
    ( cd "$WT" && PROJECT_ROOT="$MAIN" RDDF_PROJECT_ROOT="$WT" GUARD_LIB="$GUARD_LIB" \
        timeout "$WORKTREE_CWD_TIMEOUT" "$BASH_ABS" "$PROBE" </dev/null ) || rc=$?
    [ "$rc" -eq 0 ]
}

@test "guard: 显式 PROJECT_ROOT 指向 worktree => 0（调用方自决，逃生阀语义不变）" {
    worktree_cwd::setup "$TMP" demo
    local rc=0
    ( cd "$WT" && env -u RDDF_PROJECT_ROOT PROJECT_ROOT="$WT" GUARD_LIB="$GUARD_LIB" \
        timeout "$WORKTREE_CWD_TIMEOUT" "$BASH_ABS" "$PROBE" </dev/null ) || rc=$?
    [ "$rc" -eq 0 ]
}

@test "guard: PROJECT_ROOT 为空串 => 视为未设（子目录仍拒绝）" {
    worktree_cwd::setup "$TMP" demo
    mkdir -p "$MAIN/sub"
    local rc=0
    ( cd "$MAIN/sub" && env -u RDDF_PROJECT_ROOT PROJECT_ROOT="" GUARD_LIB="$GUARD_LIB" \
        timeout "$WORKTREE_CWD_TIMEOUT" "$BASH_ABS" "$PROBE" </dev/null \
        >"$TMP/empty.out" 2>&1 ) || rc=$?
    [ "$rc" -eq 3 ]
    grep -q "subdirectory of the project root" "$TMP/empty.out"
}

@test "guard: submodule cwd => 0（--show-superproject-working-tree 短路）" {
    worktree_cwd::setup "$TMP" demo
    local sub="$TMP/subrepo"
    git init -q -b main "$sub"
    git -C "$sub" config user.email t@t.invalid
    git -C "$sub" config user.name tester
    printf 'x\n' >"$sub/x.txt"
    git -C "$sub" add -A && git -C "$sub" commit -q -m init
    if ! git -C "$MAIN" -c protocol.file.allow=always submodule add -q "file://$sub" "$MAIN/sub" 2>/dev/null; then
        skip "git cannot add a file:// submodule here (protocol.file.allow) — not a defect"
    fi
    local rc=0
    _probe_in "$MAIN/sub" || rc=$?
    [ "$rc" -eq 0 ]
    [ -z "$probe_out" ]
}

@test "guard: helper 不可得 => 入口脚本不触发守卫（fail-open，按原行为继续）" {
    # Prove the entry's *sourcing* logic fails open: a copied entry in a fake
    # package (no `_lib/worktree.sh`) must NOT print the guard message and
    # must NOT exit 3. Whatever it does afterwards is the pre-change behaviour.
    worktree_cwd::setup "$TMP" demo
    local fake="$TMP/fakepkg"
    mkdir -p "$fake/skills/rdd-builder/scripts"
    cp "$REPO_ROOT/skills/rdd-builder/scripts/phase1_plan.sh" \
       "$fake/skills/rdd-builder/scripts/phase1_plan.sh"
    [ ! -e "$fake/_lib/worktree.sh" ]
    local rc=0
    ( cd "$WT" && env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT \
        timeout "$WORKTREE_CWD_TIMEOUT" bash \
        "$fake/skills/rdd-builder/scripts/phase1_plan.sh" demo </dev/null \
        >"$TMP/fake.out" 2>"$TMP/fake.err" ) || rc=$?
    [ "$rc" -ne 3 ]
    ! grep -q "linked worktree" "$TMP/fake.err"
}

# ── Task 2: 5 个入口接入守卫（rc=3 + 主仓正向对照 + 零写入 + 形状）─────────

@test "entry phase0_approval: worktree cwd => rc=3 响亮拒绝" {
    worktree_cwd::setup "$TMP" demo
    local rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-builder/scripts/phase0_approval.sh" demo || rc=$?
    [ "$rc" -eq 3 ]
    grep -q "$MAIN" "$WT_ERR"
    grep -q "PROJECT_ROOT" "$WT_ERR"
}

@test "entry phase1_plan: worktree cwd => rc=3 响亮拒绝" {
    worktree_cwd::setup "$TMP" demo
    local rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-builder/scripts/phase1_plan.sh" demo || rc=$?
    [ "$rc" -eq 3 ]
    grep -q "$MAIN" "$WT_ERR"
    grep -q "PROJECT_ROOT" "$WT_ERR"
}

@test "entry phase1_5_deps: worktree cwd => rc=3 响亮拒绝" {
    worktree_cwd::setup "$TMP" demo
    local rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-builder/scripts/phase1_5_deps.sh" demo || rc=$?
    [ "$rc" -eq 3 ]
    grep -q "$MAIN" "$WT_ERR"
    grep -q "PROJECT_ROOT" "$WT_ERR"
}

@test "entry planner_stage_entry: worktree cwd => rc=3 响亮拒绝" {
    worktree_cwd::setup "$TMP" demo
    local rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-planner/scripts/planner_stage_entry.sh" demo || rc=$?
    [ "$rc" -eq 3 ]
    grep -q "$MAIN" "$WT_ERR"
    grep -q "PROJECT_ROOT" "$WT_ERR"
}

@test "entry planner_stage_exit: worktree cwd => rc=3 响亮拒绝" {
    worktree_cwd::setup "$TMP" demo
    local rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-planner/scripts/planner_stage_exit.sh" demo || rc=$?
    [ "$rc" -eq 3 ]
    grep -q "$MAIN" "$WT_ERR"
    grep -q "PROJECT_ROOT" "$WT_ERR"
}

@test "entry: 主仓 cwd 正向对照 => 不触发守卫且仍写主仓 handoff" {
    worktree_cwd::setup "$TMP" demo
    local rc=0
    ( cd "$MAIN" && env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT \
        timeout "$WORKTREE_CWD_TIMEOUT" \
        bash "$REPO_ROOT/skills/rdd-builder/scripts/phase1_5_deps.sh" demo </dev/null \
        >"$BATS_TEST_TMPDIR/fc.out" 2>"$BATS_TEST_TMPDIR/fc.err" ) || rc=$?
    [ "$rc" -eq 0 ]
    ! grep -q "linked worktree" "$BATS_TEST_TMPDIR/fc.err"
    [ -f "$MAIN/.rddf/state/builder/demo.json" ]
    grep -q '"execution_mode_decision"' "$MAIN/.rddf/state/builder/demo.json"
}

@test "entry: 零写入（worktree 侧未建 state/plans 新文件；主仓字节不变）" {
    worktree_cwd::setup "$TMP" demo
    local wt_state_before plan_sha_before changes_sha_before
    wt_state_before="$(worktree_cwd::state_file_count "$WT")"
    plan_sha_before="$(sha256sum "$MAIN/.rddf/plans/demo.md" | awk '{print $1}')"
    changes_sha_before="$(
        cd "$MAIN" && find openspec/changes/demo -type f -print0 \
            | sort -z | xargs -0 sha256sum | sha256sum | awk '{print $1}'
    )"

    local rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-builder/scripts/phase1_plan.sh" demo || rc=$?
    [ "$rc" -eq 3 ]

    [ "$(worktree_cwd::state_file_count "$WT")" -eq "$wt_state_before" ]
    [ ! -d "$WT/.rddf/state" ]
    [ "$(sha256sum "$MAIN/.rddf/plans/demo.md" | awk '{print $1}')" = "$plan_sha_before" ]
    [ "$(
        cd "$MAIN" && find openspec/changes/demo -type f -print0 \
            | sort -z | xargs -0 sha256sum | sha256sum | awk '{print $1}'
    )" = "$changes_sha_before" ]
    # harness 自身会写 .smoke.*：新增文件集必须 ⊆ {.smoke.out, .smoke.err}
    [ -z "$(git -C "$WT" status --porcelain | grep -vE '^\?\? \.smoke\.(out|err)$')" ]
}

@test "entry: 主仓子目录被拒时两侧零写入（不产生 <cwd>/.rddf 垃圾树）" {
    worktree_cwd::setup "$TMP" demo
    mkdir -p "$MAIN/sub/dir"
    local main_before
    main_before="$(cd "$MAIN" && find .rddf -path .rddf/wt -prune -o -type f -print0 | sort -z | xargs -0 sha256sum)"
    local rc=0
    ( cd "$MAIN/sub/dir" && env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT \
        timeout "$WORKTREE_CWD_TIMEOUT" \
        bash "$REPO_ROOT/skills/rdd-builder/scripts/phase1_5_deps.sh" demo </dev/null \
        >"$BATS_TEST_TMPDIR/sub.out" 2>"$BATS_TEST_TMPDIR/sub.err" ) || rc=$?
    [ "$rc" -eq 3 ]
    grep -q "subdirectory of the project root" "$BATS_TEST_TMPDIR/sub.err"
    [ ! -e "$MAIN/sub/dir/.rddf" ]
    [ "$(cd "$MAIN" && find .rddf -path .rddf/wt -prune -o -type f -print0 | sort -z | xargs -0 sha256sum)" = "$main_before" ]
}

@test "entry: 守卫先于交互与写入（拒绝时主仓 .rddf 无任何新增/变更）" {
    worktree_cwd::setup "$TMP" demo
    local before after
    before="$(cd "$MAIN" && find .rddf -path .rddf/wt -prune -o -type f -print0 | sort -z | xargs -0 sha256sum)"
    local rc=0
    worktree_cwd::run "$REPO_ROOT/skills/rdd-builder/scripts/phase0_approval.sh" demo || rc=$?
    [ "$rc" -eq 3 ]
    after="$(cd "$MAIN" && find .rddf -path .rddf/wt -prune -o -type f -print0 | sort -z | xargs -0 sha256sum)"
    [ "$before" = "$after" ]
}

@test "entry: 5 个入口在主仓子目录 => rc=3 + subdirectory token（AC-2 入口级）" {
    worktree_cwd::setup "$TMP" demo
    mkdir -p "$MAIN/sub/dir"
    local rel rc
    for rel in "${ENTRIES[@]}"; do
        rc=0
        ( cd "$MAIN/sub/dir" && env -u PROJECT_ROOT -u RDDF_PROJECT_ROOT \
            timeout "$WORKTREE_CWD_TIMEOUT" bash "$REPO_ROOT/$rel" demo </dev/null \
            >"$BATS_TEST_TMPDIR/sub_entry.out" 2>"$BATS_TEST_TMPDIR/sub_entry.err" ) || rc=$?
        [ "$rc" -eq 3 ] || { echo "$rel: rc=$rc (want 3)"; return 1; }
        grep -q "subdirectory of the project root" "$BATS_TEST_TMPDIR/sub_entry.err" \
            || { echo "$rel: missing subdirectory token"; return 1; }
    done
}

@test "shape: 守卫调用行早于 PROJECT_ROOT 默认化行（5 个入口）" {
    local rel f guard_line default_line
    for rel in "${ENTRIES[@]}"; do
        f="$REPO_ROOT/$rel"
        guard_line="$(grep -n 'guard_stage_script_cwd' "$f" | head -1 | cut -d: -f1)"
        default_line="$(grep -n 'PROJECT_ROOT="${PROJECT_ROOT:-' "$f" | head -1 | cut -d: -f1)"
        [ -n "$guard_line" ] || { echo "no guard call in $rel"; false; }
        [ -n "$default_line" ] || { echo "no defaulting line in $rel"; false; }
        [ "$guard_line" -lt "$default_line" ] \
            || { echo "guard after defaulting in $rel ($guard_line !< $default_line)"; false; }
    done
}
