"""Hard-gate legacy baseline: verdict classes, fingerprint, refresh ratchet, CLI, active pool.

AC mapping: AC-2 (check direct call) / AC-3 / AC-5 (six verdicts + stale_entry)
/ AC-6 (active pool) / AC-7 (refresh ratchet) / AC-8 (fingerprint) / AC-9 (status
normalization) / AC-12 (env errors) / AC-1+AC-3 real-repo invariants.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _lib.improvement_hard_gate_baseline import (  # noqa: E402
    SCHEMA_VERSION,
    check,
    has_violations,
    compute_gate_fingerprint,
    normalize_improvement_sha256,
    refresh,
)

_GATE_BODY = """#!/usr/bin/env bash
f="$1"
echo "$f" >> "$(dirname "$0")/gate_calls.log"
if grep -q '^## OK$' "$f"; then exit 0; fi
echo "❌ fake gate fail: $f" >&2
exit 1
"""


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _improvement(name: str, *, ok: bool, status: str = "已实施") -> str:
    body = f"---\n优先级: P1\n状态: {status}\n---\n\n# {name}\n\n## Why\n\nx\n"
    if ok:
        body += "\n## OK\n"
    return body


def _project(
    tmp_path: Path,
    *,
    improvements: dict[str, str],
    themes: tuple[str, ...] = ("测试主题",),
) -> tuple[Path, Path]:
    gate = tmp_path / "gate.sh"
    gate.write_text(_GATE_BODY, encoding="utf-8")
    os.chmod(gate, 0o755)
    if themes:
        _write(
            tmp_path / ".rddf" / "roadmap" / "phases" / "p1.md",
            "---\nid: p1\n主题: " + themes[0] + "\n---\n",
        )
    for name, text in improvements.items():
        _write(tmp_path / ".rddf" / "improvements" / f"{name}.md", text)
    return tmp_path, gate


def _baseline(
    root: Path,
    *,
    gate: Path,
    entries: dict[str, dict],
    fingerprint: str | None = None,
) -> Path:
    path = root / ".rddf" / "config" / "improvement-hard-gate-baseline.json"
    fp = fingerprint if fingerprint is not None else compute_gate_fingerprint(root, gate)
    _write(
        path,
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "confirmed_at": "2026-12-28T00:00:00+00:00",
                "gate_script": "gate.sh",
                "gate_fingerprint": fp,
                "counts": {"improvements": len(entries), "gate_fail": len(entries)},
                "entries": entries,
            },
            ensure_ascii=False,
        ),
    )
    return path


def _calls(root: Path) -> list[str]:
    log = root / "gate_calls.log"
    if not log.is_file():
        return []
    return log.read_text(encoding="utf-8").splitlines()


def test_six_verdicts_and_stale_entry_on_synthetic_fixture(tmp_path: Path) -> None:
    texts = {
        "exempt-draft": _improvement("exempt-draft", ok=False),
        "pass-draft": _improvement("pass-draft", ok=True),
        "new-fail-draft": _improvement("new-fail-draft", ok=False),
        "modified-draft": _improvement("modified-draft", ok=False),
        "active-draft": _improvement("active-draft", ok=False, status="待审"),
    }
    root, gate = _project(tmp_path, improvements=texts)
    entries = {
        "exempt-draft": {"sha256": normalize_improvement_sha256(texts["exempt-draft"])},
        "modified-draft": {"sha256": "0" * 64},
        "active-draft": {"sha256": normalize_improvement_sha256(texts["active-draft"])},
        "stale-entry": {"sha256": "f" * 64},
    }
    _baseline(root, gate=gate, entries=entries)

    result = check(root, gate_script=gate)

    assert result["exempt"] == ["exempt-draft"]
    assert result["pass"] == ["pass-draft"]
    assert [i["name"] for i in result["new_failure"]] == ["new-fail-draft"]
    assert [i["name"] for i in result["modified_failure"]] == ["modified-draft"]
    assert [i["name"] for i in result["active_failure"]] == ["active-draft"]
    assert result["stale_baseline"] is False
    assert result["stale_entry"] == ["stale-entry"]

    # exempt ⇒ gate NOT re-run (采信基线)
    called = _calls(root)
    assert not any("exempt-draft" in c for c in called), called
    assert any("new-fail-draft" in c for c in called), called


def test_status_line_change_keeps_exemption(tmp_path: Path) -> None:
    text = _improvement("legacy-draft", ok=False, status="已实施")
    root, gate = _project(tmp_path, improvements={"legacy-draft": text})
    _baseline(
        root,
        gate=gate,
        entries={"legacy-draft": {"sha256": normalize_improvement_sha256(text)}},
    )
    first = check(root, gate_script=gate)
    assert first["exempt"] == ["legacy-draft"]

    # simulate `rddf migrate-improvement-status` rewriting the 状态 line
    _write(
        root / ".rddf" / "improvements" / "legacy-draft.md",
        _improvement("legacy-draft", ok=False, status="已实施（2026-12-28 归档）"),
    )
    second = check(root, gate_script=gate)
    assert second["exempt"] == ["legacy-draft"], second
    assert not any("legacy-draft" in c for c in _calls(root))


def test_stale_baseline_when_fingerprint_changes(tmp_path: Path) -> None:
    root, gate = _project(
        tmp_path, improvements={"legacy-draft": _improvement("legacy-draft", ok=False)}
    )
    _baseline(
        root,
        gate=gate,
        entries={"legacy-draft": {"sha256": "x"}},
        fingerprint="deadbeef",
    )
    result = check(root, gate_script=gate)
    assert result["stale_baseline"] is True


def test_fingerprint_tracks_gate_contract_and_roadmap_themes(tmp_path: Path) -> None:
    root, gate = _project(
        tmp_path, improvements={"a": _improvement("a", ok=True)}
    )
    fp0 = compute_gate_fingerprint(root, gate)

    # gate script content change
    gate.write_text(_GATE_BODY + "\n# touched\n", encoding="utf-8")
    fp1 = compute_gate_fingerprint(root, gate)
    assert fp1 != fp0

    # section contract module appears
    _write(root / "_lib" / "improvement_section_contract.py", "X = 1\n")
    fp2 = compute_gate_fingerprint(root, gate)
    assert fp2 != fp1

    # roadmap theme added
    _write(
        root / ".rddf" / "roadmap" / "phases" / "p2.md",
        "---\n主题: 另一个主题\n---\n",
    )
    fp3 = compute_gate_fingerprint(root, gate)
    assert fp3 != fp2


def test_active_pool_reuses_collect_pending_and_approved_draft_stays_active(
    tmp_path: Path,
) -> None:
    from _lib.dashboard import collect_pending

    text = _improvement("draft-a", ok=False, status="待审")
    deferred = _improvement("deferred-a", ok=False, status="已推迟")
    root, gate = _project(
        tmp_path, improvements={"draft-a": text, "deferred-a": deferred}
    )
    _baseline(
        root,
        gate=gate,
        entries={
            "draft-a": {"sha256": normalize_improvement_sha256(text)},
            "deferred-a": {"sha256": normalize_improvement_sha256(deferred)},
        },
    )

    snap = collect_pending(str(root))
    assert any(s.name == "draft-a" and s.status != "已推迟" for s in snap.suggestions)
    assert any(s.name == "deferred-a" and s.status == "已推迟" for s in snap.suggestions)

    first = check(root, gate_script=gate)
    assert [i["name"] for i in first["active_failure"]] == ["draft-a"]
    # 已推迟 ⇒ 不在活跃池 ⇒ 落回 exempt
    assert "deferred-a" in first["exempt"]

    # 批准 + 移出 suggestions 表（写 improvement-approved.md 的 已批准提案 段）
    _write(
        root / ".rddf" / "improvements" / "draft-a.md",
        _improvement("draft-a", ok=False, status="已批准"),
    )
    _write(
        root / ".rddf" / "improvement-approved.md",
        "# 已批准提案\n\n## 已批准提案\n\n| 提案 | 优先级 | 批准时间 | 批准者 |\n"
        "|---|---|---|---|\n| [draft-a](improvements/draft-a.md) | P1 | 2026-12-28 | x |\n",
    )
    snap2 = collect_pending(str(root))
    assert all(s.name != "draft-a" for s in snap2.suggestions)
    assert any(
        a.name == "draft-a" and a.section == "approved"
        for a in snap2.approved_proposals
    )
    # baseline sha must match the new (status-changed) content ⇒ still same normalized sha
    second = check(root, gate_script=gate)
    assert [i["name"] for i in second["active_failure"]] == ["draft-a"], second
    assert "draft-a" not in second["exempt"]


def test_refresh_is_only_write_entry_and_ratchet(tmp_path: Path) -> None:
    root, gate = _project(
        tmp_path, improvements={"fail-a": _improvement("fail-a", ok=False)}
    )
    baseline_path = _baseline(
        root,
        gate=gate,
        entries={"fail-a": {"sha256": normalize_improvement_sha256(_improvement("fail-a", ok=False))}},
    )

    env = dict(os.environ)
    cmd = [
        sys.executable,
        "-m",
        "_lib.improvement_hard_gate_baseline",
        "--project-root",
        str(root),
        "--gate-script",
        str(gate),
    ]

    # default (check) mode never writes the baseline
    before = baseline_path.read_bytes()
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=str(ROOT))
    assert r.returncode == 0, r.stdout + r.stderr
    assert baseline_path.read_bytes() == before

    # growth: add a new failing draft
    _write(root / ".rddf" / "improvements" / "fail-b.md", _improvement("fail-b", ok=False))
    r = subprocess.run(cmd + ["--refresh"], capture_output=True, text=True, env=env, cwd=str(ROOT))
    assert r.returncode == 1, r.stdout + r.stderr
    assert "fail-b" in (r.stdout + r.stderr)
    assert baseline_path.read_bytes() == before, "refused refresh must not touch the baseline"

    r = subprocess.run(
        cmd + ["--refresh", "--accept-new-entries", "2"],
        capture_output=True, text=True, env=env, cwd=str(ROOT),
    )
    assert r.returncode == 1
    assert baseline_path.read_bytes() == before

    r = subprocess.run(
        cmd + ["--refresh", "--accept-new-entries", "1"],
        capture_output=True, text=True, env=env, cwd=str(ROOT),
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "fail-b" in r.stdout
    data = json.loads(baseline_path.read_text(encoding="utf-8"))
    assert set(data["entries"]) == {"fail-a", "fail-b"}
    assert data["gate_fingerprint"] == compute_gate_fingerprint(root, gate)
    assert "confirmed_at" in data and "counts" in data and data["schema_version"] == SCHEMA_VERSION


def test_refresh_does_not_touch_improvements_dir(tmp_path: Path) -> None:
    root, gate = _project(
        tmp_path, improvements={"fail-a": _improvement("fail-a", ok=False)}
    )
    _baseline(root, gate=gate, entries={})
    imp_dir = root / ".rddf" / "improvements"
    before = {p.name: p.read_bytes() for p in imp_dir.glob("*.md")}
    r = refresh(root, gate_script=gate, accept_new_entries=1)
    assert r["written"] is True
    after = {p.name: p.read_bytes() for p in imp_dir.glob("*.md")}
    assert before == after


def test_cli_violations_exit_1_named_and_json_sorted(tmp_path: Path) -> None:
    root, gate = _project(
        tmp_path, improvements={"fail-a": _improvement("fail-a", ok=False)}
    )
    _baseline(root, gate=gate, entries={})
    base = [
        sys.executable,
        "-m",
        "_lib.improvement_hard_gate_baseline",
        "--project-root",
        str(root),
        "--gate-script",
        str(gate),
    ]
    r = subprocess.run(base, capture_output=True, text=True, cwd=str(ROOT))
    assert r.returncode == 1
    assert "new_failure: fail-a" in r.stdout

    j1 = subprocess.run(base + ["--json"], capture_output=True, text=True, cwd=str(ROOT))
    j2 = subprocess.run(base + ["--json"], capture_output=True, text=True, cwd=str(ROOT))
    assert j1.returncode == 1
    assert j1.stdout == j2.stdout  # deterministic bytes
    raw = j1.stdout.strip()
    parsed = json.loads(raw)
    assert raw == json.dumps(parsed, sort_keys=True, ensure_ascii=False)
    assert [i["name"] for i in parsed["new_failure"]] == ["fail-a"]


def test_cli_env_errors_exit_2(tmp_path: Path) -> None:
    root, gate = _project(
        tmp_path, improvements={"a": _improvement("a", ok=True)}, themes=()
    )
    base = [
        sys.executable,
        "-m",
        "_lib.improvement_hard_gate_baseline",
        "--project-root",
        str(root),
        "--gate-script",
        str(gate),
    ]
    # no roadmap themes
    r = subprocess.run(base, capture_output=True, text=True, cwd=str(ROOT))
    assert r.returncode == 2, r.stdout + r.stderr

    # restore theme but remove baseline
    _write(root / ".rddf" / "roadmap" / "phases" / "p1.md", "---\n主题: T\n---\n")
    r = subprocess.run(base, capture_output=True, text=True, cwd=str(ROOT))
    assert r.returncode == 2

    # corrupt baseline JSON
    bp = root / ".rddf" / "config" / "improvement-hard-gate-baseline.json"
    _write(bp, "{not json")
    r = subprocess.run(base, capture_output=True, text=True, cwd=str(ROOT))
    assert r.returncode == 2

    # missing gate script
    _write(bp, json.dumps({"schema_version": 1, "entries": {}}))
    r = subprocess.run(
        base + ["--gate-script", str(root / "no-such-gate.sh")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert r.returncode == 2

    # non-executable gate script
    gate.chmod(0o644)
    r = subprocess.run(base, capture_output=True, text=True, cwd=str(ROOT))
    assert r.returncode == 2


def test_baseline_entry_that_now_passes_is_pass_and_stale_entry(tmp_path: Path) -> None:
    """A baseline entry whose draft now passes the gate => pass + advisory stale_entry."""
    fixed = _improvement("fixed-draft", ok=True)
    root, gate = _project(tmp_path, improvements={"fixed-draft": fixed})
    _baseline(root, gate=gate, entries={"fixed-draft": {"sha256": "0" * 64}})
    result = check(root, gate_script=gate)
    assert result["pass"] == ["fixed-draft"]
    assert "fixed-draft" in result["stale_entry"]
    assert not has_violations(result)


def test_real_repo_baseline_is_tracked_and_clean() -> None:
    """AC-1 / AC-3: the committed baseline covers the real corpus with no violations."""
    baseline = ROOT / ".rddf" / "config" / "improvement-hard-gate-baseline.json"
    assert baseline.is_file(), "baseline file missing"
    data = json.loads(baseline.read_text(encoding="utf-8"))
    for key in ("schema_version", "confirmed_at", "gate_script", "gate_fingerprint", "counts", "entries"):
        assert key in data, f"baseline missing key: {key}"

    tracked = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "--",
         ".rddf/config/improvement-hard-gate-baseline.json"],
        capture_output=True, text=True,
    )
    assert tracked.stdout.strip() == ".rddf/config/improvement-hard-gate-baseline.json", (
        "baseline must be git-tracked"
    )

    result = check(ROOT)
    assert result["new_failure"] == []
    assert result["modified_failure"] == []
    assert result["stale_baseline"] is False
    # AC-3: active_failure only lists active-pool drafts that genuinely fail the
    # gate (they are in the fail set / baseline entries); the detector must not
    # exempt them. AC-11 (zero rewrite) forbids editing those drafts here.
    for item in result["active_failure"]:
        assert item["name"] in data["entries"], item
        assert item["message"]


def test_skill_docs_mention_legacy_baseline_contract() -> None:
    """AC-10: both SKILL.md files document the baseline / ratchet / active-pool rule."""
    for rel in (
        "skills/add-improve/SKILL.md",
        "skills/rdd-workflow-brainstorm/SKILL.md",
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        for needle in ("历史存量默认不追溯", "改动即须过门禁", "--accept-new-entries",
                       "--refresh", "活跃池"):
            assert needle in text, f"{rel} missing {needle!r}"
