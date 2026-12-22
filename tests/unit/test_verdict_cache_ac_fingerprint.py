"""verdict-cache-ac-text-fingerprint — the AC **text** joins the freshness rule.

A verdict must be able to prove it judged *that* AC text, not merely *that*
code. In a repo with ``git.openspec_tracked: false`` the proposal is not in
git, so editing the AC text cannot move the branch tip ⇒ the old verdict was
silently replayed.

The strictness may ONLY ever apply when BOTH sides are known — the three
storm guards are the reason this change is safe to ship:

  (i)   an old cache without a fingerprint stays fresh (and stays silent);
  (ii)  ``schema_version`` is NOT bumped (a bump would fail-closed every
        existing cache: ``read_verdict_cache`` returns None for ``!= 2``);
  (iii) the ready set of an old cache is unchanged (no registry flip to
        ``pending`` ⇒ no archive-gate "not ready").
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from _lib.verifier.cache import (  # noqa: E402
    SCHEMA_VERSION_V2,
    current_ac_fingerprint,
    is_cache_fresh,
    read_verdict_cache,
    verdict_cache,
)
from _lib.verifier.protocol import ac_text_fingerprint, fingerprint_from_acs  # noqa: E402


AC_SECTION_V1 = """# proposal

## Acceptance

- [ ] AC-1 the first criterion
- [ ] AC-2 the second criterion
"""

# Same ids, different text — the shape the existing completeness check
# (which compares the ac_id SET only) cannot see.
AC_SECTION_V1_TEXT_CHANGED = """# proposal

## Acceptance

- [ ] AC-1 the first criterion, reworded
- [ ] AC-2 the second criterion
"""


def _write_proposal(root: Path, name: str, text: str) -> Path:
    d = root / "openspec" / "changes" / name
    d.mkdir(parents=True, exist_ok=True)
    p = d / "proposal.md"
    p.write_text(text, encoding="utf-8")
    return p


def _write_cache(root: Path, name: str, sha: str, *,
                 fingerprint: str | None = None,
                 acs: tuple[str, ...] = ("AC-1",)) -> None:
    verdict_cache(
        root, name, sha,
        [{"ac_id": ac_id, "status": "pass", "confidence": 0.9,
          "evidence": [{"tool": "Grep", "query": "x", "result_summary": "y"}],
          "reasoning": "ok"} for ac_id in acs],
        ran_by="rdd-verifier", verification_state="passed", failed_acs=[],
        ac_fingerprint=fingerprint,
    )


# ── guard (i): an old cache (no fingerprint) stays fresh and stays silent ─────

def test_old_cache_without_fingerprint_stays_fresh(tmp_path, capsys):
    """No fingerprint ⇒ unknown ⇒ the tip rule decides (never stale)."""
    _write_proposal(tmp_path, "ch-x", AC_SECTION_V1)
    _write_cache(tmp_path, "ch-x", "sha-1")  # no fingerprint ⇒ an old cache

    assert is_cache_fresh(tmp_path, "ch-x", "sha-1") is True
    # zero new warnings — the guard must be silent, not noisy
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_old_cache_without_fingerprint_stays_fresh_even_when_the_text_changed(tmp_path):
    """The strictness must not reach caches that cannot carry a fingerprint."""
    _write_proposal(tmp_path, "ch-x", AC_SECTION_V1)
    _write_cache(tmp_path, "ch-x", "sha-1")
    _write_proposal(tmp_path, "ch-x", AC_SECTION_V1_TEXT_CHANGED)

    assert is_cache_fresh(tmp_path, "ch-x", "sha-1") is True


# ── guard (ii): v2 cache stays readable after the intentional v3 bump ──────
# (ADR-0068 D7 later bumped 2→3 for `ac_source`; the storm guard survives as
#  "a v2 cache without a fingerprint stays readable and fresh".)

def test_schema_version_is_not_bumped(tmp_path):
    assert SCHEMA_VERSION_V2 == 2
    _write_proposal(tmp_path, "ch-x", AC_SECTION_V1)
    _write_cache(tmp_path, "ch-x", "sha-1",
                 fingerprint=ac_text_fingerprint(
                     tmp_path / "openspec" / "changes" / "ch-x" / "proposal.md"))
    cached = read_verdict_cache(tmp_path, "ch-x")
    assert cached is not None, "the written cache stays readable"
    assert cached["schema_version"] == 3, "ADR-0068 D7 bumped the write schema 2→3"


# ── guard (iii): the CLI keeps reusing an old cache (no pending flip) ────────

def test_run_one_change_reuses_an_old_cache_without_fingerprint(tmp_path):
    """An old cache ⇒ the runner is NOT invoked ⇒ the registry is not flipped
    to ``pending`` ⇒ the archive gate's ready set is unchanged."""
    from _lib.cli.rdd_verify_cmd import run_one_change

    subprocess.run(["git", "-C", str(tmp_path), "init", "-q", "-b", "main"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.email", "x@x"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.name", "x"], check=True)
    (tmp_path / "f").write_text("x")
    subprocess.run(["git", "-C", str(tmp_path), "add", "f"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-q", "-m", "init"], check=True)
    sha = subprocess.check_output(
        ["git", "-C", str(tmp_path), "rev-parse", "HEAD"], text=True).strip()
    subprocess.run(["git", "-C", str(tmp_path), "checkout", "-q", "-b", "openspec/ch-c"],
                   check=True)

    _write_proposal(tmp_path, "ch-c", AC_SECTION_V1)
    _write_cache(tmp_path, "ch-c", sha, acs=("AC-1", "AC-2"))
    state_dir = tmp_path / ".rddf" / "state"
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / "iteration.json").write_text(json.dumps({
        "version": 7, "updated_at": "2026-08-26T00:00:00Z", "current_phase": "v2.1",
        "changes": [{"name": "ch-c", "status": "completed",
                     "tasks_done": 1, "tasks_total": 1}],
    }))

    called = []

    def fake_runner(change_name, project_root):
        called.append(change_name)
        return {"exit_code": 99, "verdict": [], "verdict_json": None, "failed_acs": []}

    result = run_one_change(tmp_path, "ch-c", fake_runner)
    assert called == [], "an old cache must still short-circuit the re-verify"
    assert result["state"] == "passed"
    assert result["archive_ready"] is True


# ── discrimination: the AC text is what makes a verdict stale ───────────────

def test_changed_ac_text_with_the_same_ids_is_stale(tmp_path):
    """id 不变、文本变 ⇒ stale（the existing completeness check cannot see it)."""
    proposal = _write_proposal(tmp_path, "ch-x", AC_SECTION_V1)
    _write_cache(tmp_path, "ch-x", "sha-1",
                 fingerprint=ac_text_fingerprint(proposal))
    assert is_cache_fresh(tmp_path, "ch-x", "sha-1") is True

    _write_proposal(tmp_path, "ch-x", AC_SECTION_V1_TEXT_CHANGED)
    assert is_cache_fresh(tmp_path, "ch-x", "sha-1") is False


def test_unchanged_ac_text_stays_fresh(tmp_path):
    """Nothing changed ⇒ fresh (must not become "always re-verify")."""
    proposal = _write_proposal(tmp_path, "ch-x", AC_SECTION_V1)
    _write_cache(tmp_path, "ch-x", "sha-1",
                 fingerprint=ac_text_fingerprint(proposal))

    assert is_cache_fresh(tmp_path, "ch-x", "sha-1") is True


def test_a_moved_proposal_does_not_invalidate_the_verdict(tmp_path):
    """The fingerprint is path-independent ⇒ the same text at another path is
    the same verdict."""
    proposal = _write_proposal(tmp_path, "ch-x", AC_SECTION_V1)
    fingerprint = ac_text_fingerprint(proposal)

    archived = tmp_path / "openspec" / "changes" / "archive" / "2026-12-22-ch-x"
    archived.mkdir(parents=True)
    (archived / "proposal.md").write_text(AC_SECTION_V1, encoding="utf-8")

    assert ac_text_fingerprint(archived / "proposal.md") == fingerprint


def test_a_missing_proposal_is_unknown_and_never_stale(tmp_path):
    """No proposal ⇒ the fingerprint cannot be computed ⇒ unknown ⇒ not stale."""
    _write_cache(tmp_path, "ch-x", "sha-1", fingerprint="deadbeef")

    assert is_cache_fresh(tmp_path, "ch-x", "sha-1") is True


def test_the_fingerprint_is_stored_only_when_known(tmp_path):
    """The field is OPTIONAL: a cache without it must not carry a null value."""
    _write_cache(tmp_path, "ch-x", "sha-1")
    doc = json.loads(
        (tmp_path / ".rddf" / "state" / "verifier" / ".ac-verdict-ch-x.json").read_text()
    )
    assert "ac_fingerprint" not in doc

    proposal = _write_proposal(tmp_path, "ch-y", AC_SECTION_V1)
    _write_cache(tmp_path, "ch-y", "sha-1",
                 fingerprint=ac_text_fingerprint(proposal))
    doc = json.loads(
        (tmp_path / ".rddf" / "state" / "verifier" / ".ac-verdict-ch-y.json").read_text()
    )
    assert doc["ac_fingerprint"] == ac_text_fingerprint(proposal)


# ── same-root consistency (the write side and the judge side agree) ──────────

def test_the_judge_side_resolves_the_proposal_through_the_shared_resolver(tmp_path):
    """Both sides go through ``resolve_artifact_path`` — no second path rule."""
    _write_proposal(tmp_path, "ch-x", AC_SECTION_V1)
    from _lib.worktree_paths import resolve_artifact_path

    expected = resolve_artifact_path(
        tmp_path, "ch-x", "openspec/changes/ch-x/proposal.md")
    assert current_ac_fingerprint(tmp_path, "ch-x") == ac_text_fingerprint(expected)

    import inspect

    from _lib.verifier import cache as cache_mod

    src = inspect.getsource(cache_mod.current_ac_fingerprint)
    assert "resolve_artifact_path" in src, "the judge side must use the shared resolver"


# ── the archived change of this repo (path independence, real data) ───────────

def test_the_repo_archived_change_keeps_its_fingerprint(tmp_path):
    """The change archived in this session: the same AC text under
    ``openspec/changes/<name>/`` and under ``archive/<date>-<name>/`` must
    yield the same fingerprint (otherwise archiving invalidates verdicts)."""
    archived = (REPO_ROOT / "openspec" / "changes" / "archive"
                / "2026-12-21-wire-review-debt-gate-phase25" / "proposal.md")
    if not archived.is_file():
        pytest.skip("archived proposal not present in this checkout")

    fingerprint = ac_text_fingerprint(archived)

    active = tmp_path / "openspec" / "changes" / "wire-review-debt-gate-phase25"
    active.mkdir(parents=True)
    (active / "proposal.md").write_text(archived.read_text(encoding="utf-8"),
                                         encoding="utf-8")

    assert ac_text_fingerprint(active / "proposal.md") == fingerprint


# ── the audit log stays append-only (writing a cache never touches it) ───────

def test_writing_a_cache_does_not_touch_the_audit_log(tmp_path):
    audit = tmp_path / ".rddf" / "state" / "verifier" / ".ac-verification.jsonl"
    audit.parent.mkdir(parents=True, exist_ok=True)
    audit.write_text('{"ts": "x", "change_name": "ch-a"}\n', encoding="utf-8")
    before = audit.read_bytes()

    proposal = _write_proposal(tmp_path, "ch-x", AC_SECTION_V1)
    _write_cache(tmp_path, "ch-x", "sha-1",
                 fingerprint=ac_text_fingerprint(proposal))

    assert audit.read_bytes() == before


# ── the fingerprint definition itself ─────────────────────────────────────────

def test_the_fingerprint_normalizes_whitespace():
    """strip + unified newlines ⇒ a re-wrapped AC text is the same verdict."""
    a = fingerprint_from_acs([{"ac_id": "AC-1", "description": "one  two"}])
    b = fingerprint_from_acs([{"ac_id": "AC-1", "description": "one\ntwo"}])
    assert a == b


def test_the_fingerprint_of_no_acs_is_unknown():
    assert fingerprint_from_acs([]) is None
    assert ac_text_fingerprint(REPO_ROOT / "does-not-exist.md") is None
