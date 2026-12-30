"""Unit tests for validate_delta_targets.py.

CONTRACT (mirrors openspec, verified against @fission-ai/openspec 1.14.3):
the target capability of a delta is the delta file's path RELATIVE TO
`openspec/changes/<change>/specs/` — `specs/<cap>/spec.md` is applied to
`openspec/specs/<cap>/spec.md`. A `modifies:` / `target:` marker inside a
requirement body is NOT honoured by openspec (it is prose) ⇒ it can never
redirect the target; when it names a different capability it is a conflict.
MODIFIED and RENAMED require the target spec to exist; ADDED does not.

TWO TEST STYLES, ON PURPOSE:
  * the CLI tests drive the script as a SUBPROCESS — that IS the contract the
    archive path uses;
  * the in-process tests call the module directly, because coverage.py cannot
    see subprocess execution ⇒ without them this file's coverage would stay at
    0.0 and the per-file ratchet would protect nothing.
"""
import pytest
import subprocess
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from _lib.validate_delta_targets import (  # noqa: E402
    discover_delta_specs,
    extract_declared_target,
    find_change_dir,
    find_main_specs_dirs,
    parse_delta_sections,
    validate_delta_targets,
)


VALIDATOR_SCRIPT = Path(__file__).parent.parent.parent / "_lib" / "validate_delta_targets.py"


def run_validator(change_dir: Path, change_name: str, *extra: str) -> tuple[int, str]:
    result = subprocess.run(
        ["python3", str(VALIDATOR_SCRIPT), change_name, *extra],
        capture_output=True, text=True, cwd=change_dir,
    )
    return result.returncode, result.stdout + result.stderr


def setup_change_with_spec(tmp_path: Path, cap_name: str, spec_content: str,
                            main_specs: Optional[dict] = None) -> Path:
    """Create change dir + spec.md + optional main specs/.

    `cap_name` may be a nested relative path ("area/cap") — openspec supports
    nested delta layouts and maps them to the same relative path under
    openspec/specs/.
    """
    change = tmp_path / f"openspec/changes/test-change/specs/{cap_name}"
    change.mkdir(parents=True)
    (change / "spec.md").write_text(spec_content)
    if main_specs:
        for ms_name, ms_content in main_specs.items():
            ms = tmp_path / f"openspec/specs/{ms_name}"
            ms.mkdir(parents=True)
            (ms / "spec.md").write_text(ms_content)
    return tmp_path


# ---------------------------------------------------------------------------
# ADDED — a new capability legitimately has no main spec yet
# ---------------------------------------------------------------------------

def test_added_section_passes_when_no_main_spec(tmp_path):
    setup_change_with_spec(tmp_path, "new-cap", """\
# new-cap Specification
## ADDED Requirements
### Requirement: x
Body.
""")
    rc, _ = run_validator(tmp_path, "test-change")
    assert rc == 0  # ADDED is OK without main spec


# ---------------------------------------------------------------------------
# MODIFIED — the target is the delta's own directory
# ---------------------------------------------------------------------------

def test_modified_section_fails_when_target_spec_missing(tmp_path):
    setup_change_with_spec(tmp_path, "new-cap", """\
# new-cap Specification
## MODIFIED Requirements
### Requirement: x
Body modifying nonexistent-target.
""")
    rc, out = run_validator(tmp_path, "test-change")
    assert rc == 1
    assert "nonexistent-target" in out or "MODIFIED" in out


def test_modified_section_passes_when_target_spec_exists(tmp_path):
    """The target is the delta's DIRECTORY — the main spec must be that one."""
    setup_change_with_spec(
        tmp_path, "new-cap",
        spec_content="""\
# new-cap Specification
## MODIFIED Requirements
### Requirement: x

modifies: new-cap

Body modifying new-cap.
""",
        main_specs={"new-cap": "# new-cap Specification\n## Purpose\nTBD\n"},
    )
    rc, out = run_validator(tmp_path, "test-change")
    assert rc == 0, out


def test_body_marker_does_not_redirect_the_target(tmp_path):
    """A `modifies:` marker cannot move the target (openspec ignores it).

    v1 resolved the target from the marker ⇒ this delta was judged against
    `existing-target` and PASSED, while openspec would have applied it to
    `new-cap` (which does not exist) and aborted the archive.
    """
    setup_change_with_spec(
        tmp_path, "new-cap",
        spec_content="""\
# new-cap Specification
## MODIFIED Requirements
### Requirement: x

modifies: existing-target

Body.
""",
        main_specs={"existing-target": "# existing-target Specification\n## Purpose\nTBD\n"},
    )
    rc, out = run_validator(tmp_path, "test-change")
    assert rc == 1, "marker must not redirect the target away from the delta's directory"
    assert "new-cap" in out


def test_body_marker_contradicting_the_directory_is_a_conflict(tmp_path):
    """A marker naming a different capability is reported, not ignored."""
    setup_change_with_spec(
        tmp_path, "new-cap",
        spec_content="""\
# new-cap Specification
## MODIFIED Requirements
### Requirement: x

modifies: other-cap

Body.
""",
        main_specs={"new-cap": "# new-cap Specification\n## Purpose\nTBD\n",
                    "other-cap": "# other-cap Specification\n## Purpose\nTBD\n"},
    )
    rc, out = run_validator(tmp_path, "test-change")
    assert rc == 1
    assert "other-cap" in out


def test_added_marker_contradicting_the_directory_is_a_conflict(tmp_path):
    """An ADDED delta whose marker names another capability is a conflict too.

    openspec applies an ADDED delta by creating the capability the delta sits
    at; the marker is ignored ⇒ the author would get a NEW capability instead
    of the one they meant.
    """
    setup_change_with_spec(
        tmp_path, "new-cap",
        spec_content="""\
# new-cap Specification
## ADDED Requirements
### Requirement: x

modifies: other-cap

Body.
""",
        main_specs={"other-cap": "# other-cap Specification\n## Purpose\nTBD\n"},
    )
    rc, out = run_validator(tmp_path, "test-change")
    assert rc == 1
    assert "other-cap" in out


# ---------------------------------------------------------------------------
# RENAMED — renames a REQUIREMENT inside the target capability
# ---------------------------------------------------------------------------
def test_renamed_section_fails_when_target_spec_missing(tmp_path):
    setup_change_with_spec(tmp_path, "new-cap", """\
# new-cap Specification
## RENAMED Requirements
### Requirement: old-name -> new-name
Body.
""")
    rc, out = run_validator(tmp_path, "test-change")
    assert rc == 1
    assert "RENAMED" in out or "new-cap" in out


def test_renamed_section_passes_when_target_spec_exists(tmp_path):
    """The renamed thing is a requirement in the target capability — only the
    capability's existence is this guard's business."""
    setup_change_with_spec(
        tmp_path, "new-cap",
        spec_content="""\
# new-cap Specification
## RENAMED Requirements
### Requirement: old-name -> new-name
Body.
""",
        main_specs={"new-cap": "# new-cap Specification\n## Requirements\n"
                                "### Requirement: old-name\nBody.\n"},
    )
    rc, out = run_validator(tmp_path, "test-change")
    assert rc == 0, out


# ---------------------------------------------------------------------------
# Layout — nested deltas and the specs/-root file openspec never merges
# ---------------------------------------------------------------------------

def test_nested_delta_layout_resolves_to_nested_target(tmp_path):
    """`specs/<area>/<cap>/spec.md` targets `openspec/specs/<area>/<cap>/spec.md`."""
    setup_change_with_spec(
        tmp_path, "area/cap",
        spec_content="""\
# cap Specification
## MODIFIED Requirements
### Requirement: x
Body.
""",
        main_specs={"area/cap": "# cap Specification\n## Purpose\nTBD\n"},
    )
    rc, out = run_validator(tmp_path, "test-change")
    assert rc == 0, out


def test_nested_delta_layout_fails_when_nested_target_missing(tmp_path):
    setup_change_with_spec(
        tmp_path, "area/cap",
        spec_content="""\
# cap Specification
## MODIFIED Requirements
### Requirement: x
Body.
""",
        main_specs={"cap": "# cap Specification\n## Purpose\nTBD\n"},
    )
    rc, out = run_validator(tmp_path, "test-change")
    assert rc == 1
    assert "area/cap" in out


def test_delta_directly_at_specs_root_is_ignored(tmp_path):
    """openspec never merges `specs/spec.md` (it needs >=1 path segment)."""
    specs_root = tmp_path / "openspec/changes/test-change/specs"
    specs_root.mkdir(parents=True)
    (specs_root / "spec.md").write_text("""\
## MODIFIED Requirements
### Requirement: x
Body.
""")
    rc, out = run_validator(tmp_path, "test-change")
    assert rc == 0, out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def test_root_option_resolves_against_an_explicit_root(tmp_path):
    """--root lets the caller point at the project root from any cwd."""
    setup_change_with_spec(
        tmp_path, "new-cap",
        spec_content="""\
## MODIFIED Requirements
### Requirement: x
Body.
""",
        main_specs={"new-cap": "# new-cap Specification\n## Purpose\nTBD\n"},
    )
    rc, out = run_validator(tmp_path, "test-change", "--root", str(tmp_path))
    assert rc == 0, out


def test_v2_g_gpu_client_meyers_fallback_regression(tmp_path):
    """Regression test: v2 spec had MODIFIED section for non-existent capability.
    This validator MUST catch it before archive abort."""
    setup_change_with_spec(tmp_path, "shim-default-init-fallback", """\
# shim-default-init-fallback Specification
## MODIFIED Requirements
### Requirement: shim functions return SUCCESS instead of NOT_INITIALIZED
Body.
""")
    rc, out = run_validator(tmp_path, "test-change")
    assert rc == 1
    assert "MODIFIED" in out


# ---------------------------------------------------------------------------
# In-process tests — the same contract, exercised directly (coverage-visible)
# ---------------------------------------------------------------------------

def test_discover_delta_specs_returns_relative_ids(tmp_path):
    setup_change_with_spec(tmp_path, "flat-cap", "## ADDED Requirements\n### Requirement: x\nB.\n")
    setup_change_with_spec(tmp_path, "area/nested-cap", "## ADDED Requirements\n### Requirement: x\nB.\n")
    change_dir = tmp_path / "openspec/changes/test-change"
    found = dict(discover_delta_specs(change_dir))
    assert set(found) == {"flat-cap", "area/nested-cap"}
    assert all(p.name == "spec.md" for p in found.values())


def test_discover_delta_specs_skips_dot_directories(tmp_path):
    setup_change_with_spec(tmp_path, ".hidden/cap", "## ADDED Requirements\n### Requirement: x\nB.\n")
    change_dir = tmp_path / "openspec/changes/test-change"
    assert discover_delta_specs(change_dir) == []


def test_discover_delta_specs_on_change_without_specs_dir(tmp_path):
    change_dir = tmp_path / "openspec/changes/test-change"
    change_dir.mkdir(parents=True)
    assert discover_delta_specs(change_dir) == []


def test_extract_declared_target_reads_the_marker(tmp_path):
    setup_change_with_spec(tmp_path, "cap", """\
## MODIFIED Requirements
### Requirement: x

modifies: cap

Body.
""")
    change_dir = tmp_path / "openspec/changes/test-change"
    spec_md = discover_delta_specs(change_dir)[0][1]
    bodies = parse_delta_sections(spec_md)["MODIFIED"]
    assert extract_declared_target(bodies[0]) == "cap"


def test_extract_declared_target_returns_none_without_marker(tmp_path):
    setup_change_with_spec(tmp_path, "cap", """\
## MODIFIED Requirements
### Requirement: x
Body.
""")
    change_dir = tmp_path / "openspec/changes/test-change"
    spec_md = discover_delta_specs(change_dir)[0][1]
    bodies = parse_delta_sections(spec_md)["MODIFIED"]
    assert extract_declared_target(bodies[0]) is None


def test_parse_delta_sections_collects_added_bodies(tmp_path):
    setup_change_with_spec(tmp_path, "cap", """\
## ADDED Requirements
### Requirement: x

modifies: cap

Body.
""")
    change_dir = tmp_path / "openspec/changes/test-change"
    spec_md = discover_delta_specs(change_dir)[0][1]
    assert len(parse_delta_sections(spec_md)["ADDED"]) == 1


def test_validate_delta_targets_in_process_pass(tmp_path):
    setup_change_with_spec(
        tmp_path, "cap",
        "## MODIFIED Requirements\n### Requirement: x\nBody.\n",
        main_specs={"cap": "# cap\n## Purpose\nTBD\n"},
    )
    assert validate_delta_targets("test-change", tmp_path) == 0


def test_validate_delta_targets_in_process_fail(tmp_path):
    setup_change_with_spec(
        tmp_path, "cap", "## MODIFIED Requirements\n### Requirement: x\nBody.\n",
    )
    assert validate_delta_targets("test-change", tmp_path) == 1


def test_validate_delta_targets_in_process_without_specs_dir(tmp_path):
    change_dir = tmp_path / "openspec/changes/test-change"
    change_dir.mkdir(parents=True)
    assert validate_delta_targets("test-change", tmp_path) == 0


def test_find_change_dir_exits_for_unknown_change(tmp_path):
    (tmp_path / "openspec/changes").mkdir(parents=True)
    with pytest.raises(SystemExit):
        find_change_dir("nope", tmp_path)


def test_find_main_specs_dirs_lists_only_real_capabilities(tmp_path):
    (tmp_path / "openspec/specs/with-spec").mkdir(parents=True)
    (tmp_path / "openspec/specs/with-spec/spec.md").write_text("# s\n")
    (tmp_path / "openspec/specs/no-spec").mkdir(parents=True)
    assert find_main_specs_dirs(tmp_path) == {"with-spec"}
