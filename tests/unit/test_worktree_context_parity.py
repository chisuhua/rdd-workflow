"""`_lib/worktree_context_parity.py` — 声明式上下文子树 carry + parity。

AC 来源：`openspec/changes/add-worktree-context-parity-check/proposal.md`（AC-1/2/3/7/8/9/12/13）。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from _lib.worktree_context_parity import (  # noqa: E402
    carry_context_paths,
    main,
    missing_context_files,
    read_context_paths,
    validate_context_paths,
)


def _write_config(root: Path, context_paths) -> None:
    rddf = root / ".rddf"
    rddf.mkdir(parents=True, exist_ok=True)
    if context_paths is None:
        (rddf / "project.yaml").write_text("git:\n  openspec_tracked: false\n", encoding="utf-8")
        return
    lines = ["git:", "  openspec_tracked: false", "  context_paths:"]
    for p in context_paths:
        lines.append(f"    - {json.dumps(p)}")
    (rddf / "project.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _touch(path: Path, content: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


# ── 配置读取（AC-9）────────────────────────────────────────────────────────


def test_read_context_paths_yaml_list(tmp_path):
    _write_config(tmp_path, ["openspec/changes/archive", "docs/legacy"])
    assert read_context_paths(tmp_path) == ["openspec/changes/archive", "docs/legacy"]


def test_read_context_paths_missing_or_empty(tmp_path):
    assert read_context_paths(tmp_path) == []  # no .rddf/project.yaml
    _write_config(tmp_path, None)
    assert read_context_paths(tmp_path) == []
    _write_config(tmp_path, [])
    assert read_context_paths(tmp_path) == []
    (tmp_path / ".rddf" / "project.yaml").write_text("git:\n  context_paths: not-a-list\n", encoding="utf-8")
    assert read_context_paths(tmp_path) == []


# ── 路径校验（AC-8）────────────────────────────────────────────────────────


def test_validate_context_paths_rejects_six_invalid_kinds(tmp_path):
    (tmp_path / "ctx").mkdir()
    _touch(tmp_path / "not-a-dir.txt")
    paths = [
        "",
        "/abs/path",
        "ctx/../escape",
        ".",
        ".rddf/wt/add-x",
        "does-not-exist",
        "not-a-dir.txt",
        "ctx",
    ]
    valid, invalid = validate_context_paths(tmp_path, paths)
    assert valid == ["ctx"]
    reasons = {str(item["raw"]): item["reason"] for item in invalid}
    assert "空项" in reasons[""]
    assert "绝对路径" in reasons["/abs/path"]
    assert ".." in reasons["ctx/../escape"]
    assert "项目根" in reasons["."]
    assert ".rddf/wt" in reasons[".rddf/wt/add-x"]
    assert "不存在" in reasons["does-not-exist"]
    assert "非目录" in reasons["not-a-dir.txt"]
    assert len(invalid) == 7


# ── carry 语义（AC-7 / AC-12 / AC-13 模块层）────────────────────────────────


def test_carry_copies_missing_and_never_overwrites_or_deletes(tmp_path):
    main_root = tmp_path / "main"
    wt_root = tmp_path / "wt"
    _write_config(main_root, ["ctx"])
    _touch(main_root / "ctx" / "a.txt", "new-a")
    _touch(main_root / "ctx" / "sub" / "b.txt", "new-b")
    # worktree already has a DIFFERENT a.txt, and a worktree-only file
    _touch(wt_root / "ctx" / "a.txt", "wt-edited")
    _touch(wt_root / "ctx" / "wt-only.txt", "keep")

    result = carry_context_paths(main_root, wt_root)

    assert "ctx/sub/b.txt" in result["copied"]
    assert "ctx/a.txt" in result["skipped"]
    # differing existing file NOT overwritten
    assert (wt_root / "ctx" / "a.txt").read_text(encoding="utf-8") == "wt-edited"
    # missing file copied
    assert (wt_root / "ctx" / "sub" / "b.txt").read_text(encoding="utf-8") == "new-b"
    # never deletes worktree-only files
    assert (wt_root / "ctx" / "wt-only.txt").is_file()
    # identical existing file is neither copied nor skipped
    carry_context_paths(main_root, wt_root)
    assert "ctx/a.txt" not in carry_context_paths(main_root, wt_root)["copied"]


def test_carry_skips_symlinks_and_empty_dirs(tmp_path):
    main_root = tmp_path / "main"
    wt_root = tmp_path / "wt"
    _write_config(main_root, ["ctx"])
    _touch(main_root / "ctx" / "real.txt", "r")
    (main_root / "ctx" / "empty").mkdir(parents=True)
    (main_root / "ctx" / "link.txt").symlink_to(main_root / "ctx" / "real.txt")

    result = carry_context_paths(main_root, wt_root)

    assert result["copied"] == ["ctx/real.txt"]
    assert not (wt_root / "ctx" / "link.txt").exists()
    assert not (wt_root / "ctx" / "empty").exists()


def test_carry_same_directory_is_noop(tmp_path):
    root = tmp_path / "same"
    _write_config(root, ["ctx"])
    _touch(root / "ctx" / "a.txt", "a")
    result = carry_context_paths(root, root)
    assert result["copied"] == [] and result["skipped"] == []


# ── parity（AC-3 / AC-12）─────────────────────────────────────────────────


def test_missing_context_files_reports_deleted_file_and_symlink_policy(tmp_path):
    main_root = tmp_path / "main"
    wt_root = tmp_path / "wt"
    _write_config(main_root, ["ctx"])
    _touch(main_root / "ctx" / "a.txt", "a")
    _touch(main_root / "ctx" / "b.txt", "b")
    _touch(main_root / "ctx" / "link.txt")
    (main_root / "ctx" / "link.txt").unlink()
    (main_root / "ctx" / "link.txt").symlink_to(main_root / "ctx" / "a.txt")
    carry_context_paths(main_root, wt_root)
    assert missing_context_files(main_root, wt_root) == []
    (wt_root / "ctx" / "b.txt").unlink()
    assert missing_context_files(main_root, wt_root) == ["ctx/b.txt"]


# ── CLI（AC-2 / AC-3 / AC-8 / AC-11）───────────────────────────────────────


def test_cli_no_config_produces_no_output(tmp_path, capsys):
    main_root = tmp_path / "main"
    wt_root = tmp_path / "wt"
    main_root.mkdir()
    wt_root.mkdir()
    assert main(["carry", "--main", str(main_root), "--worktree", str(wt_root)]) == 0
    cap = capsys.readouterr()
    assert cap.out == "" and cap.err == ""


def test_cli_check_exit_codes_and_output(tmp_path, capsys):
    main_root = tmp_path / "main"
    wt_root = tmp_path / "wt"
    _write_config(main_root, ["ctx"])
    _touch(main_root / "ctx" / "a.txt", "a")
    carry_context_paths(main_root, wt_root)
    assert main(["check", "--main", str(main_root), "--worktree", str(wt_root)]) == 0
    cap = capsys.readouterr()
    assert cap.out.strip() == ""
    (wt_root / "ctx" / "a.txt").unlink()
    assert main(["check", "--main", str(main_root), "--worktree", str(wt_root)]) == 1
    cap = capsys.readouterr()
    assert "ctx/a.txt" in cap.out


def test_cli_carry_invalid_entries_named_and_exit_zero(tmp_path, capsys):
    main_root = tmp_path / "main"
    wt_root = tmp_path / "wt"
    (main_root / "ctx").mkdir(parents=True)
    _touch(main_root / "ctx" / "a.txt", "a")
    _write_config(main_root, ["ctx", "/abs/x", "missing-dir"])
    rc = main(["carry", "--main", str(main_root), "--worktree", str(wt_root)])
    assert rc == 0
    err = capsys.readouterr().err
    assert "无效" in err and "invalid" not in err.lower()
    assert "/abs/x" in err and "missing-dir" in err
    assert (wt_root / "ctx" / "a.txt").is_file()


def test_cli_carry_reports_skipped_and_missing_on_stderr(tmp_path, capsys):
    main_root = tmp_path / "main"
    wt_root = tmp_path / "wt"
    _write_config(main_root, ["ctx"])
    _touch(main_root / "ctx" / "a.txt", "main-a")
    _touch(main_root / "ctx" / "b.txt", "b")
    _touch(wt_root / "ctx" / "a.txt", "wt-a")
    rc = main(["carry", "--main", str(main_root), "--worktree", str(wt_root)])
    assert rc == 0
    cap = capsys.readouterr()
    assert cap.out == ""
    assert "P2 上下文 carry" in cap.err and "ctx/a.txt" in cap.err
    assert (wt_root / "ctx" / "b.txt").is_file()

# ── config_schema（AC-9）──────────────────────────────────────────────────


def _clean_env(monkeypatch):
    import os

    for k in list(os.environ):
        if k.startswith("RDDF_"):
            monkeypatch.delenv(k, raising=False)


def test_config_schema_accepts_git_context_paths(tmp_path, monkeypatch):
    _clean_env(monkeypatch)
    import yaml

    from _lib.config import ConfigParser

    rddf = tmp_path / ".rddf"
    rddf.mkdir()
    (rddf / "project.yaml").write_text(
        yaml.dump({"git": {"openspec_tracked": False, "context_paths": ["openspec/changes/archive"]}}),
        encoding="utf-8",
    )
    cfg = ConfigParser(project_root=str(tmp_path)).parse()
    assert cfg["git"]["context_paths"] == ["openspec/changes/archive"]


def test_config_schema_rejects_non_list_context_paths(tmp_path, monkeypatch):
    _clean_env(monkeypatch)
    import yaml

    from _lib.config import ConfigError, ConfigParser

    rddf = tmp_path / ".rddf"
    rddf.mkdir()
    (rddf / "project.yaml").write_text(
        yaml.dump({"git": {"openspec_tracked": False, "context_paths": "openspec/changes/archive"}}),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError):
        ConfigParser(project_root=str(tmp_path)).parse()


# ── 文档同步（AC-14）──────────────────────────────────────────────────────


def test_docs_mention_git_context_paths():
    root = Path(__file__).resolve().parents[2]
    builder = (root / "skills" / "rdd-builder" / "SKILL.md").read_text(encoding="utf-8")
    usage = (root / "USAGE.md").read_text(encoding="utf-8")
    doctor = (root / "skills" / "rdd-doctor" / "SKILL.md").read_text(encoding="utf-8")
    assert "git.context_paths" in builder
    assert "git.context_paths" in usage
    assert "context_paths" in doctor
    assert "子路径排除" in doctor


# ── 单一入口（AC-10）──────────────────────────────────────────────────────


def test_phase2_execute_single_carry_entry_point():
    """Both worktree creation paths go through `_carry_artifacts`; the context
    helper is only invoked there (single entry point)."""
    root = Path(__file__).resolve().parents[2]
    src = (root / "skills" / "rdd-builder" / "scripts" / "phase2_execute.sh").read_text(
        encoding="utf-8"
    )
    assert src.count("\n_carry_worktree_context() {") == 1
    start = src.index("\n_carry_artifacts() {")
    body = src[start:src.index("\n}\n", start)]
    assert "_carry_worktree_context" in body
    # main worktree path + lightweight->worktree fallback both call it
    assert len(re.findall(r"^\s*_carry_artifacts\s*$", src, re.M)) == 2
    assert "RDDF_CONTEXT_CARRY" in src
