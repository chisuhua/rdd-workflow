"""commit-gate 声明的**推导规则**与**非平凡判据**（design D-2 / D-3）。

判据真源：`openspec/changes/add-commit-gate-declaration-bootstrap/proposal.md` 的 AC1/AC2/AC6。
⚠ 生成器 / doctor / `--help` 文案共用 `_lib/commit_gate_declaration.py`（禁第二份枚举）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from _lib.commit_gate_declaration import (  # noqa: E402
    CANDIDATES,
    CTEST_ARGV,
    SHELL_COMMANDS,
    cmake_has_test_evidence,
    derive_verify_commands,
    detect_unresolved_entries,
    is_shell_declaration,
    render_declaration,
    shell_commands_display,
)


def _touch(root: Path, name: str, content: str = "") -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


# ── 推导（候选表 + 仓内证据；只取第一个命中）───────────────────────────────


def test_script_entry_points_are_not_auto_derived(tmp_path):
    """脚本类入口**不推导**：裸调用是否执行验证不可静态判定。

    实测（本仓）：裸 `./test.sh` → rc=0 / 40 行 help / 0 个用例 ⇒ 生成的声明恒绿。
    同型：`"test": "echo ok"`、`test:\n\t@echo no tests`。
    """
    _touch(tmp_path, "test.sh", "#!/bin/sh\nprint_help\n")
    assert derive_verify_commands(tmp_path) is None
    (tmp_path / "test.sh").unlink()

    _touch(tmp_path, "package.json", json.dumps({"scripts": {"test": "echo ok"}}))
    assert derive_verify_commands(tmp_path) is None
    (tmp_path / "package.json").unlink()

    _touch(tmp_path, "Makefile", "test:\n\t@echo no tests\n")
    assert derive_verify_commands(tmp_path) is None


def test_pytest_needs_test_files(tmp_path):
    """零测试件 ⇒ pytest 收集为空（rc=5）⇒ 不推导；有测试件 ⇒ 推导。"""
    _touch(tmp_path, "pyproject.toml", "")
    assert derive_verify_commands(tmp_path) is None
    _touch(tmp_path, "tests/test_core.py", "")
    assert derive_verify_commands(tmp_path) == [["python3", "-m", "pytest"]]


def test_go_needs_test_files(tmp_path):
    """零测试件 ⇒ `go test ./...` 输出 `no test files` 且 rc=0（恒绿）⇒ 不推导。"""
    _touch(tmp_path, "go.mod", "module x\n")
    assert derive_verify_commands(tmp_path) is None
    _touch(tmp_path, "pkg/a_test.go", "")
    assert derive_verify_commands(tmp_path) == [["go", "test", "./..."]]


def test_cargo_needs_test_files(tmp_path):
    """零测试 ⇒ `cargo test` 报 `0 passed` 且 rc=0（恒绿）⇒ 不推导。"""
    _touch(tmp_path, "Cargo.toml", "")
    assert derive_verify_commands(tmp_path) is None
    _touch(tmp_path, "tests/it.rs", "#[test]\nfn t() {}\n")
    assert derive_verify_commands(tmp_path) == [["cargo", "test"]]


@pytest.mark.parametrize("evidence,expected", [
    ("pyproject.toml", ["python3", "-m", "pytest"]),
    ("pytest.ini", ["python3", "-m", "pytest"]),
])
def test_single_file_candidates(tmp_path, evidence, expected):
    _touch(tmp_path, evidence, "")
    _touch(tmp_path, "tests/test_x.py", "")
    assert derive_verify_commands(tmp_path) == [expected]


def test_no_entry_point_is_not_guessed(tmp_path):
    _touch(tmp_path, "README.md", "nothing to run\n")
    assert derive_verify_commands(tmp_path) is None


# ── 非平凡枚举（AC6：禁「之类」）─────────────────────────────────────────


@pytest.mark.parametrize("argv", [["true"], ["echo"], [":"], ["exit", "0"], ["exit 0"]])
def test_single_shell_command_is_shell(argv):
    assert is_shell_declaration([argv]) is True


def test_two_commands_is_not_shell():
    assert is_shell_declaration([["true"], ["echo"]]) is False


def test_real_command_is_not_shell():
    assert is_shell_declaration([["./test.sh"]]) is False
    assert is_shell_declaration([["npm", "test"]]) is False


def test_empty_or_missing_is_not_shell():
    assert is_shell_declaration([]) is False
    assert is_shell_declaration(None) is False


def test_shell_commands_are_the_enumeration():
    """枚举是**单一真源**：`--help` 文案与 doctor 文案都从它渲染。"""
    assert SHELL_COMMANDS == ("true", "echo", ":", "exit 0")
    display = shell_commands_display()
    for cmd in SHELL_COMMANDS:
        assert cmd in display


def test_help_text_renders_the_same_enumeration(capsys):
    """函数面（`cmd_commit_gate(["--help"])`）也必须是同一份枚举。"""
    from _lib.cli.commit_gate_cmd import cmd_commit_gate

    assert cmd_commit_gate(["--help"]) == 0
    out = capsys.readouterr().out
    for cmd in SHELL_COMMANDS:
        assert cmd in out, cmd


def test_registry_help_renders_the_same_enumeration():
    """**用户面**（`rddf commit-gate --help` 走注册表的 help 条目）也必须是同一份枚举。

    ⚠ 这是归档后补的判据：只测函数面会让「用户看到的 --help」漏掉枚举 ⇒ 假绿。
    """
    from _lib.cli import _SUBCOMMAND_DESCRIPTION, list_commands

    assert "commit-gate" in list_commands()
    text = _SUBCOMMAND_DESCRIPTION["commit-gate"]
    for cmd in SHELL_COMMANDS:
        assert cmd in text, (cmd, text)


# --- classify_declared_entry：面 ④ 的判据真源 -------------------------------


@pytest.mark.parametrize(
    "argv,expected",
    [
        # 工具链全量入口 —— 提案要求**零误报**
        (["python3", "-m", "pytest"], "toolchain"),
        (["go", "test", "./..."], "toolchain"),
        (["cargo", "test"], "toolchain"),
        (["ctest", "--test-dir", "build", "--output-on-failure"], "toolchain"),
        # 裸脚本入口 = 单元素脚本路径（是否真的验证不可静态判定）
        (["./test.sh"], "bare_script"),
        (["scripts/verify.sh"], "bare_script"),
        # 显式 argv：作者给了参数，或写了完整的多段命令
        (["./test.sh", "--gates"], "explicit_argv"),
        (["npm", "test"], "explicit_argv"),
        (["make", "test"], "explicit_argv"),
        # 无法归类
        ([], "unknown"),
    ],
)
def test_classify_declared_entry(argv, expected):
    from _lib.commit_gate_declaration import classify_declared_entry

    assert classify_declared_entry(argv, ".") == expected


def test_every_entry_kind_is_reachable():
    """枚举不是装饰 —— 每个 kind 都有能产出它的输入。"""
    from _lib.commit_gate_declaration import ENTRY_KINDS, classify_declared_entry

    produced = {
        classify_declared_entry(argv, ".")
        for argv in ([], ["./test.sh"], ["./test.sh", "--gates"], ["go", "test", "./..."])
    }
    assert produced == set(ENTRY_KINDS), produced


# ── CMake / ctest 候选（AC-1 / AC-2 / AC-10 / AC-13）────────────────────────


def test_cmake_candidate_is_first_and_argv_is_frozen():
    assert CANDIDATES[0].get("requires_cmake_test") is True
    assert CANDIDATES[0]["argv"] == [
        "ctest", "--test-dir", "build", "--output-on-failure"
    ]
    assert list(CTEST_ARGV) == CANDIDATES[0]["argv"]


def test_cmake_only_repo_derives_exact_ctest_argv(tmp_path):
    _touch(tmp_path, "CMakeLists.txt", "cmake_minimum_required(VERSION 3.20)\nadd_test(NAME a COMMAND true)\n")
    assert derive_verify_commands(tmp_path) == [list(CTEST_ARGV)]


def test_mixed_repo_prefers_ctest_over_pyproject(tmp_path):
    _touch(tmp_path, "pyproject.toml", "[project]\nname='x'\n")
    _touch(tmp_path, "tests/test_x.py", "")
    _touch(tmp_path, "CMakeLists.txt", "enable_testing()\nadd_test(NAME a COMMAND true)\n")
    assert derive_verify_commands(tmp_path) == [list(CTEST_ARGV)]


def test_cmake_requires_non_comment_add_test(tmp_path):
    # enable_testing() alone → no evidence
    _touch(tmp_path, "CMakeLists.txt", "cmake_minimum_required(VERSION 3.20)\nenable_testing()\n")
    assert cmake_has_test_evidence(tmp_path) is False
    assert derive_verify_commands(tmp_path) is None
    # add_test( only in a comment → no evidence
    _touch(tmp_path, "CMakeLists.txt", "# add_test(NAME a COMMAND true)\n")
    assert cmake_has_test_evidence(tmp_path) is False
    # empty file
    _touch(tmp_path, "CMakeLists.txt", "")
    assert cmake_has_test_evidence(tmp_path) is False
    # non-UTF-8 unreadable → no evidence, no exception
    (tmp_path / "CMakeLists.txt").write_bytes(b"\xff\xfe add_test(\x80")
    assert cmake_has_test_evidence(tmp_path) is False


def test_cmake_nested_cmakelists_counts(tmp_path):
    _touch(tmp_path, "CMakeLists.txt", "add_subdirectory(tests)\n")
    _touch(tmp_path, "tests/CMakeLists.txt", "add_test(NAME a COMMAND true)\n")
    assert cmake_has_test_evidence(tmp_path) is True
    assert derive_verify_commands(tmp_path) == [list(CTEST_ARGV)]


def test_cmake_skips_git_and_build_dirs(tmp_path):
    _touch(tmp_path, ".git/CMakeLists.txt", "add_test(NAME a COMMAND true)\n")
    _touch(tmp_path, "build/CMakeLists.txt", "add_test(NAME a COMMAND true)\n")
    assert cmake_has_test_evidence(tmp_path) is False
    assert derive_verify_commands(tmp_path) is None


def test_detect_unresolved_cmake_hint(tmp_path):
    _touch(tmp_path, "CMakeLists.txt", "enable_testing()\n")
    hints = detect_unresolved_entries(tmp_path)
    assert any("ctest --test-dir build --output-on-failure（未找到 cmake 测试件）" == h for h in hints), hints
    _touch(tmp_path, "CMakeLists.txt", "add_test(NAME a COMMAND true)\n")
    assert not any("，未找到 cmake" in h or "（未找到 cmake" in h for h in detect_unresolved_entries(tmp_path))


def test_render_declaration_top_level_keys():
    plain = json.loads(render_declaration([["python3", "-m", "pytest"]]))
    assert set(plain) == {"verify_commands"}
    with_to = json.loads(render_declaration([list(CTEST_ARGV)], timeout_ms=300000))
    assert set(with_to) == {"verify_commands", "timeout_ms"}
    assert with_to["timeout_ms"] == 300000
    for forbidden in ("version", "project_type", "notes"):
        assert forbidden not in with_to
    assert render_declaration([["go", "test", "./..."]]) == render_declaration([["go", "test", "./..."]])


# ── CLI 行为（AC-2 / AC-4 / AC-9 / AC-12）─────────────────────────────────


def _run_cli(monkeypatch, root, args):
    from _lib.cli.commit_gate_cmd import cmd_commit_gate

    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(root))
    return cmd_commit_gate(args)


def test_cli_cmake_only_end_to_end(tmp_path, monkeypatch, capsys):
    _touch(tmp_path, "CMakeLists.txt", "enable_testing()\nadd_test(NAME a COMMAND true)\n")
    rc = _run_cli(monkeypatch, tmp_path, ["init"])
    assert rc == 0
    assert (tmp_path / ".rddf" / "commit-gate.json").is_file()
    payload = json.loads((tmp_path / ".rddf" / "commit-gate.json").read_text(encoding="utf-8"))
    assert payload == {"verify_commands": [list(CTEST_ARGV)]}
    out = capsys.readouterr().out
    assert "cmake -B build" in out


def test_cli_timeout_ms_written_and_absent(tmp_path, monkeypatch):
    _touch(tmp_path, "CMakeLists.txt", "add_test(NAME a COMMAND true)\n")
    rc = _run_cli(monkeypatch, tmp_path, ["init", "--timeout-ms", "300000"])
    assert rc == 0
    payload = json.loads((tmp_path / ".rddf" / "commit-gate.json").read_text(encoding="utf-8"))
    assert payload["timeout_ms"] == 300000
    (tmp_path / ".rddf" / "commit-gate.json").unlink()
    rc = _run_cli(monkeypatch, tmp_path, ["init"])
    assert rc == 0
    payload = json.loads((tmp_path / ".rddf" / "commit-gate.json").read_text(encoding="utf-8"))
    assert "timeout_ms" not in payload


@pytest.mark.parametrize("args", [
    ["init", "--timeout-ms", "abc"],
    ["init", "--timeout-ms", "0"],
    ["init", "--timeout-ms", "-5"],
    ["init", "--timeout-ms"],
    ["init", "--timeout-ms=0"],
])
def test_cli_timeout_ms_invalid_is_rc2_and_no_write(tmp_path, monkeypatch, args, capsys):
    _touch(tmp_path, "CMakeLists.txt", "add_test(NAME a COMMAND true)\n")
    rc = _run_cli(monkeypatch, tmp_path, args)
    assert rc == 2
    assert not (tmp_path / ".rddf" / "commit-gate.json").exists()
    assert "--timeout-ms" in capsys.readouterr().err


def test_cli_existing_declaration_untouched_even_with_timeout(tmp_path, monkeypatch, capsys):
    _touch(tmp_path, "CMakeLists.txt", "add_test(NAME a COMMAND true)\n")
    _touch(tmp_path, ".rddf/commit-gate.json", json.dumps({"verify_commands": [list(CTEST_ARGV)]}))
    before = (tmp_path / ".rddf" / "commit-gate.json").read_text(encoding="utf-8")
    rc = _run_cli(monkeypatch, tmp_path, ["init", "--timeout-ms", "300000"])
    assert rc == 0
    assert (tmp_path / ".rddf" / "commit-gate.json").read_text(encoding="utf-8") == before
    assert "未覆盖" in capsys.readouterr().out
    rc = _run_cli(monkeypatch, tmp_path, ["init", "--force", "--timeout-ms", "300000"])
    assert rc == 0
    assert (tmp_path / ".rddf" / "commit-gate.json").read_text(encoding="utf-8") == before
    assert "沿用" in capsys.readouterr().out


def test_cli_cmake_without_add_test_is_rc3(tmp_path, monkeypatch, capsys):
    _touch(tmp_path, "CMakeLists.txt", "enable_testing()\n")
    rc = _run_cli(monkeypatch, tmp_path, ["init"])
    assert rc == 3
    assert not (tmp_path / ".rddf" / "commit-gate.json").exists()
    cap = capsys.readouterr()
    assert "手工模板" in cap.err
    assert "ctest" in cap.err

# ── 文档 / CLI 摘要同步（AC-11）───────────────────────────────────────────


def test_help_text_mentions_ctest_and_timeout_ms(capsys):
    from _lib.cli.commit_gate_cmd import cmd_commit_gate

    assert cmd_commit_gate(["--help"]) == 0
    out = capsys.readouterr().out
    assert "ctest" in out
    assert "--timeout-ms" in out


def test_skill_docs_and_usage_mention_new_faces_and_ctest():
    root = Path(__file__).resolve().parents[2]
    doctor = (root / "skills" / "rdd-doctor" / "SKILL.md").read_text(encoding="utf-8")
    commit_line = next(
        line for line in doctor.splitlines() if line.startswith("| `commit-gate` |")
    )
    assert "五面" in commit_line
    assert "裸脚本入口" in commit_line
    assert "形态不匹配" in commit_line
    assert "三面" not in commit_line
    usage = (root / "USAGE.md").read_text(encoding="utf-8")
    assert "ctest --test-dir build --output-on-failure" in usage
    assert "--timeout-ms" in usage
