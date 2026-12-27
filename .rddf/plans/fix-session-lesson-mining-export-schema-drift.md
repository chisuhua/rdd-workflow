# fix-session-lesson-mining-export-schema-drift Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 修复 `session-lesson-mining` 的导出器（`session_export.py`）：适配 2026-11-24 起的 `session_part` 分离表形状；按**会话**探测形状（V1 回落 + 混批次）；`--list`/`--last`/`--since` 发现 V1-only 会话；"有 `session_message` 行却只导出 user 行/0 行"必须失败；坏输入不静默；并补齐双形状夹具 + 真库冒烟 + 文档。

**Architecture:** 只改 `skills/session-lesson-mining/scripts/session_export.py` 的**数据来源/分派/守卫**三处（不动 `mine_lessons.py` 检测器语义）。形状判定从「按库」改为「按会话」：`session_shape(con, sid)` = 有 `session_message` 行 ⇒ `v2`，否则有 `part` 行 ⇒ `v1`；V2 正文 = 内联 `content[]` ∪ `session_part` 行（按 `(message_id, ordinal)` 去重）。`list_sessions()` 把 `session_v2` 与 `session`(V1) 两张源**取并集**。主循环按会话分派 exporter，结束后对每个会话跑「静默空转」守卫。全部只读（`mode=ro`）、确定性输出（幂等）。

**Tech Stack:** Python 3.12（stdlib：`sqlite3` / `json` / `argparse`）、bash、bats-core、`sqlite3` CLI（夹具造库）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/session-lesson-mining/scripts/session_export.py` | 会话级形状探测 / `session_part` 并集 / list_sessions 并集 / 静默空转守卫 / 坏输入错误 |
| `skills/session-lesson-mining/scripts/selftest.sh` | 新增「分离表形状」夹具段（用户正文 / tool status / error 文本 / exit 码 / `--max-text 0` 中段），保留既有内联夹具与 7 检测器断言 |
| `skills/session-lesson-mining/SKILL.md` | 已知边界 #4「会话库 schema 会变」同步（`session_part` 分离表） |
| `skills/session-lesson-mining/README.md` | 数据来源（实测）同步（V2 = `session_message` + `session_part`） |

### Tests

| File | Responsibility |
|---|---|
| `tests/integration/test_session_lesson_mining.bats` | 新增：V1-only 导出 / 混批次 / 去重 / 静默空转 / 坏输入 / 只读+幂等 / 真库冒烟（skip+原因）/ `mine_lessons` tool_error 端到端 |
| `skills/session-lesson-mining/scripts/selftest.sh` | 分离表形状夹具（AC-8）；既有 7 检测器 + 干净会话断言不删 |

---

### Task 1: 会话级形状探测 + 按会话分派 + 混批次

**Files:**
- Modify: `skills/session-lesson-mining/scripts/session_export.py`（新增 `_session_has_rows` / `session_shape`；`main()` 的 `gen = ...` 分派）
- Test: `tests/integration/test_session_lesson_mining.bats`

- [x] **Step 1: Write the failing test**

在 `tests/integration/test_session_lesson_mining.bats` 末尾追加（夹具 DB 同时含 V2 与 V1 两套表）：

```bash
@test "session-lesson-mining: 按会话探测形状（V1-only 会话可导出 + 混批次三形状各自导出）" {
    DB="$BATS_TMPDIR/shape.db"
    sqlite3 "$DB" <<'SQL'
create table session_v2 (id text primary key, title text, directory text, time_created integer);
create table session_message (id text primary key, session_id text, type text, seq integer,
                              time_created integer, time_updated integer, data text);
create table session_part (message_id text, session_id text, ordinal integer, type text,
                           call_id text, time_created integer, time_updated integer, data text);
create table session (id text primary key, title text, directory text, time_created integer);
create table message (id text primary key, session_id text, time_created integer, data text);
create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
insert into session_v2 values ('ses_inline','inline','/tmp',1000);
insert into session_message values ('m_i1','ses_inline','assistant',1,1001,1001,
  '{"agent":"build","content":[{"type":"text","text":"INLINE-BODY"}]}');
insert into session_v2 values ('ses_sep','sep','/tmp',2000);
insert into session_message values ('m_s1','ses_sep','assistant',1,2001,2001,'{"agent":"build","content":[]}');
insert into session_part values ('m_s1','ses_sep',0,'text',null,2001,2001,'{"type":"text","text":"PART-BODY"}');
insert into session values ('ses_v1','v1','/tmp',3000);
insert into message values ('mm1','ses_v1',3001,'{"role":"assistant","agent":"build"}');
insert into part values ('p1','mm1','ses_v1',3001,'{"type":"text","text":"V1-BODY"}');
SQL
    out="$BATS_TMPDIR/shape.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB" --session ses_inline --session ses_sep --session ses_v1 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    grep -q 'INLINE-BODY' "$out"
    grep -q 'PART-BODY' "$out"
    grep -q 'V1-BODY' "$out"
    [ "$(wc -l < "$out")" -eq 3 ]
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "按会话探测形状"`
Expected: FAIL —— 当前 `gen = export_v2 if has_table(con, "session_message") else export_v1` 是**全局**单一分派：`PART-BODY`/`V1-BODY` 都导不出（`ses_v1` 0 行），且 `ses_inline` 的 inline 仍出但混合计数不对。

- [x] **Step 3: Write minimal implementation**

`session_export.py` 新增：

```python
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
```

`main()` 把全局分派替换为按会话分派（在 `if not sessions: ...` 之后）：

```python
    buf = []
    for sid in sessions:
        shape = session_shape(con, sid)
        if shape == "v2":
            gen = export_v2
        elif shape == "v1":
            gen = export_v1
        else:
            print(f"⚠️  会话 {sid}: session_message / part 均无行 ⇒ 跳过", file=sys.stderr)
            continue
        buf.extend(gen(con, [sid], args.max_text, args.include_reasoning))
```

（删掉旧的 `gen = export_v2 if has_table(con, "session_message") else export_v1` 与其后的单次 `for rec in gen(...)` 循环。）

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "按会话探测形状"`
Expected: PASS（3 行：INLINE-BODY / PART-BODY / V1-BODY）。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 2: V2 正文来源 = 内联 `content[]` ∪ `session_part`（按 ordinal 去重）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/session_export.py`（`export_v2` + 新增 `_message_parts`）
- Test: `tests/integration/test_session_lesson_mining.bats`

- [x] **Step 1: Write the failing test**

追加：

```bash
@test "session-lesson-mining: V2 导出 session_part 分离表（tool status/exit/error）且同 ordinal 不重复" {
    DB="$BATS_TMPDIR/part.db"
    sqlite3 "$DB" <<'SQL'
create table session_v2 (id text primary key, title text, directory text, time_created integer);
create table session_message (id text primary key, session_id text, type text, seq integer,
                              time_created integer, time_updated integer, data text);
create table session_part (message_id text, session_id text, ordinal integer, type text,
                           call_id text, time_created integer, time_updated integer, data text);
insert into session_v2 values ('ses_p','p','/tmp',1000);
insert into session_message values ('m1','ses_p','assistant',1,1001,1001,
  '{"agent":"build","content":[{"type":"text","text":"INLINE-TEXT"}]}');
insert into session_part values ('m1','ses_p',0,'text',null,1001,1001,'{"type":"text","text":"PART-TEXT"}');
insert into session_part values ('m1','ses_p',1,'tool',null,1002,1002,
  '{"type":"tool","name":"shell","state":{"status":"completed","input":{"command":"false"},"content":[{"type":"text","text":"boom"}],"metadata":{"exit":1}}}');
insert into session_part values ('m1','ses_p',2,'tool',null,1003,1003,
  '{"type":"tool","name":"write","state":{"status":"error","error":"EACCES","metadata":{}}}');
SQL
    out="$BATS_TMPDIR/part.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB" --session ses_p --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    # 同 ordinal 去重：PART-TEXT 覆盖 INLINE-TEXT，只出现 1 条 text 行
    [ "$(grep -c 'PART-TEXT' "$out")" -eq 1 ]
    [ "$(grep -c 'INLINE-TEXT' "$out")" -eq 0 ]
    python3 - "$out" <<'PY'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
tools = [r for r in rows if r["kind"] == "tool"]
assert any(r["tool"] == "shell" and r["exit"] == 1 and "boom" in r["text"] for r in tools), rows
assert any(r["tool"] == "write" and r["status"] == "error" and "EACCES" in r["text"] for r in tools), rows
PY
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "分离表"`
Expected: FAIL —— `export_v2` 只遍历 `data.get("content", [])` ⇒ 0 行工具记录（`PART-TEXT` 缺失）。

- [x] **Step 3: Write minimal implementation**

```python
def _message_parts(con: sqlite3.Connection, sid: str, msg_id: str, data: dict) -> list[tuple[int, dict]]:
    """V2 正文来源 = 内联 content[] ∪ session_part 行（键 = ordinal，去重）。"""
    inline = data.get("content") or []
    if not has_table(con, "session_part"):
        return list(enumerate(inline))
    rows = con.execute(
        "select ordinal, data from session_part "
        "where session_id=? and message_id=? order by ordinal",
        (sid, msg_id),
    ).fetchall()
    if not rows:
        return list(enumerate(inline))
    merged = {i: part for i, part in enumerate(inline)}
    for r in rows:
        merged[r["ordinal"]] = json.loads(r["data"] or "{}")
    return [(k, merged[k]) for k in sorted(merged)]
```

`export_v2` 的 `for part in data.get("content", []) or []:` 改为：

```python
            for _ord, part in _message_parts(con, sid, r["id"], data):
                kind = part.get("type")
```

（其余 part 解析逻辑不动：`state.status` / `state.input` / `metadata.exit` / `state.error` / `_out_text(state.content)`）

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "分离表"` 且 `bash skills/session-lesson-mining/scripts/selftest.sh`
Expected: PASS（既有内联夹具与 7 检测器断言仍绿）。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 3: `list_sessions()` 并入 V1-only 会话（发现性）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/session_export.py`（`list_sessions`）
- Test: `tests/integration/test_session_lesson_mining.bats`

- [x] **Step 1: Write the failing test**

追加：

```bash
@test "session-lesson-mining: list_sessions 列出 V1-only 会话（--list / --last / --since）" {
    DB="$BATS_TMPDIR/list.db"
    sqlite3 "$DB" <<'SQL'
create table session_v2 (id text primary key, title text, directory text, time_created integer);
create table session_message (id text primary key, session_id text, type text, seq integer,
                              time_created integer, time_updated integer, data text);
create table session (id text primary key, title text, directory text, time_created integer);
create table message (id text primary key, session_id text, time_created integer, data text);
create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
insert into session_v2 values ('ses_v2x','v2','/tmp',1000);
insert into session_message values ('mu','ses_v2x','user',1,1001,1001,'{"text":"hi"}');
insert into session values ('ses_v1x','v1','/tmp',900);
insert into message values ('mm','ses_v1x',901,'{"role":"user"}');
insert into part values ('pp','mm','ses_v1x',902,'{"type":"text","text":"v1 hi"}');
SQL
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" --db "$DB" --list
    [ "$status" -eq 0 ]
    [[ "$output" == *"ses_v1x"* ]]
    # --last / --since 也要把 V1-only 会话纳入候选
    out="$BATS_TMPDIR/list_last.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB" --last 10 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    grep -q 'v1 hi' "$out"
    out2="$BATS_TMPDIR/list_since.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB" --since 1970-01-01 --max-text 0 --out "$out2"
    [ "$status" -eq 0 ]
    grep -q 'v1 hi' "$out2"
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "list_sessions 列出 V1-only"`
Expected: FAIL —— `list_sessions` 看到 `session_v2` 表就直接 return，V1-only 的 `ses_v1x` 不出现。

- [x] **Step 3: Write minimal implementation**

`list_sessions` 改为并集（两个源、按 id 去重、按 time 降序截断 `last or 50`）：

```python
def list_sessions(con: sqlite3.Connection, last: int | None) -> list[dict]:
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
    res = sorted(out.values(), key=lambda s: s["time"], reverse=True)
    return res[: (last or 50)]
```

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "list_sessions 列出 V1-only"`
Expected: PASS。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 4: 静默空转守卫（有 `session_message` 行却只剩 user 行/0 行 ⇒ 显式失败）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/session_export.py`（新增 `_silent_empty` + main 汇总退出码）
- Test: `tests/integration/test_session_lesson_mining.bats`

- [x] **Step 1: Write the failing test**

追加：

```bash
@test "session-lesson-mining: session_message 有行但导出只剩 user 行 ⇒ 非零退出 + stderr 告警" {
    DB="$BATS_TMPDIR/silent.db"
    sqlite3 "$DB" <<'SQL'
create table session_v2 (id text primary key, title text, directory text, time_created integer);
create table session_message (id text primary key, session_id text, type text, seq integer,
                              time_created integer, time_updated integer, data text);
insert into session_v2 values ('ses_s','s','/tmp',1000);
insert into session_message values ('u1','ses_s','user',1,1001,1001,'{"text":"user only"}');
insert into session_message values ('a1','ses_s','assistant',2,1002,1002,'{"agent":"build","content":[]}');
SQL
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB" --session ses_s --max-text 0 --out "$BATS_TMPDIR/silent.jsonl"
    [ "$status" -ne 0 ]
    [[ "$output" == *"只导出 user"* || "$output" == *"会话 ses_s"* ]]
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "静默空转\|只剩 user"`
Expected: FAIL —— 当前静默 exit 0。

- [x] **Step 3: Write minimal implementation**

新增：

```python
def _silent_empty(con: sqlite3.Connection, sid: str, rows: list[dict]) -> bool:
    if not has_table(con, "session_message"):
        return False
    n = con.execute(
        "select count(*) from session_message where session_id=?", (sid,)
    ).fetchone()[0]
    if not n:
        return False
    return all(r.get("role") == "user" for r in rows)
```

`main()` 的会话循环里改为（保留 Task 1 的分派）：

```python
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
```

并在写入 payload 之后、`return 0` 之前：

```python
    if silent:
        return 1
    return 0
```

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "只剩 user"`
Expected: PASS（status 非 0 + stderr 有警告）。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 5: 坏输入不静默 + 只读 + 幂等

**Files:**
- Modify: `skills/session-lesson-mining/scripts/session_export.py`（`main()` 的 `try/except` 包裹）
- Test: `tests/integration/test_session_lesson_mining.bats`

- [x] **Step 1: Write the failing test**

追加：

```bash
@test "session-lesson-mining: 坏输入不静默（缺列 / 畸形 JSON）+ 只读 + 幂等" {
    # ① session_message 缺 type 列 ⇒ 非零退出 + stderr 说明
    DB="$BATS_TMPDIR/bad.db"
    sqlite3 "$DB" 'create table session_v2 (id text primary key, title text, directory text, time_created integer); create table session_message (id text primary key, session_id text, seq integer, time_created integer, time_updated integer, data text);'
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB" --session ses_x --out "$BATS_TMPDIR/bad.jsonl"
    [ "$status" -ne 0 ]
    [[ "$output" == *"会话库"* || "$output" == *"type"* || "$output" == *"no such column"* ]]

    # ② session_part.data JSON 畸形 ⇒ 非零退出 + stderr 说明
    DB2="$BATS_TMPDIR/bad2.db"
    sqlite3 "$DB2" <<'SQL'
create table session_v2 (id text primary key, title text, directory text, time_created integer);
create table session_message (id text primary key, session_id text, type text, seq integer,
                              time_created integer, time_updated integer, data text);
create table session_part (message_id text, session_id text, ordinal integer, type text,
                           call_id text, time_created integer, time_updated integer, data text);
insert into session_v2 values ('ses_j','j','/tmp',1);
insert into session_message values ('m1','ses_j','assistant',1,1001,1001,'{"content":[]}');
insert into session_part values ('m1','ses_j',0,'text',null,1001,1001,'{not json');
SQL
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB2" --session ses_j --out "$BATS_TMPDIR/bad2.jsonl"
    [ "$status" -ne 0 ]
    [[ "$output" == *"畸形"* || "$output" == *"JSON"* ]]

    # ③ 只读（DB 字节不变）+ 幂等（两次输出逐字节一致）
    DB3="$BATS_TMPDIR/ok.db"
    sqlite3 "$DB3" <<'SQL'
create table session_v2 (id text primary key, title text, directory text, time_created integer);
create table session_message (id text primary key, session_id text, type text, seq integer,
                              time_created integer, time_updated integer, data text);
create table session_part (message_id text, session_id text, ordinal integer, type text,
                           call_id text, time_created integer, time_updated integer, data text);
insert into session_v2 values ('ses_ok','ok','/tmp',1);
insert into session_message values ('u1','ses_ok','user',1,1001,1001,'{"text":"hello"}');
insert into session_message values ('m1','ses_ok','assistant',2,1002,1002,'{"agent":"build","content":[]}');
insert into session_part values ('m1','ses_ok',0,'text',null,1002,1002,'{"type":"text","text":"world"}');
SQL
    BEFORE="$(sha256sum "$DB3" | cut -d' ' -f1)"
    python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" --db "$DB3" --session ses_ok --max-text 0 --out "$BATS_TMPDIR/i1.jsonl"
    python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" --db "$DB3" --session ses_ok --max-text 0 --out "$BATS_TMPDIR/i2.jsonl"
    AFTER="$(sha256sum "$DB3" | cut -d' ' -f1)"
    [ "$BEFORE" = "$AFTER" ]
    cmp "$BATS_TMPDIR/i1.jsonl" "$BATS_TMPDIR/i2.jsonl"
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "坏输入不静默"`
Expected: FAIL —— 缺列/畸形 JSON 目前抛 traceback（不是统一告警），或对畸形 JSON 在 `json.loads` 处直接崩溃。

- [x] **Step 3: Write minimal implementation**

`main()` 的主体（从 `con = connect(args.db)` 到末尾）整体包进 `try/except`：

```python
    try:
        con = connect(args.db)
        ...原逻辑...
    except sqlite3.Error as exc:
        print(f"❌ 会话库读取失败：{exc}", file=sys.stderr)
        return 1
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"❌ 会话数据畸形（JSON 解析失败）：{exc}", file=sys.stderr)
        return 1
```

（`connect()` 的「找不到会话库」`sys.exit(str)` 保持非零退出；`--list` 分支也在这个 try 之内。）

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "坏输入不静默"`
Expected: PASS。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 6: `selftest.sh` 分离表形状夹具（保留既有内联夹具 + 7 检测器断言）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/selftest.sh`

- [x] **Step 1: Write the failing test**

在 `selftest.sh` 的「3) exporter：--max-text 0」段之后追加一段（写进脚本的断言段）：

```bash
# ── 4) exporter：分离表形状（session_part）夹具 ──────────────
python3 - "$HERE" "$TMP" <<'PY' || FAIL=$((FAIL + 1))
import json, os, sqlite3, subprocess, sys
here, tmp = sys.argv[1], sys.argv[2]
db = os.path.join(tmp, "fake_part.db")
con = sqlite3.connect(db)
con.execute("create table session_v2 (id text primary key, title text, directory text, time_created integer)")
con.execute("create table session_message (id text primary key, session_id text, type text, seq integer, time_created integer, time_updated integer, data text)")
con.execute("create table session_part (message_id text, session_id text, ordinal integer, type text, call_id text, time_created integer, time_updated integer, data text)")
con.execute("insert into session_v2 values ('ses_p','t','/tmp',1)")
con.execute("insert into session_message values ('u1','ses_p','user',1,1,1,?)", (json.dumps({"text": "分离表用户正文"}),))
con.execute("insert into session_message values ('m1','ses_p','assistant',2,2,2,?)", (json.dumps({"agent": "build", "content": []}),))
long_text = "M" * 4000 + "MIDTOKEN" + "N" * 4000
parts = [
    (0, "text", {"type": "text", "text": "分离表正文"}),
    (1, "tool", {"type": "tool", "name": "shell", "state": {"status": "completed", "input": {"command": "false"}, "content": [{"type": "text", "text": "part-boom"}], "metadata": {"exit": 1}}}),
    (2, "tool", {"type": "tool", "name": "write", "state": {"status": "error", "error": "EACCES-part", "metadata": {}}}),
    (3, "tool", {"type": "tool", "name": "shell", "state": {"status": "completed", "input": {"command": "x"}, "content": [{"type": "text", "text": long_text}], "metadata": {"exit": 0}}}),
]
for ordinal, ptype, pdata in parts:
    con.execute("insert into session_part values ('m1','ses_p',?,?,null,1,1,?)", (ordinal, ptype, json.dumps(pdata)))
con.commit(); con.close()
out = os.path.join(tmp, "part.jsonl")
r = subprocess.run([sys.executable, os.path.join(here, "session_export.py"), "--db", db,
                    "--session", "ses_p", "--max-text", "0", "--out", out], capture_output=True, text=True)
rows = [json.loads(l) for l in open(out)] if r.returncode == 0 else []
ok = (r.returncode == 0
      and any(x["role"] == "user" and "分离表用户正文" in x["text"] for x in rows)
      and any(x["kind"] == "text" and "分离表正文" in x["text"] for x in rows)
      and any(x["tool"] == "shell" and x["exit"] == 1 and "part-boom" in x["text"] for x in rows)
      and any(x["status"] == "error" and "EACCES-part" in x["text"] for x in rows)
      and any("MIDTOKEN" in x["text"] for x in rows))
if not ok:
    print("✗ 分离表夹具断言失败（user 正文 / text / tool status / error 文本 / exit 码 / --max-text 0 中段）", file=sys.stderr)
    raise SystemExit(1)
print("✓ exporter（分离表形状）：user 正文 / text / tool status / error 文本 / exit 码 / 中段内容全在")
PY
```

- [x] **Step 2: Run test to verify it fails**

Run: `bash skills/session-lesson-mining/scripts/selftest.sh`
Expected: FAIL —— 「分离表夹具断言失败」（当前导出器读不到 `session_part`，且 Task 1-2 尚未实现时相关断言红；实现后应转绿）。

- [x] **Step 3: Write minimal implementation**

无需新增生产代码 —— 本 task 只把 fixture/断言写进 `selftest.sh`（同时更新末尾 `自测通过` 文案，加「分离表形状」），并确保**既有**第 2/3 节（内联形状、7 检测器、不误报、`--max-text 0`）原样保留。若 `selftest.sh` 末行文案被 bats 断言，保持含「自测通过」子串（`test_session_lesson_mining.bats` 第一条 test 会检查）。

- [x] **Step 4: Run test to verify it passes**

Run: `bash skills/session-lesson-mining/scripts/selftest.sh` 且 `bats tests/integration/test_session_lesson_mining.bats -f "挖掘器/导出器自测通过"`
Expected: PASS（7 检测器 ✓ + 内联夹具 ✓ + 分离表夹具 ✓）。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 7: 真库冒烟 bats（`--db` / `OPENCODE_DB`，无真库 skip+原因）+ `tool_error` 端到端

**Files:**
- Modify: `tests/integration/test_session_lesson_mining.bats`

- [x] **Step 1: Write the failing test**

追加（真库定位**不硬编码路径**；无真库 `skip` + 原因；`skip` 不记为 pass）：

```bash
@test "session-lesson-mining: 真库冒烟（分离表形状最近会话导出行数 > user 消息数；无真库 skip）" {
    DB="${OPENCODE_DB:-${XDG_DATA_HOME:-$HOME/.local/share}/opencode/opencode.db}"
    [ -f "$DB" ] || skip "真库不存在：$DB（skip ≠ pass）"
    SID=$(python3 - "$DB" <<'PY'
import sqlite3, sys
con = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
for (sid,) in con.execute("select session_id from session_message order by time_created desc limit 200"):
    if con.execute("select 1 from session_part where session_id=? limit 1", (sid,)).fetchone():
        print(sid); break
PY
)
    [ -n "$SID" ] || skip "真库中无含 session_part 行的会话"
    out="$BATS_TMPDIR/real_smoke.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB" --session "$SID" --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    USERS=$(python3 - "$DB" "$SID" <<'PY'
import sqlite3, sys
con = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
print(con.execute("select count(*) from session_message where session_id=? and type='user'", (sys.argv[2],)).fetchone()[0])
PY
)
    LINES=$(wc -l < "$out")
    [ "$LINES" -gt "$USERS" ]
}

@test "session-lesson-mining: 真库端到端：近期工具错误会话导出后 mine_lessons 出 ≥1 tool_error（无真库 skip）" {
    DB="${OPENCODE_DB:-${XDG_DATA_HOME:-$HOME/.local/share}/opencode/opencode.db}"
    [ -f "$DB" ] || skip "真库不存在：$DB（skip ≠ pass）"
    SID=$(python3 - "$DB" <<'PY'
import json, sqlite3, sys
con = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
for (sid,) in con.execute("select session_id from session_message order by time_created desc limit 200"):
    rows = con.execute("select data from session_part where session_id=? and type='tool' limit 200", (sid,))
    for (data,) in rows:
        try:
            j = json.loads(data); st = j.get("state") or {}
        except Exception:
            continue
        ex = (st.get("metadata") or {}).get("exit")
        if st.get("status") == "error" or (isinstance(ex, int) and ex != 0):
            print(sid); raise SystemExit
PY
)
    [ -n "$SID" ] || skip "真库近 200 个会话投影中无工具错误的会话"
    out="$BATS_TMPDIR/real_err.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB" --session "$SID" --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" \
        --in "$out" --detector tool_error --format json
    [ "$status" -eq 0 ]
    python3 - <<PY
import json
hits = json.loads('''$output''')
assert len(hits.get("tool_error") or []) >= 1, hits
PY
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "真库"`
Expected: FAIL（若本机有真库：导出行数 = user 数 ⇒ `[ LINES -gt USERS ]` 红；无真库时 skip 分支应输出 reason —— 实现后转绿）。

- [x] **Step 3: Write minimal implementation**

无需新增生产代码；测试基于 Task 1-2 的 `session_shape` 分派 + `_message_parts` 并集。若 `mine_lessons` 的 `--detector` 参数名不符（确认 `argparse` 里为 `--detector`），以脚本实际 flag 为准调整调用（读 `mine_lessons.py` 的 `ap.add_argument`）。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "真库"`
Expected: PASS（有真库：两条都绿；无真库：两条输出 skip 原因、不计 pass）。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 8: 文档同步（`SKILL.md` 已知边界 #4 + `README.md` 数据来源）

**Files:**
- Modify: `skills/session-lesson-mining/SKILL.md`（已知边界第 4 条）
- Modify: `skills/session-lesson-mining/README.md`（数据来源（实测））
- Test: `tests/integration/test_session_lesson_mining.bats`（可选文档断言或既有 bats）

- [x] **Step 1: Write the failing test**

在 `tests/integration/test_session_lesson_mining.bats` 追加：

```bash
@test "session-lesson-mining: 文档已同步 session_part 分离表（SKILL.md 边界 #4 + README 数据来源）" {
    grep -q 'session_part' "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q 'session_part' "$REPO_ROOT/skills/session-lesson-mining/README.md"
    grep -q '按会话' "$REPO_ROOT/skills/session-lesson-mining/README.md"
}
```

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "文档已同步 session_part"`
Expected: FAIL（当前两份文档只写 `session_message` / `message`+`part`）。

- [x] **Step 3: Write minimal implementation**

- `SKILL.md` 已知边界 #4 改为：`**会话库 schema 会变**：脚本按**会话**探测 — 有 `session_message` 行 ⇒ V2（正文 = 内联 content[] ∪ \`session_part\` 分离表行），否则回落 V1（`message`+`part`）；2026-11-24 起正文挪进 \`session_part\` ⇒ 新增表结构需同步。`
- `README.md`「数据来源（实测）」的 V2 表段补：`session_part(message_id, session_id, ordinal, type, call_id, time_created, time_updated, data)`；**按会话探测形状**（有 session_message 行 ⇒ V2，否则 V1）；正文 = 内联 `data.content[]` ∪ `session_part`（按 `(message_id, ordinal)` 去重）；2026-11-24 起内联 `content[]` 为空。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "文档已同步 session_part"`
Expected: PASS。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

## Acceptance 覆盖对照

| AC | Task |
|---|---|
| AC-1（最新含 session_part 会话 tool 行数 == session_part type=tool 数） | Task 2 + Task 7（真库） |
| AC-2（内联形状 ses_df1a2ace… = 95 行不回归） | Task 2（内联回归经既有 selftest + Task 6 保留） |
| AC-3（V1-only 会话导出行数 > 0） | Task 1 |
| AC-4（--list/--last/--since 列出 V1-only） | Task 3 |
| AC-5（混批次三形状各自导出、行数和相等） | Task 1 |
| AC-6（有行却只剩 user 行 ⇒ 非零/告警） | Task 4 |
| AC-7（真库冒烟 bats：--db/OPENCODE_DB、skip+原因） | Task 7 |
| AC-8（selftest 分离表夹具 + 保留既有 7 检测器） | Task 6 |
| AC-9（只读 + 幂等） | Task 5 |
| AC-10（同 message 双形状去重 `(message_id, ordinal)`） | Task 2 |
| AC-11（坏输入非零/告警） | Task 5 |
| AC-12（tool_error ≥1 端到端） | Task 7 |
