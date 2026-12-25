"""Classification of the ``**delta**`` head-field value in an improvement.

ADR-0065 defines the delta carrier contract: an improvement that **needs** a
spec delta declares

    **delta**: added <capability> | modified <capability>

plus a ``**语义要求**`` carrier; an improvement that does **not** need one
simply **omits** the head field.

The P0 generator used to ask only "does the head field exist?" — so an author
who wrote an explicit "no delta here" (a natural way to say it) was pushed
into the "you must give me a ``**语义要求**``" dead end, and got an error
message naming the wrong cause.

This module is the **single source of truth** for the value's shape: the
generator, the doctor's form gate and the tests all classify through it
(same pattern as ``_lib/spec_requirement_form.py`` for the spec-form gate).

Classifications:

- ``absent``   — the head field is missing or empty ⇒ no delta requested.
- ``none``     — an explicit "no delta" declaration (the value starts with a
  no-delta token; a parenthetical rationale may follow) ⇒ no delta requested.
- ``added`` / ``modified`` — a real delta request, with a capability name.
- ``invalid``  — anything else ⇒ the caller must refuse and name the real
  cause (listing the legal forms), never guess.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

__all__ = [
    "classify_delta_field",
    "describe_legal_forms",
    "DELTA_FORMS",
    "Problem",
    "SemanticRequirementsResult",
    "parse_semantic_requirements",
]

#: The legal shapes of the ``**delta**`` head value (used by the error
#: message and by the doctor form gate).
DELTA_FORMS = (
    "`added <capability>` / `modified <capability>`（需要 delta）"
    " ｜ `none`（显式声明不需要 delta）"
    " ｜ 省略该头行（同样表示不需要 delta）"
)

#: Tokens that mean "no delta" when they lead the value.
_NONE_TOKENS = frozenset({"无", "没有", "none", "no", "n/a"})

_ADDED_RE = re.compile(r"^added\s+\S+", re.IGNORECASE)
_MODIFIED_RE = re.compile(r"^modified\s+\S+", re.IGNORECASE)


def classify_delta_field(value: Optional[str]) -> str:
    """Classify the ``**delta**`` head value.

    Returns one of ``absent`` / ``none`` / ``added`` / ``modified`` /
    ``invalid``. Never raises — the caller decides what an ``invalid`` means
    (the generator refuses with a message, the doctor gate reports it).
    """
    if value is None:
        return "absent"
    text = value.strip()
    if not text:
        return "absent"
    if _ADDED_RE.match(text):
        return "added"
    if _MODIFIED_RE.match(text):
        return "modified"
    # The leading token decides the "no delta" reading: the value may carry a
    # parenthetical rationale after it ("无（……）").
    lead = re.split(r"[\s（(]", text, maxsplit=1)[0].strip().lower()
    if lead in _NONE_TOKENS:
        return "none"
    return "invalid"


def describe_legal_forms() -> str:
    """The legal ``**delta**`` head-value shapes — for the error message."""
    return DELTA_FORMS


# ── semantic-requirement carrier parsing (ADR-0069) ─────────────────────────
#
# Single source of truth for the ``**语义要求**`` carrier: the P0 delta
# generator and the doctor ``improvement-delta-carrier`` check both call
# ``parse_semantic_requirements``.

_SEMANTIC_HEAD_RE = re.compile(r"^\*\*语义要求\*\*\s*[:：]\s*(?P<value>.*)$")
_FENCE_RE = re.compile(r"^\s{0,3}(?:```|~~~)")
_SEMANTIC_FIELDS = ("requirement", "body", "scenario", "when", "then")
_SEMANTIC_EXPECTED_FIELDS = 5
_SEMANTIC_SEP = ";;"
_FIELD_SEP = "|"


@dataclass(frozen=True)
class Problem:
    """One malformed/empty semantic-requirement entry (ADR-0069 D2)."""

    index: Optional[int]  # 1-based over non-empty chunks; None for empty_header
    found: int
    expected: int
    line: int  # 1-based line of the offending head line
    reason: str  # field_count | empty_field | empty_header
    field_index: Optional[int] = None  # 0..4 for empty_field, else None


@dataclass(frozen=True)
class SemanticRequirementsResult:
    """Structured result of parsing the ``**语义要求**`` carrier (ADR-0069 D3)."""

    requirements: list[dict[str, str]]
    problems: list[Problem]
    header_count: int
    nonempty_chunk_count: int
    header_lines: list[int]


def parse_semantic_requirements(text: str) -> SemanticRequirementsResult:
    """Parse the ``**语义要求**`` carrier (ADR-0069).

    Scope:
    - only bold head lines at column 0 (no indent, no list prefix) count;
    - head lines inside fenced code blocks are ignored;
    - continuation lines (non-head lines) are not parsed.

    Each head-line value is split on ``;;`` into chunks (empty chunks ignored)
    and each non-empty chunk is split on ``|`` into fields that MUST be exactly
    five non-empty fields (``requirement | body | scenario | WHEN | THEN``).
    Anything else is recorded as a :class:`Problem` (never silently skipped).
    When any problem exists, ``requirements`` is returned empty.
    """
    if text.startswith("\ufeff"):
        text = text.lstrip("\ufeff")
    requirements: list[dict[str, str]] = []
    problems: list[Problem] = []
    header_lines: list[int] = []
    header_count = 0
    nonempty_chunk_count = 0
    chunk_index = 0
    in_fence = False
    for lineno, line in enumerate(text.splitlines(), 1):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = _SEMANTIC_HEAD_RE.match(line)
        if not m:
            continue
        header_count += 1
        header_lines.append(lineno)
        value = m.group("value").strip()
        if not value:
            problems.append(
                Problem(
                    index=None,
                    found=0,
                    expected=_SEMANTIC_EXPECTED_FIELDS,
                    line=lineno,
                    reason="empty_header",
                )
            )
            continue
        for raw_chunk in value.split(_SEMANTIC_SEP):
            chunk = raw_chunk.strip()
            if not chunk:
                continue
            nonempty_chunk_count += 1
            chunk_index += 1
            parts = [p.strip() for p in chunk.split(_FIELD_SEP)]
            if len(parts) != _SEMANTIC_EXPECTED_FIELDS:
                problems.append(
                    Problem(
                        index=chunk_index,
                        found=len(parts),
                        expected=_SEMANTIC_EXPECTED_FIELDS,
                        line=lineno,
                        reason="field_count",
                    )
                )
                continue
            empty = [k for k, v in enumerate(parts) if not v]
            if empty:
                problems.append(
                    Problem(
                        index=chunk_index,
                        found=len(parts),
                        expected=_SEMANTIC_EXPECTED_FIELDS,
                        line=lineno,
                        reason="empty_field",
                        field_index=empty[0],
                    )
                )
                continue
            requirements.append(dict(zip(_SEMANTIC_FIELDS, parts)))
    if problems:
        requirements = []
    return SemanticRequirementsResult(
        requirements=requirements,
        problems=problems,
        header_count=header_count,
        nonempty_chunk_count=nonempty_chunk_count,
        header_lines=header_lines,
    )
