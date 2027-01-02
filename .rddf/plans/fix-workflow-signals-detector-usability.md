# fix-workflow-signals-detector-usability Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 `skills/session-lesson-mining/scripts/mine_workflow_signals.py` 的流程信号线在**真实规模**下可用：把「恒超时 ⇒ 恒空表 ⇒ exit 0」这条静默失败链，改成「快路径秒级返回 + 慢路径显式失败（超时/DB 不可用 ⇒ 非 0 + skipped 原因）」。

**Architecture:** 三处最小改动，全部集中在入口脚本：
1. **剪枝**：`scan()` 按 `--detector` 只跑被选中的检测器；未选中 `handoff_churn` ⇒ **不打开 sqlite**、不追加 `session db missing` 这条 skip。
2. **有界扫描**：`detect_handoff_churn` 把「一条无界 `data LIKE` 全表扫描」换成「按 `rowid` 区间分块（每块有边界条件）+ `time.monotonic()` deadline + 早停」，并把 `session.parent_id` 上溯从 N+1 查询改为**一次读完 session 表 + 内存查表**。
3. **显式失败**：DB 文件缺失 = 缺证（skip + exit 0，既有断言不动）；DB 存在但**不可用**（锁 / 损坏 / 缺表）= 硬失败（skipped 写原因 + exit ≠ 0）；扫描超时/截断 = 硬失败（同上，且明写「命中集合不完整」）。

**Tech Stack:** Python 3.12 标准库（`sqlite3` / `argparse` / `time` / `json` / `math`），无新依赖。测试：pytest（单元）+ bats（集成）。

**不变量（改动前后逐字不变）：**
- `DETECTORS` 词表仍是 4 个；判定语义（命中条件 / 聚合键 / 排序 / 族内 last-hit 相对窗口）不动。
- JSON 顶层键仍是 `state_dir` / `hits` / `counts` / `skipped`；`hits` / `counts` **恒含 4 个 key**（未选中者 `[]`）。
- 既有 `selftest.sh` / `tests/unit/test_mine_workflow_signals.py` / `tests/integration/test_session_lesson_mining.bats` 的**既有断言逐字不改**且全绿。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/session-lesson-mining/scripts/mine_workflow_signals.py` | 唯一实现面：剪枝 + 有界扫描 + deadline + DB 错误显式化 + `--detector` 合法值 + JSON 4 键恒在 |
| `skills/session-lesson-mining/SKILL.md` | P6 节补「规模维度 / 超时显式失败 / `--detector` 剪枝 / skipped 两类语义 / `--scan-timeout-seconds`」 |

### Tests

| File | Responsibility |
|---|---|
| `tests/fixtures/make_workflow_signals_scale_db.py` | 规模库构造器：生成 N 行 tool 行的 sqlite 库（有界、可复现、体积可控），供规模用例调用 |
| `tests/unit/test_mine_workflow_signals.py` | **只增不改**：剪枝不开 DB / 扫描 SQL 带边界 / DB 错误显式 / JSON 4 键 / 未知 detector 报错 |
| `tests/integration/test_session_lesson_mining.bats` | **只增不改**：规模级耗时 + 超时显式失败 + 命中集合语义等价 |

---

### Task 1: 规模库构造器 + 规模级用例（AC-1 前半：能跑完）

**Files:**
- Create: `tests/fixtures/make_workflow_signals_scale_db.py`
- Modify: `tests/integration/test_session_lesson_mining.bats`（**追加** 1 个 test）

- [x] **Step 1: Write the failing test**

在 `tests/integration/test_session_lesson_mining.bats` 末尾追加：

```bats
@test "mine_workflow_signals: 规模级扫描在 wall clock 上界内跑完（200k tool 行）" {
    T="$(mktemp -d)"
    DB="$T/scale.db"
    python3 "$REPO_ROOT/tests/fixtures/make_workflow_signals_scale_db.py" \
        --out "$DB" --tool-rows 200000 --hits 6
    [ -f "$DB" ]
    START=$(date +%s)
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" \
        --state-dir "$T" --db "$DB" --detector handoff_churn --window-hours 720 --format json --out "$T/o.json"
    [ "$status" -eq 0 ]
    ELAPSED=$(( $(date +%s) - START ))
    [ "$ELAPSED" -le 120 ]
    python3 - "$T/o.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
assert set(d["hits"]) == {"stage_dangling", "verifier_without_builder", "phase_retry", "handoff_churn"}, d["hits"].keys()
assert len(d["hits"]["handoff_churn"]) == 1, d["hits"]["handoff_churn"]
assert d["hits"]["stage_dangling"] == []
PY
    rm -rf "$T"
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "规模级扫描"`
Expected: FAIL —— `tests/fixtures/make_workflow_signals_scale_db.py` 不存在（`python3: can't open file`）。

- [x] **Step 3: Write minimal implementation**

创建 `tests/fixtures/make_workflow_signals_scale_db.py`：

```python
#!/usr/bin/env python3
"""构造「规模级」流程信号会话库（tool 行 N 行 + 少量 handoff 命中）。

用途：给 mine_workflow_signals.py 的规模维度用例提供**有界、可复现、体积可控**的输入。
规模维度 = **行数**（默认 200k tool 行）；单行 payload 体积刻意压到 ~120 B
⇒ 200k 行 ≈ 25 MB，避免把「行数规模」与「blob 体积」两个维度混在一起。
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path


def build(out: Path, tool_rows: int, hits: int, seed: int = 7) -> None:
    if out.exists():
        out.unlink()
    con = sqlite3.connect(out)
    con.execute("CREATE TABLE session (id text PRIMARY KEY, parent_id text)")
    con.execute(
        "CREATE TABLE session_part (message_id text, session_id text, ordinal integer,"
        " type text, time_created integer, time_updated integer, data text,"
        " PRIMARY KEY(message_id, ordinal))"
    )
    con.execute("INSERT INTO session VALUES ('ses_scale', NULL)")
    base = 1_700_000_000_000
    hit_at = {int(tool_rows * (i + 1) / (hits + 1)) for i in range(hits)}
    rows = []
    for i in range(tool_rows):
        name = "handoff_resume" if i in hit_at else "bash"
        rows.append((f"m{i}", "ses_scale", 0, "tool", base + i * 1000, base + i * 1000,
                     json.dumps({"name": name, "state": {"status": "completed",
                                                        "input": {"command": "x" * 40}}}, ensure_ascii=False)))
        if len(rows) >= 5000:
            con.executemany("INSERT INTO session_part VALUES (?,?,?,?,?,?,?)", rows)
            rows = []
    if rows:
        con.executemany("INSERT INTO session_part VALUES (?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()


def main() -> int:
    ap = argparse.ArgumentParser(description="生成规模级流程信号会话库")
    ap.add_argument("--out", required=True)
    ap.add_argument("--tool-rows", type=int, default=200_000)
    ap.add_argument("--hits", type=int, default=6)
    args = ap.parse_args()
    build(Path(args.out), args.tool_rows, args.hits)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "规模级扫描"`
Expected: 仍 FAIL —— 现状 `--detector handoff_churn` 不剪枝、扫描无界 ⇒ 可能超时；**本步不修实现**，只保证构造器本身可用：

Run: `python3 tests/fixtures/make_workflow_signals_scale_db.py --out /tmp/opencode/scale.db --tool-rows 200000 --hits 6 && ls -la /tmp/opencode/scale.db`
Expected: 文件存在、体积 ≈ 25 MB。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 2: `--detector` 剪枝（不打开 DB）+ 未知值显式报错（AC-3①、AC-5）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/mine_workflow_signals.py`（`scan()` + `main()`）
- Modify: `tests/unit/test_mine_workflow_signals.py`（**追加** 2 个 test）

- [x] **Step 1: Write the failing test**

在 `tests/unit/test_mine_workflow_signals.py` 末尾追加：

```python
def test_scan_with_single_detector_does_not_open_session_db(tmp_path, monkeypatch):
    """AC-3①：未选中 handoff_churn ⇒ 不打开 sqlite，也不追加 session db missing。"""
    opened = []

    def _fake_connect(*args, **kwargs):
        opened.append(args)
        raise AssertionError("sqlite3.connect 不得被调用（未选中 handoff_churn）")

    monkeypatch.setattr(mws.sqlite3, "connect", _fake_connect)
    hits, skipped = mws.scan(tmp_path, db_path=tmp_path / "none.db",
                              detectors=["stage_dangling"])
    assert opened == []
    assert hits["stage_dangling"] == []
    assert all("session db missing" not in r for r in skipped), skipped
    assert set(hits) == set(mws.DETECTORS), hits.keys()


def test_unknown_detector_value_is_rejected_by_cli(tmp_path):
    """AC-5：`--detector 未知值` ⇒ 显式报错 + 用法提示 + 退出码非 0。"""
    import subprocess
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--state-dir", str(tmp_path),
         "--detector", "no_such_detector", "--format", "json"],
        capture_output=True, text=True,
    )
    assert proc.returncode != 0, proc
    assert "no_such_detector" in (proc.stderr + proc.stdout), proc.stderr
    assert "usage" in (proc.stderr + proc.stdout).lower(), proc.stderr
```

（`sys` 已在该文件顶部 import；若缺则补 `import sys`。）

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_mine_workflow_signals.py -q`
Expected: FAIL —— `scan()` 还没有 `detectors` 关键字参数（TypeError），CLI 未知 detector 静默 exit 0。

- [x] **Step 3: Write minimal implementation**

在 `mine_workflow_signals.py` 中：

(a) `scan()` 增加 `detectors` 参数并按选择执行（**只调被选中的检测器**）：

```python
def scan(state_dir: Path, *, db_path: Path | str | None = None,
         window_hours: float = 24, handoff_dir: Path | str | None = None,
         detectors: tuple[str, ...] | list[str] | None = None):
    """跑**被选中**的检测器 ⇒ (hits: dict[str, list[Finding]], skipped: list[str])。

    `hits` 恒含全部 4 个 key（未选中者 = []）；未选中 `handoff_churn` ⇒ **不打开 sqlite**。
    """
    state = Path(state_dir)
    selected = tuple(detectors) if detectors else DETECTORS
    skipped: list[str] = []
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
            state, db_path=db, window_hours=window_hours, handoff_dir=handoff_dir)
    return hits, skipped
```

(b) `main()`：`--detector` 加 `choices=DETECTORS`，并把选择**下推**给 `scan()`（不再事后过滤）：

```python
    ap.add_argument("--detector", action="append", default=[], choices=DETECTORS,
                    help=f"只看某检测器（可重复）：{', '.join(DETECTORS)}")
```

```python
    hits, skipped = scan(state, db_path=args.db, window_hours=args.window_hours,
                         handoff_dir=args.handoff_dir,
                         detectors=tuple(args.detector) or None)
    hits = {k: [f for f in v if f.count >= args.min_count][: args.top]
            for k, v in hits.items()}
```

（删掉旧的 `hits = {k: v for k, v in hits.items() if k in args.detector}` 那一行。）

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_mine_workflow_signals.py -q`
Expected: PASS（既有 12 个 test 仍绿 + 新增 2 个绿）。

- [x] **Step 5: Defer commit**

---

### Task 3: 有界扫描 + deadline + 超时显式失败（AC-1 后半、AC-3②）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/mine_workflow_signals.py`
- Modify: `tests/unit/test_mine_workflow_signals.py`（**追加** 2 个 test）
- Modify: `tests/integration/test_session_lesson_mining.bats`（**追加** 1 个 test）

- [x] **Step 1: Write the failing test**

单元测试追加（断言扫描 SQL **带边界条件**、且**不是**无界全表 LIKE）：

```python
def test_handoff_scan_sql_has_rowid_bounds(tmp_path, monkeypatch):
    """AC-3②：扫描 SQL 必须带边界条件（rowid 区间），不得是无界全表 LIKE。"""
    db = _mk_db(tmp_path, [("ses_c1", "handoff_dispatch", 1_767_000_000_000)])
    seen = []
    real_connect = mws.sqlite3.connect

    class _Wrap:
        def __init__(self, con):
            self._con = con

        def execute(self, sql, params=()):
            seen.append(sql)
            return self._con.execute(sql, params)

        def __getattr__(self, name):
            return getattr(self._con, name)

    def _connect(*args, **kwargs):
        return _Wrap(real_connect(*args, **kwargs))

    monkeypatch.setattr(mws.sqlite3, "connect", _connect)
    mws.detect_handoff_churn(tmp_path, db_path=db)
    scan_sql = [s for s in seen if "session_part" in s]
    assert scan_sql, seen
    for sql in scan_sql:
        assert "rowid" in sql, sql
        assert "LIMIT" not in sql.upper() or "rowid" in sql, sql
```

超时显式失败（单元层）追加：

```python
def test_handoff_churn_timeout_is_explicit_failure(tmp_path):
    """AC-1 后半：deadline 先到 ⇒ 显式失败（skipped 写原因），不得静默空表。"""
    db = _mk_db(tmp_path, [("ses_c1", "handoff_dispatch", 1_767_000_000_000)])
    errors = []
    mws.detect_handoff_churn(tmp_path, db_path=db, scan_timeout=0.0, errors=errors)
    assert any("超时" in e or "截断" in e for e in errors), errors
```

集成层追加（**退出码非 0** + `skipped` 含「超时/截断」）：

```bats
@test "mine_workflow_signals: 扫描超时显式失败（非 0 + skipped 含原因）" {
    T="$(mktemp -d)"
    DB="$T/scale.db"
    python3 "$REPO_ROOT/tests/fixtures/make_workflow_signals_scale_db.py" \
        --out "$DB" --tool-rows 50000 --hits 3
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" \
        --state-dir "$T" --db "$DB" --detector handoff_churn --window-hours 720 \
        --scan-timeout-seconds 0 --format json --out "$T/o.json"
    [ "$status" -ne 0 ]
    python3 - "$T/o.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
assert any("超时" in r or "截断" in r for r in d["skipped"]), d["skipped"]
PY
    rm -rf "$T"
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_mine_workflow_signals.py -q`
Expected: FAIL —— `detect_handoff_churn` 无 `scan_timeout` / `errors` 参数，扫描 SQL 无 rowid 边界。

- [x] **Step 3: Write minimal implementation**

在 `mine_workflow_signals.py` 中新增常量与两个辅助函数，并改写 `detect_handoff_churn` 的 DB 分支：

```python
DEFAULT_SCAN_TIMEOUT_SECONDS = 600.0
SCAN_CHUNK_ROWS = 20_000
MAX_SCAN_CHUNKS = 2_000
_LIKE_RESUME = '%"handoff_resume"%'
_LIKE_DISPATCH = '%"handoff_dispatch"%'


class SignalScanError(RuntimeError):
    """流程信号扫描的硬失败（DB 不可用 / 扫描超时）—— 取不到证，不得读成「无信号」。"""


def _session_parents(con: sqlite3.Connection) -> dict[str, str | None]:
    """一次读完 session 表的 parent 映射（上溯不再 N+1 查询）。"""
    return {row[0]: row[1] for row in con.execute("SELECT id, parent_id FROM session")}


def _session_root_from(parents: dict[str, str | None], sid: str) -> str:
    """沿 parent_id 上溯到根（查不到即自身）—— 与旧 _session_root 同语义。"""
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
    """按 rowid 区间分块扫描 tool 行 ⇒ (rows, truncated)。

    每块 SQL 都带 `rowid >= ? AND rowid <= ?` 边界条件；块间检查 deadline，
    超时即早停并返回 truncated=True（调用方负责显式报告）。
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
            return 1  # 中断当前语句（sqlite3 抛 OperationalError: interrupted）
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
```

`detect_handoff_churn` 的 DB 分支改为：

```python
def detect_handoff_churn(state_dir: Path, *, db_path: Path | str | None = None,
                         window_hours: float = 24,
                         handoff_dir: Path | str | None = None,
                         scan_timeout: float | None = None,
                         errors: list[str] | None = None) -> list[Finding]:
    """会话族 handoff 往返检测。

    `errors` 为 None ⇒ 硬失败直接抛 SignalScanError（直接调用者不许静默拿到空表）；
    传入 list ⇒ 硬失败写进该 list（CLI 侧据此置非 0 退出码 + skipped 原因）。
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
    # ……以下 handoff_dir 文件行 + 分组 + 窗口判定逻辑逐字不动……
```

`_fail` 辅助：

```python
def _fail(errors: list[str] | None, reason: str) -> None:
    if errors is None:
        raise SignalScanError(reason)
    errors.append(reason)
```

CLI 侧：`main()` 增加 `--scan-timeout-seconds`（默认 `DEFAULT_SCAN_TIMEOUT_SECONDS`），
并把 `errors` 收进 `scan()` 的 `failures` 列表 ⇒ 有失败则 `return 1`。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_mine_workflow_signals.py -q && bats tests/integration/test_session_lesson_mining.bats`
Expected: 全绿。

- [x] **Step 5: Defer commit**

---

### Task 4: 语义等价 + DB 错误显式化 + JSON 4 键恒在（AC-2、AC-4、AC-5 中段）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/mine_workflow_signals.py`
- Modify: `tests/unit/test_mine_workflow_signals.py`（**追加** 2 个 test）

- [x] **Step 1: Write the failing test**

```python
def test_handoff_churn_hit_set_unchanged_on_fixture(tmp_path):
    """AC-2：族内相对窗口语义不变（首条早于窗口、末条在窗口内 ⇒ 仍报同一族）。"""
    state = tmp_path / "state"
    (state / "handoff").mkdir(parents=True)
    ms = int(datetime(2026, 12, 27, 1, tzinfo=timezone.utc).timestamp() * 1000)
    db = _mk_db(tmp_path, [
        ("ses_c1", "handoff_dispatch", ms - 20 * 3600 * 1000),   # 族内首条：窗口外
        ("ses_c1", "handoff_resume", ms),
        ("ses_c1", "handoff_dispatch", ms + 60_000),
    ])
    got = mws.detect_handoff_churn(state, db_path=db, window_hours=24)
    assert len(got) == 1, got
    assert got[0].session_id == "ses_c1"
    assert got[0].count == 2, got[0].count   # 窗口 = 以末条为基准前推 24h


def test_handoff_churn_broken_db_is_explicit_failure(tmp_path):
    """AC-5 中段：DB 存在但不可用（缺表）⇒ 显式失败，不得静默空表。"""
    db = tmp_path / "broken.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE unrelated (x integer)")
    con.commit()
    con.close()
    errors = []
    got = mws.detect_handoff_churn(tmp_path, db_path=db, errors=errors)
    assert got == []
    assert errors, "DB 不可用必须显式报出（skipped 原因），不得静默空表"
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_mine_workflow_signals.py -q`
Expected: FAIL —— 缺表 DB 当前被 `except sqlite3.Error: rows = []` 吞掉（errors 为空）。

- [x] **Step 3: Write minimal implementation**

Task 3 的 `_fail` + `_session_parents` 已覆盖「DB 缺表 ⇒ 显式失败」（`_session_parents` 的
`SELECT id, parent_id FROM session` 在缺表时抛 `sqlite3.Error` ⇒ 被 `except sqlite3.Error`
捕获 ⇒ `_fail(errors, ...)`）。本步只需确认 JSON 侧：

```python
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
```

（`hits` 已是 4 键恒在（Task 2 的 `scan()` 构造），此处**逐字不动**；只要不再做
`if k in args.detector` 的事后过滤即可。）

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_mine_workflow_signals.py -q`
Expected: PASS。

- [x] **Step 5: Defer commit**

---

### Task 5: 文档同形（AC-7）

**Files:**
- Modify: `skills/session-lesson-mining/SKILL.md`（P6 节）
- Modify: `skills/session-lesson-mining/README.md`（参数表）

- [x] **Step 1: Write the failing test**

在 `tests/integration/test_session_lesson_mining.bats` 追加（文档描述与实现同形的锚点断言）：

```bats
@test "mine_workflow_signals: SKILL.md P6 记载规模维度/超时显式失败/剪枝语义" {
    SK="$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q "scan-timeout-seconds" "$SK"
    grep -qE "超时" "$SK"
    grep -qE "剪枝|不打开" "$SK"
    grep -qE "不完整" "$SK"
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "P6 记载"`
Expected: FAIL —— SKILL.md 尚无这些描述。

- [x] **Step 3: Write minimal implementation**

在 `skills/session-lesson-mining/SKILL.md` 的 P6 节追加一段（措辞与实现逐条对应）：

```markdown
### P6 规模维度与失败语义（2027-01-02）

- **规模维度**：判定逻辑毫秒级；瓶颈在 `handoff_churn` 对会话库 `session_part` 的扫描。
  真实会话库（3.8 GB / 42 万行）上单次全表扫描需数分钟 ⇒ 本入口按 `rowid` 区间**分块扫描**
  （每块 SQL 带 `rowid` 边界条件）+ `--scan-timeout-seconds` deadline（默认 600s）+ 早停。
- **超时 / 截断 ⇒ 显式失败**：扫描超时或被截断时**退出码非 0** 且 `skipped` 写明
  「扫描超时/已截断（命中集合不完整）」——**不得**把它读成「无 churn」。
- **`--detector` 剪枝**：只跑被选中的检测器；未选中 `handoff_churn` ⇒ **不打开 sqlite**
  （秒级返回），也不追加 `session db missing` 这条 skip。
- **skipped 两类语义**：**缺证**（DB 文件不存在 / 事件文件缺失）⇒ skip + 退出码 **0**
  （skip ≠ pass，但缺证不是失败）；**取不到证且已尝试**（DB 锁 / 损坏 / 缺表 / 扫描超时）
  ⇒ skip + 退出码**非 0**。
- **`--detector` 合法值**：`stage_dangling` / `verifier_without_builder` / `phase_retry` /
  `handoff_churn`；未知值**显式报错**（用法提示 + 非 0 退出码），不再静默空表。
- **JSON 形状不变**：顶层键仍是 `state_dir` / `hits` / `counts` / `skipped`；
  `hits` / `counts` **恒含 4 个 key**（未选中者 `[]`）。
```

并在 `README.md` 的参数表补一行：`--scan-timeout-seconds`（handoff_churn 扫描 deadline，
默认 600；超时 ⇒ 非 0 + skipped 原因）。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "P6 记载"`
Expected: PASS。

- [x] **Step 5: Defer commit**

---

### Task 6: 回归门（AC-6）

**Files:**
- Modify: `openspec/changes/fix-workflow-signals-detector-usability/tasks.md`（勾选）

- [x] **Step 1: Run the full guard set**

```bash
python3 -m pytest tests/unit/test_mine_workflow_signals.py -q
bats tests/integration/test_session_lesson_mining.bats
bash skills/session-lesson-mining/scripts/selftest.sh
./test.sh --gates
openspec validate --all
```

Expected: 全绿；且 `git diff --stat` 显示**既有断言文件只有新增行**（无删除/修改行）：

```bash
git diff --numstat -- tests/unit/test_mine_workflow_signals.py tests/integration/test_session_lesson_mining.bats skills/session-lesson-mining/scripts/selftest.sh
```

Expected: 三个文件的新增行数 > 0、**删除行数 = 0**（AC-6「既有断言逐字未改」）。

- [x] **Step 2: Verify the plan's own acceptance**

逐条核对 proposal 的 AC-1..AC-7，为每条写下取证命令与输出摘要。

- [x] **Step 3: Update tasks.md checkboxes**

把 `openspec/changes/fix-workflow-signals-detector-usability/tasks.md` 中本 change 的
`- [ ]` 逐条改成 `- [x]`。

- [x] **Step 4: Run test to verify it passes**

Run: `grep -c '^- \[x\]' openspec/changes/fix-workflow-signals-detector-usability/tasks.md`
Expected: ≥ 6。

- [x] **Step 5: Defer commit**
