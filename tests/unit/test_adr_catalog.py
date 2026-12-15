r"""Tests for skills/_lib/adr_catalog.py (shared ADR catalog layer, Task A).

Covers:
- scan_adr_catalog returns dict[str, AdrMeta] with sha256 file_hash
- empty / missing dir returns empty dict
- non-matching filenames are skipped (ADR_PATTERN: ^ADR-(\d{4})-.*\.md$)
"""
from pathlib import Path

from skills._lib.adr_catalog import AdrMeta, scan_adr_catalog


def _make_adr_dir(root: Path) -> Path:
    adr_dir = root / "docs" / "adr"
    adr_dir.mkdir(parents=True)
    return adr_dir


def test_scan_adr_catalog_returns_dict_of_adrmeta(tmp_path):
    adr_dir = _make_adr_dir(tmp_path)
    (adr_dir / "ADR-0001-foo.md").write_text(
        "---\nstatus: 已采纳\ntitle: Foo\nphase: phase-1\n---\n# Foo\n",
        encoding="utf-8",
    )
    (adr_dir / "ADR-0002-bar.md").write_text(
        "---\nstatus: 待定\ntitle: Bar\n---\n# Bar\n",
        encoding="utf-8",
    )

    result = scan_adr_catalog(tmp_path)

    assert isinstance(result, dict)
    assert set(result.keys()) == {"ADR-0001", "ADR-0002"}
    assert isinstance(result["ADR-0001"], AdrMeta)
    assert result["ADR-0001"].title == "Foo"
    assert result["ADR-0001"].status == "已采纳"
    assert result["ADR-0001"].phase == "phase-1"
    assert result["ADR-0002"].status == "待定"
    assert result["ADR-0002"].phase is None
    assert len(result["ADR-0001"].file_hash) == 64  # sha256 hex
    assert result["ADR-0001"].file_path.name == "ADR-0001-foo.md"


def test_scan_adr_catalog_empty_dir_returns_empty_dict(tmp_path):
    _make_adr_dir(tmp_path)
    assert scan_adr_catalog(tmp_path) == {}
    # missing dir entirely also returns empty dict
    assert scan_adr_catalog(tmp_path, adr_dir="docs/nonexistent") == {}


def test_scan_adr_catalog_skips_nonmatching_files(tmp_path):
    adr_dir = _make_adr_dir(tmp_path)
    (adr_dir / "ADR-0001-foo.md").write_text(
        "---\nstatus: 已采纳\ntitle: Foo\n---\n# Foo\n",
        encoding="utf-8",
    )
    (adr_dir / "README.md").write_text("# ADR index\n", encoding="utf-8")
    (adr_dir / "ADR-0000-template.md").write_text(
        "---\nstatus: template\ntitle: Template\n---\n# Template\n",
        encoding="utf-8",
    )
    (adr_dir / "notes.txt").write_text("not an ADR\n", encoding="utf-8")
    (adr_dir / "ADR-draft.md").write_text("no digits\n", encoding="utf-8")

    result = scan_adr_catalog(tmp_path)

    assert set(result.keys()) == {"ADR-0000", "ADR-0001"}


def test_scan_adr_catalog_three_digit_pattern(tmp_path):
    """Three-digit ADR pattern (ChipForge case) via adr_pattern override."""
    adr_dir = tmp_path / "docs" / "adr"
    adr_dir.mkdir(parents=True)

    (adr_dir / "ADR-040-three-digit.md").write_text(
        "---\ntitle: Three digit test\n---\n# Three digit\n"
    )
    (adr_dir / "ADR-041-three-digit.md").write_text(
        "---\ntitle: Another three digit\n---\n# Three digit\n"
    )
    (adr_dir / "ADR-0000-template.md").write_text(
        "---\nstatus: template\n---\n# Template\n"
    )

    result = scan_adr_catalog(
        tmp_path, adr_pattern=r"^ADR-(\d{3})-.*\.md$"
    )

    assert set(result.keys()) == {"ADR-040", "ADR-041"}
    assert "ADR-0000" not in result


def test_scan_adr_catalog_pattern_override_backward_compat(tmp_path):
    """No adr_pattern → default 4-digit behavior preserved."""
    adr_dir = tmp_path / "docs" / "adr"
    adr_dir.mkdir(parents=True)

    (adr_dir / "ADR-0040-backward.md").write_text(
        "---\ntitle: Backward compat\n---\n# Backward\n"
    )

    result = scan_adr_catalog(tmp_path)

    assert set(result.keys()) == {"ADR-0040"}


# ============================================================================
# M4 Task 4.1 + 4.4 (complete-project-yaml-config-gaps M4):
# scan_adr_catalog accepts adr_pattern parameter (i10) + adr_pattern_fallback
# helper for project.yaml direct read when arch-handoff missing.
# ============================================================================


def test_scan_adr_catalog_explicit_arg_overrides_project_yaml(tmp_path):
    """scan_adr_catalog(adr_pattern=X) beats project.yaml adr.pattern."""
    import yaml
    project_dir = tmp_path / ".rddf"
    project_dir.mkdir()
    (project_dir / "project.yaml").write_text(
        yaml.dump({"adr": {"pattern": r"^ADR-(\d{3})-.*\.md$"}})
    )
    adr_dir = tmp_path / "docs" / "adr"
    adr_dir.mkdir(parents=True)
    (adr_dir / "ADR-040-test.md").write_text("# test")
    (adr_dir / "ADR-0040-test.md").write_text("# test")

    # Explicit 4-digit pattern overrides project.yaml 3-digit
    result = scan_adr_catalog(tmp_path, adr_pattern=r"^ADR-(\d{4})-.*\.md$")
    assert set(result.keys()) == {"ADR-0040"}
    # 3-digit pattern from project.yaml would have returned {"ADR-040"}


def test_scan_adr_catalog_project_yaml_fallback_3digit(tmp_path):
    """scan_adr_catalog falls back to project.yaml adr.pattern when no override."""
    import yaml
    project_dir = tmp_path / ".rddf"
    project_dir.mkdir()
    (project_dir / "project.yaml").write_text(
        yaml.dump({"adr": {"pattern": r"^ADR-(\d{3})-.*\.md$"}})
    )
    adr_dir = tmp_path / "docs" / "adr"
    adr_dir.mkdir(parents=True)
    (adr_dir / "ADR-040-test.md").write_text("# test")
    (adr_dir / "ADR-0040-test.md").write_text("# ignored by 3-digit pattern")

    # No adr_pattern arg, no arch-handoff → fall back to project.yaml
    result = scan_adr_catalog(tmp_path)
    assert set(result.keys()) == {"ADR-040"}, (
        "scan_adr_catalog should fall back to project.yaml 3-digit pattern"
    )


def test_scan_adr_catalog_no_yaml_no_override_uses_default(tmp_path):
    """scan_adr_catalog without project.yaml and no override uses 4-digit default."""
    adr_dir = tmp_path / "docs" / "adr"
    adr_dir.mkdir(parents=True)
    (adr_dir / "ADR-0001-test.md").write_text("# test")
    (adr_dir / "ADR-040-test.md").write_text("# ignored")

    result = scan_adr_catalog(tmp_path)
    assert set(result.keys()) == {"ADR-0001"}


# ============================================================================
# Shared ADR discovery: single source for arch-audit + adr_catalog
# (fix-arch-audit-adr-pattern-hardcoded)
# ============================================================================

import json as _json


def _write_handoff(root: Path, **fields) -> None:
    state = root / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    (state / ".arch-handoff.json").write_text(_json.dumps(fields), encoding="utf-8")


def test_discover_adr_files_lowercase_handoff(tmp_path):
    from skills._lib.adr_catalog import discover_adr_files

    adr_dir = _make_adr_dir(tmp_path)
    (adr_dir / "adr-0001-x.md").write_text("# x", encoding="utf-8")
    _write_handoff(tmp_path, adr_dir="docs/adr", adr_pattern="adr-*.md")
    found_dir, files, used = discover_adr_files(tmp_path)
    assert found_dir == adr_dir
    assert [f.name for f in files] == ["adr-0001-x.md"]
    assert used == "adr-*.md"


def test_discover_adr_files_fallback_missing_handoff(tmp_path):
    from skills._lib.adr_catalog import discover_adr_files

    adr_dir = _make_adr_dir(tmp_path)
    (adr_dir / "adr-0001-x.md").write_text("# x", encoding="utf-8")
    _, files, used = discover_adr_files(tmp_path)
    assert [f.name for f in files] == ["adr-0001-x.md"]
    assert used == "adr-*.md"


def test_discover_adr_files_fallback_empty_and_invalid_pattern(tmp_path):
    from skills._lib.adr_catalog import discover_adr_files

    adr_dir = _make_adr_dir(tmp_path)
    (adr_dir / "adr-0001-x.md").write_text("# x", encoding="utf-8")
    for bad in ("", "^adr-\\d{4}"):
        _write_handoff(tmp_path, adr_dir="docs/adr", adr_pattern=bad)
        _, files, _ = discover_adr_files(tmp_path)
        assert len(files) == 1, f"should fall back to candidate probing for {bad!r}"


def test_discover_adr_files_mixed_candidates_take_uppercase(tmp_path):
    from skills._lib.adr_catalog import discover_adr_files

    adr_dir = _make_adr_dir(tmp_path)
    (adr_dir / "ADR-0001-x.md").write_text("# x", encoding="utf-8")
    (adr_dir / "ADR-0002-y.md").write_text("# y", encoding="utf-8")
    (adr_dir / "adr-0003-z.md").write_text("# z", encoding="utf-8")
    _, files, used = discover_adr_files(tmp_path)
    assert used == "ADR-*.md"
    assert [f.name for f in files] == ["ADR-0001-x.md", "ADR-0002-y.md"]


def test_scan_adr_catalog_lowercase_repo_uses_discovery(tmp_path):
    adr_dir = _make_adr_dir(tmp_path)
    (adr_dir / "adr-0001-x.md").write_text("---\ntitle: X\n---\n# X\n", encoding="utf-8")
    _write_handoff(tmp_path, adr_dir="docs/adr", adr_pattern="adr-*.md")
    assert set(scan_adr_catalog(tmp_path).keys()) == {"ADR-0001"}
