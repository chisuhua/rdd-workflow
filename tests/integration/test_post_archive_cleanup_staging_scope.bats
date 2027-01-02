#!/usr/bin/env bats
# test_post_archive_cleanup_staging_scope.bats
#
# AC-4（fix-archive-chain-guardrails）：cleanup 只暂存本次 sweep 改过的文件。
#   ① 某文件只被他人改、sweep 未碰 ⇒ 不入索引 + 显式告警（含路径 + 留待人工处理）
#   ② 同文件他人改一行 + sweep 改一行 ⇒ 索引里只有 sweep 那行（不含他人那行）

load ../test_helper

setup() {
  TEST_TMP=$(mktemp -d)
  cd "$TEST_TMP"
  git init -q -b master
  git config user.email t@t.invalid
  git config user.name tester
  mkdir -p .rddf/improvements openspec/changes/archive/2026-01-01-demo
  ln -s "$REPO_ROOT/_lib" _lib
  cat > .rddf/improvement-approved.md <<'MD'
# 已批准提案

## 已批准提案

| 提案 | 优先级 | 批准时间 | 批准者 |
|------|--------|----------|--------|
| [demo](.rddf/improvements/demo.md) | P1 | 2026-01-01 | rdd-planner |

## 已实施

| 提案 | 优先级 | 实现时间 | 状态 |
|------|--------|----------|------|
MD
  cat > .rddf/improvement-suggestions.md <<'MD'
# 改进建议

| 提案 | 优先级 | 提出时间 |
|------|--------|----------|
| [old](.rddf/improvements/old.md) | P2 | 2026-01-01 |
| [other](.rddf/improvements/other.md) | P2 | 2026-01-01 |
MD
  git add -A
  git commit -q -m fixture
}

teardown() {
  cd /
  rm -rf "$TEST_TMP"
}

@test "AC-4①: file only modified by another session → not staged + explicit warning" {
  # another session appends a row to suggestions; the sweep does not touch it
  # (no ghost row: 'new-session-row' is not in improvement-approved.md)
  printf '| [new-session-row](.rddf/improvements/new.md) | P2 | 2026-01-02 |\n' \
    >> .rddf/improvement-suggestions.md
  run bash -c "source '$REPO_ROOT/_lib/post_archive_cleanup.sh'; post_archive_cleanup '$TEST_TMP' demo"
  [ "$status" -eq 0 ]
  [[ "$output" == *".rddf/improvement-suggestions.md"* ]]
  [[ "$output" == *"留待人工处理"* ]]
  # not in the index
  run git diff --cached --name-only -- .rddf/improvement-suggestions.md
  [ -z "$output" ]
  # other's line remains in the worktree (not lost)
  grep -q "new-session-row" .rddf/improvement-suggestions.md
  ! git show :.rddf/improvement-suggestions.md 2>/dev/null | grep -q "new-session-row"
}

@test "AC-4②: same file other-session line + sweep line → index carries only the sweep line" {
  # make 'old' a stale suggestion row (already in approved) so the sweep removes it
  printf '\n| [old](.rddf/improvements/old.md) | P2 | 2026-01-01 |\n' \
    >> .rddf/improvement-approved.md
  git add .rddf/improvement-approved.md
  git commit -q -m "approved old"
  # another session renames a line in suggestions (a row the sweep must keep)
  python3 - <<'PY'
p = ".rddf/improvement-suggestions.md"
s = open(p, encoding="utf-8").read()
s = s.replace("[other]", "[other-renamed-by-session]")
open(p, "w", encoding="utf-8").write(s)
PY
  run bash -c "source '$REPO_ROOT/_lib/post_archive_cleanup.sh'; post_archive_cleanup '$TEST_TMP' demo"
  [ "$status" -eq 0 ]
  # the index contains the sweep's delta (stale row 'old' removed) ...
  ! git show :.rddf/improvement-suggestions.md | grep -q "\[old\]"
  # ... and NOT the other session's line
  ! git show :.rddf/improvement-suggestions.md | grep -q "other-renamed-by-session"
  # the other session's line is still there in the worktree
  grep -q "other-renamed-by-session" .rddf/improvement-suggestions.md
}
