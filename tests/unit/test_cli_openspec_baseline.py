"""Unit tests for `rddf openspec baseline` (`_lib/cli/openspec_cmd.py`)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from _lib.cli.openspec_cmd import cmd_openspec  # noqa: E402


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _project(tmp_path: Path, *, promoted: bool) -> Path:
    _write(
        tmp_path / "openspec" / "changes" / "archive" / "2026-01-01-x"
        / "specs" / "foo" / "spec.md",
        "## ADDED Requirements\n",
    )
    (tmp_path / "openspec" / "specs").mkdir(parents=True, exist_ok=True)
    if promoted:
        _write(
            tmp_path / "openspec" / "specs" / "foo" / "spec.md",
            "## Purpose\n\nFoo.\n\n## Requirements\n\n### Requirement: X\n",
        )
    return tmp_path


def test_ok_exits_0_and_prints_scale(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    project = _project(tmp_path, promoted=True)
    assert cmd_openspec(["baseline", "--project-root", str(project)]) == 0
    out = capsys.readouterr().out
    assert "spec baseline OK" in out
    assert "豁免 0 项 / 未豁免缺口 0 项 / 结构问题 0 项" in out


def test_quiet_success_still_prints_scale(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    project = _project(tmp_path, promoted=True)
    assert cmd_openspec(["baseline", "--quiet", "--project-root", str(project)]) == 0
    out = capsys.readouterr().out
    assert "豁免 0 项 / 未豁免缺口 0 项 / 结构问题 0 项" in out
    assert "spec baseline guard" not in out


def test_missing_spec_exits_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    project = _project(tmp_path, promoted=False)
    assert cmd_openspec(["baseline", "--quiet", "--project-root", str(project)]) == 1
    captured = capsys.readouterr()
    assert "未豁免缺口 1 项" in captured.out
    assert "foo" in captured.out
    assert "spec baseline FAILED" in captured.out


def test_structural_problem_exits_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    project = _project(tmp_path, promoted=True)
    _write(
        project / "openspec" / "specs" / "foo" / "spec.md",
        "## Purpose\n\nFoo.\n",
    )
    assert cmd_openspec(["baseline", "--quiet", "--project-root", str(project)]) == 1
    assert "缺 `## Requirements`" in capsys.readouterr().out


def test_missing_specs_dir_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cmd_openspec(["baseline", "--project-root", str(tmp_path)]) == 2
    assert capsys.readouterr().err


def test_bad_config_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    project = _project(tmp_path, promoted=True)
    _write(project / ".rddf" / "project.yaml", "openspec: oops\n")
    assert cmd_openspec(["baseline", "--project-root", str(project)]) == 2
    assert "openspec" in capsys.readouterr().err


def test_uses_rddf_project_root_env(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _project(tmp_path, promoted=True)
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(project))
    assert cmd_openspec(["baseline", "--quiet"]) == 0


def test_help_exits_0_and_lists_both_actions(capsys: pytest.CaptureFixture[str]) -> None:
    assert cmd_openspec(["baseline", "--help"]) == 0
    out = capsys.readouterr().out
    assert "--quiet" in out
    assert "--project-root" in out
    assert "baseline" in out
    assert cmd_openspec(["--help"]) == 0
    top = capsys.readouterr().out
    assert "quota" in top and "baseline" in top


def test_unknown_flag_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cmd_openspec(["baseline", "--bogus"]) == 2
    assert capsys.readouterr().err


def test_missing_project_root_value_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert cmd_openspec(["baseline", "--project-root"]) == 2
    assert capsys.readouterr().err


def test_unknown_subaction_lists_baseline(capsys: pytest.CaptureFixture[str]) -> None:
    assert cmd_openspec(["bogus"]) == 2
    err = capsys.readouterr().err
    assert "baseline" in err and "quota" in err
