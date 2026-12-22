"""Phase 2.5 review-debt checker (ADR-0014 enforcement point).

The real caller is ``skills/rdd-builder/scripts/phase2_5_review.sh``, which runs
this BEFORE the 4-option merge/revise/abandon/archive decision. An earlier
revision of this docstring named ``skills/guide-ship/scripts/ship_review.sh``,
a path removed by the v4 stage merge — and the gate went unnoticed for two
months precisely because nothing called it (wire-review-debt-gate-phase25).
It does NOT run after the worktree commit: at that point ``git diff`` is empty
and the scan would find nothing.

Per ADR-0014 (decision 6), users must either record a debt receipt at
``.rddf/reviews/debt/<change>.md`` or explicitly skip. The two legacy forms
under ``.rddf/improvements/`` are still dual-read via ``debt_candidates``
(the single source of the three candidate paths).
The check classifies a debt file as "valid for current change" only
if its mtime > execute_finished_at (Scenario E).

**Cwd-independence**: caller MUST pass absolute ``project_root``.
The function never reads ``os.getcwd()``.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import List


# All 18 language file extensions per ADR-0027 scope
SUPPORTED_LANG_EXTENSIONS: tuple[str, ...] = (
    ".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java",
    ".rb", ".sh", ".bash", ".cpp", ".cc", ".cxx", ".h", ".hpp",
    ".swift", ".kt",
)

# Match TODO/FIXME/HACK/WORKAROUND markers (case-sensitive to avoid
# matching identifiers like "todo_app")
_TODO_PATTERN = re.compile(r"\b(?:TODO|FIXME|HACK|WORKAROUND)\b")

# A marker that references a ticket — ``TODO(RDDF-123)`` — is registered work,
# not leftover debt. This pattern used to live only in rdd-doctor's review-debt
# check, so the P2.5 gate and the doctor disagreed on what counts as debt
# (per wire-review-debt-gate-phase25). It now has a single source HERE; the
# doctor imports it.
_TICKETED_PATTERN = re.compile(
    r"\b(?:TODO|FIXME|HACK|WORKAROUND)\s*\(\s*[a-zA-Z][\w-]*-\d+\s*\)"
)

# Directories that never carry this change's TODOs. The P2.5 scan walks the
# worktree, and `.rddf/` holds planning prose full of the word TODO.
_SKIP_TOP_DIRS = (
    ".rddf", ".git", "node_modules", "__pycache__", ".venv", "venv",
    "third_party", "vendor", "external", "dist", "build",
)


def _is_skipped(scan_root: Path, path: Path) -> bool:
    """True when `path` sits under a top-level directory we never scan."""
    try:
        parts = path.relative_to(scan_root).parts
    except ValueError:
        return True
    return bool(parts) and parts[0] in _SKIP_TOP_DIRS


def _git_touched_files(scan_root: Path, diff_base: str) -> "list[Path] | None":
    """Source files touched since `diff_base`, INCLUDING untracked new files.

    Returns None when git cannot answer (not a repo / bad ref / timeout) so the
    caller can fall back to a recursive walk instead of silently scanning
    nothing. `git diff` alone misses untracked files, which is exactly where a
    brand-new module's TODO lives — hence the second command.
    """
    import subprocess

    def _run(args: "list[str]") -> "str | None":
        try:
            r = subprocess.run(
                ["git", "-C", str(scan_root), *args],
                capture_output=True, text=True, timeout=30,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        return r.stdout if r.returncode == 0 else None

    diff = _run(["diff", "--name-only", diff_base])
    if diff is None:
        return None
    others = _run(["ls-files", "--others", "--exclude-standard"]) or ""
    names = [line.strip() for line in (diff + "\n" + others).splitlines() if line.strip()]
    files: list[Path] = []
    for name in dict.fromkeys(names):
        path = scan_root / name
        if path.is_file() and path.suffix in SUPPORTED_LANG_EXTENSIONS:
            files.append(path)
    return files


def debt_candidates(debt_root: "str | Path", change_name: str) -> List[Path]:
    """The three debt-receipt candidate paths — single source of truth.

    ADR-0014 decision 6: the receipt lives in the execution-evidence
    namespace (``.rddf/reviews/debt/<change>.md``); the two legacy forms under
    ``.rddf/improvements/`` stay dual-read forever. Every consumer MUST call
    this function instead of re-hardcoding a path.
    """
    root = Path(debt_root)
    return [
        root / ".rddf" / "reviews" / "debt" / f"{change_name}.md",
        root / ".rddf" / "improvements" / f"cleanup-{change_name}-debt.md",
        root / ".rddf" / "improvements" / f"{change_name}-debt.md",
    ]


@dataclass
class ReviewDebtVerdict:
    """Outcome of ``check_review_debt_recorded``.

    Fields:
      persisted: True if a valid debt file exists for this change
                 (mtime > execute_finished_at AND naming convention matches).
      reason: Human-readable explanation.
      found_count: Number of TODO markers found in supported langs.
      new_todos: List of (relative_path, line_no) tuples for new TODOs.
    """

    persisted: bool
    reason: str
    found_count: int = 0
    new_todos: List[tuple] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.new_todos is None:
            self.new_todos = []


def check_review_debt_recorded(
    project_root: str,
    change_name: str,
    execute_finished_at: datetime,
    *,
    scan_root: "str | None" = None,
    debt_root: "str | None" = None,
    diff_base: "str | None" = None,
) -> ReviewDebtVerdict:
    """Check whether new TODOs in supported languages have a corresponding
    debt file. Runs BEFORE the 4-option review decision (Phase 2.5).

    Args:
        project_root: Absolute path to the project root. MUST be passed
                      explicitly; never read from cwd. Kept as the first
                      positional argument so existing callers stay valid.
        change_name: Name of the OpenSpec change (e.g., "add-foo").
        execute_finished_at: UTC datetime when execute finished; debt files
                             older than this are not counted for current change.
                             MUST be timezone-aware — the debt-file mtime is
                             built with tz=utc and comparing an aware with a
                             naive datetime raises TypeError.
        scan_root: Where the SOURCE CODE lives (the authoritative worktree root
                   in worktree mode). Defaults to project_root.
        debt_root: Where ``.rddf/improvements/`` lives (the state root — a
                   linked worktree never carries it). Defaults to project_root.
        diff_base: Ref to diff against so only this change's files are scanned.
                   When omitted or unusable, the scan falls back to a recursive
                   walk and the verdict reason says so — an undiffed scan can
                   charge other people's TODOs to this change.

    Returns:
        ReviewDebtVerdict with found_count, persisted, reason, new_todos.

    Raises:
        PermissionError: if .rddf/improvements is not readable.
        OSError: on filesystem errors.
    """
    scan_path = Path(scan_root or project_root).resolve()
    debt_path = Path(debt_root or project_root).resolve()
    improvements_dir = debt_path / ".rddf" / "improvements"

    # Narrow except: only filesystem-related errors.
    try:
        improvements_dir.mkdir(parents=True, exist_ok=True)
        if not improvements_dir.is_dir():
            return ReviewDebtVerdict(
                persisted=False,
                reason=f".rddf/improvements not a directory at {improvements_dir}",
            )
    except (OSError, IOError, PermissionError) as e:
        return ReviewDebtVerdict(
            persisted=False,
            reason=f"cannot access .rddf/improvements: {e!r}",
        )

    # Scan the change's source files for TODO markers. Previously this walked
    # only `project_root.glob(f"*{ext}")` — a NON-recursive top-level scan that
    # finds nothing in a repo whose code lives under `_lib/` and `skills/`,
    # which makes the gate permanently green without ever saying so.
    new_todos: list[tuple[str, int]] = []
    candidates: list[Path] = []
    diff_scoped = False
    if diff_base:
        touched = _git_touched_files(scan_path, diff_base)
        if touched is not None:
            candidates = touched
            diff_scoped = True
    if not diff_scoped:
        for ext in SUPPORTED_LANG_EXTENSIONS:
            candidates.extend(p for p in scan_path.rglob(f"*{ext}") if p.is_file())

    for source_file in candidates:
        if _is_skipped(scan_path, source_file):
            continue
        try:
            rel = source_file.relative_to(scan_path)
        except ValueError:
            continue
        try:
            text = source_file.read_text(encoding="utf-8", errors="replace")
        except (OSError, IOError, PermissionError) as e:
            return ReviewDebtVerdict(
                persisted=False,
                reason=f"cannot read {source_file}: {e!r}",
            )
        for line_no, line in enumerate(text.splitlines(), start=1):
            if _TODO_PATTERN.search(line) and not _TICKETED_PATTERN.search(line):
                new_todos.append((str(rel), line_no))

    scope_note = "" if diff_scoped else "未做 diff，可能计入他人债务；"

    # Check for debt receipt (new path + legacy dual-read, single source).
    persisted = False
    for debt in debt_candidates(debt_path, change_name):
        try:
            if not debt.is_file():
                continue
            mtime = datetime.fromtimestamp(debt.stat().st_mtime, tz=timezone.utc)
            if mtime > execute_finished_at:
                persisted = True
                break
        except (OSError, IOError, PermissionError) as e:
            return ReviewDebtVerdict(
                persisted=False,
                reason=f"cannot read debt file {debt}: {e!r}",
            )

    if persisted:
        reason = f"debt file found for {change_name} (mtime after execute_finished_at)"
    elif new_todos:
        reason = (
            f"{scope_note}found {len(new_todos)} new TODO markers but no debt file for "
            f"{change_name} - please record or skip"
        )
    else:
        reason = "no new TODOs found in supported languages"

    return ReviewDebtVerdict(
        persisted=persisted,
        reason=reason,
        found_count=len(new_todos),
        new_todos=new_todos,
    )