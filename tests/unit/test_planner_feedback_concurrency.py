"""Concurrency + lock-discipline guards for `.planner-feedback.json`.

- AC-10  under the repo's 50-thread pattern the lifecycle commands must not
         raise and must not lose entries.
- AC-13  the lifecycle functions must not call the *public* read/write helpers
         while holding the lock: `FileLock` is `fcntl.flock` per fd and is
         **not re-entrant** (see `_lib/planner_feedback.py`), so a nested
         public call self-deadlocks for 10 s and then raises `TimeoutError`.
"""
from __future__ import annotations

import json
from pathlib import Path
from threading import Thread

from _lib.planner_feedback import acknowledge_feedback, read_planner_feedback

_ROOT = Path(__file__).resolve().parents[2]


def _entry(i: int) -> dict:
    return {
        "feedback_id": f"pf-{i:03d}", "kind": "unmapped_proposal", "severity": "warning",
        "status": "open", "fingerprint": f"fp-{i}", "proposal": "demo", "theme": "",
        "related_adr_ids": [], "message": "m", "suggested_action": "a",
        "created_at": "2026-12-15T00:00:00+00:00", "last_seen_at": "2026-12-15T00:00:00+00:00",
        "acknowledged_at": None, "resolved_at": None, "resolved_by": None,
        "dismissed_at": None, "dismissed_by": None,
        "computed_from": {"state_revision": 1, "arch_handoff_revision": 0},
        "stale": False,
    }


def _seed(tmp_path: Path, n: int = 20) -> Path:
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    path = state / ".planner-feedback.json"
    path.write_text(json.dumps({
        "schema": "planner-feedback-v1", "version": 1, "owner": "rdd-planner",
        "feedbacks": [_entry(i) for i in range(n)],
        "summary": {"open_critical": 0, "open_warning": n, "open_info": 0,
                    "acknowledged": 0, "resolved": 0, "dismissed": 0},
    }), encoding="utf-8")
    return path


def test_concurrent_acknowledge_keeps_every_entry(tmp_path):
    _seed(tmp_path, 20)
    errors: list = []

    def worker(i: int) -> None:
        try:
            acknowledge_feedback(str(tmp_path), f"pf-{i:03d}")
        except Exception as exc:  # pragma: no cover - surfaced via errors list
            errors.append(exc)

    threads = [Thread(target=worker, args=(i,)) for i in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    doc = read_planner_feedback(str(tmp_path))
    assert len(doc["feedbacks"]) == 20  # 条目总数守恒


def test_lifecycle_functions_do_not_nest_public_read_write():
    """AC-13/AC-10: 锁内只能用 `_*_unlocked` 变体（flock 不可重入）。"""
    src = (_ROOT / "_lib" / "planner_feedback.py").read_text()
    for fn in ("acknowledge_feedback", "resolve_feedback", "dismiss_feedback",
               "prune_resolved_feedback"):
        body = src.split(f"def {fn}(")[1].split("\ndef ")[0]
        assert "read_planner_feedback(" not in body, f"{fn} calls the public read inside the lock"
        assert "write_planner_feedback(" not in body, f"{fn} calls the public write inside the lock"
