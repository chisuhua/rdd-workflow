"""`implementation_commit_for` —— 兄弟条目 `commit` 字段的取值来源。

判据来源：improvement `fix-archive-sibling-commit-semantics` 的 AC-1（语义 =
实现分支 tip，= ADR-0064 的 implementation commit）与 AC-2（两个写入入口逐值相等）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _lib.verifier.cache import (  # noqa: E402
    implementation_commit_for,
    verdict_cache_path,
)


def _write_cache(root: Path, change: str, commit: str) -> None:
    path = verdict_cache_path(root, change)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "schema_version": 2,
        "change": change,
        "codebase_commit": commit,
        "verification_state": "passed",
        "verdict": [],
    }), encoding="utf-8")


def test_the_cached_implementation_commit_is_returned(tmp_path):
    """AC-1：取值 = 判决缓存的 codebase_commit（= ADR-0064 的实现提交）。"""
    _write_cache(tmp_path, "c1", "a" * 40)
    assert implementation_commit_for(tmp_path, "c1") == "a" * 40


def test_no_cache_means_no_commit(tmp_path):
    """降级形态的前提：拿不到 ⇒ None（调用方据此省略 `commit` 键）。"""
    assert implementation_commit_for(tmp_path, "missing") is None


def test_a_corrupt_cache_never_raises(tmp_path):
    """探针永不抛：损坏的缓存 ⇒ None（不是假值）。"""
    path = verdict_cache_path(tmp_path, "broken")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    assert implementation_commit_for(tmp_path, "broken") is None


def test_a_cache_without_a_commit_is_treated_as_absent(tmp_path):
    path = verdict_cache_path(tmp_path, "empty")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"change": "empty"}), encoding="utf-8")
    assert implementation_commit_for(tmp_path, "empty") is None
