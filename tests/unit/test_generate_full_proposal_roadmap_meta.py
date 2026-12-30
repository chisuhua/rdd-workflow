"""Unit tests for the canonical P0 generator's roadmap-meta output mode (i16).

AC-8 / AC-12: the canonical P0 path must be able to produce the change's
``roadmap-meta.yaml`` with the **top-level** ``issue_refs`` / ``gh_repo`` keys —
the propagation source is the improvement draft's **frontmatter**, located by the
**improvement name** (not the change name) ⇒ derived-name changes work too.

⚠ 独立文件：``tests/unit/test_generate_full_proposal.py`` 已存在（5 段转换的往返测试），
本文件只覆盖**新增的** ``OUTPUT_MODE=roadmap-meta`` 出口（不与既有文件混写）。
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GEN = REPO_ROOT / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"


def _run(tmp_path: Path, front: str, change_name: str = "c1") -> str:
    impr = tmp_path / "impr.md"
    impr.write_text(
        f"---\n{front}---\n# t\n\n## Why\nx\n\n## What Changes\ny\n", encoding="utf-8"
    )
    env = dict(os.environ)
    env["OUTPUT_MODE"] = "roadmap-meta"
    env["IMPROVEMENTS_PATH"] = str(impr)
    env["CHANGE_NAME"] = change_name
    out = subprocess.run(
        [sys.executable, str(GEN)],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(REPO_ROOT),
    )
    assert out.returncode == 0, out.stderr
    return out.stdout


def test_roadmap_meta_mode_prints_top_level_keys(tmp_path: Path) -> None:
    out = _run(tmp_path, "issue_ref: 16\ngh_repo: acme/fork-repo\n")
    assert out == "issue_refs: [16]\ngh_repo: acme/fork-repo\n"


def test_roadmap_meta_mode_empty_without_issue(tmp_path: Path) -> None:
    out = _run(tmp_path, "")
    assert out == ""


def test_roadmap_meta_mode_uses_improvement_name_not_change_name(tmp_path: Path) -> None:
    """AC-12: 派生名场景 —— 传播源按 **improvement 名**定位（不是 change 名）。"""
    out = _run(tmp_path, "issue_ref: 16\ngh_repo: acme/fork-repo\n", change_name="derived-name")
    assert "issue_refs: [16]" in out


def test_roadmap_meta_mode_skips_malformed_source(tmp_path: Path) -> None:
    """AC-10: 非法来源 ⇒ 空片段（不写键）。"""
    out = _run(tmp_path, "issue_ref: 16\ngh_repo: a/b/c\n")
    assert out == ""
