"""Unit tests for _lib/issue_refs.py (i16: frontmatter → top-level roadmap-meta keys).

Contract under test (design D-A / D-B):
- **frontmatter only** —— the body's ``**issue_ref**`` / ``**gh_repo**`` never count;
- the two keys are written **together or not at all**;
- any malformed form ⇒ **no keys at all** (never ``issue_refs: []``, never the default repo).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from _lib.issue_refs import issue_refs_fragment, read_issue_frontmatter  # noqa: E402


def _draft(tmp_path: Path, front: str, body: str = "# t\n") -> Path:
    p = tmp_path / "impr.md"
    p.write_text(f"---\n{front}---\n{body}", encoding="utf-8")
    return p


def test_reads_frontmatter_pair(tmp_path: Path) -> None:
    p = _draft(tmp_path, "issue_ref: 16\ngh_repo: acme/fork-repo\n")
    assert read_issue_frontmatter(p) == (16, "acme/fork-repo")


def test_fragment_is_unindented_top_level_and_paired(tmp_path: Path) -> None:
    p = _draft(tmp_path, "issue_ref: 16\ngh_repo: acme/fork-repo\n")
    frag = issue_refs_fragment(p)
    assert frag == "issue_refs: [16]\ngh_repo: acme/fork-repo\n"
    # 未缩进 ⇒ 顶层键（与 roadmap: 块平级）—— _lib/close_issues.py 读的就是这里
    assert all(not ln.startswith((" ", "\t")) for ln in frag.splitlines())


@pytest.mark.parametrize(
    "front",
    [
        "",                                        # 两个键都缺
        "issue_ref: 16\n",                         # 缺 gh_repo ⇒ 不成对
        "gh_repo: acme/fork-repo\n",               # 缺 issue_ref ⇒ 不成对
        'issue_ref: "16"\ngh_repo: acme/fork-repo\n',   # 带引号
        "issue_ref: 0\ngh_repo: acme/fork-repo\n",       # 为 0
        "issue_ref: -1\ngh_repo: acme/fork-repo\n",      # 负值
        "issue_ref: 16.5\ngh_repo: acme/fork-repo\n",    # 非整数
        "issue_ref: 16\ngh_repo: acme\n",                 # 缺仓名
        "issue_ref: 16\ngh_repo: a/b/c\n",                # 多段斜杠
        "issue_ref: 16\ngh_repo: https://github.com/a/b\n",  # 含 scheme
        "issue_ref: 16\ngh_repo: user@host/repo\n",       # 含 @
        "issue_ref: 16\ngh_repo: acme/fork-repo.git\n",   # .git 后缀
    ],
)
def test_no_keys_on_invalid_forms(tmp_path: Path, front: str) -> None:
    """AC-10: 缺失 / 非法来源 ⇒ 两个键都不写（不写空列表、不回落默认仓）。"""
    p = _draft(tmp_path, front)
    assert issue_refs_fragment(p) == ""


def test_body_only_values_do_not_propagate(tmp_path: Path) -> None:
    """AC-11: 传播**只读 frontmatter**；正文的 **issue_ref** / **gh_repo** 不参与。"""
    p = _draft(tmp_path, "", body="# t\n\n**issue_ref**: 16\n**gh_repo**: acme/fork-repo\n")
    assert issue_refs_fragment(p) == ""


def test_missing_file_is_not_fatal(tmp_path: Path) -> None:
    assert issue_refs_fragment(tmp_path / "nope.md") == ""
