"""Tests for the CLI dispatcher's RDDF_PROJECT_ROOT handling.

Per fix-cli-dispatcher-env-project-root (AC-1..AC-3):
- non-empty RDDF_PROJECT_ROOT (normalized) wins over cwd / resolve_project_root()
- unset / empty / whitespace env falls back to resolve_project_root()
- the state check and the handler env injection use the SAME resolved value
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from skills._lib.cli import __main__ as cli_main


def _make_project(path: Path) -> Path:
    (path / ".rddf" / "state").mkdir(parents=True, exist_ok=True)
    return path


def test_env_root_wins_over_cwd(tmp_path, monkeypatch, capsys):
    """AC-1: env-provided root is used from a non-project cwd."""
    project = _make_project(tmp_path / "proj")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(project))

    rc = cli_main.main(["guide"])
    out = capsys.readouterr()
    assert rc == 0
    assert "not a rdd-workflow project" not in out.out
    assert os.environ["RDDF_PROJECT_ROOT"] == str(project)


def test_trailing_slash_env_is_normalized_to_the_same_root(tmp_path, monkeypatch, capsys):
    project = _make_project(tmp_path / "proj")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(project) + "/")

    rc = cli_main.main(["guide"])
    out = capsys.readouterr()
    assert rc == 0
    assert "not a rdd-workflow project" not in out.out
    assert os.environ["RDDF_PROJECT_ROOT"] == str(project)


def test_unset_env_falls_back_to_resolve_project_root(tmp_path, monkeypatch):
    project = _make_project(tmp_path / "proj")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.delenv("RDDF_PROJECT_ROOT", raising=False)
    monkeypatch.setattr(cli_main, "resolve_project_root", lambda: str(project))

    rc = cli_main.main(["guide"])
    assert rc == 0
    assert os.environ["RDDF_PROJECT_ROOT"] == str(project)


@pytest.mark.parametrize("raw", ["", "   "])
def test_blank_env_is_treated_as_unset(tmp_path, monkeypatch, raw):
    project = _make_project(tmp_path / "proj")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.setenv("RDDF_PROJECT_ROOT", raw)
    monkeypatch.setattr(cli_main, "resolve_project_root", lambda: str(project))

    rc = cli_main.main(["guide"])
    assert rc == 0
    assert os.environ["RDDF_PROJECT_ROOT"] == str(project)


def test_relative_env_is_converted_to_absolute(monkeypatch, tmp_path):
    project = _make_project(tmp_path / "proj")
    monkeypatch.chdir(project)
    monkeypatch.delenv("RDDF_PROJECT_ROOT", raising=False)
    monkeypatch.setenv("RDDF_PROJECT_ROOT", ".")

    rc = cli_main.main(["guide"])
    assert rc == 0
    assert os.environ["RDDF_PROJECT_ROOT"] == str(project)


def test_tilde_env_is_expanded(tmp_path, monkeypatch):
    home = tmp_path / "home"
    project = _make_project(home / "proj")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RDDF_PROJECT_ROOT", "~/proj")

    rc = cli_main.main(["guide"])
    assert rc == 0
    assert os.environ["RDDF_PROJECT_ROOT"] == str(project)


def test_handler_sees_the_same_env_root(tmp_path, monkeypatch):
    project = _make_project(tmp_path / "proj")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(project))
    seen = {}

    def fake_route(sub, rest):
        seen["sub"] = sub
        seen["env"] = os.environ.get("RDDF_PROJECT_ROOT")
        return 0

    monkeypatch.setattr(cli_main, "route", fake_route)
    assert cli_main.main(["guide"]) == 0
    assert seen["sub"] == "guide"
    assert seen["env"] == str(project)
