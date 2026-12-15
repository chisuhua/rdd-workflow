"""Data-safety tests for `.planner-feedback.json` handling.

Covers:
- AC-7  `_safe_summary`: one malformed entry must not take down the
        lifecycle commands, and the skip count must be reported.
- AC-8  a corrupt file must be reported and must NOT be overwritten.
- AC-9  the retention rule: an externally appended `open` entry survives a
        recompute (ADR-0043 §5 routes builder entries into this file).
- AC-12 `--recompute` must run in one critical section.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from _lib.planner_feedback import (
    acknowledge_feedback,
    read_planner_feedback,
    recompute_planner_feedback,
)

_ROOT = Path(__file__).resolve().parents[2]


def _entry(fid: str = "pf-ok-001") -> dict:
    return {
        "feedback_id": fid, "kind": "unmapped_proposal", "severity": "warning",
        "status": "open", "fingerprint": f"fp-{fid}", "proposal": "demo", "theme": "",
        "related_adr_ids": [], "message": "m", "suggested_action": "a",
        "created_at": "2026-12-15T00:00:00+00:00", "last_seen_at": "2026-12-15T00:00:00+00:00",
        "acknowledged_at": None, "resolved_at": None, "resolved_by": None,
        "dismissed_at": None, "dismissed_by": None,
        "computed_from": {"state_revision": 1, "arch_handoff_revision": 0},
        "stale": False,
    }


def _seed(tmp_path: Path, entries, summary=None) -> Path:
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    path = state / ".planner-feedback.json"
    doc = {
        "schema": "planner-feedback-v1", "version": 1, "owner": "rdd-planner",
        "feedbacks": entries,
        "summary": summary if summary is not None else {
            "open_critical": 0, "open_warning": len(entries), "open_info": 0,
            "acknowledged": 0, "resolved": 0, "dismissed": 0,
        },
    }
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def test_acknowledge_survives_one_malformed_entry(tmp_path, capsys):
    """AC-7: one bad row must not crash the command, and must stay in the file."""
    bad = _entry("pf-bad-001")
    bad.pop("fingerprint")
    bad["from_builder"] = True
    _seed(tmp_path, [_entry(), bad])

    assert acknowledge_feedback(str(tmp_path), "pf-ok-001") is True
    err = capsys.readouterr().err
    assert "skipped 1" in err

    doc = json.loads((tmp_path / ".rddf" / "state" / ".planner-feedback.json").read_text())
    statuses = {e["feedback_id"]: e["status"] for e in doc["feedbacks"]}
    assert statuses["pf-ok-001"] == "acknowledged"
    assert "pf-bad-001" in statuses  # 畸形条目不被静默删除


def test_no_skip_warning_when_nothing_is_malformed(tmp_path, capsys):
    """AC-7 ④: 跳过数为 0 时不刷屏。"""
    _seed(tmp_path, [_entry()])
    acknowledge_feedback(str(tmp_path), "pf-ok-001")
    assert "skipped" not in capsys.readouterr().err


def test_recompute_refuses_to_overwrite_corrupt_file(tmp_path, capsys):
    """AC-8: 损坏文件 ⇒ 拒绝写 + 文件字节不变 + 明确报错。"""
    path = _seed(tmp_path, [_entry()])
    path.write_text('{"schema": "planner-fe', encoding="utf-8")
    before = path.read_bytes()

    with pytest.raises(RuntimeError) as exc:
        recompute_planner_feedback(str(tmp_path))
    assert "corrupt" in str(exc.value).lower()
    assert path.read_bytes() == before


def test_external_open_entry_survives_recompute(tmp_path):
    """AC-9: 外部追加的 open 条目在 recompute 后仍在（保留规则修正）。"""
    external = _entry("pf-ext-001")
    external["fingerprint"] = "fp-external-not-produced-now"
    _seed(tmp_path, [external])

    recompute_planner_feedback(str(tmp_path))
    doc = read_planner_feedback(str(tmp_path))
    ids = {e["feedback_id"] for e in doc["feedbacks"]}
    assert "pf-ext-001" in ids


def test_recompute_branch_uses_single_critical_section():
    """AC-12: `--recompute` 只能调 recompute_planner_feedback（单锁 read→compute→write）。

    `compute_planner_feedback` 是 `recompute_planner_feedback` 的子串 ⇒ 断言必须
    排除前缀（负向后顾），否则「调了单临界区版本」也会被误判成「还在用两次加锁」。
    """
    import re

    src = (_ROOT / "_lib" / "cli" / "planner_cmd.py").read_text()
    branch = src.split("if ns.recompute:")[1].split("return 0")[0]
    assert "recompute_planner_feedback" in branch
    assert "write_planner_feedback" not in branch
    assert re.search(r"(?<!re)compute_planner_feedback\(", branch) is None
