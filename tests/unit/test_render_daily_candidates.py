"""每日候选渲染器（仓内单点生产者）—— AC-1..AC-5。"""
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


def test_render_body_orders_by_count_then_detector(tmp_path):
    lessons = {
        "tool_error": [{"detector": "tool_error", "count": 2, "first": "s1#seq1",
                        "last": "s1#seq2", "why": "w1", "evidence": "e1"}],
        "failure_signature": [{"detector": "failure_signature", "count": 2,
                                "first": "s2#seq1", "last": "s2#seq2", "why": "w2", "evidence": "e2"}],
        "retry_loop": [{"detector": "retry_loop", "count": 5, "first": "s3#seq1",
                        "last": "s3#seq2", "why": "w3", "evidence": "e3"}],
    }
    body = rdc.render_body(lessons=lessons, signals=None, signals_error=None,
                            date="2027-01-02", top=10, max_chars=6000)
    order = [line.split("`")[1] for line in body.splitlines()
             if line.startswith(("1. ", "2. ", "3. "))]
    assert order == ["retry_loop", "failure_signature", "tool_error"], order
    assert "/tmp/" not in body and "/home/" not in body


def test_candidate_line_is_clipped_and_path_free():
    lessons = {"tool_error": [{"detector": "tool_error", "count": 1, "first": "s1#seq1",
                                "last": "s1#seq1", "why": "w",
                                "evidence": "cd /home/ubuntu/project && python3 -c 'x' | tee /tmp/out.log " + "y" * 300}]}
    body = rdc.render_body(lessons=lessons, signals=None, signals_error=None,
                            date="2027-01-02", top=10, max_chars=6000)
    item = [l for l in body.splitlines() if l.startswith("1. ")][0]
    assert len(item) <= rdc.CANDIDATE_MAX_CHARS, len(item)
    assert "/home/" not in item and "/tmp/" not in item
    assert "\\|" in item


def test_duplicate_candidate_points_to_history_without_touching_it(tmp_path):
    prior_dir = tmp_path / "reviews"
    prior_dir.mkdir()
    prior = prior_dir / "2026-12-31-lesson-mining-improvement-candidates.md"
    prior.write_text("- `tool_error` · s_old · ts=2026-12-31T00:00:00+00:00 · count=2 · w — e1\n",
                      encoding="utf-8")
    before = prior.read_bytes()
    lessons = {"tool_error": [{"detector": "tool_error", "count": 2, "first": "s_new#seq1",
                                "last": "s_new#seq2", "why": "w", "evidence": "e1"}]}
    body = rdc.render_body(lessons=lessons, signals=None, signals_error=None,
                            date="2027-01-02", top=10, max_chars=6000,
                            histories=rdc.collect_history(prior_dir,
                                                        tmp_path / "improvement-suggestions.md"))
    assert "重复自 `2026-12-31`" in body, body
    assert prior.read_bytes() == before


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
    assert "重复自" not in md


def test_signals_hard_failure_renders_skipped_section_not_zero(tmp_path):
    """A1 的硬失败口径（超时 / db 错误）⇒ 流程信号分区 = skipped + 原因，不得渲染成 0 条。"""
    signals = dict(SIGNALS)
    signals["skipped"] = ["handoff_churn: 扫描超时/已截断（命中集合不完整）"]
    signals["hits"] = {k: [] for k in SIGNALS["hits"]}
    p = _write(tmp_path, "signals.json", signals)
    out = tmp_path / "reviews"
    assert rdc.main(["--lessons-json", str(_write(tmp_path, "lessons.json", LESSONS)),
                      "--signals-json", str(p), "--date", "2027-01-02",
                      "--out-dir", str(out), "--format", "list"]) == 0
    md = (out / "2027-01-02-lesson-mining-improvement-candidates.md").read_text(encoding="utf-8")
    assert "流程信号不可用" in md
    assert "扫描超时" in md
    assert "## 流程信号候选（0）" not in md


def test_lessons_src_resolves_ts_for_text_candidates(tmp_path):
    """文本线的 ts 来自可选的会话导出（聚合输出本身没有 ts ⇒ 不可得时写 unknown）。"""
    src = tmp_path / "sessions.jsonl"
    src.write_text(json.dumps({"session": "ses_x", "seq": 1, "ts": 1767225600000}) + "\n",
                   encoding="utf-8")
    lessons = _write(tmp_path, "lessons.json", LESSONS)
    out = tmp_path / "reviews"
    assert rdc.main(["--lessons-json", str(lessons), "--lessons-src", str(src),
                      "--date", "2027-01-02", "--out-dir", str(out), "--format", "list"]) == 0
    md = (out / "2027-01-02-lesson-mining-improvement-candidates.md").read_text(encoding="utf-8")
    assert "1767225600000" in md
    assert "ts=unknown" not in md


def test_text_candidate_without_src_has_explicit_unknown_ts(tmp_path):
    lessons = _write(tmp_path, "lessons.json", LESSONS)
    out = tmp_path / "reviews"
    assert rdc.main(["--lessons-json", str(lessons), "--date", "2027-01-02",
                      "--out-dir", str(out), "--format", "list"]) == 0
    md = (out / "2027-01-02-lesson-mining-improvement-candidates.md").read_text(encoding="utf-8")
    assert "ts=unknown" in md
