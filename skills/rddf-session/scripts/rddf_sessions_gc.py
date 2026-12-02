#!/usr/bin/env python3
"""Garbage collection for stale rddf-sessions."""
import json, os, sys, datetime

# 允许直接执行本脚本时 import 仓库根的 `_lib/`（同其它 scripts/ 入口）。
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

def gc_sessions(project_root: str, dry_run: bool = True, max_age_days: int = 7) -> int:
    path = os.path.join(project_root, ".rddf", "state", "sessions.json")
    if not os.path.exists(path):
        return 0

    with open(path) as f:
        data = json.load(f)

    # ADR-0064 Decision 5: normalize legacy field names before reading them
    # (pure function, nothing is written back by this read).
    from skills._lib.session_normalize import normalize_sessions_document
    data = normalize_sessions_document(data)

    cutoff = datetime.datetime.utcnow() - datetime.timedelta(days=max_age_days)
    remaining = []
    removed = []

    for session in data.get("sessions", []):
        owner = session.get("execution_session_id", "")
        status = session.get("status", "")
        started = session.get("started_at", "")

        is_stale = (
            owner == "current" and
            status in ("abandoned", "orphaned") and
            started
        )
        if is_stale:
            try:
                session_time = datetime.datetime.strptime(started, "%Y-%m-%dT%H:%M:%SZ")
                if session_time < cutoff:
                    removed.append(session.get("id", "unknown"))
                    if not dry_run:
                        continue
            except ValueError:
                pass
        remaining.append(session)

    if not dry_run:
        data["sessions"] = remaining
        with open(path, "w") as f:
            json.dump(data, f, indent=2)

    return len(removed)

if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    project_root = "."
    for arg in sys.argv[1:]:
        if not arg.startswith("-"):
            project_root = arg
    removed = gc_sessions(project_root, dry_run=dry)
    mode = "Would remove" if dry else "Removed"
    print(f"{mode} {removed} stale session(s)")
