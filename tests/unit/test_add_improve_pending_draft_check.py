"""add-improve 待审池缺段提醒：可 grep 文案 + 只提示不写盘（AC-13）。"""
from __future__ import annotations

import pathlib
import subprocess
import sys

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_SCRIPT = _ROOT / "skills" / "add-improve" / "scripts" / "check_pending_drafts.py"

_COMPLETE = """# ok

## Why

why.

## 范围

- 改 A

## 关键场景

- GIVEN x WHEN y THEN z

## 技术约束

- MUST x

## Acceptance

- [ ] a
- [ ] b
- [ ] c
"""

_MISSING = _COMPLETE.replace("## 关键场景\n\n- GIVEN x WHEN y THEN z\n\n", "")


def _setup(root: pathlib.Path) -> None:
    (root / ".rddf" / "improvements").mkdir(parents=True)
    (root / ".rddf" / "improvements" / "bad-draft.md").write_text(_MISSING, encoding="utf-8")
    (root / ".rddf" / "improvements" / "good-draft.md").write_text(_COMPLETE, encoding="utf-8")
    (root / ".rddf" / "improvements" / "deferred-draft.md").write_text(_MISSING, encoding="utf-8")
    rows = [
        "# 提案池",
        "",
        "| 提案 | 优先级 | 来源 | 添加时间 | 状态 |",
        "|------|--------|------|----------|------|",
        "| [bad-draft](improvements/bad-draft.md) | P1 | x | 2026-12-28 | 待审 |",
        "| [good-draft](improvements/good-draft.md) | P1 | x | 2026-12-28 | 待审 |",
        "| [deferred-draft](improvements/deferred-draft.md) | P1 | x | 2026-12-28 | 已推迟 |",
        "",
    ]
    (root / ".rddf" / "improvement-suggestions.md").write_text(
        "\n".join(rows), encoding="utf-8"
    )


def _run(root: pathlib.Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(_SCRIPT), "--project-root", str(root)],
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_pending_pool_missing_section_is_reported(tmp_path: pathlib.Path) -> None:
    _setup(tmp_path)
    res = _run(tmp_path)
    assert res.returncode == 0, res.stderr
    assert "bad-draft" in res.stdout
    assert "关键场景" in res.stdout or "scenarios" in res.stdout
    assert "good-draft" not in res.stdout
    assert "deferred-draft" not in res.stdout


def test_pending_draft_check_never_writes_any_file(tmp_path: pathlib.Path) -> None:
    _setup(tmp_path)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    _run(tmp_path)
    after = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    assert before == after
