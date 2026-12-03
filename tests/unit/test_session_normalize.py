"""归一化函数单测（ADR-0064 Decision 5）。

归一化是**纯函数、幂等、不写回** —— 读路径在 jsonschema 校验之前调用。
"""
from __future__ import annotations

import json

from _lib.session_normalize import (
    normalize_session_record,
    normalize_sessions_document,
)


def test_old_field_name_is_renamed_and_defaults_filled():
    rec = {
        "session_id": "rds_abc123abc123",
        "kind": "stage_builder",
        "owner_opencode_session_id": "ses_x",
        "state": "active",
    }
    out = normalize_session_record(rec)
    assert out["execution_session_id"] == "ses_x"
    assert "owner_opencode_session_id" not in out
    assert out["front_session_id"] is None
    assert out["owner_source"] is None
    assert out["execution_scope"] == "local"


def test_new_field_name_is_preserved():
    rec = {
        "session_id": "rds_abc123abc123",
        "kind": "stage_builder",
        "execution_session_id": "ses_y",
        "front_session_id": "ses_front",
        "owner_source": "pair_lookup",
        "execution_scope": "delegate",
        "state": "active",
    }
    out = normalize_session_record(rec)
    assert out["execution_session_id"] == "ses_y"
    assert out["front_session_id"] == "ses_front"
    assert out["owner_source"] == "pair_lookup"
    assert out["execution_scope"] == "delegate"


def test_normalize_is_idempotent_and_pure():
    rec = {"owner_opencode_session_id": "ses_x"}
    once = normalize_session_record(rec)
    twice = normalize_session_record(once)
    assert once == twice
    # 入参未被改写（纯函数）
    assert rec == {"owner_opencode_session_id": "ses_x"}


def test_document_normalization_covers_all_sessions():
    doc = {
        "version": 1,
        "sessions": [
            {"owner_opencode_session_id": "ses_a"},
            {"execution_session_id": "ses_b"},
        ],
    }
    out = normalize_sessions_document(doc)
    assert [s["execution_session_id"] for s in out["sessions"]] == ["ses_a", "ses_b"]
    # 文档入参未被改写
    assert doc["sessions"][0] == {"owner_opencode_session_id": "ses_a"}


def test_document_without_sessions_key_is_tolerated():
    """缺 `sessions` 键不被归一化「修好」—— 交给 schema 的文档级 required 判红。"""
    out = normalize_sessions_document({"version": 1})
    assert "sessions" not in out


def test_document_normalizer_does_not_fabricate_sessions_key():
    """归一化不得补造 `sessions` 键 —— 文档级 required 是格式门（doctor 要能报红）。"""
    from _lib.session_normalize import normalize_sessions_document

    doc = {"version": 1}
    out = normalize_sessions_document(doc)
    assert "sessions" not in out
    assert out == {"version": 1}


def test_document_normalizer_keeps_non_list_sessions_untouched():
    """`sessions` 不是数组时原样保留（交给 schema 判红，不替它修正）。"""
    from _lib.session_normalize import normalize_sessions_document

    doc = {"version": 1, "sessions": {"bad": "shape"}}
    out = normalize_sessions_document(doc)
    assert out["sessions"] == {"bad": "shape"}
