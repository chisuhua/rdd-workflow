#!/usr/bin/env bats

load ../test_helper

# 新技能 session-lesson-mining：把它的自测接进 CI。
#
# 为什么必须接线：`scripts/selftest.sh` 若只存在于磁盘上，就是「入库但无人执行」的第四态
# —— 这正是本仓 2026-11 反复吃过的亏（tests/README.md 的 arch-docs 用例有同类注释）。

@test "session-lesson-mining: 挖掘器/导出器自测通过（7 检测器 + 不误报 + 导出完整性）" {
    run bash "$REPO_ROOT/skills/session-lesson-mining/scripts/selftest.sh"
    [ "$status" -eq 0 ]
    [[ "$output" == *"自测通过"* ]]
    # 自测里必须真的点到 7 个检测器（防止有人把某个检测器"注释掉"后自测仍绿）
    for d in tool_error failure_signature test_failure retry_loop \
             user_correction self_correction guard_selfhit; do
        [[ "$output" == *"✓ $d:"* ]] || { echo "自测未覆盖检测器：$d" >&2; return 1; }
    done
}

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
    # 注：AC-1 的「tool 行数 == session_part type=tool 行数」不在真库冒烟里断言 ——
    # 真库可能正被其它活跃会话写入，导出与计数之间会漂移（flaky）；该恒等式由
    # 上面的「分离表」夹具用例确定性覆盖，真库值在验收报告取证。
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
    hits="$BATS_TMPDIR/real_hits.json"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" \
        --in "$out" --detector tool_error --format json --out "$hits"
    [ "$status" -eq 0 ]
    python3 - "$hits" <<'PY'
import json, sys
hits = json.load(open(sys.argv[1]))
assert len(hits.get("tool_error") or []) >= 1, hits
PY
}

@test "session-lesson-mining: 文档已同步 session_part 分离表（SKILL.md 边界 #4 + README 数据来源）" {
    grep -q 'session_part' "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q 'session_part' "$REPO_ROOT/skills/session-lesson-mining/README.md"
    grep -q '按会话' "$REPO_ROOT/skills/session-lesson-mining/README.md"
}

@test "session-lesson-mining: package.json 发布该技能且 SKILL.md 有 canonical 前置条件" {
    run python3 -c "
import json, pathlib
pkg = json.load(open('$REPO_ROOT/package.json'))
assert 'session-lesson-mining' in pkg['skills'], 'package.json::skills[] 未发布该技能'
skill = pathlib.Path('$REPO_ROOT/skills/session-lesson-mining/SKILL.md').read_text(encoding='utf-8')
assert 'Invoke when BOTH' in skill, 'SKILL.md 缺 canonical 前置条件段'
assert 'skip' in skill, 'SKILL.md 缺 skip≠pass 约束'
print('OK')
"
    [ "$status" -eq 0 ]
    [[ "$output" == *"OK"* ]]
}

@test "session-lesson-mining: V2 导出 session_part 分离表（tool status/exit/error）且同 ordinal 不重复" {
    DB="$BATS_TMPDIR/part.db"
    rm -f "$DB"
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
assert len(tools) == 2, f"tool 行数应与 session_part type=tool 行数一致：{tools}"
assert any(r["tool"] == "shell" and r["exit"] == 1 and "boom" in r["text"] for r in tools), rows
assert any(r["tool"] == "write" and r["status"] == "error" and "EACCES" in r["text"] for r in tools), rows
PY
}

@test "session-lesson-mining: 坏输入不静默（缺列 / 畸形 JSON）+ 只读 + 幂等" {
    # ⓪ 会话库不存在（打不开）⇒ 非零退出 + 说明
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$BATS_TMPDIR/no_such.db" --session ses_x --out "$BATS_TMPDIR/bad0.jsonl"
    [ "$status" -ne 0 ]
    [[ "$output" == *"找不到会话库"* ]]

    # ① session_message 缺 type 列 ⇒ 非零退出 + stderr 说明
    DB="$BATS_TMPDIR/bad.db"
    rm -f "$DB"
    sqlite3 "$DB" 'create table session_v2 (id text primary key, title text, directory text, time_created integer); create table session_message (id text primary key, session_id text, seq integer, time_created integer, time_updated integer, data text); insert into session_message values ("m1","ses_x",1,1,1,"{}");'
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB" --session ses_x --out "$BATS_TMPDIR/bad.jsonl"
    [ "$status" -ne 0 ]
    [[ "$output" == *"会话库读取失败"* ]]

    # ② session_part.data JSON 畸形 ⇒ 非零退出 + stderr 说明
    DB2="$BATS_TMPDIR/bad2.db"
    rm -f "$DB2"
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
    [[ "$output" == *"会话数据畸形"* ]]

    # ③ 只读（DB 字节不变）+ 幂等（两次输出逐字节一致）
    DB3="$BATS_TMPDIR/ok.db"
    rm -f "$DB3"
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

@test "session-lesson-mining: session_message 有行但导出只剩 user 行 ⇒ 非零退出 + stderr 告警" {
    DB="$BATS_TMPDIR/silent.db"
    rm -f "$DB"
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

@test "session-lesson-mining: list_sessions 列出 V1-only 会话（--list / --last / --since）" {
    DB="$BATS_TMPDIR/list.db"
    rm -f "$DB"
    sqlite3 "$DB" <<'SQL'
create table session_v2 (id text primary key, title text, directory text, time_created integer);
create table session_message (id text primary key, session_id text, type text, seq integer,
                              time_created integer, time_updated integer, data text);
create table session (id text primary key, title text, directory text, time_created integer);
create table message (id text primary key, session_id text, time_created integer, data text);
create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
insert into session_v2 values ('ses_v2x','v2','/tmp',1000);
insert into session_message values ('mu','ses_v2x','user',1,1001,1001,'{"text":"hi"}');
insert into session_message values ('ma','ses_v2x','assistant',2,1002,1002,
  '{"agent":"build","content":[{"type":"text","text":"v2 hi"}]}');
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

@test "session-lesson-mining: 按会话探测形状（V1-only 会话可导出；混批次三形状各自导出）" {
    DB="$BATS_TMPDIR/shape.db"
    rm -f "$DB"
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
insert into session_message values ('m_s1','ses_sep','assistant',1,2001,2001,
  '{"agent":"build","content":[]}');
insert into session_part values ('m_s1','ses_sep',0,'text',null,2001,2001,
  '{"type":"text","text":"SEP-BODY"}');
insert into session values ('ses_v1','v1','/tmp',3000);
insert into message values ('mm1','ses_v1',3001,'{"role":"assistant","agent":"build"}');
insert into part values ('p1','mm1','ses_v1',3001,'{"type":"text","text":"V1-BODY"}');
SQL
    # 三形状混批次：内联 + 分离表 + V1，一次命令各按自身形状导出
    out="$BATS_TMPDIR/shape.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB" --session ses_inline --session ses_sep --session ses_v1 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    grep -q 'INLINE-BODY' "$out"
    grep -q 'SEP-BODY' "$out"
    grep -q 'V1-BODY' "$out"
    [ "$(wc -l < "$out")" -eq 3 ]
    # 每形状各 1 行 ⇒ 合计 == 各自预期之和（AC-5）
    for sid in ses_inline ses_sep ses_v1; do
        one="$BATS_TMPDIR/shape_$sid.jsonl"
        run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
            --db "$DB" --session "$sid" --max-text 0 --out "$one"
        [ "$status" -eq 0 ]
        [ "$(wc -l < "$one")" -eq 1 ]
    done
    SUM=$(cat "$BATS_TMPDIR"/shape_ses_*.jsonl | wc -l)
    [ "$(wc -l < "$out")" -eq "$SUM" ]
}

# ---- 流程信号族（add-workflow-process-lesson-mining）----

@test "mine_workflow_signals: 真实事故片段反例必报 + 干净事件流不误报" {
    NODB="$BATS_TMPDIR/no_such_wf.db"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" \
        --state-dir "$REPO_ROOT/tests/fixtures/rddf_session_events_fragment" \
        --db "$NODB" --format json --out "$BATS_TMPDIR/wf_frag.json"
    [ "$status" -eq 0 ]
    python3 - "$BATS_TMPDIR/wf_frag.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
assert len(d["hits"]["stage_dangling"]) == 3, d["hits"]["stage_dangling"]
assert len(d["hits"]["verifier_without_builder"]) == 1, d["hits"]["verifier_without_builder"]
PY
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" \
        --state-dir "$REPO_ROOT/tests/fixtures/workflow_signals" \
        --db "$NODB" --format json --out "$BATS_TMPDIR/wf_retry.json"
    [ "$status" -eq 0 ]
    python3 - "$BATS_TMPDIR/wf_retry.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
assert len(d["hits"]["phase_retry"]) == 1, d["hits"]["phase_retry"]
assert d["hits"]["stage_dangling"] == []
assert d["hits"]["verifier_without_builder"] == []
PY
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" \
        --state-dir "$REPO_ROOT/tests/fixtures/workflow_signals/clean" \
        --db "$NODB" --format json --out "$BATS_TMPDIR/wf_clean.json"
    [ "$status" -eq 0 ]
    python3 - "$BATS_TMPDIR/wf_clean.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
for det in ("stage_dangling", "verifier_without_builder", "phase_retry", "handoff_churn"):
    assert d["hits"][det] == [], (det, d["hits"][det])
PY
}

@test "mine_workflow_signals: 缺/空/畸形输入不崩溃 + skip 原因（不声称无问题）" {
    T="$(mktemp -d)"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" \
        --state-dir "$T" --db "$T/none.db"
    [ "$status" -eq 0 ]
    [[ "$output" == *"skip"* ]]
    printf '{"event_type":"phase_started","ts":"2026-12-27T00:00:00+00:00","context":{"session_id":"s","kind":"stage_builder"}}\n{"broken\n' > "$T/events.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" \
        --state-dir "$T" --db "$T/none.db"
    [ "$status" -eq 0 ]
    [[ "$output" == *"skip"* ]]
    : > "$T/events.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" \
        --state-dir "$T" --db "$T/none.db" --format json --out "$T/o.json"
    [ "$status" -eq 0 ]
    python3 - "$T/o.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
assert d["skipped"], d
PY
    rm -rf "$T"
}

@test "mine_workflow_signals: 只读 + 幂等（两次输出逐字节一致）" {
    T="$(mktemp -d)"
    cp -r "$REPO_ROOT/tests/fixtures/rddf_session_events_fragment" "$T/s"
    before="$(find "$T/s" -type f -exec sha256sum {} \; | sort)"
    python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" \
        --state-dir "$T/s" --db "$T/none.db" --format json > "$T/a.json" 2>/dev/null
    python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" \
        --state-dir "$T/s" --db "$T/none.db" --format json > "$T/b.json" 2>/dev/null
    cmp "$T/a.json" "$T/b.json"
    after="$(find "$T/s" -type f -exec sha256sum {} \; | sort)"
    [ "$before" = "$after" ]
    rm -rf "$T"
}

@test "mine_workflow_signals: 不直写 improvements（源码无路径字面量 + 运行前后清单不变）" {
    ! grep -rn "\.rddf/improvements" "$REPO_ROOT/skills/session-lesson-mining/scripts/"*.py
    before="$(ls -1 "$REPO_ROOT/.rddf/improvements" | sort)"
    T="$(mktemp -d)"
    python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" \
        --state-dir "$REPO_ROOT/tests/fixtures/rddf_session_events_fragment" \
        --db "$T/none.db" --format md > "$T/o.md" 2>/dev/null
    after="$(ls -1 "$REPO_ROOT/.rddf/improvements" | sort)"
    [ "$before" = "$after" ]
    rm -rf "$T"
}

@test "mine_workflow_signals: 规模级扫描在 wall clock 上界内跑完（200k tool 行）" {
    T="$(mktemp -d)"
    DB="$T/scale.db"
    python3 "$REPO_ROOT/tests/fixtures/make_workflow_signals_scale_db.py" \
        --out "$DB" --tool-rows 200000 --hits 6
    [ -f "$DB" ]
    START=$(date +%s)
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_workflow_signals.py" \
        --state-dir "$T" --db "$DB" --detector handoff_churn --window-hours 720 \
        --format json --out "$T/o.json"
    [ "$status" -eq 0 ]
    ELAPSED=$(( $(date +%s) - START ))
    # 上界 60s（实测定档：2027-01-02 本机扫描 ≈ 1.7s / 200k tool 行 / 37 MB 库 ⇒ ~35× 余量）
    [ "$ELAPSED" -le 60 ]
    python3 - "$T/o.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
assert set(d["hits"]) == {"stage_dangling", "verifier_without_builder", "phase_retry", "handoff_churn"}, d["hits"].keys()
assert len(d["hits"]["handoff_churn"]) == 1, d["hits"]["handoff_churn"]
assert d["hits"]["stage_dangling"] == []
PY
    rm -rf "$T"
}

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

@test "mine_workflow_signals: SKILL.md P6 记载规模维度/超时显式失败/剪枝语义" {
    SK="$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q "scan-timeout-seconds" "$SK"
    grep -qE "超时" "$SK"
    grep -qE "剪枝|不打开" "$SK"
    grep -qE "不完整" "$SK"
}

@test "render_daily_candidates: 仓内清单落点 + 两分区 + 「候选 ≠ 结论」声明" {
    T="$(mktemp -d)"
    mkdir -p "$T/out"
    cat > "$T/lessons.json" <<'JSON'
{"tool_error": [{"detector": "tool_error", "count": 2, "first": "ses_x#seq1",
                 "last": "ses_x#seq2", "why": "status=completed exit=1",
                 "evidence": "Traceback (most recent call last): TypeError: boom"}]}
JSON
    cat > "$T/signals.json" <<'JSON'
{"state_dir": ".rddf/state",
 "hits": {"stage_dangling": [], "verifier_without_builder": [], "phase_retry": [],
          "handoff_churn": [{"detector": "handoff_churn", "session_id": "ses_root",
                             "kind": null, "ts": "2027-01-01T00:00:00+00:00", "owner": null,
                             "detail": "handoff_resume@2027-01-01", "count": 3}]},
 "counts": {"stage_dangling": 0, "verifier_without_builder": 0, "phase_retry": 0, "handoff_churn": 1},
 "skipped": []}
JSON
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/render_daily_candidates.py" \
        --lessons-json "$T/lessons.json" --signals-json "$T/signals.json" \
        --date 2027-01-02 --out-dir "$T/out" --format list
    [ "$status" -eq 0 ]
    MD="$T/out/2027-01-02-lesson-mining-improvement-candidates.md"
    [ -f "$MD" ]
    grep -q "候选 ≠ 结论" "$MD"
    grep -q "## 文本候选" "$MD"
    grep -q "## 流程信号候选" "$MD"
    grep -q "ses_root" "$MD"
    ! grep -q "/tmp/" "$MD"
    rm -rf "$T"
}

@test "render_daily_candidates: from_issue 占位符纪律保留（候选只进「上游 Issue 原文」段）" {
    T="$(mktemp -d)"
    mkdir -p "$T/.rddf/improvements"
    cat > "$T/lessons.json" <<'JSON'
{"tool_error": [{"detector": "tool_error", "count": 2, "first": "ses_x#seq1",
                 "last": "ses_x#seq2", "why": "status=completed exit=1",
                 "evidence": "Traceback (most recent call last): TypeError: boom"}]}
JSON
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/render_daily_candidates.py" \
        --lessons-json "$T/lessons.json" --date 2027-01-02 --format body
    [ "$status" -eq 0 ]
    printf '%s' "$output" > "$T/body.txt"
    python3 - "$REPO_ROOT" "$T" <<'PY'
import importlib.util, os, pathlib, sys
repo, tmp = sys.argv[1], sys.argv[2]
spec = importlib.util.spec_from_file_location(
    "from_issue", os.path.join(repo, "skills/add-improve/scripts/from_issue.py"))
m = importlib.util.module_from_spec(spec)
sys.modules["from_issue"] = m          # dataclass 装饰器需要在 sys.modules 里找本模块
spec.loader.exec_module(m)
body = open(os.path.join(tmp, "body.txt"), encoding="utf-8").read()
out = m.write_scaffold(project_root=pathlib.Path(tmp), issue_num=99,
                        gh_repo="o/r", title="daily candidates", body=body)
text = out.read_text(encoding="utf-8")
head, _, tail = text.partition("## 上游 Issue 原文")
assert "TypeError: boom" not in head, head
assert "_待 brainstorm 填写_" in head and "_待 brainstorm 确认_" in head, head
assert "TypeError: boom" in tail
PY
    rm -rf "$T"
}

@test "render_daily_candidates: SKILL.md P6 写明落点契约与生产者入口" {
    SK="$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q "render_daily_candidates.py" "$SK"
    grep -q "<date>-lesson-mining-improvement-candidates.md" "$SK"
    grep -q "候选 ≠ 结论" "$SK"
}

@test "SKILL.md description Invoke when 接受两类产物 + P6 段落存在" {
    grep -q "改进提案候选清单" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -qE "^###? P6" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q "可机判的测试" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
}

# ---- 活动时间窗导出（lesson-mining i15 · session_export --since-activity）----

_slm_activity_fixture() {
    local db="$1"
    rm -f "$db"
    python3 - "$db" <<'PY'
import sqlite3, sys, datetime

def ms(y, m, d, h=0):
    return int(datetime.datetime(y, m, d, h).timestamp() * 1000)

W = ms(2026, 12, 26)
con = sqlite3.connect(sys.argv[1])
con.executescript("""
create table session_v2 (id text primary key, title text, directory text, time_created integer, time_updated integer);
create table session_message (id text primary key, session_id text, type text, seq integer, time_created integer, time_updated integer, data text);
create table session (id text primary key, title text, directory text, time_created integer);
create table message (id text primary key, session_id text, time_created integer, data text);
create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
""")

def v2(sid, created, updated, body, t):
    con.execute("insert into session_v2 values (?,?,?,?,?)", (sid, sid, "/tmp", created, updated))
    con.execute("insert into session_message values (?,?,'user',1,?,?,'{\"text\":\"hi\"}')", (sid + "-u", sid, t, t))
    con.execute("insert into session_message values (?,?,'assistant',2,?,?,?)",
                (sid + "-a", sid, t + 1, t + 1,
                 '{"agent":"build","content":[{"type":"text","text":"' + body + '"}]}'))

# A: 创建于窗口前，窗口内有消息；time_updated 为人为值（≠消息时间）
v2("ses_A", ms(2026, 12, 15), W + 3600000, "A-BODY", W + 1000)
# B: 窗口内创建 + 窗口内消息
v2("ses_B", ms(2026, 12, 26, 1), W + 7200000, "B-BODY", W + 5000)
# E: 窗口前创建、窗口内有消息；activity_ts 最高（排序键应是 activity_ts 而非创建时间）
v2("ses_E", ms(2026, 12, 20), W + 9000000, "E-BODY", W + 8000)
# C: time_updated 落在窗口内，但窗口内没有任何消息（改名/归档类 bump）⇒ 不得入选
v2("ses_C", ms(2026, 12, 20), W + 1000, "C-BODY", ms(2026, 12, 20) + 10)
# V: V1-only（只有 session/message/part），创建于窗口前，窗口内有消息
con.execute("insert into session values ('ses_V','V','/tmp',?)", (ms(2026, 12, 15),))
con.execute("insert into message values ('vm1','ses_V',?,'{\"role\":\"user\"}')", (W + 3000,))
con.execute("insert into part values ('vp1','vm1','ses_V',?,'{\"type\":\"text\",\"text\":\"V-BODY\"}')", (W + 4000,))
con.commit()
con.close()
PY
}

@test "session-lesson-mining: --since-activity 按活动窗口选会话（跨天/V1-only/非消息活动/排序键）" {
    DB="$BATS_TMPDIR/act.db"
    _slm_activity_fixture "$DB"
    out="$BATS_TMPDIR/act.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB" --since-activity 2026-12-26 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    grep -q 'A-BODY' "$out"
    grep -q 'B-BODY' "$out"
    grep -q 'E-BODY' "$out"
    grep -q 'V-BODY' "$out"
    ! grep -q 'C-BODY' "$out"

    # --since 仍按创建时间 ⇒ 只含 B（跨天会话 A/E/V 被筛掉）
    out_s="$BATS_TMPDIR/since.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB" --since 2026-12-26 --max-text 0 --out "$out_s"
    [ "$status" -eq 0 ]
    grep -q 'B-BODY' "$out_s"
    ! grep -q 'A-BODY' "$out_s"
    ! grep -q 'E-BODY' "$out_s"
    ! grep -q 'V-BODY' "$out_s"

    # 排序键 = activity_ts（不是创建时间）：E 的 activity_ts 最高 ⇒ --last 1 选 E
    out_l="$BATS_TMPDIR/act_last.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB" --last 1 --since-activity 2026-12-26 --max-text 0 --out "$out_l"
    [ "$status" -eq 0 ]
    grep -q 'E-BODY' "$out_l"
    ! grep -q 'B-BODY' "$out_l"
}

@test "session-lesson-mining: --since-activity 缺 time_updated 列不崩并回落 + stderr 提示" {
    DB="$BATS_TMPDIR/act_notu.db"
    rm -f "$DB"
    python3 - "$DB" <<'PY'
import sqlite3, sys, datetime

def ms(y, m, d):
    return int(datetime.datetime(y, m, d).timestamp() * 1000)

W = ms(2026, 12, 26)
con = sqlite3.connect(sys.argv[1])
con.executescript("""
create table session_v2 (id text primary key, title text, directory text, time_created integer);
create table session_message (id text primary key, session_id text, type text, seq integer, time_created integer, time_updated integer, data text);
""")
con.execute("insert into session_v2 values ('ses_A','A','/tmp',?)", (ms(2026, 12, 15),))
con.execute("insert into session_message values ('a1','ses_A','user',1,?,?,'{\"text\":\"hi\"}')", (W + 1000, W + 1000))
con.execute("insert into session_message values ('a2','ses_A','assistant',2,?,?,'{\"agent\":\"build\",\"content\":[{\"type\":\"text\",\"text\":\"A-BODY\"}]}')", (W + 2000, W + 2000))
con.commit()
con.close()
PY
    out="$BATS_TMPDIR/act_notu.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" \
        --db "$DB" --since-activity 2026-12-26 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    grep -q 'A-BODY' "$out"
    [[ "$output" == *"回落"* ]]
}

@test "session-lesson-mining: --since-activity 组合语义 + 截断告警 + 坏输入 + 漏数据提示" {
    DB="$BATS_TMPDIR/act_combo.db"
    _slm_activity_fixture "$DB"
    SCRIPT="$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py"

    # ① --session 显式指定不过窗
    out="$BATS_TMPDIR/combo_explicit.jsonl"
    run python3 "$SCRIPT" --db "$DB" --session ses_C --since-activity 2026-12-26 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    grep -q 'C-BODY' "$out"

    # ② --since W1 + --since-activity W2 取交集 ⇒ 只剩 B
    out="$BATS_TMPDIR/combo_and.jsonl"
    run python3 "$SCRIPT" --db "$DB" --since 2026-12-26 --since-activity 2026-12-26 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    grep -q 'B-BODY' "$out"
    ! grep -q 'A-BODY' "$out"
    ! grep -q 'E-BODY' "$out"

    # ③ --last N + --max-sessions M 同给 ⇒ 上限 = min(N, M)
    out="$BATS_TMPDIR/combo_min.jsonl"
    run python3 "$SCRIPT" --db "$DB" --last 3 --max-sessions 1 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    [[ "$output" == *"按上限 1 截断"* ]]
    [ "$(wc -l < "$out")" -le 4 ]

    # ④ --last N --since-activity W ⇒ 先按活动口径筛、再取 activity_ts 最大的 N 个
    out="$BATS_TMPDIR/combo_last.jsonl"
    run python3 "$SCRIPT" --db "$DB" --last 2 --since-activity 2026-12-26 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    grep -q 'E-BODY' "$out"
    grep -q 'B-BODY' "$out"
    ! grep -q 'A-BODY' "$out"
    [[ "$output" == *"候选 4 个，按上限 2 截断，丢弃 2 个"* ]]

    # ⑤ --max-sessions 0 ≡ 不截断（4 个活动会话全导出）
    out="$BATS_TMPDIR/combo_unlimited.jsonl"
    run python3 "$SCRIPT" --db "$DB" --since-activity 2026-12-26 --max-sessions 0 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    ! grep -q '截断' <<<"$output"
    for b in A-BODY B-BODY E-BODY V-BODY; do grep -q "$b" "$out"; done

    # ⑥ --since-activity 1970-01-01 ≡ 不限窗口（C 也被选中）
    out="$BATS_TMPDIR/combo_1970.jsonl"
    run python3 "$SCRIPT" --db "$DB" --since-activity 1970-01-01 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    grep -q 'C-BODY' "$out"

    # ⑦ 截断告警可机判（候选 > 上限）；候选 ≤ 上限时不含该句式
    out="$BATS_TMPDIR/combo_trunc.jsonl"
    run python3 "$SCRIPT" --db "$DB" --since-activity 2026-12-26 --max-sessions 2 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    [[ "$output" == *"候选 4 个，按上限 2 截断，丢弃 2 个"* ]]
    out="$BATS_TMPDIR/combo_notrunc.jsonl"
    run python3 "$SCRIPT" --db "$DB" --since-activity 2026-12-26 --max-sessions 10 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    ! grep -q '截断' <<<"$output"

    # ⑧ 非法日期 + 空窗口 ⇒ 非零退出（空窗口文案含 --since-activity）
    for bad in 2026-13-99 2026/12/26 ""; do
        run python3 "$SCRIPT" --db "$DB" --since-activity "$bad" --out "$BATS_TMPDIR/bad.jsonl"
        [ "$status" -ne 0 ]
    done
    run python3 "$SCRIPT" --db "$DB" --since-activity 2030-01-01 --out "$BATS_TMPDIR/empty.jsonl"
    [ "$status" -ne 0 ]
    [[ "$output" == *"--since-activity"* ]]

    # ⑨ --since 路径漏数据提示（不改输出 / 退出码）：A/E/V 3 个会话，窗口内 5 条消息
    out="$BATS_TMPDIR/leak.jsonl"
    run python3 "$SCRIPT" --db "$DB" --since 2026-12-26 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    [[ "$output" == *"漏掉 3 个"* ]]
    [[ "$output" == *"5 条消息"* ]]
    grep -q 'B-BODY' "$out"
    ! grep -q 'A-BODY' "$out"
}

@test "session-lesson-mining: --since/--list/--last 与基线脚本一致（--list 逐字节；其余 pop parent_session_id 后逐行 dict）+ 只读 + 幂等" {
    DB="$BATS_TMPDIR/act_base.db"
    _slm_activity_fixture "$DB"
    # 固定基线 sha（i14 立项前，session_export.py 未被本 change 改动）——
    # 不得用 `merge-base HEAD master`：合入 master 后它退化成 HEAD（自己比自己）⇒ 判据自我满足。
    BASE_SHA="6ae8f3cb"
    git -C "$REPO_ROOT" show "$BASE_SHA:skills/session-lesson-mining/scripts/session_export.py" > "$BATS_TMPDIR/base_export.py"
    NEW="$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py"
    python3 "$BATS_TMPDIR/base_export.py" --db "$DB" --list > "$BATS_TMPDIR/base.list" 2>"$BATS_TMPDIR/base.err"
    rc1=$?
    python3 "$NEW" --db "$DB" --list > "$BATS_TMPDIR/new.list" 2>"$BATS_TMPDIR/new.err"
    rc2=$?
    [ "$rc1" -eq "$rc2" ]
    cmp "$BATS_TMPDIR/base.list" "$BATS_TMPDIR/new.list"
    for args in "--last 10 --max-text 0" "--since 2026-12-26 --max-text 0" "--last 1 --max-text 0"; do
        python3 "$BATS_TMPDIR/base_export.py" --db "$DB" $args > "$BATS_TMPDIR/base.out" 2>"$BATS_TMPDIR/base.err"
        rc1=$?
        python3 "$NEW" --db "$DB" $args > "$BATS_TMPDIR/new.out" 2>"$BATS_TMPDIR/new.err"
        rc2=$?
        [ "$rc1" -eq "$rc2" ]
        python3 - "$BATS_TMPDIR/base.out" "$BATS_TMPDIR/new.out" <<'PY'
import json, sys
a = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
b = [json.loads(l) for l in open(sys.argv[2]) if l.strip()]
for d in b:
    d.pop("parent_session_id", None)
assert a == b, "与基线输出不一致（pop parent_session_id 后）"
PY
    done
    before=$(sha256sum "$DB" | cut -d' ' -f1)
    python3 "$NEW" --db "$DB" --since-activity 2026-12-26 --max-text 0 > "$BATS_TMPDIR/idem1.jsonl" 2>/dev/null
    python3 "$NEW" --db "$DB" --since-activity 2026-12-26 --max-text 0 > "$BATS_TMPDIR/idem2.jsonl" 2>/dev/null
    cmp "$BATS_TMPDIR/idem1.jsonl" "$BATS_TMPDIR/idem2.jsonl"
    after=$(sha256sum "$DB" | cut -d' ' -f1)
    [ "$before" = "$after" ]
}

@test "session-lesson-mining: --since-activity 真库复现（关系式；无真库 skip）" {
    DB="${OPENCODE_DB:-${XDG_DATA_HOME:-$HOME/.local/share}/opencode/opencode.db}"
    [ -f "$DB" ] || skip "真库不存在：$DB（skip ≠ pass）"
    run python3 - "$DB" "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" "$BATS_TMPDIR/real_activity.jsonl" <<'PY'
import datetime, json, sqlite3, subprocess, sys

db, script, out = sys.argv[1], sys.argv[2], sys.argv[3]

def active_set(con, w):
    # 两步：先走 time_created 索引取窗口内会话 id，再逐会话判 turns>0
    # （`select distinct` 会退化成扫整个覆盖索引 60s/次；相关子查询 40s/次 ⇒ 都超 BATS_TIMEOUT）。
    ids = {
        r[0]
        for r in con.execute(
            "select session_id from session_message where time_created >= ?", (w,)
        )
        if r[0]
    }
    out = set()
    for sid in ids:
        n = con.execute(
            "select count(*) from session_message where session_id = ? and type = 'user'",
            (sid,),
        ).fetchone()[0]
        if n > 0:
            out.add(sid)
    return out

con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
row = con.execute("select max(time_created) from session_message").fetchone()
if not row or not row[0]:
    con.close()
    sys.exit(77)
day = datetime.datetime.fromtimestamp(row[0] / 1000).strftime("%Y-%m-%d")
w = int(datetime.datetime.strptime(day, "%Y-%m-%d").timestamp() * 1000)
before = active_set(con, w)
con.close()
if not before:
    sys.exit(77)
if len(before) > 15:
    # 大库上整窗导出很重（每条消息一次 session_part 查询）⇒ 不把 CI/全量测试拖成分钟级。
    print(f"真库窗口内活动会话 {len(before)} 个（>15），跳过重型导出")
    sys.exit(77)

r = subprocess.run([sys.executable, script, "--db", db, "--since-activity", day,
                    "--max-sessions", "0", "--max-text", "200", "--out", out],
                   capture_output=True, text=True)
if r.returncode != 0:
    print(r.stderr)
    sys.exit(1)
selected = {json.loads(l)["session"] for l in open(out) if l.strip()}

con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
after = active_set(con, w)
con.close()
inter = before & after
assert selected >= inter, f"导出漏了窗口内活动会话：{sorted(inter - selected)}"
print(f"OK day={day} S={len(inter)} selected={len(selected)}")
PY
    if [ "$status" -eq 77 ]; then
        skip "真库窗口内活动会话过多 / 无数据，跳过重型导出（skip ≠ pass）：$output"
    fi
    [ "$status" -eq 0 ]
}

@test "session-lesson-mining: 文档写明 --since-activity 口径 / 组合语义 / --list 仍按创建时间" {
    grep -q -- "--since-activity" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q -- "--since-activity" "$REPO_ROOT/skills/session-lesson-mining/README.md"
    grep -q -- "--max-sessions" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q "创建时间" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q "组合语义" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
}

# ---- i14: mine_lessons 扫描面（kind 收窄 / 子代理会话排除 / parent_session_id 导出）----

@test "session-lesson-mining: mine_lessons kind 收窄（tool 不产生 self_correction/guard_selfhit；text/reasoning/缺 kind 仍命中）" {
    F="$BATS_TMPDIR/i14_kind.jsonl"
    cat > "$F" <<'EOF'
{"session":"s1","seq":1,"msg":"m1","ts":1,"role":"assistant","agent":"build","kind":"tool","tool":"read","input":"/tmp/x","exit":0,"status":"completed","text":"读到审查：误报、假绿、我漏了"}
{"session":"s1","seq":2,"msg":"m2","ts":2,"role":"assistant","agent":"build","kind":"text","tool":"","input":"","exit":null,"status":"","text":"我搞错了"}
{"session":"s1","seq":3,"msg":"m3","ts":3,"role":"assistant","agent":"build","kind":"reasoning","tool":"","input":"","exit":null,"status":"","text":"这个判据自匹配了"}
{"session":"s1","seq":4,"msg":"m4","ts":4,"role":"assistant","agent":"build","tool":"","input":"","exit":null,"status":"","text":"旧行还是我错了"}
EOF
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format json --min-count 1 --top 1000
    [ "$status" -eq 0 ]
    python3 - "$output" <<'PY'
import json, sys
hits = json.loads(sys.argv[1])
sc = sorted((c["why"], c["count"]) for c in hits.get("self_correction", []))
gh = [(c["why"], c["count"]) for c in hits.get("guard_selfhit", [])]
assert sc == sorted([("自我纠正「搞错了」", 1), ("自我纠正「我错」", 1)]), sc
assert gh == [("判据自身形态「自匹配」", 1)], gh
PY
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format md
    [ "$status" -eq 0 ]
    for d in tool_error failure_signature test_failure retry_loop user_correction self_correction guard_selfhit; do
        [[ "$output" == *"| \`$d\` |"* ]] || { echo "md 表缺检测器 $d" >&2; return 1; }
    done
}

@test "session-lesson-mining: user_correction 排除子代理会话（parent_session_id / 前缀兜底 / 混合格式）" {
    F="$BATS_TMPDIR/i14_user.jsonl"
    cat > "$F" <<'EOF'
{"session":"s1","seq":1,"msg":"m1","ts":1,"role":"user","agent":"","kind":"text","tool":"","input":"","exit":null,"status":"","text":"不对，重新来","parent_session_id":"ses_parent"}
{"session":"s1","seq":2,"msg":"m2","ts":2,"role":"user","agent":"","kind":"text","tool":"","input":"","exit":null,"status":"","text":"这里不对","parent_session_id":""}
{"session":"s1","seq":3,"msg":"m3","ts":3,"role":"user","agent":"","kind":"text","tool":"","input":"","exit":null,"status":"","text":"这里也错了","parent_session_id":null}
{"session":"s1","seq":4,"msg":"m4","ts":4,"role":"user","agent":"","kind":"text","tool":"","input":"","exit":null,"status":"","text":"  You are a subagent spawned by another session. 我说过"}
{"session":"s1","seq":5,"msg":"m5","ts":5,"role":"user","agent":"","kind":"text","tool":"","input":"","exit":null,"status":"","text":"这里又错了"}
{"session":"s1","seq":6,"msg":"m6","ts":6,"role":"user","agent":"","kind":"text","tool":"","input":"","exit":null,"status":"","text":"别再这样","parent_session_id":123}
EOF
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format json --min-count 1 --top 1000
    [ "$status" -eq 0 ]
    python3 - "$output" <<'PY'
import json, sys
hits = json.loads(sys.argv[1])
uc = sorted((c["why"], c["count"]) for c in hits.get("user_correction", []))
assert uc == sorted([("纠正语「不对」", 1), ("纠正语「错了」", 1), ("纠正语「又错」", 1)]), uc
PY
}

@test "session-lesson-mining: session_export 追加 parent_session_id（V2/V1 + 缺列降级为空串）" {
    DB="$BATS_TMPDIR/i14_parent.db"
    rm -f "$DB"
    python3 - "$DB" <<'PY'
import sqlite3, sys
con = sqlite3.connect(sys.argv[1])
con.executescript("""
create table session_v2 (id text primary key, title text, directory text, time_created integer, parent_id text);
create table session_message (id text primary key, session_id text, type text, seq integer, time_created integer, time_updated integer, data text);
create table session_part (message_id text, session_id text, ordinal integer, type text, call_id text, time_created integer, time_updated integer, data text);
create table session (id text primary key, title text, directory text, time_created integer, parent_id text);
create table message (id text primary key, session_id text, time_created integer, data text);
create table part (id text primary key, message_id text, session_id text, time_created integer, data text);
""")
con.execute("insert into session_v2 values ('ses_p1','p1','/tmp',1,'ses_parent')")
con.execute("insert into session_message values ('mp1','ses_p1','user',1,1,1,'{\"text\":\"子代理任务\"}')")
con.execute("insert into session_message values ('mp1a','ses_p1','assistant',2,2,2,'{\"agent\":\"build\",\"content\":[{\"type\":\"text\",\"text\":\"子代理助手\"}]}')")
con.execute("insert into session_v2 values ('ses_r1','r1','/tmp',2,null)")
con.execute("insert into session_message values ('mr1','ses_r1','user',1,1,1,'{\"text\":\"根会话\"}')")
con.execute("insert into session_message values ('mr1a','ses_r1','assistant',2,2,2,'{\"agent\":\"build\",\"content\":[{\"type\":\"text\",\"text\":\"根会话助手\"}]}')")
con.execute("insert into session_v2 values ('ses_e1','e1','/tmp',3,'')")
con.execute("insert into session_message values ('me1','ses_e1','user',1,1,1,'{\"text\":\"空串\"}')")
con.execute("insert into session_message values ('me1a','ses_e1','assistant',2,2,2,'{\"agent\":\"build\",\"content\":[{\"type\":\"text\",\"text\":\"空串助手\"}]}')")
con.execute("insert into session values ('ses_v1','v1','/tmp',4,'ses_parent_v1')")
con.execute("insert into message values ('mv1','ses_v1',1,'{\"role\":\"user\"}')")
con.execute("insert into part values ('pv1','mv1','ses_v1',1,'{\"type\":\"text\",\"text\":\"V1 子代理\"}')")
con.commit(); con.close()
PY
    out="$BATS_TMPDIR/i14_parent.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" --db "$DB" \
        --session ses_p1 --session ses_r1 --session ses_e1 --session ses_v1 --max-text 0 --out "$out"
    [ "$status" -eq 0 ]
    python3 - "$out" <<'PY'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
by = {}
for r in rows:
    assert "parent_session_id" in r, set(r)
    assert {"session", "seq", "msg", "ts", "role", "agent", "kind", "tool", "input", "exit", "status", "text"} <= set(r)
    by.setdefault(r["session"], set()).add(r["parent_session_id"])
assert by["ses_p1"] == {"ses_parent"}, by["ses_p1"]
assert by["ses_r1"] == {""}, by["ses_r1"]
assert by["ses_e1"] == {""}, by["ses_e1"]
assert by["ses_v1"] == {"ses_parent_v1"}, by["ses_v1"]
PY
    # 既有夹具形态（无 parent_id 列）⇒ 退出码 0 且每行 ""
    DB2="$BATS_TMPDIR/i14_nocol.db"
    _slm_activity_fixture "$DB2"
    out2="$BATS_TMPDIR/i14_nocol.jsonl"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py" --db "$DB2" \
        --session ses_A --max-text 0 --out "$out2"
    [ "$status" -eq 0 ]
    python3 - "$out2" <<'PY'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
assert rows and all(r.get("parent_session_id") == "" for r in rows), [r.get("parent_session_id") for r in rows]
PY
    grep -q "parent_session_id" "$REPO_ROOT/skills/session-lesson-mining/scripts/session_export.py"
}

@test "session-lesson-mining: 文档写明 kind 收窄 / parent_session_id / 子代理前缀判定口径" {
    grep -q "parent_session_id" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q "parent_session_id" "$REPO_ROOT/skills/session-lesson-mining/README.md"
    grep -q "You are a subagent spawned" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q "判定口径" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q "reasoning" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
}

# ---- i19: tool 侧 3 个检测器判定精度 + evidence + 截断可见化 ----

@test "session-lesson-mining i19: bun 0 fail 不误报 + 真红命中且 evidence 含命中行（AC-1/AC-5）" {
    F="$BATS_TMPDIR/i19_bun.jsonl"
    cat > "$F" <<'EOF'
{"session":"s19","seq":1,"msg":"m1","ts":1,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"bun test","exit":0,"status":"completed","text":"bun test v1.3.14 (0d9b296a)\n 2277 pass  62 skip\n 0 fail  9880 expect() calls\nRan 2339 tests across 73 files."}
{"session":"s19","seq":2,"msg":"m2","ts":2,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"bun test","exit":1,"status":"completed","text":"bun test v1.3.14 (0d9b296a)\n 2275 pass  62 skip\n 2 fail  9738 expect() calls\nRan 2339 tests across 73 files."}
EOF
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format json --min-count 1 --top 1000
    [ "$status" -eq 0 ]
    python3 - "$output" <<'PY'
import json, sys
hits = json.loads(sys.argv[1])
tf = hits.get("test_failure") or []
assert not any("0 fail" in (c.get("evidence") or "") for c in tf), tf
assert any("2 fail" in (c.get("evidence") or "") for c in tf), tf
PY
}

@test "session-lesson-mining i19: 源码文本不误报语法/类型错误 + 真 traceback/异常行仍命中（AC-2）" {
    F="$BATS_TMPDIR/i19_syntax.jsonl"
    cat > "$F" <<'EOF'
{"session":"s","seq":1,"msg":"m1","ts":1,"role":"assistant","agent":"build","kind":"tool","tool":"read","input":"/tmp/x.py","exit":0,"status":"completed","text":"patch = json.loads(patch_text)\n229: except (ValueError, TypeError):\n230:     return _reject(\"unparseable_response\", None)"}
{"session":"s","seq":2,"msg":"m2","ts":2,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"python3 x.py","exit":1,"status":"completed","text":"Traceback (most recent call last):\n  File \"x.py\", line 1, in <module>\n    boom\nNameError: name 'boom' is not defined"}
{"session":"s","seq":3,"msg":"m3","ts":3,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"node y.js","exit":1,"status":"completed","text":"TypeError: boom"}
EOF
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format json --min-count 1 --top 1000
    [ "$status" -eq 0 ]
    python3 - "$output" <<'PY'
import json, sys
hits = json.loads(sys.argv[1])
fs = hits.get("failure_signature") or []
assert not any(c.get("why") == "脚本语法/类型错误" and c.get("first") == "s#seq1" for c in fs), fs
assert any(c.get("first") == "s#seq2" for c in fs), fs
assert any(c.get("why") == "脚本语法/类型错误" and c.get("first") == "s#seq3" for c in fs), fs
PY
}

@test "session-lesson-mining i19: 治理边界分型+真故障优先+未识别形态宁多报（AC-3/AC-4）" {
    F="$BATS_TMPDIR/i19_perm.jsonl"
    cat > "$F" <<'EOF'
{"session":"s","seq":1,"msg":"m1","ts":1,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"ls /root","exit":1,"status":"error","text":"Permission denied: shell"}
{"session":"s","seq":2,"msg":"m2","ts":2,"role":"assistant","agent":"build","kind":"tool","tool":"read","input":"/secret","exit":1,"status":"error","text":"external_directory: /secret is outside project"}
{"session":"s","seq":3,"msg":"m3","ts":3,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"cat /nope","exit":1,"status":"completed","text":"cat: /nope: EACCES: permission denied"}
{"session":"s","seq":4,"msg":"m4","ts":4,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"chmod +x x","exit":1,"status":"completed","text":"chmod: cannot access 'x': No such file or directory"}
{"session":"s","seq":5,"msg":"m5","ts":5,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"cat /weird","exit":1,"status":"completed","text":"Permission denied: weird"}
{"session":"s","seq":6,"msg":"m6","ts":6,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"bash -lc 'x'","exit":1,"status":"completed","text":"Permission denied: shell\nEACCES: permission denied"}
{"session":"s","seq":7,"msg":"m7","ts":7,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"python3 x.py","exit":1,"status":"completed","text":"Permission denied: shell\nTraceback (most recent call last):\n  File \"x.py\", line 1\nTypeError: boom"}
EOF
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format json --min-count 1 --top 1000
    [ "$status" -eq 0 ]
    python3 - "$output" <<'PY'
import json, sys
hits = json.loads(sys.argv[1])
fs = hits.get("failure_signature") or []
te = hits.get("tool_error") or []
real = [c for c in fs if c["why"] == "权限拒绝"]
assert any(c["why"] == "治理边界拒绝" for c in fs), fs
assert not any("Permission denied: shell" in c["evidence"] and "EACCES" not in c["evidence"] for c in real), real
assert any("weird" in c["evidence"] for c in real), real
assert any("chmod:" in c["evidence"] and c["why"] == "权限拒绝" for c in fs), fs
assert any("EACCES" in c["evidence"] and c["why"] == "权限拒绝" for c in fs), fs
assert any("治理边界拒绝" in (c.get("why") or "") for c in te), te
assert any(c["why"] == "脚本语法/类型错误" for c in fs), fs
PY
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format md --min-count 1 --top 1000
    [ "$status" -eq 0 ]
    python3 - "$output" <<'PY'
import re, sys
md = sys.argv[1]
rows = re.findall(r"^\|\s*`([a-z_]+)`\s*\|\s*(\d+)\s*\|\s*$", md, re.M)
assert len(rows) == 7, rows
PY
}

@test "session-lesson-mining i19: tool_error evidence 取失败输出且空输出回退输入（AC-5）" {
    F="$BATS_TMPDIR/i19_toolerr.jsonl"
    cat > "$F" <<'EOF'
{"session":"s","seq":1,"msg":"m1","ts":1,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"cat /no/such/file","exit":2,"status":"completed","text":"cat: /no/such/file: No such file or directory"}
{"session":"s","seq":2,"msg":"m2","ts":2,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"bash -lc 'secret-cmd --flag'","exit":null,"status":"error","text":""}
EOF
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format json --min-count 1 --top 1000
    [ "$status" -eq 0 ]
    python3 - "$output" <<'PY'
import json, sys
te = (json.loads(sys.argv[1]).get("tool_error") or [])
hit1 = [c for c in te if "No such file" in c.get("evidence", "")]
assert hit1 and all(c["evidence"].strip() != "cat /no/such/file" for c in hit1), te
hit2 = [c for c in te if "secret-cmd --flag" in c.get("evidence", "")]
assert hit2 and any("回退输入" in c.get("why", "") for c in hit2), te
PY
}

@test "session-lesson-mining i19: md 截断说明行 + DET_ROW 契约 + _meta + 候选总数只出现一次（AC-6/AC-8/AC-10）" {
    F="$BATS_TMPDIR/i19_many.jsonl"
    python3 - "$F" <<'PY'
import json, sys
rows = []
for i in range(45):
    rows.append({"session": "st", "seq": i + 1, "msg": f"m{i}", "ts": i + 1,
                 "role": "assistant", "agent": "build", "kind": "tool", "tool": "shell",
                 "input": f"python3 x{i}.py", "exit": 1, "status": "completed",
                 "text": f"Traceback (most recent call last):\n  File \"x{i}.py\", line 1\nValueError: boom-{i}"})
open(sys.argv[1], "w").write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
PY
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format md --min-count 1 --top 40
    [ "$status" -eq 0 ]
    [[ "$output" == *"> 截断说明：\`failure_signature\` 真实 45 类，已截断为 40 类（\`--top 40\`）。"* ]]
    python3 - "$output" <<'PY'
import re, sys
md = sys.argv[1]
rows = re.findall(r"^\|\s*`([a-z_]+)`\s*\|\s*(\d+)\s*\|\s*$", md, re.M)
assert len(rows) == 7, rows
assert md.count("候选总数：") == 1
for line in md.splitlines():
    if line.startswith("> 截断说明"):
        assert not line.lstrip().startswith("|")
        assert "候选总数：" not in line
PY
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format json --min-count 1 --top 40
    [ "$status" -eq 0 ]
    python3 - "$output" <<'PY'
import json, sys
obj = json.loads(sys.argv[1])
meta = obj["_meta"]
assert meta["top"] == 40 and meta["min_count"] == 1
assert meta["pre_truncation_classes"]["failure_signature"] == 45
assert meta["truncated"]["failure_signature"] is True
want = {"tool_error", "failure_signature", "test_failure", "retry_loop",
        "user_correction", "self_correction", "guard_selfhit"}
assert set(meta["pre_truncation_classes"].keys()) == want
assert set(meta["truncated"].keys()) == want
assert len(obj["failure_signature"]) == 40
PY
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format json --min-count 1 --top 45
    [ "$status" -eq 0 ]
    python3 - "$output" <<'PY'
import json, sys
obj = json.loads(sys.argv[1])
assert obj["_meta"]["truncated"]["failure_signature"] is False
assert len(obj["failure_signature"]) == 45
PY
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format json --min-count 1 --top 0
    [ "$status" -eq 0 ]
    python3 - "$output" <<'PY'
import json, sys
obj = json.loads(sys.argv[1])
assert obj["_meta"]["pre_truncation_classes"]["failure_signature"] == 45
assert obj["_meta"]["truncated"]["failure_signature"] is True
assert len(obj["failure_signature"]) == 0
PY
}

@test "session-lesson-mining i19: --min-count 2 口径为过滤后/截断前类数（AC-8）" {
    F="$BATS_TMPDIR/i19_mincount.jsonl"
    python3 - "$F" <<'PY'
import json, sys
rows = []
for i in range(3):
    for _ in range(2):
        rows.append({"session": "s", "seq": len(rows) + 1, "msg": "m", "ts": len(rows) + 1,
                     "role": "assistant", "agent": "build", "kind": "tool", "tool": "shell",
                     "input": f"python3 a{i}.py", "exit": 1, "status": "completed",
                     "text": f"Traceback (most recent call last):\n  File \"a{i}.py\", line 1\nValueError: a{i}"})
for i in range(2):
    rows.append({"session": "s", "seq": len(rows) + 1, "msg": "m", "ts": len(rows) + 1,
                 "role": "assistant", "agent": "build", "kind": "tool", "tool": "shell",
                 "input": f"python3 b{i}.py", "exit": 1, "status": "completed",
                 "text": f"Traceback (most recent call last):\n  File \"b{i}.py\", line 1\nValueError: b{i}"})
open(sys.argv[1], "w").write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
PY
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format json --min-count 2 --top 1000
    [ "$status" -eq 0 ]
    python3 - "$output" <<'PY'
import json, sys
obj = json.loads(sys.argv[1])
# 过滤后剩 3 类（各 count=2），被 min_count 过滤的 2 类不计入 pre_truncation_classes
assert obj["_meta"]["pre_truncation_classes"]["failure_signature"] == 3, obj["_meta"]
assert len(obj["failure_signature"]) == 3
PY
}

@test "session-lesson-mining i19: 未改动面守卫（AC-9）" {
    grep -q "def _is_text_kind" "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py"
    grep -q "def _is_subagent_user" "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py"
    grep -qF 'return (rec.get("kind") or "text") in ("text", "reasoning")' \
        "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py"
    grep -qF 'return bool(rec.get("parent_session_id"))' \
        "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py"
    grep -qF 'return (rec.get("text") or "").lstrip().startswith(SUBAGENT_PREFIX)' \
        "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py"
    if git -C "$REPO_ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        CHANGED=$(git -C "$REPO_ROOT" diff --name-only -- \
            skills/session-lesson-mining/scripts/session_export.py \
            skills/session-lesson-mining/scripts/mine_workflow_signals.py)
        [ -z "$CHANGED" ]
    fi
}

@test "session-lesson-mining i19: 只读+幂等+既有候选键不变+只追加 _meta（AC-10）" {
    F="$BATS_TMPDIR/i19_pure.jsonl"
    cat > "$F" <<'EOF'
{"session":"s","seq":1,"msg":"m1","ts":1,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"python3 x.py","exit":1,"status":"completed","text":"Traceback (most recent call last):\n  File \"x.py\", line 1\nTypeError: boom"}
EOF
    before=$(sha256sum "$F" | awk '{print $1}')
    o1="$BATS_TMPDIR/i19_o1.json"; o2="$BATS_TMPDIR/i19_o2.json"
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format json --min-count 1 --top 1000 --out "$o1"
    [ "$status" -eq 0 ]
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format json --min-count 1 --top 1000 --out "$o2"
    [ "$status" -eq 0 ]
    after=$(sha256sum "$F" | awk '{print $1}')
    [ "$before" = "$after" ]
    cmp -s "$o1" "$o2"
    python3 - "$o1" <<'PY'
import json, sys
obj = json.load(open(sys.argv[1]))
assert "_meta" in obj
for k, rows in obj.items():
    if k == "_meta" or not isinstance(rows, list):
        continue
    for r in rows:
        assert {"detector", "count", "first", "last", "why", "evidence"} <= set(r.keys()), r
PY
}

@test "session-lesson-mining i19: 文档写明判定口径常量/字段名/标签（AC-11）" {
    for f in SKILL.md README.md; do
        p="$REPO_ROOT/skills/session-lesson-mining/$f"
        grep -q "GOVERNANCE_BOUNDARY_MARKERS" "$p"
        grep -q "Permission denied: shell" "$p"
        grep -q "external_directory" "$p"
        grep -q "治理边界拒绝" "$p"
        grep -q "_meta" "$p"
        grep -q "pre_truncation_classes" "$p"
        grep -q "truncated" "$p"
        grep -q "fail > 0" "$p"
    done
    grep -q "候选总数：" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
}

@test "session-lesson-mining i19: 同文含 0 fail 与 not ok 仍命中 test_failure（AC-4①）" {
    F="$BATS_TMPDIR/i19_mixed.jsonl"
    cat > "$F" <<'EOF'
{"session":"s","seq":1,"msg":"m1","ts":1,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"bats t.bats","exit":1,"status":"completed","text":"1..1\nnot ok 1 x\n 0 fail  12 expect() calls"}
EOF
    run python3 "$REPO_ROOT/skills/session-lesson-mining/scripts/mine_lessons.py" --in "$F" --format json --min-count 1 --top 1000
    [ "$status" -eq 0 ]
    python3 - "$output" <<'PY'
import json, sys
tf = json.loads(sys.argv[1]).get("test_failure") or []
assert tf, tf
assert tf[0]["why"] == "bats 用例失败", tf
PY
}
