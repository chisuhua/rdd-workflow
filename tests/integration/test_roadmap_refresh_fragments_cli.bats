#!/usr/bin/env bats
# tests/integration/test_roadmap_refresh_fragments_cli.bats
#
# fix-roadmap-reindex-fix-hint:
# - `rddf roadmap refresh-fragments`（及 `--refresh-fragments`）必须真实存在；
# - 4 处 roadmap fix_hint 不得再指向不存在的 `rddf roadmap --reindex` /
#   `add-feature (re-fragment-index)`；
# - 回环：照 hint 跑 `rddf roadmap refresh-fragments` 能把 AUTO-INDEX drift 修好。

load ../test_helper

setup() {
    TMP="$(mktemp -d "${BATS_TMPDIR:-${TMPDIR:-/tmp}}/rmrefresh.XXXXXX")"
}

teardown() {
    rm -rf "$TMP"
}

_rddf_roadmap() {
    PYTHONPATH="$REPO_ROOT${PYTHONPATH:+:$PYTHONPATH}" \
        python3 "$REPO_ROOT/_lib/cli/roadmap_cmd.py" "$@"
}

@test "AC-1: roadmap --help lists refresh-fragments" {
    cd "$REPO_ROOT"
    PROJECT_ROOT="$REPO_ROOT" run _rddf_roadmap --help
    [ "$status" -eq 0 ]
    [[ "$output" == *"refresh-fragments"* ]]
}

@test "AC-1: roadmap refresh-fragments --help exits 0" {
    cd "$REPO_ROOT"
    PROJECT_ROOT="$REPO_ROOT" run _rddf_roadmap refresh-fragments --help
    [ "$status" -eq 0 ]
    [[ "$output" == *"refresh-fragments"* ]]
}

@test "AC-1: roadmap --refresh-fragments --help exits 0 (top-level flag)" {
    cd "$REPO_ROOT"
    PROJECT_ROOT="$REPO_ROOT" run _rddf_roadmap --refresh-fragments --help
    [ "$status" -eq 0 ]
    [[ "$output" == *"refresh-fragments"* ]]
}

@test "AC-2: four roadmap fix_hints point at rddf roadmap refresh-fragments" {
    local f
    for f in \
        skills/rdd-doctor/scripts/checks/roadmap_feature_check.py \
        skills/rdd-doctor/scripts/checks/roadmap_phases_check.py \
        _lib/roadmap_md_integrity.py; do
        grep -q "rddf roadmap refresh-fragments" "$REPO_ROOT/$f" \
            || { echo "missing refreshed hint in $f"; return 1; }
    done
    # 4 条具体 hint 数（feature×2 + phases×1 + integrity×1）
    n=$(grep -c "rddf roadmap refresh-fragments" "$REPO_ROOT/skills/rdd-doctor/scripts/checks/roadmap_feature_check.py")
    [ "$n" -ge 2 ]
    grep -q 'rddf roadmap --reindex' "$REPO_ROOT/skills/rdd-doctor/scripts/checks/roadmap_feature_check.py" && return 1 || true
    grep -q 'rddf roadmap --reindex' "$REPO_ROOT/skills/rdd-doctor/scripts/checks/roadmap_phases_check.py" && return 1 || true
    grep -q 'rddf roadmap --reindex' "$REPO_ROOT/_lib/roadmap_md_integrity.py" && return 1 || true
    grep -q 're-fragment-index' "$REPO_ROOT/skills/rdd-doctor/scripts/checks/roadmap_feature_check.py" && return 1 || true
}

@test "AC-3: no rddf roadmap --reindex left in _lib or doctor checks" {
    run grep -rn 'rddf roadmap --reindex' "$REPO_ROOT/_lib" "$REPO_ROOT/skills/rdd-doctor/scripts/checks"
    [ "$status" -ne 0 ]
}

@test "AC-4: loop-back — refresh-fragments repairs AUTO-INDEX drift" {
    PROJ="$TMP/proj"
    mkdir -p "$PROJ/.rddf/roadmap/features" "$PROJ/.rddf/roadmap/phases"
    cat > "$PROJ/.rddf/roadmap/features/feat-x.md" <<'EOF'
---
id: feat-x
kind: feature
status: done
phase_refs: [phase-1]
主题: test theme
---

body
EOF
    cat > "$PROJ/.rddf/roadmap/phases/phase-1.md" <<'EOF'
---
id: phase-1
kind: phase
status: active
phase_refs: []
主题: phase-1
---

body
EOF
    cat > "$PROJ/.rddf/roadmap.md" <<'EOF'
# Roadmap

<!-- AUTO-INDEX -->

## Fragment Index (auto-generated)

### Phases

### Features
EOF

    # 修复前：两个 check 都报 index drift
    PYTHONPATH="$REPO_ROOT" python3 - "$PROJ" "$REPO_ROOT/skills/rdd-doctor/scripts" <<'PY' || { echo "fixture not drifted"; false; }
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1])))
sys.path.insert(0, sys.argv[2])
from checks import roadmap_feature_check, roadmap_phases_check
p = Path(sys.argv[1])
f1 = roadmap_feature_check.run(project_root=p)
f2 = roadmap_phases_check.run(project_root=p)
assert any(f.category == "roadmap-feature.roadmap-index-drift" for f in f1), f1
assert any(f.category == "roadmap-phases.index-drift" for f in f2), f2
PY

    # 照 hint 跑真实命令
    cd "$PROJ"
    PROJECT_ROOT="$PROJ" RDDF_PROJECT_ROOT="$PROJ" run _rddf_roadmap refresh-fragments
    [ "$status" -eq 0 ]

    # 修复后：index-drift findings 为空
    PYTHONPATH="$REPO_ROOT" python3 - "$PROJ" "$REPO_ROOT/skills/rdd-doctor/scripts" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1])))
sys.path.insert(0, sys.argv[2])
from checks import roadmap_feature_check, roadmap_phases_check
p = Path(sys.argv[1])
assert not [f for f in roadmap_feature_check.run(project_root=p)
            if f.category == "roadmap-feature.roadmap-index-drift"], "feature drift remains"
assert not [f for f in roadmap_phases_check.run(project_root=p)
            if f.category == "roadmap-phases.index-drift"], "phase drift remains"
PY
}
