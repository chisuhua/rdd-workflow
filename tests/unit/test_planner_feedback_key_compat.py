"""Tests for the improvement front-matter key compatibility.

fix-planner-feedback-theme-ref-key-compat: ``planner_feedback._scan_improvements``
used to parse the front matter itself and read only the ENGLISH keys
(``priority`` / ``theme_ref``), while this repo's front matter uses the
CHINESE ones (``优先级`` / ``主题``). Two readers of the same files gave two
different answers:

- every proposal fell back to the default ``P3`` ⇒ the severity rule
  ("critical if P0/P1") never fired for the real P0/P1 proposals;
- ``theme_ref`` was read from a key nobody writes ⇒ the "lacks theme_ref"
  check fired for nearly every proposal.

The reader now goes through ``_lib.state_reader.read_improvement_entries``,
the single definition point that normalizes the English/Chinese aliases.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest


def _write_improvement(root: Path, name: str, front_matter: str) -> None:
    imp_dir = root / ".rddf" / "improvements"
    imp_dir.mkdir(parents=True, exist_ok=True)
    body = "---\n" + front_matter.strip() + "\n---\n\n# " + name + "\n"
    (imp_dir / f"{name}.md").write_text(body, encoding="utf-8")


@pytest.fixture
def project_root(tmp_path):
    return tmp_path


class TestScanImprovementsKeyCompat:
    def test_chinese_priority_key_is_read(self, project_root):
        """AC1: 中文键 `优先级: P0` ⇒ 读到 P0（修复前回落默认 P3）。"""
        from _lib.planner_feedback import _scan_improvements

        _write_improvement(project_root, "cn-p0", "优先级: P0\n状态: 待审查")

        entries = _scan_improvements(str(project_root))

        assert len(entries) == 1, entries
        assert entries[0]["priority"] == "P0", entries[0]
        assert entries[0]["name"] == "cn-p0", entries[0]

    def test_english_priority_key_is_still_read(self, project_root):
        """AC1: 英文键 `priority: P1` ⇒ 读到 P1（两套约定都支持）。"""
        from _lib.planner_feedback import _scan_improvements

        _write_improvement(project_root, "en-p1", "priority: P1\nstatus: pending")

        entries = _scan_improvements(str(project_root))

        assert entries[0]["priority"] == "P1", entries[0]

    def test_missing_priority_falls_back_to_p3(self, project_root):
        """AC4: 无优先级键 ⇒ 回落 P3（既有默认，不变）。"""
        from _lib.planner_feedback import _scan_improvements

        _write_improvement(project_root, "no-prio", "状态: 待审查")

        entries = _scan_improvements(str(project_root))

        assert entries[0]["priority"] == "P3", entries[0]

    def test_chinese_theme_key_is_read(self, project_root):
        """AC3: 中文键 `主题` ⇒ 读到该主题 ⇒ 不被报「缺 theme_ref」。"""
        from _lib.planner_feedback import _scan_improvements

        _write_improvement(
            project_root, "with-theme", "优先级: P2\n主题: 流程定制层"
        )

        entries = _scan_improvements(str(project_root))

        assert entries[0]["theme_ref"] == "流程定制层", entries[0]

    def test_english_theme_ref_key_is_still_read(self, project_root):
        """AC3: 英文键 `theme_ref` ⇒ 同样读到。"""
        from _lib.planner_feedback import _scan_improvements

        _write_improvement(
            project_root, "with-theme-ref", "priority: P2\ntheme_ref: some-theme"
        )

        entries = _scan_improvements(str(project_root))

        assert entries[0]["theme_ref"] == "some-theme", entries[0]

    def test_severity_fires_for_chinese_key_p0(self, project_root):
        """AC2: 中文键 P0 且缺 theme_ref ⇒ severity 为 critical。

        Before the fix the priority fell back to P3 ⇒ severity was warning.
        """
        from _lib.planner_feedback import compute_planner_feedback

        _write_improvement(project_root, "cn-p0-no-theme", "优先级: P0\n状态: 待审查")

        result = compute_planner_feedback(str(project_root), force_recompute=True)

        unmapped = [
            f for f in result["feedbacks"] if f["kind"] == "unmapped_proposal"
        ]
        assert len(unmapped) == 1, result
        assert unmapped[0]["severity"] == "critical", unmapped[0]
        assert "(P0)" in unmapped[0]["message"], unmapped[0]

    def test_reader_does_not_parse_front_matter_itself(self, project_root):
        """AC4: 键归一只允许一处实现 ⇒ 不再自带解析。

        The reader must go through ``read_improvement_entries`` (the single
        definition point). A second parser is exactly how the two readers
        came to disagree.
        """
        import inspect

        from _lib import planner_feedback

        source = inspect.getsource(planner_feedback._scan_improvements)

        assert "read_improvement_entries" in source, source
        # No local front-matter parsing left behind.
        assert "re.match" not in source, source
        assert "split(\":\", 1)" not in source, source
