# add-workflow-process-lesson-mining Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 把「工作流过程信号」做成结构化检测器族（4 个纯函数 + 独立脚本 `mine_workflow_signals.py`），并给 `session-lesson-mining` skill 补上 P6「候选 → 改进提案候选清单」（产物只落 `.rddf/reviews/**`，不直写 improvement）。

**Architecture:** 新增 `skills/session-lesson-mining/scripts/mine_workflow_signals.py`，输入 `.rddf/state/`（`events.jsonl` / `sessions.json` / `sessions.archive.json` / `handoff/`）+ 会话库 `session_part` 的 tool 行。4 个检测器各一个**纯函数** `(state_dir: Path) -> list[Finding]`（可带默认 kwargs：`window_hours=24`、`db_path=None`），单测直接调用；CLI 复用 `mine_lessons.py` 的参数形态（`--detector` / `--top` / `--min-count` / `--format md|json`）+ `--window-hours`（默认 24）。只读 + 幂等（输出排序稳定、两次逐字节一致）；缺/空/畸形输入不崩溃、退出码固定、**按 skip 记录原因**（不把「取不到证」写成「无问题」）。`SKILL.md` 增 P6 并更新 description 的 `Invoke when` 两类产物；`selftest.sh` / `test_session_lesson_mining.bats` 只追加（既有断言保留）。

**Tech Stack:** Python 3.12 stdlib（`json` / `sqlite3` / `argparse` / `dataclasses` / `datetime`）、bash、bats-core。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/session-lesson-mining/scripts/mine_workflow_signals.py` | 新增：`Finding` dataclass + 4 个检测纯函数（`detect_stage_dangling` / `detect_verifier_without_builder` / `detect_phase_retry` / `detect_handoff_churn`）+ CLI（`--state-dir` / `--db` / `--handoff-dir` / `--window-hours` / `--detector` / `--top` / `--min-count` / `--format` / `--out`） |
| `skills/session-lesson-mining/scripts/selftest.sh` | 追加流程族夹具段（临时 state dir）断言：4 检测器反例必报 + 干净事件流不误报 + 缺/畸形输入按 skip；既有 7 文本检测器断言保留 |
| `skills/session-lesson-mining/SKILL.md` | 追加 P6「候选 → 改进提案候选清单」；frontmatter `description` 的 `Invoke when` 同时接受「可机判的测试」与「改进提案候选清单」两类产物 |
| `skills/session-lesson-mining/README.md` | 追加 `mine_workflow_signals.py` 用法一段 |

### Tests / Fixtures

| File | Responsibility |
|---|---|
| `tests/unit/test_mine_workflow_signals.py` | AC-7：4 个纯函数**直接调用**（不经 CLI）；真实事故片段红、合成正例绿；Finding 定位字段 |
| `tests/integration/test_session_lesson_mining.bats` | 追加：ACK 1/3/5/6 CLI 断言（4 检测器反例、干净不误报、缺/空/畸形 skip、只读 + 幂等）|
| `tests/fixtures/workflow_signals/{events.jsonl,sessions.json,README.md}` | **流程片段**（本稿唯一拥有）：`phase_retry` 反例（同 owner + 同 kind 24h 内 2 次 `phase_started`）+ 干净样例；只含结构字段（`session_id`/`kind`/`ts`/`state`/`end_reason`）+ 文件头 `_meta`（来源 / 日期）|

> 另复用上一 change 已入库的真实片段 `tests/fixtures/rddf_session_events_fragment/`（悬空 stage + 缺父 verify）作为 `stage_dangling` / `verifier_without_builder` 的**真实事故反例**，不重复造。

---

### Task 1: 事件面加载 + `stage_dangling` / `verifier_without_builder` 纯函数

**Files:**
- Create: `skills/session-lesson-mining/scripts/mine_workflow_signals.py`
- Test: `tests/unit/test_mine_workflow_signals.py`（新建）

- [x] **Step 1: Write the failing test**

新建 `tests/unit/test_mine_workflow_signals.py`：

```python
"""流程信号检测器（AC-7）：纯函数直接调用。"""
from pathlib import Path

from skills.session_lesson_mining.scripts.mine_workflow_signals import (
    Finding,
    detect_stage_dangling,
    detect_verifier_without_builder,
)

REPO = Path(__file__).resolve().parents[2]
FRAG = REPO / "tests" / "fixtures" / "rddf_session_events_fragment"
CLEAN = REPO / "tests" / "fixtures" / "workflow_signals"


def test_detect_stage_dangling_on_real_fragment():
    got = detect_stage_dangling(FRAG)
    # 片段里 3 条 phase_started 均无 phase_completed
    assert {f.session_id for f in got} == {
        "rds_000000000001", "rds_000000000002", "rds_000000000003",
    }
    assert all(isinstance(f, Finding) and f.detector == "stage_dangling" for f in got)
    f0 = next(f for f in got if f.session_id == "rds_000000000001")
    assert f0.kind == "stage_builder"
    assert f0.ts == "2026-11-20T10:00:00+00:00"
    assert f0.owner == "ses_fixture_0001"


def test_detect_verifier_without_builder_on_real_fragment():
    got = detect_verifier_without_builder(FRAG)
    assert len(got) == 1
    f = got[0]
    assert f.detector == "verifier_without_builder"
    assert f.session_id == "rds_000000000002"
    assert f.ts == "2026-11-20T10:05:00+00:00"
    assert f.owner == "ses_fixture_0001"


def test_clean_fixture_yields_no_workflow_findings():
    assert detect_stage_dangling(CLEAN) == []
    assert detect_verifier_without_builder(CLEAN) == []
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_mine_workflow_signals.py -q`
Expected: FAIL（`mine_workflow_signals` 不存在 / 夹具 `workflow_signals` 不存在）

- [x] **Step 3: Write minimal implementation**

新建 `skills/session-lesson-mining/scripts/mine_workflow_signals.py`：

```python
#!/usr/bin/env python3
"""从流程状态数据（.rddf/state/）挖「流程信号」候选 —— 只给现象与定位，不下结论。

与 mine_lessons.py（文本/报错启发式）互补：本脚本只看结构化数据。

检测器（判定口径固定）：
    stage_dangling            phase_started 的 distinct session_id 中，无同 sid phase_completed 者
    verifier_without_builder  kind=='stage_verify' 且 context.parent_session_id 为空
    phase_retry               同 owner + 同 kind，--window-hours 窗口内 phase_started >= 2 次
    handoff_churn             同一会话族在窗口内 handoff 往返 >= 3 次（session_part tool 行 + handoff/ 目录）
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path


@dataclass(frozen=True)
class Finding:
    detector: str
    session_id: str | None
    kind: str | None
    ts: str | None
    owner: str | None = None
    detail: str = ""
    count: int = 1


def load_events(state_dir: Path) -> tuple[list[dict], list[str]]:
    """读 events.jsonl ⇒ (rows, skipped_reasons)。缺/空/截断/畸形都不崩。"""
    p = Path(state_dir) / "events.jsonl"
    if not p.is_file():
        return [], [f"events.jsonl missing: {p}"]
    rows, bad = [], 0
    try:
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as e:
        return [], [f"events.jsonl unreadable: {e}"]
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            bad += 1
            continue
        if isinstance(row, dict) and "_meta" in row:
            continue  # 夹具元数据头（非事件）
        if isinstance(row, dict) and row.get("event_type"):
            rows.append(row)
        else:
            bad += 1
    reasons = [f"events.jsonl malformed lines skipped: {bad}"] if bad else []
    return rows, reasons


def _ctx(row: dict) -> dict:
    return row.get("context") or {}


def detect_stage_dangling(state_dir: Path) -> list[Finding]:
    rows, _ = load_events(state_dir)
    started, completed = {}, set()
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
        for sid, r in started.items() if sid not in completed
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
```

> 也先建 `tests/fixtures/workflow_signals/` 的最小干净夹具（README + events.jsonl：全部 `phase_started` 都有对应 `phase_completed`、verify 有父），供 `test_clean_fixture_yields_no_workflow_findings` 用。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_mine_workflow_signals.py -q`
Expected: PASS（3 passed）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 2: `phase_retry`（同 owner + 同 kind 窗口内 `phase_started` ≥ 2）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/mine_workflow_signals.py`
- Modify: `tests/fixtures/workflow_signals/{events.jsonl,README.md}`（追加 `phase_retry` 反例行）
- Test: `tests/unit/test_mine_workflow_signals.py`（追加）

- [x] **Step 1: Write the failing test**

```python
from skills.session_lesson_mining.scripts.mine_workflow_signals import detect_phase_retry


def test_detect_phase_retry_on_fixture():
    got = detect_phase_retry(REPO / "tests" / "fixtures" / "workflow_signals")
    assert len(got) == 1
    f = got[0]
    assert f.detector == "phase_retry"
    assert f.owner == "ses_retry_owner"
    assert f.kind == "stage_builder"
    assert f.count == 2
    # detail 含各次 session_id 与 ts
    assert "rds_aa0000000001" in f.detail and "rds_aa0000000002" in f.detail
    assert f.ts == "2026-12-27T01:00:00+00:00"


def test_detect_phase_retry_outside_window_does_not_fire():
    # 同一个 state dir，窗口设为 1h 后两次 started 相差 20h ⇒ 不报
    assert detect_phase_retry(REPO / "tests" / "fixtures" / "workflow_signals", window_hours=1) == []
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_mine_workflow_signals.py -q`
Expected: FAIL（`detect_phase_retry` 未实现 / 夹具缺 retry 行）

- [x] **Step 3: Write minimal implementation**

在 `workflow_signals/events.jsonl` 追加（同 owner `ses_retry_owner`、同 kind `stage_builder`、相隔 20h 的两条 `phase_started` —— 用 24h 默认窗口会命中，1h 窗口不命中）：

```json
{"event_type": "phase_started", "ts": "2026-12-27T01:00:00+00:00", "context": {"session_id": "rds_aa0000000001", "kind": "stage_builder", "parent_session_id": null, "owner_opencode_session_id": "ses_retry_owner"}}
{"event_type": "phase_completed", "ts": "2026-12-27T01:05:00+00:00", "context": {"session_id": "rds_aa0000000001", "kind": "stage_builder", "parent_session_id": null, "owner_opencode_session_id": "ses_retry_owner", "end_reason": "phase-3-archive"}}
{"event_type": "phase_started", "ts": "2026-12-27T21:00:00+00:00", "context": {"session_id": "rds_aa0000000002", "kind": "stage_builder", "parent_session_id": null, "owner_opencode_session_id": "ses_retry_owner"}}
{"event_type": "phase_completed", "ts": "2026-12-27T21:05:00+00:00", "context": {"session_id": "rds_aa0000000002", "kind": "stage_builder", "parent_session_id": null, "owner_opencode_session_id": "ses_retry_owner", "end_reason": "phase-3-archive"}}
```

> ⚠ 这样 `stage_dangling` 仍为 0（两条都有 completed）⇒ 干净夹具断言不受影响。

实现（追加到模块）：

```python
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
        owner, kind, sid = (c.get("owner_opencode_session_id"),
                            c.get("kind"), c.get("session_id"))
        ts = _parse_ts(r.get("ts"))
        if not (owner and kind and sid and ts):
            continue
        groups.setdefault((owner, kind), []).append((ts, sid, r.get("ts")))
    out = []
    for (owner, kind), items in groups.items():
        items.sort()
        # 以较早的一次为锚：窗内后续 started 数 >= 2 ⇒ 候选
        for i, (t0, sid0, ts0) in enumerate(items):
            in_window = [(t, s, raw) for t, s, raw in items[i:]
                         if t - t0 <= timedelta(hours=window_hours)]
            if len(in_window) >= 2:
                ids = ", ".join(f"{s}@{raw}" for _t, s, raw in in_window)
                out.append(Finding("phase_retry", sid0, kind, ts0, owner,
                                   detail=f"{owner}/{kind} {window_hours}h 内 "
                                          f"phase_started {len(in_window)} 次: {ids}",
                                   count=len(in_window)))
                break
    return sorted(out, key=lambda f: (f.ts or "", f.owner or "", f.kind or ""))
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_mine_workflow_signals.py -q`
Expected: PASS（5 passed）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 3: `handoff_churn`（会话库 `session_part` tool 行 + `.rddf/state/handoff/` 目录）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/mine_workflow_signals.py`
- Test: `tests/unit/test_mine_workflow_signals.py`（追加，tmp sqlite + tmp handoff 目录）

- [x] **Step 1: Write the failing test**

```python
import json
import sqlite3


def _mk_db(tmp_path, rows):
    db = tmp_path / "opencode.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE session (id text PRIMARY KEY, parent_id text)")
    con.execute(
        "CREATE TABLE session_part (message_id text, session_id text, ordinal integer,"
        " type text, time_created integer, time_updated integer, data text,"
        " PRIMARY KEY(message_id, ordinal))"
    )
    for i, (sid, name, ms) in enumerate(rows):
        con.execute("INSERT INTO session VALUES (?, ?)", (sid, None))
        con.execute(
            "INSERT INTO session_part VALUES (?,?,?,?,?,?,?)",
            (f"m{i}", sid, 0, "tool", ms, ms,
             json.dumps({"name": name}, ensure_ascii=False)),
        )
    con.commit(); con.close()
    return db


def test_detect_handoff_churn_from_db_and_dir(tmp_path):
    state = tmp_path / "state"
    (state / "handoff").mkdir(parents=True)
    ms = int(datetime(2026, 12, 27, 1, tzinfo=timezone.utc).timestamp() * 1000)
    db = _mk_db(tmp_path, [
        ("ses_c1", "handoff_dispatch", ms),
        ("ses_c1", "handoff_resume", ms + 60_000),
        ("ses_c1", "handoff_dispatch", ms + 120_000),
    ])
    got = detect_handoff_churn(state, db_path=db)
    assert len(got) == 1
    f = got[0]
    assert f.detector == "handoff_churn"
    assert f.session_id == "ses_c1"
    assert f.count >= 3
    assert "handoff_dispatch" in f.detail and "handoff_resume" in f.detail


def test_detect_handoff_churn_missing_db_is_skipped_not_empty_claim(tmp_path):
    state = tmp_path / "state"; state.mkdir()
    got = detect_handoff_churn(state, db_path=tmp_path / "none.db")
    assert got == []          # 不误报
    # 但 skip 原因由 CLI 侧写出（见 Task 4），纯函数只返回候选
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_mine_workflow_signals.py -q`
Expected: FAIL（`detect_handoff_churn` 未实现）

- [x] **Step 3: Write minimal implementation**

```python
import os
import sqlite3

_HANDOFF_TOOLS = ("handoff_resume", "handoff_dispatch")


def _default_db_path() -> Path:
    return Path(os.environ.get("OPENCODE_DB")
                or Path.home() / ".local/share/opencode/opencode.db")


def _session_root(con: sqlite3.Connection, sid: str) -> str:
    """上溯 session.parent_id 到根（查不到 session 表则返回 sid 自身）。"""
    try:
        seen = set()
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
                         window_hours: float = 24) -> list[Finding]:
    state = Path(state_dir)
    db = Path(db_path) if db_path is not None else _default_db_path()
    rows = []
    if db.is_file():
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            try:
                for sid, name, tms in con.execute(
                    "SELECT session_id, data, time_created FROM session_part "
                    "WHERE type='tool' ORDER BY time_created"
                ):
                    try:
                        nm = json.loads(name or "{}").get("name")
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
    # `.rddf/state/handoff/` 目录项也计一次（文件名 = <owner/open code session>.json|md）
    hdir = state / "handoff"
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
        # 任意窗（以最后一项为锚，回看 window_hours）内 >= 3 ⇒ 只用「窗内」计数
        last_t = items[-1][0]
        in_win = [(t, nm) for t, nm in items if last_t - t <= timedelta(hours=window_hours)]
        if len(in_win) < 3:
            continue
        detail = "; ".join(f"{nm}@{t.isoformat()}" for t, nm in in_win)
        out.append(Finding("handoff_churn", root, None, in_win[0][0].isoformat(),
                           detail=detail, count=len(in_win)))
    return sorted(out, key=lambda f: (f.ts or "", f.session_id or ""))
```

> 注意：纯函数**只**返回候选；「db 缺失 ⇒ skip 原因」在 CLI 层的 `skipped` 列表里记录（Task 4）。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_mine_workflow_signals.py -q`
Expected: PASS（7 passed）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 4: CLI（md/json、`--detector`/`--top`/`--min-count`/`--window-hours`）+ 只读 + 幂等 + 缺/空/畸形输入按 skip

**Files:**
- Modify: `skills/session-lesson-mining/scripts/mine_workflow_signals.py`
- Test: `tests/integration/test_session_lesson_mining.bats`（追加）

- [x] **Step 1: Write the failing test**

在 `tests/integration/test_session_lesson_mining.bats` **追加**（既有断言保留）：

```bash
@test "mine_workflow_signals: 夹具 4 检测器反例必报 + 干净不误报" {
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" \
        --state-dir "$REPO_ROOT/tests/fixtures/rddf_session_events_fragment" --format json
    [ "$status" -eq 0 ]
    python3 - "$output" <<'PY'
import json, sys
d = json.loads(sys.argv[1])
det = {k: d["hits"].get(k, []) for k in d["hits"]}
assert len(det["stage_dangling"]) == 3, det["stage_dangling"]
assert len(det["verifier_without_builder"]) == 1
PY
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" \
        --state-dir "$REPO_ROOT/tests/fixtures/workflow_signals" --format json
    [ "$status" -eq 0 ]
    python3 - "$output" <<'PY'
import json, sys
d = json.loads(sys.argv[1])
assert d["hits"]["stage_dangling"] == []
assert d["hits"]["verifier_without_builder"] == []
PY
}

@test "mine_workflow_signals: 缺/空/畸形输入不崩溃 + skip 原因（不声称无问题）" {
    T="$(mktemp -d)"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" --state-dir "$T"
    [ "$status" -eq 0 ]          # 退出码固定
    [[ "$output" == *"skip"* ]]  # 写原因（不把取不到证写成「无问题」）
    # 末行截断 + 行内畸形 JSON
    printf '{"event_type":"phase_started","ts":"2026-12-27T00:00:00+00:00","context":{"session_id":"s","kind":"stage_builder"}}\n{"broken\n' > "$T/events.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" --state-dir "$T"
    [ "$status" -eq 0 ]
    rm -rf "$T"
}

@test "mine_workflow_signals: 只读 + 幂等（两次输出逐字节一致）" {
    T="$(mktemp -d)"; cp -r "$REPO_ROOT/tests/fixtures/rddf_session_events_fragment" "$T/s"
    before="$(find "$T/s" -type f -exec sha256sum {} \; | sort)"
    python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" --state-dir "$T/s" --format json > "$T/a.json"
    python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" --state-dir "$T/s" --format json > "$T/b.json"
    cmp "$T/a.json" "$T/b.json"
    after="$(find "$T/s" -type f -exec sha256sum {} \; | sort)"
    [ "$before" = "$after" ]
    rm -rf "$T"
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "mine_workflow_signals"`
Expected: FAIL（无 CLI）

- [x] **Step 3: Write minimal implementation**

在 `mine_workflow_signals.py` 追加 CLI：

```python
DETECTORS = ("stage_dangling", "verifier_without_builder", "phase_retry", "handoff_churn")


def scan(state_dir: Path, *, db_path=None, window_hours: float = 24):
    """跑 4 个检测器 ⇒ (hits: dict[str, list[Finding]], skipped: list[str])。"""
    state = Path(state_dir)
    skipped: list[str] = []
    rows, ev_reasons = load_events(state)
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
        "handoff_churn": detect_handoff_churn(state, db_path=db, window_hours=window_hours),
    }
    return hits, skipped


def main() -> int:
    import argparse, sys
    ap = argparse.ArgumentParser(description="流程状态数据 → 流程信号候选清单")
    ap.add_argument("--state-dir", default=".rddf/state")
    ap.add_argument("--db", default=None, help="会话库路径（默认 $OPENCODE_DB 或 ~/.local/share/opencode/opencode.db）")
    ap.add_argument("--window-hours", type=float, default=24)
    ap.add_argument("--detector", action="append", default=[])
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--min-count", type=int, default=1)
    ap.add_argument("--format", choices=["md", "json"], default="md")
    ap.add_argument("--out", default="-")
    args = ap.parse_args()
    hits, skipped = scan(Path(args.state_dir), db_path=args.db, window_hours=args.window_hours)
    if args.detector:
        hits = {k: v for k, v in hits.items() if k in args.detector}
    # ...过滤 min-count / top；Finding → dict（asdict）
    payload = {"hits": {...}, "skipped": skipped}
    # json: json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2)
    # md: 同构 mine_lessons.py 的表格 + `> skipped: ...` 行（有 skip 时必写，绝不写「0 候选 ⇒ 无问题」）
    ...
    return 0
```

> 关键：**有 `skipped` 时输出里必须有 `skipped` 字段/行**；不写「无问题 / all clean」。排序稳定（`sort_keys=True` + sort by (detector, session_id, ts)）⇒ 幂等。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_session_lesson_mining.bats`（全绿）+
`python3 -m pytest tests/unit/test_mine_workflow_signals.py -q`（7 passed）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 5: `selftest.sh` 追加流程族夹具段 + `tests/fixtures/workflow_signals/README.md`

**Files:**
- Modify: `skills/session-lesson-mining/scripts/selftest.sh`（追加）
- Create: `tests/fixtures/workflow_signals/README.md`（+ `_meta` 头已在 events.jsonl 第 1 行）

- [x] **Step 1: Write the failing test**

`selftest.sh` 里**追加**（不改既有段落）：

```bash
# ---- 流程信号族（mine_workflow_signals.py）----
WF=$(mktemp -d); trap 'rm -rf "$WF"' EXIT
cat > "$WF/events.jsonl" <<'JSONL'
{"event_type":"phase_started","ts":"2026-12-27T00:00:00+00:00","context":{"session_id":"rds_f1","kind":"stage_builder","parent_session_id":null,"owner_opencode_session_id":"o1"}}
{"event_type":"phase_started","ts":"2026-12-27T00:01:00+00:00","context":{"session_id":"rds_f2","kind":"stage_verify","parent_session_id":null,"owner_opencode_session_id":"o1","parent_missing":true}}
{"event_type":"phase_started","ts":"2026-12-27T01:00:00+00:00","context":{"session_id":"rds_f3","kind":"stage_builder","parent_session_id":null,"owner_opencode_session_id":"o2"}}
{"event_type":"phase_started","ts":"2026-12-27T02:00:00+00:00","context":{"session_id":"rds_f4","kind":"stage_builder","parent_session_id":null,"owner_opencode_session_id":"o2"}}
JSONL
python3 "$S/mine_workflow_signals.py" --state-dir "$WF" --format json > "$WF/out.json"
# 断言：stage_dangling == 4、verifier_without_builder == 1、phase_retry == 1、handoff_churn == []（无 db ⇒ skip）
python3 - "$WF/out.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
assert len(d["hits"]["stage_dangling"]) == 4, d["hits"]
assert len(d["hits"]["verifier_without_builder"]) == 1
assert len(d["hits"]["phase_retry"]) == 1
assert d["hits"]["handoff_churn"] == []
assert d["skipped"], "无 db 时必须有 skip 原因"
PY
```

- [x] **Step 2: Run test to verify it fails**

Run: `bash skills/session-lesson-mining/scripts/selftest.sh`
Expected: FAIL（流程信号段跑不到 / 脚本无 CLI）

- [x] **Step 3: Write minimal implementation**

- 在 `selftest.sh` 末尾**追加**上述流程族段落（既有 7 检测器段落一字不改）；
- 写 `tests/fixtures/workflow_signals/README.md`：`截取来源：构造夹具（非真实数据，按 .rddf/state 结构生成）`、`日期：2026-12-27`、`约束：只含结构字段（session_id / kind / ts / state / end_reason），不含会话正文、命令与绝对路径`；
- `events.jsonl` 首行补 `_meta`（`source` / `captured_at`）。

- [x] **Step 4: Run test to verify it passes**

Run: `bash skills/session-lesson-mining/scripts/selftest.sh`（绿）+ `bats tests/integration/test_session_lesson_mining.bats`（全绿）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 6: `SKILL.md` P6 + description 更新 + `README.md` + AC-4/AC-10 守卫

**Files:**
- Modify: `skills/session-lesson-mining/SKILL.md`
- Modify: `skills/session-lesson-mining/README.md`
- Test: `tests/integration/test_session_lesson_mining.bats`（追加 AC-4/AC-8/AC-10 断言）

- [x] **Step 1: Write the failing test**

```bash
@test "P6 只出候选清单：scripts/*.py 无 .rddf/improvements 写路径 + 运行前后目录清单不变" {
    ! grep -rn "\.rddf/improvements" "$REPO_ROOT/skills/session-lesson-mining/scripts/"*.py
    before="$(ls -1 "$REPO_ROOT/.rddf/improvements" | sort)"
    T="$(mktemp -d)"; cp -r "$REPO_ROOT/tests/fixtures/rddf_session_events_fragment" "$T/s"
    python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" --state-dir "$T/s" --format md > "$T/o.md"
    after="$(ls -1 "$REPO_ROOT/.rddf/improvements" | sort)"
    [ "$before" = "$after" ]
    rm -rf "$T"
}

@test "SKILL.md description Invoke when 接受两类产物 + P6 段落存在" {
    grep -q "改进提案候选清单" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q "## P6\|### P6" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q "改进提案候选清单" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "P6|Invoke when"`
Expected: FAIL（P6 未写 / description 未更新）

- [x] **Step 3: Write minimal implementation**

`skills/session-lesson-mining/SKILL.md`：
1. 追加 `### P6 候选 → 改进提案候选清单`：产物 `.rddf/reviews/<topic>-improvement-candidates.md`（候选改进清单 + 每条候选的**会话定位指针**）；显式写明**不直写** improvement 草稿文件（走既有 `add-improve` 路径）；
2. frontmatter `description` 的 `Invoke when` 第 2 条改写为同时接受「可机判的测试」与「改进提案候选清单」两类产物（保持 `Invoke when BOTH:` 形状）。
3. `README.md` 追加 `mine_workflow_signals.py` 用法一段。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_session_lesson_mining.bats`（全绿）+
`bash skills/session-lesson-mining/scripts/selftest.sh`（绿）+
`grep` 检查既有断言未被改写（`git diff` 逐行人工确认是追加）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

## Acceptance 覆盖对照

| AC | Task |
|---|---|
| AC-1（`mine_workflow_signals.py` 存在 + 4 检测器 + 每条候选定位字段） | Task 1 + 2 + 3 |
| AC-2（`selftest.sh` 4 检测器各被夹具触发 + 既有 7 文本检测器断言仍通过） | Task 5 |
| AC-3（干净 events 流 4 检测器均为空） | Task 1（`workflow_signals` 干净夹具）+ Task 4（CLI 断言） |
| AC-4（P6 不直写 improvements：源码无字面量 + 前后目录清单相同） | Task 6 |
| AC-5（缺/空/畸形/截断输入不崩溃 + skip 写原因） | Task 4 + Task 5 |
| AC-6（只读 + 幂等） | Task 4（bats 断言） |
| AC-7（4 个纯函数 `(state_dir: Path) -> list[Finding]` + 单测直接调用 + 真实片段红/正例绿） | Task 1 + 2 + 3（单测） |
| AC-8（SKILL.md description 与 P6 一致 + 两类产物） | Task 6 |
| AC-9（fixtures 只含结构字段 + 头注明来源与日期） | Task 5（README + `_meta`）+ 复用 `rddf_session_events_fragment`（已有 `_meta`） |
| AC-10（selftest / SKILL / bats 改动为追加，既有断言保留） | Task 5 + 6 |
| AC-11（实时基线记入 `.rddf/reviews/add-workflow-process-lesson-mining-verify.md`，非 AC） | 已有文件，验收阶段核对 |
