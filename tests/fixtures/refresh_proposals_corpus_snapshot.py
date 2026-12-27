"""刷新语料 golden snapshot（AC4）—— **新增 improvement 后必须同 PR 运行**。

用法：
    python3 tests/fixtures/refresh_proposals_corpus_snapshot.py

产物：`tests/fixtures/proposals_corpus_snapshot.json`
- ``generated_at``：刷新时刻
- ``corpus_count``：**动态**语料计数（不得写死）
- ``shape_labels``：全语料的形态标签汇总
- ``items[name]``：每份 improvement 的形态标签 + 生成物 sha256（指纹，体积 ~60KB）
"""
from __future__ import annotations

import datetime
import hashlib
import importlib.util
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_SCRIPT = ROOT / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"
_spec = importlib.util.spec_from_file_location("gen_fp_refresh", _SCRIPT)
gen_fp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen_fp)

SNAPSHOT = ROOT / "tests" / "fixtures" / "proposals_corpus_snapshot.json"
IMPROVEMENTS_DIR = ROOT / ".rddf" / "improvements"


def tracked_improvements() -> list[pathlib.Path]:
    """Improvement files **known to git** (committed or staged).

    The snapshot is a *tracked* fixture: it must describe what a clean
    checkout contains. Globbing the working tree instead counted **untracked
    drafts** — a planning session's in-flight improvement files — as if they
    were part of the corpus, so every draft turned ``--quick`` / ``--full``
    red for everyone sharing the worktree, and the red was about nothing
    that change touched.

    Untracked drafts are a normal mid-work state; they enter this guard when
    they are ``git add``-ed, which is exactly the point where the commit must
    carry the refreshed snapshot.

    Falls back to the working-tree glob when git is unavailable (tarball /
    non-git export), i.e. the previous behaviour.
    """
    try:
        out = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "-z", "--",
             str(IMPROVEMENTS_DIR.relative_to(ROOT))],
            capture_output=True,
            check=True,
        ).stdout.decode()
    except (OSError, subprocess.SubprocessError):
        return sorted(IMPROVEMENTS_DIR.glob("*.md"))
    # A tracked-but-deleted file is still in the index; it has no content to
    # snapshot, so only files that exist on disk are kept.
    return sorted(
        ROOT / rel for rel in out.split("\0")
        if rel.endswith(".md") and (ROOT / rel).is_file()
    )


IMPROVEMENTS = tracked_improvements()


def _what_changes(text: str) -> str:
    marker = "## What Changes"
    if marker not in text:
        return ""
    rest = text.split(marker, 1)[1]
    for stop in ("\n## Capabilities", "\n## Impact", "\n## Acceptance"):
        if stop in rest:
            rest = rest.split(stop, 1)[0]
    return rest.strip()


def main() -> int:
    items: dict[str, dict] = {}
    totals = {"table_row": 0, "bullet": 0, "numbered": 0, "other": 0}
    for path in IMPROVEMENTS:
        md = path.read_text(encoding="utf-8")
        labels = gen_fp.shape_labels(md)
        for k, v in labels.items():
            totals[k] += v
        try:
            out = gen_fp.generate_full_proposal(path.stem, md, improvement_name=path.stem)
        except gen_fp.MissingGeneratorInputError:
            # 契约 B（缺生成器输入段 ⇒ 拒绝生成）：记入快照「拒绝集」，不记 sha256
            items[path.stem] = {"labels": labels, "expected": "refused"}
            continue
        items[path.stem] = {
            "labels": labels,
            "sha256": hashlib.sha256(out.encode("utf-8")).hexdigest(),
        }
    data = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "corpus_count": len(IMPROVEMENTS),
        "shape_labels": totals,
        "items": items,
    }
    SNAPSHOT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"snapshot refreshed: {len(IMPROVEMENTS)} improvements → {SNAPSHOT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
