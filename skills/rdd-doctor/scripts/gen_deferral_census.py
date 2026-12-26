"""Generate the project-local deferral census (planner input).

The census lists every terminal / historical unregistered deferral in the
audited project. It is a **standalone** generator because ``rdd-doctor`` is
read-only: the ``deferral-registration`` check only points at the project's
own census document when present, or tells the reader to run this script.

Usage::

    python3 skills/rdd-doctor/scripts/gen_deferral_census.py \\
        --project-root . --out docs/audit/deferral-registration-census-2026-12-26.md

Output is deterministic for a given ``--date`` (rows sorted, no timestamp);
writing into ``SCAN_DIRS`` (``.rddf/improvements`` / ``.rddf/reviews``) is
refused so the census can never feed itself back into the scanner.
"""
from __future__ import annotations

import argparse
import datetime
import os
import sys
from pathlib import Path

# Locate the package root (the directory holding `_lib/`) — same layout both
# in a repo checkout and in the symlinked global install (~/.agents/skills).
for _parent in Path(__file__).resolve().parents:
    if (_parent / "_lib" / "deferral_registration.py").is_file():
        if str(_parent) not in sys.path:
            sys.path.insert(0, str(_parent))
        break

from _lib.deferral_registration import SCAN_DIRS, scan_terminal_findings  # noqa: E402
from _lib.dashboard.improvement_status import classify_improvement_status  # noqa: E402
from _lib.state_reader import read_improvement_entries  # noqa: E402

_CENSUS_DIR = "docs/audit"
_HEADER = "| # | 来源文档 | 行号 | 短语 | 文档终态判定 | 建议动作 |"
_SEPARATOR = "|---:|---|---:|---|---|---|"
_ACTION_IMPROVEMENT = (
    "终态文档里的历史 deferral：确认是否仍有欠账未落载体；若是则立项补载体"
)
_ACTION_REVIEWS = (
    "历史审查留痕：确认是否仍有真欠账；若是则立项补载体，否则留档即可"
)
_REVIEWS_LABEL = "reviews 面（历史审查留痕）"


def _status_map(project_root: Path) -> dict[str, str]:
    try:
        entries = read_improvement_entries(str(project_root))
    except Exception:  # noqa: BLE001 — best effort; labels fall back to 待讨论
        return {}
    out: dict[str, str] = {}
    for e in entries:
        if isinstance(e, dict) and e.get("name"):
            out[str(e["name"])] = str(e.get("status") or "")
    return out


def _terminal_label(rel: str, statuses: dict[str, str]) -> str:
    if rel.startswith(".rddf/reviews/"):
        return _REVIEWS_LABEL
    name = Path(rel).name
    if name.endswith(".md"):
        name = name[: -3]
    _is_terminal, label = classify_improvement_status(statuses.get(name, ""))
    return f"improvement 终态（{label}）"


def _action_for(rel: str) -> str:
    return _ACTION_REVIEWS if rel.startswith(".rddf/reviews/") else _ACTION_IMPROVEMENT


def build_census(project_root: str | Path, date: str) -> str:
    """Render the census markdown for ``project_root`` at ``date``."""
    root = Path(project_root)
    statuses = _status_map(root)
    items = sorted(
        scan_terminal_findings(str(root)),
        key=lambda f: (f.path, f.line, f.phrase),
    )
    n_improvements = sum(1 for f in items if not f.path.startswith(".rddf/reviews/"))
    n_reviews = len(items) - n_improvements
    lines = [
        f"# Deferral 普查清单 — {date}",
        "",
        "> **用户交付物**（供 planner 决定哪些历史欠账需要补载体；**不代写** improvement）。",
        "> 来源：`rddf doctor` 的 `deferral-registration` 终态/历史文档面"
        "（`_lib.deferral_registration.scan_terminal_findings`）。",
        "> 生成器：`skills/rdd-doctor/scripts/gen_deferral_census.py`。",
        f"> 口径：裸措辞（引号 / 反引号 / 术语列举的引用不算）+ 未带登记目标。",
        f"共 **{len(items)}** 条：improvements 终态文档 {n_improvements} 条 + "
        f"`.rddf/reviews/**` 历史留痕 {n_reviews} 条。",
        "",
        _HEADER,
        _SEPARATOR,
    ]
    for i, item in enumerate(items, 1):
        lines.append(
            f"| {i} | `{item.path}` | {item.line} | {item.phrase} | "
            f"{_terminal_label(item.path, statuses)} | {_action_for(item.path)} |"
        )
    return "\n".join(lines) + "\n"


def _inside_scan_dirs(root: Path, out: Path) -> bool:
    try:
        resolved = out.resolve()
        root_resolved = root.resolve()
    except OSError:
        return False
    for rel in SCAN_DIRS:
        base = (root_resolved / rel).resolve()
        if resolved == base or base in resolved.parents:
            return True
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--project-root",
        default=os.environ.get("RDDF_PROJECT_ROOT", "."),
        help="project root (default: $RDDF_PROJECT_ROOT or '.')",
    )
    parser.add_argument("--out", default=None, help="output markdown path")
    parser.add_argument(
        "--date",
        default=datetime.date.today().isoformat(),
        help="date used in the file name and title (default: today)",
    )
    args = parser.parse_args(argv)

    root = Path(args.project_root).resolve()
    date = args.date
    out = (
        Path(args.out)
        if args.out
        else Path(_CENSUS_DIR) / f"deferral-registration-census-{date}.md"
    )
    if not out.is_absolute():
        out = root / out

    if _inside_scan_dirs(root, out):
        print(
            f"refusing to write the census into SCAN_DIRS: {out}",
            file=sys.stderr,
        )
        return 2

    text = build_census(root, date)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(out)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
