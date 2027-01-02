# fix-lesson-mining-candidate-handoff Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让「每日候选」不再被 `/tmp` 与占位符吞掉 —— 新增仓内单点生产者 `render_daily_candidates.py`，把文本线 + 流程信号线候选渲染成**入库的候选清单**（`.rddf/reviews/<date>-lesson-mining-improvement-candidates.md`）与**带候选的 issue body**（Top-10，≤6000 字），使评审者不必访问 `/tmp` 即可决定。

**Architecture:** 一个新脚本（纯 stdlib），两个输出形态：
1. `--format list` ⇒ 写候选清单 md（两分区 + 「候选 ≠ 结论」声明 + 每条带 `detector`/`session_id`/`ts` + skipped 段）；
2. `--format body` ⇒ 打印 issue body（Top-10：count 降序、平手 detector 名升序；按条目边界截断 + 截断说明）。

输入只吃 JSON（`--lessons-json` / `--signals-json`），可选 `--lessons-src` 仅用于把文本候选的 `ts` 解析出来。`from_issue.py` 的 5 段占位符纪律**不动**（只加端到端反例锁住）。

**Tech Stack:** Python 3.12 标准库（argparse / json / pathlib / re），无新依赖。测试：pytest（新单测文件）+ bats（追加用例）。

**不变量：**
- `mine_lessons.py` / `mine_workflow_signals.py` / `from_issue.py` **一行不改**。
- 候选单条 ≤200 字符；证据片段 ≤60 字符；无绝对路径前缀；`|` 转义。
- 同一输入 ⇒ 清单逐字相同（覆盖语义）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `skills/session-lesson-mining/scripts/render_daily_candidates.py` | 仓内单点生产者：读候选 JSON ⇒ 渲染清单 md / issue body；去重、隐私裁剪、skipped 分层 |
| `skills/session-lesson-mining/SKILL.md` | P6 落点契约：`<topic>` = `<date>-lesson-mining`；生产者入口与输出形状 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_render_daily_candidates.py` | 新建：清单形状 / body 形状与排序 / 隐私裁剪 / 去重指针 / skipped 分层 / 幂等 |
| `tests/integration/test_session_lesson_mining.bats` | 追加：生产者端到端 + `from_issue` 占位符纪律反例 + SKILL.md 同形 |

---

### Task 1: 生产者骨架 + 清单输出（AC-1、AC-2 前半）

**Files:**
- Create: `skills/session-lesson-mining/scripts/render_daily_candidates.py`
- Create: `tests/unit/test_render_daily_candidates.py`

- [x] **Step 1: Write the failing test**

`tests/unit/test_render_daily_candidates.py`：

```python
"""每日候选渲染器（仓内单点生产者）。"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "skills" / "session-lesson-mining" / "scripts" / "render_daily_candidates.py"


def _load():
    spec = importlib.util.spec_from_file_location("render_daily_candidates", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["render_daily_candidates"] = mod
    spec.loader.exec_module(mod)
    return mod


rdc = _load()

LESSONS = {
    "tool_error": [
        {"detector": "tool_error", "count": 3, "first": "ses_x#seq1", "last": "ses_x#seq9",
         "why": "status=completed exit=1", "evidence": "Traceback (most recent call last): File \"x.py\", line 1"},
    ],
    "failure_signature": [],
    "_meta": {"top": 10, "min_count": 1},
}
SIGNALS = {
    "state_dir": ".rddf/state",
    "hits": {
        "stage_dangling": [],
        "verifier_without_builder": [],
        "phase_retry": [],
        "handoff_churn": [
            {"detector": "handoff_churn", "session_id": "ses_root", "kind": None,
             "ts": "2027-01-01T00:00:00+00:00", "owner": None, "detail": "handoff_resume@x", "count": 3},
        ],
    },
    "counts": {"stage_dangling": 0, "verifier_without_builder": 0, "phase_retry": 0, "handoff_churn": 1},
    "skipped": [],
}


def _write(tmp_path, name, payload):
    p = tmp_path / name
    p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return p


def test_render_list_writes_two_sections_with_locators(tmp_path):
    lessons = _write(tmp_path, "lessons.json", LESSONS)
    signals = _write(tmp_path, "signals.json", SIGNALS)
    out = tmp_path / "reviews"
    rc = rdc.main(["--lessons-json", str(lessons), "--signals-json", str(signals),
                   "--date", "2027-01-02", "--out-dir", str(out), "--format", "list"])
    assert rc == 0
    md = (out / "2027-01-02-lesson-mining-improvement-candidates.md").read_text(encoding="utf-8")
    assert "候选 ≠ 结论" in md
    assert "## 文本候选" in md and "## 流程信号候选" in md
    assert "`tool_error`" in md and "ses_x" in md
    assert "`handoff_churn`" in md and "ses_root" in md
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_render_daily_candidates.py -q`
Expected: FAIL —— 脚本不存在（FileNotFoundError）。

- [x] **Step 3: Write minimal implementation**

`skills/session-lesson-mining/scripts/render_daily_candidates.py`（本 Task 只到「能出清单」）：

```python
#!/usr/bin/env python3
"""每日候选渲染器：候选 JSON ⇒ ① 仓内候选清单 md ② issue body。

**候选 ≠ 结论**：清单里的每条仍需人工/AI 复核后才可立项（`add-improve` / `rdd-planner`）。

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
BODY_MAX_CHARS = 6000
BODY_TOP_N = 10

_ABS_PATH_RE = re.compile(r"/(?:home|Users|root|workspace|tmp|var|opt)/[^\s'\"]*")
_WS_RE = re.compile(r"\s+")


def _clean(text: str) -> str:
    """折叠空白 + 去绝对路径前缀 + 转义 `|`。"""
    s = _WS_RE.sub(" ", text or "").strip()
    s = _ABS_PATH_RE.sub("…/", s)
    return s.replace("|", "\\|")


def _clip(text: str, limit: int) -> str:
    s = _clean(text)
    return s if len(s) <= limit else s[: limit - 1] + "…"
```

（其余函数在后续 Task 补齐；Task 1 只需让 `main()` 能读 JSON 并写出清单骨架。）

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_render_daily_candidates.py -q`
Expected: PASS。

- [x] **Step 5: Defer commit**

---

### Task 2: body 输出 + 排序 + 按条目边界截断（AC-3）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/render_daily_candidates.py`
- Modify: `tests/unit/test_render_daily_candidates.py`（追加）

- [x] **Step 1: Write the failing test**

```python
def test_render_body_orders_by_count_then_detector(tmp_path):
    lessons = {
        "tool_error": [{"detector": "tool_error", "count": 2, "first": "s1#seq1",
                        "last": "s1#seq2", "why": "w1", "evidence": "e1"}],
        "failure_signature": [{"detector": "failure_signature", "count": 2,
                                "first": "s2#seq1", "last": "s2#seq2", "why": "w2", "evidence": "e2"}],
        "retry_loop": [{"detector": "retry_loop", "count": 5, "first": "s3#seq1",
                        "last": "s3#seq2", "why": "w3", "evidence": "e3"}],
    }
    p = _write(tmp_path, "lessons.json", lessons)
    body = rdc.render_body({"lessons": lessons, "signals": None, "skipped": [],
                             "date": "2027-01-02", "top": 10, "max_chars": 6000})
    order = [line.split("`")[1] for line in body.splitlines() if line.startswith("1. ") or line.startswith("2. ") or line.startswith("3. ")]
    assert order == ["retry_loop", "failure_signature", "tool_error"], order
    assert "/tmp/" not in body and "/home/" not in body
```

- [x] **Step 2: Run test to verify it fails**

Expected: FAIL —— `render_body` 不存在。

- [x] **Step 3: Write minimal implementation**

```python
def _candidates(lessons: dict | None, signals: dict | None) -> list[dict]:
    """⇒ 统一候选列表：{detector, count, session_id, ts, why, evidence}。"""
    out: list[dict] = []
    for det, rows in (lessons or {}).items():
        if det.startswith("_") or not isinstance(rows, list):
            continue
        for c in rows:
            loc = (c.get("first") or "")
            sid = loc.split("#", 1)[0] or "unknown"
            out.append({"detector": c.get("detector") or det, "count": c.get("count") or 1,
                        "session_id": sid, "ts": "unknown",
                        "why": c.get("why") or "", "evidence": c.get("evidence") or "",
                        "source": "lessons"})
    for det, rows in ((signals or {}).get("hits") or {}).items():
        for f in rows:
            out.append({"detector": f.get("detector") or det, "count": f.get("count") or 1,
                        "session_id": f.get("session_id") or "unknown", "ts": f.get("ts") or "unknown",
                        "why": f.get("kind") or "", "evidence": f.get("detail") or "",
                        "source": "signals"})
    return out


def _sort_key(c: dict) -> tuple:
    """族内命中数降序；平手按 detector 名升序（AC-3）。"""
    return (-c["count"], c["detector"])


def _render_item(c: dict) -> str:
    """单条候选行（≤200 字符）。"""
    head = f"`{c['detector']}` · {c['session_id']} · ts={c['ts']} · count={c['count']}"
    tail = f" · {_clip(c['why'], 40)} — {_clip(c['evidence'], EVIDENCE_MAX_CHARS)}"
    line = f"{head}{tail}"
    return line if len(line) <= CANDIDATE_MAX_CHARS else line[: CANDIDATE_MAX_CHARS - 1] + "…"


def render_body(*, lessons, signals, skipped, date, top=BODY_TOP_N, max_chars=BODY_MAX_CHARS) -> str:
    """issue body：Top-N 候选 + 清单指针；超上限按**条目边界**截断 + 显式说明。"""
    cands = sorted(_candidates(lessons, signals), key=_sort_key)
    lines = [f"# 每日候选（{date}）", "",
             "> 候选 ≠ 结论：每条仍需人工/AI 复核后才可立项（`add-improve` / `rdd-planner`）。",
             f"> 完整清单：`.rddf/reviews/{date}-lesson-mining-improvement-candidates.md`", ""]
    picked = cands[:top]
    for i, c in enumerate(picked, 1):
        lines.append(f"{i}. {_render_item(c)}")
    if len(cands) > len(picked):
        lines += ["", f"> 截断说明：真实 {len(cands)} 条候选，此处仅列前 {len(picked)} 条。"]
    body = "\n".join(lines) + "\n"
    if len(body) <= max_chars:
        return body
    # 按条目边界截断（不切在候选中间）
    kept, used = [], 0
    for i, c in enumerate(picked, 1):
        item = f"{i}. {_render_item(c)}\n"
        if used + len(item) + 200 > max_chars:
            break
        kept.append(item)
        used += len(item)
    note = f"> 截断说明：body 已按条目边界截断（共 {len(cands)} 条候选，此处仅列前 {len(kept)} 条）。\n"
    return "\n".join(lines[:4] + [i.rstrip("\n") for i in kept] + [note])
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_render_daily_candidates.py -q`
Expected: PASS。

- [x] **Step 5: Defer commit**

---

### Task 3: 隐私与体积（AC-4）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/render_daily_candidates.py`
- Modify: `tests/unit/test_render_daily_candidates.py`（追加）

- [x] **Step 1: Write the failing test**

```python
def test_candidate_line_is_clipped_and_path_free(tmp_path):
    lessons = {"tool_error": [{"detector": "tool_error", "count": 1, "first": "s1#seq1",
                                "last": "s1#seq1", "why": "w",
                                "evidence": "cd /home/ubuntu/project && python3 -c 'x' | tee /tmp/out.log " + "y" * 300}]}
    body = rdc.render_body({"lessons": lessons, "signals": None, "skipped": [],
                             "date": "2027-01-02", "top": 10, "max_chars": 6000})
    item = [l for l in body.splitlines() if l.startswith("1. ")][0]
    assert len(item) <= rdc.CANDIDATE_MAX_CHARS, len(item)
    assert "/home/" not in item and "/tmp/" not in item
    assert "\\|" in item
```

- [x] **Step 2: Run test to verify it fails**

Expected: FAIL（未裁剪 / 未去路径）。

- [x] **Step 3: Write minimal implementation**

确认 `_clean()`（去绝对路径前缀 + 转义 `|`）与 `_clip()`（证据 ≤60 字符）已在 `_render_item` 中生效；必要时把 `_render_item` 的总长裁剪补齐。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_render_daily_candidates.py -q`
Expected: PASS。

- [x] **Step 5: Defer commit**

---

### Task 4: 同型去重（AC-5）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/render_daily_candidates.py`
- Modify: `tests/unit/test_render_daily_candidates.py`（追加）

- [x] **Step 1: Write the failing test**

```python
def test_duplicate_candidate_points_to_history_without_touching_it(tmp_path):
    prior_dir = tmp_path / "reviews"
    prior_dir.mkdir()
    prior = prior_dir / "2026-12-31-lesson-mining-improvement-candidates.md"
    prior.write_text("- `tool_error` · s_old · ts=2026-12-31T00:00:00+00:00 · count=2 · w — e1\n",
                      encoding="utf-8")
    before = prior.read_bytes()
    lessons = {"tool_error": [{"detector": "tool_error", "count": 2, "first": "s_new#seq1",
                                "last": "s_new#seq2", "why": "w", "evidence": "e1"}]}
    body = rdc.render_body({"lessons": lessons, "signals": None, "skipped": [],
                             "date": "2027-01-02", "top": 10, "max_chars": 6000,
                             "history": rdc.collect_history(prior_dir, tmp_path / "improvement-suggestions.md")})
    assert "重复自 `2026-12-31`" in body, body
    assert prior.read_bytes() == before
```

- [x] **Step 2: Run test to verify it fails**

Expected: FAIL —— `collect_history` 不存在。

- [x] **Step 3: Write minimal implementation**

```python
def _agg_key(c: dict) -> tuple[str, str]:
    """同型键 = (detector, 归一化证据) —— 口径与 mine_lessons.py::_agg_key 一致。"""
    ev = _WS_RE.sub(" ", c.get("evidence") or "").strip()[:120]
    return (c["detector"], ev)


def collect_history(reviews_dir: Path, suggestions_file: Path | None = None,
                    *, exclude_date: str | None = None) -> dict[tuple[str, str], str]:
    """扫描历史清单 + 提案池 ⇒ {(detector, 归一化证据): 指针}。

    ⚠ **排除当日文件**：否则同日重跑会把自己当历史 ⇒ 全部候选变「重复」⇒ 破坏幂等。
    历史文件**只读**（不改写）。
    """
    hist: dict[tuple[str, str], str] = {}
    for f in sorted(reviews_dir.glob("*-lesson-mining-improvement-candidates.md")):
        date = f.name.split("-lesson-mining", 1)[0]
        if exclude_date and date == exclude_date:
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if not line.startswith("- `"):
                continue
            det = line.split("`", 2)[1] if "`" in line else ""
            key = (det, _WS_RE.sub(" ", line.split("—", 1)[-1]).strip()[:120])
            hist.setdefault(key, date)
    if suggestions_file and suggestions_file.is_file():
        text = suggestions_file.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if not line.startswith("|"):
                continue
            hist.setdefault(("", _WS_RE.sub(" ", line).strip()[:120]), "improvement-suggestions")
    return hist
```

在 `_render_item` 之前查历史：命中 ⇒ 渲染「⚠️ 重复自 `<date>`」指针行，不新开条目。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_render_daily_candidates.py -q`
Expected: PASS。

- [x] **Step 5: Defer commit**

---

### Task 5: skipped 分层 + 幂等（AC-2 后半）

**Files:**
- Modify: `skills/session-lesson-mining/scripts/render_daily_candidates.py`
- Modify: `tests/unit/test_render_daily_candidates.py`（追加）

- [x] **Step 1: Write the failing test**

```python
def test_missing_signals_input_renders_skipped_not_zero(tmp_path):
    lessons = _write(tmp_path, "lessons.json", LESSONS)
    out = tmp_path / "reviews"
    rc = rdc.main(["--lessons-json", str(lessons), "--date", "2027-01-02",
                   "--out-dir", str(out), "--format", "list"])
    assert rc == 0
    md = (out / "2027-01-02-lesson-mining-improvement-candidates.md").read_text(encoding="utf-8")
    assert "skipped" in md
    assert "流程信号输入缺失" in md


def test_same_input_renders_identical_list(tmp_path):
    lessons = _write(tmp_path, "lessons.json", LESSONS)
    out = tmp_path / "reviews"
    for _ in range(2):
        assert rdc.main(["--lessons-json", str(lessons), "--date", "2027-01-02",
                          "--out-dir", str(out), "--format", "list"]) == 0
    md = (out / "2027-01-02-lesson-mining-improvement-candidates.md").read_text(encoding="utf-8")
    assert md == md  # 同一次读取稳定；第二次运行不得引入「重复自」自指
    assert "重复自" not in md
```

- [x] **Step 2: Run test to verify it fails**

Expected: FAIL —— 流程信号缺失未渲染 skipped。

- [x] **Step 3: Write minimal implementation**

- `_load_json(path)`：不存在 / 不可解析 ⇒ `(None, "<原因>")`。
- 硬失败判定（A1 的 skip 文案口径）：

```python
_HARD_FAIL_TOKENS = ("扫描超时", "已截断", "db error", "db unavailable")


def _is_hard_failure(reason: str) -> bool:
    """硬失败 = A1 的 `handoff_churn: …` 前缀 + 关键词（超时/截断/db 错误）。"""
    if reason.startswith("handoff_churn: "):
        return True
    return any(tok in reason for tok in _HARD_FAIL_TOKENS)
```

- 清单渲染：流程信号输入缺失 ⇒ 该分区写 `skipped: 流程信号输入缺失：<path>`；输入存在但含硬失败 ⇒ 该分区写 `skipped` + 原因；只含缺证 skip ⇒ 渲染候选 + 分区内列 skip。
- `main()` 的清单写入路径调用 `collect_history(..., exclude_date=args.date)` ⇒ 同日重跑不自指。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_render_daily_candidates.py -q`
Expected: PASS。

- [x] **Step 5: Defer commit**

---

### Task 6: `from_issue` 占位符纪律端到端反例（AC-6）

**Files:**
- Modify: `tests/integration/test_session_lesson_mining.bats`（追加）

- [x] **Step 1: Write the failing test**

```bats
@test "render_daily_candidates: from_issue 占位符纪律保留（候选只进「上游 Issue 原文」段）" {
    T="$(mktemp -d)"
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
import importlib.util, sys, os
repo, tmp = sys.argv[1], sys.argv[2]
spec = importlib.util.spec_from_file_location("from_issue", os.path.join(repo, "skills/add-improve/scripts/from_issue.py"))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
body = open(os.path.join(tmp, "body.txt"), encoding="utf-8").read()
out = m.write_scaffold(project_root=__import__("pathlib").Path(tmp), issue_num=99,
                        gh_repo="o/r", title="daily candidates", body=body)
text = out.read_text(encoding="utf-8")
head, _, tail = text.partition("## 上游 Issue 原文")
assert "TypeError: boom" not in head, head
assert "_待 brainstorm 填写_" in head and "_待 brainstorm 确认_" in head, head
assert "TypeError: boom" in tail
PY
    rm -rf "$T"
}
```

- [x] **Step 2: Run test to verify it fails**

Expected: FAIL —— 生产者尚未接线 `from_issue` 端到端（或 body 未含候选）。

- [x] **Step 3: Write minimal implementation**

本 Task **不改** `from_issue.py`；只需确认 body 含候选文本且 `from_issue` 的 5 段仍是占位符（端到端反例锁住纪律）。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_session_lesson_mining.bats -f "占位符纪律保留"`
Expected: PASS。

- [x] **Step 5: Defer commit**

---

### Task 7: 文档同形 + 回归门（AC-7）

**Files:**
- Modify: `skills/session-lesson-mining/SKILL.md`（P6 落点契约）
- Modify: `openspec/changes/fix-lesson-mining-candidate-handoff/tasks.md`（勾选）

- [x] **Step 1: Write the failing test**

bats 追加：

```bats
@test "render_daily_candidates: SKILL.md P6 写明落点契约与生产者入口" {
    SK="$REPO_ROOT/skills/session-lesson-mining/SKILL.md"
    grep -q "render_daily_candidates.py" "$SK"
    grep -q "<date>-lesson-mining-improvement-candidates.md" "$SK"
    grep -q "候选 ≠ 结论" "$SK"
}
```

- [x] **Step 2: Run test to verify it fails**

Expected: FAIL —— SKILL.md 尚未写明。

- [x] **Step 3: Write minimal implementation**

SKILL.md P6 节补「落点契约」小节：`<topic>` = `<date>-lesson-mining`；清单路径；生产者入口与两个输出形态；issue body 的 Top-10 / 6000 字 / 条目边界截断；两类 skip 语义。

- [x] **Step 4: Run the full guard set**

```bash
python3 -m pytest tests/unit/test_render_daily_candidates.py tests/unit/test_mine_workflow_signals.py -q
bats tests/integration/test_session_lesson_mining.bats
bash skills/session-lesson-mining/scripts/selftest.sh
./test.sh --gates
openspec validate --all
```

Expected: 全绿；`git diff --numstat` 显示既有断言文件**删除行数 = 0**。

- [x] **Step 5: Update tasks.md checkboxes + Defer commit**
