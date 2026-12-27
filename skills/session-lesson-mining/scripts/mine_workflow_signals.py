#!/usr/bin/env python3
"""从流程状态数据（.rddf/state/）挖「流程信号」候选 —— 只给现象与定位，不下结论。

与 mine_lessons.py（文本/报错启发式）互补：本脚本只看结构化数据。

检测器（判定口径固定）：
    stage_dangling            phase_started 的 distinct session_id 中，无同 sid phase_completed 者
    verifier_without_builder  kind=='stage_verify' 且 context.parent_session_id 为空
    phase_retry               同 owner + 同 kind，--window-hours 窗口内 phase_started >= 2 次
    handoff_churn             同一会话族在窗口内 handoff 往返 >= 3 次
                              （会话库 session_part 的 tool 行 + .rddf/state/handoff/ 目录）

只读；缺/空/畸形输入不崩溃、按 skip 写原因（不把「取不到证」写成「无问题」）。

用法：
    python3 mine_workflow_signals.py --state-dir .rddf/state --format md
    python3 mine_workflow_signals.py --state-dir .rddf/state --format json --detector phase_retry
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

DETECTORS = ("stage_dangling", "verifier_without_builder", "phase_retry", "handoff_churn")
_HANDOFF_TOOLS = ("handoff_resume", "handoff_dispatch")


@dataclass(frozen=True)
class Finding:
    detector: str
    session_id: str | None
    kind: str | None
    ts: str | None
    owner: str | None = None
    detail: str = ""
    count: int = 1


# --------------------------------------------------------------------------
# 事件面加载 + 两个观测型检测器
# --------------------------------------------------------------------------

def load_events(state_dir: Path) -> tuple[list[dict], list[str]]:
    """读 events.jsonl ⇒ (rows, skipped_reasons)。缺/空/截断/畸形都不崩。"""
    p = Path(state_dir) / "events.jsonl"
    if not p.is_file():
        return [], [f"events.jsonl missing: {p}"]
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as e:  # pragma: no cover - unreadable path
        return [], [f"events.jsonl unreadable: {e}"]
    rows: list[dict] = []
    bad = 0
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            bad += 1
            continue
        if not isinstance(row, dict):
            bad += 1
            continue
        if "_meta" in row:
            continue  # 夹具元数据头（非事件）
        if row.get("event_type"):
            rows.append(row)
        else:
            bad += 1
    reasons = [f"events.jsonl malformed/truncated lines skipped: {bad}"] if bad else []
    if not lines:
        reasons.append(f"events.jsonl empty: {p}")
    return rows, reasons


def _ctx(row: dict) -> dict:
    return row.get("context") or {}


def detect_stage_dangling(state_dir: Path) -> list[Finding]:
    rows, _ = load_events(state_dir)
    started: dict[str, dict] = {}
    completed: set[str] = set()
    for r in rows:
        c = _ctx(r)
        sid = c.get("session_id")
        if not sid:
            continue
        if r.get("event_type") == "phase_started" and sid not in started:
            started[sid] = r
        elif r.get("event_type") == "phase_completed":
            completed.add(sid)
    out = [
        Finding("stage_dangling", sid, _ctx(r).get("kind"), r.get("ts"),
                _ctx(r).get("owner_opencode_session_id"))
        for sid, r in started.items()
        if sid not in completed
    ]
    return sorted(out, key=lambda f: (f.ts or "", f.session_id or ""))


def detect_verifier_without_builder(state_dir: Path) -> list[Finding]:
    rows, _ = load_events(state_dir)
    out = []
    for r in rows:
        c = _ctx(r)
        if (r.get("event_type") == "phase_started"
                and c.get("kind") == "stage_verify"
                and not c.get("parent_session_id")):
            out.append(Finding("verifier_without_builder", c.get("session_id"),
                               "stage_verify", r.get("ts"),
                               c.get("owner_opencode_session_id")))
    return sorted(out, key=lambda f: (f.ts or "", f.session_id or ""))


# --------------------------------------------------------------------------
# phase_retry
# --------------------------------------------------------------------------

def _parse_ts(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def detect_phase_retry(state_dir: Path, window_hours: float = 24) -> list[Finding]:
    rows, _ = load_events(state_dir)
    groups: dict[tuple[str, str], list[tuple[datetime, str, str]]] = {}
    for r in rows:
        if r.get("event_type") != "phase_started":
            continue
        c = _ctx(r)
        owner = c.get("owner_opencode_session_id")
        kind = c.get("kind")
        sid = c.get("session_id")
        ts = _parse_ts(r.get("ts"))
        if not (owner and kind and sid and ts):
            continue
        groups.setdefault((owner, kind), []).append((ts, sid, r.get("ts")))
    out = []
    for (owner, kind), items in groups.items():
        items.sort()
        for i, (t0, sid0, ts0) in enumerate(items):
            in_window = [(t, s, raw) for t, s, raw in items[i:]
                         if t - t0 <= timedelta(hours=window_hours)]
            if len(in_window) >= 2:
                ids = ", ".join(f"{s}@{raw}" for _t, s, raw in in_window)
                out.append(Finding(
                    "phase_retry", sid0, kind, ts0, owner,
                    detail=(f"{owner}/{kind} {window_hours:g}h 内 "
                            f"phase_started {len(in_window)} 次: {ids}"),
                    count=len(in_window),
                ))
                break
    return sorted(out, key=lambda f: (f.ts or "", f.owner or "", f.kind or ""))


# --------------------------------------------------------------------------
# handoff_churn
# --------------------------------------------------------------------------

def _default_db_path() -> Path:
    return Path(os.environ.get("OPENCODE_DB")
                or Path.home() / ".local/share/opencode/opencode.db")


def _session_root(con: sqlite3.Connection, sid: str) -> str:
    """上溯 session.parent_id 到根（查不到 session 表则返回 sid 自身）。"""
    try:
        seen: set[str] = set()
        cur = sid
        while cur and cur not in seen:
            seen.add(cur)
            row = con.execute("SELECT parent_id FROM session WHERE id=?", (cur,)).fetchone()
            if not row or not row[0]:
                break
            cur = row[0]
        return cur or sid
    except sqlite3.Error:
        return sid


def detect_handoff_churn(state_dir: Path, *, db_path: Path | str | None = None,
                         window_hours: float = 24,
                         handoff_dir: Path | str | None = None) -> list[Finding]:
    state = Path(state_dir)
    db = Path(db_path) if db_path is not None else _default_db_path()
    rows: list[tuple[str, str, datetime]] = []
    if db.is_file():
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            try:
                rows_q = con.execute(
                    "SELECT session_id, data, time_created FROM session_part "
                    "WHERE type='tool' AND (data LIKE '%\"handoff_resume\"%' "
                    "OR data LIKE '%\"handoff_dispatch\"%')"
                )
                for sid, data, tms in rows_q:
                    try:
                        nm = (json.loads(data or "{}") or {}).get("name")
                    except ValueError:
                        continue
                    if nm in _HANDOFF_TOOLS and tms:
                        rows.append((sid, nm, datetime.fromtimestamp(
                            tms / 1000, tz=timezone.utc)))
                rows = [(_session_root(con, sid), nm, t) for sid, nm, t in rows]
            finally:
                con.close()
        except sqlite3.Error:
            rows = []
    hdir = Path(handoff_dir) if handoff_dir is not None else state / "handoff"
    if hdir.is_dir():
        for p in sorted(hdir.iterdir()):
            if p.is_file() and p.suffix in (".json", ".md"):
                t = datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc)
                rows.append((p.stem, "handoff_file", t))
    groups: dict[str, list[tuple[datetime, str]]] = {}
    for root, nm, t in rows:
        groups.setdefault(root, []).append((t, nm))
    out = []
    for root, items in groups.items():
        items.sort()
        last_t = items[-1][0]
        in_win = [(t, nm) for t, nm in items if last_t - t <= timedelta(hours=window_hours)]
        if len(in_win) < 3:
            continue
        detail = "; ".join(f"{nm}@{t.isoformat()}" for t, nm in in_win)
        out.append(Finding("handoff_churn", root, None, in_win[0][0].isoformat(),
                           detail=detail, count=len(in_win)))
    return sorted(out, key=lambda f: (f.ts or "", f.session_id or ""))


# --------------------------------------------------------------------------
# 扫描 + CLI
# --------------------------------------------------------------------------

def scan(state_dir: Path, *, db_path: Path | str | None = None,
         window_hours: float = 24, handoff_dir: Path | str | None = None):
    """跑 4 个检测器 ⇒ (hits: dict[str, list[Finding]], skipped: list[str])。"""
    state = Path(state_dir)
    skipped: list[str] = []
    _rows, ev_reasons = load_events(state)
    skipped.extend(ev_reasons)
    if not (state / "sessions.json").is_file():
        skipped.append(f"sessions.json missing: {state / 'sessions.json'}")
    db = Path(db_path) if db_path is not None else _default_db_path()
    if not db.is_file():
        skipped.append(f"session db missing: {db} (handoff_churn skipped)")
    hits = {
        "stage_dangling": detect_stage_dangling(state),
        "verifier_without_builder": detect_verifier_without_builder(state),
        "phase_retry": detect_phase_retry(state, window_hours),
        "handoff_churn": detect_handoff_churn(
            state, db_path=db, window_hours=window_hours, handoff_dir=handoff_dir),
    }
    return hits, skipped


def _render_md(state_dir: str, hits: dict[str, list[Finding]],
               skipped: list[str]) -> str:
    total = sum(len(v) for v in hits.values())
    out = ["# 流程信号候选清单", "",
           f"> 来源：`{state_dir}`",
           f"> 候选总数：{total} 类（**候选 ≠ 结论**，需人工/AI 复核）", ""]
    out.append("| 检测器 | 候选数 |")
    out.append("|---|---|")
    for det in DETECTORS:
        out.append(f"| `{det}` | {len(hits.get(det, []))} |")
    out.append("")
    for det in DETECTORS:
        rows = hits.get(det, [])
        if not rows:
            continue
        out.append(f"## {det}（{len(rows)} 类）")
        out.append("")
        out.append("| session_id | kind | ts | owner | 次数 | 说明 |")
        out.append("|---|---|---|---|---|---|")
        for f in rows:
            detail = (f.detail or "").replace("|", "\\|")
            out.append(f"| `{f.session_id}` | {f.kind or '-'} | {f.ts or '-'} | "
                       f"{f.owner or '-'} | {f.count} | {detail} |")
        out.append("")
    if skipped:
        out.append("## skipped")
        out.append("")
        out.append("> skip ≠ pass：以下原因导致部分数据取不到证，**不得**读成「无问题」")
        for r in skipped:
            out.append(f"- skip: {r}")
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="流程状态数据 → 流程信号候选清单")
    ap.add_argument("--state-dir", default=".rddf/state")
    ap.add_argument("--db", default=None,
                    help="会话库路径（默认 $OPENCODE_DB 或 ~/.local/share/opencode/opencode.db）")
    ap.add_argument("--handoff-dir", default=None,
                    help="handoff 目录（默认 <state-dir>/handoff）")
    ap.add_argument("--window-hours", type=float, default=24)
    ap.add_argument("--detector", action="append", default=[],
                    help=f"只看某检测器（可重复）：{', '.join(DETECTORS)}")
    ap.add_argument("--top", type=int, default=40, help="每个检测器最多输出多少类")
    ap.add_argument("--min-count", type=int, default=1, help="只保留 count ≥N 的候选")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    ap.add_argument("--out", default="-")
    args = ap.parse_args(argv)

    state = Path(args.state_dir)
    hits, skipped = scan(state, db_path=args.db, window_hours=args.window_hours,
                         handoff_dir=args.handoff_dir)
    if args.detector:
        hits = {k: v for k, v in hits.items() if k in args.detector}
    hits = {k: [f for f in v if f.count >= args.min_count][: args.top]
            for k, v in hits.items()}
    for r in skipped:
        print(f"⚠️ skip: {r}", file=sys.stderr)

    if args.format == "json":
        payload = json.dumps(
            {
                "state_dir": str(state),
                "hits": {k: [asdict(f) for f in v] for k, v in hits.items()},
                "counts": {k: len(v) for k, v in hits.items()},
                "skipped": skipped,
            },
            ensure_ascii=False, sort_keys=True, indent=2,
        )
    else:
        payload = _render_md(str(state), hits, skipped)

    if args.out == "-":
        sys.stdout.write(payload)
    else:
        Path(args.out).write_text(payload, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
