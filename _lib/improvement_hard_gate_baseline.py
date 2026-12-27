"""Hard-gate legacy baseline for the brainstorm HARD-GATE (存量不追溯 + 真棘轮 + 活跃池例外).

Public API:
    check(project_root, baseline_path=None, gate_script=None) -> dict
    refresh(project_root, baseline_path=None, gate_script=None, accept_new_entries=None) -> dict

CLI:
    python3 -m _lib.improvement_hard_gate_baseline [--project-root PATH]
        [--baseline PATH] [--gate-script PATH] [--json]
        [--refresh [--accept-new-entries N]]

Verdict classes (see AC-3 / AC-5 of add-improvement-hardgate-legacy-baseline):
    exempt            in baseline + normalized sha matches (gate NOT re-run)
    pass              gate exits 0
    new_failure       gate fails and the improvement is not in the baseline
    modified_failure  gate fails, in baseline, but normalized sha differs
    active_failure    gate fails and the draft is in the active pool (never exempt)
    stale_baseline    baseline gate_fingerprint != current fingerprint
    stale_entry       baseline entry whose improvement file no longer exists (advisory)

Exit codes (CLI):
    0  no violations / refresh written
    1  violations present / refresh refused (growth without the right --accept-new-entries)
    2  usage / IO / corrupt baseline / no roadmap themes / gate script missing or not executable
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_BASELINE_REL = ".rddf/config/improvement-hard-gate-baseline.json"
DEFAULT_GATE_REL = "skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh"
CONTRACT_REL = "_lib/improvement_section_contract.py"
SCHEMA_VERSION = 1


class BaselineError(Exception):
    """Baseline / environment problem ⇒ CLI exit 2."""


def normalize_improvement_sha256(text: str) -> str:
    """Normalized sha256 of an improvement: ``状态:`` line(s) are dropped.

    The status line is rewritten by ``rddf migrate-improvement-status``; the
    exemption must not evaporate when only that line changes.
    """
    kept = "".join(
        line
        for line in text.splitlines(keepends=True)
        if not re.match(r"^\s*状态\s*:", line)
    )
    return hashlib.sha256(kept.encode("utf-8")).hexdigest()


def collect_roadmap_themes(project_root: Path) -> list[str]:
    """Sorted roadmap theme names (same source files the gate reads)."""
    themes: list[str] = []
    for pattern in (".rddf/roadmap/phases/*.md", ".rddf/roadmap/features/*.md"):
        for path in sorted(project_root.glob(pattern)):
            if not path.is_file():
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                continue
            for line in lines:
                m = re.match(r"^主题\s*:\s*(.*)$", line)
                if m and m.group(1).strip():
                    themes.append(m.group(1).strip())
    return sorted(themes)


def _require_gate_script(gate_script: Path) -> None:
    if not gate_script.is_file():
        raise BaselineError(f"gate script missing: {gate_script}")
    if not os.access(gate_script, os.X_OK):
        raise BaselineError(f"gate script not executable: {gate_script}")


def compute_gate_fingerprint(project_root: Path, gate_script: Path | None = None) -> str:
    """Composite hash over gate script + section contract (if present) + roadmap themes."""
    gate = gate_script or (project_root / DEFAULT_GATE_REL)
    _require_gate_script(gate)
    themes = collect_roadmap_themes(project_root)
    if not themes:
        raise BaselineError(
            "no roadmap themes found under .rddf/roadmap/{phases,features}/*.md"
        )
    components: list[tuple[str, bytes]] = [
        ("gate_script", gate.read_bytes()),
        ("themes", "\n".join(themes).encode("utf-8")),
    ]
    contract = project_root / CONTRACT_REL
    if contract.is_file():
        components.append(("contract", contract.read_bytes()))
    digest = hashlib.sha256()
    for name, payload in sorted(components):
        digest.update(name.encode("utf-8") + b"\0" + payload + b"\0")
    return digest.hexdigest()


def _load_baseline(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise BaselineError(f"baseline file missing: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BaselineError(f"baseline JSON corrupt/unreadable: {path}: {exc}")
    if not isinstance(data, dict):
        raise BaselineError(f"baseline JSON must be an object: {path}")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise BaselineError(
            f"baseline schema_version unsupported: {data.get('schema_version')!r}"
        )
    if not isinstance(data.get("entries"), dict):
        raise BaselineError("baseline JSON missing `entries` object")
    for name, entry in data["entries"].items():
        if not isinstance(entry, dict) or "sha256" not in entry:
            raise BaselineError(f"baseline entry malformed: {name!r}")
    return data


def _active_pool(project_root: Path) -> set[str]:
    """Active proposal pool: suggestions minus 已推迟 ∪ approved-but-not-implemented."""
    from _lib.dashboard import collect_pending

    snapshot = collect_pending(str(project_root))
    active = {s.name for s in snapshot.suggestions if s.status != "已推迟"}
    active |= {
        a.name for a in snapshot.approved_proposals if a.section == "approved"
    }
    return active


def _run_gate(
    gate_script: Path, improvement_file: Path, project_root: Path
) -> tuple[bool, str]:
    proc = subprocess.run(
        [
            "bash",
            str(gate_script),
            str(improvement_file),
            "--project-root",
            str(project_root),
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    ok = proc.returncode == 0
    lines = [ln for ln in (proc.stderr or "").splitlines() if ln.strip()]
    if not lines:
        lines = [ln for ln in (proc.stdout or "").splitlines() if ln.strip()]
    summary = lines[-1] if lines else f"gate exit {proc.returncode}"
    return ok, summary


def _run_gates(
    gate_script: Path, improvement_files: list[Path], project_root: Path
) -> dict[str, tuple[bool, str]]:
    """Run the gate for each file (parallel; deterministic mapping keyed by stem)."""
    from concurrent.futures import ThreadPoolExecutor

    if not improvement_files:
        return {}
    workers = min(8, max(1, os.cpu_count() or 1))
    results: dict[str, tuple[bool, str]] = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_run_gate, gate_script, f, project_root): f.stem
            for f in improvement_files
        }
        for future, stem in futures.items():
            results[stem] = future.result()
    return results


def _improvement_files(project_root: Path) -> list[Path]:
    impr_dir = project_root / ".rddf" / "improvements"
    if not impr_dir.is_dir():
        return []
    return sorted(p for p in impr_dir.glob("*.md") if p.is_file())


def check(
    project_root: str | os.PathLike[str],
    baseline_path: str | os.PathLike[str] | None = None,
    gate_script: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """Classify every improvement against the baseline (read-only)."""
    root = Path(project_root).resolve()
    baseline = Path(baseline_path) if baseline_path else root / DEFAULT_BASELINE_REL
    gate = Path(gate_script) if gate_script else root / DEFAULT_GATE_REL

    fingerprint = compute_gate_fingerprint(root, gate)
    data = _load_baseline(baseline)
    entries: dict[str, Any] = data["entries"]
    baseline_fp = str(data.get("gate_fingerprint", ""))
    stale_baseline = baseline_fp != fingerprint

    files = _improvement_files(root)
    active = _active_pool(root)

    result: dict[str, Any] = {
        "baseline_path": str(baseline),
        "gate_fingerprint": fingerprint,
        "baseline_fingerprint": baseline_fp,
        "stale_baseline": stale_baseline,
        "improvements_total": len(files),
        "exempt": [],
        "pass": [],
        "new_failure": [],
        "modified_failure": [],
        "active_failure": [],
        "stale_entry": [],
        "gate_fail_count": 0,
    }
    present: set[str] = set()
    queued: list[tuple[str, bool, bool]] = []
    for f in files:
        name = f.stem
        present.add(name)
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            text = ""
        norm_sha = normalize_improvement_sha256(text)
        in_baseline = name in entries
        base_sha = entries[name].get("sha256") if in_baseline else None
        is_active = name in active

        if not is_active and in_baseline and base_sha == norm_sha:
            result["exempt"].append(name)
            continue
        queued.append((name, is_active, in_baseline))

    by_name = {f.stem: f for f in files}
    gate_results = _run_gates(
        gate, [by_name[name] for name, _a, _b in queued], root
    )
    stale_extra: list[str] = []
    for name, is_active, in_baseline in queued:
        ok, summary = gate_results[name]
        if not ok:
            result["gate_fail_count"] += 1
        if is_active:
            if ok:
                result["pass"].append(name)
            else:
                result["active_failure"].append({"name": name, "message": summary})
            continue
        if ok:
            result["pass"].append(name)
            if in_baseline:
                # baseline entry that now passes ⇒ advisory stale_entry (suggest --refresh)
                stale_extra.append(name)
        elif in_baseline:
            result["modified_failure"].append({"name": name, "message": summary})
        else:
            result["new_failure"].append({"name": name, "message": summary})

    result["stale_entry"] = sorted(
        {name for name in entries if name not in present} | set(stale_extra)
    )
    return result


def has_violations(result: dict[str, Any]) -> bool:
    return bool(
        result.get("stale_baseline")
        or result.get("new_failure")
        or result.get("modified_failure")
        or result.get("active_failure")
    )


def refresh(
    project_root: str | os.PathLike[str],
    baseline_path: str | os.PathLike[str] | None = None,
    gate_script: str | os.PathLike[str] | None = None,
    accept_new_entries: int | None = None,
) -> dict[str, Any]:
    """Rewrite the baseline (the ONLY write entry). Growth needs an explicit count."""
    from _lib.core.atomic_write import atomic_write_json

    root = Path(project_root).resolve()
    baseline = Path(baseline_path) if baseline_path else root / DEFAULT_BASELINE_REL
    gate = Path(gate_script) if gate_script else root / DEFAULT_GATE_REL

    fingerprint = compute_gate_fingerprint(root, gate)
    existing_entries: dict[str, Any] = {}
    if baseline.is_file():
        existing_entries = _load_baseline(baseline)["entries"]

    files = _improvement_files(root)
    gate_results = _run_gates(gate, files, root)
    fail_entries: dict[str, dict[str, str]] = {}
    for f in files:
        ok, summary = gate_results[f.stem]
        if ok:
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            text = ""
        fail_entries[f.stem] = {
            "sha256": normalize_improvement_sha256(text),
            "gate_summary": summary,
        }

    new_names = sorted(set(fail_entries) - set(existing_entries))
    removed_names = sorted(set(existing_entries) - set(fail_entries))

    refused_reason: str | None = None
    if new_names:
        if accept_new_entries is None:
            refused_reason = (
                f"baseline growth (+{len(new_names)}) requires --accept-new-entries <N>"
            )
        elif accept_new_entries != len(new_names):
            refused_reason = (
                f"--accept-new-entries {accept_new_entries} != new entries "
                f"count {len(new_names)}"
            )
    elif accept_new_entries is not None and accept_new_entries != 0:
        refused_reason = (
            f"--accept-new-entries {accept_new_entries} != new entries count 0"
        )

    result: dict[str, Any] = {
        "baseline_path": str(baseline),
        "gate_fingerprint": fingerprint,
        "new_entries": new_names,
        "removed_entries": removed_names,
        "written": False,
        "refused": refused_reason is not None,
        "refused_reason": refused_reason,
    }
    if refused_reason is not None:
        return result

    try:
        gate_rel = str(gate.resolve().relative_to(root))
    except ValueError:
        gate_rel = str(gate)
    data = {
        "schema_version": SCHEMA_VERSION,
        "confirmed_at": datetime.now(timezone.utc).isoformat(),
        "gate_script": gate_rel,
        "gate_fingerprint": fingerprint,
        "counts": {
            "improvements": len(files),
            "gate_fail": len(fail_entries),
        },
        "entries": {k: fail_entries[k] for k in sorted(fail_entries)},
    }
    atomic_write_json(baseline, data, indent=2)
    result["written"] = True
    return result


def _print_check_human(result: dict[str, Any]) -> None:
    print(
        f"baseline: {result['baseline_path']} | "
        f"exempt={len(result['exempt'])} pass={len(result['pass'])} "
        f"total={result['improvements_total']}"
    )
    if result["stale_baseline"]:
        print(
            "stale_baseline: gate_fingerprint mismatch "
            f"(baseline={result['baseline_fingerprint']} current={result['gate_fingerprint']})"
        )
    for cls in ("new_failure", "modified_failure", "active_failure"):
        for item in result[cls]:
            print(f"{cls}: {item['name']} — {item['message']}")
    for name in result["stale_entry"]:
        print(f"stale_entry (advisory): {name}")


def _print_refresh_human(result: dict[str, Any]) -> None:
    if result["refused"]:
        print(f"REFUSED: {result['refused_reason']}")
        if result["new_entries"]:
            print("new entries: " + ", ".join(result["new_entries"]))
        return
    print(
        f"baseline written: {result['baseline_path']} "
        f"(new={len(result['new_entries'])}, removed={len(result['removed_entries'])})"
    )
    if result["new_entries"]:
        print("new entries: " + ", ".join(result["new_entries"]))
    if result["removed_entries"]:
        print("removed entries: " + ", ".join(result["removed_entries"]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python3 -m _lib.improvement_hard_gate_baseline")
    parser.add_argument(
        "--project-root", default=os.environ.get("PROJECT_ROOT", ".")
    )
    parser.add_argument("--baseline", default=None)
    parser.add_argument("--gate-script", default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--accept-new-entries", type=int, default=None)
    args = parser.parse_args(argv)

    if args.accept_new_entries is not None and not args.refresh:
        print(
            "ERROR: --accept-new-entries is only valid with --refresh",
            file=sys.stderr,
        )
        return 2

    try:
        if args.refresh:
            result = refresh(
                args.project_root,
                args.baseline,
                args.gate_script,
                args.accept_new_entries,
            )
            if args.json:
                print(json.dumps(result, sort_keys=True, ensure_ascii=False))
            else:
                _print_refresh_human(result)
            return 1 if result["refused"] else 0
        result = check(args.project_root, args.baseline, args.gate_script)
        if args.json:
            print(json.dumps(result, sort_keys=True, ensure_ascii=False))
        else:
            _print_check_human(result)
        return 1 if has_violations(result) else 0
    except BaselineError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
