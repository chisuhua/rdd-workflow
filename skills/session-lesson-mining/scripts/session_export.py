#!/usr/bin/env python3
"""把 opencode 的会话历史导出成**归一化 JSONL**（供 mine_lessons.py / 人工复核）。

为什么要先导出：会话库是 sqlite，且 V1（message/part）与 V2（session_v2/session_message）
两套 schema 并存；后续的教训挖掘与用例生成都希望吃**同一种**行格式。

用法：
    python3 session_export.py --list                     # 列出会话（id / 时间 / 目录 / 标题）
    python3 session_export.py --last 3 --out /tmp/x.jsonl
    python3 session_export.py --session ses_xxx --out -
    python3 session_export.py --since 2026-11-19 --out /tmp/x.jsonl

行格式（每行一个 part，按 (session, seq) 排序）：
    {"session","seq","msg","ts","role","agent","kind","tool","input","exit","status","text","parent_session_id"}
      kind   : text | reasoning | tool
      tool   : bash/shell/read/edit/write/...（kind=tool 时）
      input  : 命令或文件路径等（截断到 --max-text）
      exit   : shell 退出码（有则给）
      text   : 文本 / 推理 / 工具输出（截断到 --max-text）
      parent_session_id : 会话级 parent_id（子代理会话非空；根会话 / 缺列 ⇒ ""）

只用标准库；不修改会话库。
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime

DEFAULT_DB = os.path.expanduser(
    os.environ.get("OPENCODE_DB")
    or os.path.join(
        os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")),
        "opencode/opencode.db",
    )
)


def connect(db: str) -> sqlite3.Connection:
    if not os.path.exists(db):
        sys.exit(f"找不到会话库：{db}（用 --db 指定，或设 OPENCODE_DB）")
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


_TABLE_CACHE: dict[tuple[str, int], bool] = {}


def has_table(con: sqlite3.Connection, name: str) -> bool:
    """表存在性探测（按连接缓存 —— 逐消息调用时 sqlite_master 查询曾是导出热点）。"""
    key = (name, id(con))
    cached = _TABLE_CACHE.get(key)
    if cached is None:
        row = con.execute(
            "select 1 from sqlite_master where type='table' and name=?", (name,)
        ).fetchone()
        cached = _TABLE_CACHE[key] = row is not None
    return cached


def _session_has_rows(con: sqlite3.Connection, table: str, sid: str) -> bool:
    if not has_table(con, table):
        return False
    return con.execute(
        f"select 1 from {table} where session_id=? limit 1", (sid,)
    ).fetchone() is not None


def session_shape(con: sqlite3.Connection, sid: str) -> str | None:
    """按**会话**探测形态：有 session_message 行 ⇒ v2；否则有 part 行 ⇒ v1。"""
    if _session_has_rows(con, "session_message", sid):
        return "v2"
    if _session_has_rows(con, "part", sid):
        return "v1"
    return None


def iso(ms: int | None) -> str:
    if not ms:
        return ""
    return datetime.fromtimestamp(ms / 1000).strftime("%Y-%m-%d %H:%M:%S")


def _parse_day_start_ms(value: str) -> int:
    """YYYY-MM-DD → 本地时区当日 00:00:00 的 epoch ms（与 iso() 同口径）。"""
    try:
        day = datetime.strptime(value, "%Y-%m-%d")
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError(f"无效日期 {value!r}：需 YYYY-MM-DD")
    return int(day.timestamp() * 1000)


def _has_column(con: sqlite3.Connection, table: str, column: str) -> bool:
    try:
        rows = con.execute(f"PRAGMA table_info({table})").fetchall()
    except sqlite3.Error:
        return False
    return any(r[1] == column for r in rows)


def _session_parent_id(con: sqlite3.Connection, table: str, sid: str) -> str:
    """会话级 parent_id（子代理会话非空）；缺列 / NULL / 空串 ⇒ ""。"""
    if not _has_column(con, table, "parent_id"):
        return ""
    try:
        row = con.execute(f"select parent_id from {table} where id=?", (sid,)).fetchone()
    except sqlite3.Error:
        return ""
    return str(row[0] or "") if row else ""


def _collect_sessions(con: sqlite3.Connection) -> list[dict]:
    """全量会话（turns>0），按创建时间倒序。"""
    out: dict[str, dict] = {}
    if has_table(con, "session_v2") and has_table(con, "session_message"):
        rows = con.execute(
            """select s.id, s.title, s.directory, s.time_created,
                      (select count(*) from session_message m
                        where m.session_id = s.id and m.type='user') as turns
                 from session_v2 s""",
        ).fetchall()
        for r in rows:
            if r["turns"] == 0:
                continue
            out[r["id"]] = {
                "id": r["id"], "title": r["title"] or "",
                "directory": r["directory"] or "", "time": iso(r["time_created"]),
                "turns": r["turns"], "schema": "v2",
            }
    if has_table(con, "session") and has_table(con, "message"):
        rows = con.execute(
            """select s.id, s.title, s.directory, s.time_created,
                      (select count(*) from message m
                        where m.session_id = s.id and json_extract(m.data,'$.role')='user') as turns
                 from session s""",
        ).fetchall()
        for r in rows:
            if r["turns"] == 0 or r["id"] in out:
                continue
            out[r["id"]] = {
                "id": r["id"], "title": r["title"] or "",
                "directory": r["directory"] or "", "time": iso(r["time_created"]),
                "turns": r["turns"], "schema": "v1",
            }
    return sorted(out.values(), key=lambda s: s["time"], reverse=True)


def list_sessions(con: sqlite3.Connection, last: int | None) -> list[dict]:
    res = _collect_sessions(con)
    return res[: (last or 50)]


def _chunks(seq, n: int = 500):
    seq = list(seq)
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def _window_message_max(con: sqlite3.Connection, table: str, since_ms: int) -> dict[str, int]:
    """窗口内（time_created >= since_ms）有消息的会话 → 其最大消息时间。

    窗口无上界 ⇒ 该最大值就是会话的 max(message.time_created)。
    两步查询（窗口内会话 id → 每会话 max）：单条 `group by session_id` 在大库上会退化成
    扫整个 `(session_id, time_created, id)` 覆盖索引（实测 3.6GB 库 65s vs 两步 ~10s）。
    """
    if not has_table(con, table):
        return {}
    try:
        ids = {
            r[0]
            for r in con.execute(
                f"select session_id from {table} where time_created >= ?", (since_ms,)
            )
            if r[0]
        }
        out: dict[str, int] = {}
        for sid in ids:
            row = con.execute(
                f"select max(time_created) from {table} where session_id=? and time_created >= ?",
                (sid, since_ms),
            ).fetchone()
            if row and row[0] is not None:
                out[sid] = row[0]
        return out
    except sqlite3.Error:
        return {}


def _sessions_for_ids(con: sqlite3.Connection, ids: set[str]) -> list[dict]:
    """按 id 集合取会话元信息（turns>0），按创建时间倒序。"""
    if not ids:
        return []
    if len(ids) > 500:
        return [s for s in _collect_sessions(con) if s["id"] in ids]
    out: dict[str, dict] = {}
    q = ",".join("?" * len(ids))
    if has_table(con, "session_v2") and has_table(con, "session_message"):
        rows = con.execute(
            f"""select s.id, s.title, s.directory, s.time_created,
                       (select count(*) from session_message m
                         where m.session_id = s.id and m.type='user') as turns
                  from session_v2 s where s.id in ({q})""",
            tuple(ids),
        ).fetchall()
        for r in rows:
            if r["turns"] == 0:
                continue
            out[r["id"]] = {
                "id": r["id"], "title": r["title"] or "",
                "directory": r["directory"] or "", "time": iso(r["time_created"]),
                "turns": r["turns"], "schema": "v2",
            }
    if has_table(con, "session") and has_table(con, "message"):
        rows = con.execute(
            f"""select s.id, s.title, s.directory, s.time_created,
                       (select count(*) from message m
                         where m.session_id = s.id and json_extract(m.data,'$.role')='user') as turns
                  from session s where s.id in ({q})""",
            tuple(ids),
        ).fetchall()
        for r in rows:
            if r["turns"] == 0 or r["id"] in out:
                continue
            out[r["id"]] = {
                "id": r["id"], "title": r["title"] or "",
                "directory": r["directory"] or "", "time": iso(r["time_created"]),
                "turns": r["turns"], "schema": "v1",
            }
    return sorted(out.values(), key=lambda s: s["time"], reverse=True)


def select_activity_sessions(
    con: sqlite3.Connection, since_ms: int, last: int, max_sessions: int | None
):
    """按「窗口内存在消息」选会话 → 按 activity_ts 倒序 → 截断。

    返回 (sessions, fell_back, truncation_note)；truncation_note = (N, M, K) 或 None。
    """
    msg_max_v2 = _window_message_max(con, "session_message", since_ms)
    msg_max_v1 = _window_message_max(con, "message", since_ms)
    sessions = _sessions_for_ids(con, set(msg_max_v2) | set(msg_max_v1))
    has_tu = _has_column(con, "session_v2", "time_updated")
    tu: dict[str, int | None] = {}
    if has_tu:
        v2_ids = [s["id"] for s in sessions if s.get("schema") == "v2"]
        for part in _chunks(v2_ids):
            q = ",".join("?" * len(part))
            for r in con.execute(
                f"select id, time_updated from session_v2 where id in ({q})", tuple(part)
            ).fetchall():
                tu[r[0]] = r[1]
    activity: dict[str, int] = {}
    fell_back = False
    for s in sessions:
        sid = s["id"]
        if s.get("schema") == "v2":
            msg_max = msg_max_v2.get(sid) or 0
            t = tu.get(sid)
            if not t:
                fell_back = True
                activity[sid] = msg_max
            else:
                activity[sid] = max(t, msg_max)
        else:
            activity[sid] = msg_max_v1.get(sid) or 0
    selected = sorted(sessions, key=lambda s: activity.get(s["id"], 0), reverse=True)
    cap = max_sessions if max_sessions is not None else 500
    if last:
        cap = last if max_sessions is None else min(last, max_sessions)
    note = None
    if cap and cap > 0 and len(selected) > cap:
        note = (len(selected), cap, len(selected) - cap)
        selected = selected[:cap]
    return selected, fell_back, note


def _warn_truncation(note: tuple[int, int, int] | None) -> None:
    if note:
        n, m, k = note
        print(f"候选 {n} 个，按上限 {m} 截断，丢弃 {k} 个", file=sys.stderr)


def _warn_since_leaks(con: sqlite3.Connection, since: str) -> None:
    """--since 按创建时间筛选时，提示「窗口内有消息但被创建时间筛掉」的会话（不改输出/退出码）。"""
    try:
        since_ms = _parse_day_start_ms(since)
    except argparse.ArgumentTypeError:
        return
    msg_max_v2 = _window_message_max(con, "session_message", since_ms)
    msg_max_v1 = _window_message_max(con, "message", since_ms)
    sessions = _sessions_for_ids(con, set(msg_max_v2) | set(msg_max_v1))
    leaked = [s for s in sessions if s["time"][:10] < since]
    if not leaked:
        return
    leaked_v2 = [s["id"] for s in leaked if s["schema"] == "v2"]
    leaked_v1 = [s["id"] for s in leaked if s["schema"] == "v1"]
    nmsg = 0
    if leaked_v2:
        for part in _chunks(leaked_v2):
            q = ",".join("?" * len(part))
            nmsg += con.execute(
                f"select count(*) from session_message where session_id in ({q}) and time_created >= ?",
                (*part, since_ms),
            ).fetchone()[0]
    if leaked_v1:
        for part in _chunks(leaked_v1):
            q = ",".join("?" * len(part))
            nmsg += con.execute(
                f"select count(*) from message where session_id in ({q}) and time_created >= ?",
                (*part, since_ms),
            ).fetchone()[0]
    print(
        f"⚠️  --since {since} 按会话创建时间筛选，漏掉 {len(leaked)} 个窗口内仍活动的会话"
        f"（窗口内 {nmsg} 条消息）；可用 --since-activity {since} 覆盖",
        file=sys.stderr,
    )


def _out_text(content) -> str:
    """把工具的 content 数组拼成文本（V2 的 state.content / V1 的 output）。"""
    if isinstance(content, str):
        return content
    chunks = []
    if isinstance(content, list):
        for c in content:
            if isinstance(c, dict):
                if c.get("type") == "text":
                    chunks.append(c.get("text", ""))
                elif "text" in c:
                    chunks.append(str(c["text"]))
    return "\n".join(chunks)


def _clip(s: str, n: int) -> str:
    """n <= 0 ⇒ 不截断（挖掘时用 0：失败行可能出现在输出中段）。"""
    if s is None:
        return ""
    s = str(s)
    if n <= 0 or len(s) <= n:
        return s
    return s[:n] + f"…(+{len(s) - n})"


def _clip_tool(s: str, n: int, tail: int = 800) -> str:
    """工具输出保留**头 + 尾**：报错常常打在末尾（测试跑完才汇总），只截头会漏掉它。"""
    if s is None:
        return ""
    s = str(s)
    if n <= 0 or len(s) <= n:
        return s
    kept_tail = min(tail, max(len(s) - n, 0))
    return s[:n] + f"\n…(截断 {len(s) - n - kept_tail} 字)…\n" + (s[-kept_tail:] if kept_tail else "")


def _session_parts_by_msg(con: sqlite3.Connection, sid: str) -> dict[str, dict[int, dict[str, object]]]:
    """一个会话的 session_part 行一次性载入（按 message_id → ordinal）。

    逐消息查一次 session_part 是导出热点（实测 3.6GB 库 ~2000 行导出要 40-90s）。
    """
    if not has_table(con, "session_part"):
        return {}
    out: dict[str, dict[int, dict[str, object]]] = {}
    for r in con.execute(
        "select message_id, ordinal, data from session_part "
        "where session_id=? order by message_id, ordinal",
        (sid,),
    ).fetchall():
        out.setdefault(r["message_id"], {})[r["ordinal"]] = json.loads(r["data"] or "{}")
    return out


def _message_parts(data: dict, parts: dict[int, dict[str, object]] | None) -> list[tuple[int, dict]]:
    """V2 正文来源 = 内联 content[] ∪ session_part 行（键 = ordinal，去重）。"""
    inline = data.get("content") or []
    if not parts:
        return list(enumerate(inline))
    merged = {i: part for i, part in enumerate(inline)}
    merged.update(parts)
    return [(k, merged[k]) for k in sorted(merged)]


def export_v2(con, sessions: list[str], max_text: int, include_reasoning: bool):
    for sid in sessions:
        rows = con.execute(
            """select id, type, seq, time_created, data from session_message
                where session_id=? order by seq""",
            (sid,),
        ).fetchall()
        parts_by_msg = _session_parts_by_msg(con, sid)
        parent_session_id = _session_parent_id(con, "session_v2", sid)
        for r in rows:
            data = json.loads(r["data"] or "{}")
            role = r["type"]
            agent = data.get("agent", "")

            # ⚠ user 行没有 content 数组，正文在 data.text 里（V2 实测）。
            #   初版只遍历 content ⇒ 用户消息全被丢掉 ⇒ 纠正类检测器恒零。
            if role == "user":
                text = data.get("text") or _out_text(data.get("content"))
                if text:
                    yield {
                        "session": sid,
                        "seq": r["seq"],
                        "msg": r["id"],
                        "ts": r["time_created"],
                        "role": role,
                        "agent": agent,
                        "kind": "text",
                        "tool": "",
                        "input": "",
                        "exit": None,
                        "status": "",
                        "text": _clip(text, max_text),
                        "parent_session_id": parent_session_id,
                    }
                continue

            for _ord, part in _message_parts(data, parts_by_msg.get(r["id"])):
                kind = part.get("type")
                if kind == "reasoning" and not include_reasoning:
                    continue
                rec = {
                    "session": sid,
                    "seq": r["seq"],
                    "msg": r["id"],
                    "ts": r["time_created"],
                    "role": role,
                    "agent": agent,
                    "kind": kind,
                    "tool": "",
                    "input": "",
                    "exit": None,
                    "status": "",
                    "text": "",
                    "parent_session_id": parent_session_id,
                }
                if kind == "text":
                    rec["text"] = _clip(part.get("text", ""), max_text)
                elif kind == "reasoning":
                    rec["text"] = _clip(part.get("text", ""), max_text)
                elif kind == "tool":
                    st = part.get("state") or {}
                    rec["tool"] = part.get("name", "")
                    rec["status"] = st.get("status", "")
                    inp = st.get("input") or {}
                    if isinstance(inp, dict):
                        rec["input"] = _clip(
                            inp.get("command")
                            or inp.get("filePath")
                            or inp.get("path")
                            or json.dumps(inp, ensure_ascii=False),
                            max_text,
                        )
                    rec["exit"] = (st.get("metadata") or {}).get("exit")
                    if st.get("status") == "error":
                        rec["text"] = _clip(str(st.get("error", "")), max_text)
                    else:
                        rec["text"] = _clip_tool(_out_text(st.get("content")), max_text)
                else:
                    continue
                yield rec


def _silent_empty(con: sqlite3.Connection, sid: str, rows: list[dict]) -> bool:
    if not has_table(con, "session_message"):
        return False
    n = con.execute(
        "select count(*) from session_message where session_id=?", (sid,)
    ).fetchone()[0]
    if not n:
        return False
    return all(r.get("role") == "user" for r in rows)


def export_v1(con, sessions: list[str], max_text: int, include_reasoning: bool):
    for sid in sessions:
        rows = con.execute(
            """select p.id, p.time_created, p.data, m.data as mdata
                 from part p join message m on m.id = p.message_id
                where p.session_id=? order by p.time_created, p.id""",
            (sid,),
        ).fetchall()
        parent_session_id = _session_parent_id(con, "session", sid)
        for i, r in enumerate(rows):
            part = json.loads(r["data"] or "{}")
            mdata = json.loads(r["mdata"] or "{}")
            kind = part.get("type")
            if kind == "reasoning" and not include_reasoning:
                continue
            if kind not in ("text", "reasoning", "tool"):
                continue
            rec = {
                "session": sid,
                "seq": i,
                "msg": "",
                "ts": r["time_created"],
                "role": mdata.get("role", ""),
                "agent": mdata.get("agent", ""),
                "kind": kind,
                "tool": "",
                "input": "",
                "exit": None,
                "status": "",
                "text": "",
                "parent_session_id": parent_session_id,
            }
            if kind == "tool":
                st = part.get("state") or {}
                rec["tool"] = part.get("tool", "")
                rec["status"] = st.get("status", "")
                inp = st.get("input") or {}
                rec["input"] = _clip(
                    (inp.get("command") if isinstance(inp, dict) else None)
                    or json.dumps(inp, ensure_ascii=False),
                    max_text,
                )
                rec["exit"] = (st.get("metadata") or {}).get("exit")
                rec["text"] = (
                    _clip(str(st.get("error", "")), max_text)
                    if st.get("status") == "error"
                    else _clip_tool(_out_text(st.get("output") or st.get("content")), max_text)
                )
            else:
                rec["text"] = _clip(part.get("text", ""), max_text)
            yield rec


def main() -> int:
    ap = argparse.ArgumentParser(description="导出 opencode 会话历史为归一化 JSONL")
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--list", action="store_true", help="列出会话后退出")
    ap.add_argument("--session", action="append", default=[], help="会话 id（可重复）")
    ap.add_argument("--last", type=int, default=0, help="最近 N 个会话")
    ap.add_argument("--since", default="", help="只导出该日期之后创建的会话（YYYY-MM-DD）")
    ap.add_argument(
        "--since-activity",
        type=_parse_day_start_ms,
        default=None,
        metavar="YYYY-MM-DD",
        help="只导出窗口内仍有消息（活动）的会话（本地时区当日 00:00 起）",
    )
    ap.add_argument(
        "--max-sessions",
        type=int,
        default=None,
        help="候选会话上限（默认 500；0 = 不截断）",
    )
    ap.add_argument("--out", default="-", help="输出文件（- = stdout）")
    ap.add_argument("--max-text", type=int, default=2000)
    ap.add_argument("--include-reasoning", action="store_true")
    args = ap.parse_args()

    try:
        con = connect(args.db)
        if args.list:
            for s in list_sessions(con, args.last or 30):
                print(f"{s['id']}\t{s['time']}\t{s['turns']:>4} turns\t{s['directory']}\t{s['title'][:60]}")
            return 0

        sessions = list(args.session)
        if (
            args.since_activity is not None
            or args.since
            or args.last
            or args.max_sessions is not None
        ):
            if args.since_activity is not None:
                cand, fell_back, trunc = select_activity_sessions(
                    con, args.since_activity, args.last, args.max_sessions
                )
                if fell_back:
                    print(
                        "⚠️  session_v2 缺 time_updated 列（或值为 0/NULL）⇒ 活动时间回落到 max(message.time_created)",
                        file=sys.stderr,
                    )
                _warn_truncation(trunc)
                if args.since:
                    cand = [s for s in cand if s["time"][:10] >= args.since]
            elif args.max_sessions is not None:
                all_s = _collect_sessions(con)
                cap = args.max_sessions
                if args.last:
                    cap = min(args.last, cap) if cap > 0 else cap
                if cap and cap > 0 and len(all_s) > cap:
                    _warn_truncation((len(all_s), cap, len(all_s) - cap))
                    all_s = all_s[:cap]
                cand = all_s
                if args.since:
                    cand = [s for s in cand if s["time"][:10] >= args.since]
                    _warn_since_leaks(con, args.since)
            else:
                cand = list_sessions(con, args.last or 500)
                if args.since:
                    cand = [s for s in cand if s["time"][:10] >= args.since]
                    _warn_since_leaks(con, args.since)
            for s in cand:
                if s["id"] not in sessions:
                    sessions.append(s["id"])
        if not sessions:
            if args.since_activity is not None:
                sys.exit("没有选中会话：--since-activity 窗口内无活动会话（或先 --list 看看）")
            sys.exit("没有选中会话：用 --session / --last / --since 指定（或先 --list 看看）")

        buf = []
        silent: list[str] = []
        for sid in sessions:
            shape = session_shape(con, sid)
            if shape == "v2":
                gen = export_v2
            elif shape == "v1":
                gen = export_v1
            else:
                print(f"⚠️  会话 {sid}: session_message / part 均无行 ⇒ 跳过", file=sys.stderr)
                continue
            rows = list(gen(con, [sid], args.max_text, args.include_reasoning))
            if _silent_empty(con, sid, rows):
                silent.append(sid)
                print(
                    f"⚠️  会话 {sid}: session_message 有行却只导出 user 行 / 0 行 "
                    f"（{len(rows)} 行）—— 形状探测可能失效",
                    file=sys.stderr,
                )
            buf.extend(rows)
        payload = "\n".join(
            json.dumps(rec, ensure_ascii=False) for rec in buf
        ) + ("\n" if buf else "")
        if args.out == "-":
            sys.stdout.write(payload)
        else:
            os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(payload)
            print(f"导出 {len(buf)} 行 → {args.out}", file=sys.stderr)
        if silent:
            return 1
        return 0
    except sqlite3.Error as exc:
        print(f"❌ 会话库读取失败：{exc}", file=sys.stderr)
        return 1
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"❌ 会话数据畸形（JSON 解析失败）：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
