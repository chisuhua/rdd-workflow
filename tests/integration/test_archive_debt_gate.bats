#!/usr/bin/env bats
# test_archive_debt_gate.bats — P3 归档门的 review-debt 债务登记检查 + 旁路审计
#
# 覆盖两件事：
#   ① 债务登记门（ADR-0014 的归档落点）：判「债务**已登记**」，不判「已清理」；
#   ② 归档门的旁路不再静默：SKIP_CHANGE_ALIGNMENT_GATE / SKIP_AC_VERIFICATION /
#      SKIP_REVIEW_DEBT 都必须给理由，且理由写进 bypass 审计。

setup() {
  REPO_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
  export REPO_ROOT
  TEST_TMP="$(mktemp -d)"
  cd "$TEST_TMP"
  git init -q
  git config user.email "t@t"
  git config user.name "T"
  mkdir -p openspec/changes/ch-x .rddf/state
  echo "- [x] task" > openspec/changes/ch-x/tasks.md
  printf '## Acceptance Criteria\n- AC-1: works\n' > openspec/changes/ch-x/proposal.md
  git add . && git commit -q -m base
}

teardown() {
  cd /
  rm -rf "$TEST_TMP"
}

# 造一个带未登记 TODO 标记的实现提交（分支 openspec/ch-x）。
_add_debt_commit() {
  git checkout -q -b openspec/ch-x
  printf 'x = 1  # TODO: finish this\n' > mod.py
  git add mod.py
  git commit -q -m "impl"
}

_gate() {
  source "$REPO_ROOT/_lib/archive.sh"
  archive_gate_check ch-x "$TEST_TMP"
}

_audit_rows() {
  cat "$TEST_TMP/.rddf/state/.bypass-audit.jsonl" 2>/dev/null
}

# === ① 债务登记门 ===

@test "debt-gate: 无实现分支 ⇒ 可见的「未执行」说明（不是静默通过）" {
  run bash -c "source '$REPO_ROOT/_lib/archive.sh' && \
    SKIP_AC_VERIFICATION=yes RDDF_AC_VERIFY_BYPASS_REASON='test' \
    archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 0 ]
  [[ "$output" == *"未找到实现分支"* ]]
  [[ "$output" == *"未执行"* ]]
}

@test "debt-gate: 默认分支解析成实现分支 ⇒ 判不了，不报「无债务」" {
  _add_debt_commit
  # 只留实现分支 ⇒ 默认分支探测落空、兜底解析成实现分支本身
  git branch -D master 2>/dev/null || git branch -D main 2>/dev/null || true
  run bash -c "source '$REPO_ROOT/_lib/archive.sh' && \
    SKIP_AC_VERIFICATION=yes RDDF_AC_VERIFY_BYPASS_REASON='test' \
    archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 0 ]
  [[ "$output" == *"无法界定提交 delta"* ]]
  [[ "$output" != *"未发现未登记的 TODO 标记"* ]]
}

@test "debt-gate: delta 含未登记 TODO ⇒ 归档被拒" {
  _add_debt_commit
  run bash -c "source '$REPO_ROOT/_lib/archive.sh' && \
    SKIP_AC_VERIFICATION=yes RDDF_AC_VERIFY_BYPASS_REASON='test' \
    archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 1 ]
  [[ "$output" == *"未登记的 TODO 标记"* ]]
  [[ "$output" == *"mod.py:1"* ]]
  [[ "$output" == *".rddf/reviews/debt/ch-x.md"* ]]
}

@test "debt-gate: 债务已登记 ⇒ 放行（判「已登记」，不判「已清理」）" {
  _add_debt_commit
  mkdir -p .rddf/reviews/debt
  printf '# debt receipt\n' > .rddf/reviews/debt/ch-x.md
  run bash -c "source '$REPO_ROOT/_lib/archive.sh' && \
    SKIP_AC_VERIFICATION=yes RDDF_AC_VERIFY_BYPASS_REASON='test' \
    archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 0 ]
  [[ "$output" == *"已登记"* ]]
}

@test "debt-gate: 旧回执（早于实现窗口）不算登记" {
  _add_debt_commit
  mkdir -p .rddf/reviews/debt
  printf '# debt receipt\n' > .rddf/reviews/debt/ch-x.md
  # 把回执的 mtime 推到实现之前 ⇒ 落在窗口外
  touch -d '2000-01-01' .rddf/reviews/debt/ch-x.md
  run bash -c "source '$REPO_ROOT/_lib/archive.sh' && \
    SKIP_AC_VERIFICATION=yes RDDF_AC_VERIFY_BYPASS_REASON='test' \
    archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 1 ]
  [[ "$output" == *"未登记的 TODO 标记"* ]]
}

@test "debt-gate: SKIP_REVIEW_DEBT 无理由 ⇒ fail closed" {
  _add_debt_commit
  run bash -c "source '$REPO_ROOT/_lib/archive.sh' && \
    SKIP_AC_VERIFICATION=yes RDDF_AC_VERIFY_BYPASS_REASON='test' \
    SKIP_REVIEW_DEBT=yes \
    archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 1 ]
  [[ "$output" == *"SKIP_REVIEW_DEBT_REASON"* ]]
}

@test "debt-gate: SKIP_REVIEW_DEBT 带理由 ⇒ 放行 + 写 bypass 审计" {
  _add_debt_commit
  run bash -c "source '$REPO_ROOT/_lib/archive.sh' && \
    SKIP_AC_VERIFICATION=yes RDDF_AC_VERIFY_BYPASS_REASON='test' \
    SKIP_REVIEW_DEBT=yes SKIP_REVIEW_DEBT_REASON='hotfix: debt accepted' \
    archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 0 ]
  [[ "$output" == *"已显式放行"* ]]
  _audit_rows | grep -q "SKIP_REVIEW_DEBT"
  _audit_rows | grep -q "hotfix: debt accepted"
}

# === ② 旁路不再静默 ===

@test "bypass: SKIP_CHANGE_ALIGNMENT_GATE 无理由 ⇒ fail closed" {
  run bash -c "source '$REPO_ROOT/_lib/archive.sh' && \
    SKIP_CHANGE_ALIGNMENT_GATE=yes \
    SKIP_AC_VERIFICATION=yes RDDF_AC_VERIFY_BYPASS_REASON='test' \
    archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 1 ]
  [[ "$output" == *"RDDF_ALIGNMENT_BYPASS_REASON"* ]]
}

@test "bypass: SKIP_CHANGE_ALIGNMENT_GATE 带理由 ⇒ 放行 + 写 bypass 审计" {
  run bash -c "source '$REPO_ROOT/_lib/archive.sh' && \
    SKIP_CHANGE_ALIGNMENT_GATE=yes RDDF_ALIGNMENT_BYPASS_REASON='align waived' \
    SKIP_AC_VERIFICATION=yes RDDF_AC_VERIFY_BYPASS_REASON='test' \
    archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 0 ]
  [[ "$output" == *"change-alignment 门已显式放行"* ]]
  _audit_rows | grep -q "SKIP_CHANGE_ALIGNMENT_GATE"
  _audit_rows | grep -q "align waived"
}

@test "bypass: SKIP_AC_VERIFICATION 无理由 ⇒ fail closed" {
  run bash -c "source '$REPO_ROOT/_lib/archive.sh' && \
    SKIP_AC_VERIFICATION=yes \
    archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 1 ]
  [[ "$output" == *"RDDF_AC_VERIFY_BYPASS_REASON"* ]]
}

@test "bypass: SKIP_AC_VERIFICATION 带理由 ⇒ 放行 + 写 bypass 审计" {
  run bash -c "source '$REPO_ROOT/_lib/archive.sh' && \
    SKIP_AC_VERIFICATION=yes RDDF_AC_VERIFY_BYPASS_REASON='ac waived' \
    archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 0 ]
  [[ "$output" == *"AC 验证门已显式放行"* ]]
  _audit_rows | grep -q "SKIP_AC_VERIFICATION"
  _audit_rows | grep -q "ac waived"
}

@test "bypass: 审计落在被归档的仓（不是调用者 cwd）" {
  run bash -c "source '$REPO_ROOT/_lib/archive.sh' && \
    SKIP_AC_VERIFICATION=yes RDDF_AC_VERIFY_BYPASS_REASON='ac waived' \
    archive_gate_check ch-x '$TEST_TMP'"
  [ "$status" -eq 0 ]
  [ -f "$TEST_TMP/.rddf/state/.bypass-audit.jsonl" ]
}
