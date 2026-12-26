# _lib/rddf_session_hooks.sh
# Bash wrapper for rddf-session entry/close hooks in rdd-arch/rdd-planner/rdd-builder/rdd-verifier/rdd-quick.
# Extracted from inline PYEOF heredocs (P3-4) per ADR-0017.
#
# Functions exported:
#   - rddf_session_hook_entry <kind> <intent> <subject> <expected_outcome> [context_pointer]
#       Creates or finds active rddf-session of <kind> for current
#       OPENCODE_SESSION_ID. Parent linkage (current): stage_design -> stage_arch,
#       stage_builder -> stage_design, stage_verify -> stage_builder (legacy
#       stage_plan/stage_ship kept for stored-session compat; see parent_kind_map).
#       ConflictError (different owner, same kind active) -> exit 2 with 4-option soft prompt hint.
#
#   - rddf_session_hook_close <kind> <end_reason> <intent>
#       Closes the rddf-session of <kind> for current OPENCODE_SESSION_ID.
#       Uses find-or-create semantics: if an active session exists for
#       the same owner, marks IT completed; otherwise creates a new
#       session and immediately marks it completed (audit trail).
#       Gracefully skips when sessions.json does not exist.
#
# Behavior preserved from inline versions:
#   - OPENCODE_SESSION_ID fallback: $(hostname -s)_$PPID (parent = opencode
#     server PID; stable across bash tool calls in one window, differs
#     across windows — fixes per-call $$ owner mismatch)
#   - PROJECT_ROOT fallback: git rev-parse --show-toplevel || pwd
#   - Entry: prints "rddf-session: <sid> (<kind>, parent=<id>)" on success
#   - Entry: prints "CONFLICT: ..." + 4-option prompt hint + exit 2 on conflict
#   - Close: prints "rddf-session: <sid> -> completed (<reason>)" on success
#   - Close: prints "rddf-session close skipped: <err>" on unexpected error
#   - Close: prints "rddf-session: sessions.json not found, skipping close"
#     when sessions.json missing (consistent across all 3 callers; was
#     inconsistent in original — only ship was silent)
#

# _rddf_resolve_owner — 3-layer owner ID detection (fix-rddf-session-owner-stability)
#
# Sets 2 env vars (or returns 0 + sets shell vars):
#   RDDF_OWNER     — owner ID (string)
#   RDDF_OWNER_FROM — fallback source: env | proc-cmdline | shell-pid | cached-file
#
# Priority chain:
#   1. $OPENCODE_SESSION_ID env var (OpenCode platform injection)
#   2. ~/.cache/rddf-session-owner cache file (TTL 1h, 0600 perms)
#   3. /proc/<shell-ppid>/cmdline probe (depth ≤5, accept iff cmdline contains "opencode")
#   4. $(hostname -s)_$$  (current shell PID fallback)
#
# 跨 bash 调用持久化机制: 探测成功后将 owner+source 写入 ~/.cache/rddf-session-owner
# (per-host, 0600, TTL 1h). 后续 fallback 在 env var 缺失时优先读此文件.
# ── ADR-0064 Decision 2 —— stateRoot 解析 ──────────────────────────────
# 与治理面 canonicalRoot 同算法：
#   1. submodule ⇒ superproject 工作树
#   2. dirname(abs(git rev-parse --git-common-dir))
#   3. --git-common-dir 不可得 ⇒ 退回 workRoot
#   4. 非 git 目录 ⇒ 路径本身
# ⚠ 不得复用 PROJECT_ROOT：那是 worktree 根（sessions.json 落点），
#   worktree 场景下与 stateRoot（pair.json 落点）**必然不同** ⇒ 复用会让反查恒不命中。
_rddf_resolve_state_root() {
  local root="${PROJECT_ROOT:-$(pwd)}"
  if ! command -v git >/dev/null 2>&1; then
    printf '%s' "$root"
    return 0
  fi
  local super=""
  super=$(git -C "$root" rev-parse --show-superproject-working-tree 2>/dev/null || true)
  if [ -n "$super" ]; then
    printf '%s' "$super"
    return 0
  fi
  local common=""
  common=$(git -C "$root" rev-parse --path-format=absolute --git-common-dir 2>/dev/null || true)
  if [ -z "$common" ]; then
    common=$(git -C "$root" rev-parse --git-common-dir 2>/dev/null || true)
    case "$common" in
      /*) : ;;
      "") common="" ;;
      *) common="${root%/}/${common#./}" ;;
    esac
  fi
  if [ -n "$common" ] && [ -d "$common" ]; then
    printf '%s' "$(dirname "$common")"
    return 0
  fi
  printf '%s' "$root"
}

# ── ADR-0064 Decision 2 —— 治理面占槽条目反查（fail-open） ──────────────
# 读 <stateRoot>/.rddf/state/pair.json，找本工作树且 state ∈ {dispatching, active}
# 的条目（多条目取迭代顺序第一个，与治理面 slotHolder 一致）。
# 命中 ⇒ 输出 "session_id\nfront_session_id"；未命中/任何失败 ⇒ **无输出**。
# ⚠ fail-open：文件不存在 / 坏 JSON / 无权限一律按未命中处理，**绝不阻塞 hook**。
_rddf_lookup_slot_occupant() {
  local work_root="${PROJECT_ROOT:-$(pwd)}"
  local state_root
  state_root=$(_rddf_resolve_state_root)
  local pair_file="${state_root}/.rddf/state/pair.json"
  [ -f "$pair_file" ] || return 0
  command -v python3 >/dev/null 2>&1 || return 0
  python3 - "$pair_file" "$work_root" <<'PYEOF' 2>/dev/null || true
import json
import sys

try:
    path, work_root = sys.argv[1], sys.argv[2]
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
except Exception:
    sys.exit(0)
pairs = (doc or {}).get("pairs")
if not isinstance(pairs, dict):
    sys.exit(0)
for sid, entry in pairs.items():
    if not isinstance(entry, dict):
        continue
    if entry.get("work_root") != work_root:
        continue
    if entry.get("state") not in ("dispatching", "active"):
        continue
    print(sid)
    print(entry.get("front_session_id") or "")
    sys.exit(0)
sys.exit(0)
PYEOF
}

# ── ADR-0064 Decision 2 —— 委托链上下文（scope / front） ────────────────
# delegate 场景 ⇔ 当前 owner **命中**占槽条目。env 命中但与占槽条目不等
# ⇒ 当前会话不是该执行体（主会话场景）⇒ scope=local、front=null。
_rddf_apply_slot_context() {
  RDDF_FRONT_SESSION_ID=""
  RDDF_EXECUTION_SCOPE="local"
  if [ "${RDDF_SLOT_FOUND:-0}" = "1" ] && [ "$RDDF_OWNER" = "${RDDF_SLOT_SESSION_ID:-}" ]; then
    RDDF_FRONT_SESSION_ID="${RDDF_SLOT_FRONT_SESSION_ID:-}"
    RDDF_EXECUTION_SCOPE="delegate"
  fi
}

_rddf_resolve_owner() {
  # 0) 反查治理面占槽条目（**先做**）—— 命中与否都不阻塞（fail-open）
  RDDF_SLOT_SESSION_ID=""
  RDDF_SLOT_FRONT_SESSION_ID=""
  RDDF_SLOT_FOUND=0
  local _slot_out=""
  _slot_out=$(_rddf_lookup_slot_occupant 2>/dev/null || true)
  if [ -n "$_slot_out" ]; then
    RDDF_SLOT_SESSION_ID=$(printf '%s\n' "$_slot_out" | sed -n '1p')
    RDDF_SLOT_FRONT_SESSION_ID=$(printf '%s\n' "$_slot_out" | sed -n '2p')
    RDDF_SLOT_FOUND=1
  fi

  # 1. env var 优先 (平台真值, 方案 A)
  if [ -n "${OPENCODE_SESSION_ID:-}" ]; then
    RDDF_OWNER="$OPENCODE_SESSION_ID"
    RDDF_OWNER_FROM="env"
    _rddf_apply_slot_context
    export RDDF_OWNER RDDF_OWNER_FROM RDDF_FRONT_SESSION_ID RDDF_EXECUTION_SCOPE
    return 0
  fi

  # 1.25 反查命中且 env 缺失 ⇒ owner = 治理面占槽执行体（pair_lookup）
  if [ "${RDDF_SLOT_FOUND:-0}" = "1" ]; then
    RDDF_OWNER="$RDDF_SLOT_SESSION_ID"
    RDDF_OWNER_FROM="pair_lookup"
    _rddf_apply_slot_context
    export RDDF_OWNER RDDF_OWNER_FROM RDDF_FRONT_SESSION_ID RDDF_EXECUTION_SCOPE
    return 0
  fi

  # 1.5 RDDF_OPENCODE_SESSION_AWARE probe (方案 B, per wave3-opencode-session-injection)
  #     Reads ~/.opencode/sessions/ for the most recently-modified session dir.
  #     Enabled only when RDDF_OPENCODE_SESSION_AWARE=yes (opt-in env var).
  if [ "${RDDF_OPENCODE_SESSION_AWARE:-no}" = "yes" ]; then
    local opencode_sessions_dir="${HOME}/.opencode/sessions"
    if [ -d "$opencode_sessions_dir" ]; then
      local latest_session=""
      # shellcheck disable=SC2012
      latest_session=$(ls -1t "$opencode_sessions_dir" 2>/dev/null | head -1)
      if [ -n "$latest_session" ]; then
        RDDF_OWNER="$latest_session"
        RDDF_OWNER_FROM="opencode-session-aware"
        _rddf_apply_slot_context
        export RDDF_OWNER RDDF_OWNER_FROM RDDF_FRONT_SESSION_ID RDDF_EXECUTION_SCOPE
        return 0
      fi
    fi
  fi

  # 2. cache file (per-host, 0600, TTL 1h)
  local cache_file="${HOME}/.cache/rddf-session-owner"
  if [ -f "$cache_file" ]; then
    local cache_age=999999
    if command -v stat >/dev/null 2>&1; then
      local now_ts
      now_ts=$(date +%s 2>/dev/null || echo 0)
      local mtime_ts
      mtime_ts=$(stat -c %Y "$cache_file" 2>/dev/null || stat -f %m "$cache_file" 2>/dev/null || echo 0)
      if [ "$now_ts" -gt 0 ] && [ "$mtime_ts" -gt 0 ]; then
        cache_age=$((now_ts - mtime_ts))
      fi
    fi
    if [ "$cache_age" -lt 3600 ]; then
      RDDF_OWNER=$(awk -F'\t' 'NR==1{print $1; exit}' "$cache_file" 2>/dev/null)
      RDDF_OWNER_FROM="cache"
      if [ -n "$RDDF_OWNER" ]; then
        _rddf_apply_slot_context
        export RDDF_OWNER RDDF_OWNER_FROM RDDF_FRONT_SESSION_ID RDDF_EXECUTION_SCOPE
        return 0
      fi
    fi
  fi

  # 3. /proc cmdline 探测 (深度 ≤5, 仅采纳 cmdline 含 "opencode")
  local depth=0
  local cur_ppid="$$"
  while [ "$depth" -lt 5 ] && [ -n "$cur_ppid" ] && [ "$cur_ppid" -gt 1 ]; do
    if [ -r "/proc/$cur_ppid/cmdline" ]; then
      local cmdline
      cmdline=$(tr '\0' ' ' < "/proc/$cur_ppid/cmdline" 2>/dev/null || true)
      if echo "$cmdline" | grep -q "opencode"; then
        RDDF_OWNER="$(hostname -s)_${cur_ppid}"
        RDDF_OWNER_FROM="proc"
        # best-effort 写 cache
        if command -v mkdir >/dev/null 2>&1; then
          mkdir -p "$(dirname "$cache_file")" 2>/dev/null || true
          chmod 700 "$(dirname "$cache_file")" 2>/dev/null || true
          printf '%s\t%s\n' "$RDDF_OWNER" "$RDDF_OWNER_FROM" > "$cache_file" 2>/dev/null || true
          chmod 600 "$cache_file" 2>/dev/null || true
        fi
        _rddf_apply_slot_context
        export RDDF_OWNER RDDF_OWNER_FROM RDDF_FRONT_SESSION_ID RDDF_EXECUTION_SCOPE
        return 0
      fi
    fi
    # 沿 PPid 链向上
    if [ -r "/proc/$cur_ppid/status" ]; then
      cur_ppid=$(awk '/^PPid:[[:space:]]+[0-9]+/{print $2; exit}' "/proc/$cur_ppid/status" 2>/dev/null || echo "")
    else
      cur_ppid=""
    fi
    depth=$((depth + 1))
  done

  # 4. shell PID 兜底
  RDDF_OWNER="$(hostname -s)_$$"
  RDDF_OWNER_FROM="shell_pid"

  # 5. (NEW, per fix-guide-close-owner-resolution) trap context 显式 $$ 兜底
  #    _rddf_resolve_owner 在 trap 上下文被调用时,RDDF_RESOLVE_OWNER_FROM_TRAP=yes
  #    此时直接用当前 shell 的 $$,跳过 cache/proc-cmdline 等可能 stale 的层
  if [ "${RDDF_RESOLVE_OWNER_FROM_TRAP:-no}" = "yes" ]; then
    RDDF_OWNER="$(hostname -s)_$$"
    RDDF_OWNER_FROM="trap-shell-pid"
  fi

  _rddf_apply_slot_context
  export RDDF_OWNER RDDF_OWNER_FROM RDDF_FRONT_SESSION_ID RDDF_EXECUTION_SCOPE
}

# _rddf_should_auto_archive <total_count> <keep> <threshold>
#
# Pure helper: returns 0 (true) if auto-archive should trigger, 1 (false) otherwise.
# Inputs may come from RDDF_AUTO_ARCHIVE_KEEP (default 10) and
# RDDF_AUTO_ARCHIVE_THRESHOLD (default keep+5).
#
# Disabled when:
#   - keep <= 0 (RDDF_AUTO_ARCHIVE_KEEP=0)
#   - threshold <= 0 (RDDF_AUTO_ARCHIVE_THRESHOLD=0)
# Trigger when: total_count >= threshold
#
# Note: keeps helper as pure function so tests don't need sessions.json fixture.
_rddf_should_auto_archive() {
  local total_count="$1"
  local keep="$2"
  local threshold="$3"

  # Default threshold = keep + 5 when not provided
  if [ -z "$threshold" ]; then
    threshold=$((keep + 5))
  fi

  # Disabled if keep or threshold <= 0
  if [ "$keep" -le 0 ] 2>/dev/null || [ "$threshold" -le 0 ] 2>/dev/null; then
    return 1
  fi

  # Trigger if total_count >= threshold
  if [ "$total_count" -ge "$threshold" ] 2>/dev/null; then
    return 0
  fi
  return 1
}

# _rddf_auto_archive_if_needed <sessions_file>
#
# Best-effort auto-archive trigger. Reads sessions.json, counts total sessions,
# invokes _rddf_should_auto_archive to decide. If triggered, calls
# RddfSessionCoordinator.archive_history(keep) via Python (env-var pattern).
# All exceptions swallowed to never block the main hook flow.
#
# Env vars:
#   RDDF_AUTO_ARCHIVE_KEEP       (default 10, 0 = disabled)
#   RDDF_AUTO_ARCHIVE_THRESHOLD  (default keep+5, 0 = disabled)
_rddf_auto_archive_if_needed() {
  local sessions_file="$1"

  # Read env vars with defaults
  local keep="${RDDF_AUTO_ARCHIVE_KEEP:-10}"
  local threshold="${RDDF_AUTO_ARCHIVE_THRESHOLD:-}"

  # Compute threshold default = keep + 5 if not set
  if [ -z "$threshold" ]; then
    threshold=$((keep + 5))
  fi

  # Skip if sessions.json does not exist (no harm, no foul)
  if [ ! -f "$sessions_file" ]; then
    return 0
  fi

  # Count total sessions
  local total_count
  total_count=$(python3 -c "
import json, sys
try:
    with open('$sessions_file') as f:
        data = json.load(f)
    print(len(data.get('sessions', [])))
except Exception as e:
    print(f'rddf-session auto-archive skipped: cannot read sessions.json: {e}', file=sys.stderr)
    print(0)
")

  # Decide via pure helper
  if ! _rddf_should_auto_archive "$total_count" "$keep" "$threshold"; then
    return 0
  fi

  # Trigger: invoke archive_history via Python (best-effort, swallow errors)
  PROJECT_ROOT="${PROJECT_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}" \
  SESSIONS_FILE="$sessions_file" \
  ARCHIVE_KEEP="$keep" \
  python3 <<'PYEOF' 2>/dev/null
import os, sys
try:
    sys.path.insert(0, os.environ["PROJECT_ROOT"])
    from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator
    coord = RddfSessionCoordinator(sessions_file=os.environ["SESSIONS_FILE"])
    archived = coord.archive_history(keep=int(os.environ["ARCHIVE_KEEP"]))
    if archived > 0:
        print(f"rddf-session auto-archive: {archived} sessions moved to .archive.json")
except Exception as e:
    print(f"rddf-session auto-archive skipped: {e}", file=sys.stderr)
PYEOF
  return 0  # always exit 0 (best-effort)
}

# Concurrency: fcntl.flock inside RddfSessionCoordinator._with_file_lock
# serializes parallel hook invocations. Multiple parallel entries
# complete safely without corrupting sessions.json.
#
# No API surface change: RddfSessionCoordinator unchanged. Helper
# thin-wraps create_session + check_heartbeat_timeouts +
# update_session_status + list_sessions.

# rddf_session_hook_entry <kind> <intent> <subject> <expected_outcome> [context_pointer]
rddf_session_hook_entry() {
  local kind="$1"
  local intent="$2"
  local subject="$3"
  local expected_outcome="$4"
  local context_pointer="${5:-}"

  PROJECT_ROOT="${PROJECT_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
  _rddf_resolve_owner
  OPENCODE_SESSION_ID="${OPENCODE_SESSION_ID:-${RDDF_OWNER:-}}"
  OPENCODE_SESSION_ID_FROM="${OPENCODE_SESSION_ID_FROM:-${RDDF_OWNER_FROM:-shell_pid}}"
  export OPENCODE_SESSION_ID_FROM

  if [ -z "${RDDF_WORKFLOW_GROUP:-}" ]; then
    if command -v python3 >/dev/null 2>&1; then
      RDDF_WORKFLOW_GROUP=$(python3 -c "import uuid; print(uuid.uuid4())")
    else
      RDDF_WORKFLOW_GROUP="auto-$(date +%s%N)"
    fi
    export RDDF_WORKFLOW_GROUP
  fi

  local sessions_file="${PROJECT_ROOT}/.rddf/state/sessions.json"

  KIND="$kind" \
  INTENT="$intent" \
  SUBJECT="$subject" \
  EXPECTED_OUTCOME="$expected_outcome" \
  CONTEXT_POINTER="$context_pointer" \
  WORKFLOW_GROUP="$RDDF_WORKFLOW_GROUP" \
  PROJECT_ROOT="$PROJECT_ROOT" \
  OPENCODE_SESSION_ID="$OPENCODE_SESSION_ID" \
  FRONT_SESSION_ID="${RDDF_FRONT_SESSION_ID:-}" \
  OWNER_SOURCE="${RDDF_OWNER_FROM:-}" \
  EXECUTION_SCOPE="${RDDF_EXECUTION_SCOPE:-local}" \
  python3 <<'PYEOF'
import os, sys
sys.path.insert(0, os.environ["PROJECT_ROOT"])
from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator, ConflictError, RddfSessionError

project_root = os.environ["PROJECT_ROOT"]
kind = os.environ["KIND"]
opencode_sid = os.environ["OPENCODE_SESSION_ID"]
intent = os.environ["INTENT"]
subject = os.environ["SUBJECT"]
expected_outcome = os.environ["EXPECTED_OUTCOME"]
context_pointer = os.environ.get("CONTEXT_POINTER") or None
workflow_group = os.environ.get("WORKFLOW_GROUP", "").strip() or None

sessions_file = os.path.join(project_root, ".rddf", "state", "sessions.json")
os.makedirs(os.path.dirname(sessions_file), exist_ok=True)
coord = RddfSessionCoordinator(sessions_file=sessions_file)
coord.check_heartbeat_timeouts()

parent_id = None
# Parent kind map (v4): builder->design, verify->builder. Legacy plan/ship kept
# for stored-session compat. stage_guide intentionally omitted (retired, ADR-0063).
parent_kind_map = {"stage_design": "stage_arch", "stage_plan": "stage_design", "stage_ship": "stage_plan", "stage_builder": "stage_design", "stage_verify": "stage_builder"}
parent_kind = parent_kind_map.get(kind)
if parent_kind:
    # v3: owner-scoped + state-filtered parent lookup (Metis B3 fix)
    parents = coord.list_sessions(kind=parent_kind, owner_opencode_session_id=opencode_sid, state="active")
    parent_id = parents[0].session_id if parents else None

try:
    sid = coord.create_session(
        kind=kind,
        owner_opencode_session_id=opencode_sid,
        goal={"intent": intent, "subject": subject, "expected_outcome": expected_outcome},
        parent_session_id=parent_id,
        context_pointer=context_pointer,
        # ADR-0064 Decision 2/4：委托链信息在**创建时冻结**
        front_session_id=os.environ.get("FRONT_SESSION_ID") or None,
        owner_source=os.environ.get("OWNER_SOURCE") or None,
        execution_scope=os.environ.get("EXECUTION_SCOPE") or "local",
    )
    if workflow_group:
        data = coord._store.read_unlocked()
        for s in data.get("sessions", []):
            if s.get("session_id") == sid:
                s["workflow_group"] = workflow_group
                break
        coord._store.atomic_write(data)
    print(f"rddf-session: {sid} ({kind}, parent={parent_id}, workflow_group={workflow_group})")
    # v3: write phase_started event (best-effort)
    try:
        from skills.rddf_session.scripts.events_log import EventsLog
        events_log_path = os.path.join(project_root, ".rddf", "state", "events.jsonl")
        if os.environ.get("RDDF_EVENTS_LOG_ENABLED", "yes").lower() in ("yes", "true", "1"):
            EventsLog(events_log_path).append_event(
                event_type="phase_started",
                severity="info",
                message=f"rddf-session: {sid} ({kind}, parent={parent_id})",
                session_id=sid,
                kind=kind,
                parent_session_id=parent_id,
                owner_opencode_session_id=opencode_sid,
            )
    except Exception:
        pass  # best-effort
except ConflictError as e:
    print(f"CONFLICT: {e}")
    print('  → use skill_use(\'rddf-session\',\'list\') to inspect')
    print('  → then skill_use(\'rddf-session\',\'resume\'|\'abandon\') to resolve')
    sys.exit(2)
except RddfSessionError as e:
    # v4 (complete-guide-orchestrator-flow Step A.2): fail-loud for validation
    # errors (invalid kind, schema violation, etc.) instead of letting the
    # traceback propagate. ConflictError (above) keeps its resume/abandon
    # semantics; this branch is for non-conflict session errors that should
    # be visible to the SKILL.md caller.
    print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)
    sys.exit(3)
PYEOF

  local _entry_exit=$?
  if [ "$_entry_exit" -ne 0 ]; then
    return "$_entry_exit"
  fi

  # Auto-archive best-effort (P1: add-rddf-session-auto-archive-on-entry)
  _rddf_auto_archive_if_needed "$sessions_file" 2>/dev/null || true
}

# rddf_session_hook_close <kind> <end_reason> <intent>
rddf_session_hook_close() {
  local kind="$1"
  local end_reason="$2"
  local intent="$3"

  PROJECT_ROOT="${PROJECT_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
  _rddf_resolve_owner
  OPENCODE_SESSION_ID="${OPENCODE_SESSION_ID:-${RDDF_OWNER:-}}"
  OPENCODE_SESSION_ID_FROM="${OPENCODE_SESSION_ID_FROM:-${RDDF_OWNER_FROM:-shell_pid}}"
  export OPENCODE_SESSION_ID_FROM

  local sessions_file="${PROJECT_ROOT}/.rddf/state/sessions.json"
  # ADR-0064 Decision 4：执行结果唯一写者是治理面 ledger.jsonl（stateRoot，
  # 不是 workRoot —— worktree 场景两者不同）。projection 只读它，不回写。
  local ledger_file
  ledger_file="$(_rddf_resolve_state_root)/.rddf/state/ledger.jsonl"

  KIND="$kind" \
  END_REASON="$end_reason" \
  INTENT="$intent" \
  PROJECT_ROOT="$PROJECT_ROOT" \
  OPENCODE_SESSION_ID="$OPENCODE_SESSION_ID" \
  LEDGER_FILE="$ledger_file" \
  FRONT_SESSION_ID="${RDDF_FRONT_SESSION_ID:-}" \
  OWNER_SOURCE="${RDDF_OWNER_FROM:-}" \
  EXECUTION_SCOPE="${RDDF_EXECUTION_SCOPE:-local}" \
  python3 <<'PYEOF'
import os, sys
sys.path.insert(0, os.environ["PROJECT_ROOT"])
from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator
from skills.rddf_session.scripts.rddf_session_pkg._commands import (
    latest_delegate_outcome,
    project_outcome_to_state,
)

project_root = os.environ["PROJECT_ROOT"]
kind = os.environ["KIND"]
end_reason = os.environ["END_REASON"]
intent = os.environ["INTENT"]
opencode_sid = os.environ["OPENCODE_SESSION_ID"]
ledger_file = os.environ.get("LEDGER_FILE", "")

sessions_file = os.path.join(project_root, ".rddf", "state", "sessions.json")
if not os.path.exists(sessions_file):
    print("rddf-session: sessions.json not found, skipping close")
    sys.exit(0)

# 治理面 outcome → 工作流状态（查不到 ⇒ 维持原有 completed + 本地 reason）
outcome, blocked_reason = latest_delegate_outcome(ledger_file, opencode_sid)
state, projected_reason = project_outcome_to_state(outcome, blocked_reason)
final_reason = projected_reason if projected_reason is not None else end_reason

coord = RddfSessionCoordinator(sessions_file=sessions_file)
try:
    sid = coord.create_session(
        kind=kind,
        owner_opencode_session_id=opencode_sid,
        goal={"intent": intent},
        front_session_id=os.environ.get("FRONT_SESSION_ID") or None,
        owner_source=os.environ.get("OWNER_SOURCE") or None,
        execution_scope=os.environ.get("EXECUTION_SCOPE") or "local",
    )
    coord.update_session_status(sid, state, end_reason=final_reason)
    print(f"rddf-session: {sid} -> {state} ({final_reason})")
    # v3: write phase_completed event (best-effort)
    try:
        from skills.rddf_session.scripts.events_log import EventsLog
        events_log_path = os.path.join(project_root, ".rddf", "state", "events.jsonl")
        if os.environ.get("RDDF_EVENTS_LOG_ENABLED", "yes").lower() in ("yes", "true", "1"):
            EventsLog(events_log_path).append_event(
                event_type="phase_completed",
                severity="info",
                message=f"rddf-session: {sid} -> {state} ({final_reason})",
                session_id=sid,
                kind=kind,
                parent_session_id=None,
                owner_opencode_session_id=opencode_sid,
            )
    except Exception:
        pass
except Exception as e:
    print(f"rddf-session close skipped: {e}")
PYEOF

  local _exit=$?
  if [ "$_exit" -ne 0 ]; then
    return "$_exit"
  fi

  # Auto-archive best-effort (P1: add-rddf-session-auto-archive-on-entry)
  _rddf_auto_archive_if_needed "$sessions_file" 2>/dev/null || true
}

# rddf_session_hook_heartbeat <kind> [change_name]
#
# Called after each archive to refresh the rddf-session heartbeat
# (marking the session as still active until the phase ends). Optionally
# detaches the archived change from the session.
#
# Gracefully skips when sessions.json does not exist (consistent with
# entry/close hooks after P3-4c alignment).
rddf_session_hook_heartbeat() {
  local kind="$1"
  local change_name="${2:-}"

  PROJECT_ROOT="${PROJECT_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
  _rddf_resolve_owner
  OPENCODE_SESSION_ID="${OPENCODE_SESSION_ID:-${RDDF_OWNER:-}}"
  OPENCODE_SESSION_ID_FROM="${OPENCODE_SESSION_ID_FROM:-${RDDF_OWNER_FROM:-shell_pid}}"
  export OPENCODE_SESSION_ID_FROM

  KIND="$kind" \
  CHANGE_NAME="$change_name" \
  RDDF_SUB_PHASE="${RDDF_SUB_PHASE:-}" \
  PROJECT_ROOT="$PROJECT_ROOT" \
  OPENCODE_SESSION_ID="$OPENCODE_SESSION_ID" \
  RDDF_TASKS_TOTAL="${RDDF_TASKS_TOTAL:-}" \
  RDDF_TASKS_COMPLETED="${RDDF_TASKS_COMPLETED:-}" \
  python3 <<'PYEOF'
import os, sys
sys.path.insert(0, os.environ["PROJECT_ROOT"])
from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator
from skills.rddf_session.scripts.events_log import EventsLog

project_root = os.environ["PROJECT_ROOT"]
kind = os.environ["KIND"]
change_name = os.environ.get("CHANGE_NAME") or None
opencode_sid = os.environ["OPENCODE_SESSION_ID"]
sub_phase = os.environ.get("RDDF_SUB_PHASE", "").strip() or None

sessions_file = os.path.join(project_root, ".rddf", "state", "sessions.json")
if not os.path.exists(sessions_file):
    print("rddf-session: sessions.json not found, skipping heartbeat")
    sys.exit(0)

coord = RddfSessionCoordinator(sessions_file=sessions_file)
_INTENT_BY_KIND = {
    "stage_arch": "rdd-arch",
    "stage_design": "rdd-planner",
    "stage_builder": "rdd-builder",
    "stage_verify": "rdd-verifier",
    "stage_quick": "rdd-quick",
    "stage_plan": "rdd-builder",
    "stage_ship": "rdd-builder",
    "stage_guide": "guide-orchestrator",
}
try:
    sid = coord.create_session(
        kind=kind,
        owner_opencode_session_id=opencode_sid,
        goal={"intent": _INTENT_BY_KIND.get(kind, kind)},
    )
    if change_name:
        coord.detach_change(sid, change_name)
    if sub_phase:
        data = coord._store.read_unlocked()
        for s in data.get("sessions", []):
            if s.get("session_id") == sid:
                s["sub_phase"] = sub_phase
                from datetime import datetime, timezone
                s["last_heartbeat"] = datetime.now(timezone.utc).isoformat()
                break
        coord._store.atomic_write(data)
    else:
        # sub_phase unset (or cleared) — RddfSession default puts None
        # which JSON encodes as null; for cleaner JSON, drop the key.
        coord.refresh_heartbeat(sid)
        data = coord._store.read_unlocked()
        for s in data.get("sessions", []):
            if s.get("session_id") == sid and "sub_phase" in s:
                del s["sub_phase"]
                coord._store.atomic_write(data)
                break
    action = f"(after archive {change_name})" if change_name else ""
    sub_phase_note = f" sub_phase={sub_phase}" if sub_phase else ""
    print(f"rddf-session: {sid} heartbeat refreshed {action}{sub_phase_note}".strip())

    # AC-P2-2-1: Write phase_heartbeat event to events.jsonl (non-blocking)
    events_path = os.path.join(project_root, ".rddf", "state", "events.jsonl")
    try:
        extra = {}
        tasks_total = os.environ.get("RDDF_TASKS_TOTAL")
        tasks_completed = os.environ.get("RDDF_TASKS_COMPLETED")
        if tasks_total:
            extra["tasks_total"] = int(tasks_total)
        if tasks_completed:
            extra["tasks_completed"] = int(tasks_completed)
        extra["session_id"] = sid
        extra["kind"] = kind

        events_log = EventsLog(events_path)
        events_log.append_event(
            event_type="phase_heartbeat",
            severity="info",
            message=f"rddf-session: {sid} heartbeat",
            session_id=sid,
            kind=kind,
            extra_context=extra,
        )
    except Exception as e:
        print(f"rddf-session: phase_heartbeat event write skipped: {e}")
except Exception as e:
    print(f"rddf-session heartbeat skip: {e}")
PYEOF

  local _exit=$?
  if [ "$_exit" -ne 0 ]; then
    return "$_exit"
  fi
}

# rddf_session_hook_attach <kind> <change_name>
#
# Called to attach a change to the active rddf-session (rdd-builder P1/P2
# and legacy callers). Idempotent: duplicate calls do not raise an error.
rddf_session_hook_attach() {
  local kind="$1"
  local change_name="$2"

  PROJECT_ROOT="${PROJECT_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
  _rddf_resolve_owner
  OPENCODE_SESSION_ID="${OPENCODE_SESSION_ID:-${RDDF_OWNER:-}}"
  OPENCODE_SESSION_ID_FROM="${OPENCODE_SESSION_ID_FROM:-${RDDF_OWNER_FROM:-shell_pid}}"
  export OPENCODE_SESSION_ID_FROM

  KIND="$kind" \
  CHANGE_NAME="$change_name" \
  PROJECT_ROOT="$PROJECT_ROOT" \
  OPENCODE_SESSION_ID="$OPENCODE_SESSION_ID" \
  python3 <<'PYEOF'
import os, sys
sys.path.insert(0, os.environ["PROJECT_ROOT"])
from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator

project_root = os.environ["PROJECT_ROOT"]
kind = os.environ["KIND"]
change_name = os.environ.get("CHANGE_NAME") or ""
opencode_sid = os.environ["OPENCODE_SESSION_ID"]

sessions_file = os.path.join(project_root, ".rddf", "state", "sessions.json")
if not os.path.exists(sessions_file):
    print("rddf-session: sessions.json not found, skipping attach")
    sys.exit(0)

coord = RddfSessionCoordinator(sessions_file=sessions_file)
_INTENT_BY_KIND = {
    "stage_arch": "rdd-arch",
    "stage_design": "rdd-planner",
    "stage_builder": "rdd-builder",
    "stage_verify": "rdd-verifier",
    "stage_quick": "rdd-quick",
    "stage_plan": "rdd-builder",
    "stage_ship": "rdd-builder",
    "stage_guide": "guide-orchestrator",
}
try:
    sid = coord.create_session(
        kind=kind,
        owner_opencode_session_id=opencode_sid,
        goal={"intent": _INTENT_BY_KIND.get(kind, kind)},
    )
    if change_name:
        coord.attach_change(sid, change_name)
    print(f"rddf-session: {sid} change {change_name} attached")
except Exception as e:
    print(f"rddf-session attach skip: {e}")
PYEOF

  local _exit=$?
  if [ "$_exit" -ne 0 ]; then
    return "$_exit"
  fi
}

# rddf_session_hook_detach <kind> <change_name>
#   Symmetric counterpart to attach — detaches a change from the session.
#   Used when switching worktrees or abandoning a change.
rddf_session_hook_detach() {
  local kind="$1"
  local change_name="$2"

  PROJECT_ROOT="${PROJECT_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
  _rddf_resolve_owner
  OPENCODE_SESSION_ID="${OPENCODE_SESSION_ID:-${RDDF_OWNER:-}}"
  OPENCODE_SESSION_ID_FROM="${OPENCODE_SESSION_ID_FROM:-${RDDF_OWNER_FROM:-shell_pid}}"
  export OPENCODE_SESSION_ID_FROM

  KIND="$kind" \
  CHANGE_NAME="$change_name" \
  PROJECT_ROOT="$PROJECT_ROOT" \
  OPENCODE_SESSION_ID="$OPENCODE_SESSION_ID" \
  python3 <<'PYEOF'
import os, sys
sys.path.insert(0, os.environ["PROJECT_ROOT"])
from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator

project_root = os.environ["PROJECT_ROOT"]
kind = os.environ["KIND"]
change_name = os.environ.get("CHANGE_NAME") or ""
opencode_sid = os.environ["OPENCODE_SESSION_ID"]

sessions_file = os.path.join(project_root, ".rddf", "state", "sessions.json")
if not os.path.exists(sessions_file):
    print("rddf-session: sessions.json not found, skipping detach")
    sys.exit(0)

coord = RddfSessionCoordinator(sessions_file=sessions_file)
try:
    # Find session by owner + kind
    sessions = coord.list_sessions(kind=kind, owner_opencode_session_id=opencode_sid)
    if not sessions:
        print(f"rddf-session: no active {kind} session, detach skipped")
        sys.exit(0)
    
    sid = sessions[0].session_id
    if change_name:
        coord.detach_change(sid, change_name)
    print(f"rddf-session: {sid} change {change_name} detached")
except Exception as e:
    print(f"rddf-session detach skip: {e}")
PYEOF
  local _exit=$?
  if [ "$_exit" -ne 0 ]; then
    return "$_exit"
  fi
}

