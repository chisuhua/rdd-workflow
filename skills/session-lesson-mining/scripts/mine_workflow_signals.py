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
import math
import os
import sqlite3
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

DETECTORS = ("stage_dangling", "verifier_without_builder", "phase_retry", "handoff_churn")
_HANDOFF_TOOLS = ("handoff_resume", "handoff_dispatch")

# ── 规模维度（2027-01-02）─────────────────────────────────────────────────
# 判定逻辑是毫秒级；瓶颈在 `handoff_churn` 对会话库 `session_part` 的扫描：
# 真实会话库（3.8 GB / 421,446 行 / 238,013 tool 行）上「一条无界 data LIKE 全表扫描」
# 实测需数分钟（30k 行 ≈ 19.4 s ⇒ 全表 ≈ 4.5 min，且无 type/data 索引）。
# ⇒ 扫描按 `rowid` 区间分块（每块 SQL 带边界条件）+ deadline + 早停，
#    超时/DB 不可用 ⇒ **显式失败**（非 0 退出码 + skipped 原因），不得静默空表。
DEFAULT_SCAN_TIMEOUT_SECONDS = 600.0
SCAN_CHUNK_ROWS = 20_000
MAX_SCAN_CHUNKS = 2_000
_LIKE_RESUME = '%"handoff_resume"%'
_LIKE_DISPATCH = '%"handoff_dispatch"%'


class SignalScanError(RuntimeError):
    """流程信号扫描的硬失败（DB 不可用 / 扫描超时）—— 取不到证，不得读成「无信号」。"""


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


def _session_parents(con: sqlite3.Connection) -> dict[str, str | None]:
    """一次读完 `session` 表的 parent 映射 ⇒ 上溯不再 N+1 查询。

    `session` 表在本机只有 153 行（会话库 3.8 GB）⇒ 一次全表读 + 内存查表
    比「每条命中行查一次」快一个数量级。语义不变：查不到 / parent_id 为空 ⇒ 停在当前 id。
    """
    return {row[0]: row[1] for row in con.execute("SELECT id, parent_id FROM session")}


def _session_root_from(parents: dict[str, str | None], sid: str) -> str:
    """沿 parent_id 上溯到根（查不到即自身）—— 与旧 `_session_root` 同语义。"""
    seen: set[str] = set()
    cur = sid
    while cur and cur not in seen:
        seen.add(cur)
        parent = parents.get(cur)
        if not parent:
            break
        cur = parent
    return cur or sid


def _scan_tool_rows(con: sqlite3.Connection, parents: dict[str, str | None],
                    deadline: float | None) -> tuple[list[tuple[str, str, datetime]], bool]:
    """按 `rowid` 区间分块扫描 tool 行 ⇒ (rows, truncated)。

    - 每块 SQL 都带 `rowid >= ? AND rowid <= ?` 边界条件（不得是无界全表 LIKE）；
      分块切的是**扫描空间**（不是命中行数）⇒ 每行只被扫一次，且块边界可判定。
    - 块间检查 deadline；块内用 `set_progress_handler` 中断（回调返回 1 ⇒ sqlite 中断语句）。
      ⚠ 回调内**抛异常不会传播**（sqlite3 会转成 `OperationalError: interrupted`）
      ⇒ 用标志位区分「deadline 中断」与其它中断。
    - truncated=True ⇒ 命中集合**不完整**，调用方必须显式报告。
    """
    lo, hi = con.execute("SELECT MIN(rowid), MAX(rowid) FROM session_part").fetchone()
    if lo is None:
        return [], False
    span = max(1, int(hi) - int(lo) + 1)
    n_chunks = min(MAX_SCAN_CHUNKS, max(1, math.ceil(span / SCAN_CHUNK_ROWS)))
    step = math.ceil(span / n_chunks)
    out: list[tuple[str, str, datetime]] = []
    truncated = False
    aborted = {"deadline": False}

    def _progress() -> int:
        if deadline is not None and time.monotonic() > deadline:
            aborted["deadline"] = True
            return 1  # 中断当前语句
        return 0

    con.set_progress_handler(_progress, 10_000)
    try:
        for start in range(int(lo), int(hi) + 1, step):
            if deadline is not None and time.monotonic() > deadline:
                truncated = True
                break
            end = min(start + step - 1, int(hi))
            sql = ("SELECT rowid, session_id, data, time_created FROM session_part "
                   "WHERE rowid >= ? AND rowid <= ? AND type='tool' "
                   "AND (data LIKE ? OR data LIKE ?) ORDER BY rowid")
            try:
                for _rowid, sid, data, tms in con.execute(
                        sql, (start, end, _LIKE_RESUME, _LIKE_DISPATCH)):
                    try:
                        nm = (json.loads(data or "{}") or {}).get("name")
                    except ValueError:
                        continue
                    if nm in _HANDOFF_TOOLS and tms:
                        out.append((_session_root_from(parents, sid), nm,
                                    datetime.fromtimestamp(tms / 1000, tz=timezone.utc)))
            except sqlite3.OperationalError:
                if aborted["deadline"]:
                    truncated = True
                    break
                raise
    finally:
        con.set_progress_handler(None, 0)
    return out, truncated


def _fail(errors: list[str] | None, reason: str) -> None:
    """硬失败出口：`errors` 为 None ⇒ 直接抛（调用者不许静默拿到空表）。"""
    if errors is None:
        raise SignalScanError(reason)
    errors.append(reason)


def detect_handoff_churn(state_dir: Path, *, db_path: Path | str | None = None,
                         window_hours: float = 24,
                         handoff_dir: Path | str | None = None,
                         scan_timeout: float | None = None,
                         errors: list[str] | None = None) -> list[Finding]:
    """会话族 handoff 往返检测（≥3 次往返 ⇒ 候选）。

    `errors` 为 None ⇒ 硬失败（DB 不可用 / 扫描超时）直接抛 `SignalScanError`；
    传入 list ⇒ 硬失败写进该 list（CLI 侧据此置非 0 退出码 + skipped 原因）。
    DB 文件**不存在** = 缺证（不抛、不写 errors；退出码仍 0 —— skip ≠ pass，但缺证不是失败）。
    """
    state = Path(state_dir)
    db = Path(db_path) if db_path is not None else _default_db_path()
    rows: list[tuple[str, str, datetime]] = []
    if db.is_file():
        deadline = None if scan_timeout is None else time.monotonic() + float(scan_timeout)
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        except sqlite3.Error as e:
            _fail(errors, f"handoff_churn: session db unavailable ({e})")
        else:
            try:
                parents = _session_parents(con)
                tool_rows, truncated = _scan_tool_rows(con, parents, deadline)
                rows.extend(tool_rows)
                if truncated:
                    _fail(errors, "handoff_churn: 扫描超时/已截断（命中集合不完整）")
            except sqlite3.Error as e:
                _fail(errors, f"handoff_churn: session db error ({e})")
            finally:
                con.close()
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
         window_hours: float = 24, handoff_dir: Path | str | None = None,
         detectors: tuple[str, ...] | list[str] | None = None,
         scan_timeout: float | None = None,
         failures: list[str] | None = None):
    """跑**被选中**的检测器 ⇒ (hits: dict[str, list[Finding]], skipped: list[str])。

    剪枝在**副作用之前**发生：未选中 `handoff_churn` ⇒ 不打开 sqlite、不扫描会话库
    （2027-01-02 实测：真实 3.8 GB 会话库上全表扫描需数分钟，而 0.00 s 级检测器
    不该为它买单）。`hits` 恒含全部 4 个 key（未选中者 = []）。

    `failures` 收硬失败原因（DB 不可用 / 扫描超时）⇒ CLI 据此置非 0 退出码。
    """
    state = Path(state_dir)
    selected = tuple(detectors) if detectors else DETECTORS
    skipped: list[str] = []
    errors: list[str] = []
    hits: dict[str, list[Finding]] = {d: [] for d in DETECTORS}
    if any(d in selected for d in ("stage_dangling", "verifier_without_builder", "phase_retry")):
        _rows, ev_reasons = load_events(state)
        skipped.extend(ev_reasons)
        if not (state / "sessions.json").is_file():
            skipped.append(f"sessions.json missing: {state / 'sessions.json'}")
    if "stage_dangling" in selected:
        hits["stage_dangling"] = detect_stage_dangling(state)
    if "verifier_without_builder" in selected:
        hits["verifier_without_builder"] = detect_verifier_without_builder(state)
    if "phase_retry" in selected:
        hits["phase_retry"] = detect_phase_retry(state, window_hours)
    if "handoff_churn" in selected:
        db = Path(db_path) if db_path is not None else _default_db_path()
        if not db.is_file():
            skipped.append(f"session db missing: {db} (handoff_churn skipped)")
        hits["handoff_churn"] = detect_handoff_churn(
            state, db_path=db, window_hours=window_hours, handoff_dir=handoff_dir,
            scan_timeout=scan_timeout, errors=errors)
    if errors:
        skipped.extend(errors)
        if failures is not None:
            failures.extend(errors)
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
    ap.add_argument("--detector", action="append", default=[], choices=DETECTORS,
                    help=f"只看某检测器（可重复）：{', '.join(DETECTORS)}")
    ap.add_argument("--scan-timeout-seconds", type=float, default=DEFAULT_SCAN_TIMEOUT_SECONDS,
                    help="handoff_churn 扫描的 deadline（秒）；超时 ⇒ 显式失败（非 0 + skipped 原因）")
    ap.add_argument("--top", type=int, default=40, help="每个检测器最多输出多少类")
    ap.add_argument("--min-count", type=int, default=1, help="只保留 count ≥N 的候选")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    ap.add_argument("--out", default="-")
    args = ap.parse_args(argv)

    state = Path(args.state_dir)
    failures: list[str] = []
    hits, skipped = scan(state, db_path=args.db, window_hours=args.window_hours,
                         handoff_dir=args.handoff_dir,
                         detectors=tuple(args.detector) or None,
                         scan_timeout=args.scan_timeout_seconds,
                         failures=failures)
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
    # 硬失败（DB 不可用 / 扫描超时）⇒ 非 0：缺证（DB 文件不存在）仍是 0（skip ≠ pass，
    # 但缺证不是失败）；「取不到证且已尝试」必须显式失败，不得与「无信号」同形。
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
