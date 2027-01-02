#!/usr/bin/env python3
"""每日候选渲染器：候选 JSON ⇒ ① 仓内候选清单 md ② issue body。

**候选 ≠ 结论**：清单里的每条仍需人工/AI 复核后才可立项（`add-improve` / `rdd-planner`）。

存在的理由（2027-01-02 实测）：每日产出此前只带一张「检测器 × 候选数」计数表，
候选本体躺在 `/tmp`，`from_issue` 生成的草稿全是占位符 ⇒ i17 / i18 两轮候选被推迟。
本脚本把候选**渲染进仓内**（`.rddf/reviews/<date>-lesson-mining-improvement-candidates.md`）
并产出**带候选的 issue body** ⇒ 评审者不必访问 `/tmp` 即可决定。

契约（与 SKILL.md P6 同形）：
- 清单落 `.rddf/reviews/<date>-lesson-mining-improvement-candidates.md`（同日重跑 = 覆盖 ⇒ 逐字相同）。
- 每条候选带 `detector` / `session_id` / `ts`；单条 ≤200 字符；证据片段 ≤60 字符；
  绝对路径前缀去除；`|` 转义。
- issue body = Top-10（族内命中数降序，平手按 detector 名升序）+ 清单指针；
  写侧上限 6000 字符（`from_issue.py` 的 4000 是**读**侧截断，与此无关），
  超限按**条目边界**截断 + 显式截断说明。
- 流程信号输入缺失 / DB 不可用 / 超时 ⇒ 该分区渲染为 `skipped` + 原因，**不得**渲染成「0 条」。

用法：
    python3 render_daily_candidates.py --lessons-json lessons.json \\
        --signals-json signals.json --date 2027-01-02 --format list
    python3 render_daily_candidates.py --lessons-json lessons.json \\
        --date 2027-01-02 --format body
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

CANDIDATE_MAX_CHARS = 200
EVIDENCE_MAX_CHARS = 60
WHY_MAX_CHARS = 40
BODY_MAX_CHARS = 6000
BODY_TOP_N = 10
LIST_NAME = "{date}-lesson-mining-improvement-candidates.md"

# 绝对路径前缀 ⇒ 一律替换（issue body 与清单都不允许出现绝对路径）
_ABS_PATH_RE = re.compile(r"/(?:home|Users|root|workspace|tmp|var|opt)/[^\s'\"]*")
_WS_RE = re.compile(r"\s+")

# 硬失败判定（与 mine_workflow_signals.py 的 skip 文案耦合）：
#   A1 的硬失败一律带 `handoff_churn: ` 前缀；缺证 skip（events.jsonl missing 等）不带。
_HARD_FAIL_TOKENS = ("扫描超时", "已截断", "db error", "db unavailable")


def _clean(text: str) -> str:
    """折叠空白 + 去绝对路径前缀 + 转义 `|`。"""
    s = _WS_RE.sub(" ", text or "").strip()
    s = _ABS_PATH_RE.sub("…/", s)
    return s.replace("|", "\\|")


def _clip(text: str, limit: int) -> str:
    """裁剪到 limit 字符（超长以 `…` 结尾）。"""
    s = _clean(text)
    return s if len(s) <= limit else s[: limit - 1] + "…"


def _normalize(text: str) -> str:
    """同型键的归一化口径（与 mine_lessons.py::_agg_key 一致：空白折叠）。"""
    return _WS_RE.sub(" ", text or "").strip()


def _is_hard_failure(reason: str) -> bool:
    """硬失败 = A1 的 `handoff_churn: ` 前缀 + 关键词（超时/截断/db 错误）。"""
    if reason.startswith("handoff_churn: "):
        return True
    return any(tok in reason for tok in _HARD_FAIL_TOKENS)


def _load_json(path: str | Path | None) -> tuple[dict | None, str | None]:
    """读 JSON ⇒ (payload, error_reason)。不存在 / 不可解析 ⇒ (None, 原因)。"""
    if path is None:
        return None, None
    p = Path(path)
    if not p.is_file():
        return None, f"输入不存在：{p}"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return None, f"输入不可解析：{p}（{e}）"
    if not isinstance(data, dict):
        return None, f"输入形状非法（期望 JSON 对象）：{p}"
    return data, None


def _load_ts_index(path: str | Path | None) -> dict[tuple[str, int], object]:
    """会话导出 JSONL ⇒ {(session, seq): ts}（**只**用于补齐文本候选的 ts）。"""
    index: dict[tuple[str, int], object] = {}
    if path is None:
        return index
    p = Path(path)
    if not p.is_file():
        return index
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return index
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if not isinstance(rec, dict):
            continue
        sess, seq, ts = rec.get("session"), rec.get("seq"), rec.get("ts")
        if sess is None or seq is None or ts is None:
            continue
        try:
            index[(str(sess), int(seq))] = ts
        except (TypeError, ValueError):
            continue
    return index


def _split_loc(loc: str) -> tuple[str, int | None]:
    """`session#seqN` ⇒ (session, seq)。"""
    if not loc:
        return ("unknown", None)
    head, _, tail = loc.partition("#")
    seq = None
    if tail.startswith("seq"):
        try:
            seq = int(tail[3:])
        except ValueError:
            seq = None
    return (head or "unknown", seq)


def _candidates(lessons: dict | None, signals: dict | None,
                ts_index: dict | None = None) -> list[dict]:
    """⇒ 统一候选列表：{detector, count, session_id, ts, why, evidence, source}。"""
    out: list[dict] = []
    for det, rows in (lessons or {}).items():
        if det.startswith("_") or not isinstance(rows, list):
            continue
        for c in rows:
            if not isinstance(c, dict):
                continue
            sess, seq = _split_loc(c.get("first") or "")
            ts: object = "unknown"
            if ts_index and seq is not None:
                ts = ts_index.get((sess, seq), "unknown")
            out.append({"detector": c.get("detector") or det, "count": c.get("count") or 1,
                        "session_id": sess, "ts": ts,
                        "why": c.get("why") or "", "evidence": c.get("evidence") or "",
                        "source": "lessons"})
    for det, rows in ((signals or {}).get("hits") or {}).items():
        if not isinstance(rows, list):
            continue
        for f in rows:
            if not isinstance(f, dict):
                continue
            out.append({"detector": f.get("detector") or det, "count": f.get("count") or 1,
                        "session_id": f.get("session_id") or "unknown",
                        "ts": f.get("ts") or "unknown",
                        "why": f.get("kind") or "", "evidence": f.get("detail") or "",
                        "source": "signals"})
    return out


def _sort_key(c: dict) -> tuple:
    """族内命中数降序；平手按 detector 名升序（AC-3）。"""
    return (-int(c.get("count") or 0), str(c.get("detector") or ""))


def _render_item(c: dict) -> str:
    """单条候选行（≤200 字符；证据片段 ≤60 字符；绝对路径已去；`|` 已转义）。"""
    ev = _clip(c.get("evidence") or "", EVIDENCE_MAX_CHARS)
    head = (f"`{c['detector']}` · {c['session_id']} · ts={c['ts']} · count={c['count']}")
    tail = f" · {_clip(c.get('why') or '', WHY_MAX_CHARS)} — {ev}"
    line = f"{head}{tail}"
    return line if len(line) <= CANDIDATE_MAX_CHARS else line[: CANDIDATE_MAX_CHARS - 1] + "…"


def _dup_pointer(c: dict, date: str) -> str:
    """同型候选的指针行（不新开条目）。"""
    return (f"⚠️ 重复自 `{date}`：`{c['detector']}` 同型候选（count={c['count']}）"
            f" —— 不新开条目")


def collect_history(reviews_dir: Path | str, suggestions_file: Path | str | None = None,
                    *, exclude_date: str | None = None) -> list[tuple[str, str]]:
    """扫描历史清单 + 提案池 ⇒ [(指针日期, 文本)]。

    ⚠ **排除当日文件**：否则同日重跑会把自己当历史 ⇒ 全部候选变「重复」⇒ 破坏幂等。
    历史文件**只读**（不改写）。
    """
    out: list[tuple[str, str]] = []
    d = Path(reviews_dir)
    if d.is_dir():
        for f in sorted(d.glob("*-lesson-mining-improvement-candidates.md")):
            date = f.name.split("-lesson-mining", 1)[0]
            if exclude_date and date == exclude_date:
                continue
            try:
                out.append((date, f.read_text(encoding="utf-8", errors="replace")))
            except OSError:
                continue
    if suggestions_file:
        p = Path(suggestions_file)
        if p.is_file():
            try:
                out.append(("improvement-suggestions", p.read_text(encoding="utf-8", errors="replace")))
            except OSError:
                pass
    return out


def _find_duplicate(c: dict, histories: list[tuple[str, str]]) -> str | None:
    """同型命中 ⇒ 指针日期（历史文件含该 detector 与归一化证据 ⇒ 判为同型）。"""
    ev = _normalize(_clip(c.get("evidence") or "", EVIDENCE_MAX_CHARS))
    det_mark = f"`{c['detector']}`"
    for date, text in histories:
        if det_mark not in text:
            continue
        if ev and ev in _normalize(text):
            return date
    return None


def _dedup(cands: list[dict], histories: list[tuple[str, str]]) -> tuple[list[dict], list[tuple[dict, str]]]:
    """⇒ (保留候选, [(候选, 指针日期)])。"""
    kept: list[dict] = []
    dups: list[tuple[dict, str]] = []
    for c in cands:
        date = _find_duplicate(c, histories)
        if date:
            dups.append((c, date))
        else:
            kept.append(c)
    return kept, dups


def _signals_status(signals: dict | None, signals_error: str | None) -> tuple[str, list[str]]:
    """⇒ (状态, skip 原因列表)；状态 ∈ {ok, missing, failed}。"""
    if signals is None:
        return ("missing", [signals_error or "流程信号输入缺失"])
    reasons = [r for r in (signals.get("skipped") or []) if isinstance(r, str) and r]
    hard = [r for r in reasons if _is_hard_failure(r)]
    if hard:
        return ("failed", hard)
    return ("ok", reasons)


def render_list(*, lessons, signals, signals_error, date, histories, ts_index=None) -> str:
    """候选清单 md（两分区 + 「候选 ≠ 结论」声明 + skipped 段）。"""
    status, reasons = _signals_status(signals, signals_error)
    cands = sorted(_candidates(lessons, signals if status == "ok" else None, ts_index),
                   key=_sort_key)
    kept, dups = _dedup(cands, histories)
    text_cands = [c for c in kept if c["source"] == "lessons"]
    signal_cands = [c for c in kept if c["source"] == "signals"]

    lines = [f"# 改进提案候选清单（{date}）", "",
             "> **候选 ≠ 结论**：以下每条只是候选，仍需走 `add-improve` / `rdd-planner` 的",
             "> 人工复核后才可立项；机器只负责把候选**摆到看得见的地方**。",
             "> 来源：`mine_lessons.py`（文本线）+ `mine_workflow_signals.py`（流程信号线）。",
             "> 生成器：`skills/session-lesson-mining/scripts/render_daily_candidates.py`。", ""]

    lines.append(f"## 文本候选（{len(text_cands)}）")
    lines.append("")
    if text_cands:
        for c in text_cands:
            lines.append(f"- {_render_item(c)}")
    else:
        lines.append("- （无候选）")
    lines.append("")

    lines.append("## 流程信号候选" if status != "ok" else f"## 流程信号候选（{len(signal_cands)}）")
    lines.append("")
    if status == "ok":
        if signal_cands:
            for c in signal_cands:
                lines.append(f"- {_render_item(c)}")
        else:
            lines.append("- （无候选）")
        if reasons:
            lines.append("")
            lines.append("> skipped（取不到证，不得读成「无问题」）：")
            for r in reasons:
                lines.append(f"> - skip: {r}")
    else:
        head = "流程信号输入缺失" if status == "missing" else "流程信号不可用"
        lines.append(f"> skipped：{head} —— **不得**读成「0 条流程信号候选」。")
        for r in reasons:
            lines.append(f"> - skip: {r}")
    lines.append("")

    if dups:
        lines.append("## 同型候选（已在册，不新开条目）")
        lines.append("")
        for c, date in dups:
            lines.append(f"- {_dup_pointer(c, date)}")
        lines.append("")

    return "\n".join(lines).rstrip("\n") + "\n"


def render_body(*, lessons, signals, signals_error, date, top=BODY_TOP_N,
                max_chars=BODY_MAX_CHARS, histories=None, ts_index=None) -> str:
    """issue body：Top-N 候选 + 清单指针；超上限按**条目边界**截断 + 显式说明。"""
    status, reasons = _signals_status(signals, signals_error)
    cands = sorted(_candidates(lessons, signals if status == "ok" else None, ts_index),
                   key=_sort_key)
    kept, dups = _dedup(cands, histories or [])
    picked = kept[:top]

    lines = [f"# 每日候选（{date}）", "",
             "> **候选 ≠ 结论**：每条仍需人工/AI 复核后才可立项（`add-improve` / `rdd-planner`）。",
             f"> 完整清单：`.rddf/reviews/{LIST_NAME.format(date=date)}`", ""]
    if status != "ok":
        head = "流程信号输入缺失" if status == "missing" else "流程信号不可用"
        lines.append(f"> skipped：{head} —— **不得**读成「0 条流程信号候选」。")
        for r in reasons:
            lines.append(f"> - skip: {r}")
        lines.append("")
    for i, c in enumerate(picked, 1):
        lines.append(f"{i}. {_render_item(c)}")
    if dups:
        lines.append("")
        lines.append("> 同型候选已在册（不新开条目）：")
        for c, date in dups:
            lines.append(f"> - {_dup_pointer(c, date)}")
    if len(kept) > len(picked):
        lines += ["", f"> 截断说明：真实 {len(kept)} 条候选，此处仅列前 {len(picked)} 条。"]
    body = "\n".join(lines).rstrip("\n") + "\n"
    if len(body) <= max_chars:
        return body

    # 超上限 ⇒ 按**条目边界**截断（不切在候选中间）
    head_lines = lines[:4]
    kept_items: list[str] = []
    used = sum(len(l) + 1 for l in head_lines)
    for i, c in enumerate(picked, 1):
        item = f"{i}. {_render_item(c)}"
        if used + len(item) + 1 + 120 > max_chars:
            break
        kept_items.append(item)
        used += len(item) + 1
    note = (f"> 截断说明：body 已按条目边界截断（共 {len(kept)} 条候选，"
            f"此处仅列前 {len(kept_items)} 条）。")
    return "\n".join(head_lines + kept_items + [note]) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="每日候选渲染器（清单 md / issue body）")
    ap.add_argument("--lessons-json", required=True, help="mine_lessons.py --format json 的输出")
    ap.add_argument("--lessons-src", default=None,
                    help="可选：会话导出 JSONL（仅用于补齐文本候选的 ts）")
    ap.add_argument("--signals-json", default=None,
                    help="可选：mine_workflow_signals.py --format json 的输出")
    ap.add_argument("--date", required=True, help="清单日期（YYYY-MM-DD）")
    ap.add_argument("--out-dir", default=".rddf/reviews", help="清单落点目录")
    ap.add_argument("--suggestions-file", default=".rddf/improvement-suggestions.md",
                    help="去重扫描面：提案池")
    ap.add_argument("--top", type=int, default=BODY_TOP_N, help="body 的候选条数")
    ap.add_argument("--max-chars", type=int, default=BODY_MAX_CHARS, help="body 写侧上限（字符）")
    ap.add_argument("--format", choices=["list", "body"], default="list")
    ap.add_argument("--out", default=None, help="输出文件（body 默认 stdout）")
    args = ap.parse_args(argv)

    lessons, lessons_error = _load_json(args.lessons_json)
    if lessons is None:
        print(f"ERROR: 文本候选输入不可用：{lessons_error}", file=sys.stderr)
        return 2
    signals, signals_error = _load_json(args.signals_json)
    if args.signals_json and signals is None:
        signals_error = signals_error or f"流程信号输入缺失：{args.signals_json}"
    elif args.signals_json is None:
        signals_error = f"流程信号输入缺失：{args.signals_json or '（未提供）'}"
    ts_index = _load_ts_index(args.lessons_src)

    reviews_dir = Path(args.out_dir)
    histories = collect_history(reviews_dir, args.suggestions_file, exclude_date=args.date)

    if args.format == "body":
        body = render_body(lessons=lessons, signals=signals, signals_error=signals_error,
                           date=args.date, top=args.top, max_chars=args.max_chars,
                           histories=histories, ts_index=ts_index)
        if args.out:
            Path(args.out).write_text(body, encoding="utf-8")
        else:
            sys.stdout.write(body)
        return 0

    md = render_list(lessons=lessons, signals=signals, signals_error=signals_error,
                     date=args.date, histories=histories, ts_index=ts_index)
    reviews_dir.mkdir(parents=True, exist_ok=True)
    target = Path(args.out) if args.out else reviews_dir / LIST_NAME.format(date=args.date)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(md, encoding="utf-8")
    print(f"✅ 候选清单已写入：{target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
