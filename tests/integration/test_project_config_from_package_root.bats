#!/usr/bin/env bats
# tests/integration/test_project_config_from_package_root.bats
#
# fix-openspec-tracked-config-from-package-root:
# 6 个 `.rddf/project.yaml` 读取点必须从**包根**定位 project_config.sh，
# 并把 PROJECT_ROOT 固定到实际目标根 —— 目标项目根没有 `_lib/` 时配置仍生效。
#
# 判据：目标项目 `proj` 显式**不放** `_lib/`（负前置），yaml 里 openspec_tracked=false /
# adr.pattern 非默认；修复前配置被静默忽略 ⇒ RED。

load ../test_helper

setup() {
    unset PROJECT_ROOT STATE_ROOT RDDF_PROJECT_ROOT RDD_SHIP_PARALLEL SPEC_WORKFLOW_ADR_PATTERN

    TMP="$(mktemp -d "${BATS_TMPDIR:-${TMPDIR:-/tmp}}/projcfg.XXXXXX")"
    PROJ="$TMP/proj"
    mkdir -p "$PROJ/.rddf"
    git -C "$PROJ" init -q -b main
    git -C "$PROJ" config user.email t@t
    git -C "$PROJ" config user.name t

    cat > "$PROJ/.rddf/project.yaml" <<'YAML'
git:
  openspec_tracked: false
adr:
  pattern: "CUSTOM-*.md"
YAML
    printf 'openspec/changes/\n' > "$PROJ/.gitignore"

    # 负前置：目标项目根没有 _lib/（spoke / 全局安装场景）
    [ ! -f "$PROJ/_lib/project_config.sh" ]
    [ ! -d "$PROJ/_lib" ]
}

teardown() {
    rm -rf "$TMP"
}

# --- AC-1 / AC-4: env_checks._check_gitignore 按 yaml 生效 -------------------

@test "AC-1: env_checks reads openspec_tracked from package-root helper" {
    run bash -c "cd '$PROJ' && source '$REPO_ROOT/_lib/env_checks.sh' && _check_gitignore && echo PROTECTED=\$_GITIGNORE_PROTECTED"
    [[ "$output" == *"PROTECTED=yes"* ]]
    [[ "$output" != *"反向不一致"* ]]
}

@test "AC-1: env_checks reads string \"false\" as well as YAML bool false" {
    printf 'git:\n  openspec_tracked: "false"\n' > "$PROJ/.rddf/project.yaml"
    run bash -c "cd '$PROJ' && source '$REPO_ROOT/_lib/env_checks.sh' && _check_gitignore && echo PROTECTED=\$_GITIGNORE_PROTECTED"
    [[ "$output" == *"PROTECTED=yes"* ]]
    [[ "$output" != *"反向不一致"* ]]
}

@test "AC-1: env_checks default stays true when yaml is absent" {
    rm -f "$PROJ/.rddf/project.yaml"
    printf 'openspec/\n' > "$PROJ/.gitignore"
    run bash -c "cd '$PROJ' && source '$REPO_ROOT/_lib/env_checks.sh' && _check_gitignore && echo PROTECTED=\$_GITIGNORE_PROTECTED"
    [[ "$output" == *"PROTECTED=no"* ]]
    [[ "$output" == *"反向不一致"* ]]
}

# --- AC-1: ship_execution_mode.parse_wave_mode 按 yaml 生效 -------------------

@test "AC-1: ship parse_wave_mode treats openspec_tracked=false as serial" {
    source "$REPO_ROOT/_lib/ship_execution_mode.sh"
    PROJECT_ROOT="$PROJ" RDD_SHIP_PARALLEL=yes run parse_wave_mode
    [ "$output" = "serial" ]
}

# --- AC-1: discover-arch-artifacts.discover_adr_pattern 读 adr.pattern -------

@test "AC-1: discover_adr_pattern reads adr.pattern from package-root helper" {
    source "$REPO_ROOT/_lib/discover-arch-artifacts.sh"
    PROJECT_ROOT="$PROJ" run discover_adr_pattern
    [ "$output" = "CUSTOM-*.md" ]
}

# --- AC-1 / AC-2: archive.sh commit_archive_moves 读 main_root 的配置 ---------

@test "AC-1: commit_archive_moves skips when target project has no _lib/" {
    mkdir -p "$PROJ/openspec/changes/archive/x"
    printf 'x\n' > "$PROJ/openspec/changes/archive/x/spec.md"
    git -C "$PROJ" add .gitignore .rddf/project.yaml
    git -C "$PROJ" commit -q -m init
    before="$(git -C "$PROJ" rev-parse HEAD)"

    source "$REPO_ROOT/_lib/archive.sh"
    cd "$PROJ"
    run commit_archive_moves demo "$PROJ"
    [[ "$output" == *"SKIPPED (git.openspec_tracked=false)"* ]]
    [ "$(git -C "$PROJ" rev-parse HEAD)" = "$before" ]
}

@test "AC-2: PROJECT_ROOT pinning — reads main_root yaml, not cwd/other root" {
    OTHER="$TMP/other"
    mkdir -p "$OTHER/.rddf"
    printf 'git:\n  openspec_tracked: true\n' > "$OTHER/.rddf/project.yaml"
    mkdir -p "$PROJ/openspec/changes/archive/x"
    printf 'x\n' > "$PROJ/openspec/changes/archive/x/spec.md"
    git -C "$PROJ" add .gitignore .rddf/project.yaml
    git -C "$PROJ" commit -q -m init
    before="$(git -C "$PROJ" rev-parse HEAD)"

    source "$REPO_ROOT/_lib/archive.sh"
    cd "$TMP"
    PROJECT_ROOT="$OTHER" run bash -c "
        source '$REPO_ROOT/_lib/archive.sh'
        commit_archive_moves demo '$PROJ'
    "
    [[ "$output" == *"SKIPPED (git.openspec_tracked=false)"* ]]
    [ "$(git -C "$PROJ" rev-parse HEAD)" = "$before" ]
}

# --- AC-3: 6 点位 source 级断言 --------------------------------------------

@test "AC-3: all 6 project.yaml read points locate helper from package root" {
    local files=(
        _lib/env_checks.sh
        _lib/ship_execution_mode.sh
        _lib/archive.sh
        _lib/discover-arch-artifacts.sh
        skills/rdd-builder/scripts/phase3_archive.sh
    )
    for f in "${files[@]}"; do
        grep -q 'project_config.sh' "$REPO_ROOT/$f" || { echo "missing helper ref: $f"; return 1; }
    done
    # 目标项目根的 _lib 守卫不得再出现
    for pat in '\$project_root/_lib/project_config\.sh' '\$main_root/_lib/project_config\.sh' \
               '\$PROJECT_ROOT/_lib/project_config\.sh' '\$\{PROJECT_ROOT:-\.\}/_lib/project_config\.sh'; do
        if grep -rnE "$pat" "$REPO_ROOT/_lib" "$REPO_ROOT/skills/rdd-builder/scripts"; then
            echo "target-root _lib guard remains: $pat"; return 1
        fi
    done
}
