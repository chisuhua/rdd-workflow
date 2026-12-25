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
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional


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

# `<TODO>` / `<FIXME>` are placeholder syntax in document templates, not a
# marker left in code.
_PLACEHOLDER_PATTERN = re.compile(r"<(?:TODO|FIXME|HACK|WORKAROUND)>")

# Path prefixes whose markers are fixtures, not leftover debt (single source;
# the doctor review-debt check imports this).
_SKIP_PATH_PREFIXES: tuple[str, ...] = ("tests/",)

# Files that contain the marker vocabulary BY DESIGN. Each entry needs a
# non-empty reason: this list is an accountability ledger, not a dumping ground.
# Entries pointing at production source paths are legal (the vocabulary check
# itself lives in production code).
_VOCABULARY_FILES: dict[str, str] = {
    "_lib/review_debt_checker.py": "defines _TODO_PATTERN",
    "_lib/hook_whitelist.py": "parses ticket references (TODO(<ticket>))",
    "_lib/cli/archive_debt_gate_cmd.py": (
        "describes the debt-marker vocabulary it scans for (P3 archive gate)"
    ),
    "skills/rdd-doctor/scripts/checks/review_debt_check.py": "this check itself",
    "skills/roadmap/scripts/objective_add.sh": "objective template emits TODO placeholders",
    "skills/add-improve/scripts/detect_cross_repo_impact.py": "template emits <!-- TODO: 由人类填写 -->",
    "skills/rdd-builder/scripts/phase2_5_review.sh": "P2.5 gate blocking message mentions TODO",
}

# Per-repo exemption list (committed, top-level `.rddf/`).
REVIEW_DEBT_EXEMPTIONS_REL = ".rddf/review-debt-exemptions.txt"

# The repo-level escape hatch must never point at the checking machinery
# itself (ADR-0014 decision 6 boundary 3). The code-level vocabulary is
# different: it points at production source by definition (no path ban).
_FORBIDDEN_REPO_EXEMPTION_PREFIXES: tuple[str, ...] = (
    "_lib/",
    "skills/rdd-builder/",
    "skills/rdd-doctor/",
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


def _load_exemptions(project_root: "str | Path") -> List[str]:
    """Read the per-repo review-debt exemption list (one relative path/line).

    A missing or unreadable file ⇒ no exemptions (fail-closed to "scan all",
    never fail-open to "exempt all").
    """
    path = Path(project_root) / REVIEW_DEBT_EXEMPTIONS_REL
    if not path.is_file():
        return []
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    out: List[str] = []
    for raw in content.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        out.append(line)
    return out


def _is_valid_exemption(entry: str) -> bool:
    """Reject absolute paths, traversal and Windows separators (fail-closed)."""
    if not entry or entry.startswith(("/", "\\")):
        return False
    if "\\" in entry:
        return False
    return ".." not in entry.split("/")


def is_forbidden_repo_exemption(entry: str) -> bool:
    """True when a repo-level exemption entry points at the checking machinery."""
    return entry.strip().startswith(_FORBIDDEN_REPO_EXEMPTION_PREFIXES)


def is_allowed_repo_exemption(entry: str) -> bool:
    """Syntactically valid AND not pointing at the checking machinery."""
    return _is_valid_exemption(entry) and not is_forbidden_repo_exemption(entry)


def effective_exemptions(project_root: "str | Path") -> set[str]:
    """The exemption entries that may actually suppress findings (fail-closed)."""
    return {
        entry
        for entry in _load_exemptions(project_root)
        if is_allowed_repo_exemption(entry)
    }


def classify_marker(
    line: str,
    rel_path: str,
    exemptions: set[str] | None = None,
) -> str:
    """Classify a marker-bearing line as ``"debt"`` or ``"exempt:<source>"``.

    Single source of the judgement shared by the P2.5 gate and rdd-doctor.
    Sources: ``ticket``, ``placeholder``, ``path-prefix``, ``vocabulary``,
    ``repo-exemptions-file``.
    """
    if _TICKETED_PATTERN.search(line):
        return "exempt:ticket"
    if _PLACEHOLDER_PATTERN.search(line):
        return "exempt:placeholder"
    if rel_path.startswith(_SKIP_PATH_PREFIXES):
        return "exempt:path-prefix"
    if rel_path in _VOCABULARY_FILES:
        return "exempt:vocabulary"
    if exemptions and rel_path in exemptions:
        return "exempt:repo-exemptions-file"
    return "debt"


def stale_vocabulary_entries(project_root: "str | Path") -> List[str]:
    """Vocabulary entries whose file exists but no longer contains any marker.

    An entry that no longer suppresses anything is rotting debt in the other
    direction — report it as cleanable rather than silently keeping it.
    """
    root = Path(project_root)
    stale: List[str] = []
    for rel in _VOCABULARY_FILES:
        path = root / rel
        if not path.is_file():
            continue  # missing file in a minimal fixture: nothing to clean up
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if not _TODO_PATTERN.search(text):
            stale.append(rel)
    return sorted(stale)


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


def find_persisted_receipt(
    debt_root: "str | Path",
    change_name: str,
    after: datetime,
) -> Optional[Path]:
    """The debt receipt of ``change_name`` written **after** ``after`` — or None.

    Single source of the receipt rule (the three candidate paths + the
    "written after the implementation window" freshness rule). Both the P2.5
    gate (``check_review_debt_recorded``) and the P3 archive gate call it, so
    the two cannot drift on *what counts as registered*.

    Raises OSError when a candidate exists but cannot be read (the caller
    turns that into a fail-closed verdict — never a silent pass).
    """
    for debt in debt_candidates(debt_root, change_name):
        try:
            if not debt.is_file():
                continue
            mtime = datetime.fromtimestamp(debt.stat().st_mtime, tz=timezone.utc)
        except (OSError, IOError, PermissionError) as e:
            raise OSError(f"cannot read debt file {debt}: {e!r}") from e
        if mtime > after:
            return debt
    return None


def _git(repo_root: "str | Path", args: List[str], timeout: int = 30) -> Optional[str]:
    """Run a git command in ``repo_root``; None when git cannot answer."""
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_root), *args],
            capture_output=True, text=True, timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout


def committed_delta_files(
    repo_root: "str | Path",
    base: str,
    tip: str,
) -> Optional[List[str]]:
    """Files changed between ``base`` and ``tip`` — **committed** content only.

    Returns None when git cannot answer (not a repo / bad ref) so the caller
    reports "scope not established" instead of scanning the whole tree (an
    unscoped scan charges other people's TODOs to this change).
    """
    out = _git(repo_root, ["diff", "--name-only", f"{base}..{tip}"])
    if out is None:
        return None
    return [line.strip() for line in out.splitlines() if line.strip()]


def commit_time(repo_root: "str | Path", rev: str) -> Optional[datetime]:
    """Committer time of ``rev`` as an aware UTC datetime (None when unknown)."""
    out = _git(repo_root, ["show", "-s", "--format=%ct", rev])
    if out is None:
        return None
    raw = out.strip()
    if not raw.isdigit():
        return None
    return datetime.fromtimestamp(int(raw), tz=timezone.utc)


@dataclass
class DeltaScan:
    """Outcome of scanning a **committed** delta (``base..tip``) for debt markers.

    Fields:
      markers: (relative_path, line_no) tuples of un-exempted debt markers.
      exempted_count: markers exempted by the shared policy.
      exemption_sources: sorted distinct sources that exempted markers.
      files_scanned: number of files actually read.
      scope_established: False when the delta could not be scoped (git could
        not answer) — the caller MUST NOT read that as "no debt".
    """

    markers: List[tuple] = None  # type: ignore[assignment]
    exempted_count: int = 0
    exemption_sources: tuple = ()
    files_scanned: int = 0
    scope_established: bool = True

    def __post_init__(self) -> None:
        if self.markers is None:
            self.markers = []


def scan_committed_delta(
    repo_root: "str | Path",
    base: str,
    tip: str,
    exemptions: Optional[set] = None,
) -> DeltaScan:
    """Scan the committed delta (``base..tip``) for debt markers.

    Content is read **at** ``tip`` (``git show``), so the result does not
    depend on the working tree state (the P3 archive gate runs after the
    aggregate commit, where ``git diff`` against a ref is empty).

    The marker judgement reuses :func:`classify_marker` — the same vocabulary
    and exemption policy the P2.5 gate and rdd-doctor use.
    """
    root = Path(repo_root)
    names = committed_delta_files(root, base, tip)
    if names is None:
        return DeltaScan(scope_established=False)
    if exemptions is None:
        exemptions = effective_exemptions(root)

    markers: List[tuple] = []
    exempted_count = 0
    sources: set = set()
    files_scanned = 0
    for rel in names:
        rel_path = Path(rel)
        if rel_path.parts and rel_path.parts[0] in _SKIP_TOP_DIRS:
            continue
        if rel_path.suffix not in SUPPORTED_LANG_EXTENSIONS:
            continue
        content = _git(root, ["show", f"{tip}:{rel}"])
        if content is None:
            continue
        files_scanned += 1
        for line_no, line in enumerate(content.splitlines(), start=1):
            if not _TODO_PATTERN.search(line):
                continue
            verdict = classify_marker(line, rel, exemptions)
            if verdict == "debt":
                markers.append((rel, line_no))
            else:
                exempted_count += 1
                sources.add(verdict.split(":", 1)[1])

    return DeltaScan(
        markers=markers,
        exempted_count=exempted_count,
        exemption_sources=tuple(sorted(sources)),
        files_scanned=files_scanned,
        scope_established=True,
    )


@dataclass
class ReviewDebtVerdict:
    """Outcome of ``check_review_debt_recorded``.

    Fields:
      persisted: True if a valid debt file exists for this change
                 (mtime > execute_finished_at AND naming convention matches).
      reason: Human-readable explanation.
      found_count: Number of un-exempted TODO markers (real debt) in supported langs.
      new_todos: List of (relative_path, line_no) tuples for real debt markers.
      exempted_count: Number of markers exempted by the shared policy.
      exemption_sources: Sorted distinct sources that exempted markers.
      stale_vocabulary: Vocabulary entries whose file no longer holds markers.
    """

    persisted: bool
    reason: str
    found_count: int = 0
    new_todos: List[tuple] = None  # type: ignore[assignment]
    exempted_count: int = 0
    exemption_sources: tuple[str, ...] = ()
    stale_vocabulary: tuple[str, ...] = ()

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
    exempted_count = 0
    exemption_sources: set[str] = set()
    exemptions = effective_exemptions(debt_path)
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
            if not _TODO_PATTERN.search(line):
                continue
            verdict = classify_marker(line, str(rel), exemptions)
            if verdict == "debt":
                new_todos.append((str(rel), line_no))
            else:
                exempted_count += 1
                exemption_sources.add(verdict.split(":", 1)[1])

    scope_note = "" if diff_scoped else "未做 diff，可能计入他人债务；"

    # Check for debt receipt (new path + legacy dual-read, single source).
    try:
        receipt = find_persisted_receipt(debt_path, change_name, execute_finished_at)
    except (OSError, IOError, PermissionError) as e:
        return ReviewDebtVerdict(
            persisted=False,
            reason=str(e),
        )
    persisted = receipt is not None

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
        exempted_count=exempted_count,
        exemption_sources=tuple(sorted(exemption_sources)),
        stale_vocabulary=tuple(stale_vocabulary_entries(debt_path)),
    )