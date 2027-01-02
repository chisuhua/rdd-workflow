#!/usr/bin/env bats
# test_post_archive_tracked_false_index_clean.bats
#
# AC-5（fix-archive-chain-guardrails）：tracked=false 完整 P3：
#   ① 索引保持干净（后续人工 git merge --no-ff 不被挡住，真实合并验证）
#   ② 下一次人工提交不含他人未提交改动（他人改的是白名单文件，sweep 未碰它）

load ../test_helper

setup() {
  REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
  export REPO_ROOT
  TEST_TMP="$(mktemp -d)"
  export TEST_TMP
  cd "$TEST_TMP"
  git init -q -b master
  git config user.email t@t.invalid
  git config user.name tester

  mkdir -p .rddf/state/builder .rddf/plans openspec/changes/demo bin _lib
  ln -sfn "$REPO_ROOT/_lib/project_config.sh" _lib/project_config.sh
  # mirror this repo's shape: openspec/ + .rddf/state/ + _lib/ are not tracked
  cat > .gitignore <<'GI'
openspec/
.rddf/state/
_lib/
GI
  cat > .rddf/project.yaml <<'YAML'
git:
  openspec_tracked: false
YAML
  printf '# demo\n\n## Acceptance\n\n- [ ] AC one\n' > openspec/changes/demo/proposal.md
  printf '## Tasks\n\n- [x] task one\n' > openspec/changes/demo/tasks.md
  # NOTE: no tracked plan file here — in the tracked=false path cleanup's
  # `git rm` of a tracked plan stays staged by design (no commit on that path).
  # whitelisted file: exists, tracked; another session appends a row later
  cat > .rddf/improvement-suggestions.md <<'MD'
# 改进建议

| 提案 | 优先级 | 提出时间 |
|------|--------|----------|
| [some-other](.rddf/improvements/some-other.md) | P2 | 2026-01-01 |
MD
  echo "own" > own.txt
  cat > .rddf/state/builder/demo.json <<'JSON'
{
  "schema": "builder-handoff-v1", "version": 1, "owner": "rdd-builder",
  "change_name": "demo", "current_phase": "phase-1",
  "execution_mode_decision": {"mode": "lightweight", "reason": "fixture"}
}
JSON
  cat > bin/openspec <<'SH'
#!/bin/sh
case "$1" in
  archive)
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
    ;;
  *)
    exit 0
    ;;
esac
exit 0
SH
  chmod +x bin/openspec
  git add -A
  git commit -q -m fixture

  # the implementation commit on openspec/demo
  local base
  base=$(git rev-parse master)
  git checkout -q -b openspec/demo master
  echo "impl" > impl.py
  git add impl.py
  git commit -q -m "feat(demo): implementation"
  git checkout -q master
  # mirror P2: record the creation point (ownership check needs it)
  BASE_SHA="$base" python3 - <<'PY'
import json, os
p = ".rddf/state/builder/demo.json"
d = json.load(open(p))
d.setdefault("execution_mode_decision", {})["branch_base_sha"] = os.environ["BASE_SHA"]
json.dump(d, open(p, "w"), indent=2)
PY
  mkdir -p .rddf/state/verifier
  SHA="$(git rev-parse openspec/demo)" python3 - <<'PY'
import json, os
json.dump({
    "schema_version": 2, "version": 2, "change": "demo",
    "codebase_commit": os.environ["SHA"],
    "verdict": [{"ac_id": "AC-1", "description": "a", "status": "pass",
                 "confidence": 0.9, "evidence": [], "reasoning": "fixture"}],
    "verification_state": "passed", "failed_acs": [],
}, open(".rddf/state/verifier/.ac-verdict-demo.json", "w"))
PY
  mkdir -p .rddf/state
  cat > .rddf/state/iteration.json <<'JSON'
{"version": 7, "updated_at": "2026-01-01T00:00:00Z", "current_phase": "phase-2",
 "changes": [{"name": "demo", "status": "in_worktree", "phase": "phase-2",
              "category": "general", "priority": "P1", "added_at": "2026-01-01T00:00:00Z",
              "tasks_done": 1, "tasks_total": 1}]}
JSON
  git add .rddf/state/builder/demo.json .rddf/state/iteration.json 2>/dev/null || true
  git commit -q -m "seed state" --allow-empty
  # manual merge required on tracked=false (trunk gate refuses unmerged)
  git merge -q --no-ff openspec/demo -m "merge demo"
}

teardown() {
  cd /
  rm -rf "$TEST_TMP"
}

_phase3() {
  run env PROJECT_ROOT="$TEST_TMP" SKIP_VERIFIER_CONTRACT=yes \
    bash "$REPO_ROOT/skills/rdd-builder/scripts/phase3_archive.sh" demo
}

@test "AC-5①: tracked=false full P3 leaves the index clean and a later manual merge is not blocked" {
  # another session's uncommitted change to a whitelisted file (sweep won't touch it)
  printf '| [other-session-row](.rddf/improvements/other-session.md) | P2 | 2026-01-02 |\n' \
    >> .rddf/improvement-suggestions.md

  _phase3
  [ "$status" -eq 0 ]

  # index clean (other session's line was NOT staged)
  run git diff --cached --name-only
  [ -z "$output" ]

  # a later manual merge --no-ff really works (it would be blocked by a dirty index)
  git checkout -q -b later-branch master
  echo later > later.txt
  git add later.txt
  git commit -q -m "later work"
  git checkout -q master
  run git merge --no-ff -m "merge later" later-branch
  [ "$status" -eq 0 ]
}

@test "AC-5 (worktree path): tracked=false full P3 leaves the index clean too" {
  git worktree add -q .rddf/wt/demo openspec/demo
  mkdir -p .rddf/wt/demo/openspec/changes/demo
  cp openspec/changes/demo/proposal.md openspec/changes/demo/tasks.md \
    .rddf/wt/demo/openspec/changes/demo/
  python3 - <<'PY'
import json
p = ".rddf/state/builder/demo.json"
d = json.load(open(p))
d["execution_mode_decision"] = {"mode": "worktree", "reason": "fixture"}
json.dump(d, open(p, "w"), indent=2)
PY
  printf '| [other-session-row](.rddf/improvements/other-session.md) | P2 | 2026-01-02 |\n' \
    >> .rddf/improvement-suggestions.md

  _phase3
  [ "$status" -eq 0 ]
  run git diff --cached --name-only
  [ -z "$output" ]
  run git show :.rddf/improvement-suggestions.md
  [[ "$output" != *"other-session-row"* ]]
}

@test "AC-5②: the next human commit does not contain the other session's change" {
  printf '| [other-session-row](.rddf/improvements/other-session.md) | P2 | 2026-01-02 |\n' \
    >> .rddf/improvement-suggestions.md

  _phase3
  [ "$status" -eq 0 ]

  echo "human change" >> own.txt
  git add own.txt
  git commit -q -m "human commit"
  run git show --stat --oneline HEAD
  [[ "$output" != *"improvement-suggestions.md"* ]]
  run bash -c "git show HEAD | grep -c other-session-row || true"
  [ "$output" = "0" ]
  # the other session's change is still in the worktree
  grep -q "other-session-row" .rddf/improvement-suggestions.md
}
