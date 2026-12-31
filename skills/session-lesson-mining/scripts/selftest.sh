#!/usr/bin/env bash
# 自测：两个脚本各自必须有「反例必报、正例不误报」的判别力。
#
#   bash scripts/selftest.sh
#
# 为什么要自测：本 skill 的产出是**判据**；若挖掘器自己恒绿（或恒红），
# 整条流水线就没有意义。故用合成夹具把每个检测器都点一次。
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
FAIL=0

note() { printf '%s\n' "$*"; }
bad() { printf '✗ %s\n' "$*" >&2; FAIL=$((FAIL + 1)); }

# ── 1) miner：每个检测器都必须被夹具触发 ─────────────────────
cat > "$TMP/fixture.jsonl" <<'EOF'
{"session":"s1","seq":1,"msg":"m1","ts":1,"role":"user","agent":"","kind":"text","tool":"","input":"","exit":null,"status":"","text":"这样不对，你再看看之前的结论"}
{"session":"s1","seq":2,"msg":"m2","ts":2,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"foo","exit":1,"status":"completed","text":"bash: foo: command not found"}
{"session":"s1","seq":3,"msg":"m3","ts":3,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"pytest -q","exit":1,"status":"completed","text":"not ok 3 - some case\n1 fail"}
{"session":"s1","seq":4,"msg":"m4","ts":4,"role":"assistant","agent":"build","kind":"tool","tool":"write","input":"/tmp/x","exit":null,"status":"error","text":"File not found: /tmp/x"}
{"session":"s1","seq":5,"msg":"m5","ts":5,"role":"assistant","agent":"build","kind":"text","tool":"","input":"","exit":null,"status":"","text":"我又踩了同一个坑：漏了证据指针"}
{"session":"s1","seq":6,"msg":"m6","ts":6,"role":"assistant","agent":"build","kind":"text","tool":"","input":"","exit":null,"status":"","text":"这个判据会自匹配，导致假绿"}
{"session":"s1","seq":7,"msg":"m7","ts":7,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"git status","exit":0,"status":"completed","text":"clean"}
{"session":"s1","seq":8,"msg":"m8","ts":8,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"git status","exit":0,"status":"completed","text":"clean"}
{"session":"s1","seq":9,"msg":"m9","ts":9,"role":"assistant","agent":"build","kind":"tool","tool":"shell","input":"git status","exit":0,"status":"completed","text":"clean"}
EOF

python3 "$HERE/mine_lessons.py" --in "$TMP/fixture.jsonl" --out "$TMP/hits.json" --format json >/dev/null 2>&1 \
    || bad "mine_lessons.py 运行失败"

python3 - "$TMP/hits.json" <<'PY' || FAIL=$((FAIL + 1))
import json, sys
hits = json.load(open(sys.argv[1]))
want = ["tool_error", "failure_signature", "test_failure", "retry_loop",
        "user_correction", "self_correction", "guard_selfhit"]
missing = [d for d in want if not hits.get(d)]
if missing:
    print(f"✗ 检测器未触发（该检测器恒绿）：{missing}", file=sys.stderr)
    raise SystemExit(1)
for d in want:
    print(f"✓ {d}: {len(hits[d])} 类")
PY

# 正例不误报：干净的工具体不应触发 tool_error / failure_signature
python3 - "$HERE" "$TMP" <<'PY' || FAIL=$((FAIL + 1))
import json, subprocess, sys, os
here, tmp = sys.argv[1], sys.argv[2]
clean = os.path.join(tmp, "clean.jsonl")
rows = [{"session": "s2", "seq": 1, "msg": "m", "ts": 1, "role": "assistant", "agent": "build",
         "kind": "tool", "tool": "shell", "input": "ls", "exit": 0, "status": "completed",
         "text": "a.txt\nb.txt"},
        {"session": "s2", "seq": 2, "msg": "m2", "ts": 2, "role": "assistant", "agent": "build",
         "kind": "text", "tool": "", "input": "", "exit": None, "status": "",
         "text": "一切正常，测试 42 pass / 0 fail。"}]
open(clean, "w").write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
out = subprocess.run([sys.executable, os.path.join(here, "mine_lessons.py"), "--in", clean,
                      "--format", "json"], capture_output=True, text=True)
hits = json.loads(out.stdout)
noisy = [d for d in ("tool_error", "failure_signature", "test_failure", "retry_loop") if hits.get(d)]
if noisy:
    print(f"✗ 正例被误报：{noisy}", file=sys.stderr)
    raise SystemExit(1)
print("✓ 干净会话不误报（tool_error/failure_signature/test_failure/retry_loop 均空）")
PY

# ── 2) exporter：V2 schema 下 user 正文与 exit 码都要在 ──────
DB="$TMP/fake.db"
sqlite3 "$DB" <<'SQL'
create table session_v2 (id text primary key, title text, directory text, time_created integer);
create table session_message (id text primary key, session_id text, type text, seq integer,
                              time_created integer, time_updated integer, data text);
insert into session_v2 values ('ses_a','标题','/tmp',1000);
insert into session_message values ('m1','ses_a','user',1,1001,1001,
  '{"time":{"created":1001},"text":"用户正文必须被导出"}');
insert into session_message values ('m2','ses_a','assistant',2,1002,1002,
  '{"agent":"build","content":[{"type":"tool","name":"shell","state":{"status":"completed","input":{"command":"false"},"content":[{"type":"text","text":"boom"}],"metadata":{"exit":1}}}]}');
SQL
python3 "$HERE/session_export.py" --db "$DB" --session ses_a --max-text 0 --out "$TMP/out.jsonl" >/dev/null 2>&1 \
    || bad "session_export.py 运行失败"

python3 - "$TMP/out.jsonl" <<'PY' || FAIL=$((FAIL + 1))
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
users = [r for r in rows if r["role"] == "user" and "用户正文" in r["text"]]
tools = [r for r in rows if r["tool"] == "shell" and r["exit"] == 1]
if not users:
    print("✗ user 正文未被导出（V2 的 data.text 分支失效）", file=sys.stderr)
    raise SystemExit(1)
if not tools:
    print("✗ 工具 exit 码未被导出", file=sys.stderr)
    raise SystemExit(1)
print(f"✓ exporter: {len(rows)} 行、user 正文在、exit 码在")
PY

# ── 3) exporter：--max-text 0 必须是"不截断" ────────────────
python3 - "$TMP" <<'PY' || FAIL=$((FAIL + 1))
import json, subprocess, sys, os
tmp = sys.argv[1]
long_text = "A" * 5000 + "BOOM" + "B" * 5000
db = os.path.join(tmp, "fake2.db")
import sqlite3
con = sqlite3.connect(db)
con.execute("create table session_v2 (id text primary key, title text, directory text, time_created integer)")
con.execute("create table session_message (id text primary key, session_id text, type text, seq integer, time_created integer, time_updated integer, data text)")
con.execute("insert into session_v2 values ('ses_b','t','/tmp',1)")
con.execute("insert into session_message values ('m1','ses_b','assistant',1,1,1,?)",
            (json.dumps({"content": [{"type": "tool", "name": "shell",
                                      "state": {"status": "completed", "input": {"command": "x"},
                                                "content": [{"type": "text", "text": long_text}],
                                                "metadata": {"exit": 0}}}]}),))
con.commit(); con.close()
PY
python3 "$HERE/session_export.py" --db "$TMP/fake2.db" --session ses_b --max-text 0 --out "$TMP/o2.jsonl" >/dev/null 2>&1
if grep -q 'BOOM' "$TMP/o2.jsonl"; then
    note "✓ --max-text 0 不截断（中段内容保留）"
else
    bad "--max-text 0 丢掉了中段内容"
fi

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

# ── 5) workflow signals（mine_workflow_signals.py）：4 检测器反例必报 + 干净不误报 + skip ──
WF="$TMP/wf"; mkdir -p "$WF/clean"
cat > "$WF/events.jsonl" <<'JSONL'
{"event_type":"phase_started","ts":"2026-12-27T00:00:00+00:00","context":{"session_id":"rds_f1","kind":"stage_builder","parent_session_id":null,"owner_opencode_session_id":"o1"}}
{"event_type":"phase_started","ts":"2026-12-27T00:01:00+00:00","context":{"session_id":"rds_f2","kind":"stage_verify","parent_session_id":null,"owner_opencode_session_id":"o1","parent_missing":true}}
{"event_type":"phase_started","ts":"2026-12-27T01:00:00+00:00","context":{"session_id":"rds_f3","kind":"stage_builder","parent_session_id":null,"owner_opencode_session_id":"o2"}}
{"event_type":"phase_started","ts":"2026-12-27T02:00:00+00:00","context":{"session_id":"rds_f4","kind":"stage_builder","parent_session_id":null,"owner_opencode_session_id":"o2"}}
JSONL
printf '%s\n' '{"_meta":{"source":"fixture"}}' '{"event_type":"phase_started","ts":"2026-12-27T00:00:00+00:00","context":{"session_id":"rds_c1","kind":"stage_builder","parent_session_id":null,"owner_opencode_session_id":"o9"}}' '{"event_type":"phase_completed","ts":"2026-12-27T00:01:00+00:00","context":{"session_id":"rds_c1","kind":"stage_builder","parent_session_id":null,"owner_opencode_session_id":"o9","end_reason":"phase-3-archive"}}' > "$WF/clean/events.jsonl"
python3 "$HERE/mine_workflow_signals.py" --state-dir "$WF" --db "$TMP/no_such.db" --format json --out "$TMP/wf_bad.json" 2>/dev/null
python3 "$HERE/mine_workflow_signals.py" --state-dir "$WF/clean" --db "$TMP/no_such.db" --format json --out "$TMP/wf_clean.json" 2>/dev/null
python3 - "$TMP/wf_bad.json" "$TMP/wf_clean.json" <<'PY' || FAIL=$((FAIL + 1))
import json, sys
bad = json.load(open(sys.argv[1]))["hits"]
clean = json.load(open(sys.argv[2]))["hits"]
ok = (len(bad["stage_dangling"]) == 4
      and len(bad["verifier_without_builder"]) == 1
      and len(bad["phase_retry"]) == 1
      and bad["handoff_churn"] == []
      and all(clean[k] == [] for k in ("stage_dangling", "verifier_without_builder", "phase_retry", "handoff_churn")))
if not ok:
    print("✗ workflow signals 夹具断言失败：%s / clean=%s" % (bad, clean), file=sys.stderr)
    raise SystemExit(1)
print("✓ stage_dangling: 4  · ✓ verifier_without_builder: 1  · ✓ phase_retry: 1  · ✓ handoff_churn 不误报（无 db ⇒ skip）")
PY
python3 - "$TMP/wf_hc.db" <<'PY'
import json, sqlite3, sys
con = sqlite3.connect(sys.argv[1])
con.execute("create table session (id text primary key, parent_id text)")
con.execute("create table session_part (message_id text, session_id text, ordinal integer, type text, time_created integer, time_updated integer, data text, primary key(message_id, ordinal))")
con.execute("insert into session values ('ses_hc', null)")
for i, (nm, t) in enumerate([("handoff_dispatch", 1767000000000),
                             ("handoff_resume", 1767000060000),
                             ("handoff_dispatch", 1767000120000)]):
    con.execute("insert into session_part values (?,?,?,?,?,?,?)",
                (f"m{i}", "ses_hc", 0, "tool", t, t, json.dumps({"name": nm})))
con.commit(); con.close()
PY
python3 "$HERE/mine_workflow_signals.py" --state-dir "$WF" --db "$TMP/wf_hc.db" --format json --out "$TMP/wf_hc.json" 2>/dev/null
python3 - "$TMP/wf_hc.json" <<'PY' || FAIL=$((FAIL + 1))
import json, sys
h = json.load(open(sys.argv[1]))["hits"]
if len(h["handoff_churn"]) != 1 or h["handoff_churn"][0]["count"] < 3:
    print("✗ handoff_churn 夹具断言失败：%s" % h["handoff_churn"], file=sys.stderr)
    raise SystemExit(1)
print("✓ handoff_churn: 1（会话库 session_part tool 行 3 次往返）")
PY

# ── 6) miner 扫描面：kind 收窄 + 子代理会话排除（i14）────────────
cat > "$TMP/kind_fixture.jsonl" <<'EOF'
{"session":"s3","seq":1,"msg":"m1","ts":1,"role":"assistant","agent":"build","kind":"tool","tool":"read","input":"/tmp/x","exit":0,"status":"completed","text":"读到审查：误报、假绿、我漏了"}
{"session":"s3","seq":2,"msg":"m2","ts":2,"role":"assistant","agent":"build","kind":"text","tool":"","input":"","exit":null,"status":"","text":"我搞错了"}
{"session":"s3","seq":3,"msg":"m3","ts":3,"role":"assistant","agent":"build","kind":"reasoning","tool":"","input":"","exit":null,"status":"","text":"这个判据自匹配了"}
{"session":"s3","seq":4,"msg":"m4","ts":4,"role":"assistant","agent":"build","tool":"","input":"","exit":null,"status":"","text":"旧行还是我错了"}
{"session":"s3","seq":5,"msg":"m5","ts":5,"role":"user","agent":"","kind":"text","tool":"","input":"","exit":null,"status":"","text":"不对，重新来","parent_session_id":"ses_parent"}
{"session":"s3","seq":6,"msg":"m6","ts":6,"role":"user","agent":"","kind":"text","tool":"","input":"","exit":null,"status":"","text":"这里不对","parent_session_id":""}
{"session":"s3","seq":7,"msg":"m7","ts":7,"role":"user","agent":"","kind":"text","tool":"","input":"","exit":null,"status":"","text":"  You are a subagent spawned by another session. 我说过"}
{"session":"s3","seq":8,"msg":"m8","ts":8,"role":"user","agent":"","kind":"text","tool":"","input":"","exit":null,"status":"","text":"别再这样","parent_session_id":123}
EOF
python3 "$HERE/mine_lessons.py" --in "$TMP/kind_fixture.jsonl" --out "$TMP/kind_hits.json" --format json --min-count 1 --top 1000 >/dev/null 2>&1 \
    || bad "mine_lessons.py 扫描面夹具运行失败"
python3 - "$TMP/kind_hits.json" <<'PY' || FAIL=$((FAIL + 1))
import json, sys
hits = json.load(open(sys.argv[1]))
sc = sorted((c["why"], c["count"]) for c in hits.get("self_correction", []))
gh = [(c["why"], c["count"]) for c in hits.get("guard_selfhit", [])]
uc = sorted(c["why"] for c in hits.get("user_correction", []))
ok = (sc == sorted([("自我纠正「搞错了」", 1), ("自我纠正「我错」", 1)])
      and gh == [("判据自身形态「自匹配」", 1)]
      and uc == ["纠正语「不对」"])
if not ok:
    print(f"✗ kind/parent 扫描面断言失败：sc={sc} gh={gh} uc={uc}", file=sys.stderr)
    raise SystemExit(1)
print("✓ 扫描面：kind=tool 不产生 self_correction/guard_selfhit；text/reasoning/缺 kind 仍命中；子代理 user 不产生 user_correction")
PY

if (( FAIL > 0 )); then
    printf '\n自测失败：%d 项\n' "$FAIL" >&2
    exit 1
fi
printf '\n自测通过：7 个检测器均能报出反例、干净会话不误报、导出器保留 user 正文/exit 码/中段内容（内联 + 分离表形状）。\n'
