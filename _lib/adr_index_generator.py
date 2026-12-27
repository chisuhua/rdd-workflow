"""ADR Index Generator — the ONLY generator for the docs/adr index table.

Rebuild the index in place:

    python3 _lib/adr_index_generator.py --write docs/adr/README.md

Print it to stdout instead (to inspect or diff):

    python3 _lib/adr_index_generator.py

This module is the single source of truth for the index block. Do not add a
second generator: a former `_lib/sync_adr_index.py` produced 3-column tables
(no date), forced every status to "待定" (it looked for a `## Status` heading
while this repo writes `> **状态**:`), and deleted the
`<!-- ADR_INDEX_START/END -->` markers. Using it corrupted the README with no
error — 3-column tables render perfectly. It is covered by
`tests/unit/test_adr_index_gate.py::test_no_duplicate_adr_index_generator`.

Only the text between the markers is rewritten; the surrounding prose in
README.md is left untouched.

Public API:
    scan_adrs(adr_dir) -> list[dict]
    extract_metadata(adr_path) -> dict | None
    render_table(adrs) -> str (markdown table)
"""
import sys
from pathlib import Path
import re

# Allow running this file directly (`python3 _lib/adr_index_generator.py ...`):
# the script dir (`_lib/`) is on sys.path, not the repo root ⇒ make `_lib.*` importable.
_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

# ADR 编号/引用解析的单一真源 = `_lib/adr_namespace.py`（`adr.namespaces` 可配编号形态）。
# 本模块**不**定义编号正则（AC-4 源码断言）。

_META_PATTERN = re.compile(
    r"^>\s*\*\*(状态|Status|日期|Date|决策者|Decider|Decided by)\*\*:\s*(.+?)\s*$",
    re.MULTILINE,
)


def _find_project_root(adr_dir: Path) -> Path | None:
    """Best-effort project root: nearest ancestor containing ``.rddf/``."""
    try:
        current = adr_dir.resolve()
    except OSError:  # pragma: no cover - defensive
        return None
    for candidate in [current, *current.parents][:8]:
        if (candidate / ".rddf").is_dir():
            return candidate
    return None


def _is_default_namespaces(namespaces: list) -> bool:
    from _lib.adr_namespace import DEFAULT_NAMESPACE

    return list(namespaces) == [DEFAULT_NAMESPACE]


def _glob_scope(namespaces: list) -> str:
    return "ADR-*.md" if _is_default_namespaces(namespaces) else "*.md"


def scan_adrs(
    adr_dir: Path, project_root: Path | None = None, namespaces: list | None = None
) -> list[dict]:
    """Scan adr_dir for ADR files (via ``_lib.adr_namespace``). Return metadata dicts."""
    from _lib.adr_namespace import extract_id_from_filename, handoff_id

    adr_dir = Path(adr_dir)
    if namespaces is None:
        root = Path(project_root) if project_root is not None else _find_project_root(adr_dir)
        from _lib.adr_namespace import DEFAULT_NAMESPACE, load_namespaces

        namespaces = load_namespaces(root)[0] if root is not None else [DEFAULT_NAMESPACE]
    adrs = []
    for path in sorted(adr_dir.glob(_glob_scope(namespaces))):
        canonical = extract_id_from_filename(path.name, namespaces)
        if canonical is None:
            continue
        title = _extract_title(path)
        adrs.append({
            "number": handoff_id(canonical),
            "slug": path.stem,
            "title": title,
            "filename": path.name,
            "path": path,
        })
    return adrs


def _extract_title(path: Path) -> str:
    """Extract title from ADR file (first # heading)."""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line.lstrip("# ").strip()
    return ""


# ---------- status classification (per fix-adr-shape-debt-convergence T4) ----------
#
# ADR Status lines are free text (this repo has a dozen spellings), so nothing
# downstream can consume them. Classification happens **here**, on read - no
# ADR's Status line is rewritten to fit the enum.
#
# Precedence is load-bearing: "已采纳 + AMENDED" is both, and "已采纳。Superseded
# by ADR-0063" is superseded. The widest-scope verdict wins.
_STATUS_CLASS_RULES: list[tuple[str, re.Pattern]] = [
    ("superseded", re.compile(r"已替代|已被取代|supersede", re.IGNORECASE)),
    ("rejected", re.compile(r"已拒绝|拒绝采纳|rejected", re.IGNORECASE)),
    ("amended", re.compile(r"amend", re.IGNORECASE)),
    ("accepted", re.compile(r"已采纳|已接受|accepted|adopted|已实施", re.IGNORECASE)),
    ("proposed", re.compile(r"待采纳|提议|proposed|待批准", re.IGNORECASE)),
    # "draft" is the fallback: 待定 / 草案 / 模板 / unknown all mean "not decided yet"
]


def classify_status(raw: str) -> str:
    """Map a free-text Status value onto one of six classes.

    Classes: draft | proposed | accepted | amended | superseded | rejected.
    Unrecognised text falls back to "draft" - never to a decided state, because
    claiming a decision that the document does not state is the worse error.
    """
    for name, pattern in _STATUS_CLASS_RULES:
        if pattern.search(raw or ""):
            return name
    return "draft"

def extract_metadata(adr_path: Path) -> dict | None:
    """Extract status / date / decider from > 引用块 in ADR file.

    Returns:
        dict with keys: status, status_raw, status_class, date, decider,
        is_template (bool). `status` and `status_raw` are the same verbatim
        text (kept for compatibility); `status_class` is one of the six
        shapes-dashboard classes. None if the file has no metadata block.
    """
    text = adr_path.read_text(encoding="utf-8")
    matches = _META_PATTERN.findall(text)
    if not matches:
        return None
    metadata = {"is_template": "template" in adr_path.name}
    for key, value in matches:
        if key in ("状态", "Status"):
            metadata["status"] = value.strip()
            metadata["status_raw"] = value.strip()
            metadata["status_class"] = classify_status(value)
        elif key in ("日期", "Date"):
            metadata["date"] = value.strip()
        elif key in ("决策者", "Decider", "Decided by"):
            metadata["decider"] = value.strip()
    return metadata


def render_table(adrs: list[dict], include_metadata: bool = True) -> str:
    """Render markdown table from scanned ADRs.

    Skips templates (ADR-0000). Includes metadata columns when available.

    Args:
        adrs: list from scan_adrs()
        include_metadata: whether to join metadata (status/date/decider)

    Returns:
        Markdown table string (header + separator + rows).
    """
    lines = [
        "| ADR | 标题 | 状态 | 日期 |",
        "|-----|------|------|------|",
    ]
    for adr in adrs:
        if "template" in adr["filename"].lower():
            continue
        meta = extract_metadata(adr["path"]) if include_metadata else None
        status = meta.get("status", "—") if meta else "—"
        date = meta.get("date", "—") if meta else "—"
        link = f"[ADR-{adr['number']}]({adr['filename']})"
        lines.append(
            f"| {link} | {adr['title']} | {status} | {date} |"
        )
    return "\n".join(lines) + "\n"


_INDEX_BLOCK = re.compile(
    r"(<!-- ADR_INDEX_START -->\n)(.*?)(\n<!-- ADR_INDEX_END -->)", re.DOTALL
)


def check_readme(readme: Path) -> list[str]:
    """Read-only drift check for the ADR index README.

    Asserts what is **derivable**, and refuses to assert what is not:

    - the generated index block matches the generator output (the block is
      rewritten by this module; a hand-edit inside it is drift)
    - every ADR-NNNN the README mentions exists
    - prose count claims ("N ADRs", "N skills") equal the measured counts

    Deliberately NOT asserted: which ADRs the prose status table covers, and
    the "last synced" date. The coverage of that table is a judgement about
    implementation status, not a derivation — asserting it would force a false
    claim (a newer date would say "synced" about ADRs the table does not list).
    """
    from _lib.adr_namespace import (
        DEFAULT_NAMESPACE,
        extract_reference_ids,
        load_namespaces,
        resolve_existing_ids,
    )

    text = readme.read_text(encoding="utf-8")
    findings: list[str] = []
    root = _find_project_root(readme.parent)
    namespaces = load_namespaces(root)[0] if root is not None else [DEFAULT_NAMESPACE]

    table = render_table(
        scan_adrs(readme.parent, project_root=root, namespaces=namespaces)
    )
    m = _INDEX_BLOCK.search(text)
    if not m:
        findings.append("ADR_INDEX_START / ADR_INDEX_END markers not found")
    elif m.group(2).strip() != table.strip():
        findings.append(
            "index block differs from the generator output — run "
            "`python3 _lib/adr_index_generator.py --write docs/adr/README.md`"
        )

    from _lib.adr_namespace import extract_id_from_filename

    # 注意：与改动前一致，README 允许引用模板 id（ADR-0000）⇒ known 含模板文件。
    known = {
        cid
        for path in (readme.parent).glob(_glob_scope(namespaces))
        if (cid := extract_id_from_filename(path.name, namespaces)) is not None
    }
    for lineno, line in enumerate(text.splitlines(), 1):
        for ref in sorted(extract_reference_ids(line, namespaces)):
            if ref not in known:
                findings.append(f"line {lineno}: unknown ADR reference {ref}")

    if _is_default_namespaces(namespaces):
        adr_count = len([
            p for p in (readme.parent).glob("ADR-*.md")
            if not p.name.endswith("-0000-template.md")
        ])
    else:
        adr_count = len([
            p for p in (readme.parent).glob(_glob_scope(namespaces))
            if "0000-template" not in p.name
            and resolve_existing_ids(root or readme.parent, readme.parent, [p], namespaces=namespaces)
        ])
    for lineno, line in enumerate(text.splitlines(), 1):
        for m2 in re.finditer(r"(?<![\w-])(\d+)\s+(ADRs?|skills)(?![\w-])", line):
            n = int(m2.group(1))
            if m2.group(2).lower().startswith("adr") and n != adr_count:
                findings.append(f"line {lineno}: stale count {m2.group(0)} (actual {adr_count})")
    return findings

def main(argv: list[str] | None = None) -> int:
    """CLI entry. Without --write, the table goes to stdout.

    Exit codes: 0 = ok, 2 = --write target has no ADR_INDEX_START/END markers.
    """
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Generate the docs/adr index table.")
    parser.add_argument(
        "--write",
        metavar="README",
        help="rewrite the <!-- ADR_INDEX_START -->...<!-- ADR_INDEX_END --> block in this file",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="read-only drift check of the README (index block / ADR refs / counts)",
    )
    args = parser.parse_args(argv)

    adr_dir = Path(__file__).resolve().parents[1] / "docs" / "adr"
    table = render_table(scan_adrs(adr_dir))

    if args.check:
        readme = Path(args.write) if args.write else adr_dir / "README.md"
        findings = check_readme(readme)
        for f in findings:
            print(f"ERR {readme}: {f}")
        if findings:
            return 1
        print(f"OK {readme}: index block, ADR refs and counts are consistent")
        return 0

    if not args.write:
        sys.stdout.write(table)
        return 0

    readme = Path(args.write)
    text = readme.read_text(encoding="utf-8")
    if not _INDEX_BLOCK.search(text):
        sys.stderr.write(
            f"ERR {readme}: ADR_INDEX_START / ADR_INDEX_END markers not found\n"
        )
        return 2
    readme.write_text(
        _INDEX_BLOCK.sub(lambda m: m.group(1) + table.rstrip("\n") + m.group(3), text),
        encoding="utf-8",
    )
    sys.stderr.write(f"rewrote index block in {readme}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())