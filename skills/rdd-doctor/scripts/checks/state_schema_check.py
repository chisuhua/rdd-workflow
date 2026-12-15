"""Cat 1 — Validate .rddf/state/*.json against _lib/schemas/*.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List

import jsonschema
from referencing import Registry, Resource

from doctor_render import Finding, Severity
from path_resolver import LibPathNotFoundError, resolve_real_lib_path

# ADR-0064: the doctor must validate sessions.json the same way the reader
# does (normalize legacy field names before schema validation). The package
# root (the directory that holds `_lib/`) is 4 levels above this file:
# skills/rdd-doctor/scripts/checks/state_schema_check.py
_PACKAGE_ROOT = Path(__file__).resolve().parents[4]
if str(_PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(_PACKAGE_ROOT))

from _lib.session_normalize import normalize_sessions_document  # noqa: E402


# Map state file basename → schema basename
# value=None means no formal JSON Schema — use per-line JSON check + custom logic
_STATE_FILES = {
    "state_vector.json": "state_vector_schema.json",
    "sessions.json": "sessions_schema.json",
    "iteration.json": "iteration_schema.json",
    "deps_analysis.json": "deps_analysis_schema.json",
    # 6 new cross-repo federation schemas (ADR-0030 + 7 related proposals)
    ".cross-repo-pending.json": "cross_repo_pending_schema.json",
    ".cross-repo-audit.jsonl": "cross_repo_audit_schema.json",
    ".mcp-trace.jsonl": "mcp_trace_schema.json",
    ".contract-cache.json": "contract_cache_schema.json",
    ".cross-repo-deps-cache.json": "cross_repo_deps_cache_schema.json",
    ".hub-metrics.json": "hub_metrics_schema.json",
    # v3 (feat-guide-orchestrator-session-event-bus): events.jsonl workflow bus.
    # No formal schema — custom per-line + last_seen_offset checks (see _check_events_jsonl).
    "events.jsonl": None,
}


_PACKAGE_SCHEMA_DIR = _PACKAGE_ROOT / "_lib" / "schemas"


def _resolve_schema_dir(project_root: Path) -> Path:
    """Resolve the directory that holds state JSON schemas.

    Project-root layout wins when present (``<project_root>/_lib/schemas``),
    otherwise the package's own ``_lib/schemas`` is used. A project-root
    ``_lib`` that symlinks to the package root resolves to the same dir.
    """
    candidate = Path(project_root).resolve() / "_lib" / "schemas"
    if candidate.is_dir():
        return candidate.resolve()
    return _PACKAGE_SCHEMA_DIR.resolve()


def _resolve_schema_file(project_root: Path, schema_name: str) -> Path | None:
    """Per-file resolution: project override first, package fallback."""
    for base in (_resolve_schema_dir(project_root), _PACKAGE_SCHEMA_DIR.resolve()):
        candidate = base / schema_name
        if candidate.is_file():
            return candidate
    return None


def _build_schema_registry(schema_path: Path) -> Registry:
    """Load all sibling *.json schemas into a referencing.Registry.

    Schemas with ``$id`` are registered under that $id so that external
    ``$ref: "<id>.json"`` lookups inside any schema resolve correctly.
    Returns an empty Registry if no schemas have $id.
    """
    registry: Registry = Registry()
    for sibling in sorted(schema_path.parent.glob("*.json")):
        try:
            data = json.loads(sibling.read_text())
        except json.JSONDecodeError:
            continue
        if "$id" in data:
            registry = registry.with_resource(
                uri=data["$id"], resource=Resource.from_contents(data)
            )
    return registry


def _check_schema_version_metadata(project_root: Path) -> List[Finding]:
    """Scan _lib/schemas/*.json for missing top-level 'version' field.

    Per ADR-0016 + fix-schema-version-field proposal: every schema must
    declare a top-level `"version": {"const": "v1"}` metadata field.
    Missing → CRITICAL.

    Uses resolve_real_lib_path to find the real schemas directory, ensuring
    we don't flag schemas that exist only for backward compat.
    """
    findings: List[Finding] = []
    try:
        schemas_root = resolve_real_lib_path("schemas", project_root=project_root)
    except LibPathNotFoundError:
        return findings
    if not schemas_root.is_dir():
        return findings
    for schema_path in sorted(schemas_root.glob("*.json")):
        try:
            schema = json.loads(schema_path.read_text())
        except json.JSONDecodeError:
            continue
        if "version" not in schema:
            findings.append(Finding(
                severity=Severity.CRITICAL,
                category="state",
                file=str(schema_path),
                line=None,
                snippet="missing top-level 'version' field (ADR-0016 violation)",
                fix_hint=(
                    'add "version": {"const": "v1", "description": "..."} '
                    "to schema top level"
                ),
            ))
            continue
        if not isinstance(schema["version"], dict) or schema["version"].get("const") != "v1":
            findings.append(Finding(
                severity=Severity.WARNING,
                category="state",
                file=str(schema_path),
                line=None,
                snippet="version.const is not 'v1' (schema metadata drift)",
                fix_hint="update version.const to 'v1' per ADR-0016 baseline",
            ))
    return findings


def _check_tasks_total_presence(project_root: Path) -> List[Finding]:
    """Warn when an in-flight change records progress but no task total.

    fix-iteration-tasks-total: `tasks_total` had no writer in v4, so entries
    written before the fix carry `tasks_done` with no `tasks_total`. The
    verifier's eligibility rule requires `done == total > 0`, so those entries
    can never be verified — silently. WARNING, never CRITICAL: the fix is a
    re-run (P2 or the archive sync), not a state repair.
    """
    findings: List[Finding] = []
    iter_path = project_root / ".rddf" / "state" / "iteration.json"
    if not iter_path.is_file():
        return findings
    try:
        doc = json.loads(iter_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return findings  # schema check reports this elsewhere

    changes = doc.get("changes")
    if not isinstance(changes, list):
        return findings  # schema check reports the shape error
    for change in changes:
        if not isinstance(change, dict):
            continue
        status = change.get("status")
        if status not in ("in_worktree", "completed"):
            continue
        done = change.get("tasks_done") or 0
        total = change.get("tasks_total") or 0
        if done > 0 and total == 0:
            name = change.get("name") or "?"
            findings.append(Finding(
                severity=Severity.WARNING,
                category="state",
                file=str(iter_path),
                line=None,
                snippet=(
                    f"change '{name}' records tasks_done={done} but no tasks_total "
                    f"(status={status}) — it cannot satisfy done == total > 0"
                ),
                fix_hint=(
                    f"re-run P2 for '{name}' "
                    f"(bash skills/rdd-builder/scripts/phase2_execute.sh {name}) "
                    "or let the archive sync fill tasks_total"
                ),
            ))
    return findings


def run(project_root: Path | None = None) -> List[Finding]:
    """Run cat-1 against project_root."""
    import os
    if project_root is None:
        project_root = Path(os.environ.get("RDDF_PROJECT_ROOT", "."))
        os.environ.setdefault("RDDF_PROJECT_ROOT", str(project_root.resolve()))
    state_dir = project_root / ".rddf" / "state"
    if not state_dir.is_dir():
        return []

    findings = _check_schema_version_metadata(project_root)
    findings.extend(_check_tasks_total_presence(project_root))

    # v3 (feat-guide-orchestrator-session-event-bus): custom check for events.jsonl
    # (no formal JSON Schema — per-line JSON + last_seen_offset reference validation).
    events_file = state_dir / "events.jsonl"
    if events_file.is_file():
        findings.extend(_check_events_jsonl(events_file, state_dir))

    for state_name, schema_name in _STATE_FILES.items():
        state_file = state_dir / state_name
        if not state_file.is_file():
            continue
        # v3: schema_name=None means no formal schema (e.g. events.jsonl).
        # Use per-line JSON check (handled below for .jsonl) without schema validation.
        if schema_name is None:
            if state_file.suffix == ".jsonl":
                with open(state_file) as f:
                    for line_no, line in enumerate(f, 1):
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            json.loads(line)
                        except json.JSONDecodeError as e:
                            findings.append(Finding(
                                severity=Severity.CRITICAL,
                                category="state",
                                file=str(state_file),
                                line=line_no,
                                snippet=f"invalid JSON: {e.msg}",
                                fix_hint="check events.jsonl syntax (per-line JSON)",
                            ))
            continue
        schema_path = _resolve_schema_file(project_root, schema_name)
        if schema_path is None:
            findings.append(Finding(
                severity=Severity.WARNING,
                category="state",
                file=str(state_file),
                line=None,
                snippet=f"schema {schema_name} not found in package _lib/schemas",
                fix_hint=f"check that the package's _lib/schemas/{schema_name} exists",
            ))
            continue
        try:
            schema = json.loads(schema_path.read_text())
        except json.JSONDecodeError as e:
            findings.append(Finding(
                severity=Severity.CRITICAL,
                category="state",
                file=str(schema_path),
                line=e.lineno,
                snippet=f"invalid JSON: {e.msg}",
                fix_hint="check schema file syntax",
            ))
            continue

        # JSONL: multi-document, parse per-line (fix: was json.load single-doc)
        if state_file.suffix == ".jsonl":
            with open(state_file) as f:
                for line_no, line in enumerate(f, 1):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        json.loads(line)
                    except json.JSONDecodeError as e:
                        findings.append(Finding(
                            severity=Severity.CRITICAL,
                            category="state",
                            file=str(state_file),
                            line=line_no,
                            snippet=f"invalid JSON: {e.msg}",
                            fix_hint="re-run rdd-builder to regenerate state, or restore from backup",
                        ))
            continue

        try:
            data = json.loads(state_file.read_text())
        except json.JSONDecodeError as e:
            findings.append(Finding(
                severity=Severity.CRITICAL,
                category="state",
                file=str(state_file),
                line=e.lineno,
                snippet=f"invalid JSON: {e.msg}",
                fix_hint="re-run rdd-builder to regenerate state, or restore from backup",
            ))
            continue

        # ADR-0064 Decision 5: sessions.json records written before the field
        # rename still carry ``owner_opencode_session_id``; the schema's
        # ``additionalProperties: false`` + ``required`` would reject them.
        # Normalize **before** validating (same pure function the reader uses;
        # nothing is written back).
        if state_file.name == "sessions.json" and isinstance(data, dict):
            data = normalize_sessions_document(data)

        registry = _build_schema_registry(schema_path)
        validator = jsonschema.Draft7Validator(schema, registry=registry)
        for error in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
            findings.append(Finding(
                severity=Severity.CRITICAL,
                category="state",
                file=str(state_file),
                line=None,
                snippet=f"{'/'.join(map(str, error.absolute_path)) or '<root>'}: {error.message}",
                fix_hint="re-run rdd-builder to regenerate state, or manually migrate to current schema",
            ))
    return findings


def _check_events_jsonl(events_file: Path, state_dir: Path) -> List[Finding]:
    """Validate events.jsonl workflow event bus.

    One assertion: each line is valid JSON.

    The stage_guide ``goal.last_seen_offset`` reference check was retired
    with ADR-0063 (Guide-as-Orchestrator 退役); the event bus itself is
    retained because it serves every stage, not only stage_guide.
    """
    findings: List[Finding] = []
    bad_line_nos: List[int] = []
    with open(events_file) as f:
        for line_no, raw in enumerate(f, 0):  # 0-based line numbering
            line = raw.strip()
            if not line:
                continue
            try:
                json.loads(line)
            except json.JSONDecodeError:
                bad_line_nos.append(line_no)
    for line_no in bad_line_nos:
        findings.append(Finding(
            severity=Severity.CRITICAL,
            category="state",
            file=str(events_file),
            line=line_no + 1,  # 1-based for display
            snippet=f"invalid JSON in events.jsonl line {line_no + 1}",
            fix_hint="re-run hooks.sh to rewrite events, or restore from archive",
        ))
    return findings

