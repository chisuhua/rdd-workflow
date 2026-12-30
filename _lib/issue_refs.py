"""Read an improvement draft's frontmatter ``issue_ref`` / ``gh_repo`` and render the
two **top-level** ``roadmap-meta.yaml`` keys (ADR-0027 §6.3).

This module is the **only** place that decides whether an issue association may be
propagated. Three writers share its product (design D-C):

- ``skills/propose/scripts/propose_change.py`` — skeleton + full branches;
- ``skills/rdd-builder/scripts/generate_full_proposal.py`` — canonical P0 path.

Contract (design D-A / D-B):

- **frontmatter only** —— the body's ``**issue_ref**`` / ``**gh_repo**`` never count;
- ``issue_ref`` must be a bare positive integer; ``gh_repo`` must be ``owner/repo``;
- the two keys are written **together or not at all** — a lone ``issue_refs`` would make
  ``_lib/close_issues.py`` fall back to the hard-coded default repo (wrong repo ⇒ wrong close);
- any violation ⇒ **no keys at all** — never ``issue_refs: []``, never the default repo;
- **never raises**: a malformed draft must not break 立项.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Tuple

#: ``owner/repo`` — exactly one slash, both sides non-empty, no scheme.
GH_REPO_RE = re.compile(r"^[^/:]+/[^/:]+$")
#: a bare, non-negative integer (no quotes, no sign, no decimals).
ISSUE_REF_RE = re.compile(r"^\d+$")


def read_issue_frontmatter(
    improvement_path: Path | str,
) -> Tuple[Optional[int], Optional[str]]:
    """Return ``(issue_ref, gh_repo)`` from the draft's YAML front matter.

    ``(None, None)`` when the file is missing / has no front matter / a value is malformed.
    **Never raises.**
    """
    try:
        content = Path(improvement_path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None, None
    if not content.startswith("---\n"):
        return None, None
    end = content.find("\n---", 4)
    if end == -1:
        return None, None

    issue_ref_raw: Optional[str] = None
    gh_repo_raw: Optional[str] = None
    for line in content[4:end].splitlines():
        # 只认 frontmatter 块内的 `key: value` 头行（正文粗体行不在此块内 ⇒ 不参与）
        if line.startswith("issue_ref:") and issue_ref_raw is None:
            issue_ref_raw = line.split(":", 1)[1].strip()
        elif line.startswith("gh_repo:") and gh_repo_raw is None:
            gh_repo_raw = line.split(":", 1)[1].strip()

    issue_ref: Optional[int] = None
    if issue_ref_raw and ISSUE_REF_RE.match(issue_ref_raw):
        parsed = int(issue_ref_raw)
        if parsed > 0:                       # 0 / 负值 / 非整数 ⇒ 无效
            issue_ref = parsed

    gh_repo: Optional[str] = None
    if gh_repo_raw and GH_REPO_RE.match(gh_repo_raw):
        # 形态补充：仓库标识不得含 @（user@host 形态）也不得带 .git 后缀（clone 路径产物）
        if "@" not in gh_repo_raw and not gh_repo_raw.endswith(".git"):
            gh_repo = gh_repo_raw

    return issue_ref, gh_repo


def issue_refs_fragment(improvement_path: Path | str) -> str:
    """Return the YAML fragment for the two **top-level** keys (or ``""``).

    The fragment is **unindented** ⇒ the keys land at the yaml top level (a sibling of
    the ``roadmap:`` block) — exactly where ``_lib/close_issues.py`` reads them
    (``data.get("issue_refs")`` / ``data.get("gh_repo")``).
    """
    issue_ref, gh_repo = read_issue_frontmatter(improvement_path)
    if issue_ref is None or gh_repo is None:
        return ""
    return f"issue_refs: [{issue_ref}]\ngh_repo: {gh_repo}\n"
