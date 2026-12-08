#!/usr/bin/env bats
# tests/integration/test_arch_submodule_paths.bats
#
# align-arch-state-root-diagnostics（段 B）：submodule 三条实际路径 + planner 读路径。
#
# 判据 = ADR-0066 Decision 4/5（均为「钉死实际落点」，不是统一语义）：
#   - submodule 内跑 arch ⇒ `.arch-handoff.json` 落 **submodule 自身根**
#     （`_resolve_project_root` 在 submodule 里走 `--show-toplevel`）
#   - `sessions.json` 用 `PROJECT_ROOT`（= `--show-toplevel`）⇒ 同样落 submodule 根
#   - 治理 `ledger.jsonl` 用 `_rddf_resolve_state_root`（superproject）⇒ 落 superproject
#   - planner 读 handoff 必须经 canonical 根（linked worktree 下 cwd 相对路径读空）
#
# submodule 用例是**环境门控**：本机无法创建 file:// submodule 时 skip，且理由写清。

load ../test_helper

ENTRY_SOURCE="$REPO_ROOT/skills/rdd-arch/scripts/write_arch_handoff.sh"
HOOKS_SOURCE="$REPO_ROOT/skills/rddf-session/scripts/rddf_session_hooks.sh"

setup() {
    TMP="$(mktemp -d "${BATS_TMPDIR:-${TMPDIR:-/tmp}}/archsub.XXXXXX")"
    SUPER="$TMP/super"
    SUBSRC="$TMP/subsrc"
    SUB="$SUPER/docs/sub"
    SUBMODULE_OK=0

    # 源仓库（被添加为 submodule）
    git init -q -b main "$SUBSRC"
    git -C "$SUBSRC" config user.email t@t.invalid
    git -C "$SUBSRC" config user.name t
    printf 'demo\n' >"$SUBSRC/README.md"
    git -C "$SUBSRC" add -A
    git -C "$SUBSRC" commit -q -m init

    # superproject
    git init -q -b main "$SUPER"
    git -C "$SUPER" config user.email t@t.invalid
    git -C "$SUPER" config user.name t
    printf 'super\n' >"$SUPER/README.md"
    git -C "$SUPER" add -A
    git -C "$SUPER" commit -q -m init

    # 现代 git 默认禁止 file:// submodule ⇒ 显式放开；失败则门控 skip
    if git -C "$SUPER" -c protocol.file.allow=always submodule add -q "$SUBSRC" docs/sub \
        >"$TMP/submodule.out" 2>&1; then
        git -C "$SUPER" commit -q -m add-sub
        SUBMODULE_OK=1
        mkdir -p "$SUB/docs/adr" "$SUB/docs/architecture"
        printf '# ADR-9902 demo\n\n> **Status**: Accepted\n> **Date**: 2026-12-08\n\n## Context\n\nx\n\n## Decision\n\ny\n\n## Consequences\n\nz\n' \
            >"$SUB/docs/adr/ADR-9902-demo.md"
        printf '## Phase 1\n\n- see ADR-9902\n' >"$SUB/roadmap.md"
    fi
}

teardown() {
    [ -n "${TMP:-}" ] && [ -d "$TMP" ] && rm -rf "$TMP"
}

_require_submodule() {
    [ "$SUBMODULE_OK" -eq 1 ] \
        || skip "本机无法创建 file:// submodule：$(tail -1 "$TMP/submodule.out" 2>/dev/null)"
}

@test "self-check: fixture 是真实 submodule" {
    _require_submodule
    [ "$(git -C "$SUB" rev-parse --show-superproject-working-tree)" = "$(cd "$SUPER" && pwd -P)" ]
}

@test "submodule: arch handoff 落 submodule 自身根，不落 superproject" {
    _require_submodule
    local rc=0
    ( cd "$SUB" && env -u PROJECT_ROOT -u STATE_ROOT -u RDDF_PROJECT_ROOT \
        bash -c 'source "$1"; write_arch_handoff' _ "$ENTRY_SOURCE" ) \
        >"$TMP/entry.out" 2>&1 || rc=$?
    [ "$rc" -eq 0 ] || { echo "rc=$rc"; cat "$TMP/entry.out"; false; }

    [ -f "$SUB/.rddf/state/.arch-handoff.json" ]
    [ ! -e "$SUPER/.rddf/state/.arch-handoff.json" ]
    run python3 -c "
import json,sys,os
d=json.load(open('$SUB/.rddf/state/.arch-handoff.json'))
print(os.path.realpath(d['artifact_root']))
print(d.get('adr_fingerprint') or '')
"
    [ "$status" -eq 0 ]
    [ "${lines[0]}" = "$(cd "$SUB" && pwd -P)" ]
    [ -n "${lines[1]}" ]
}

@test "submodule: sessions.json 落 submodule 根，ledger 解析到 superproject" {
    _require_submodule
    local rc=0
    ( cd "$SUB" && env -u PROJECT_ROOT -u STATE_ROOT -u RDDF_PROJECT_ROOT \
        PYTHONPATH="$REPO_ROOT:$REPO_ROOT/skills${PYTHONPATH:+:$PYTHONPATH}" \
        bash -c '
            source "$1"
            export OWNER_SOURCE=test
            rddf_session_hook_entry stage_arch "submodule paths" "subj" "outcome" >/dev/null
            _rddf_resolve_state_root
        ' _ "$HOOKS_SOURCE" ) >"$TMP/session.out" 2>&1 || rc=$?
    [ "$rc" -eq 0 ] || { echo "rc=$rc"; cat "$TMP/session.out"; false; }

    [ -f "$SUB/.rddf/state/sessions.json" ]
    [ ! -e "$SUPER/.rddf/state/sessions.json" ]
    # ledger 路径 = <state_root>/.rddf/state/ledger.jsonl；submodule 下 state_root 是 superproject
    [ "$(tail -1 "$TMP/session.out")" = "$(cd "$SUPER" && pwd -P)" ]
}

@test "planner 读路径：linked worktree 下经 canonical 根读到 handoff，cwd 相对路径读空" {
    local wt="$TMP/persistent-wt"
    git -C "$SUPER" worktree add -q -b feature-read "$wt" main
    mkdir -p "$SUPER/.rddf/state"
    printf '{"version": 3, "current_phase": "phase-1", "arch_complete_at": "2026-12-08T00:00:00+00:00", "artifact_root": "%s"}\n' \
        "$SUPER" >"$SUPER/.rddf/state/.arch-handoff.json"

    # cwd 相对路径（修复前的写法）⇒ 读空
    run bash -c "cd '$wt' && python3 -m _lib.cli arch handoff"
    [ "$status" -eq 0 ]
    # 默认 --project-root . ⇒ 读的是 worktree 自己（无 handoff）；stderr 会提示 canonical 根
    [[ "$output" == *"No .arch-handoff.json yet."* ]]

    # SKILL 规定写法：resolver 取 canonical 根
    run bash -c "
        cd '$wt'
        export PYTHONPATH='$REPO_ROOT:$REPO_ROOT/skills'
        source '$REPO_ROOT/skills/_lib/orchestrator_entry.sh'
        python3 -m _lib.cli arch handoff --project-root \"\$(_resolve_project_root)\"
    "
    [ "$status" -eq 0 ]
    [[ "$output" == *'"arch_complete_at"'* ]]
    [[ "$output" == *"$SUPER"* ]]
}
