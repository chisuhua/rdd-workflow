"""Deferral registration — the carrier for「另案立项」.

A deferral ("本次不做 / 另案立项") is a legitimate way to close work, but
without a **registration target** the deferred defect has no debt entry:
it can be deferred forever and nobody can see it coming back. Measured:
``fix-spec-v3-naming-sync.md:192`` recorded「另案立项」and the defect recurred
twice more (2026-11-26) with no improvement file to point at.

The convention (single source of truth for the wording):

    另案（已登记：<improvement-slug>）     ← the debt exists as an improvement
    另案（backlog：<topic>）               ← the debt exists as a backlog placeholder

Either form registers the deferral; a bare「另案」does **not** and is reported
by the ``deferral-registration`` doctor category.

The module owns both the wording list and the target grammar, so the
convention document, the scanner and the tests cannot drift apart.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

#: The deferral wordings this convention governs (grep-able anchors).
DEFERRAL_PHRASES: tuple[str, ...] = (
    "另案",
    "另立",
    "另行立项",
    "后续另案",
)

#: The two legal registration forms — a deferral MUST carry one of them.
REGISTERED_FORM = "另案（已登记：<improvement-slug>）"
BACKLOG_FORM = "另案（backlog：<topic>）"

#: A target marker on the same line as the deferral wording.
TARGET_MARKER_RE = re.compile(r"(?:已登记|backlog)\s*[:：]\s*[^）\n]+")

#: Where deferrals are scanned (documents only — never source comments).
SCAN_DIRS: tuple[str, ...] = (
    ".rddf/improvements",
    ".rddf/reviews",
)

#: The exemption list (existing noise, registered once — not silently ignored).
EXEMPTIONS_FILE = ".rddf/deferral-exemptions.txt"

#: Quote / code wrappers: a phrase inside them is a MENTION, not a deferral.
_QUOTE_PAIRS: tuple[tuple[str, str], ...] = (
    ("「", "」"),
    ("“", "”"),
    ('"', '"'),
    ("`", "`"),
)

#: Inline backtick slug candidates (kebab-case; existence is checked below).
_BACKTICK_SLUG_RE = re.compile(r"`([a-z0-9][a-z0-9-]{2,})`")


@dataclass(frozen=True)
class DeferralFinding:
    """One unregistered deferral."""

    path: str
    line: int
    phrase: str
    excerpt: str

    def as_dict(self) -> dict:
        return {
            "path": self.path,
            "line": self.line,
            "phrase": self.phrase,
            "excerpt": self.excerpt,
        }


def is_registered(line: str) -> bool:
    """True when the line carries a registration target."""
    return bool(TARGET_MARKER_RE.search(line))


def has_registration_target(line: str,
                            project_root: str | Path | None = None) -> bool:
    """True when the line carries a registration target.

    Accepted forms: 已登记：<slug> / backlog：<topic> markers, **or** (only
    when ``project_root`` is given) an inline backtick slug whose
    ``.rddf/improvements/<slug>.md`` really exists — a random backtick word
    is not a registration (the carrier must exist).
    """
    if is_registered(line):
        return True
    if project_root is None:
        return False
    root = Path(project_root)
    for match in _BACKTICK_SLUG_RE.finditer(line):
        slug = match.group(1)
        if (root / ".rddf" / "improvements" / f"{slug}.md").is_file():
            return True
    return False


def _is_enclosed(line: str, start: int, end: int) -> bool:
    """True when ``line[start:end]`` sits inside a quote / code wrapper."""
    before, after = line[:start], line[end:]
    for open_ch, close_ch in _QUOTE_PAIRS:
        i = before.rfind(open_ch)
        if i < 0:
            continue
        if close_ch in before[i + 1:]:
            continue  # the nearest opener is already closed before the phrase
        j = after.find(close_ch)
        if j < 0:
            continue
        if open_ch in after[:j]:
            continue  # a new opener appears before the closer
        return True
    return False


def _is_term_listing(line: str) -> bool:
    """A line enumerating ≥2 distinct deferral wordings is a terminology list."""
    masked = line
    found: set[str] = set()
    for phrase in sorted(DEFERRAL_PHRASES, key=len, reverse=True):
        if phrase in masked:
            found.add(phrase)
            masked = masked.replace(phrase, "\x00")
    return len(found) >= 2


def _has_bare_occurrence(line: str, phrase: str) -> bool:
    start = 0
    while True:
        i = line.find(phrase, start)
        if i < 0:
            return False
        if not _is_enclosed(line, i, i + len(phrase)):
            return True
        start = i + len(phrase)


def _bare_phrases_in(line: str) -> list[str]:
    """Deferral wordings BARE (unquoted) in a line, longest first.

    A mention is: the wording inside 「」 / “” / "" / backtick code, or a line
    that enumerates several wordings (a terminology list). The same document
    may still contain a bare, unquoted wording — that one IS a deferral.
    """
    if _is_term_listing(line):
        return []
    found = [p for p in DEFERRAL_PHRASES if _has_bare_occurrence(line, p)]
    return sorted(found, key=len, reverse=True)


def has_bare_phrase(line: str) -> bool:
    """True when the line USES a deferral wording (not merely mentions it)."""
    return bool(_bare_phrases_in(line))


def scan_text(text: str, path: str = "") -> list[DeferralFinding]:
    """Find unregistered, bare deferrals in a document body."""
    findings: list[DeferralFinding] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        phrases = _bare_phrases_in(line)
        if not phrases:
            continue
        if is_registered(line):
            continue
        findings.append(
            DeferralFinding(
                path=path,
                line=lineno,
                phrase=phrases[0],
                excerpt=line.strip()[:120],
            )
        )
    return findings


def _status_map(project_root: str | Path) -> dict[str, str]:
    """name -> raw ``状态`` value for every improvement file (one dir read)."""
    from _lib.state_reader import read_improvement_entries

    try:
        entries = read_improvement_entries(str(project_root))
    except Exception:  # noqa: BLE001 — a diagnostic must not crash on bad state
        return {}
    return {
        e.get("name"): str(e.get("status") or "")
        for e in entries
        if isinstance(e, dict) and e.get("name")
    }


def _is_terminal_rel(rel: str, statuses: dict[str, str]) -> bool:
    """Terminal rule keyed on the relpath (see ``is_terminal_document``)."""
    from _lib.dashboard.improvement_status import classify_improvement_status

    rel = rel.replace(os.sep, "/")
    if rel.startswith(".rddf/reviews/"):
        # Debt receipts (``.rddf/reviews/debt/**``) are LIVE debt carriers per
        # ADR-0014 D6 (chosen b1) — the deferral scanner must still report
        # them; the rest of the reviews surface is historical audit trail.
        return not rel.startswith(".rddf/reviews/debt/")
    if rel.startswith(".rddf/improvements/"):
        name = os.path.basename(rel)
        if name.endswith(".md"):
            name = name[:-3]
        is_terminal, label = classify_improvement_status(statuses.get(name, ""))
        return bool(is_terminal) or label == "已推迟"
    return False


def is_terminal_document(path: str | Path, project_root: str | Path,
                         statuses: dict[str, str] | None = None) -> bool:
    """True when a scanned document is a closed / historical record.

    - ``.rddf/reviews/**`` → always historical (activity is decided by the
      improvements surface only) **except** ``.rddf/reviews/debt/**`` —
      debt receipts are live carriers (ADR-0014 D6) and stay active.
    - ``.rddf/improvements/*.md`` → reuse ``classify_improvement_status``
      (the single terminal vocabulary); terminal **or** the explicit-deferral
      label ``已推迟`` is silent.
    - Missing / unparseable ``状态`` → False (fail-closed: still reported).
    """
    p = Path(str(path))
    if not p.is_absolute():
        p = Path(str(project_root)) / p
    rel = os.path.relpath(str(p), str(project_root)).replace(os.sep, "/")
    if statuses is None:
        statuses = _status_map(project_root)
    return _is_terminal_rel(rel, statuses)


def _scan_lines(text: str, rel: str,
                project_root: str | Path | None) -> list[DeferralFinding]:
    """Effective scan for one document (bare phrases + registration target)."""
    findings: list[DeferralFinding] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        phrases = _bare_phrases_in(line)
        if not phrases:
            continue
        if has_registration_target(line, project_root):
            continue
        findings.append(
            DeferralFinding(
                path=rel,
                line=lineno,
                phrase=phrases[0],
                excerpt=line.strip()[:120],
            )
        )
    return findings


def _partition_project(project_root: str | Path,
                       exemptions: list[str] | None = None):
    """Scan every non-exempted document; split active vs terminal."""
    root = Path(project_root)
    skip = set(exemptions if exemptions is not None else load_exemptions(root))
    statuses = _status_map(root)
    active: list[DeferralFinding] = []
    terminal: list[DeferralFinding] = []
    for path in iter_scan_targets(root):
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        if rel in skip:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        bucket = terminal if _is_terminal_rel(rel, statuses) else active
        bucket.extend(_scan_lines(text, rel, root))
    return active, terminal


def load_exemptions(project_root: str | Path) -> list[str]:
    """Read the exemption list (one relative path per line, ``#`` comments ok).

    A missing file ⇒ no exemptions (the scanner then reports everything).
    """
    path = Path(project_root) / EXEMPTIONS_FILE
    if not path.is_file():
        return []
    out: list[str] = []
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        out.append(line)
    return out


def iter_scan_targets(project_root: str | Path) -> Iterable[Path]:
    """Every document the convention applies to (markdown under SCAN_DIRS)."""
    root = Path(project_root)
    for rel in SCAN_DIRS:
        base = root / rel
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.md")):
            yield path


def scan_project(project_root: str | Path,
                 exemptions: list[str] | None = None) -> list[DeferralFinding]:
    """Unregistered deferrals in ACTIVE documents.

    Exempted paths are skipped entirely (existing noise is registered once in
    the exemption list — never silently ignored). Terminal / historical
    documents are excluded here; see :func:`scan_terminal_findings`.
    """
    active, _ = _partition_project(project_root, exemptions)
    return active


def scan_terminal_findings(project_root: str | Path,
                           exemptions: list[str] | None = None) -> list[DeferralFinding]:
    """Unregistered deferrals inside terminal / historical documents.

    These are the census input — never silently dropped (the caller surfaces
    them as one INFO summary pointing at the census document).
    """
    _, terminal = _partition_project(project_root, exemptions)
    return terminal


def stale_exemptions(project_root: str | Path,
                     exemptions: list[str] | None = None) -> list[str]:
    """Exempted paths that no longer need an exemption.

    Uses the same effective scan as ``scan_project`` (bare phrases +
    registration target + terminal rule): a terminal document never needs an
    exemption any more, and a registered deferral no longer counts either.
    A stale exemption is silently rotting debt in the opposite direction ⇒
    the caller is expected to surface it as「可清理」.
    """
    root = Path(project_root)
    listed = exemptions if exemptions is not None else load_exemptions(root)
    statuses = _status_map(root)
    stale: list[str] = []
    for rel in listed:
        norm = rel.replace(os.sep, "/")
        path = root / norm
        if not path.is_file():
            stale.append(rel)
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if _is_terminal_rel(norm, statuses):
            stale.append(rel)  # terminal docs never need an exemption now
            continue
        if not _scan_lines(text, norm, root):
            stale.append(rel)
    return stale


__all__ = [
    "BACKLOG_FORM",
    "DEFERRAL_PHRASES",
    "DeferralFinding",
    "EXEMPTIONS_FILE",
    "REGISTERED_FORM",
    "SCAN_DIRS",
    "TARGET_MARKER_RE",
    "has_bare_phrase",
    "has_registration_target",
    "is_registered",
    "is_terminal_document",
    "iter_scan_targets",
    "load_exemptions",
    "scan_project",
    "scan_terminal_findings",
    "scan_text",
    "stale_exemptions",
]
