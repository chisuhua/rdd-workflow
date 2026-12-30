#!/usr/bin/env python3
"""validate_delta_targets.py - Predict whether `openspec archive` will abort
because a MODIFIED/RENAMED delta targets a capability that does not exist.

WHAT THIS GUARDS
----------------
openspec refuses to apply a MODIFIED or RENAMED section to a capability whose
main spec does not exist ("target spec does not exist; only ADDED requirements
are allowed for new specs. MODIFIED and RENAMED operations require an existing
spec."). This script answers the same question BEFORE the archive runs, so a
bad delta is refused while it can still be fixed, instead of aborting halfway
through the merge.

TARGET RESOLUTION (mirrors openspec exactly)
---------------------------------------------
Verified against @fission-ai/openspec 1.14.3:

  * `dist/core/specs-apply.js::findSpecUpdates` builds the target as
    `path.join(mainSpecsDir, ...id.split('/'), 'spec.md')`, where `id` is the
    delta file's path RELATIVE TO `openspec/changes/<change>/specs/`
    (see `dist/utils/spec-discovery.js::discoverSpecFiles`, which yields
    `id = segments.join('/')`).
    => The delta's DIRECTORY PATH IS the target capability path:
       `specs/<cap>/spec.md` applies to `openspec/specs/<cap>/spec.md`, and a
       nested layout `specs/<area>/<cap>/spec.md` keeps the whole relative path.
  * A `spec.md` directly under `specs/` is never merged (openspec requires at
    least one path segment) => it is skipped here too.
  * A body marker (`modifies:` / `target:`) is NOT honoured by openspec - it is
    plain prose inside a requirement body. It can therefore never redirect the
    target. When it names a DIFFERENT capability than the delta's own
    directory, the delta would be applied to the wrong capability => that is
    reported as a conflict instead of being silently ignored.
  * ADDED needs no existing target (introducing a new capability is legal).
  * For RENAMED the renamed thing is a REQUIREMENT inside the target
    capability, not a capability name (openspec matches it by requirement name
    against the target spec). Only the target spec's existence is checked here.

Exit codes:
  0 = pass (no missing MODIFIED/RENAMED target, no marker conflict)
  1 = hard fail
  2 = usage error
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Optional

#: `## ADDED|MODIFIED|RENAMED|REMOVED Requirements`
_SECTION_RE = re.compile(r"^## (ADDED|MODIFIED|RENAMED|REMOVED) Requirements\s*$")
#: `### Requirement: ...`
_REQUIREMENT_RE = re.compile(r"^### Requirement:")
#: A body marker naming the capability the author believes they are modifying.
_MARKER_RE = re.compile(r"^\s*(?:modifies|target):\s*(\S+)")
#: How many leading body lines may carry the marker (the v1 rule's window).
_MARKER_SCAN_LINES = 5
#: Sections whose requirement bodies are collected (a body may carry a marker).
#: REMOVED is not among them: it names requirements to delete and carries no
#: authored content.
_BODY_SECTIONS = ("ADDED", "MODIFIED", "RENAMED")


def find_change_dir(change_name: str, search_root: Path) -> Path:
    changes_root = search_root / "openspec/changes"
    if not changes_root.exists():
        print(f"❌ Change '{change_name}' not found (no openspec/changes/ in {search_root})", file=sys.stderr)
        sys.exit(1)
    cand = changes_root / change_name
    if cand.is_dir():
        return cand
    print(f"❌ Change '{change_name}' not found in {changes_root}/", file=sys.stderr)
    sys.exit(1)


def find_main_specs_dirs(search_root: Path) -> set:
    """Main spec directories under openspec/specs/ (capability names)."""
    specs_root = search_root / "openspec/specs"
    if not specs_root.exists():
        return set()
    return {d.name for d in specs_root.iterdir() if d.is_dir() and (d / "spec.md").exists()}


def discover_delta_specs(change_dir: Path) -> list[tuple[str, Path]]:
    """Delta spec files under `<change>/specs/`, as (relative_id, path).

    Mirrors openspec's `discoverSpecFiles` exactly:
      * recursive, dot-entries skipped;
      * symlinked DIRECTORIES are not followed (a capability link is a
        deliberate openspec feature for the MAIN specs, not for deltas);
      * a symlinked `spec.md` IS picked up (it is resolved to a file);
      * only files named `spec.md` that have at least one path segment below
        `specs/` count — a `specs/spec.md` is never merged.
    """
    specs_root = change_dir / "specs"
    if not specs_root.is_dir():
        return []
    found: list[tuple[str, Path]] = []

    def walk(directory: Path, segments: list[str]) -> None:
        try:
            entries = sorted(directory.iterdir(), key=lambda p: p.name)
        except OSError:
            return
        for entry in entries:
            if entry.name.startswith("."):
                continue
            if entry.is_symlink():
                # openspec does not walk symlinked directories, but resolves a
                # symlinked spec.md.
                if entry.is_dir() or entry.name != "spec.md" or not entry.is_file():
                    continue
                if segments:
                    found.append(("/".join(segments), entry))
                continue
            if entry.is_dir():
                walk(entry, [*segments, entry.name])
            elif entry.name == "spec.md" and segments:
                found.append(("/".join(segments), entry))

    walk(specs_root, [])
    return sorted(found, key=lambda item: item[0])


def parse_delta_sections(spec_md: Path) -> dict:
    """Parse spec.md into sections. Return dict of section_name -> list of requirement body (list of lines).

    A requirement body is the line block from one `### Requirement:` header to the next
    section/requirement header. Empty placeholders like '(none)' or empty bodies are filtered out.
    """
    content = spec_md.read_text()
    sections: dict = {}
    current_section = None
    current_body: list = []
    placeholder_pattern = re.compile(r"^\(none\)\s*$", re.IGNORECASE)

    def is_placeholder(body: list) -> bool:
        non_empty = [ln for ln in body if ln.strip()]
        if not non_empty:
            return True
        return all(placeholder_pattern.match(ln.strip()) for ln in non_empty)

    for line in content.splitlines():
        m = _SECTION_RE.match(line)
        if m:
            if current_section in _BODY_SECTIONS and current_body and not is_placeholder(current_body):
                sections[current_section].append(current_body)
            current_section = m.group(1)
            sections[current_section] = []
            current_body = []
            continue
        m = _REQUIREMENT_RE.match(line)
        if m and current_section in _BODY_SECTIONS:
            if current_body and not is_placeholder(current_body):
                sections[current_section].append(current_body)
            current_body = [line]
            continue
        if current_section in _BODY_SECTIONS and current_body:
            current_body.append(line)
    if current_section in _BODY_SECTIONS and current_body and not is_placeholder(current_body):
        sections[current_section].append(current_body)
    return sections


def extract_declared_target(body_lines: list) -> Optional[str]:
    """The capability named by a body marker (`modifies:` / `target:`), if any.

    openspec ignores such a marker - it is prose inside the requirement body.
    It is still read here so that a marker pointing at a DIFFERENT capability
    than the delta's own directory can be reported as a conflict rather than
    silently mis-targeting the delta.
    """
    for line in body_lines[:_MARKER_SCAN_LINES]:
        m = _MARKER_RE.match(line)
        if m:
            return m.group(1)
    return None


def validate_delta_targets(change_name: str, search_root: Optional[Path] = None) -> int:
    if search_root is None:
        search_root = Path.cwd()
    change_dir = find_change_dir(change_name, search_root)
    specs_dir = change_dir / "specs"
    if not specs_dir.exists():
        print(f"ℹ️  {change_name}: no specs/ directory (pass)", file=sys.stderr)
        return 0

    main_specs = find_main_specs_dirs(search_root)

    failures = []
    for relative_id, spec_md in discover_delta_specs(change_dir):
        # The target is the delta's own path relative to specs/ - exactly what
        # openspec will write to.
        target_spec = search_root / "openspec" / "specs" / relative_id / "spec.md"
        target_exists = target_spec.is_file()
        sections = parse_delta_sections(spec_md)

        for section in ("MODIFIED", "RENAMED"):
            for body_lines in sections.get(section, []):
                if not target_exists:
                    available = sorted(main_specs) if main_specs else "(none)"
                    failures.append(
                        f"  ❌ {section} target '{relative_id}' not in main openspec/specs/\n"
                        f"     Available: {available}\n"
                        f"     Fix: either create openspec/specs/{relative_id}/spec.md, "
                        f"or move this requirement to ## ADDED Requirements"
                    )
                    break  # one report per delta is enough

        # A body marker naming another capability means the author expects a
        # target openspec will never write to.
        for section in ("MODIFIED", "RENAMED", "ADDED"):
            for body_lines in sections.get(section, []):
                declared = extract_declared_target(body_lines)
                if declared and declared != relative_id:
                    failures.append(
                        f"  ❌ body marker '{declared}:' contradicts the delta location "
                        f"'{relative_id}' (delta at specs/{relative_id}/spec.md)\n"
                        f"     openspec applies a delta to the path it sits at - the marker "
                        f"in the body is ignored, so this delta would modify "
                        f"'{relative_id}', not '{declared}'.\n"
                        f"     Fix: move the delta to specs/{declared}/ or drop the marker"
                    )

    if failures:
        print(f"\n❌ {change_name}: {len(failures)} delta target(s) invalid:", file=sys.stderr)
        for f in failures:
            print(f, file=sys.stderr)
        return 1

    print(f"✅ {change_name}: all MODIFIED/RENAMED targets valid")
    return 0


def main():
    parser = argparse.ArgumentParser(
        prog="validate_delta_targets.py",
        description="Verify a change's spec delta targets exist in main openspec/specs/.",
    )
    parser.add_argument("change_name", help="change name under openspec/changes/")
    parser.add_argument(
        "--root",
        default=None,
        help="project root to resolve openspec/ against (default: current directory)",
    )
    args = parser.parse_args()
    root = Path(args.root).resolve() if args.root else Path.cwd()
    sys.exit(validate_delta_targets(args.change_name, root))


if __name__ == "__main__":
    main()
