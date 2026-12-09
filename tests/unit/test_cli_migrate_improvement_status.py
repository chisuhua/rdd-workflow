"""`rddf migrate-improvement-status` — the write side of the status diagnostic.

The command must:
  * stay READ-ONLY by default (report the plan, touch nothing);
  * derive the terminal marker from on-disk facts (archive dir name /
    ledger completion time) — never invent a date;
  * PRESERVE an existing status line (terminal marker first, old text kept);
  * SKIP approved-but-not-implemented proposals (not delivered ⇒ a terminal
    marker would state a falsehood);
  * handle a front matter with a NESTED mapping (the insertion point must
    be a TOP-LEVEL key, otherwise the mapping is split and YAML breaks);
  * be idempotent (a second run finds nothing to do).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from _lib.cli.migrate_improvement_status_cmd import (  # noqa: E402
    cmd_migrate_improvement_status,
)


def _improvement(root: Path, name: str, status: str | None = None,
                 extra: str = "") -> None:
    imp_dir = root / ".rddf" / "improvements"
    imp_dir.mkdir(parents=True, exist_ok=True)
    lines = ["---", "优先级: P1"]
    if status is not None:
        lines.append(f"状态: {status}")
    if extra:
        lines.extend(extra.split("\n"))
    lines += ["---", "", f"# {name}", ""]
    (imp_dir / f"{name}.md").write_text("\n".join(lines), encoding="utf-8")


def _archive(root: Path, name: str, date: str) -> None:
    d = root / "openspec" / "changes" / "archive" / f"{date}-{name}"
    d.mkdir(parents=True, exist_ok=True)


def _ledger(root: Path, implemented: tuple[str, ...] = (),
            approved: tuple[str, ...] = ()) -> None:
    rows = "".join(
        f"| [{n}](improvements/{n}.md) | P1 | 2026-05-06 | 已实施 |\n"
        for n in implemented
    )
    approved_rows = "".join(
        f"| [{n}](improvements/{n}.md) | P1 | 2026-05-06 | x |\n"
        for n in approved
    )
    (root / "improvement-approved.md").write_text(
        "## 已批准提案\n\n| 提案 | 优先级 | 批准时间 | 批准者 |\n|---|---|---|---|\n"
        + approved_rows
        + "\n## 已实施\n\n| 提案 | 优先级 | 完成时间 | 状态 |\n|---|---|---|---|\n"
        + rows,
        encoding="utf-8",
    )


def _run(tmp_path, monkeypatch, capsys, args):
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    rc = cmd_migrate_improvement_status(args)
    return rc, capsys.readouterr().out


# --- read-only by default ----------------------------------------------------


def test_report_mode_changes_nothing(tmp_path, monkeypatch, capsys):
    _improvement(tmp_path, "one")
    _archive(tmp_path, "one", "2026-02-03")
    _ledger(tmp_path)
    before = (tmp_path / ".rddf" / "improvements" / "one.md").read_text(encoding="utf-8")

    rc, out = _run(tmp_path, monkeypatch, capsys, [])

    assert rc == 0
    assert "report only" in out
    assert "one" in out
    after = (tmp_path / ".rddf" / "improvements" / "one.md").read_text(encoding="utf-8")
    assert before == after, "report mode must not touch the filesystem"


def test_apply_writes_the_terminal_marker(tmp_path, monkeypatch, capsys):
    _improvement(tmp_path, "one")
    _archive(tmp_path, "one", "2026-02-03")
    _ledger(tmp_path)

    rc, out = _run(tmp_path, monkeypatch, capsys, ["--apply"])

    assert rc == 0
    text = (tmp_path / ".rddf" / "improvements" / "one.md").read_text(encoding="utf-8")
    assert '状态: "✅ **已完成并归档**（2026-02-03 归档）"' in text


def test_apply_uses_the_ledger_date_when_there_is_no_archive_dir(tmp_path, monkeypatch, capsys):
    _improvement(tmp_path, "two")
    _ledger(tmp_path, implemented=("two",))

    rc, _out = _run(tmp_path, monkeypatch, capsys, ["--apply"])

    assert rc == 0
    text = (tmp_path / ".rddf" / "improvements" / "two.md").read_text(encoding="utf-8")
    assert '状态: "✅ **已实施**（2026-05-06 完成）"' in text


# --- the old status line is preserved ---------------------------------------


def test_apply_preserves_the_previous_status_text(tmp_path, monkeypatch, capsys):
    _improvement(tmp_path, "one", status="已批准 (2026-01-01)")
    _archive(tmp_path, "one", "2026-02-03")
    _ledger(tmp_path)

    rc, _out = _run(tmp_path, monkeypatch, capsys, ["--apply"])

    assert rc == 0
    text = (tmp_path / ".rddf" / "improvements" / "one.md").read_text(encoding="utf-8")
    assert "已完成并归档" in text
    assert "原记录：已批准 (2026-01-01)" in text


# --- not delivered ⇒ untouched -----------------------------------------------


def test_approved_but_not_implemented_is_skipped(tmp_path, monkeypatch, capsys):
    _improvement(tmp_path, "one")
    _ledger(tmp_path, approved=("one",))
    before = (tmp_path / ".rddf" / "improvements" / "one.md").read_text(encoding="utf-8")

    rc, out = _run(tmp_path, monkeypatch, capsys, ["--apply"])

    assert rc == 0
    after = (tmp_path / ".rddf" / "improvements" / "one.md").read_text(encoding="utf-8")
    assert before == after, "an approved-but-not-implemented proposal is not delivered"
    assert "skipped" in out


def test_pending_improvement_is_untouched(tmp_path, monkeypatch, capsys):
    _improvement(tmp_path, "fresh")
    _ledger(tmp_path)
    before = (tmp_path / ".rddf" / "improvements" / "fresh.md").read_text(encoding="utf-8")

    rc, _out = _run(tmp_path, monkeypatch, capsys, ["--apply"])

    assert rc == 0
    after = (tmp_path / ".rddf" / "improvements" / "fresh.md").read_text(encoding="utf-8")
    assert before == after


# --- nested front matter -----------------------------------------------------


def test_nested_front_matter_stays_valid_yaml(tmp_path, monkeypatch, capsys):
    """The insertion point must be a TOP-LEVEL key.

    A front matter may carry a nested mapping (``roadmap_ref:`` with
    indented children).  Inserting after an indented key splits that
    mapping and the YAML no longer parses ⇒ the file loses its whole
    metadata set (the very failure the doctor category reports).
    """
    import yaml

    _improvement(
        tmp_path, "nested",
        extra="roadmap_ref:\n  project_id: x\n  phase: phase-3",
    )
    _archive(tmp_path, "nested", "2026-02-03")
    _ledger(tmp_path)

    rc, _out = _run(tmp_path, monkeypatch, capsys, ["--apply"])

    assert rc == 0
    text = (tmp_path / ".rddf" / "improvements" / "nested.md").read_text(encoding="utf-8")
    meta = yaml.safe_load(text[4:text.find("\n---", 4)])
    assert isinstance(meta, dict), "front matter must still parse as a mapping"
    assert meta["roadmap_ref"]["phase"] == "phase-3"
    assert "已实施" in meta["状态"] or "已完成并归档" in meta["状态"]


# --- idempotency -------------------------------------------------------------


def test_second_run_finds_nothing_to_do(tmp_path, monkeypatch, capsys):
    _improvement(tmp_path, "one")
    _archive(tmp_path, "one", "2026-02-03")
    _ledger(tmp_path)

    assert _run(tmp_path, monkeypatch, capsys, ["--apply"])[0] == 0
    rc, out = _run(tmp_path, monkeypatch, capsys, ["--apply"])

    assert rc == 0
    assert "nothing to do" in out


# --- json output -------------------------------------------------------------


def test_json_output_is_machine_readable(tmp_path, monkeypatch, capsys):
    _improvement(tmp_path, "one")
    _archive(tmp_path, "one", "2026-02-03")
    _ledger(tmp_path)

    rc, out = _run(tmp_path, monkeypatch, capsys, ["--json"])

    assert rc == 0
    data = json.loads(out)
    assert data["apply"] is False
    assert [p["name"] for p in data["planned"]] == ["one"]
    assert data["planned"][0]["date"] == "2026-02-03"


# --- arg handling ------------------------------------------------------------


def test_unknown_argument_is_rejected(tmp_path, monkeypatch, capsys):
    rc, _out = _run(tmp_path, monkeypatch, capsys, ["--nope"])
    assert rc == 2


def test_help_exits_zero(tmp_path, monkeypatch, capsys):
    rc, out = _run(tmp_path, monkeypatch, capsys, ["--help"])
    assert rc == 0
    assert "--apply" in out


# --- per-name entry point (used by the rdd-quick closeout, ADR-0067) ---------


def test_apply_terminal_status_writes_one_file_and_ignores_the_rest(tmp_path):
    from _lib.cli.migrate_improvement_status_cmd import apply_terminal_status

    _improvement(tmp_path, "target", status="待审查")
    _improvement(tmp_path, "bystander", status="待审查")

    assert apply_terminal_status(
        str(tmp_path), "target", source="archived", date="2026-12-09"
    ) == "written"

    target = (tmp_path / ".rddf/improvements/target.md").read_text(encoding="utf-8")
    bystander = (tmp_path / ".rddf/improvements/bystander.md").read_text(encoding="utf-8")
    assert "✅ **已完成并归档**（2026-12-09 归档）" in target
    assert "原记录：待审查" in target
    assert "✅" not in bystander, "the per-name entry point must not sweep other files"


def test_apply_terminal_status_missing_file_is_absent_not_an_error(tmp_path):
    from _lib.cli.migrate_improvement_status_cmd import apply_terminal_status

    assert apply_terminal_status(
        str(tmp_path), "nope", source="archived", date="2026-12-09"
    ) == "absent"


def test_apply_terminal_status_is_idempotent(tmp_path):
    from _lib.cli.migrate_improvement_status_cmd import apply_terminal_status

    _improvement(tmp_path, "target", status="待审查")
    assert apply_terminal_status(
        str(tmp_path), "target", source="archived", date="2026-12-09"
    ) == "written"
    assert apply_terminal_status(
        str(tmp_path), "target", source="archived", date="2026-12-09"
    ) == "already"


def test_apply_terminal_status_collapses_a_multi_line_status_scalar(tmp_path):
    """A plain YAML scalar may continue on indented lines.

    Replacing only the first physical line used to leave the continuation
    dangling (`  阻塞已解）`) and corrupt the front matter — the file then
    failed verification with an empty reason.
    """
    import yaml

    from _lib.cli.migrate_improvement_status_cmd import apply_terminal_status

    (tmp_path / ".rddf/improvements").mkdir(parents=True)
    (tmp_path / ".rddf/improvements/target.md").write_text(
        "---\n"
        "优先级: P1\n"
        "状态: 待审查（2026-12-08 · builder 起草\n"
        "  阻塞已解）\n"
        "主题: 多方对称\n"
        "---\n\n# target\n",
        encoding="utf-8",
    )

    assert apply_terminal_status(
        str(tmp_path), "target", source="archived", date="2026-12-09"
    ) == "written"

    text = (tmp_path / ".rddf/improvements/target.md").read_text(encoding="utf-8")
    meta = yaml.safe_load(text[4:text.find("\n---", 4)])
    assert meta["主题"] == "多方对称"
    assert meta["状态"].startswith("✅ **已完成并归档**（2026-12-09 归档）")
    assert "阻塞已解" in meta["状态"], "the old text must survive in 原记录"
    assert "  阻塞已解）" not in text, "the continuation line must be gone"
