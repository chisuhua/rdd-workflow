"""`rddf sessions` 用法/分发路径的 CLI 级测试（help / 缺参 / 未知子命令）。"""
from __future__ import annotations


def test_help_prints_usage_and_returns_zero(capsys):
    from _lib.cli.sessions_cmd import cmd_sessions

    rc = cmd_sessions(["--help"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "usage: rddf sessions" in out


def test_show_missing_id_is_usage_error(capsys):
    from _lib.cli.sessions_cmd import cmd_sessions

    rc = cmd_sessions(["show"])
    err = capsys.readouterr().err
    assert rc == 2
    assert "missing <id> argument" in err


def test_unknown_subcommand_is_usage_error(capsys):
    from _lib.cli.sessions_cmd import cmd_sessions

    rc = cmd_sessions(["bogus"])
    err = capsys.readouterr().err
    assert rc == 2
    assert "unknown sub-command" in err
