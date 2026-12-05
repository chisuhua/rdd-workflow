#!/usr/bin/env bats
# tests/integration/test_archive_sibling_commit_semantics.bats
#
# fix-archive-sibling-commit-semantics：派生 change 的机读归属字段
# `siblings[].commit` 的语义与降级形态。
#
#   语义（2026-12-05 用户裁决）：= 该 change 的**实现分支 tip**
#         （与 ADR-0064 的 "implementation commit = openspec branch tip" 同一概念）
#   降级形态：拿不到 sha ⇒ **省略 `commit` 键**（不是 `commit: unknown`）
#
# ⚠ 本文件**不复制**那段实现：它从 `phase0_approval.sh` 里**抽取真实的 python 块**来跑
# ⇒ 断言打的是真代码（复制一份再测 = 测副本，恒绿）。

load ../test_helper

setup() {
    TEST_TMP=$(mktemp -d)
    mkdir -p "$TEST_TMP/.rddf/state/builder" "$TEST_TMP/.rddf/state/verifier"
    printf '{"version": 6, "updated_at": "2026-12-05T00:00:00+00:00", "current_phase": "phase-1", "changes": []}\n' \
        > "$TEST_TMP/.rddf/state/iteration.json"
}

teardown() {
    cd /
    rm -rf "$TEST_TMP"
}

# 从 phase0_approval.sh 抽出 SIBLING_CHANGES 的真实 python 块并执行。
_real_siblings() {
    SI="$1" CUR="$2" ROOT="$TEST_TMP" python3 - "$REPO_ROOT/skills/rdd-builder/scripts/phase0_approval.sh" <<'PY'
import os, re, subprocess, sys

script = open(sys.argv[1], encoding="utf-8").read()
# SIBLING_CHANGES=$(SI="..." ... python3 -c '<block>')
m = re.search(r"SIBLING_CHANGES=\$\(.*?python3 -c '(.*?)'\s*2>/dev/null", script, re.S)
assert m, "SIBLING_CHANGES block not found in phase0_approval.sh"
block = m.group(1)
r = subprocess.run([sys.executable, "-c", block], capture_output=True, text=True,
                   env=dict(os.environ))
print(r.stdout.strip())
sys.exit(r.returncode)
PY
}

_write_handoff() {
    printf '{"change_name": "%s", "improvement_name": "%s"}\n' "$1" "$2" \
        > "$TEST_TMP/.rddf/state/builder/$1.json"
}

_write_iteration_entry() {
    printf '{"version": 6, "updated_at": "2026-12-05T00:00:00+00:00", "current_phase": "phase-1", "changes": [{"name": "%s", "status": "%s", "archived_at": "%s", "implementation_commit_sha": "%s"}]}\n' \
        "$1" "$2" "$3" "$4" > "$TEST_TMP/.rddf/state/iteration.json"
}

@test "AC-1/AC-2: an archived sibling carries its implementation commit" {
    _write_handoff sibling-a shared-improvement
    _write_iteration_entry sibling-a archived 2026-12-03T00:00:00+00:00 "1111111111111111111111111111111111111111"
    run _real_siblings shared-improvement current-change
    [ "$status" -eq 0 ]
    [[ "$output" == *"sibling-a:2026-12-03:1111111111111111111111111111111111111111"* ]]
}

@test "AC-4 (降级形态): an archived sibling without the sha yields an empty commit segment" {
    _write_handoff sibling-b shared-improvement
    _write_iteration_entry sibling-b archived 2026-12-03T00:00:00+00:00 ""
    run _real_siblings shared-improvement current-change
    [ "$status" -eq 0 ]
    # 形态 = `name:archived_at:`（第三段为空）⇒ 渲染端据此省略 `commit` 键
    [[ "$output" == *"sibling-b:2026-12-03:"* ]]
    [[ "$output" != *"unknown"* ]]
}

@test "AC-4: a not-yet-archived sibling carries only its name" {
    _write_handoff sibling-c shared-improvement
    _write_iteration_entry sibling-c in_worktree "" ""
    run _real_siblings shared-improvement current-change
    [ "$status" -eq 0 ]
    [[ "$output" == *"sibling-c"* ]]
    [[ "$output" != *"sibling-c:"* ]]
}

@test "wiring: the sibling block reads implementation_commit_sha (not archive_commit_sha)" {
    run grep -c "implementation_commit_sha" "$REPO_ROOT/skills/rdd-builder/scripts/phase0_approval.sh"
    [ "$status" -eq 0 ]
    [ "$output" -ge 1 ]
    run grep -c 'c.get("archive_commit_sha")' "$REPO_ROOT/skills/rdd-builder/scripts/phase0_approval.sh"
    [ "$status" -ne 0 ]
}

@test "rendering: the proposal writer omits the commit key when the segment is empty" {
    # 渲染端（generate_full_proposal.py）已有的逻辑：第三段为空 ⇒ 不写 `commit` 键。
    run python3 -c "
import sys
sys.path.insert(0, '$REPO_ROOT')
import importlib.util
spec = importlib.util.spec_from_file_location('g', '$REPO_ROOT/skills/rdd-builder/scripts/generate_full_proposal.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
import re
src = open('$REPO_ROOT/skills/rdd-builder/scripts/generate_full_proposal.py', encoding='utf-8').read()
assert 'if len(parts) > 2 and parts[2]:' in src, '渲染端未按第三段是否为空决定 commit 键'
print('ok')
"
    [ "$status" -eq 0 ]
}

@test "AC-1/AC-4: the contract text states the semantics and the degradation shape (grep-able)" {
    run grep -c "implementation_commit_sha" "$REPO_ROOT/docs/adr/ADR-0065-p0-input-contract.md"
    [ "$status" -eq 0 ]
    [ "$output" -ge 1 ]
    run grep -c "实现分支 tip" "$REPO_ROOT/docs/adr/ADR-0065-p0-input-contract.md"
    [ "$status" -eq 0 ]
    [ "$output" -ge 1 ]
    run grep -c "省略" "$REPO_ROOT/docs/adr/ADR-0065-p0-input-contract.md"
    [ "$status" -eq 0 ]
    [ "$output" -ge 1 ]
}

@test "AC-5 (防回归): archive_commit_sha keeps its tracked=true meaning (the archive commit)" {
    # tracked=true 分支的既有语义**不动**：archive_commit_sha = 归档自动提交后的 HEAD。
    # 本稿只新增 implementation_commit_sha 字段，兄弟条目改读新字段。
    run grep -c 'archive_commit_sha=\$(git -C "\$main_root" rev-parse HEAD' \
        "$REPO_ROOT/_lib/archive.sh"
    [ "$status" -eq 0 ]
    [ "$output" -ge 1 ]
}
