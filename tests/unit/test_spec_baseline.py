"""Unit tests for `_lib/spec_baseline.py`.

Covers: promotion gap detection, structural validation of effective specs,
allowlist config via `.rddf/project.yaml` (custom + default path), stale
exemptions, multi-delta info, and config/structure error classes.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

import _lib.spec_baseline as spec_baseline  # noqa: E402


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _archive(project_root: Path, change: str, cap: str) -> None:
    _write(
        project_root / "openspec" / "changes" / "archive" / change / "specs" / cap / "spec.md",
        "## ADDED Requirements\n\n### Requirement: X\n",
    )


def _effective(project_root: Path, cap: str, *, purpose: bool = True,
               requirements: bool = True, extra: str = "") -> None:
    body = "# Spec\n\n"
    if purpose:
        body += "## Purpose\n\nFoo.\n\n"
    if requirements:
        body += "## Requirements\n\n### Requirement: X\n\nFoo.\n"
    body += extra
    _write(project_root / "openspec" / "specs" / cap / "spec.md", body)


def _write_yaml(project_root: Path, text: str) -> None:
    _write(project_root / ".rddf" / "project.yaml", text)


# ---------------------------------------------------------------------------
# baseline evaluation
# ---------------------------------------------------------------------------

def test_no_archive_is_ok(tmp_path: Path) -> None:
    (tmp_path / "openspec" / "specs").mkdir(parents=True)
    result = spec_baseline.evaluate(str(tmp_path))
    assert result.ok
    assert result.caps == {}
    assert result.unexempted == []
    assert result.structural == []


def test_promoted_capability_is_ok(tmp_path: Path) -> None:
    _archive(tmp_path, "2026-01-01-x", "foo")
    _effective(tmp_path, "foo")
    result = spec_baseline.evaluate(str(tmp_path))
    assert result.ok
    assert result.missing == []
    assert result.structural == []


def test_missing_effective_spec_is_unexempted(tmp_path: Path) -> None:
    _archive(tmp_path, "2026-01-01-x", "foo")
    (tmp_path / "openspec" / "specs").mkdir(parents=True)
    result = spec_baseline.evaluate(str(tmp_path))
    assert not result.ok
    assert result.missing == ["foo"]
    assert result.unexempted == ["foo"]


def test_multiple_changes_same_capability_recorded(tmp_path: Path) -> None:
    _archive(tmp_path, "2026-01-01-a", "foo")
    _archive(tmp_path, "2026-01-02-b", "foo")
    _effective(tmp_path, "foo")
    result = spec_baseline.evaluate(str(tmp_path))
    assert result.ok
    assert result.multi == {"foo": 2}


def test_structural_missing_purpose(tmp_path: Path) -> None:
    _archive(tmp_path, "2026-01-01-x", "foo")
    _effective(tmp_path, "foo", purpose=False)
    result = spec_baseline.evaluate(str(tmp_path))
    assert not result.ok
    assert any("缺 `## Purpose`" in p for p in result.structural)


def test_structural_missing_requirements(tmp_path: Path) -> None:
    _archive(tmp_path, "2026-01-01-x", "foo")
    _effective(tmp_path, "foo", requirements=False)
    result = spec_baseline.evaluate(str(tmp_path))
    assert not result.ok
    assert any("缺 `## Requirements`" in p for p in result.structural)


def test_structural_delta_header_rejected(tmp_path: Path) -> None:
    _archive(tmp_path, "2026-01-01-x", "foo")
    _effective(tmp_path, "foo", extra="\n## MODIFIED Requirements\n\n### Requirement: X\n")
    result = spec_baseline.evaluate(str(tmp_path))
    assert not result.ok
    assert any("delta 专属节" in p for p in result.structural)


def test_missing_specs_dir_is_structure_error(tmp_path: Path) -> None:
    with pytest.raises(spec_baseline.SpecBaselineStructureError):
        spec_baseline.evaluate(str(tmp_path))


# ---------------------------------------------------------------------------
# allowlist + config
# ---------------------------------------------------------------------------

def test_default_allowlist_exempts_missing_spec(tmp_path: Path) -> None:
    _archive(tmp_path, "2026-01-01-x", "foo")
    (tmp_path / "openspec" / "specs").mkdir(parents=True)
    _write(
        tmp_path / ".rddf" / "spec-baseline-allowlist.txt",
        "# header\nfoo\t2026-01-01-x\tlegacy\n",
    )
    result = spec_baseline.evaluate(str(tmp_path))
    assert result.ok
    assert result.unexempted == []
    assert result.allow == {"foo": "legacy"}


def test_configured_allowlist_path_is_used(tmp_path: Path) -> None:
    _archive(tmp_path, "2026-01-01-x", "foo")
    (tmp_path / "openspec" / "specs").mkdir(parents=True)
    _write(tmp_path / "tools" / "allowlist.txt", "foo\t2026-01-01-x\tlegacy\n")
    _write_yaml(
        tmp_path,
        "openspec:\n  spec_baseline:\n    allowlist: tools/allowlist.txt\n",
    )
    result = spec_baseline.evaluate(str(tmp_path))
    assert result.ok
    assert result.allowlist_path == tmp_path / "tools" / "allowlist.txt"
    assert "foo" in result.allow


def test_stale_allowlist_entries_reported(tmp_path: Path) -> None:
    _archive(tmp_path, "2026-01-01-x", "foo")
    _effective(tmp_path, "foo")
    _write(
        tmp_path / ".rddf" / "spec-baseline-allowlist.txt",
        "foo\t2026-01-01-x\tno longer missing\n",
    )
    result = spec_baseline.evaluate(str(tmp_path))
    assert result.ok
    assert result.stale == ["foo"]


@pytest.mark.parametrize(
    "yaml_text",
    [
        "openspec: [unclosed\n",
        "- just-a-list\n",
        "openspec: just-a-string\n",
        "openspec:\n  spec_baseline: just-a-string\n",
        "openspec:\n  spec_baseline:\n    allowlist: 42\n",
        'openspec:\n  spec_baseline:\n    allowlist: ""\n',
    ],
    ids=["bad-yaml", "top-list", "section-not-map", "sub-not-map", "non-str", "empty"],
)
def test_config_errors_raise(tmp_path: Path, yaml_text: str) -> None:
    _write_yaml(tmp_path, yaml_text)
    (tmp_path / "openspec" / "specs").mkdir(parents=True)
    with pytest.raises(spec_baseline.SpecBaselineConfigError):
        spec_baseline.evaluate(str(tmp_path))


def test_absent_allowlist_file_is_empty_not_error(tmp_path: Path) -> None:
    _archive(tmp_path, "2026-01-01-x", "foo")
    (tmp_path / "openspec" / "specs").mkdir(parents=True)
    result = spec_baseline.evaluate(str(tmp_path))
    assert result.allow == {}
    assert result.unexempted == ["foo"]
