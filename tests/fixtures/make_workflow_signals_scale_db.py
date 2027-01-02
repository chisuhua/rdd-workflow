#!/usr/bin/env python3
"""构造「规模级」流程信号会话库（tool 行 N 行 + 少量 handoff 命中）。

用途：给 `skills/session-lesson-mining/scripts/mine_workflow_signals.py` 的规模维度用例
提供**有界、可复现、体积可控**的输入（见 improvement 的 AC-1 / AC-6）。

规模维度 = **行数**（默认 200k tool 行，与真实会话库的 238k tool 行同量级）；
单行 payload 刻意压到 ~120 B ⇒ 200k 行 ≈ 25 MB
—— 目的是把「行数规模」与「blob 体积」两个维度**分开**，避免一个用例同时压两个维度。

用法：
    python3 make_workflow_signals_scale_db.py --out /tmp/scale.db --tool-rows 200000 --hits 6
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

_BASE_MS = 1_700_000_000_000
_BATCH = 5000


def build(out: Path, tool_rows: int, hits: int) -> None:
    """写出会话库：`session` 1 行 + `session_part` `tool_rows` 行（其中 `hits` 行是 handoff 工具）。"""
    if out.exists():
        out.unlink()
    out.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(out)
    con.execute("CREATE TABLE session (id text PRIMARY KEY, parent_id text)")
    con.execute(
        "CREATE TABLE session_part (message_id text, session_id text, ordinal integer,"
        " type text, time_created integer, time_updated integer, data text,"
        " PRIMARY KEY(message_id, ordinal))"
    )
    con.execute("INSERT INTO session VALUES ('ses_scale', NULL)")
    # 命中行均匀分布在库内 ⇒ 命中集合跨整个扫描空间（早停会漏掉尾部命中 ⇒ 可被测出）
    hit_at = {int(tool_rows * (i + 1) / (hits + 1)) for i in range(hits)}
    rows: list[tuple] = []
    for i in range(tool_rows):
        name = "handoff_resume" if i in hit_at else "bash"
        payload = json.dumps(
            {"name": name, "state": {"status": "completed", "input": {"command": "x" * 40}}},
            ensure_ascii=False,
        )
        ts = _BASE_MS + i * 1000
        rows.append((f"m{i}", "ses_scale", 0, "tool", ts, ts, payload))
        if len(rows) >= _BATCH:
            con.executemany("INSERT INTO session_part VALUES (?,?,?,?,?,?,?)", rows)
            rows = []
    if rows:
        con.executemany("INSERT INTO session_part VALUES (?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()


def main() -> int:
    ap = argparse.ArgumentParser(description="生成规模级流程信号会话库")
    ap.add_argument("--out", required=True, help="输出 sqlite 文件路径")
    ap.add_argument("--tool-rows", type=int, default=200_000, help="tool 行数（规模维度）")
    ap.add_argument("--hits", type=int, default=6, help="其中 handoff 工具命中行数")
    args = ap.parse_args()
    build(Path(args.out), args.tool_rows, args.hits)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
