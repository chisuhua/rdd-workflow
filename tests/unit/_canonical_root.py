"""测试侧 canonical root 派生器（**独立实现** —— 不得 import 被测实现，否则自证）。

按 ADR-0033 的三分支：submodule ⇒ 自身根；主仓 / linked worktree ⇒ 主仓根；非 git ⇒ 起始目录。
实现刻意不复用 `_lib/worktree.sh::main_repo_root()` 或任何被测 resolver。
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path


def _git(start_dir: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(start_dir), *args], capture_output=True, text=True, timeout=10
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def canonical_root(start_dir: Path | str) -> Path:
    """canonical root（realpath 归一）。

    - submodule（`--show-superproject-working-tree` 非空）⇒ 自身工作树根
    - 主仓 / linked worktree ⇒ 主仓根（`--git-common-dir` 三分支）
    - 非 git 目录 ⇒ 起始目录
    """
    start = Path(start_dir)
    if _git(start, "rev-parse", "--show-superproject-working-tree"):
        toplevel = _git(start, "rev-parse", "--show-toplevel")
        return Path(os.path.realpath(toplevel or start))
    common = _git(start, "rev-parse", "--git-common-dir")
    if not common:
        return Path(os.path.realpath(start))
    common_path = Path(common)
    if not common_path.is_absolute():
        common_path = start / common_path
    text = str(common_path)
    if text.endswith("/.git"):
        root = common_path.parent
    elif "/.git/worktrees/" in text:
        root = common_path.parent.parent
    else:
        root = common_path.parent
    return Path(os.path.realpath(root))
