"""The `unmapped_proposal` hint must offer the "not applicable" exit.

fix-planner-feedback-theme-ref-escape-hatch: the judge only checks whether
``theme_ref`` is EMPTY — it never verifies that the value names a real roadmap
theme. But the hint said:

    "add theme_ref to frontmatter or add matching Phase Skeleton theme"

which reads as "you must find a matching theme". With 329 proposals against
19 roadmap themes (only 39 could be mapped at all), that pushed maintainers
into inventing a mapping — and a false mapping is WORSE than an empty value:
an empty one gets reported, a false one fools the judge.

The honest exit already existed (`不适用` — 7 proposals use it and the judge
accepts it); the hint just never mentioned it.
"""
from __future__ import annotations

import pathlib

import pytest


def _write_improvement(root: pathlib.Path, name: str, front_matter: str) -> None:
    imp_dir = root / ".rddf" / "improvements"
    imp_dir.mkdir(parents=True, exist_ok=True)
    body = "---\n" + front_matter.strip() + "\n---\n\n# " + name + "\n"
    (imp_dir / f"{name}.md").write_text(body, encoding="utf-8")


def _unmapped(root: pathlib.Path):
    from _lib.planner_feedback import compute_planner_feedback

    result = compute_planner_feedback(str(root), force_recompute=True)
    return [f for f in result["feedbacks"] if f["kind"] == "unmapped_proposal"]


@pytest.fixture
def project_root(tmp_path):
    return tmp_path


class TestEscapeHatchHint:
    def test_hint_offers_the_not_applicable_exit(self, project_root):
        """AC1: the hint names the `不适用` exit."""
        _write_improvement(project_root, "no-theme", "优先级: P2\n状态: 待审查")

        unmapped = _unmapped(project_root)

        assert len(unmapped) == 1, unmapped
        assert "不适用" in unmapped[0]["suggested_action"], unmapped[0]

    def test_hint_no_longer_claims_a_matching_theme_is_required(self, project_root):
        """AC1/AC2: the old "add matching Phase Skeleton theme" wording is gone.

        That wording implied the judge validates the mapping — it does not.
        Reintroducing it makes this test red.
        """
        _write_improvement(project_root, "no-theme", "优先级: P2\n状态: 待审查")

        action = _unmapped(project_root)[0]["suggested_action"]

        assert "matching Phase Skeleton theme" not in action, action

    def test_not_applicable_theme_is_not_reported(self, project_root):
        """AC3: `不适用（理由）` is accepted — the judge is unchanged.

        This is a regression guard: the exit already worked BEFORE this change
        (the judge only checks for emptiness). The fix is the hint, not the
        judge — so this assertion must keep holding.
        """
        _write_improvement(
            project_root,
            "belongs-nowhere",
            "优先级: P0\n主题: 不适用（清理类，非 roadmap 主题机制）",
        )

        assert _unmapped(project_root) == []

    def test_bare_not_applicable_is_also_accepted(self, project_root):
        """The judge does not require a reason — `不适用` alone is accepted.

        The hint RECOMMENDS a reason, but enforcing one would be a new judge,
        which this change explicitly does not add.
        """
        _write_improvement(project_root, "bare-na", "优先级: P1\n主题: 不适用")

        assert _unmapped(project_root) == []

    def test_empty_theme_still_reported_with_the_new_exit(self, project_root):
        """AC4: truly-empty still reports, and now carries the exit option."""
        _write_improvement(project_root, "silent", "优先级: P0\n状态: 待审查")

        unmapped = _unmapped(project_root)

        assert len(unmapped) == 1, unmapped
        assert unmapped[0]["severity"] == "critical", unmapped[0]
        assert "不适用" in unmapped[0]["suggested_action"], unmapped[0]
