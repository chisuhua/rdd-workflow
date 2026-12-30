"""Unit tests for _lib/propose_change.py."""
import json
import pytest
from skills.propose.scripts import propose_change as pc


def _write_approved(tmp_path, rows=None):
    """Write a improvement-approved.md with given rows in the approved table."""
    lines = [
        "# 已批准提案",
        "",
        "| 提案 | 优先级 | 阶段 | 状态 |",
        "|------|--------|------|------|",
    ]
    for r in (rows or []):
        lines.append(r)
    lines += [
        "",
        "## 已实施",
        "",
        "| 提案 | 优先级 | 完成日期 |",
        "|------|--------|----------|",
    ]
    (tmp_path / "improvement-approved.md").write_text("\n".join(lines) + "\n")


@pytest.fixture
def project_root(tmp_path):
    return str(tmp_path)


@pytest.fixture
def project_with_suggestions(tmp_path):
    rows = [
        "| [c1](.rddf/improvements/c1.md) | P1 | 实施期 | 待创建 |",
        "| [c2](.rddf/improvements/c2.md) | P2 | 实施期 | created |",
    ]
    _write_approved(tmp_path, rows)
    return str(tmp_path)


class TestSetSuggestionStatus:
    def test_updates_status_for_matching_name(self, project_with_suggestions):
        result = pc.set_suggestion_status(project_with_suggestions, "c1", "in_progress")
        assert result is True
        with open(f"{project_with_suggestions}/improvement-approved.md") as f:
            content = f.read()
        assert "c1" in content and "(in_progress)" in content

    def test_no_op_when_name_not_found(self, project_with_suggestions):
        result = pc.set_suggestion_status(project_with_suggestions, "c999", "in_progress")
        assert result is False

    def test_no_op_when_file_missing(self, project_root):
        result = pc.set_suggestion_status(project_root, "c1", "in_progress")
        assert result is False

    def test_completed_moves_to_completed_section(self, project_with_suggestions):
        result = pc.set_suggestion_status(project_with_suggestions, "c1", "completed")
        assert result is True
        with open(f"{project_with_suggestions}/improvement-approved.md") as f:
            content = f.read()
        sections = content.split("## 已实施")
        approved_part = sections[0]
        completed_part = sections[1] if len(sections) > 1 else ""
        assert "[c1]" not in approved_part or "(in_progress)" not in approved_part
        assert "[c1]" in completed_part

    def test_returns_false_on_malformed_file(self, tmp_path):
        bad_file = tmp_path / "improvement-approved.md"
        bad_file.write_text("not valid markdown table {{{")
        result = pc.set_suggestion_status(str(tmp_path), "c1", "in_progress")
        assert result is False

class TestCreateSkeletonChange:
    """create_skeleton_change writes minimal proposal.md + roadmap-meta.yaml
    and updates iteration.json (status=planned). Encapsulates the skeleton
    branch of propose.md Phase 4 (lines 486-551).
    """

    def test_writes_proposal_md_with_why_and_what_changes(self, tmp_path):
        result = pc.create_skeleton_change(
            project_root=str(tmp_path),
            name="my-change",
            current_phase="phase-1",
            category="general",
            priority="P2",
        )
        assert result is True
        proposal = (tmp_path / "openspec" / "changes" / "my-change" / "proposal.md").read_text()
        assert "## Why" in proposal
        assert "## What Changes" in proposal

    def test_writes_roadmap_meta_yaml(self, tmp_path):
        pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        yaml_path = tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml"
        assert yaml_path.exists()
        content = yaml_path.read_text()
        assert 'phase: "phase-1"' in content
        assert 'category: "general"' in content
        assert 'priority: "P2"' in content

    def test_updates_iteration_json_status_to_planned(self, tmp_path):
        from skills._lib import iteration as it
        it.save(str(tmp_path), it.create_empty())
        pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        loaded = it.load(str(tmp_path))
        names = [c["name"] for c in loaded["changes"]]
        assert "c1" in names
        match = next(c for c in loaded["changes"] if c["name"] == "c1")
        assert match["status"] == "planned"

    def test_returns_true_even_when_iteration_module_unavailable(self, tmp_path, monkeypatch):
        # Simulate ImportError by patching sys.modules
        import sys
        monkeypatch.setitem(sys.modules, "skills._lib.iteration", None)
        # Should not crash; proposal + yaml should still be written
        result = pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        assert result is True
        # proposal.md + yaml should exist
        assert (tmp_path / "openspec" / "changes" / "c1" / "proposal.md").exists()
        assert (tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml").exists()

    def test_writes_parent_feature_to_iteration_json(self, tmp_path):
        """parent_feature 参数应写入 iteration.json 的 change 条目。"""
        from skills._lib import iteration as it
        it.save(str(tmp_path), it.create_empty())
        pc.create_skeleton_change(
            str(tmp_path), "c1", "phase-1", "general", "P2",
            parent_feature="feature-rddf",
        )
        loaded = it.load(str(tmp_path))
        match = next(c for c in loaded["changes"] if c["name"] == "c1")
        assert match["parent_feature"] == "feature-rddf"

    def test_writes_parent_feature_to_roadmap_meta_yaml(self, tmp_path):
        """parent_feature 参数应写入 roadmap-meta.yaml。"""
        pc.create_skeleton_change(
            str(tmp_path), "c1", "phase-1", "general", "P2",
            parent_feature="feature-rddf",
        )
        yaml_path = tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml"
        content = yaml_path.read_text()
        assert 'parent_feature: "feature-rddf"' in content

    def test_idempotent_skip_when_proposal_exists(self, tmp_path):
        """已存在的 proposal.md 不得被覆盖（幂等保护）。"""
        change_dir = tmp_path / "openspec" / "changes" / "c1"
        change_dir.mkdir(parents=True)
        sentinel = "# Original hand-written proposal\n"
        (change_dir / "proposal.md").write_text(sentinel)
        result = pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        assert result is False
        assert (change_dir / "proposal.md").read_text() == sentinel
        assert not (change_dir / "roadmap-meta.yaml").exists()

    def test_rejects_ungrouped_parent_feature(self, tmp_path):
        """parent_feature='__ungrouped__' 必须被拒绝（保留字）。"""
        with pytest.raises(ValueError, match="__ungrouped__"):
            pc.create_skeleton_change(
                str(tmp_path), "c1", "phase-1", "general", "P2",
                parent_feature="__ungrouped__",
            )
        assert not (tmp_path / "openspec" / "changes" / "c1").exists()

    def test_without_parent_feature_backward_compatible(self, tmp_path):
        """不传 parent_feature 时行为不变（无该字段写入）。"""
        from skills._lib import iteration as it
        it.save(str(tmp_path), it.create_empty())
        pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        loaded = it.load(str(tmp_path))
        match = next(c for c in loaded["changes"] if c["name"] == "c1")
        assert match.get("parent_feature") is None

    # ── openspec CLI contract (P0: the skill must not fake CLI metadata) ──

    def test_openspec_metadata_has_schema_and_no_name_key(self, tmp_path):
        """`.openspec.yaml` must keep the CLI's `schema` key.

        Dropping it (the old code wrote only `name:`) makes `openspec status`,
        `validate`, `instructions` and `archive` fail with
        "Invalid metadata: schema: expected string, received undefined".
        `name` is not a recognized key either (validate warns about it).
        """
        result = pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        assert result is True
        metadata = (tmp_path / "openspec" / "changes" / "c1" / ".openspec.yaml").read_text()
        assert "schema:" in metadata
        assert "name:" not in metadata

    def test_degrades_when_openspec_cli_missing(self, tmp_path, monkeypatch):
        """No openspec CLI ⇒ write the skeleton by hand instead of crashing.

        AGENTS.md: "openspec CLI 不可用 → 手写 ... 不因缺 CLI 停下". The old code
        let FileNotFoundError escape and killed the whole phase.
        """

        def _missing(*args, **kwargs):
            raise FileNotFoundError(2, "No such file or directory", "openspec")

        monkeypatch.setattr("subprocess.run", _missing)
        result = pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        assert result is True
        assert (tmp_path / "openspec" / "changes" / "c1" / "proposal.md").exists()
        metadata = (tmp_path / "openspec" / "changes" / "c1" / ".openspec.yaml").read_text()
        assert "schema:" in metadata

    def test_cli_failure_is_surfaced_and_skeleton_still_written(self, tmp_path, monkeypatch, capsys):
        """Non-zero rc is reported (not swallowed) and the skeleton is still usable."""
        import subprocess

        def _failing(*args, **kwargs):
            return subprocess.CompletedProcess(
                args=args[0] if args else [], returncode=1, stdout="", stderr="boom: already exists"
            )

        monkeypatch.setattr("subprocess.run", _failing)
        result = pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        assert result is True
        assert "boom: already exists" in capsys.readouterr().err
        assert (tmp_path / "openspec" / "changes" / "c1" / "proposal.md").exists()

    def test_doc_only_merges_skip_specs_and_keeps_schema(self, tmp_path):
        """doc-only ⇒ `skip_specs: true` is ADDED next to the CLI's `schema`."""
        imp = tmp_path / ".rddf" / "improvements"
        imp.mkdir(parents=True)
        (imp / "c1.md").write_text("# c1\n\n**类型**: doc-only\n")
        pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        metadata = (tmp_path / "openspec" / "changes" / "c1" / ".openspec.yaml").read_text()
        assert "schema:" in metadata
        assert "skip_specs: true" in metadata

    def test_writes_top_level_issue_refs_keys(self, tmp_path):
        """AC-1: 骨架分支写出**顶层** issue_refs / gh_repo（AC-1 判据：恰好命中 2 行）。"""
        impr = tmp_path / ".rddf" / "improvements"
        impr.mkdir(parents=True)
        (impr / "c1.md").write_text(
            "---\nissue_ref: 16\ngh_repo: acme/fork-repo\n---\n# c1\n", encoding="utf-8"
        )
        pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        content = (tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml").read_text()
        top = [ln for ln in content.splitlines() if ln.startswith(("issue_refs:", "gh_repo:"))]
        assert top == ["issue_refs: [16]", "gh_repo: acme/fork-repo"]
        # 缩进键（roadmap: 块内）命中 0 ⇒ 两个键确在顶层
        assert not [ln for ln in content.splitlines()
                    if ln.startswith((" ", "\t")) and ln.strip().startswith(("issue_refs:", "gh_repo:"))]

    def test_no_issue_keys_without_issue_ref(self, tmp_path):
        """AC-3: 无 issue 关联 ⇒ 两个键都不写（也不写空列表）。"""
        impr = tmp_path / ".rddf" / "improvements"
        impr.mkdir(parents=True)
        (impr / "c1.md").write_text("---\n---\n# c1\n", encoding="utf-8")
        pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        content = (tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml").read_text()
        assert "issue_refs" not in content
        assert "gh_repo" not in content

    def test_no_issue_keys_for_invalid_forms(self, tmp_path):
        """AC-3 / AC-10: 非法来源（引用 / 为 0 / 非法仓形态）⇒ 两个键都不写。"""
        for front in ('issue_ref: "16"\ngh_repo: acme/fork-repo\n',
                      "issue_ref: 0\ngh_repo: acme/fork-repo\n",
                      "issue_ref: 16\ngh_repo: a/b/c\n"):
            impr = tmp_path / ".rddf" / "improvements"
            impr.mkdir(parents=True, exist_ok=True)
            (impr / "c1.md").write_text(f"---\n{front}---\n# c1\n", encoding="utf-8")
            pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
            content = (tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml").read_text()
            assert "issue_refs" not in content
            assert "gh_repo" not in content


class TestUpdateRoadmapMeta:
    """update_roadmap_meta encapsulates lines 617-686 of propose.md:
    - Lookup phase/category from improvement-suggestions.md (or fallback)
    - Validate category against valid_categories list
    - Write roadmap-meta.yaml

    Per baseline correction: uses real init_state('phase-1') categories
    (arch-design, infra-setup, core-impl, core-test), NOT 'general'.
    """

    def test_writes_yaml_with_phase_and_category(self, tmp_path):
        (tmp_path / "openspec" / "changes" / "c1").mkdir(parents=True)
        # Set up improvement-suggestions.md with explicit phase/category
        entries = [{"name": "c1", "phase": "phase-2", "category": "core-impl"}]
        (tmp_path / "improvement-suggestions.md").write_text(json.dumps(entries))
        result = pc.update_roadmap_meta(
            str(tmp_path), "c1",
            current_phase="phase-1",
            change_category="arch-design",
            priority="P2",
            valid_categories=(
                "arch-design:Architecture Design\n"
                "infra-setup:Infrastructure Setup\n"
                "core-impl:Core Implementation\n"
                "core-test:Core Test"
            ),
        )
        assert result is True
        yaml_path = tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml"
        assert yaml_path.exists()
        content = yaml_path.read_text()
        # Should use entry's phase (phase-2) not current_phase
        assert 'phase: "phase-2"' in content
        assert 'category: "core-impl"' in content

    def test_falls_back_to_arguments_when_suggestions_missing(self, tmp_path):
        (tmp_path / "openspec" / "changes" / "c1").mkdir(parents=True)
        # No improvement-suggestions.md
        result = pc.update_roadmap_meta(
            str(tmp_path), "c1",
            current_phase="phase-3",
            change_category="arch-design",
            priority="P1",
            valid_categories="arch-design:Arch",
        )
        assert result is True
        yaml_path = tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml"
        content = yaml_path.read_text()
        assert 'phase: "phase-3"' in content

    def test_always_falls_back_to_general_when_category_invalid(self, tmp_path):
        (tmp_path / "openspec" / "changes" / "c1").mkdir(parents=True)
        entries = [{"name": "c1", "category": "nonexistent"}]
        (tmp_path / "improvement-suggestions.md").write_text(json.dumps(entries))
        result = pc.update_roadmap_meta(
            str(tmp_path), "c1",
            current_phase="phase-1",
            change_category="general",
            priority="P2",
            valid_categories=(
                "arch-design:Architecture Design\n"
                "infra-setup:Infrastructure Setup\n"
                "core-impl:Core Implementation\n"
                "core-test:Core Test"
            ),
        )
        assert result is True
        yaml_path = tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml"
        content = yaml_path.read_text()
        # Should ALWAYS fallback to 'general' regardless of valid_categories
        assert 'category: "general"' in content

    def test_returns_false_when_change_directory_missing(self, tmp_path):
        result = pc.update_roadmap_meta(
            str(tmp_path), "missing-change",
            current_phase="phase-1",
            change_category="arch-design",
            priority="P2",
            valid_categories="arch-design:Architecture",
        )
        assert result is False

    def test_uses_priority_argument(self, tmp_path):
        (tmp_path / "openspec" / "changes" / "c1").mkdir(parents=True)
        result = pc.update_roadmap_meta(
            str(tmp_path), "c1",
            current_phase="phase-1",
            change_category="core-impl",
            priority="P0",
            valid_categories="arch-design:Arch\ncore-impl:Core",
        )
        yaml_path = tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml"
        assert 'priority: "P0"' in yaml_path.read_text()

    def test_writes_parent_feature_to_yaml(self, tmp_path):
        """parent_feature 参数应写入 roadmap-meta.yaml。"""
        (tmp_path / "openspec" / "changes" / "c1").mkdir(parents=True)
        result = pc.update_roadmap_meta(
            str(tmp_path), "c1",
            current_phase="phase-1",
            change_category="core-impl",
            priority="P2",
            valid_categories="core-impl:Core",
            parent_feature="feature-stream",
        )
        assert result is True
        yaml_path = tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml"
        content = yaml_path.read_text()
        assert 'parent_feature: "feature-stream"' in content

    def test_parent_feature_null_when_not_provided(self, tmp_path):
        """不传 parent_feature 时 yaml 写入 null。"""
        (tmp_path / "openspec" / "changes" / "c1").mkdir(parents=True)
        pc.update_roadmap_meta(
            str(tmp_path), "c1",
            current_phase="phase-1",
            change_category="core-impl",
            priority="P2",
            valid_categories="core-impl:Core",
        )
        yaml_path = tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml"
        content = yaml_path.read_text()
        assert "parent_feature: null" in content

    def test_writes_top_level_issue_refs_keys(self, tmp_path):
        """AC-1: 完整分支同样写出**顶层**两键。"""
        (tmp_path / "openspec" / "changes" / "c1").mkdir(parents=True)
        impr = tmp_path / ".rddf" / "improvements"
        impr.mkdir(parents=True)
        (impr / "c1.md").write_text(
            "---\nissue_ref: 16\ngh_repo: acme/fork-repo\n---\n# c1\n", encoding="utf-8"
        )
        pc.update_roadmap_meta(
            str(tmp_path), "c1",
            current_phase="phase-1",
            change_category="arch-design",
            priority="P2",
            valid_categories="arch-design:Architecture Design\n",
        )
        content = (tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml").read_text()
        assert [ln for ln in content.splitlines() if ln.startswith(("issue_refs:", "gh_repo:"))] == [
            "issue_refs: [16]", "gh_repo: acme/fork-repo",
        ]

    def test_skeleton_and_full_branch_produce_same_issue_keys(self, tmp_path):
        """AC-5: 两分支写出的顶层两键形态**等同**（同一份 helper 产物 ⇒ 键序/缩进/类型一致）。"""
        impr = tmp_path / ".rddf" / "improvements"
        impr.mkdir(parents=True)
        (impr / "c1.md").write_text(
            "---\nissue_ref: 16\ngh_repo: acme/fork-repo\n---\n# c1\n", encoding="utf-8"
        )
        # 骨架分支
        pc.create_skeleton_change(str(tmp_path), "c1", "phase-1", "general", "P2")
        skel = (tmp_path / "openspec" / "changes" / "c1" / "roadmap-meta.yaml").read_text()
        # 完整分支（换 change 名，避免互相覆盖）
        (tmp_path / "openspec" / "changes" / "c2").mkdir(parents=True)
        (impr / "c2.md").write_text(
            "---\nissue_ref: 16\ngh_repo: acme/fork-repo\n---\n# c2\n", encoding="utf-8"
        )
        pc.update_roadmap_meta(
            str(tmp_path), "c2",
            current_phase="phase-1",
            change_category="arch-design",
            priority="P2",
            valid_categories="arch-design:Architecture Design\n",
        )
        full = (tmp_path / "openspec" / "changes" / "c2" / "roadmap-meta.yaml").read_text()
        assert [ln for ln in skel.splitlines() if ln.startswith(("issue_refs:", "gh_repo:"))] == [
            ln for ln in full.splitlines() if ln.startswith(("issue_refs:", "gh_repo:"))
        ]


class TestUpdateRoadmapState:
    """update_roadmap_state encapsulates lines 688-711 of propose.md:
    Add change to .rddf/state/roadmap-state.json under the right
    phase/category. Uses existing roadmap_state.update_change_count helper.

    Per baseline correction: defensive against missing phase/category.
    """

    def test_adds_change_to_correct_phase_and_category(self, tmp_path):
        from skills._lib import roadmap_state as rs
        # Initialize roadmap-state.json with real init_state defaults
        state_file = str(tmp_path / ".rddf" / "state" / "roadmap-state.json")
        rs.init_state(state_file, "phase-1")
        result = pc.update_roadmap_state(str(tmp_path), "c1", "phase-1", "arch-design")
        assert result is True
        state = rs.read_state(state_file)
        changes = state["phases"]["phase-1"]["categories"]["arch-design"]["changes"]
        assert "c1" in changes

    def test_does_not_duplicate_existing_change(self, tmp_path):
        from skills._lib import roadmap_state as rs
        state_file = str(tmp_path / ".rddf" / "state" / "roadmap-state.json")
        rs.init_state(state_file, "phase-1")
        pc.update_roadmap_state(str(tmp_path), "c1", "phase-1", "arch-design")
        pc.update_roadmap_state(str(tmp_path), "c1", "phase-1", "arch-design")
        state = rs.read_state(state_file)
        changes = state["phases"]["phase-1"]["categories"]["arch-design"]["changes"]
        # No duplicates (update_change_count is idempotent)
        assert changes.count("c1") == 1

    def test_handles_missing_category_gracefully(self, tmp_path):
        """Per baseline: update_change_count raises KeyError when category
        doesn't exist in state. update_roadmap_state MUST catch this
        gracefully (matches original inline behavior lines 707-709).
        """
        from skills._lib import roadmap_state as rs
        state_file = str(tmp_path / ".rddf" / "state" / "roadmap-state.json")
        rs.init_state(state_file, "phase-1")
        # 'nonexistent' is NOT in phase-1's default categories
        result = pc.update_roadmap_state(
            str(tmp_path), "c1", "phase-1", "nonexistent"
        )
        # Must NOT crash; returns False (graceful skip)
        assert result is False or result is None
        # State file unchanged
        state = rs.read_state(state_file)
        assert "nonexistent" not in state["phases"]["phase-1"]["categories"]

    def test_handles_missing_phase_gracefully(self, tmp_path):
        """Same defensive behavior for missing phase."""
        from skills._lib import roadmap_state as rs
        state_file = str(tmp_path / ".rddf" / "state" / "roadmap-state.json")
        rs.init_state(state_file, "phase-1")
        result = pc.update_roadmap_state(
            str(tmp_path), "c1", "nonexistent-phase", "arch-design"
        )
        assert result is False or result is None

    def test_returns_none_when_state_file_missing(self, tmp_path):
        # No roadmap-state.json at all
        result = pc.update_roadmap_state(str(tmp_path), "c1", "phase-1", "arch-design")
        # Returns None for graceful skip
        assert result is None or result is False


class TestUpdateIterationProposed:
    """update_iteration_proposed encapsulates lines 713-760 of propose.md:
    Updates iteration.json with status=proposed + phase/category/priority.

    Per baseline: phase/category values are real init_state defaults
    (phase-1, arch-design/infra-setup/core-impl/core-test), NOT 'general'.
    """

    def test_updates_status_to_proposed(self, tmp_path):
        from skills._lib import iteration as it
        it.save(str(tmp_path), it.create_empty())
        pc.update_iteration_proposed(
            str(tmp_path), "c1",
            phase="phase-1", category="core-impl", priority="P2",
        )
        loaded = it.load(str(tmp_path))
        match = next(c for c in loaded["changes"] if c["name"] == "c1")
        assert match["status"] == "proposed"
        assert match["phase"] == "phase-1"
        assert match["category"] == "core-impl"
        assert match["priority"] == "P2"

    def test_handles_special_chars_in_change_name_safely(self, tmp_path):
        from skills._lib import iteration as it
        it.save(str(tmp_path), it.create_empty())
        # Should not raise even with special characters in name
        pc.update_iteration_proposed(
            str(tmp_path), "test-with-dash_and_underscore",
            phase="phase-1", category="core-impl", priority="P2",
        )
        loaded = it.load(str(tmp_path))
        names = [c["name"] for c in loaded["changes"]]
        assert "test-with-dash_and_underscore" in names

    def test_writes_parent_feature_to_iteration(self, tmp_path):
        """parent_feature 参数应写入 iteration.json。"""
        from skills._lib import iteration as it
        it.save(str(tmp_path), it.create_empty())
        pc.update_iteration_proposed(
            str(tmp_path), "c1",
            phase="phase-1", category="core-impl", priority="P2",
            parent_feature="feature-stream",
        )
        loaded = it.load(str(tmp_path))
        match = next(c for c in loaded["changes"] if c["name"] == "c1")
        assert match["parent_feature"] == "feature-stream"

    def test_rejects_ungrouped_parent_feature(self, tmp_path):
        """parent_feature='__ungrouped__' 必须被拒绝。"""
        from skills._lib import iteration as it
        it.save(str(tmp_path), it.create_empty())
        with pytest.raises(ValueError, match="__ungrouped__"):
            pc.update_iteration_proposed(
                str(tmp_path), "c1",
                phase="phase-1", category="core-impl", priority="P2",
                parent_feature="__ungrouped__",
            )
        loaded = it.load(str(tmp_path))
        assert all(c.get("name") != "c1" for c in loaded["changes"])

    def test_without_parent_feature_backward_compatible(self, tmp_path):
        """不传 parent_feature 时 iteration.json 无该字段（向后兼容）。"""
        from skills._lib import iteration as it
        it.save(str(tmp_path), it.create_empty())
        pc.update_iteration_proposed(
            str(tmp_path), "c1",
            phase="phase-1", category="core-impl", priority="P2",
        )
        loaded = it.load(str(tmp_path))
        match = next(c for c in loaded["changes"] if c["name"] == "c1")
        assert match.get("parent_feature") is None


class TestBatchCreatePending:
    """batch_create_pending reads improvement-approved.md and creates skeleton
    changes for all pending entries. Returns list of created names.
    """

    def test_iterates_pending_entries_and_creates_skeletons(self, tmp_path):
        """Should create skeleton changes for all pending entries."""
        rows = [
            "| [c1](.rddf/improvements/c1.md) | P1 | 实施期 | 待创建 |",
            "| [c2](.rddf/improvements/c2.md) | P2 | 实施期 | created |",
            "| [c3](.rddf/improvements/c3.md) | P1 | 实施期 | 待创建 |",
        ]
        _write_approved(tmp_path, rows)
        created = pc.batch_create_pending(str(tmp_path))
        # Should create c1 and c3 (both pending)
        assert "c1" in created
        assert "c3" in created
        # c2 was already "created" status but batch_create_pending creates
        # ALL entries in the approved section (before ## 已实施)
        # Actually the regex matches all link rows regardless of status text
        # so c2 should also be in the list
        assert "c2" in created
        # Verify skeleton artifacts were created
        assert (tmp_path / "openspec" / "changes" / "c1" / "proposal.md").exists()
        assert (tmp_path / "openspec" / "changes" / "c3" / "proposal.md").exists()

    def test_handles_empty_list_gracefully(self, tmp_path):
        """When improvement-approved.md has no pending entries, return empty list."""
        _write_approved(tmp_path, rows=[])
        created = pc.batch_create_pending(str(tmp_path))
        assert created == []

    def test_returns_empty_when_file_missing(self, tmp_path):
        """When improvement-approved.md doesn't exist, return empty list."""
        created = pc.batch_create_pending(str(tmp_path))
        assert created == []

    def test_skips_entries_with_existing_change_dir(self, tmp_path):
        """batch_create_pending 跳过 openspec/changes/ 中已存在的 change。"""
        rows = [
            "| [c1](.rddf/improvements/c1.md) | P1 | 2026-07-28 | guide-arch |",
            "| [c2](.rddf/improvements/c2.md) | P2 | 2026-07-28 | guide-arch |",
        ]
        _write_approved(tmp_path, rows)
        (tmp_path / "openspec" / "changes" / "c1").mkdir(parents=True)
        created = pc.batch_create_pending(str(tmp_path))
        assert created == ["c2"]
        assert (tmp_path / "openspec" / "changes" / "c2" / "proposal.md").exists()
        assert not (tmp_path / "openspec" / "changes" / "c1" / "proposal.md").exists()

    def test_skips_archived_entries(self, tmp_path):
        """batch_create_pending 跳过已归档 (archive/*-<name>) 的提案。"""
        rows = [
            "| [c1](.rddf/improvements/c1.md) | P1 | 2026-07-28 | guide-arch |",
            "| [c2](.rddf/improvements/c2.md) | P2 | 2026-07-28 | guide-arch |",
        ]
        _write_approved(tmp_path, rows)
        (tmp_path / "openspec" / "changes" / "archive" / "2026-07-27-c1").mkdir(parents=True)
        created = pc.batch_create_pending(str(tmp_path))
        assert created == ["c2"]

    def test_returns_empty_when_all_already_created(self, tmp_path):
        """全部已创建时返回空列表（完全幂等）。"""
        rows = ["| [c1](.rddf/improvements/c1.md) | P1 | 2026-07-28 | guide-arch |"]
        _write_approved(tmp_path, rows)
        (tmp_path / "openspec" / "changes" / "c1").mkdir(parents=True)
        assert pc.batch_create_pending(str(tmp_path)) == []
