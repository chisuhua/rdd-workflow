#!/usr/bin/env bats
# tests/integration/test_rddf_session_delegate_identity.bats
# ADR-0064 Decision 2/4 端到端：
#   - entry hook 冻结 front_session_id / owner_source / execution_scope（V-3 / V-4）
#   - close hook 按 ledger outcome 单向投影（V-6）

load ../test_helper

HOOKS="$BATS_TEST_DIRNAME/../../skills/rddf-session/scripts/rddf_session_hooks.sh"

setup() {
  export TEST_TMPDIR="$(mktemp -d)"
  export PROJECT_ROOT="$TEST_TMPDIR"
  mkdir -p "$PROJECT_ROOT/.rddf/state"
}

teardown() {
  rm -rf "$TEST_TMPDIR"
}

_write_pair() {
  cat > "$PROJECT_ROOT/.rddf/state/pair.json" <<JSON
{"version":"pair-v2","pairs":{"ses_backend_1":{"front_session_id":"ses_front_1","work_root":"$PROJECT_ROOT","state":"${1:-active}"}}}
JSON
}

_write_ledger() {
  cat > "$PROJECT_ROOT/.rddf/state/ledger.jsonl" <<JSON
{"backend_session_id":"ses_backend_1","outcome":"${1}","blocked_reason":${2:-null}}
JSON
}

_record() {
  python3 - "$PROJECT_ROOT/.rddf/state/sessions.json" "$1" <<'PYEOF'
import json, sys
data = json.load(open(sys.argv[1]))
rows = [s for s in data["sessions"] if s["kind"] == sys.argv[2]]
assert rows, f"no session of kind {sys.argv[2]}"
print(json.dumps(rows[-1]))
PYEOF
}

@test "ADR-0064 V-3: entry hook 从 pair.json 冻结 delegate 委托链字段" {
  _write_pair active
  run bash -c "
    set -e
    export PROJECT_ROOT='$TEST_TMPDIR'
    unset OPENCODE_SESSION_ID
    source '$HOOKS'
    rddf_session_hook_entry 'stage_builder' 'rdd-builder' 'demo' 'done'
  "
  [ "$status" -eq 0 ]
  row="$(_record stage_builder)"
  echo "$row" | python3 -c "
import json, sys
r = json.load(sys.stdin)
assert r['execution_session_id'] == 'ses_backend_1', r
assert r['front_session_id'] == 'ses_front_1', r
assert r['owner_source'] == 'pair_lookup', r
assert r['execution_scope'] == 'delegate', r
"
}

@test "ADR-0064 V-6: ledger blocked => failed + end_reason=blocked:<reason>" {
  _write_ledger blocked '"quota"'
  run bash -c "
    set -e
    export PROJECT_ROOT='$TEST_TMPDIR'
    export OPENCODE_SESSION_ID='ses_backend_1'
    source '$HOOKS'
    rddf_session_hook_entry 'stage_builder' 'rdd-builder' 'demo' 'done' >/dev/null
    rddf_session_hook_close 'stage_builder' 'done' 'rdd-builder'
  "
  [ "$status" -eq 0 ]
  _record stage_builder | python3 -c "
import json, sys
r = json.load(sys.stdin)
assert r['state'] == 'failed', r
assert r['end_reason'] == 'blocked:quota', r
"
}

@test "ADR-0064 V-6: ledger unverified => completed + end_reason=unverified" {
  _write_ledger unverified
  run bash -c "
    set -e
    export PROJECT_ROOT='$TEST_TMPDIR'
    export OPENCODE_SESSION_ID='ses_backend_1'
    source '$HOOKS'
    rddf_session_hook_entry 'stage_builder' 'rdd-builder' 'demo' 'done' >/dev/null
    rddf_session_hook_close 'stage_builder' 'done' 'rdd-builder'
  "
  [ "$status" -eq 0 ]
  _record stage_builder | python3 -c "
import json, sys
r = json.load(sys.stdin)
assert r['state'] == 'completed', r
assert r['end_reason'] == 'unverified', r
"
}

@test "ADR-0064 V-6: ledger succeeded => completed + 保留调用方 reason" {
  _write_ledger succeeded
  run bash -c "
    set -e
    export PROJECT_ROOT='$TEST_TMPDIR'
    export OPENCODE_SESSION_ID='ses_backend_1'
    source '$HOOKS'
    rddf_session_hook_entry 'stage_builder' 'rdd-builder' 'demo' 'done' >/dev/null
    rddf_session_hook_close 'stage_builder' 'plan-done' 'rdd-builder'
  "
  [ "$status" -eq 0 ]
  _record stage_builder | python3 -c "
import json, sys
r = json.load(sys.stdin)
assert r['state'] == 'completed', r
assert r['end_reason'] == 'plan-done', r
"
}

@test "ADR-0064 V-6: ledger 缺失 => 维持原有 completed + 调用方 reason（fail-open）" {
  run bash -c "
    set -e
    export PROJECT_ROOT='$TEST_TMPDIR'
    export OPENCODE_SESSION_ID='ses_backend_1'
    source '$HOOKS'
    rddf_session_hook_entry 'stage_builder' 'rdd-builder' 'demo' 'done' >/dev/null
    rddf_session_hook_close 'stage_builder' 'plan-done' 'rdd-builder'
  "
  [ "$status" -eq 0 ]
  _record stage_builder | python3 -c "
import json, sys
r = json.load(sys.stdin)
assert r['state'] == 'completed', r
assert r['end_reason'] == 'plan-done', r
"
}
# ── AC-4：真 git 场景下的 stateRoot 解析（worktree / submodule）─────────────
_git_init_repo() {
  git init -q "$1"
  git -C "$1" -c user.email=t@t -c user.name=t commit -q --allow-empty -m init
}

@test "ADR-0064 AC-4: worktree 场景 stateRoot = 主仓（反查命中）" {
  main="$BATS_TEST_TMPDIR/main"
  wt="$BATS_TEST_TMPDIR/wt"
  _git_init_repo "$main"
  git -C "$main" worktree add -q "$wt"
  mkdir -p "$main/.rddf/state"
  cat > "$main/.rddf/state/pair.json" <<JSON
{"version":"pair-v2","pairs":{"ses_backend_1":{"front_session_id":"ses_front_1","work_root":"$wt","state":"active"}}}
JSON
  run bash -c "
    set -e
    export PROJECT_ROOT='$wt'
    unset OPENCODE_SESSION_ID
    source '$HOOKS'
    _rddf_resolve_owner
    echo \"owner=\$RDDF_OWNER from=\$RDDF_OWNER_FROM scope=\$RDDF_EXECUTION_SCOPE front=\$RDDF_FRONT_SESSION_ID\"
  "
  [ "$status" -eq 0 ]
  [ "$output" = "owner=ses_backend_1 from=pair_lookup scope=delegate front=ses_front_1" ]
}

@test "ADR-0064 AC-4: submodule 场景 stateRoot = superproject（反查命中）" {
  super="$BATS_TEST_TMPDIR/super"
  subsrc="$BATS_TEST_TMPDIR/subsrc"
  _git_init_repo "$super"
  _git_init_repo "$subsrc"
  git -C "$super" -c protocol.file.allow=always submodule add -q "$subsrc" modules/sub
  mkdir -p "$super/.rddf/state"
  cat > "$super/.rddf/state/pair.json" <<JSON
{"version":"pair-v2","pairs":{"ses_backend_1":{"front_session_id":"ses_front_1","work_root":"$super/modules/sub","state":"active"}}}
JSON
  run bash -c "
    set -e
    export PROJECT_ROOT='$super/modules/sub'
    unset OPENCODE_SESSION_ID
    source '$HOOKS'
    _rddf_resolve_owner
    echo \"owner=\$RDDF_OWNER from=\$RDDF_OWNER_FROM scope=\$RDDF_EXECUTION_SCOPE\"
  "
  [ "$status" -eq 0 ]
  [ "$output" = "owner=ses_backend_1 from=pair_lookup scope=delegate" ]
}

@test "ADR-0064 AC-5: pair.json 无读权限 => fail-open（不阻塞、不崩溃）" {
  if [ "$(id -u)" -eq 0 ]; then
    skip "root 可读 mode-000 文件，无法验证无权限分支"
  fi
  _write_pair active
  chmod 000 "$PROJECT_ROOT/.rddf/state/pair.json"
  run bash -c "
    set -e
    export PROJECT_ROOT='$TEST_TMPDIR'
    unset OPENCODE_SESSION_ID
    source '$HOOKS'
    _rddf_resolve_owner
    echo \"from=\$RDDF_OWNER_FROM owner=\$RDDF_OWNER scope=\$RDDF_EXECUTION_SCOPE\"
  "
  chmod 600 "$PROJECT_ROOT/.rddf/state/pair.json"
  [ "$status" -eq 0 ]
  [[ "$output" != *"from=pair_lookup"* ]]
  [[ "$output" == *"scope=local"* ]]
}
