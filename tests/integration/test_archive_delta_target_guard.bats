#!/usr/bin/env bats
# tests/integration/test_archive_delta_target_guard.bats
#
# MODIFIED/RENAMED 的 delta 目标 capability 必须已存在，否则 openspec archive
# 会以 "target spec does not exist; only ADDED requirements are allowed for new
# specs" 中止 —— 且那时 delta 已经 merge 进主 spec，改不回来了。
#
# 本 guard 的目标是**在 archive 之前**把这件事判出来（openspec 的目标解析 =
# delta 在 `specs/` 下的相对路径 ⇒ 守卫判的就是 openspec 真会写的那个文件）。
#
# 覆盖三面：
#   1. 共享实现 `archive_delta_target_check`（拒绝 / 放行 / ADDED 豁免）；
#   2. lightweight 归档路径（真实 phase3_archive.sh）⇒ exit 7 且不归档；
#   3. 三条归档路径的接线（tracked=false / tracked=true / lightweight）。

load test_helper

setup() {
    REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
    export REPO_ROOT
    TEST_TMP="$(mktemp -d)"
    TEST_TMP="$(cd "$TEST_TMP" && pwd -P)"
    export TEST_TMP
    cd "$TEST_TMP"
    git init -q -b master
    git config user.email "t@t.invalid"
    git config user.name tester

    mkdir -p .rddf/state/builder .rddf/plans openspec/changes/demo bin
    mkdir -p _lib
    ln -sfn "$REPO_ROOT/_lib/project_config.sh" _lib/project_config.sh

    printf '# demo\n\n## Acceptance\n\n- [ ] AC one\n' > openspec/changes/demo/proposal.md
    printf '## Tasks\n\n- [x] task one\n' > openspec/changes/demo/tasks.md
    printf '# plan\n' > .rddf/plans/demo.md

    # An openspec CLI stub that REALLY moves the files (so a successful archive
    # is observable as the change leaving openspec/changes/).
    cat > bin/openspec <<'SH'
#!/bin/sh
name="${2:-}"
dest="openspec/changes/archive/2026-01-01-${name}"
mkdir -p "$dest" "openspec/specs/${name}"
if [ -d "openspec/changes/${name}" ]; then
    for f in openspec/changes/"${name}"/*; do
        [ -e "$f" ] && mv "$f" "$dest/"
    done
    rmdir "openspec/changes/${name}" 2>/dev/null || true
fi
printf '# %s\n' "$name" > "openspec/specs/${name}/spec.md"
exit 0
SH
    chmod +x bin/openspec

    git add -A
    git commit -q -m fixture

    export PROJECT_ROOT="$TEST_TMP"
    export PATH="$TEST_TMP/bin:$PATH"
}

teardown() {
    cd /
    rm -rf "$TEST_TMP"
}

# ── helpers ────────────────────────────────────────────────────────────────

# A delta whose MODIFIED target capability does NOT exist.
_write_delta_missing_target() {
    mkdir -p openspec/changes/demo/specs/missing-cap
    cat > openspec/changes/demo/specs/missing-cap/spec.md <<'MD'
# missing-cap Specification
## MODIFIED Requirements
### Requirement: some-req
Body.
MD
}

# A delta whose MODIFIED target capability DOES exist.
_write_delta_existing_target() {
    mkdir -p openspec/changes/demo/specs/existing-cap openspec/specs/existing-cap
    printf '# existing-cap Specification\n## Requirements\n### Requirement: some-req\nBody.\n' \
        > openspec/specs/existing-cap/spec.md
    mkdir -p openspec/changes/demo/specs/existing-cap
    cat > openspec/changes/demo/specs/existing-cap/spec.md <<'MD'
# existing-cap Specification
## MODIFIED Requirements
### Requirement: some-req
Body.
MD
}

# An ADDED-only delta (a brand new capability ⇒ no main spec needed).
_write_delta_added_only() {
    mkdir -p openspec/changes/demo/specs/brand-new
    cat > openspec/changes/demo/specs/brand-new/spec.md <<'MD'
# brand-new Specification
## ADDED Requirements
### Requirement: some-req
Body.
MD
}

_run_guard() {
    run bash -c "source '$REPO_ROOT/_lib/archive.sh' && archive_delta_target_check '$TEST_TMP' demo"
}

# ── 1. the shared implementation ───────────────────────────────────────────

@test "guard: a MODIFIED delta whose target capability is missing is refused" {
    _write_delta_missing_target
    _run_guard
    [ "$status" -ne 0 ]
    [[ "$output" == *"missing-cap"* ]]
    [[ "$output" == *"target spec does not exist"* ]]
}

@test "guard: a MODIFIED delta whose target capability exists is allowed" {
    _write_delta_existing_target
    _run_guard
    [ "$status" -eq 0 ]
}

@test "guard: an ADDED-only delta needs no existing target" {
    _write_delta_added_only
    _run_guard
    [ "$status" -eq 0 ]
}

@test "guard: a change without any delta is allowed" {
    _run_guard
    [ "$status" -eq 0 ]
}

@test "guard: an already-archived change (no change dir left) is allowed" {
    # Idempotency: `openspec archive` MOVES the change dir into
    # openspec/changes/archive/ ⇒ a re-run of the closeout finds no change dir.
    # The guard must PASS there (nothing left to guard) — a hard failure here
    # would break every "re-run converges" path.
    rm -rf openspec/changes/demo
    _run_guard
    [ "$status" -eq 0 ]
}

# ── 2. the lightweight archive path (real phase3_archive.sh) ───────────────

_handoff_lightweight() {
    cat > .rddf/state/builder/demo.json <<'JSON'
{
  "schema": "builder-handoff-v1", "version": 1, "owner": "rdd-builder",
  "change_name": "demo", "current_phase": "phase-1",
  "execution_mode_decision": {"mode": "lightweight", "reason": "files=1<=2 AND tasks=1<=3"}
}
JSON
}

_commit_impl_on_branch() {
    local base
    base=$(git rev-parse master)
    git checkout -q -b openspec/demo master
    echo "impl" > impl.py
    git add impl.py
    git commit -q -m "feat(demo): implementation"
    git checkout -q master
    BASE_SHA="$base" python3 - <<'PY'
import json, os
p = ".rddf/state/builder/demo.json"
d = json.load(open(p))
d.setdefault("execution_mode_decision", {})["branch_base_sha"] = os.environ["BASE_SHA"]
json.dump(d, open(p, "w"), indent=2)
PY
}

_write_cache() {
    local sha="$1"
    mkdir -p .rddf/state/verifier
    SHA="$sha" python3 - <<'PY'
import json, os
json.dump({
    "schema_version": 2, "version": 2, "change": "demo",
    "codebase_commit": os.environ["SHA"],
    "verdict": [{"ac_id": "AC-1", "description": "a", "status": "pass",
                 "confidence": 0.9, "evidence": [], "reasoning": "fixture"}],
    "verification_state": "passed", "failed_acs": [],
}, open(".rddf/state/verifier/.ac-verdict-demo.json", "w"))
PY
}

@test "P3 lightweight: a delta targeting a missing capability refuses the archive (exit 7)" {
    _handoff_lightweight
    _commit_impl_on_branch
    _write_cache "$(git rev-parse openspec/demo)"
    _write_delta_missing_target

    run env PROJECT_ROOT="$TEST_TMP" SKIP_VERIFIER_CONTRACT=yes \
        bash "$REPO_ROOT/skills/rdd-builder/scripts/phase3_archive.sh" demo
    [ "$status" -eq 7 ]
    [[ "$output" == *"delta"* ]]

    # The change must NOT have been archived.
    [ -d openspec/changes/demo ]
    [ ! -d openspec/changes/archive/2026-01-01-demo ]
}

@test "P3 lightweight: a delta with an existing target capability still archives" {
    _handoff_lightweight
    _commit_impl_on_branch
    _write_cache "$(git rev-parse openspec/demo)"
    _write_delta_existing_target

    run env PROJECT_ROOT="$TEST_TMP" SKIP_VERIFIER_CONTRACT=yes \
        bash "$REPO_ROOT/skills/rdd-builder/scripts/phase3_archive.sh" demo
    [ "$status" -eq 0 ]
    [ -d openspec/changes/archive/2026-01-01-demo ]
}

# ── 3. wiring: every archive path runs the guard before `openspec archive` ─

@test "wiring: all four archive paths invoke the delta-target guard" {
    # tracked=false + tracked=true (both inside archive_change) + lightweight + rdd-quick.
    run grep -c 'archive_delta_target_check "' "$REPO_ROOT/_lib/archive.sh"
    [ "$output" -eq 2 ]

    run grep -c 'archive_delta_target_check "' "$REPO_ROOT/skills/rdd-builder/scripts/phase3_archive.sh"
    [ "$output" -eq 1 ]

    run grep -c 'archive_delta_target_check "' "$REPO_ROOT/_lib/quick_closeout.sh"
    [ "$output" -eq 1 ]
}

@test "wiring: the guard runs BEFORE the openspec archive call on every path" {
    # A guard that runs after the archive is useless — the delta is already
    # merged into the main spec by then.
    run python3 - "$REPO_ROOT" <<'PY'
import sys, pathlib
repo = pathlib.Path(sys.argv[1])
problems = []

for rel in ("_lib/archive.sh",
            "skills/rdd-builder/scripts/phase3_archive.sh",
            "_lib/quick_closeout.sh"):
    lines = (repo / rel).read_text(encoding="utf-8").splitlines()
    guard_at = []      # line numbers of guard calls
    archive_at = []    # line numbers of real `openspec archive` invocations
    for i, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line or line.startswith("#") or "echo " in line:
            continue
        if "archive_delta_target_check \"" in line:
            guard_at.append(i)
        if "openspec archive" in line:
            archive_at.append(i)

    # Every archive invocation must be preceded by a guard call in the same file.
    for a in archive_at:
        if not any(g < a for g in guard_at):
            problems.append(f"{rel}:{a}: openspec archive without a preceding guard")
    # And no guard may be an orphan (it must guard something).
    for g in guard_at:
        if not any(a > g for a in archive_at):
            problems.append(f"{rel}:{g}: guard call guards no archive invocation")

assert not problems, problems
print("ok")
PY
    [ "$status" -eq 0 ]
}
