"""rdd-doctor category: review-debt (per add-rdd-doctor-coverage-completion).

Scans `.py / .sh / .bats` source files for un-ticketed TODO/FIXME/HACK
markers and emits WARNING Findings. Ticket-referenced markers
(`TODO(RDDF-123)`) are treated as resolved and silent.

Does NOT wrap `_lib.review_debt_checker.check_review_debt_recorded` —
that function is phase-2.5-specific (requires change_name +
execute_finished_at parameters for debt-file mtime check) and not a
generic diagnostic. Re-uses `_TODO_PATTERN` constant instead.

Scope (2026-11-18): the repo-wide scan used to flag the marker's own
vocabulary and its test fixtures — 52 warnings in this repository, **all**
by design (fixtures must contain unticketed markers for the detector tests
to be meaningful; the checkers and templates contain the words themselves).
A diagnostic that is 100% noise gets ignored, so three exclusions apply:

  * `tests/**`           — fixtures and assertions legitimately carry bare
                           markers; adding ticket ids would disable them.
  * `_VOCABULARY_FILES`  — files that contain the vocabulary BY DESIGN
                           (detector, ticket grammar, commit gate, templates).
  * `<TODO>` placeholders — angle-bracketed placeholder syntax, not a
                           leftover-work marker.

A TODO added to production code is still reported (see the unit test).

Severity: WARNING (action: add ticket id or remove marker).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import List

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from doctor_render import Finding, Severity
from _lib.review_debt_checker import _TODO_PATTERN  # noqa: E402


_TICKETED_PATTERN = re.compile(
    r"\b(?:TODO|FIXME|HACK|WORKAROUND)\s*\(\s*[a-zA-Z][\w-]*-\d+\s*\)"
)
_SCAN_EXTENSIONS = (".py", ".sh", ".bats")
_SKIP_TOP_DIRS = (".rddf", "node_modules", "__pycache__", ".git",
                   "third_party", "vendor", "external")

# Markers in tests/ are fixtures or assertions, never product debt.
_SKIP_PATH_PREFIXES = ("tests/",)

# Files that contain the marker vocabulary BY DESIGN. Each entry needs a
# reason: this list is an accountability ledger, not a dumping ground.
_VOCABULARY_FILES = {
    "_lib/review_debt_checker.py": "defines _TODO_PATTERN",
    "_lib/hook_whitelist.py": "parses ticket references (TODO(<ticket>))",
    "_lib/gate.py": "commit gate that scans diffs for markers",
    "skills/rdd-doctor/scripts/checks/review_debt_check.py": "this check itself",
    "skills/roadmap/scripts/objective_add.sh": "objective template emits TODO placeholders",
    "skills/add-improve/scripts/detect_cross_repo_impact.py": "template emits <!-- TODO: 由人类填写 -->",
}

# `<TODO>` / `<FIXME>` are placeholder syntax in document templates, not a
# marker left in code.
_PLACEHOLDER_PATTERN = re.compile(r"<(?:TODO|FIXME|HACK|WORKAROUND)>")

# Per-repo exemption list (top-level .rddf/, same shape as
# deferral-exemptions.txt). Format copied verbatim from the existing
# `load_exemptions`: one relative path per line, whole-line `#` comments,
# inline comments are NOT stripped.
_EXEMPTIONS_REL = ".rddf/review-debt-exemptions.txt"
_CATEGORY = "review-debt"


def _load_exemptions(project_root: Path) -> List[str]:
    path = project_root / _EXEMPTIONS_REL
    if not path.is_file():
        return []
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    out: List[str] = []
    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        out.append(line)
    return out


def _is_valid_exemption(entry: str) -> bool:
    """Reject absolute paths, traversal and Windows separators (fail-closed)."""
    if not entry or entry.startswith(("/", "\\")):
        return False
    if "\\" in entry:
        return False
    return ".." not in entry.split("/")


def _is_ticketed(line: str) -> bool:
    return bool(_TICKETED_PATTERN.search(line))


def _is_excluded(rel_path: str, exemptions: set[str] | None = None) -> bool:
    return (
        rel_path.startswith(_SKIP_PATH_PREFIXES)
        or rel_path in _VOCABULARY_FILES
        or (exemptions is not None and rel_path in exemptions)
    )


_VENDOR_DIRS_SWITCH = ("doctor", "review_debt", "vendor_dirs")


def _read_vendor_dirs(project_root: Path) -> set[str]:
    """Read project.yaml ``doctor.review_debt.vendor_dirs`` (extra vendor dirs)."""
    yaml_file = project_root / ".rddf" / "project.yaml"
    if not yaml_file.is_file():
        return set()
    try:
        import yaml

        cfg = yaml.safe_load(yaml_file.read_text(encoding="utf-8")) or {}
    except Exception:
        return set()
    node = cfg
    for key in _VENDOR_DIRS_SWITCH:
        node = node.get(key) if isinstance(node, dict) else None
        if node is None:
            return set()
    if not isinstance(node, list):
        return set()
    return {x for x in node if isinstance(x, str) and x.strip()}


def _scan_repo(project_root: Path,
               exemptions: set[str] | None = None,
               skip_top: set[str] | None = None) -> List[tuple[str, int, str]]:
    """Return (rel_path, line_no, marker_name) for each un-ticketed marker."""
    findings: List[tuple[str, int, str]] = []
    for ext in _SCAN_EXTENSIONS:
        for source_file in project_root.rglob(f"*{ext}"):
            rel = source_file.relative_to(project_root)
            if rel.parts[0] in _SKIP_TOP_DIRS or (
                skip_top is not None and rel.parts[0] in skip_top
            ):
                continue
            rel_path = str(rel)
            if _is_excluded(rel_path, exemptions):
                continue
            try:
                text = source_file.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for line_no, line in enumerate(text.splitlines(), start=1):
                if not _TODO_PATTERN.search(line):
                    continue
                if _is_ticketed(line):
                    continue
                if _PLACEHOLDER_PATTERN.search(line):
                    continue
                m = _TODO_PATTERN.search(line)
                marker = m.group(0) if m else "TODO"
                findings.append((rel_path, line_no, marker))
    return findings


def run(project_root: Path | None = None) -> List[Finding]:
    if project_root is None:
        import os
        project_root = Path(os.environ.get("RDDF_PROJECT_ROOT", "."))

    exemptions = _load_exemptions(project_root)
    valid_exemptions = {e for e in exemptions if _is_valid_exemption(e)}
    vendor_skip = _read_vendor_dirs(project_root)
    results = _scan_repo(project_root, exemptions=valid_exemptions, skip_top=vendor_skip)
    all_results = _scan_repo(project_root, skip_top=vendor_skip)
    findings: List[Finding] = []
    for rel_path, line_no, marker in results:
        findings.append(Finding(
            severity=Severity.WARNING,
            category="review-debt.unticketed-marker",
            file=rel_path,
            line=line_no,
            snippet=f"new {marker} marker at line {line_no} (no ticket id)",
            fix_hint=f"add ticket id (e.g. {marker}(RDDF-1234)) or remove marker",
        ))
    flagged_paths = {rel for rel, _, _ in all_results}
    for entry in exemptions:
        if entry in valid_exemptions and entry in flagged_paths:
            continue
        findings.append(Finding(
            severity=Severity.WARNING,
            category=_CATEGORY,
            file=_EXEMPTIONS_REL,
            line=None,
            snippet=entry,
            fix_hint=f"豁免条目已不再命中 —— 可清理：从清单删除 {entry}",
        ))
    return findings