#!/usr/bin/env bats
# tests/integration/test_add_skill_onboarding.bats
# add-skill-onboarding: 注册清单同步器（sync_skill_manifest.py）+ first-use 验证器
# （verify_onboarding.sh）。全部用例跑在 mktemp fixture 上 —— 零共享状态写入。

load '../test_helper'

setup() {
    PROJECT_ROOT="$(git rev-parse --show-toplevel)"
    SYNC="$PROJECT_ROOT/skills/add-skill-onboarding/scripts/sync_skill_manifest.py"
    VERIFY="$PROJECT_ROOT/skills/add-skill-onboarding/scripts/verify_onboarding.sh"

    FIX="$(mktemp -d "$BATS_TEST_TMPDIR/manifest.XXXXXX")"

    # write_skill <name> <desc>：写一份**完整合规**的 SKILL.md（frontmatter 含
    # license / compatibility / metadata.user-invocable / role 段），
    # 以便「已登记 = 绿」的断言不被 frontmatter 缺陷污染。
    write_skill() {
        local name="$1" desc="$2"
        mkdir -p "$FIX/skills/$name"
        cat > "$FIX/skills/$name/SKILL.md" <<EOF
---
name: $name
description: |
  $desc
license: MIT
compatibility: requires rdd-workflow
metadata:
  author: fixture
  version: "1.0"
  user-invocable: true
role:
  title: "$name role"
  perspective: "fixture perspective"
  boundaries:
    owns:
      - "skills/$name/**"
    not_owns:
      - "install.sh"
    human_involvement: "low"
---

# $name
EOF
    }
    write_skill alpha "first skill"
    write_skill beta "second skill"

    cat > "$FIX/package.json" <<'JSON'
{
  "name": "fixture",
  "skills": [
    "alpha"
  ]
}
JSON

    cat > "$FIX/skills/INSTALL.md" <<'MD'
First-entry. Copies 全部 1 个子技能 to project.

> v-fixture: 子技能集合见下方表格（当前 1 个）

本技能将 RDD Workflow 的 1 个子技能安装到当前项目目录。

| 技能名称 | 用途 |
|---------|------|
| `alpha` | 第一个 |

- 1 个子技能 symlink 到 `~/.agents/skills/`
MD
}

teardown() {
    rm -rf "$FIX"
}

@test "onboarding sync: --count prints the canonical skill count" {
    run python3 "$SYNC" --project-root "$FIX" --count
    [ "$status" -eq 0 ]
    [ "$output" = "2" ]
}

@test "onboarding sync: --check reports a skill on disk but missing from the manifest" {
    run python3 "$SYNC" --project-root "$FIX" --check
    [ "$status" -eq 1 ]
    [[ "$output" == *"beta"* ]]
}

@test "onboarding sync: --check reports a stale entry and the write mode never deletes it" {
    python3 - "$FIX/package.json" <<'PY'
import json, sys
path = sys.argv[1]
data = json.load(open(path))
data["skills"] = ["alpha", "ghost"]
open(path, "w").write(json.dumps(data, indent=2) + "\n")
PY
    run python3 "$SYNC" --project-root "$FIX" --check
    [ "$status" -eq 1 ]
    [[ "$output" == *"ghost"* ]]

    run python3 "$SYNC" --project-root "$FIX" --description "第二个"
    [ "$status" -eq 0 ]
    # 判别性断言：写模式既要把 beta 补进去，又要**保留** ghost（不删）
    grep -q '"beta"' "$FIX/package.json"
    grep -q '"ghost"' "$FIX/package.json"
}

@test "onboarding sync: write mode keeps key order and only touches the skills array" {
    run python3 "$SYNC" --project-root "$FIX" --description "第二个"
    [ "$status" -eq 0 ]

    python3 - "$FIX/package.json" <<'PY'
import json, sys
path = sys.argv[1]
raw = open(path).read()
data = json.loads(raw)
assert data["skills"] == ["alpha", "beta"], data["skills"]
assert data["name"] == "fixture", "其它键必须原样保留"
assert '    "alpha",' in raw and '    "beta"' in raw, raw
assert raw.count('"skills"') == 1, "只应出现一次 skills 块"
PY
}

@test "onboarding sync: write mode appends the table row and rewrites all 4 count anchors" {
    run python3 "$SYNC" --project-root "$FIX" --description "第二个"
    [ "$status" -eq 0 ]

    grep -q '| `beta` | 第二个 |' "$FIX/skills/INSTALL.md"
    [ "$(grep -cE '[0-9]+ 个子技能' "$FIX/skills/INSTALL.md")" -eq 3 ]
    ! grep -qE '(^|[^0-9])1 个子技能' "$FIX/skills/INSTALL.md"
    grep -qE '2 个子技能' "$FIX/skills/INSTALL.md"
    grep -qE '当前 2 个' "$FIX/skills/INSTALL.md"
}

@test "onboarding sync: appending a table row without --description fails loudly" {
    run python3 "$SYNC" --project-root "$FIX"
    [ "$status" -eq 2 ]
    [[ "$output" == *"--description"* ]]
}

@test "onboarding sync: --dry-run prints a diff and writes nothing" {
    before=$(sha256sum "$FIX/package.json" "$FIX/skills/INSTALL.md" | sha256sum)
    run python3 "$SYNC" --project-root "$FIX" --dry-run --description "第二个"
    [ "$status" -eq 0 ]
    [[ "$output" == *"beta"* ]]
    after=$(sha256sum "$FIX/package.json" "$FIX/skills/INSTALL.md" | sha256sum)
    [ "$before" = "$after" ]
}

@test "onboarding sync: two runs are idempotent and unrelated files are untouched" {
    mkdir -p "$FIX/docs/adr" "$FIX/openspec/changes/x"
    printf 'adr\n' > "$FIX/docs/adr/x.md"
    printf 'changelog\n' > "$FIX/CHANGELOG.md"
    printf 'proposal\n' > "$FIX/openspec/changes/x/proposal.md"
    decoys=$(sha256sum "$FIX/docs/adr/x.md" "$FIX/CHANGELOG.md" \
        "$FIX/openspec/changes/x/proposal.md" | sha256sum)

    python3 "$SYNC" --project-root "$FIX" --description "第二个"
    first=$(sha256sum "$FIX/package.json" "$FIX/skills/INSTALL.md" | sha256sum)
    python3 "$SYNC" --project-root "$FIX" --description "第二个"
    second=$(sha256sum "$FIX/package.json" "$FIX/skills/INSTALL.md" | sha256sum)
    [ "$first" = "$second" ]

    after=$(sha256sum "$FIX/docs/adr/x.md" "$FIX/CHANGELOG.md" \
        "$FIX/openspec/changes/x/proposal.md" | sha256sum)
    [ "$decoys" = "$after" ]
}

@test "onboarding verify: unregistered skill is red and names the missing places" {
    write_skill gamma "third skill"
    run bash "$VERIFY" gamma --project-root "$FIX" --no-tests
    [ "$status" -eq 1 ]
    [[ "$output" == *"package.json"* ]]
    [[ "$output" == *"INSTALL.md"* ]]
}

@test "onboarding verify: a SKILL.md without frontmatter is red with the reason" {
    mkdir -p "$FIX/skills/gamma"
    printf 'no frontmatter here\n' > "$FIX/skills/gamma/SKILL.md"
    run bash "$VERIFY" gamma --project-root "$FIX" --no-tests
    [ "$status" -eq 1 ]
    [[ "$output" == *"frontmatter"* ]]
}

@test "onboarding verify: a registered skill is green and reports the manual action list" {
    printf '%s\n' '`skills/` 目录当前包含 **1 个 per-skill 子目录**' > "$FIX/USAGE.md"
    python3 "$SYNC" --project-root "$FIX" --description "第二个"
    run bash "$VERIFY" beta --project-root "$FIX" --no-tests
    [ "$status" -eq 0 ]
    [[ "$output" == *"USAGE.md"* ]]
    [[ "$output" == *"per-skill 子目录"* ]]
}
