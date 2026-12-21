"""Unit tests for the dashboard's "archived but the ledger has no row" divergence.

p3-archive-status-writeback-gap: the ledger sweep is read-only by contract,
so an archived change whose improvement is not terminal and whose ledger has
no row at all would stay invisible. The dashboard reports it as a divergence
warning instead.
"""
import sys
from pathlib import Path

PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
SKILLS_ROOT = "/home/ubuntu/.agents/skills"


def _collect(tmp):
    sys.path.insert(0, PROJECT_ROOT)
    sys.path.insert(0, SKILLS_ROOT)
    from _lib.dashboard import collect

    return collect(str(tmp))


def _seed(tmp_path, *, status: str, ledger_row: bool) -> None:
    (tmp_path / ".rddf/improvements").mkdir(parents=True)
    (tmp_path / "openspec/changes/archive/2026-12-22-demo-change").mkdir(parents=True)
    (tmp_path / ".rddf/improvements/demo-change.md").write_text(
        "---\n"
        "优先级: P1\n"
        f"状态: {status}\n"
        "---\n"
        "# demo-change\n",
        encoding="utf-8",
    )
    row = "| [demo-change](.rddf/improvements/demo-change.md) | P1 | 2026-12-01 | 已批准 |\n"
    (tmp_path / "improvement-approved.md").write_text(
        "## 已批准提案\n\n" + (row if ledger_row else "") + "\n## 已实施\n",
        encoding="utf-8",
    )


def test_archived_without_ledger_row_is_reported(tmp_path):
    """Archived + non-terminal improvement + no ledger row ⇒ one warning."""
    _seed(tmp_path, status="待审查", ledger_row=False)

    data = _collect(tmp_path)

    matches = [
        w for w in data.divergence_warnings
        if "demo-change" in w and "improvement-approved.md has no row" in w
    ]
    assert len(matches) == 1, data.divergence_warnings


def test_archived_with_terminal_status_is_not_reported(tmp_path):
    """A terminal 状态 means the improvement is done ⇒ no warning of that class."""
    _seed(tmp_path, status="✅ **已完成并归档**（2026-12-22 归档）", ledger_row=False)

    data = _collect(tmp_path)

    matches = [
        w for w in data.divergence_warnings
        if "improvement-approved.md has no row" in w
    ]
    assert matches == [], data.divergence_warnings


def test_archived_with_ledger_row_is_not_reported(tmp_path):
    """The ledger knows the improvement ⇒ no warning of that class."""
    _seed(tmp_path, status="待审查", ledger_row=True)

    data = _collect(tmp_path)

    matches = [
        w for w in data.divergence_warnings
        if "improvement-approved.md has no row" in w
    ]
    assert matches == [], data.divergence_warnings
