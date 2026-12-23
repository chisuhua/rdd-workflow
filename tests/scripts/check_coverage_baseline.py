#!/usr/bin/env python3
"""Per-file coverage baseline ratchet (add-test-coverage-baseline-gate).

Compares `.rddf/state/coverage.json` (written by `./test.sh --python` / CI)
against `tests/KNOWN_COVERAGE.txt`:

    <relative file path>\\t<floor percentage>

Rules:
  * measured = floor(percent_covered to 0.1); `measured < floor` ⇒ exit 1.
  * a coverage file absent from the ledger ⇒ exit 1 (no silent pass-through).
  * a ledger row whose file does not exist on disk ⇒ exit 1 (orphan row).
  * two coverage keys resolving to the same physical file ⇒ exit 1
    (identity-merge shim double-key regression guard).

Single-step runs (`./test.sh --unit` / `--integration`) collect coverage but do
not compare; pass `--single-step` (or `COVERAGE_SINGLE_STEP=1`) to get the
explicit skip notice instead of a false red.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_COVERAGE = ROOT / ".rddf" / "state" / "coverage.json"
DEFAULT_LEDGER = ROOT / "tests" / "KNOWN_COVERAGE.txt"

WORKTREE_NOTICE = (
    "⚠️ coverage baseline gate: linked worktree — ratchet not verified here "
    "(run ./test.sh --python in the main repo)"
)


def _floor_01(pct: float) -> float:
    return math.floor(pct * 10 + 1e-9) / 10.0


def load_ledger(path: Path) -> dict[str, float]:
    ledger: dict[str, float] = {}
    if not path.is_file():
        return ledger
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) != 2:
            raise ValueError(f"{path}:{lineno}: expected `<path>\\t<floor>`")
        rel, value = parts[0].strip(), parts[1].strip()
        try:
            ledger[rel] = float(value)
        except ValueError as exc:
            raise ValueError(f"{path}:{lineno}: invalid floor {value!r}") from exc
    return ledger


def normalize_files(raw_files: dict, root: Path) -> tuple[dict[str, float], list[str]]:
    """Return (relpath→percent, duplicate-physical-file errors)."""
    by_real: dict[str, list[str]] = {}
    normalized: dict[str, float] = {}
    for key, info in raw_files.items():
        p = Path(key)
        if p.is_absolute():
            try:
                rel = str(p.resolve().relative_to(root.resolve()))
            except ValueError:
                rel = str(p)
        else:
            rel = os.path.normpath(str(p))
        pct = float(((info or {}).get("summary") or {}).get("percent_covered", 0.0))
        normalized[rel] = pct
        real = os.path.realpath(root / rel)
        by_real.setdefault(real, []).append(rel)
    errors = [
        f"duplicate physical file ({', '.join(keys)}) → {real}"
        for real, keys in by_real.items()
        if len(keys) > 1
    ]
    return normalized, errors


def check(coverage_path: Path, ledger_path: Path, root: Path) -> tuple[bool, list[str]]:
    messages: list[str] = []
    if not coverage_path.is_file():
        return False, [f"coverage report missing: {coverage_path}"]
    try:
        payload = json.loads(coverage_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError) as exc:
        return False, [f"coverage report unreadable: {exc}"]

    try:
        ledger = load_ledger(ledger_path)
    except ValueError as exc:
        return False, [str(exc)]

    files, dup_errors = normalize_files(payload.get("files") or {}, root)
    if dup_errors:
        return False, dup_errors

    # Orphan ledger rows: file no longer exists on disk.
    for rel in sorted(ledger):
        if not (root / rel).is_file():
            messages.append(f"orphan ledger row (file missing): {rel}")

    # Unlisted files in coverage + per-file floor check.
    for rel, pct in sorted(files.items()):
        measured = _floor_01(pct)
        if rel not in ledger:
            messages.append(
                f"unlisted file in coverage (add to {ledger_path.name}): "
                f"{rel} (measured {measured:.1f})"
            )
            continue
        floor = ledger[rel]
        if measured + 1e-9 < floor:
            messages.append(
                f"below floor: {rel} (measured {measured:.1f} < floor {floor:.1f})"
            )

    # Ledger rows with positive floors not present in the report ⇒ measured 0.
    for rel, floor in sorted(ledger.items()):
        if rel in files:
            continue
        if floor > 0 and (root / rel).is_file():
            messages.append(
                f"not measured (treated as 0.0 < floor {floor:.1f}): {rel}"
            )

    return (not messages), messages


def _abs_git_path(root: Path, out: str) -> str:
    p = Path(out.strip())
    if not p.is_absolute():
        p = root / p
    return os.path.abspath(str(p))


def _is_linked_worktree(root: Path) -> bool:
    """Same predicate as `_lib/cli/__main__.py::_is_in_worktree`.

    `--git-common-dir` != `--git-dir` in a linked worktree (equal in the main
    repo). Submodule short-circuit (ADR-0033): `--show-superproject-working-tree`
    non-empty ⇒ False (strict). git unavailable / non-zero exit / any error ⇒
    False (strict, fail-closed).
    """
    try:
        r_super = subprocess.run(
            ["git", "rev-parse", "--show-superproject-working-tree"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if r_super.returncode == 0 and r_super.stdout.strip():
            return False
        common = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=10,
        )
        git_dir = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return False
    if common.returncode != 0 or git_dir.returncode != 0:
        return False
    return _abs_git_path(root, common.stdout) != _abs_git_path(root, git_dir.stdout)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coverage", default=str(DEFAULT_COVERAGE))
    parser.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument(
        "--single-step",
        action="store_true",
        help="collect-only mode (no baseline compare; prints a stderr notice)",
    )
    args = parser.parse_args(argv)

    if args.single_step or os.environ.get("COVERAGE_SINGLE_STEP") == "1":
        print(
            "ℹ️  coverage baseline gate skipped in single-step mode "
            "(run ./test.sh --python for the merged comparison)",
            file=sys.stderr,
        )
        return 0

    if _is_linked_worktree(Path(args.root)) and not os.environ.get("CI"):
        print(WORKTREE_NOTICE, file=sys.stderr)
        return 0

    ok, messages = check(Path(args.coverage), Path(args.ledger), Path(args.root))
    if ok:
        payload = json.loads(Path(args.coverage).read_text(encoding="utf-8"))
        print(f"✅ coverage baseline gate: {len(payload.get('files') or {})} files OK")
        return 0
    print("❌ coverage baseline gate failed:")
    for msg in messages:
        print(f"  - {msg}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
