"""Doctor category ``improvement-status`` — read-only findings.

The category is the READ side of the same verdict the write side
(``rddf migrate-improvement-status``) acts on: both read
``collect_pending().status_diagnostics`` ⇒ the finding and the fix can
never drift apart.
"""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
_SCRIPTS = Path(PROJECT_ROOT) / "skills" / "rdd-doctor" / "scripts"
if _SCRIPTS not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from checks.improvement_status_check import run  # noqa: E402


def _improvement(root: Path, name: str, status: str | None = None) -> None:
    imp_dir = root / ".rddf" / "improvements"
    imp_dir.mkdir(parents=True, exist_ok=True)
    lines = ["---", "优先级: P1"]
    if status is not None:
        lines.append(f"状态: {status}")
    lines += ["---", "", f"# {name}", ""]
    (imp_dir / f"{name}.md").write_text("\n".join(lines), encoding="utf-8")


def _archive(root: Path, name: str, date: str) -> None:
    d = root / "openspec" / "changes" / "archive" / f"{date}-{name}"
    d.mkdir(parents=True, exist_ok=True)


def _ledger(root: Path, implemented: tuple[str, ...] = ()) -> None:
    rows = "".join(
        f"| [{n}](improvements/{n}.md) | P1 | 2026-05-06 | 已实施 |\n"
        for n in implemented
    )
    (root / "improvement-approved.md").write_text(
        "## 已批准提案\n\n| 提案 | 优先级 | 批准时间 | 批准者 |\n|---|---|---|---|\n"
        "\n## 已实施\n\n| 提案 | 优先级 | 完成时间 | 状态 |\n|---|---|---|---|\n"
        + rows,
        encoding="utf-8",
    )


def test_missing_status_is_reported(tmp_path):
    _improvement(tmp_path, "no-status")
    _archive(tmp_path, "no-status", "2026-02-03")
    _ledger(tmp_path)

    findings = run(tmp_path)

    assert len(findings) == 1, findings
    f = findings[0]
    assert f.category == "improvement-status"
    assert "no-status" in f.snippet
    assert "no 状态 field" in f.snippet
    assert "2026-02-03" in f.snippet
    assert "migrate-improvement-status --apply" in f.fix_hint


def test_stale_status_is_reported(tmp_path):
    _improvement(tmp_path, "stale-one", status="已批准 (2026-01-01)")
    _archive(tmp_path, "stale-one", "2026-02-03")
    _ledger(tmp_path)

    findings = run(tmp_path)

    assert len(findings) == 1, findings
    assert "stale-one" in findings[0].snippet
    assert "not a terminal marker" in findings[0].snippet


def test_terminal_status_is_silent(tmp_path):
    _improvement(tmp_path, "done-one", status="✅ **已归档**（2026-01-01 归档）")
    _archive(tmp_path, "done-one", "2026-02-03")
    _ledger(tmp_path)

    assert run(tmp_path) == []


def test_pending_improvement_is_silent(tmp_path):
    _improvement(tmp_path, "fresh", status="待立项")
    _ledger(tmp_path)

    assert run(tmp_path) == []


def test_check_is_read_only(tmp_path):
    """The category must never write — the fix side is a separate command."""
    _improvement(tmp_path, "no-status")
    _archive(tmp_path, "no-status", "2026-02-03")
    _ledger(tmp_path)
    path = tmp_path / ".rddf" / "improvements" / "no-status.md"
    before = path.read_text(encoding="utf-8")

    run(tmp_path)

    assert path.read_text(encoding="utf-8") == before
