"""Shared ADR catalog scanner.

Extracted from populate-roadmap-from-arch v1.1 (populate_lib.py::catalog_sources)
so that both the standalone skill and guide-arch Phase 6 (four-mode incremental
update, move-populate-roadmap-into-guide-arch) share one ADR discovery layer.

Public API:
  AdrMeta                                       -> dataclass
  scan_adr_catalog(project_root, adr_dir)       -> dict[str, AdrMeta]

Stdlib only (hashlib / json / pathlib / dataclasses / re).
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

ADR_PATTERN = re.compile(r"^ADR-(\d{4})-.*\.md$")

# Candidate glob sequence when no usable adr_pattern is available (in order).
_ADR_CANDIDATE_GLOBS = ("ADR-*.md", "adr-*.md")


def _read_arch_handoff_doc(project_root: Path) -> dict:
    path = Path(project_root) / ".rddf" / "state" / ".arch-handoff.json"
    if not path.is_file():
        return {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return {}
    return doc if isinstance(doc, dict) else {}


def discover_adr_files(
    project_root: Path,
    adr_dir: Optional[str] = None,
    adr_pattern: Optional[str] = None,
) -> tuple[Path, list[Path], Optional[str]]:
    """Single ADR-file discovery, shared by doctor arch-audit and adr_catalog.

    Returns ``(adr_dir_path, sorted_files, pattern_used)``.
    Directory source: explicit ``adr_dir`` > handoff ``adr_dir`` > ``docs/adr``.
    Pattern source: explicit ``adr_pattern`` > handoff ``adr_pattern`` (only
    when it looks like a glob and yields hits) > candidate glob sequence
    ``ADR-*.md`` → ``adr-*.md`` (first one with hits).
    Missing dir / no hits yields an empty file list (never raises).
    """
    root = Path(project_root)
    handoff = _read_arch_handoff_doc(root)
    rel_dir = adr_dir
    if not (isinstance(rel_dir, str) and rel_dir.strip()):
        rel_dir = handoff.get("adr_dir")
    if not (isinstance(rel_dir, str) and rel_dir.strip()):
        rel_dir = "docs/adr"
    dir_path = root / rel_dir
    if not dir_path.is_dir():
        return dir_path, [], None

    candidates = []
    if isinstance(adr_pattern, str) and adr_pattern.strip():
        candidates.append(adr_pattern.strip())
    handoff_pattern = handoff.get("adr_pattern")
    if isinstance(handoff_pattern, str) and handoff_pattern.strip():
        candidates.append(handoff_pattern.strip())

    for pattern in candidates:
        if not any(ch in pattern for ch in "*?["):
            continue  # regex-shaped string is not a usable glob
        try:
            hits = sorted(p for p in dir_path.glob(pattern) if p.is_file())
        except (ValueError, OSError):
            hits = []
        if hits:
            return dir_path, hits, pattern

    for cand in _ADR_CANDIDATE_GLOBS:
        hits = sorted(p for p in dir_path.glob(cand) if p.is_file())
        if hits:
            return dir_path, hits, cand

    return dir_path, [], None


@dataclass
class AdrMeta:
    """One ADR file's catalog metadata."""
    adr_id: str                    # e.g. "ADR-0001"
    file_path: Path                # absolute path to the ADR file
    file_hash: str                 # sha256 hex digest of file content
    title: str                     # from YAML frontmatter ("" if absent)
    status: str                    # from YAML frontmatter ("未知" if absent)
    phase: Optional[str] = None    # from YAML frontmatter (optional)
    category: Optional[str] = None  # from YAML frontmatter (optional)


def _parse_frontmatter(text: str) -> dict:
    """Minimal YAML frontmatter parser for flat key: value fields."""
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    out = {}
    for line in text[3:end].strip().splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            out[k.strip()] = v.strip()
    return out


def scan_adr_catalog(
    project_root: Path,
    adr_dir: Optional[str] = None,
    adr_pattern: Optional[str] = None,
) -> dict[str, AdrMeta]:
    """Scan {project_root}/{adr_dir}/ADR-*.md, return {adr_id: AdrMeta}.

    Files not matching the ADR pattern (e.g. README.md) are skipped.
    A missing directory yields an empty dict.

    Args:
        project_root: Project root path.
        adr_dir: ADR directory relative to project_root (default "docs/adr").
        adr_pattern: Optional regex pattern overriding the default 4-digit
            pattern (^ADR-(\\d{4})-.*\\.md$). Useful for projects with shorter
            or longer ADR numbering (e.g. ChipForge uses 3-digit: ^ADR-(\\d{3})).

    Pattern resolution priority (per complete-project-yaml-config-gaps M4 Task 4.1/4.4):
        1. explicit adr_pattern argument
        2. .rddf/project.yaml adr.pattern (if file exists)
        3. arch-handoff adr_regex (passed via arch_pattern param, see _resolve_adr_pattern)
        4. default 4-digit pattern (ADR_PATTERN)
    """
    if adr_pattern is None:
        adr_pattern = _read_project_yaml_adr_pattern(project_root)
    out: dict[str, AdrMeta] = {}
    if adr_pattern:
        root = Path(project_root) / (adr_dir or "docs/adr")
        if not root.is_dir():
            return out
        pattern = re.compile(adr_pattern)
        files = sorted(root.glob("ADR-*.md"))
    else:
        root, files, _used = discover_adr_files(project_root, adr_dir=adr_dir)
        if not root.is_dir():
            return out
        pattern = re.compile(ADR_PATTERN.pattern, re.IGNORECASE)
    for f in files:
        m = pattern.match(f.name)
        if not m:
            continue
        adr_id = f"ADR-{m.group(1)}"
        text = f.read_text(encoding="utf-8", errors="replace")
        meta = _parse_frontmatter(text)
        out[adr_id] = AdrMeta(
            adr_id=adr_id,
            file_path=f,
            file_hash=hashlib.sha256(text.encode("utf-8")).hexdigest(),
            title=meta.get("title", ""),
            status=meta.get("status", "未知"),
            phase=meta.get("phase") or None,
            category=meta.get("category") or None,
        )
    return out


def _read_project_yaml_adr_pattern(project_root: Path) -> Optional[str]:
    """Read .rddf/project.yaml adr.pattern (Python regex) if present.

    Per complete-project-yaml-config-gaps M4 Task 4.4: arch-handoff may be
    missing (first-run, partial setup). Fall back to project.yaml directly.
    Returns None if project.yaml absent or corrupt (graceful).
    """
    import yaml
    project_yaml = Path(project_root) / ".rddf" / "project.yaml"
    if not project_yaml.is_file():
        return None
    try:
        with project_yaml.open(encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        return cfg.get("adr", {}).get("pattern")
    except (yaml.YAMLError, OSError):
        return None


def _read_arch_handoff_adr_regex(project_root: Path) -> Optional[str]:
    """Read .rddf/state/.arch-handoff.json adr_regex (Python regex) if present.

    Per complete-project-yaml-config-gaps M4 Task 4.2: arch-handoff carries
    the Python regex (v2 schema) so populate_lib can pass it through to
    scan_adr_catalog. Returns None if arch-handoff absent or has no adr_regex.
    """
    arch_handoff = Path(project_root) / ".rddf" / "state" / ".arch-handoff.json"
    if not arch_handoff.is_file():
        return None
    try:
        with arch_handoff.open(encoding="utf-8") as f:
            doc = json.load(f)
        return doc.get("adr_regex")
    except (json.JSONDecodeError, OSError):
        return None


def _resolve_adr_pattern_for_caller(
    project_root: Path,
    explicit: Optional[str] = None,
) -> Optional[str]:
    """Resolve adr_pattern via 4-step priority chain.

    Per complete-project-yaml-config-gaps M4 Task 4.2:
        1. explicit argument (highest priority, e.g. CLI flag)
        2. arch-handoff adr_regex field (v2 schema)
        3. project.yaml adr.pattern (fallback)
        4. None (caller should use ADR_PATTERN default)

    Returns the resolved pattern string or None if no source found.
    Caller passes the result to scan_adr_catalog(adr_pattern=...).
    """
    if explicit is not None:
        return explicit
    arch_pattern = _read_arch_handoff_adr_regex(project_root)
    if arch_pattern is not None:
        return arch_pattern
    return _read_project_yaml_adr_pattern(project_root)
