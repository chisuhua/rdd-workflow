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

@test "SKILL.md description Invoke when 接受两类产物 + P6 段落存在" {
    grep -q "改进提案候选清单" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -qE "^###? P6" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q "可机判的测试" "$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
}
