"""rdd-doctor `gitignore` — `openspec/<子路径>` 排除形态与 3×3 真值表。

AC 来源：`openspec/changes/add-worktree-context-parity-check/proposal.md`（AC-5/AC-6）。
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "rdd-doctor" / "scripts"))

from checks.gitignore_check import run  # noqa: E402


def _seed(root: Path, tracked, gitignore: str | None) -> None:
    rddf = root / ".rddf"
    rddf.mkdir(exist_ok=True)
    if tracked is not None:
        (rddf / "project.yaml").write_text(
            yaml.dump({"git": {"openspec_tracked": tracked}}), encoding="utf-8"
        )
    if gitignore is not None:
        (root / ".gitignore").write_text(gitignore, encoding="utf-8")


def test_untracked_setting_with_subpath_exclusion_warns(tmp_path):
    _seed(tmp_path, None, "openspec/changes/archive/\n")
    findings = run(tmp_path)
    assert len(findings) == 1
    assert findings[0].severity.value == "WARNING"
    assert findings[0].file == ".gitignore"
    assert "reverse inconsistency" in findings[0].snippet


def test_false_with_subpath_only_warns_and_mentions_context_paths(tmp_path):
    _seed(tmp_path, False, "openspec/changes/archive/\n")
    findings = run(tmp_path)
    assert len(findings) == 1
    assert findings[0].file == ".gitignore"
    assert "sub-path" in findings[0].snippet
    assert "git.context_paths" in findings[0].fix_hint


def test_false_with_changes_and_other_subpath_is_silent(tmp_path):
    # The repo's own shape: tracked=false + openspec/changes/ + openspec/schemas/
    _seed(tmp_path, False, "openspec/changes/\nopenspec/schemas/\n")
    assert run(tmp_path) == []


def test_false_with_whole_and_subpath_is_silent(tmp_path):
    _seed(tmp_path, False, "openspec/\nopenspec/schemas/\n")
    assert run(tmp_path) == []


def test_true_with_no_exclusion_is_silent(tmp_path):
    _seed(tmp_path, True, "build/\n")
    assert run(tmp_path) == []


def test_unset_with_no_exclusion_is_silent(tmp_path):
    _seed(tmp_path, None, "build/\n")
    assert run(tmp_path) == []


def test_true_with_subpath_only_warns_reverse_inconsistency(tmp_path):
    _seed(tmp_path, True, "openspec/changes/archive/\n")
    findings = run(tmp_path)
    assert len(findings) == 1
    assert "reverse inconsistency" in findings[0].snippet
    assert "openspec/changes/archive" in findings[0].snippet


def test_false_with_no_exclusion_keeps_existing_warning(tmp_path):
    _seed(tmp_path, False, None)
    findings = run(tmp_path)
    assert len(findings) == 1
    assert "git.openspec_tracked=false but .gitignore lacks" in findings[0].snippet


def test_comment_and_negation_lines_are_ignored(tmp_path):
    _seed(tmp_path, True, "# openspec/changes/archive/\n!openspec/keep/\n")
    assert run(tmp_path) == []
