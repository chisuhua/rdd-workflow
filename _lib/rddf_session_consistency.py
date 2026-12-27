"""两面一致性核对：状态面终态 ⇔ 事件面 phase_completed。

输入 = 一个 state 目录（`sessions.json` + `sessions.archive.json` + `events.jsonl`）。
输出 = 逐 session 的对照 + 缺项计数；**只报告，不声称修复历史**。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

TERMINAL_STATES = frozenset(("completed", "failed", "abandoned", "orphaned"))


def _load_sessions(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rows = doc.get("sessions") if isinstance(doc, dict) else None
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def _completed_session_ids(events_path: Path) -> set[str]:
    out: set[str] = set()
    if not events_path.is_file():
        return out
    try:
        lines = events_path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return out
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get("event_type") != "phase_completed":
            continue
        sid = (row.get("context") or {}).get("session_id")
        if isinstance(sid, str) and sid:
            out.add(sid)
    return out


def check_consistency(state_dir) -> dict:
    """输入 state 目录，返回逐 session 对照 + 缺项计数。"""
    base = Path(state_dir)
    rows = _load_sessions(base / "sessions.json") + _load_sessions(
        base / "sessions.archive.json"
    )
    completed = _completed_session_ids(base / "events.jsonl")
    sessions = []
    missing: list[str] = []
    terminal = 0
    with_event = 0
    for s in rows:
        sid = s.get("session_id")
        if not isinstance(sid, str) or not sid:
            continue
        state = s.get("state")
        is_terminal = state in TERMINAL_STATES
        has_ev = sid in completed
        sessions.append(
            {
                "session_id": sid,
                "kind": s.get("kind"),
                "state": state,
                "end_reason": s.get("end_reason"),
                "terminal": is_terminal,
                "has_phase_completed": has_ev,
            }
        )
        if is_terminal:
            terminal += 1
            if has_ev:
                with_event += 1
            else:
                missing.append(sid)
    return {
        "state_dir": str(base),
        "sessions": sessions,
        "terminal_count": terminal,
        "with_phase_completed_count": with_event,
        "missing_count": len(missing),
        "missing": missing,
    }


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        print("usage: python3 -m _lib.rddf_session_consistency <state_dir>", file=sys.stderr)
        return 2
    print(json.dumps(check_consistency(args[0]), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
