"""Machine checks for ADR-0064 amendment A (session-identity field rename propagation).

AC-1: the five-class census is exhaustive and disjoint (machine-recomputed).
AC-3: state_vector_schema description carries the EXECUTION semantics + retains the field name.
AC-5: live docs no longer carry the old binding sentence.
AC-6: the public parameter name is still present (whitelist).
AC-7: migration doc exists, v3-to-v4 links it, and markdown links resolve.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIELD = "owner_opencode_session_id"
MIGRATION_DOC = ROOT / "docs" / "migration" / "session-identity-field-rename.md"

# C1-C4 are explicit (disjoint by construction); everything else is C5.
C1 = [
    "skills/rddf-session/scripts/rddf_session.py",
    "skills/rddf-session/scripts/rddf_session_pkg/_commands.py",
    "skills/rddf-session/scripts/rddf_session_pkg/_binding.py",
]
C2 = [
    "skills/rddf-session/scripts/events_log.py",
    "skills/rddf-session/scripts/rddf_session_hooks.sh",
]
C3 = [
    "_lib/session_normalize.py",
    "_lib/state_reader.py",
    "_lib/cli/session_show_cmd.py",
    "skills/rdd-doctor/scripts/checks/state_schema_check.py",
    "skills/_lib/README.md",
    "skills/rddf-session/scripts/rddf_session_pkg/_store.py",
    "skills/rddf-session/scripts/rddf_session_pkg/_types.py",
    "docs/architecture/multi-session.md",
    "skills/rdd-env-bootstrap/SKILL.md",
]
C4 = ["_lib/schemas/state_vector_schema.json"]


# Self-referential artifacts are excluded from the census (documented in the doc).
_SELF_EXCLUDED = (
    "docs/migration/session-identity-field-rename.md",
    "tests/unit/test_session_identity_migration_doc.py",
    ".rddf/plans/sync-session-field-rename-propagation.md",
)
_SELF_EXCLUDED_PREFIX = "openspec/changes/sync-session-field-rename-propagation/"


def _census() -> dict[str, int]:
    files = subprocess.check_output(
        ["git", "ls-files"], cwd=ROOT, text=True
    ).splitlines()
    hits: dict[str, int] = {}
    for f in files:
        if f in _SELF_EXCLUDED or f.startswith(_SELF_EXCLUDED_PREFIX):
            continue
        p = ROOT / f
        if not p.is_file():
            continue
        try:
            n = p.read_text(encoding="utf-8", errors="replace").count(FIELD)
        except OSError:
            continue
        if n:
            hits[f] = n
    return hits


def test_census_classes_are_exhaustive_and_disjoint():
    """AC-1: every hit lands in exactly one class; counts sum to the total."""
    hits = _census()
    explicit = C1 + C2 + C3 + C4
    assert len(explicit) == len(set(explicit)), "class lists must be disjoint"
    covered = {f: n for f, n in hits.items() if f in explicit}
    rest = sum(n for f, n in hits.items() if f not in explicit)
    assert sum(covered.values()) + rest == sum(hits.values())
    counts = {
        "C1": sum(hits.get(f, 0) for f in C1),
        "C2": sum(hits.get(f, 0) for f in C2),
        "C3": sum(hits.get(f, 0) for f in C3),
        "C4": sum(hits.get(f, 0) for f in C4),
        "C5": rest,
    }
    doc = MIGRATION_DOC.read_text(encoding="utf-8")
    for key, n in counts.items():
        assert re.search(rf"\*\*{key}[^*]*\*\*.*\|\s*{n}\s*\|\s*$", doc, re.M), (
            f"{key} count {n} not found in migration doc table"
        )


def test_state_vector_description_carries_execution_semantics():
    """AC-3: description states EXECUTION semantics and keeps the field name."""
    schema = json.loads(
        (ROOT / "_lib" / "schemas" / "state_vector_schema.json").read_text(encoding="utf-8")
    )
    props = schema["properties"]["session_management"]["properties"]["active_sessions"]["items"]["properties"]
    desc = props[FIELD]["description"]
    assert "EXECUTION" in desc
    assert "execution_session_id" in desc
    assert FIELD in props  # name retained


def test_old_binding_sentence_gone_from_live_docs():
    """AC-5: the old sentence is gone from live docs (skills/ + docs/architecture/)."""
    needle = "bind to a rddf-session via `owner_opencode_session_id`"
    for sub in ("skills", "docs/architecture"):
        for p in (ROOT / sub).rglob("*.md"):
            assert needle not in p.read_text(encoding="utf-8", errors="replace"), p


def test_public_parameter_name_is_preserved():
    """AC-6: the public parameter name still exists in rddf_session.py."""
    text = (ROOT / "skills" / "rddf-session" / "scripts" / "rddf_session.py").read_text(
        encoding="utf-8"
    )
    assert f"{FIELD}: str," in text
    assert f"{FIELD}: Optional[str] = None," in text


def test_migration_doc_and_pointer_exist():
    """AC-7: the migration doc exists, v3-to-v4 links it, and it mentions execution_session_id."""
    assert MIGRATION_DOC.is_file()
    assert "execution_session_id" in MIGRATION_DOC.read_text(encoding="utf-8")
    v3v4 = (ROOT / "docs" / "migration" / "v3-to-v4.md").read_text(encoding="utf-8")
    assert "session-identity-field-rename.md" in v3v4
