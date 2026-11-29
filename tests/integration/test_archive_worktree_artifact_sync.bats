#!/usr/bin/env bats
# tests/integration/test_archive_worktree_artifact_sync.bats
#
# worktree 模式的归档一致性（面 B + 面 C）：
#   - 基线：P2 carry 时记录每个文件的 sha256（写进 builder handoff）
#   - 同步：归档前把 worktree 的 change artifacts 同步回主仓（权威副本 = worktree）
#   - 四格真值表：冲突 ⇒ fail-closed 并**指名到文件**
#   - 面 C：门随后读到的是最新 tasks.md（worktree 内勾完 tasks 不再被拒）
#   - delta 预检：场景名唯一性 + 目标 spec 备份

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

# 记录基线（模拟 P2 carry 之后）
_record_baseline() {
    bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && record_artifact_baseline '$TEST_TMP' demo '$TEST_TMP/wt'" >/dev/null
}

_sync() {
    bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && sync_worktree_artifacts '$TEST_TMP' '$TEST_TMP/wt' demo"
}

# ---------------------------------------------------------------------------
# 基线记录
# ---------------------------------------------------------------------------

@test "baseline: record_artifact_baseline records per-file sha256 into the handoff" {
    _record_baseline
    [ -f "$TEST_TMP/.rddf/state/builder/demo.json" ]
    run python3 -c "
import json
d = json.load(open('$TEST_TMP/.rddf/state/builder/demo.json'))
b = d.get('artifact_baseline') or {}
assert b, 'no artifact_baseline'
assert any(k.endswith('proposal.md') for k in b), b
assert all(len(v) == 64 for v in b.values()), b
"
    [ "$status" -eq 0 ]
}

# ---------------------------------------------------------------------------
# 四格真值表
# ---------------------------------------------------------------------------

@test "sync: worktree changed + main unchanged => main overwritten" {
    _record_baseline
    printf 'changed\n' >> "$TEST_TMP/wt/openspec/changes/demo/proposal.md"
    run _sync
    [ "$status" -eq 0 ]
    grep -q 'changed' "$TEST_TMP/openspec/changes/demo/proposal.md"
}

@test "sync: main changed + worktree unchanged => refuse naming the file" {
    _record_baseline
    printf 'third-party\n' >> "$TEST_TMP/openspec/changes/demo/proposal.md"
    run _sync
    [ "$status" -ne 0 ]
    [[ "$output" == *"proposal.md"* ]]
}

@test "sync: both changed => refuse naming the file" {
    _record_baseline
    printf 'a\n' >> "$TEST_TMP/openspec/changes/demo/proposal.md"
    printf 'b\n' >> "$TEST_TMP/wt/openspec/changes/demo/proposal.md"
    run _sync
    [ "$status" -ne 0 ]
    [[ "$output" == *"proposal.md"* ]]
}

@test "sync: file deleted in the worktree => main copy deleted (deletion semantics)" {
    _record_baseline
    rm "$TEST_TMP/wt/openspec/changes/demo/tasks.md"
    run _sync
    [ "$status" -eq 0 ]
    [ ! -f "$TEST_TMP/openspec/changes/demo/tasks.md" ]
}

@test "sync: nothing changed => main copy untouched" {
    _record_baseline
    local before after
    before="$(sha256sum "$TEST_TMP/openspec/changes/demo/proposal.md" | awk '{print $1}')"
    run _sync
    [ "$status" -eq 0 ]
    after="$(sha256sum "$TEST_TMP/openspec/changes/demo/proposal.md" | awk '{print $1}')"
    [ "$before" = "$after" ]
}

@test "sync: no baseline => worktree wins (overwrite) with a visible warning" {
    # 无基线 ⇒ 无法做冲突检测，但**不静默跳过**：按 D-1（worktree 是权威副本）覆盖主仓。
    printf 'worktree-new\n' >> "$TEST_TMP/wt/openspec/changes/demo/proposal.md"
    run _sync
    [ "$status" -eq 0 ]
    [[ "$output" == *"基线"* ]]
    grep -q 'worktree-new' "$TEST_TMP/openspec/changes/demo/proposal.md"
}

@test "sync: worktree change dir missing => fail closed (no bulk delete of main artifacts)" {
    _record_baseline
    rm -rf "$TEST_TMP/wt/openspec/changes/demo"
    run _sync
    [ "$status" -ne 0 ]
    # 主仓的 artifacts 必须**还在**（不能被批量删除）
    [ -f "$TEST_TMP/openspec/changes/demo/proposal.md" ]
    [ -f "$TEST_TMP/openspec/changes/demo/tasks.md" ]
}

# ---------------------------------------------------------------------------
# 面 C：门读到最新 tasks.md
# ---------------------------------------------------------------------------

@test "面C: tasks checked in the worktree are visible in the main copy after sync" {
    _record_baseline
    printf '## Tasks\n\n- [x] task one\n' > "$TEST_TMP/wt/openspec/changes/demo/tasks.md"
    run _sync
    [ "$status" -eq 0 ]
    grep -q '\[x\]' "$TEST_TMP/openspec/changes/demo/tasks.md"
}

# ---------------------------------------------------------------------------
# delta 预检：场景唯一性 + 备份
# ---------------------------------------------------------------------------

@test "preflight: a delta with a duplicated scenario name is refused and named" {
    mkdir -p "$TEST_TMP/openspec/changes/demo/specs/cap"
    cat > "$TEST_TMP/openspec/changes/demo/specs/cap/spec.md" <<'MD'
## MODIFIED Requirements

### Requirement: some-req

body

#### Scenario: dup

- **WHEN** a
- **THEN** b

#### Scenario: dup

- **WHEN** c
- **THEN** d
MD
    run bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && archive_spec_preflight '$TEST_TMP' demo"
    [ "$status" -ne 0 ]
    [[ "$output" == *"dup"* ]]
}

@test "preflight: the legal replacement form (one same-named scenario) is NOT refused" {
    # 合法形态：delta 里**只有一条**该名字的场景（替换主 spec 的同名场景）⇒ 不该被拒。
    mkdir -p "$TEST_TMP/openspec/changes/demo/specs/cap" "$TEST_TMP/openspec/specs/cap"
    printf '# cap spec\n\n### Requirement: some-req\n\nbody\n\n#### Scenario: keep\n\n- **WHEN** a\n- **THEN** b\n' \
        > "$TEST_TMP/openspec/specs/cap/spec.md"
    printf '## MODIFIED Requirements\n\n### Requirement: some-req\n\nnew body\n\n#### Scenario: keep\n\n- **WHEN** c\n- **THEN** d\n' \
        > "$TEST_TMP/openspec/changes/demo/specs/cap/spec.md"
    run bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && archive_spec_preflight '$TEST_TMP' demo"
    [ "$status" -eq 0 ]
}

@test "wiring: the tracked=false branch syncs the artifacts BEFORE the gate reads them" {
    # 顺序即语义：同步在前 ⇒ 门随后读到的是最新 tasks.md（面 C）。
    run python3 -c "
from pathlib import Path
t = Path('$REPO_ROOT/_lib/archive.sh').read_text(encoding='utf-8')
i_sync = t.index('sync_worktree_artifacts \"\$main_root\"')
i_gate = t.index('archive_gate_check \"\$name\" \"\$main_root\"')
assert i_sync < i_gate, (i_sync, i_gate)
"
    [ "$status" -eq 0 ]
}

@test "preflight: the target spec is backed up before the delta is applied" {
    mkdir -p "$TEST_TMP/openspec/specs/cap" "$TEST_TMP/openspec/changes/demo/specs/cap"
    printf '# cap spec\n' > "$TEST_TMP/openspec/specs/cap/spec.md"
    printf '## ADDED Requirements\n\n### Requirement: r\n\nbody\n\n#### Scenario: s\n\n- **WHEN** a\n- **THEN** b\n' \
        > "$TEST_TMP/openspec/changes/demo/specs/cap/spec.md"
    run bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && archive_spec_preflight '$TEST_TMP' demo"
    [ "$status" -eq 0 ]
    [ -f "$TEST_TMP/.rddf/state/spec-backup/demo/cap/spec.md" ]
    grep -q 'cap spec' "$TEST_TMP/.rddf/state/spec-backup/demo/cap/spec.md"

    # AC5 的「可还原」：模拟归档把 spec 改掉，再用备份还原 ⇒ 归档前的原文必须回来。
    printf '# cap spec REWRITTEN BY ARCHIVE\n' > "$TEST_TMP/openspec/specs/cap/spec.md"
    cp "$TEST_TMP/.rddf/state/spec-backup/demo/cap/spec.md" "$TEST_TMP/openspec/specs/cap/spec.md"
    run grep -q '^# cap spec$' "$TEST_TMP/openspec/specs/cap/spec.md"
    [ "$status" -eq 0 ]
    run grep -q 'REWRITTEN' "$TEST_TMP/openspec/specs/cap/spec.md"
    [ "$status" -ne 0 ]
}

# ---------------------------------------------------------------------------
# preflight：ADDED 形态的同名 requirement + 「validate 抓不到」的 pin
# ---------------------------------------------------------------------------

@test "preflight: an ADDED requirement that already exists in the target capability is refused" {
    mkdir -p "$TEST_TMP/openspec/specs/cap" "$TEST_TMP/openspec/changes/demo/specs/cap"
    printf '# cap spec\n\n### Requirement: exists-req\n\nbody\n\n#### Scenario: s\n\n- **WHEN** a\n- **THEN** b\n' \
        > "$TEST_TMP/openspec/specs/cap/spec.md"
    printf '## ADDED Requirements\n\n### Requirement: exists-req\n\nnew body\n\n#### Scenario: s2\n\n- **WHEN** c\n- **THEN** d\n' \
        > "$TEST_TMP/openspec/changes/demo/specs/cap/spec.md"
    run bash -c "cd '$TEST_TMP' && source '$REPO_ROOT/_lib/archive.sh' && archive_spec_preflight '$TEST_TMP' demo"
    [ "$status" -ne 0 ]
    [[ "$output" == *"exists-req"* ]]
}

@test "pin: openspec validate does NOT report a duplicated scenario name (the local guard is necessary)" {
    # pin 住「validate 抓不到」这个前提：若将来 validate 能抓，本用例会红 ⇒ 提醒重新评估守卫的必要性。
    local proj="$TEST_TMP/proj"
    mkdir -p "$proj/openspec/specs/cap"
    printf '# cap Specification\n\n## Purpose\nprobe purpose long enough to not trigger the placeholder warning here.\n\n## Requirements\n\n### Requirement: r\n\nbody\n\n#### Scenario: dup\n\n- **WHEN** a\n- **THEN** b\n\n#### Scenario: dup\n\n- **WHEN** c\n- **THEN** d\n' \
        > "$proj/openspec/specs/cap/spec.md"
    run python3 -c "
import json, subprocess
p = subprocess.run(['openspec','validate','--all','--json'], cwd='$proj', capture_output=True, text=True)
d = json.loads(p.stdout)
msgs = [i.get('message','') for it in d.get('items',[]) for i in it.get('issues',[])]
dup = [m for m in msgs if 'dup' in m or 'duplicate' in m.lower()]
assert not dup, dup
"
    [ "$status" -eq 0 ]
}

@test "wiring: every openspec archive call site is preceded by a preflight CALL" {
    # 判据必须匹配**调用点**（`archive_spec_preflight "` 带引号）而不是函数**定义**
    # （`archive_spec_preflight() {`）—— 命中定义会让断言恒真（空断言），证明不了顺序。
    run python3 -c '
import re, sys
from pathlib import Path

call = re.compile(r"archive_spec_preflight\s+\"")
archive = re.compile(r"openspec archive\s+\"\$")

def check(path, min_calls):
    text = Path(path).read_text(encoding="utf-8")
    lines = text.splitlines()
    calls = len(call.findall(text))
    assert calls >= min_calls, (path, "preflight calls", calls)
    found = [i for i, ln in enumerate(lines) if archive.search(ln)]
    assert found, (path, "no openspec archive call site")
    # 判据：**每两处归档调用之间**（或第一处之前）必须各出现一次 preflight 调用
    # —— 不用固定行窗口：两个分支相距不足 60 行时，一处调用会同时「覆盖」两处归档（假通过）。
    prev = 0
    for idx in found:
        window = lines[prev:idx]
        assert any(call.search(w) for w in window), (
            path, "archive call at line", idx + 1, "has no preflight call since the previous archive call"
        )
        prev = idx
    return calls, len(found)

root = Path(sys.argv[1])
print("archive.sh:", check(root / "_lib" / "archive.sh", 2))
print("phase3:", check(root / "skills" / "rdd-builder" / "scripts" / "phase3_archive.sh", 1))
' "$REPO_ROOT"
    [ "$status" -eq 0 ]
}

# ---------------------------------------------------------------------------
# AC1 端到端：worktree 内改 delta ⇒ 归档后主 spec 只留下新 THEN（不是「同步了」这种代理断言）
# ---------------------------------------------------------------------------

@test "end to end: the worktree's delta is the one applied (1 scenario, new THEN)" {
    local main_spec="$TEST_TMP/openspec/specs/cap/spec.md"
    local wt_delta="$TEST_TMP/wt/openspec/changes/demo/specs/cap/spec.md"
    local main_delta="$TEST_TMP/openspec/changes/demo/specs/cap/spec.md"
    mkdir -p "$(dirname "$main_spec")" "$(dirname "$main_delta")" "$(dirname "$wt_delta")"

    printf '# cap Specification\n\n## Purpose\nProbe capability for the archive sync end-to-end test, long enough to avoid a placeholder warning.\n\n## Requirements\n\n### Requirement: r\n\nbody of r\n\n#### Scenario: s\n\n- **WHEN** old when\n- **THEN** old then\n' > "$main_spec"
    printf '## MODIFIED Requirements\n\n### Requirement: r\n\nbody of r\n\n#### Scenario: s\n\n- **WHEN** old when\n- **THEN** old then\n' > "$main_delta"
    cp "$main_delta" "$wt_delta"

    # 基线必须在两侧一致时记录（P2 carry 之后的状态）；随后**只有 worktree** 被改。
    _record_baseline
    printf '## MODIFIED Requirements\n\n### Requirement: r\n\nbody of r\n\n#### Scenario: s\n\n- **WHEN** old when\n- **THEN** new then\n' > "$wt_delta"

    run _sync
    [ "$status" -eq 0 ]

    cd "$TEST_TMP"
    run openspec archive demo --yes
    [ "$status" -eq 0 ]

    # 注意：python 代码里含 `$(...)` 形态的正则 ⇒ 必须用单引号（双引号会触发 bash 命令替换）。
    run python3 -c '
import re, sys
text = open(sys.argv[1], encoding="utf-8").read()
scen = re.findall(r"^#### Scenario: s\s*$(.*?)(?=^#### Scenario:|^### Requirement:|\Z)", text, re.M | re.S)
assert len(scen) == 1, ("expected exactly 1 scenario named s", len(scen))
assert "new then" in scen[0], ("the applied scenario must carry the worktree THEN", scen[0])
assert "old then" not in scen[0], ("the stale main-repo THEN must be gone", scen[0])
' "$main_spec"
    [ "$status" -eq 0 ]
}
