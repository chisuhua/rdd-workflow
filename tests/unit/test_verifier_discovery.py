"""`_lib/verifier/discovery.py` 在 worktree 模式下的 eligibility。

判据来源：improvement `fix-worktree-task-authority-readside` 的 AC-1（用户面：
队列里必须出现该 change）与 AC-2（区分度：worktree 计数 ≠ 主仓副本计数）。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _lib.verifier.discovery import discover_eligible  # noqa: E402


def _git(*args: str, cwd: Path) -> None:
    subprocess.run(
        ["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", *args],
        check=True,
        capture_output=True,
    )


def _write_iteration(root: Path, changes: list[dict]) -> None:
    state = root / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    (state / "iteration.json").write_text(
        json.dumps({"version": 1, "changes": changes}), encoding="utf-8"
    )


def _worktree_fixture(tmp_path: Path) -> tuple[Path, Path]:
    """主仓的 tasks.md = 0/8（carry 旧副本）；worktree 的 = 8/8（被实施的那一份）。"""
    main = tmp_path / "main"
    main.mkdir()
    _git("init", "-q", ".", cwd=main)
    _git("commit", "-q", "--allow-empty", "-m", "init", cwd=main)
    wt = tmp_path / "wt"
    _git("worktree", "add", "-q", "-b", "openspec/c1", str(wt), cwd=main)

    for base in (main, wt):
        d = base / "openspec" / "changes" / "c1"
        d.mkdir(parents=True)
        (d / "proposal.md").write_text("# proposal\n", encoding="utf-8")

    main_tasks = main / "openspec" / "changes" / "c1" / "tasks.md"
    main_tasks.write_text("".join(f"- [ ] t{i}\n" for i in range(8)), encoding="utf-8")
    wt_tasks = wt / "openspec" / "changes" / "c1" / "tasks.md"
    wt_tasks.write_text("".join(f"- [x] t{i}\n" for i in range(8)), encoding="utf-8")

    _write_iteration(main, [{"name": "c1", "status": "in_worktree"}])
    return main, wt


def test_eligible_uses_the_worktree_copy_not_the_stale_main_copy(tmp_path):
    """AC-1：worktree 8/8 + 主仓 0/8 ⇒ 该 change **必须**出现在 eligible 列表里。"""
    main, _ = _worktree_fixture(tmp_path)
    assert discover_eligible(main) == ["c1"]


def test_the_main_copy_count_is_not_what_decides(tmp_path):
    """AC-2（区分度）：主仓副本 0/8 不得成为判据 —— 断言两侧计数确实不同。"""
    main, wt = _worktree_fixture(tmp_path)
    main_body = (main / "openspec" / "changes" / "c1" / "tasks.md").read_text()
    wt_body = (wt / "openspec" / "changes" / "c1" / "tasks.md").read_text()
    assert main_body.count("- [ ]") == 8 and "- [x]" not in main_body
    assert wt_body.count("- [x]") == 8 and "- [ ]" not in wt_body
    assert discover_eligible(main) == ["c1"]


def test_a_worktree_only_change_is_still_eligible(tmp_path):
    """主仓副本被删（只剩 worktree 的实施副本）⇒ 该 change 仍必须进队列。

    扫描根若只看主仓，这个**已完成**的 change 会静默消失（空队列 = 没有待
    验证的 change），归档门随后拿不到 verdict 缓存。
    """
    main, _ = _worktree_fixture(tmp_path)
    shutil.rmtree(main / "openspec" / "changes" / "c1")
    assert discover_eligible(main) == ["c1"]


def test_no_worktree_keeps_the_old_behaviour(tmp_path):
    """AC-5：无 worktree ⇒ 读主仓（现状不变）。"""
    root = tmp_path / "plain"
    d = root / "openspec" / "changes" / "c1"
    d.mkdir(parents=True)
    (d / "tasks.md").write_text("- [x] a\n- [x] b\n", encoding="utf-8")
    _write_iteration(root, [{"name": "c1", "status": "in_worktree"}])
    assert discover_eligible(root) == ["c1"]
