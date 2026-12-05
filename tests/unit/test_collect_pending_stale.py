"""Stale improvement statuses must be VISIBLE, and the terminal vocabulary
must have exactly ONE definition point.

Background (fix-rddf-status-terminal-markers): ``collect_pending()`` filtered
archived / approved names **before** classifying their status ⇒ an improvement
whose status line was stale (e.g. still "已批准·待立项" after the change was
archived) disappeared from every view: not pending, not an error, not
anywhere. Four archived entries were invisible that way.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from _lib.dashboard import collect_pending  # noqa: E402
from _lib.dashboard.improvement_status import TERMINAL_MARKERS  # noqa: E402


def _write_improvement(root: Path, name: str, status: str | None = "待讨论",
                       broken: bool = False) -> None:
    imp_dir = root / ".rddf" / "improvements"
    imp_dir.mkdir(parents=True, exist_ok=True)
    if broken:
        body = (
            "---\n"
            "优先级: P2\n"
            "状态: \"未闭合的引号\n"
            "---\n\n"
            f"# {name}\n"
        )
    else:
        lines = ["---", "优先级: P1"]
        if status is not None:
            lines.append(f"状态: {status}")
        lines += ["---", "", f"# {name}", ""]
        body = "\n".join(lines)
    (imp_dir / f"{name}.md").write_text(body, encoding="utf-8")


def _make_project(tmp_path, improvements, *, archived=(), approved=()):
    for name, status in improvements.items():
        broken = isinstance(status, tuple) and status[0] == "broken"
        _write_improvement(tmp_path, name,
                           None if broken else status, broken=broken)
    (tmp_path / "improvement-approved.md").write_text(
        "## 已批准提案\n\n| 提案 | 优先级 | 批准时间 | 批准者 |\n|---|---|---|---|\n"
        + "".join(
            f"| [{name}](improvements/{name}.md) | P1 | 2026-11-27 | x |\n"
            for name in approved
        ),
        encoding="utf-8",
    )
    for name in archived:
        d = tmp_path / "openspec" / "changes" / "archive" / f"2026-11-01-{name}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "tasks.md").write_text("- [x] a\n", encoding="utf-8")
    return tmp_path


# --- AC3: stale status is visible (and still not pending) --------------------


def test_archived_with_stale_status_is_reported_not_hidden(tmp_path):
    _make_project(tmp_path, {"stale-one": "🟢 已批准·待立项"}, archived=["stale-one"])
    snap = collect_pending(str(tmp_path))

    assert [s.name for s in snap.suggestions] == []
    stale = [e for e in snap.errors if "stale status" in e]
    assert len(stale) == 1, snap.errors
    assert "stale-one" in stale[0]


def test_approved_with_stale_status_is_reported(tmp_path):
    _make_project(tmp_path, {"stale-two": "待立项"}, approved=["stale-two"])
    snap = collect_pending(str(tmp_path))

    assert [s.name for s in snap.suggestions] == []
    assert any("stale status" in e and "stale-two" in e for e in snap.errors)


def test_terminal_status_stays_silent(tmp_path):
    """A delivered item is not stale — it is simply not pending."""
    _make_project(tmp_path, {"done-one": "✅ **已归档**（2026-11-27）"},
                  archived=["done-one"])
    snap = collect_pending(str(tmp_path))

    assert [s.name for s in snap.suggestions] == []
    assert not [e for e in snap.errors if "stale status" in e]


def test_registry_token_is_terminal_and_not_pending(tmp_path):
    _make_project(tmp_path, {"landed": "✅ **已落地**（2026-11-27）"})
    snap = collect_pending(str(tmp_path))

    assert [s.name for s in snap.suggestions] == []
    assert not [e for e in snap.errors if "stale status" in e]


def test_merged_token_is_terminal_and_not_pending(tmp_path):
    """A draft merged into another proposal is closed — it is not pending.

    The merge target tracks its own delivery, so the merge itself is terminal
    even when the target has not shipped yet.
    """
    _make_project(tmp_path, {
        "merged-one": "已合并（planner 2026-11-29 → `other-proposal`）",
    })
    snap = collect_pending(str(tmp_path))

    assert [s.name for s in snap.suggestions] == []
    assert not [e for e in snap.errors if "stale status" in e]


def test_real_pending_item_is_still_pending(tmp_path):
    _make_project(tmp_path, {"open-one": "待立项"})
    snap = collect_pending(str(tmp_path))

    assert [s.name for s in snap.suggestions] == ["open-one"]
    assert not snap.errors


# --- AC4: a broken front matter is located at field level --------------------


def test_broken_front_matter_reports_line_and_source(tmp_path):
    _make_project(tmp_path, {"broken-one": ("broken", None)})
    snap = collect_pending(str(tmp_path))

    errors = [e for e in snap.errors if "broken-one" in e]
    assert len(errors) == 1, snap.errors
    message = errors[0]
    assert "invalid YAML front matter" in message
    assert re.search(r"front-matter line \d+", message), message
    assert "状态" in message, message


# --- AC5: one definition point for the vocabulary ----------------------------


def test_help_renders_every_terminal_marker(capsys):
    from _lib.cli.status_cmd import cmd_status

    assert cmd_status(["--help"]) == 0
    out = capsys.readouterr().out
    for marker, _label in TERMINAL_MARKERS:
        assert marker in out, marker


#: The distinctive Chinese tokens — a copy of the vocabulary table would
#: necessarily contain them (the English ones are ordinary words elsewhere).
_DISTINCTIVE_MARKERS = ("已落地", "已拆分", "已取代", "已合并")


def test_vocabulary_has_no_second_definition_point():
    """No second module may spell the vocabulary out again.

    Two shapes are forbidden: a copy of the table (⇒ the distinctive Chinese
    tokens appear twice) and a second table constant (⇒ another
    ``*TERMINAL*MARKER*`` name).
    """
    lib_root = Path(PROJECT_ROOT) / "_lib"
    offenders = []
    for path in lib_root.rglob("*.py"):
        if path.name == "improvement_status.py":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for marker in _DISTINCTIVE_MARKERS:
            if f'"{marker}"' in text or f"'{marker}'" in text:
                offenders.append(f"{path.relative_to(PROJECT_ROOT)}: token {marker}")
        for m in re.finditer(r"^([A-Z_]*TERMINAL[A-Z_]*MARKER[A-Z_]*)\s*[:=]", text, re.M):
            offenders.append(f"{path.relative_to(PROJECT_ROOT)}: constant {m.group(1)}")
    assert offenders == [], offenders


# --- AC3 (end-to-end): `rddf status` shows the stale entry -------------------


def test_status_view_shows_the_stale_entry(tmp_path, capsys, monkeypatch):
    from _lib.cli.status_cmd import cmd_status

    _make_project(tmp_path, {"stale-three": "🟢 已批准·待立项"}, archived=["stale-three"])
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))

    assert cmd_status([]) == 0
    out = capsys.readouterr().out
    assert "stale-three" in out
    assert "stale status" in out


# --- missing status: a field that was never written is NOT a stale line -----


def test_archived_without_status_field_is_reported_as_missing_status(tmp_path):
    """No `状态` field ⇒ "missing status", not "stale status".

    A stale line is a line that says something untrue; a missing field has
    no line at all. Reporting both under one label misnamed the dominant
    case and left a bulk remediation script unable to tell them apart.
    """
    _make_project(tmp_path, {"no-status": None}, archived=["no-status"])
    snap = collect_pending(str(tmp_path))

    assert [s.name for s in snap.suggestions] == []
    missing = [e for e in snap.errors if "missing status" in e]
    assert len(missing) == 1, snap.errors
    assert "no-status" in missing[0]
    # The stale class must not absorb it.
    assert not [e for e in snap.errors if "stale status" in e]


def test_approved_without_status_field_is_reported_as_missing_status(tmp_path):
    _make_project(tmp_path, {"no-status-two": None}, approved=["no-status-two"])
    snap = collect_pending(str(tmp_path))

    assert [s.name for s in snap.suggestions] == []
    assert any("missing status" in e and "no-status-two" in e for e in snap.errors)
    assert not [e for e in snap.errors if "stale status" in e]


def test_blank_status_value_counts_as_missing(tmp_path):
    """`状态:` with an empty value is a missing field, not an empty stale line."""
    imp_dir = tmp_path / ".rddf" / "improvements"
    imp_dir.mkdir(parents=True, exist_ok=True)
    (imp_dir / "blank-status.md").write_text(
        "---\n优先级: P1\n状态:\n---\n\n# blank-status\n", encoding="utf-8"
    )
    d = tmp_path / "openspec" / "changes" / "archive" / "2026-11-01-blank-status"
    d.mkdir(parents=True, exist_ok=True)
    (d / "tasks.md").write_text("- [x] a\n", encoding="utf-8")

    snap = collect_pending(str(tmp_path))

    assert any("missing status" in e and "blank-status" in e for e in snap.errors)
    assert not [e for e in snap.errors if "stale status" in e]


def test_pending_improvement_without_status_is_not_an_error(tmp_path):
    """Not archived / not approved ⇒ "待讨论" pending row, no diagnostic."""
    _make_project(tmp_path, {"fresh": None})
    snap = collect_pending(str(tmp_path))

    assert [s.name for s in snap.suggestions] == ["fresh"]
    assert snap.suggestions[0].status == "待讨论"
    assert not snap.errors


def test_status_view_labels_the_two_classes_apart(tmp_path, monkeypatch, capsys):
    """`rddf status` must let a remediation script tell the classes apart."""
    from _lib.cli.status_cmd import cmd_status

    _make_project(tmp_path, {"stale-four": "🟢 已批准·待立项",
                              "no-status-four": None},
                  archived=["stale-four", "no-status-four"])
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))

    assert cmd_status([]) == 0
    out = capsys.readouterr().out
    assert "no-status-four: missing status" in out
    assert "stale-four: stale status" in out
    assert "missing status" in out.split("stale status lines")[0]


# --- the STRUCTURED form (the shared verdict for doctor + migrate) ----------


def test_structured_diagnostics_carry_kind_and_delivery_facts(tmp_path):
    """`status_diagnostics` is the machine-readable twin of the error strings.

    The doctor category and `rddf migrate-improvement-status` both read it
    ⇒ the finding and the fix cannot drift apart.
    """
    _make_project(tmp_path, {"stale-five": "🟢 已批准·待立项",
                              "no-status-five": None},
                  archived=["stale-five", "no-status-five"])
    snap = collect_pending(str(tmp_path))

    by_name = {d.name: d for d in snap.status_diagnostics}
    assert set(by_name) == {"stale-five", "no-status-five"}
    assert by_name["stale-five"].kind == "stale"
    assert by_name["no-status-five"].kind == "missing"
    # archived ⇒ delivered (a terminal marker may be written)
    assert by_name["stale-five"].delivered is True
    assert by_name["stale-five"].source == "archived"
    assert by_name["stale-five"].date == "2026-11-01"
    # the rendered message equals the string in `errors`
    assert by_name["stale-five"].message in snap.errors


def test_approved_but_not_implemented_is_not_delivered(tmp_path):
    """An approved proposal awaiting implementation is NOT delivered.

    Writing a terminal marker for it would state a falsehood ⇒ the
    structured diagnostic must say `delivered=False`.
    """
    _make_project(tmp_path, {"approved-not-done": None}, approved=["approved-not-done"])
    snap = collect_pending(str(tmp_path))

    diag = [d for d in snap.status_diagnostics if d.name == "approved-not-done"]
    assert len(diag) == 1, snap.errors
    assert diag[0].delivered is False
    assert diag[0].source == "approved"


# --- approved-but-not-implemented: an approval marker is CONSISTENT ----------
#
# `fix-rddf-status-terminal-markers` requires an *archived or approved* entry
# whose status line is stale to stay visible. "Stale" means the line says
# something untrue. For an approved-but-not-implemented proposal, a status
# line that records the approval ("已批准…" / "approved…") — or the stage the
# approval put it in ("已立项…") — is exactly true, so it must NOT be
# reported. The previous rule demanded a *terminal* marker, which no honest
# approval status can carry (and `rddf migrate-improvement-status` refuses to
# invent one because `delivered=False`).


def test_approved_with_approval_status_is_not_reported(tmp_path):
    _make_project(
        tmp_path,
        {"approved-ok": "已批准（2026-12-05 · metis P0 闭合复审通过）"},
        approved=["approved-ok"],
    )
    snap = collect_pending(str(tmp_path))

    assert not snap.errors, snap.errors
    assert [s.name for s in snap.suggestions] == []


def test_approved_with_english_approval_status_is_not_reported(tmp_path):
    _make_project(tmp_path, {"approved-en": "approved (2026-12-05)"},
                  approved=["approved-en"])
    snap = collect_pending(str(tmp_path))

    assert not snap.errors, snap.errors


def test_approved_with_planned_status_is_consistent(tmp_path):
    """`已立项` is the stage the approval put the proposal in — also true."""
    _make_project(tmp_path, {"approved-plan": "已立项（2026-12-05）"},
                  approved=["approved-plan"])
    snap = collect_pending(str(tmp_path))

    assert not snap.errors, snap.errors


def test_approved_with_unrelated_status_is_still_reported(tmp_path):
    """Only the approval wording is consistent; anything else is still stale."""
    _make_project(tmp_path, {"approved-stale": "🟢 待讨论"},
                  approved=["approved-stale"])
    snap = collect_pending(str(tmp_path))

    assert any("stale status" in e and "approved-stale" in e for e in snap.errors)

