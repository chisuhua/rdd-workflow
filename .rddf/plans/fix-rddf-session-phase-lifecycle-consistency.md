# fix-rddf-session-phase-lifecycle-consistency Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 让 `rddf-session` 的状态面（`sessions.json` / `sessions.archive.json`）与事件面（`events.jsonl`）在**终态**上一致：四条终态入边补 `phase_completed`（幂等、readonly 零写、写失败不阻断）；`stage_verify` 父缺失显式标注（`parent_missing: true` + stdout 提示）；提供可机判的两面一致性核对函数；流程类判别力反例走 `tests/fixtures/` 有界片段。

**Architecture:** 在 `_commands.py` 把「进入终态 ⇒ 落 `phase_completed`」抽成共用 `_emit_terminal_event()`（写前查同 `session_id` 是否已有 `phase_completed` ⇒ 幂等；try/except 包住 ⇒ best-effort；在 store 文件锁**之外**调用 ⇒ 不形成锁序）；`update_session_status()` / `abandon()` / `check_heartbeat_timeouts(readonly=False)` 三条入边调用它；`rddf_session_hooks.sh` 的 close hook 删掉手工 append（改由 `update_session_status` 统一负责），entry hook 的父查找为空时给 `phase_started` 事件加 `parent_missing: true` + stdout 一行提示。新增 `_lib/rddf_session_consistency.py`（函数 + `python -m` 入口）。`tests/fixtures/` 放两组有界夹具（构造一致夹具 + 历史漂移片段）。

**Tech Stack:** Python 3.12（stdlib）、bats-core、bash。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rddf-session/scripts/rddf_session_pkg/_commands.py` | `_emit_terminal_event()`（幂等 + best-effort）；`update_session_status` / `abandon` / `check_heartbeat_timeouts` 三条终态入边接上 |
| `skills/rddf-session/scripts/rddf_session_hooks.sh` | close hook 去掉手写 append（改由 `update_session_status` 落事件）；entry hook 父缺失 ⇒ `parent_missing: true` + stdout 提示 |
| `_lib/rddf_session_consistency.py` | 新增：两面一致性核对函数 `check_consistency(state_dir)` + `python -m` CLI |
| `skills/session-lesson-mining/SKILL.md` | P4 补一句：流程状态类判据的判别力走 `tests/fixtures/` 片段，不依赖 `git archive` 快照 |

### Tests / Fixtures

| File | Responsibility |
|---|---|
| `tests/unit/test_rddf_session_terminal_events.py` | AC-1/2/3/4：三条入边落事件、幂等、readonly 零写、写失败不阻断 |
| `tests/integration/test_rddf_session_phase_lifecycle.bats` | AC-1 close hook 落事件（单条）；AC-6 `stage_verify` 缺父标注；AC-9 gitignore + SKILL.md |
| `tests/unit/test_rddf_session_consistency.py` | AC-5/7：一致性核对函数 + CLI；历史片段如实报缺项 |
| `tests/fixtures/rddf_session_consistency/{sessions.json,sessions.archive.json,events.jsonl,README.md}` | 构造的一致夹具（四种终态全有事件；首行 `_meta` 注明来源/日期） |
| `tests/fixtures/rddf_session_events_fragment/{sessions.json,events.jsonl,README.md}` | 有界历史片段（悬空 stage / 缺父 verify / 已终态无事件；只含结构字段） |

---

### Task 1: 终态入边补 `phase_completed`（含 close hook 去重）

**Files:**
- Modify: `skills/rddf-session/scripts/rddf_session_pkg/_commands.py`
- Modify: `skills/rddf-session/scripts/rddf_session_hooks.sh`（close hook 删除手写 append）
- Test: `tests/unit/test_rddf_session_terminal_events.py`（新建）
- Test: `tests/integration/test_rddf_session_phase_lifecycle.bats`（新建）

- [x] **Step 1: Write the failing test**

新建 `tests/unit/test_rddf_session_terminal_events.py`：

```python
"""终态入边补 phase_completed（AC-1）。"""
import json
from pathlib import Path

from skills.rddf_session.scripts.rddf_session import RddfSessionCoordinator


def _events(path: Path):
    if not path.is_file():
        return []
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def _coord(tmp_path):
    return RddfSessionCoordinator(sessions_file=str(tmp_path / "sessions.json"))


def _make_stale(coord, sid):
    data = coord._store.read_unlocked()
    for s in data["sessions"]:
        if s["session_id"] == sid:
            s["last_heartbeat"] = "2020-01-01T00:00:00+00:00"
    coord._store.atomic_write(data)


def _done(events_path, sid):
    return [e for e in _events(events_path)
            if e.get("event_type") == "phase_completed"
            and (e.get("context") or {}).get("session_id") == sid]


def test_orphaned_by_heartbeat_emits_phase_completed(tmp_path):
    coord = _coord(tmp_path)
    sid = coord.create_session(kind="stage_builder", owner_opencode_session_id="ses_a",
                               goal={"intent": "rdd-builder"})
    _make_stale(coord, sid)
    assert coord.check_heartbeat_timeouts() == [sid]
    evs = _done(tmp_path / "events.jsonl", sid)
    assert len(evs) == 1, evs
    ctx = evs[0]["context"]
    assert ctx["kind"] == "stage_builder"
    assert ctx["owner_opencode_session_id"] == "ses_a"
    assert ctx["end_reason"] == "heartbeat-timeout"


def test_abandon_emits_phase_completed(tmp_path):
    coord = _coord(tmp_path)
    sid = coord.create_session(kind="stage_builder", owner_opencode_session_id="ses_a", goal={})
    coord.abandon(sid)
    evs = _done(tmp_path / "events.jsonl", sid)
    assert len(evs) == 1, evs
    assert evs[0]["context"]["end_reason"] == "user-abandoned"
    assert evs[0]["context"]["owner_opencode_session_id"] == "ses_a"


def test_update_session_status_failed_emits_phase_completed(tmp_path):
    coord = _coord(tmp_path)
    sid = coord.create_session(kind="stage_builder", owner_opencode_session_id="ses_a", goal={})
    coord.update_session_status(sid, "failed", end_reason="delegate-blocked")
    evs = _done(tmp_path / "events.jsonl", sid)
    assert len(evs) == 1, evs
    assert evs[0]["context"]["end_reason"] == "delegate-blocked"


def test_update_session_status_completed_emits_phase_completed(tmp_path):
    coord = _coord(tmp_path)
    sid = coord.create_session(kind="stage_builder", owner_opencode_session_id="ses_a", goal={})
    coord.update_session_status(sid, "completed", end_reason="phase-3-archive")
    evs = _done(tmp_path / "events.jsonl", sid)
    assert len(evs) == 1, evs
    ctx = evs[0]["context"]
    assert ctx["kind"] == "stage_builder"
    assert ctx["owner_opencode_session_id"] == "ses_a"
    assert ctx["end_reason"] == "phase-3-archive"
```

新建 `tests/integration/test_rddf_session_phase_lifecycle.bats`：

```bash
#!/usr/bin/env bats
load ../test_helper

setup() {
    export TEST_TMPDIR="$(mktemp -d)"
    export PROJECT_ROOT="$TEST_TMPDIR"
    mkdir -p "$PROJECT_ROOT/.rddf/state"
}
teardown() { rm -rf "$TEST_TMPDIR"; }

@test "close hook 落 phase_completed（单条，context 含 owner/end_reason）" {
    run bash -c "
set -e
export PROJECT_ROOT='$PROJECT_ROOT' OPENCODE_SESSION_ID='ses_A' RDDF_EVENTS_LOG_ENABLED=yes
source '$REPO_ROOT/skills/rddf-session/scripts/rddf_session_hooks.sh'
rddf_session_hook_entry 'stage_builder' 'rdd-builder' 'b' 'o'
rddf_session_hook_close 'stage_builder' 'phase-3-archive' 'rdd-builder'
"
    [ "$status" -eq 0 ]
    python3 - "$PROJECT_ROOT/.rddf/state" <<'PY'
import json, sys, pathlib
d = pathlib.Path(sys.argv[1])
sid = json.loads((d / "sessions.json").read_text())["sessions"][0]["session_id"]
evs = [json.loads(l) for l in (d / "events.jsonl").read_text().splitlines() if l.strip()]
done = [e for e in evs if e.get("event_type") == "phase_completed"
        and (e.get("context") or {}).get("session_id") == sid]
assert len(done) == 1, done
ctx = done[0]["context"]
assert ctx["kind"] == "stage_builder"
assert ctx["owner_opencode_session_id"] == "ses_A"
assert ctx["end_reason"] == "phase-3-archive"
PY
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_rddf_session_terminal_events.py -q` 与
`bats tests/integration/test_rddf_session_phase_lifecycle.bats -f "close hook"`
Expected: FAIL —— 三条入边目前只改状态面（`events.jsonl` 无 `phase_completed`），close hook 的单条断言因旧逻辑也写但 context 无 `end_reason` 而红。

- [x] **Step 3: Write minimal implementation**

`_commands.py` 新增方法（类内）：

```python
    def _emit_terminal_event(self, session: Dict[str, Any]) -> None:
        """终态入边补 phase_completed（幂等 + best-effort；须在 store 锁外调用）。"""
        try:
            from ..events_log import EventsLog
            sid = session.get("session_id")
            if not isinstance(sid, str) or not sid:
                return
            log = EventsLog(str(self._store._sessions_file.parent / "events.jsonl"))
            if any(
                e.get("event_type") == "phase_completed"
                and (e.get("context") or {}).get("session_id") == sid
                for e in log.read_since(0)
            ):
                return
            log.append_event(
                event_type="phase_completed",
                severity="info",
                message=f"rddf-session: {sid} -> {session.get('state')} ({session.get('end_reason')})",
                session_id=sid,
                kind=session.get("kind", ""),
                parent_session_id=session.get("parent_session_id"),
                owner_opencode_session_id=session.get("execution_session_id"),
                extra_context={"end_reason": session.get("end_reason")},
            )
        except Exception:
            pass
```

`update_session_status` 的 `_do_update` 里：`if new_state in _TERMINAL_STATES:` 分支中把 `s` 快照记到外层 `terminal_snapshot` 变量（dict），`with_file_lock` 返回后 `if terminal_snapshot: self._emit_terminal_event(terminal_snapshot)`。快照字段：`session_id` / `kind` / `parent_session_id` / `execution_session_id` / `state` / `end_reason`。

`abandon` 同样处理后 emit。`check_heartbeat_timeouts` 的 `_do_check` 里把被置 `orphaned` 的会话快照 append 到外层 `terminal_snapshots` 列表（仅 `not readonly`），锁外逐个 `_emit_terminal_event`。

`rddf_session_hooks.sh` 的 close 分支：删除 `# v3: write phase_completed event (best-effort)` 起至 `except Exception: pass` 的整段 append（`update_session_status` 已统一落事件，避免重复）；其他不动。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_rddf_session_terminal_events.py -q`（4 passed）与
`bats tests/integration/test_rddf_session_phase_lifecycle.bats -f "close hook"`（ok）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 2: 幂等 + readonly 零写 + 事件写失败不阻断

**Files:**
- Modify: `skills/rddf-session/scripts/rddf_session_pkg/_commands.py`（`_emit_terminal_event` 已幂等；readonly 分支不 emit）
- Test: `tests/unit/test_rddf_session_terminal_events.py`（追加）

- [x] **Step 1: Write the failing test**

在 `tests/unit/test_rddf_session_terminal_events.py` 追加：

```python
def test_timeout_idempotent_when_event_exists(tmp_path):
    coord = _coord(tmp_path)
    sid = coord.create_session(kind="stage_builder", owner_opencode_session_id="ses_a", goal={})
    evp = tmp_path / "events.jsonl"
    evp.write_text(json.dumps({"event_type": "phase_completed", "ts": "2026-01-01T00:00:00+00:00",
                               "context": {"session_id": sid, "kind": "stage_builder",
                                           "owner_opencode_session_id": "ses_a",
                                           "end_reason": "pre-seeded"}}) + "\n")
    _make_stale(coord, sid)
    coord.check_heartbeat_timeouts()
    assert len(_done(evp, sid)) == 1  # 不得追加第二条


def test_heartbeat_timeout_readonly_writes_nothing(tmp_path):
    coord = _coord(tmp_path)
    sid = coord.create_session(kind="stage_builder", owner_opencode_session_id="ses_a", goal={})
    _make_stale(coord, sid)
    before_s = (tmp_path / "sessions.json").read_bytes()
    assert not (tmp_path / "events.jsonl").exists()
    assert coord.check_heartbeat_timeouts(readonly=True) == [sid]
    assert (tmp_path / "sessions.json").read_bytes() == before_s
    assert not (tmp_path / "events.jsonl").exists()


def test_heartbeat_timeout_event_write_failure_does_not_block(tmp_path):
    coord = _coord(tmp_path)
    sid = coord.create_session(kind="stage_builder", owner_opencode_session_id="ses_a", goal={})
    _make_stale(coord, sid)
    (tmp_path / "events.jsonl").mkdir()  # 让 append 的 open 失败（IsADirectoryError）
    assert coord.check_heartbeat_timeouts() == [sid]  # 不抛错
    data = json.loads((tmp_path / "sessions.json").read_text())
    assert [s for s in data["sessions"] if s["session_id"] == sid][0]["state"] == "orphaned"
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_rddf_session_terminal_events.py -q`
Expected: 幂等/readonly/写失败三项中至少一项红（若 Task 1 实现已覆盖，则作为回归护栏；写失败项在未 try/except 时会抛错）。

- [x] **Step 3: Write minimal implementation**

确认 Task 1 的 `_emit_terminal_event` 已 `try/except Exception` 包裹（事件写失败仅吞异常）、在 `read_since` 查重后才 append；`check_heartbeat_timeouts` 仅在 `not readonly` 时收集快照并 emit。若缺则补齐。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_rddf_session_terminal_events.py -q`（7 passed）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 3: `stage_verify` 父缺失显式标注（`parent_missing: true` + stdout）

**Files:**
- Modify: `skills/rddf-session/scripts/rddf_session_hooks.sh`（entry 的 python heredoc）
- Test: `tests/integration/test_rddf_session_phase_lifecycle.bats`（追加）

- [x] **Step 1: Write the failing test**

在 `tests/integration/test_rddf_session_phase_lifecycle.bats` 追加：

```bash
@test "stage_verify 无 active stage_builder ⇒ parent_missing:true + stdout 可见提示" {
    run bash -c "
set -e
export PROJECT_ROOT='$PROJECT_ROOT' OPENCODE_SESSION_ID='ses_A' RDDF_EVENTS_LOG_ENABLED=yes
source '$REPO_ROOT/skills/rddf-session/scripts/rddf_session_hooks.sh'
rddf_session_hook_entry 'stage_verify' 'rdd-verifier' 'v' 'o'
"
    [ "$status" -eq 0 ]
    [[ "$output" == *"parent_missing"* ]]
    python3 - "$PROJECT_ROOT/.rddf/state/events.jsonl" <<'PY'
import json, sys
evs = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
started = [e for e in evs if e.get("event_type") == "phase_started" and e["context"].get("kind") == "stage_verify"]
assert started, evs
assert started[-1]["context"].get("parent_missing") is True, started[-1]
PY
}

@test "stage_verify 有 active stage_builder ⇒ 不标 parent_missing" {
    run bash -c "
set -e
export PROJECT_ROOT='$PROJECT_ROOT' OPENCODE_SESSION_ID='ses_A' RDDF_EVENTS_LOG_ENABLED=yes
source '$REPO_ROOT/skills/rddf-session/scripts/rddf_session_hooks.sh'
rddf_session_hook_entry 'stage_builder' 'rdd-builder' 'b' 'o'
rddf_session_hook_entry 'stage_verify' 'rdd-verifier' 'v' 'o'
"
    [ "$status" -eq 0 ]
    python3 - "$PROJECT_ROOT/.rddf/state/events.jsonl" <<'PY'
import json, sys
evs = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
started = [e for e in evs if e.get("event_type") == "phase_started" and e["context"].get("kind") == "stage_verify"]
assert started[-1]["context"].get("parent_session_id") is not None, started[-1]
assert started[-1]["context"].get("parent_missing") is not True, started[-1]
PY
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_rddf_session_phase_lifecycle.bats -f "parent_missing"`
Expected: FAIL —— 当前 `parent_id = None` 静默，事件 context 无 `parent_missing`，stdout 无提示。

- [x] **Step 3: Write minimal implementation**

`rddf_session_hooks.sh` 的 entry heredoc（`parent_id = None` 那段之后）：

```python
parent_missing = bool(parent_kind) and parent_id is None
```

`print(f"rddf-session: {sid} (...")` 之后加：

```python
    if parent_missing:
        print(f"rddf-session: ⚠️ parent_missing: {kind} 无同 owner 的 active 父 {parent_kind}（parent=null）")
```

`EventsLog(...).append_event(...)` 调用加：

```python
                extra_context={"parent_missing": True} if parent_missing else None,
```

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_rddf_session_phase_lifecycle.bats`（全绿）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 4: 两面一致性核对函数 + CLI

**Files:**
- Create: `_lib/rddf_session_consistency.py`
- Test: `tests/unit/test_rddf_session_consistency.py`（新建）

- [x] **Step 1: Write the failing test**

新建 `tests/unit/test_rddf_session_consistency.py`：

```python
"""两面一致性核对函数（AC-5 / AC-7）。"""
import json
import subprocess
import sys
from pathlib import Path

from _lib.rddf_session_consistency import check_consistency

REPO = Path(__file__).resolve().parents[2]
FIX = REPO / "tests" / "fixtures" / "rddf_session_consistency"
FRAG = REPO / "tests" / "fixtures" / "rddf_session_events_fragment"


def test_consistent_fixture_zero_missing():
    r = check_consistency(FIX)
    assert r["terminal_count"] >= 1
    assert r["terminal_count"] == r["with_phase_completed_count"]
    assert r["missing_count"] == 0 and r["missing"] == []
    assert all("has_phase_completed" in s and "state" in s for s in r["sessions"])


def test_archived_sessions_are_included():
    r = check_consistency(FIX)
    archived = json.loads((FIX / "sessions.archive.json").read_text())
    arch_ids = {s["session_id"] for s in archived["sessions"]}
    assert arch_ids and arch_ids <= {s["session_id"] for s in r["sessions"]}


def test_historical_fragment_reports_missing_honestly():
    r = check_consistency(FRAG)
    assert r["missing_count"] == 3, r
    assert len(r["missing"]) == 3
    # 逐 session 对照：两面都给出
    for s in r["sessions"]:
        assert s["has_phase_completed"] is False
        assert s["state"] in ("completed", "failed", "abandoned", "orphaned")


def test_cli_entry_prints_json():
    p = subprocess.run([sys.executable, "-m", "_lib.rddf_session_consistency", str(FIX)],
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)
    assert out["missing_count"] == 0
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_rddf_session_consistency.py -q`
Expected: FAIL —— `ModuleNotFoundError: _lib.rddf_session_consistency`

- [x] **Step 3: Write minimal implementation**

新建 `_lib/rddf_session_consistency.py`：

```python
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
    base = Path(state_dir)
    rows = _load_sessions(base / "sessions.json") + _load_sessions(base / "sessions.archive.json")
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
        sessions.append({
            "session_id": sid,
            "kind": s.get("kind"),
            "state": state,
            "end_reason": s.get("end_reason"),
            "terminal": is_terminal,
            "has_phase_completed": has_ev,
        })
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
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_rddf_session_consistency.py -q`（4 passed，前提 Task 5 夹具已创建；按 TDD 顺序先在 Step 3 同一步创建最小夹具，Task 5 再补完整字段与校验用例）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 5: 有界夹具片段（两类）+ 历史实录如实报告

**Files:**
- Create: `tests/fixtures/rddf_session_consistency/{sessions.json,sessions.archive.json,events.jsonl,README.md}`
- Create: `tests/fixtures/rddf_session_events_fragment/{sessions.json,events.jsonl,README.md}`
- Test: `tests/unit/test_rddf_session_consistency.py`（追加结构字段断言）

- [x] **Step 1: Write the failing test**

在 `tests/unit/test_rddf_session_consistency.py` 追加：

```python
ALLOWED_SESSION_KEYS = {"session_id", "kind", "ts", "state", "end_reason"}
ALLOWED_CONTEXT_KEYS = {"session_id", "kind", "parent_session_id",
                        "owner_opencode_session_id", "parent_missing", "end_reason"}


def _fixture_dirs():
    return [FIX, FRAG]


def test_fixture_header_has_source_and_date():
    for d in _fixture_dirs():
        readme = (d / "README.md").read_text(encoding="utf-8")
        assert "2026-12-27" in readme and ("来源" in readme or "source" in readme.lower())
        first = (d / "events.jsonl").read_text(encoding="utf-8").splitlines()[0]
        meta = json.loads(first).get("_meta") or {}
        assert meta.get("source") and meta.get("captured_at")


def test_fixture_only_structural_fields():
    for d in _fixture_dirs():
        for name in ("sessions.json", "sessions.archive.json"):
            p = d / name
            if not p.is_file():
                continue
            for s in json.loads(p.read_text(encoding="utf-8")).get("sessions", []):
                assert set(s) <= ALLOWED_SESSION_KEYS, (name, set(s) - ALLOWED_SESSION_KEYS)
                for v in s.values():
                    assert not (isinstance(v, str) and v.startswith("/")), (name, v)
        for line in (d / "events.jsonl").read_text(encoding="utf-8").splitlines()[1:]:
            if not line.strip():
                continue
            row = json.loads(line)
            ctx = row.get("context") or {}
            assert set(ctx) <= ALLOWED_CONTEXT_KEYS, set(ctx) - ALLOWED_CONTEXT_KEYS
            assert "message" not in row  # 不含会话正文
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_rddf_session_consistency.py -q`
Expected: FAIL（夹具还不存在/缺 `_meta` 头）

- [x] **Step 3: Write minimal implementation**

创建两个夹具目录：

`tests/fixtures/rddf_session_consistency/README.md`（头：来源=`构造夹具（非真实数据）`，日期 `2026-12-27`，声明只含结构字段）：
- `sessions.json`：`_meta` + `version/sessions`；4 条**构造** session（completed/failed/abandoned/orphaned 各一，字段只含 `session_id/kind/ts/state/end_reason`；其中 2 条 active? 可另加 1 条 active 无事件）
- `sessions.archive.json`：1 条已归档 terminal session（其事件也在 events.jsonl 中）
- `events.jsonl`：首行 `{"_meta": {"source": "...", "captured_at": "2026-12-27", ...}}`；每 terminal 一条 `phase_completed`（context 只含结构键）

`tests/fixtures/rddf_session_events_fragment/README.md`（头：来源=`本机 .rddf/state 实测片段（2026-12-27 截取，脱敏）`）+ `sessions.json` + `events.jsonl`：
- 3 条 terminal session 无 `phase_completed`（覆盖「悬空 stage」「缺父 verify」「已终态但无事件」三类）；`events.jsonl` 首行 `_meta` + 2 条 `phase_started`（一条 stage_builder 悬空、一条 stage_verify context 带 `parent_missing: true`）。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_rddf_session_consistency.py -q`（6 passed）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 6: `SKILL.md` P4 补注 + `.gitignore` 断言 + AC-10 回归守卫

**Files:**
- Modify: `skills/session-lesson-mining/SKILL.md`（P4 节补一句）
- Test: `tests/integration/test_rddf_session_phase_lifecycle.bats`（追加）

- [x] **Step 1: Write the failing test**

在 `tests/integration/test_rddf_session_phase_lifecycle.bats` 追加：

```bash
@test ".rddf/state/ 仍被 gitignore + SKILL.md P4 写明流程状态类判别力走 fixtures 片段" {
    run git -C "$REPO_ROOT" check-ignore .rddf/state/events.jsonl
    [ "$status" -eq 0 ]
    grep -q 'tests/fixtures' "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -qE '流程状态|流程类' "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_rddf_session_phase_lifecycle.bats -f "gitignore"`
Expected: FAIL —— SKILL.md P4 尚未提 `tests/fixtures`。

- [x] **Step 3: Write minimal implementation**

`skills/session-lesson-mining/SKILL.md` 的「### P4 判别力反证」段落末尾加一条：

> ⚠ **流程状态类判据**（`.rddf/state/` 的 events/sessions 面）：`.rddf/state/` 不入库 ⇒ 判别力反例走
> `tests/fixtures/` 下的**有界片段**（只含结构字段），**不**依赖 `git archive` 快照。

AC-10 不改代码：确认 `tests/unit/test_workflow_synthesizer_events.py` 无改动。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_rddf_session_phase_lifecycle.bats`（全绿） +
`python3 -m pytest tests/unit/test_workflow_synthesizer_events.py -q`（绿）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

## Acceptance 覆盖对照

| AC | Task |
|---|---|
| AC-1（四条终态入边都落 phase_completed + context 字段） | Task 1 |
| AC-2（幂等：已有 phase_completed ⇒ 不追加第二条） | Task 2 |
| AC-3（readonly=True 零写） | Task 2 |
| AC-4（事件写失败不阻断状态面、不抛错） | Task 2 |
| AC-5（一致性夹具满足 + 历史存量如实报告缺项） | Task 4 + Task 5 |
| AC-6（stage_verify 缺父 ⇒ parent_missing:true + stdout 提示） | Task 3 |
| AC-7（可机判一致性核对入口：函数 + CLI） | Task 4 |
| AC-8（fixtures 只含结构字段 + 文件头注明来源与日期） | Task 5 |
| AC-9（.rddf/state 仍 gitignore + SKILL.md P4 补注） | Task 6 |
| AC-10（test_workflow_synthesizer_events.py 未改仍全绿） | Task 6（回归守卫） |
