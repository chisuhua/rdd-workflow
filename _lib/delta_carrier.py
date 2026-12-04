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
from typing import Optional

__all__ = [
    "classify_delta_field",
    "describe_legal_forms",
    "DELTA_FORMS",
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
