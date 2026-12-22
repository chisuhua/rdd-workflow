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
from _lib.review_debt_checker import (  # noqa: E402
    REVIEW_DEBT_EXEMPTIONS_REL as _EXEMPTIONS_REL,
    _TODO_PATTERN,
    _VOCABULARY_FILES,
    _is_valid_exemption,
    _load_exemptions,
    classify_marker,
    is_allowed_repo_exemption,
    is_forbidden_repo_exemption,
    stale_vocabulary_entries,
)

_SCAN_EXTENSIONS = (".py", ".sh", ".bats")
_SKIP_TOP_DIRS = (".rddf", "node_modules", "__pycache__", ".git",
                   "third_party", "vendor", "external")

_CATEGORY = "review-debt"


# Input-surface differences from the P2.5 gate are deliberate (ADR-0014
# decision 6 boundary 2): the judgement predicate lives in `_lib`, the scan
# surface stays doctor-specific and is documented in
# `docs/architecture/improvement-check-mechanisms.md`.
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
            try:
                text = source_file.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for line_no, line in enumerate(text.splitlines(), start=1):
                if not _TODO_PATTERN.search(line):
                    continue
                if classify_marker(line, rel_path, exemptions) != "debt":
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
    valid_exemptions = {e for e in exemptions if is_allowed_repo_exemption(e)}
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
        if not _is_valid_exemption(entry):
            findings.append(Finding(
                severity=Severity.WARNING,
                category=_CATEGORY,
                file=_EXEMPTIONS_REL,
                line=None,
                snippet=entry,
                fix_hint=f"豁免条目已不再命中 —— 可清理：从清单删除 {entry}",
            ))
        elif is_forbidden_repo_exemption(entry):
            findings.append(Finding(
                severity=Severity.WARNING,
                category=_CATEGORY,
                file=_EXEMPTIONS_REL,
                line=None,
                snippet=entry,
                fix_hint=f"豁免条目不得指向检查机械自身（_lib/、skills/rdd-builder/、skills/rdd-doctor/）—— 从清单删除 {entry}",
            ))
        elif entry not in flagged_paths:
            findings.append(Finding(
                severity=Severity.WARNING,
                category=_CATEGORY,
                file=_EXEMPTIONS_REL,
                line=None,
                snippet=entry,
                fix_hint=f"豁免条目已不再命中 —— 可清理：从清单删除 {entry}",
            ))
    for rel in stale_vocabulary_entries(project_root):
        findings.append(Finding(
            severity=Severity.WARNING,
            category=_CATEGORY,
            file=rel,
            line=None,
            snippet=rel,
            fix_hint=f"词表条目已不含 TODO 字样 —— 可清理：从 _VOCABULARY_FILES 删除 {rel}",
        ))
    return findings