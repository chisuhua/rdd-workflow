"""Unit tests for `_lib/spec_length_gate.py` (fix-archive-chain-guardrails AC-6).

The gate reuses `tests/unit/test_spec_requirement_length.py::_very_long_for`
instead of re-implementing the parse — so the fixtures here provide a small
guard module exposing the same surface (`_very_long_for`, `FROZEN_VERY_LONG`).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from _lib import spec_length_gate as gate  # noqa: E402


def _make_project(tmp_path: Path, *, frozen: dict | None = None,
                  very_long: dict | None = None, write_guard: bool = True,
                  spec_body: str | None = None) -> Path:
    root = tmp_path / "proj"
    spec_dir = root / "openspec" / "specs" / "demo"
    spec_dir.mkdir(parents=True)
    body = spec_body if spec_body is not None else ("x" * 501)
    (spec_dir / "spec.md").write_text(
        "# demo Specification\n\n## Purpose\np\n\n## Requirements\n\n"
        "### Requirement: R0\n" + body + "\n\n"
        "#### Scenario: s\n- **WHEN** w\n- **THEN** t\n",
        encoding="utf-8",
    )
    if write_guard:
        guard_dir = root / "tests" / "unit"
        guard_dir.mkdir(parents=True)
        frozen_json = frozen if frozen is not None else {}
        very_long_json = very_long if very_long is not None else {"demo": ["requirements[0]"]}
        (guard_dir / "test_spec_requirement_length.py").write_text(
            "import json, os\n"
            f"FROZEN_VERY_LONG = {frozen_json!r}\n"
            "_VL = " + repr(very_long_json) + "\n"
            "def _very_long_for(specs_dir):\n"
            "    return {k: list(v) for k, v in _VL.items()}\n",
            encoding="utf-8",
        )
    return root


@pytest.fixture
def fake_openspec(monkeypatch):
    monkeypatch.setattr(gate.shutil, "which", lambda name: "/usr/bin/openspec")


def test_names_spec_requirement_and_char_count(tmp_path, capsys, fake_openspec):
    root = _make_project(tmp_path)
    rc = gate.run_spec_length_gate(root)
    out = capsys.readouterr().out
    assert rc == 1
    assert "demo" in out
    assert "requirements[0]" in out
    assert "501" in out
    assert "字符" in out
    assert "FROZEN_VERY_LONG" in out


def test_pass_when_frozen_matches(tmp_path, capsys, fake_openspec):
    root = _make_project(
        tmp_path,
        frozen={"demo": ["requirements[0]"]},
        very_long={"demo": ["requirements[0]"]},
    )
    rc = gate.run_spec_length_gate(root)
    assert rc == 0
    assert capsys.readouterr().out == ""


def test_missing_openspec_cli_is_visible_skip(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(gate.shutil, "which", lambda name: None)
    root = _make_project(tmp_path)
    rc = gate.run_spec_length_gate(root)
    out = capsys.readouterr().out
    assert rc == 2
    assert "跳过" in out
    assert "openspec CLI" in out


def test_non_json_or_failure_is_visible_skip(tmp_path, capsys, fake_openspec):
    root = _make_project(tmp_path)
    guard = root / "tests" / "unit" / "test_spec_requirement_length.py"
    guard.write_text(
        "FROZEN_VERY_LONG = {}\n"
        "def _very_long_for(specs_dir):\n"
        "    raise RuntimeError('stdout 不是 JSON')\n",
        encoding="utf-8",
    )
    rc = gate.run_spec_length_gate(root)
    out = capsys.readouterr().out
    assert rc == 2
    assert "跳过" in out
    assert "非 JSON" in out


def test_missing_guard_module_is_visible_skip(tmp_path, capsys, fake_openspec, monkeypatch):
    root = _make_project(tmp_path, write_guard=False)
    # isolate the package-root fallback (the real repo ships the guard module)
    monkeypatch.setattr(gate, "__file__", str(tmp_path / "pkg" / "_lib" / "spec_length_gate.py"))
    rc = gate.run_spec_length_gate(root)
    out = capsys.readouterr().out
    assert rc == 2
    assert "跳过" in out
    assert "test_spec_requirement_length.py" in out


def test_missing_specs_dir_is_visible_skip(tmp_path, capsys, fake_openspec):
    root = tmp_path / "empty"
    root.mkdir()
    rc = gate.run_spec_length_gate(root)
    out = capsys.readouterr().out
    assert rc == 2
    assert "跳过" in out
    assert "openspec/specs" in out


def test_requirement_text_matches_openspec_length_rule(tmp_path):
    """Fence/标题/metadata 规则：正文 = 逐行 trim 后以 \\n 连接，遇标题即停。"""
    spec = tmp_path / "spec.md"
    spec.write_text(
        "# x\n\n## Requirements\n\n"
        "### Requirement: R0\n"
        "\n"
        "  first line  \n"
        "second line\n"
        "\n"
        "```text\n"
        "# not a heading, inside fence\n"
        "```\n"
        "**Rationale**: meta line is not body\n"
        "\n"
        "#### Scenario: s\n"
        "- **WHEN** w\n"
        "- **THEN** t\n",
        encoding="utf-8",
    )
    texts = gate.requirement_texts(spec)
    assert texts == ["first line\nsecond line"]


def test_utf16_len_matches_js_length():
    assert gate.utf16_len("abc") == 3
    # non-BMP char counts as 2 UTF-16 code units (JS .length)
    assert gate.utf16_len("a\U0001F600") == 3
