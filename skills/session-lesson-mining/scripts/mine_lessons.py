#!/usr/bin/env python3
"""从归一化会话 JSONL 里挖「候选教训」——只产出候选，不产出结论。

设计原则（为什么是"候选"）：
  - 会话里能机械识别的只是**现象**（命令失败、测试红、用户纠正、同一命令重试）；
  - "这暴露了什么教训 / 该不该固化成判据" 仍需人（或 AI 复核阶段）判断；
  - 因此本脚本只输出**带定位的候选清单**，交给 SKILL.md 的 P2/P3 处理。

用法：
    python3 session_export.py --since 2026-11-19 --out /tmp/s.jsonl
    python3 mine_lessons.py --in /tmp/s.jsonl --out /tmp/lessons.md
    python3 mine_lessons.py --in /tmp/s.jsonl --detector failure_signature --format json

检测器（都只看单行；跨行关系见 retry_loop）：
    tool_error         工具状态 error，或 shell 退出码非 0
    failure_signature  输出里出现典型失败行（command not found / not ok / Traceback / …）
    test_failure       测试框架失败行（bats `not ok` / bun `fail` / pytest `FAILED`）
    retry_loop         同一 (tool, input) 在同一会话里重复 ≥3 次（改法没生效 / 反复试）
    user_correction    用户消息含纠正语（不对 / 错了 / 还是 / 又 / 我说过 …）
    self_correction    assistant 文本/推理含自我纠正语（我错 / 漏了 / 搞错 …）
    guard_selfhit      判据命中"自己"的形态（自匹配 / 空转 / 假绿 / 用例名被求值 …）
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict

FAILURE_PATTERNS = [
    (re.compile(r"command not found"), "命令不存在"),
    (re.compile(r"No such file or directory"), "路径不存在"),
    (re.compile(r"Permission denied"), "权限拒绝"),
    (re.compile(r"invalid format character"), "格式串/转义错误"),
    (re.compile(r"Traceback \(most recent call last\)"), "Python 异常"),
    (re.compile(r"\bENOENT\b|\bETIMEDOUT\b"), "Node/系统错误码"),
    (re.compile(r"SyntaxError|TypeError|ReferenceError"), "脚本语法/类型错误"),
    (re.compile(r"^error: |^ERROR: ", re.M), "编译器/工具错误"),
]

TEST_PATTERNS = [
    (re.compile(r"^not ok \d+", re.M), "bats 用例失败"),
    (re.compile(r"^\s*✗", re.M), "用例失败（✗）"),
    (None, "bun 失败计数"),  # 数值判定：见 _bun_fail_match（0 fail 不算失败）
    (re.compile(r"^FAILED ", re.M), "pytest 失败"),
    (re.compile(r"AssertionError"), "断言失败"),
]

# 宿主/治理门拒绝的闭集标记（只做分型，不新增检测器）
GOVERNANCE_BOUNDARY_MARKERS = ("Permission denied: shell", "external_directory")

# 错误上下文闭集：traceback 行 或 行首异常行（纯源码文本里的类型名不算）
_ERR_CONTEXT_RE = re.compile(
    r"Traceback \(most recent call last\):|"
    r"^\s*(?:[A-Za-z_][\w.+-]*:\s*)?[A-Za-z_][\w.]*(?:Error|Exception)\b",
    re.M,
)

# bun 失败计数行（行首锚定；见 _bun_fail_match）
_BUN_FAIL_RE = re.compile(r"^\s*(\d+)\s+fail\b", re.M)


def _bun_fail_match(text: str):
    """bun 失败计数行里计数最大的一处 match（无则 None）。"""
    best = None
    for m in _BUN_FAIL_RE.finditer(text or ""):
        if best is None or int(m.group(1)) > int(best.group(1)):
            best = m
    return best


def _is_governance_boundary(text: str) -> bool:
    t = text or ""
    return any(m in t for m in GOVERNANCE_BOUNDARY_MARKERS)


def _is_real_permission_failure(text: str) -> bool:
    """真权限故障（EACCES / chmod: / 闭集外的 Permission denied 变体）。"""
    t = text or ""
    if "EACCES" in t or "chmod:" in t:
        return True
    return ("Permission denied" in t) and not _is_governance_boundary(t)


def _has_error_context(text: str) -> bool:
    return bool(_ERR_CONTEXT_RE.search(text or ""))

USER_CORRECTION = re.compile(
    r"不对|错了|不是这样|还是不行|还是没有|又(犯|出|错|来)|我说过|别再|应该(是|用)|"
    r"你(搞错|漏了|没)|重新|再看(一下|看)|这不是我要"
)

SELF_CORRECTION = re.compile(
    r"我(的)?错|我犯|我漏|我误|搞错(了)?|搞混|漏了|没注意到|疏忽|"
    r"自捕|同一(个)?教训|正好是|这也是|又踩"
)

GUARD_SELFHIT = re.compile(
    r"自匹配|空转|假绿|恒绿|命中自身|匹配到自身|被当成|被求值|无效豁免|误报"
)

# 子代理任务 prompt 的固定前缀（旧导出无 parent_session_id 字段时的兜底）
SUBAGENT_PREFIX = "You are a subagent spawned"


def _is_text_kind(rec) -> bool:
    """assistant 自述面：只认 text / reasoning（kind 缺键按 text 处理）。

    tool 结果行的 role 也是 assistant（kind=tool）⇒ 不按 kind 收窄会把
    读到的文件内容 / 命令输出当成模型自述。
    """
    return (rec.get("kind") or "text") in ("text", "reasoning")


def _is_subagent_user(rec) -> bool:
    """子代理会话的 user 消息（机器生成的 prompt），不算用户纠正。

    有 parent_session_id 字段 ⇒ 看非空（null / "" ⇒ 根会话）；
    无该字段的旧导出 ⇒ 按文本前缀兜底。
    """
    if "parent_session_id" in rec:
        return bool(rec.get("parent_session_id"))
    return (rec.get("text") or "").lstrip().startswith(SUBAGENT_PREFIX)


DETECTORS = [
    "tool_error",
    "failure_signature",
    "test_failure",
    "retry_loop",
    "user_correction",
    "self_correction",
    "guard_selfhit",
]


def load(path: str):
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def loc(rec) -> str:
    return f"{rec['session']}#seq{rec['seq']}"


def one_line(s: str, n: int = 180) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[:n] + "…"


def _hit_window(text: str, m, radius: int = 60, n: int = 180) -> str:
    """命中位置 ±radius 字窗口，空白折叠后一行截断（evidence 统一口径）。"""
    frag = (text or "")[max(0, m.start() - radius): m.end() + radius]
    return one_line(re.sub(r"\s+", " ", frag).strip(), n)


def _failure_signature_hit(text: str):
    """返回 (why, evidence) 或 None；优先级：真权限故障 > 治理边界 > FAILURE_PATTERNS 顺序。"""
    t = text or ""
    if _is_real_permission_failure(t):
        m = re.search(r"EACCES|chmod:|Permission denied", t)
        return ("权限拒绝", _hit_window(t, m) if m else one_line(t))
    if _is_governance_boundary(t):
        m = re.search(r"Permission denied: shell|external_directory", t)
        return ("治理边界拒绝", _hit_window(t, m) if m else one_line(t))
    for rx, label in FAILURE_PATTERNS:
        m = rx.search(t)
        if not m:
            continue
        if label == "脚本语法/类型错误" and not _has_error_context(t):
            continue
        return (label, _hit_window(t, m))
    return None


def _test_failure_hit(text: str):
    """按 TEST_PATTERNS 顺序取首个命中；bun 计数须 > 0。返回 (label, match) 或 None。"""
    for rx, label in TEST_PATTERNS:
        if rx is None:
            m = _bun_fail_match(text)
            if m is None or int(m.group(1)) <= 0:
                continue
            return (label, m)
        m = rx.search(text or "")
        if not m:
            continue
        return (label, m)
    return None


def scan(recs):
    """返回 {detector: [candidate, ...]}；candidate = dict(detector, loc, when, why, evidence)"""
    hits = defaultdict(list)
    seen_inputs = Counter()
    norm_input = {}

    for rec in recs:
        tool = rec.get("tool") or ""
        inp = (rec.get("input") or "").strip()
        text = rec.get("text") or ""
        exit_code = rec.get("exit")
        status = rec.get("status") or ""

        # retry_loop 的键：命令去掉明显的变量部分（时间戳/随机后缀不处理，保持简单）
        if tool and inp:
            key = (rec["session"], tool, re.sub(r"\s+", " ", inp))
            seen_inputs[key] += 1
            norm_input[key] = rec

        if rec.get("kind") == "tool":
            if status == "error" or (isinstance(exit_code, int) and exit_code != 0):
                suffix = ""
                if (_is_governance_boundary(text) or _is_governance_boundary(inp)) and not (
                    _is_real_permission_failure(text) or _is_real_permission_failure(inp)
                ):
                    suffix += "（治理边界拒绝）"
                if text.strip():
                    evidence = _hit_window(text, re.search(r"\S", text))
                else:
                    evidence = one_line(inp)
                    suffix += "（无输出，回退输入）"
                hits["tool_error"].append(
                    dict(detector="tool_error", loc=loc(rec), when=rec.get("ts"),
                         why=f"status={status} exit={exit_code}{suffix}", evidence=evidence)
                )
            hits_fs = []
            hit = _failure_signature_hit(text)
            if hit:
                hits_fs.append(hit)
            # 治理边界与带错误上下文的语法/类型错误同文并存时各自成类（AC-4）
            if _is_governance_boundary(text) and not _is_real_permission_failure(text):
                m = re.search(r"SyntaxError|TypeError|ReferenceError", text)
                if m and _has_error_context(text):
                    syn = ("脚本语法/类型错误", _hit_window(text, m))
                    if syn not in hits_fs:
                        hits_fs.append(syn)
            seen = set()
            for why, evidence in hits_fs:
                if (why, evidence) in seen:
                    continue
                seen.add((why, evidence))
                hits["failure_signature"].append(
                    dict(detector="failure_signature", loc=loc(rec), when=rec.get("ts"),
                         why=why, evidence=evidence)
                )
            hit = _test_failure_hit(text)
            if hit:
                label, m = hit
                hits["test_failure"].append(
                    dict(detector="test_failure", loc=loc(rec), when=rec.get("ts"),
                         why=label, evidence=_hit_window(text, m))
                )

        if rec.get("role") == "user" and text and not _is_subagent_user(rec):
            m = USER_CORRECTION.search(text)
            if m:
                hits["user_correction"].append(
                    dict(detector="user_correction", loc=loc(rec), when=rec.get("ts"),
                         why=f"纠正语「{m.group(0)}」", evidence=one_line(text))
                )

        if rec.get("role") == "assistant" and _is_text_kind(rec) and text:
            m = SELF_CORRECTION.search(text)
            if m:
                hits["self_correction"].append(
                    dict(detector="self_correction", loc=loc(rec), when=rec.get("ts"),
                         why=f"自我纠正「{m.group(0)}」", evidence=one_line(text))
                )
            m2 = GUARD_SELFHIT.search(text)
            if m2:
                hits["guard_selfhit"].append(
                    dict(detector="guard_selfhit", loc=loc(rec), when=rec.get("ts"),
                         why=f"判据自身形态「{m2.group(0)}」", evidence=one_line(text))
                )

    # 跨行：重复命令（只报第 3 次起的位置，前两次作为"重试"证据）
    for (sid, tool, inp), n in seen_inputs.items():
        if n >= 3:
            rec = norm_input[(sid, tool, inp)]
            hits["retry_loop"].append(
                dict(detector="retry_loop", loc=loc(rec), when=rec.get("ts"),
                     why=f"同一 {tool} 输入重复 {n} 次", evidence=one_line(inp))
            )

    for det in hits:
        hits[det].sort(key=lambda c: (c["loc"], c["when"] or 0))
    return hits


def _agg_key(det: str, c):
    """聚合键：纠正类按 marker；治理边界候选含标签；其余按证据文本。

    治理边界键含 "治理边界拒绝" 标签 ⇒ 与同 evidence 的其它候选（如真权限故障）
    分属两类，不被多数票压掉。
    """
    if det in ("user_correction", "self_correction", "guard_selfhit"):
        return c["why"]
    key = re.sub(r"\s+", " ", c["evidence"]).strip()[:120]
    if "治理边界拒绝" in (c.get("why") or ""):
        return ("治理边界拒绝", key)
    return key


def aggregate(hits, top: int, min_count: int):
    """按 (detector, 聚合键) 合并同类候选，按出现次数降序；返回 (agg, meta)。

    为什么必须聚合：一次 red-green 循环会产生几十条同类失败；不聚合的话
    "候选 1591 条"里 841 条都是同一类测试红 —— 反而淹没真正的信号。
    meta 记截断前类数（min_count 过滤后、top 截断前），供截断可见化。
    """
    out = defaultdict(lambda: {"count": 0, "first": None, "last": None, "whys": Counter(), "evidence": ""})
    for det, rows in hits.items():
        for c in rows:
            cls = out[(det, _agg_key(det, c))]
            cls["count"] += 1
            cls["whys"][c["why"]] += 1
            if cls["first"] is None:
                cls["first"] = c["loc"]
                cls["evidence"] = c["evidence"]
            cls["last"] = c["loc"]
    agg = defaultdict(list)
    pre = {det: 0 for det in DETECTORS}
    for (det, _key), cls in out.items():
        if cls["count"] < min_count:
            continue
        pre[det] = pre.get(det, 0) + 1
        agg[det].append(dict(detector=det, count=cls["count"], first=cls["first"],
                             last=cls["last"], why=cls["whys"].most_common(1)[0][0],
                             evidence=cls["evidence"]))
    truncated = {}
    for det in DETECTORS:
        if det not in agg:
            continue
        rows = agg[det]
        rows.sort(key=lambda c: -c["count"])
        truncated[det] = pre.get(det, 0) > top
        agg[det] = rows[:top]
    meta = {
        "top": top,
        "min_count": min_count,
        "pre_truncation_classes": {det: pre.get(det, 0) for det in DETECTORS},
        "truncated": {det: bool(truncated.get(det, False)) for det in DETECTORS},
    }
    return agg, meta


def render_md(hits, path: str, meta=None) -> str:
    total = sum(len(v) for v in hits.values())
    out = [f"# 会话教训候选清单\n", f"> 来源：`{path}`",
           f"> 候选总数：{total} 类（**候选 ≠ 结论**，需 P2 复核）\n"]
    out.append("| 检测器 | 候选数 |")
    out.append("|---|---|")
    for det in DETECTORS:
        out.append(f"| `{det}` | {len(hits.get(det, []))} |")
    out.append("")
    if meta:
        top = meta.get("top")
        pre = meta.get("pre_truncation_classes") or {}
        trunc = meta.get("truncated") or {}
        notes = [
            f"> 截断说明：`{det}` 真实 {pre.get(det, 0)} 类，已截断为 {top} 类（`--top {top}`）。"
            for det in DETECTORS if trunc.get(det)
        ]
        if notes:
            out.extend(notes)
            out.append("")
    for det in DETECTORS:
        rows = hits.get(det, [])
        if not rows:
            continue
        out.append(f"## {det}（{len(rows)} 类）\n")
        out.append("| 次数 | 首次定位 | 判据 | 证据（截断） |")
        out.append("|---|---|---|---|")
        for c in rows:
            ev = str(c["evidence"]).replace("|", "\\|")
            why = str(c["why"]).replace("|", "\\|")
            out.append(f"| {c['count']} | `{c['first']}` | {why} | {ev} |")
        out.append("")
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="会话 JSONL → 候选教训清单")
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", default="-")
    ap.add_argument("--detector", action="append", default=[],
                    help=f"只看某检测器（可重复）：{', '.join(DETECTORS)}")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    ap.add_argument("--top", type=int, default=40, help="每个检测器最多输出多少类")
    ap.add_argument("--min-count", type=int, default=1, help="只保留出现 ≥N 次的类别")
    args = ap.parse_args()

    recs = list(load(args.inp))
    if not recs:
        sys.exit(f"{args.inp} 里没有记录")
    scan_hits = scan(recs)
    filtered = {k: v for k, v in scan_hits.items() if k in args.detector} if args.detector else scan_hits
    raw_total = sum(len(v) for v in filtered.values())
    # _meta 恒为过滤前全量统计（--detector 只筛候选输出，不筛统计）
    agg, meta = aggregate(scan_hits, args.top, args.min_count)
    hits = {k: v for k, v in agg.items() if k in args.detector} if args.detector else agg

    if args.format == "json":
        payload_obj = dict(hits)
        payload_obj["_meta"] = meta
        payload = json.dumps(payload_obj, ensure_ascii=False, indent=2)
    else:
        payload = render_md(hits, args.inp, meta)
    if args.out == "-":
        sys.stdout.write(payload)
    else:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(payload)
        print(f"候选 {raw_total} 条 → 聚合 {sum(len(v) for v in hits.values())} 类 → {args.out}",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
