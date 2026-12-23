# add-delegate-session-leak-visibility Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make abnormally terminated (`kill -9`) delegate sessions visible via a **read-only derived** state `stale-delegate` in `rddf sessions list` / `show`, and make `rddf sessions gc` report their count without changing state.

**Architecture:** Add a pure helper `delegate_staleness(session) -> bool` in `skills/rddf-session/scripts/rddf_session_pkg/_commands.py` (signals: pair.json readable and this work_root has no occupying entry matching `execution_session_id`, OR ledger.jsonl has a non-empty outcome for it; fail-open; explicitly ignores `last_heartbeat`). `_lib/cli/sessions_cmd.py` only renders it (list STATE column `STALE`, show line `effective_state: stale-delegate`, gc count line `stale delegate sessions: N`). No schema / state machine changes.

**Tech Stack:** Python 3.12, pytest, bash bats.

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/rddf-session/scripts/rddf_session_pkg/_commands.py` | `_pair_slot_occupant()`, `_ledger_file()`, `delegate_staleness(session)` |
| `_lib/cli/sessions_cmd.py` | list STATE 列 `STALE` / show `effective_state:` / gc `stale delegate sessions: N` |
| `skills/rddf-session/SKILL.md` | 一句：stale-delegate 是只读派生，不落 sessions.json |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_rddf_session.py` | 新增单测（信号 a/b、正常 delegate 不误判、fail-open、边界用例、只读 sha256、gc 不改 state） |

---

### Task 1: `_commands.py` — read-only `delegate_staleness`

**Files:**
- Modify: `skills/rddf-session/scripts/rddf_session_pkg/_commands.py`

- [x] **Step 1: Write the failing test** (Task 4 holds the test code; helpers fail to import until Step 3)

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_rddf_session.py -q`
Expected: FAIL (ImportError: cannot import name `delegate_staleness`)

- [x] **Step 3: Write minimal implementation**

Extract `_pair_slot_occupant()` from `_slot_occupant_session_id()` and add `_ledger_file()` + `delegate_staleness()`:

```python
def _pair_slot_occupant() -> Optional[str]:
    """本工作树占槽条目的 session id。

    返回：None = pair.json 不可用（缺失/损坏/不可解析）；"" = pair 可读但本
    work_root 无占槽条目；否则 = 匹配的占用者 session id。
    判据与 `_slot_occupant_session_id()` 相同（`_SLOT_OCCUPYING_STATES`）。
    """
    path = _slot_pair_file()
    if path is None or not path.is_file():
        return None
    work_root = _work_root()
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    pairs = doc.get("pairs") if isinstance(doc, dict) else None
    if not isinstance(pairs, dict):
        return None
    for sid, entry in pairs.items():
        if not isinstance(entry, dict):
            continue
        entry_root = entry.get("work_root")
        if not isinstance(entry_root, str) or os.path.abspath(entry_root) != work_root:
            continue
        if entry.get("state") not in _SLOT_OCCUPYING_STATES:
            continue
        return sid if isinstance(sid, str) else ""
    return ""


def _slot_occupant_session_id() -> Optional[str]:
    """本工作树的占槽执行体 session id；任何失败一律 None（护栏 G-6）。"""
    return _pair_slot_occupant() or None


def _ledger_file() -> Optional["pathlib.Path"]:
    """ledger.jsonl 落点 = 与 pair.json 同目录（stateRoot/.rddf/state）。"""
    path = _slot_pair_file()
    if path is None:
        return None
    return path.parent / "ledger.jsonl"


def delegate_staleness(session: RddfSession) -> bool:
    """只读派生：该记录是否 `stale-delegate`（不写任何状态）。

    仅对 `state == "active"` 且 `execution_scope == "delegate"` 生效。
    信号（二选一命中即 stale；不可读/缺失则该信号不成立 ⇒ fail-open）：
      (a) pair.json 可读且本 work_root 无匹配该 execution_session_id 的占槽条目；
      (b) ledger.jsonl 可读且该 execution_session_id 有非空 outcome（终端结果）。
    显式排除 `last_heartbeat`（ADR-0064 D4 / V-7：delegate 不受心跳约束）。
    """
    if session.state != "active" or session.execution_scope != "delegate":
        return False
    sid = session.execution_session_id or ""
    if not sid:
        return False
    occupant = _pair_slot_occupant()
    if occupant is not None and occupant != sid:
        return True
    ledger = _ledger_file()
    if ledger is not None and ledger.is_file():
        outcome, _reason = latest_delegate_outcome(str(ledger), sid)
        if outcome:
            return True
    return False
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_rddf_session.py -q`
Expected: PASS

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 2: `_lib/cli/sessions_cmd.py` — list / show / gc rendering

**Files:**
- Modify: `_lib/cli/sessions_cmd.py`（`_list_sessions` / `_show_session` / `_gc_sessions`）

- [x] **Step 1: `list` — STATE 列显示 `STALE`（只读）**

在 `_list_sessions()` 的循环里（lazy import 避免破坏 `_get_coordinator` 的延迟导入）：

```python
    from skills.rddf_session.scripts.rddf_session_pkg._commands import delegate_staleness
    ...
    for s in sessions:
        sid = (s.session_id or "?")[:32]
        kind = (s.kind or "?")[:14]
        state = "STALE" if delegate_staleness(s) else (s.state or "?")
        state = state[:10]
        ...
```

- [x] **Step 2: `show` — 固定行 `effective_state:`**

在 `_show_session()` 的 `print(f"state: ...")` 之后：

```python
    effective_state = "stale-delegate" if delegate_staleness(s) else s.state
    print(f"effective_state:           {effective_state}")
```

- [x] **Step 3: `gc` — 只报告计数，不改 state**

在 `_gc_sessions()` 的 orphaned 报告之后：

```python
    try:
        from skills.rddf_session.scripts.rddf_session_pkg._commands import delegate_staleness
        stale = [s.session_id for s in coord.list_sessions() if delegate_staleness(s)]
    except Exception:  # noqa: BLE001 — 只读报告不得阻塞 gc
        stale = []
    print(f"stale delegate sessions: {len(stale)}")
    for sid in stale:
        print(f"   - {sid}")
```

- [x] **Step 4: Run tests**

Run: `python3 -m pytest tests/unit/test_rddf_session.py tests/unit/test_sessions_list_parallel.py -q`
Expected: PASS

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 3: `skills/rddf-session/SKILL.md` — one sentence

**Files:**
- Modify: `skills/rddf-session/SKILL.md`（Architecture 段，Heartbeat 一条之后）

- [x] **Step 1: Add the bullet**

`- **stale-delegate**（只读派生，不落 \`sessions.json\`）：\`execution_scope == "delegate"\` 且 \`state == "active"\` 的记录，在 \`sessions list\`（STATE \`STALE\`）/ \`sessions show\`（\`effective_state: stale-delegate\`）中按「\`pair.json\` 可读且本 work_root 无匹配该 \`execution_session_id\` 的占槽条目」或「\`ledger.jsonl\` 有该执行体的非空 \`outcome\`」派生；\`sessions gc\` 只报计数不改 state。心跳超时判定不适用（ADR-0064 D4 / V-7）；pair/ledger 缺失或损坏时 fail-open。`

- [x] **Step 2: Verify** (`grep -n "stale-delegate" skills/rddf-session/SKILL.md`)

- [x] **Step 3: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 4: `tests/unit/test_rddf_session.py` — regression tests + fixtures

**Files:**
- Modify: `tests/unit/test_rddf_session.py`

- [x] **Step 1: Add tests** (all use `RDDF_STATE_ROOT` / `RDDF_WORK_ROOT` / `RDDF_PAIR_FILE` env overrides with `tmp_path`)

覆盖：
- 信号 (a)：`sessions.json` 有 `execution_scope="delegate"` + `state="active"` 记录；pair.json 存在且无匹配占槽条目（或 `idle` 残留 / 属于别的 work_root）⇒ `delegate_staleness` True；`show` 含 `effective_state: stale-delegate`；`list` 该行 `STALE`。
- 信号 (b)：pair 缺失（fail-open）+ ledger.jsonl 含该 `execution_session_id` 的非空 `outcome` ⇒ True；ledger 缺该条 / 仅空 outcome / 坏行 ⇒ False。
- 正常 delegate：pair 占槽条目匹配 sid 且 ledger 无终端 outcome ⇒ False（`show` 不但 `stale-delegate`，`list` 不显示 `STALE`）。
- 边界：`idle` 残留（非占槽态）⇒ 若 pair 可读且无占槽条目则 stale (a)；pair `active` 长任务（匹配）⇒ 不误判；缺失 pair ⇒ 仅 (b) 可命中；旧记录无 `execution_scope`（归一化默认 local）⇒ False；坏 JSONL ⇒ 仅跳过坏行；多 delegate 记录按 `execution_session_id` 各自匹配；worktree stateRoot（`RDDF_STATE_ROOT` 指向主仓 state 而 `RDDF_WORK_ROOT` 指向 worktree）。
- 只读契约（AC-5）：`sessions list` / `show` 前后 `sessions.json` sha256 不变。
- gc（AC-2）：`rddf sessions gc` 输出含 `stale delegate sessions: N`、rc 0、`sessions.json` 字节不变、delegate 记录仍 `active`（未转 orphaned）。
- V-7 不回归（AC-3）：`delegate` 记录 `last_heartbeat` 远超阈值 ⇒ `check_heartbeat_timeouts` 后仍 `active`；`local` 同条件 ⇒ `orphaned`。

- [x] **Step 2: Run test to verify it fails before impl / passes after**

Run: `python3 -m pytest tests/unit/test_rddf_session.py -q`

- [x] **Step 3: Verify guard can go red**

临时让 `delegate_staleness` 恒返回 False（或删掉渲染行）⇒ 新用例必红；恢复。

- [x] **Step 4: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 5: Gates + existing sessions bats

**Files:**
- Verify: `tests/unit/test_rddf_session.py`, `tests/integration/test_rddf_session_*.bats`

- [x] **Step 1: gates**

Run: `./test.sh --gates`
Expected: ALL PASSED

- [x] **Step 2: existing sessions bats**

Run: `bats tests/integration/test_rddf_session_delegate_identity.bats tests/integration/test_rddf_session_current.bats tests/integration/test_rddf_session_auto_archive.bats`
Expected: all passed

- [x] **Step 3: corpus snapshot**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q`
Expected: 2 passed（improvement 正文未改）

- [x] **Step 4: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。
