---
name: rddf-session
description: |
    User-perspective workflow session management (8 subcommands: list/show/current/progress/status/resume/abandon/archive-history).

    Invoke when BOTH:
      1. Cross-opencode-session workflow recovery needed
      2. `.rddf/state/sessions.json` exists (per ADR-0017)

    Default: 8 subcommands; no state mutation outside the file.

    Boundary ownership: see role.boundaries.owns / not_owns.
license: MIT
compatibility: Requires Python 3.11+ and the rddf_session.py module (installed via this skill pack).
metadata:
  version: "2.0"  # rddf-session subfeature is at 1.1 (added current subcommand, spec 2026-07-14)
  author: sisyphus
  evolved-from: "rddf-session.md v1.0"
  depends-on: [rddf_session]
---

# OpenSpec Workflow — rddf-session Management

> **User-perspective session abstraction.** Lets you list, inspect, resume,
> abandon, or archive rddf-sessions that span OpenCode chat sessions.
> Pure CRUD against `.rddf/state/sessions.json` — never mutates other state.

## Subcommands

```
skill_use("rddf-session")                       # default: list
skill_use("rddf-session list")                  # same as above
skill_use("rddf-session show <id>")             # show full JSON for a session
skill_use("rddf-session current")               # show my current binding + recommend next (spec 2026-07-14)
skill_use("rddf-session progress")              # show wave execution progress (v3.0)
skill_use("rddf-session status")                # rich status view (table + binding + counts) — P2
skill_use("rddf-session resume <id>")           # transfer ownership to current opencode session; refresh heartbeat
skill_use("rddf-session abandon <id>")          # mark session as abandoned by current owner
skill_use("rddf-session archive-history")                       # move old terminal sessions to .archive.json (default keep=20)
skill_use("rddf-session archive-history --keep=50")           # custom keep count
skill_use("rddf-session archive-history --archive-orphans")   # archive orphaned sessions regardless of keep
```

## Implementation (Bash)

```bash
#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="${PROJECT_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
SESSIONS_FILE="$PROJECT_ROOT/.rddf/state/sessions.json"
mkdir -p "$(dirname "$SESSIONS_FILE")"

SUBCOMMAND="${1:-list}"
shift || true

case "$SUBCOMMAND" in
    list)
        python3 - "$SESSIONS_FILE" <<'PYEOF'
import sys
sys.path.insert(0, sys.argv[2] if len(sys.argv) > 2 else ".")
from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator
sessions_file = sys.argv[1]
coord = RddfSessionCoordinator(sessions_file=sessions_file)
# Check timeouts first
coord.check_heartbeat_timeouts()
sessions = coord.list_sessions()
if not sessions:
    print("No rddf-sessions found.")
    sys.exit(0)
hdr = f"{'session_id':<17} {'kind':<14} {'owner':<24} {'state':<11} {'last_heartbeat':<26} {'changes':<8}"
print(hdr)
print("-" * len(hdr))
for s in sessions:
    owner = s.execution_session_id or "<none>"
    print(f"{s.session_id:<17} {s.kind:<14} {owner:<24} {s.state:<11} {s.last_heartbeat:<26} {len(s.attached_changes):<8}")
PYEOF
        PROJECT_ROOT_ARG="$PROJECT_ROOT" python3 - "$SESSIONS_FILE" "$PROJECT_ROOT"
        ;;

    show)
        SESSION_ID="${1:?Usage: rddf-session show <session_id>}"
        python3 - "$SESSIONS_FILE" "$SESSION_ID" "$PROJECT_ROOT" <<'PYEOF'
import sys, json
sys.path.insert(0, sys.argv[3] if len(sys.argv) > 3 else ".")
from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator
sessions_file = sys.argv[1]
session_id = sys.argv[2]
coord = RddfSessionCoordinator(sessions_file=sessions_file)
session = coord.find_session(session_id)
if not session:
    print(f"Session not found: {session_id}")
    sys.exit(1)
print(json.dumps(session.to_dict(), indent=2))
PYEOF
        ;;

    current)
        OPENCODE_SESSION_ID="${OPENCODE_SESSION_ID:-$(hostname -s)_$PPID}"
        python3 - "$SESSIONS_FILE" "$OPENCODE_SESSION_ID" "$PROJECT_ROOT" <<'PYEOF'
import sys, json
sys.path.insert(0, sys.argv[3] if len(sys.argv) > 3 else ".")
from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator
sessions_file, owner = sys.argv[1], sys.argv[2]
coord = RddfSessionCoordinator(sessions_file=sessions_file)
coord.check_heartbeat_timeouts()
current = coord.find_current_binding(owner)
if current:
    print(f"📍 Current: {current.session_id} (kind={current.kind}, started={current.started_at})")
else:
    print("📍 No current binding")
    nxt = coord.find_next_recommendation(owner)
    if nxt:
        print(f"💡 Recommended: {nxt.session_id} (kind={nxt.kind}, last_heartbeat={nxt.last_heartbeat})")
        print(f'   → skill_use("rddf-session resume {nxt.session_id}")')
    else:
        print("   No orphaned rddf-sessions found. Run rdd-arch or rdd-builder to start.")
    PYEOF
        ;;

    progress)
        python3 - "$PROJECT_ROOT" <<'PYEOF'
import sys
import json
import os
from pathlib import Path

project_root = sys.argv[1]
plan_handoff = Path(project_root) / ".rddf/state/.plan-handoff.json"
changes_dir = Path(project_root) / "openspec/changes"
archive_dir = changes_dir / "archive"

# Read wave info from plan-handoff
waves = {}
if plan_handoff.exists():
    with open(plan_handoff) as f:
        handoff = json.load(f)
    waves = handoff.get("wave_order", {})

# Count active and archived changes per wave
wave_status = {}
for wave_num, change_names in waves.items():
    completed = []
    pending = []
    for name in change_names:
        if (archive_dir / f"2026-07-23-{name}").exists() or \
           any(archive_dir.glob(f"*-{name}")):
            completed.append(name)
        elif (changes_dir / name).exists():
            pending.append(name)
    wave_status[wave_num] = {"completed": completed, "pending": pending}

# Display progress
print("📊 Wave Execution Progress")
print("=" * 50)

priority_map = {"1": "P0", "2": "P1", "3": "P2"}
for wave_num in sorted(wave_status.keys()):
    status = wave_status[wave_num]
    priority = priority_map.get(wave_num, f"Wave {wave_num}")
    total = len(status["completed"]) + len(status["pending"])
    done = len(status["completed"])
    
    status_icon = "✅" if done == total and total > 0 else "🔄"
    print(f"\n{status_icon} {priority} (Wave {wave_num}): {done}/{total} done")
    
    if status["completed"]:
        print(f"   ✅ Completed: {', '.join(status['completed'])}")
    if status["pending"]:
        print(f"   ⏳ Pending: {', '.join(status['pending'])}")

# Summary
total_done = sum(len(s["completed"]) for s in wave_status.values())
total_pending = sum(len(s["pending"]) for s in wave_status.values())
print(f"\n📈 Total: {total_done}/{total_done + total_pending} changes completed")
PYEOF
        ;;

    status)
        OPENCODE_SESSION_ID="${OPENCODE_SESSION_ID:-$(hostname -s)_$PPID}"
        python3 - "$SESSIONS_FILE" "$OPENCODE_SESSION_ID" "$PROJECT_ROOT" <<'PYEOF'
import sys, json
from datetime import datetime, timezone
sys.path.insert(0, sys.argv[3] if len(sys.argv) > 3 else ".")
from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator
sessions_file, owner = sys.argv[1], sys.argv[2]

coord = RddfSessionCoordinator(sessions_file=sessions_file)
# status is read-only: do not refresh heartbeats or mutate sessions.json
sessions = coord.list_sessions()

# === Binding line ===
current = coord.find_current_binding(owner)
if current:
    age_min = int((datetime.now(timezone.utc) - datetime.fromisoformat(current.started_at.replace("Z", "+00:00"))).total_seconds() // 60)
    changes = ", ".join(current.attached_changes) if current.attached_changes else "(none)"
    print(f"📍 Current: {current.session_id} (kind={current.kind}, parent={current.parent_session_id}, age={age_min}min, changes={changes})")
else:
    print("📍 No current binding")

# === Table ===
print()
if sessions:
    hdr = f"{'session_id':<17} {'kind':<12} {'owner':<20} {'state':<11} {'started_at':<20} {'changes':<8}"
    print(hdr)
    print("-" * len(hdr))
    for s in sorted(sessions, key=lambda x: (x.state != "active", x.started_at), reverse=True):
        owner = s.execution_session_id or "<none>"
        changes_n = len(s.attached_changes)
        print(f"{s.session_id:<17} {s.kind:<12} {owner:<20.20} {s.state:<11} {s.started_at[:19]:<20} {changes_n:<8}")
else:
    print("No rddf-sessions found")

# === Counts ===
print()
state_counts = {}
for s in sessions:
    state_counts[s.state] = state_counts.get(s.state, 0) + 1
print("📊 Counts:")
for state in sorted(state_counts.keys()):
    print(f"  {state:<11} {state_counts[state]}")
PYEOF
        ;;

    resume)
        SESSION_ID="${1:?Usage: rddf-session resume <session_id>}"
        OPENCODE_SESSION_ID="${OPENCODE_SESSION_ID:-$(hostname -s)_$PPID}"
        python3 - "$SESSIONS_FILE" "$SESSION_ID" "$OPENCODE_SESSION_ID" "$PROJECT_ROOT" <<'PYEOF'
import sys
sys.path.insert(0, sys.argv[4] if len(sys.argv) > 4 else ".")
from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator
sessions_file = sys.argv[1]
session_id = sys.argv[2]
new_owner = sys.argv[3]
coord = RddfSessionCoordinator(sessions_file=sessions_file)
session = coord.find_session(session_id)
if not session:
    print(f"Session not found: {session_id}")
    sys.exit(1)
if session.state == "orphaned":
    coord.update_session_status(session_id, "active")
    print(f"Session {session_id} transitioned orphaned -> active")
elif session.state == "active":
    print(f"Session {session_id} already active")
else:
    print(f"Cannot resume session in state {session.state}")
    sys.exit(1)
coord.transfer_ownership(session_id, new_owner)
print(f"Ownership transferred to {new_owner}")
PYEOF
        ;;

    abandon)
        SESSION_ID="${1:?Usage: rddf-session abandon <session_id>}"
        python3 - "$SESSIONS_FILE" "$SESSION_ID" "$PROJECT_ROOT" <<'PYEOF'
import sys
sys.path.insert(0, sys.argv[3] if len(sys.argv) > 3 else ".")
from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator
sessions_file = sys.argv[1]
session_id = sys.argv[2]
coord = RddfSessionCoordinator(sessions_file=sessions_file)
coord.abandon(session_id)
print(f"Session {session_id} abandoned")
PYEOF
        ;;

    archive-history)
        KEEP=20
        ARCHIVE_ORPHANS=""
        while [[ $# -gt 0 ]]; do
            case "$1" in
                --keep=*) KEEP="${1#*=}" ;;
                --archive-orphans) ARCHIVE_ORPHANS="yes" ;;
                *) shift ;;
            esac
            shift || break
        done
        ARCHIVE_ORPHANS="$ARCHIVE_ORPHANS" python3 - "$SESSIONS_FILE" "$KEEP" "$PROJECT_ROOT" <<'PYEOF'
import sys
import os
sys.path.insert(0, sys.argv[3] if len(sys.argv) > 3 else ".")
from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator, _TERMINAL_STATES
sessions_file = sys.argv[1]
keep = int(sys.argv[2])
archive_orphans = os.environ.get("ARCHIVE_ORPHANS") == "yes"
coord = RddfSessionCoordinator(sessions_file=sessions_file)
n = coord.archive_history(keep=keep, archive_orphans=archive_orphans)
after = coord.list_sessions()
active_kept = sum(1 for s in after if s.state not in _TERMINAL_STATES)
terminal_kept = sum(1 for s in after if s.state in _TERMINAL_STATES)
print(f"Archived {n} sessions ({active_kept} active kept, {terminal_kept} terminal kept)")
PYEOF
        ;;

    *)
        echo "Unknown subcommand: $SUBCOMMAND" >&2
        echo "Usage: rddf-session {list|show|current|resume|abandon|archive-history} ..." >&2
        exit 1
        ;;
esac
```

## Architecture

- **Storage**: `.rddf/state/sessions.json` (gitignored, project-scoped)
- **Schema**: `_lib/schemas/sessions_schema.json` — 顶层 `version.const` 是 schema 元数据基线（恒 `v1`）；能力谱系真源 = `properties.version.description`（ADR-0017 / ADR-0064 增补 B）
- **Concurrency**: file lock via `fcntl.flock`; atomic write via tmp+rename
- **Stage-level singleton** (default): at most ONE active session across all
  stage kinds. Cross-stage concurrent runs race on unlocked project
  singletons (`improvement-approved.md`, handoffs), so `create_session` raises
  `ConflictError` when any other-kind session is active. Set
  `RDDF_ALLOW_CROSS_STAGE_PARALLEL=yes` to opt into legacy cross-stage
  parallelism.
- **Owner identity** (ADR-0064 layered resolution; fallback chain from
  .rddf/improvements/fix-rddf-session-owner-stability.md):
  0. Governance `pair.json` **slot reverse lookup** — `<stateRoot>/.rddf/state/pair.json`,
     entry whose `work_root` equals this work tree and whose `state` is
     `dispatching`/`active`. Only consulted when the env var is absent (env is the
     truth); fail-open (missing/corrupt file ⇒ no slot).
  1. `$OPENCODE_SESSION_ID` env var (highest priority — OpenCode platform injection)
  2. `~/.cache/rddf-session-owner` cache file (per-host, 0600, TTL 1h, cross-bash-call persistence)
  3. `/proc/<shell-ppid>/cmdline` probe (depth ≤5, accept iff cmdline contains "opencode")
  4. `$(hostname -s)_$$` current shell PID (last resort fallback)
  - **DEPRECATED**: previous claim of "`$PPID` stable across bash tool calls" is FALSE; same OpenCode window produces different `$PPID` across consecutive bash tool calls (root cause: 2026-08-02 ship 复盘). The 3-layer chain above is the actual contract.
  - Debug field `OPENCODE_SESSION_ID_FROM` (and the persisted `owner_source`) records the
    source: `env` | `pair_lookup` | `opencode-session-aware` | `cache` | `proc` |
    `trap-shell-pid` | `shell_pid`.
- **Heartbeat**: refreshed on every `rdd-arch`/`rdd-planner`/`rdd-builder` phase call;
  30-minute timeout → orphaned
- **stale-delegate**（只读派生，不落 `sessions.json`）：`execution_scope == "delegate"` 且
  `state == "active"` 的记录，在 `sessions list`（STATE 列 `STALE`）/ `sessions show`
  （`effective_state: stale-delegate`）中按「`pair.json` 可读且本 work_root 无匹配该
  `execution_session_id` 的占槽条目」或「`ledger.jsonl` 有该执行体的非空 `outcome`」派生；
  `sessions gc` 只报计数（`stale delegate sessions: N`）不改 state。心跳超时判定不适用
  （ADR-0064 D4 / V-7）；pair/ledger 缺失或损坏时 fail-open

## Auto-Archive on Hook Trigger (P1 hygiene)

`rddf_session_hook_entry` and `rddf_session_hook_close` complete their main
flow and then automatically trigger `archive_history` to prevent sessions.json
from growing unbounded.

**Trigger condition**:
- sessions.json total session count >= threshold (default = `keep + 5 = 15`)
- Setting either env var to `0` disables auto-archive

**Environment variables**:

| Env Var | Default | Meaning |
|---------|---------|---------|
| `RDDF_AUTO_ARCHIVE_KEEP` | `10` | Terminal sessions retained per archive; `0` disables auto-archive |
| `RDDF_AUTO_ARCHIVE_THRESHOLD` | `keep + 5` | Trigger threshold (total sessions >= threshold); `0` disables |

**Why the default threshold is `keep + 5`**:
A fixed `>= 15` threshold would never fire in the common steady state of
keep=10 plus 2-4 active sessions (12-14 total), so sessions.json would still
accumulate. Using `keep + 5` (default 15) means:
- Once the backlog triggers, `archive_history` slices to `keep` terminal sessions
- Steady state becomes ~10 terminal + active sessions, so subsequent triggers
  become rare
- Each hook does not rewrite the file unnecessarily

**Best practices**:
- Heavy debugging leftovers: manually run
  `rddf-session archive-history --keep=50`
- CI / automation: use `RDDF_AUTO_ARCHIVE_KEEP=5 RDDF_AUTO_ARCHIVE_THRESHOLD=10`
  for more aggressive cleanup
- Performance-sensitive flows: `RDDF_AUTO_ARCHIVE_KEEP=0` disables auto-archive;
  clean up manually on a schedule

**Failure tolerance**: any exception during auto-archive (corrupt JSON, disk full,
permission error) is swallowed, a warning is printed to stderr, and the main hook
flow continues unaffected.

## Status Subcommand (P2 observability)

`skill_use("rddf-session", "status")` 输出综合视图:

1. **Binding line** (顶部): `📍 Current: <sid> (kind=<kind>, parent=<parent>, age=<min>, changes=<list>)`
   - 显示当前 active session (按 owner 匹配)
   - 若无 active session: 显示 "📍 No current binding"
2. **Sessions table**: 列所有 sessions, active 优先 (按 started_at 倒序)
3. **Counts section**: 每个 state 的总数

**约束**:
- 纯读视图,**永不修改** sessions.json
- 输出宽度 ≤100 字符 (适配终端)
- 不破坏现有 `list` / `show` / `current` 子命令 (向后兼容)

## Archive-History Keep Semantics

`archive-history` moves terminal sessions (`completed`, `failed`, `abandoned`, `orphaned`) from `.rddf/state/sessions.json` to `.rddf/state/sessions.archive.json`.

- ``keep=N`` (default 20): retain the N most-recent non-orphan terminal sessions by `ended_at`. Active sessions are always retained and never counted against the keep budget.
- `--archive-orphans`: explicitly archive all sessions in the `orphaned` state, regardless of the keep budget. This is useful when orphaned sessions have accumulated and the default keep value is larger than the total terminal count, because without this flag orphaned sessions are treated as ordinary terminal sessions and are kept alongside the recent N.
- Auto-archive hooks (entry/close) still call `archive_history` with the default `archive_orphans=False`, preserving existing behavior.

## Cross-Reference

- `rdd-arch` / `rdd-planner` / `rdd-builder` / `rdd-verifier` automatically create `kind=stage_*` rddf-sessions on entry and close them on phase completion.
- See `docs/architecture/multi-session.md` for full user guide and conflict-resolution flow.
- See ADR-0017 for design rationale.