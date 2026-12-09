"""``rddf migrate-improvement-status`` — write the terminal ``状态`` of delivered improvements.

Usage::

    python3 -m skills._lib.cli migrate-improvement-status [--apply] [--json] [--help]

What it does
------------
An improvement whose work is **delivered** (its change is archived under
``openspec/changes/archive/<date>-<name>/``, or the approval ledger lists it
in its ``## 已实施`` section) must record a terminal marker in its
front-matter ``状态`` field. Improvements that do not are reported by
``rddf status`` as ``missing status`` / ``stale status``.

This command is the **write side** of that diagnostic. It reuses the very
same verdict (``collect_pending().status_diagnostics``) — the doctor
category ``improvement-status`` reports the same set read-only — so the two
can never drift apart.

Safety contract
---------------
* **Read-only by default**: without ``--apply`` the command only prints the
  plan. (Unlike ``migrate-improvements`` — which MOVES a directory and is
  trivially reversible by re-running — this command REWRITES project data,
  hence the opt-in.)
* **The marker is derived, never invented**: the date comes from the
  archive directory name or from the ledger's completion time; the wording
  comes from the delivery source (archived ⇒ 已完成并归档, ledger-已实施 ⇒ 已实施).
* **An existing status line is never destroyed**: the terminal marker is
  prefixed and the old text is kept (``· 原记录：…``) — the classifier only
  reads the LEADING marker, so both survive.
* **Approved-but-not-implemented proposals are skipped**: they are not
  delivered, so writing a terminal marker would state a falsehood.
* **Every rewritten file is re-parsed** (``yaml.safe_load``) and its status
  re-checked (must read back as terminal). A file that fails is reported
  and left untouched.

Exit codes: 0 = success (nothing to do, or all planned writes applied),
1 = at least one file failed to write / failed verification.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from skills._lib.cli import resolve_project_root  # noqa: E402


#: Front-matter key that carries the lifecycle marker.
_STATUS_KEY_RE = re.compile(r"^\s*状态\s*[:：]")

#: Front-matter keys that precede ``状态`` in the canonical order (see
#: ``_lib/cli/migrate_improvement_frontmatter.py``).  The insertion point is
#: "after the last TOP-LEVEL one of these" — a front matter may carry a
#: nested mapping (e.g. ``roadmap_ref:`` with indented children), and
#: inserting after an indented key would split that mapping.
_PREFIX_KEYS = (
    "优先级", "来源", "阶段", "分类", "类型", "主题", "依赖 ADR",
    "priority", "source", "phase", "category", "type", "topic",
)


def _yaml_quote(value: str) -> str:
    """Quote a YAML scalar (double quotes; escape ``\\`` and ``"``)."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _terminal_marker(source: str, date: str) -> str:
    """The terminal ``状态`` text for a delivered improvement."""
    if source == "archived":
        return f"✅ **已完成并归档**（{date} 归档）"
    return f"✅ **已实施**（{date} 完成）"


def _rewrite_front_matter(path: Path, marker: str, old_status: str) -> str:
    """Insert or replace the ``状态:`` line of an improvement's front matter.

    Returns a short note ("inserted" / "replaced") describing what happened.

    Raises:
        ValueError: the file has no YAML front matter, or its front matter
            block is not closed.
    """
    content = path.read_text(encoding="utf-8")
    if not content.startswith("---\n"):
        raise ValueError("no YAML front matter")
    end = content.find("\n---", 4)
    if end == -1:
        raise ValueError("front matter block is not closed")

    lines = content[4:end].split("\n")
    value = marker if not old_status else f"{marker} · 原记录：{old_status}"

    note = "inserted"
    for i, line in enumerate(lines):
        if _STATUS_KEY_RE.match(line):
            # A plain YAML scalar may continue on more-indented lines
            # (`状态: 待审查（…` + `  阻塞已解）`). Replacing only the first
            # physical line leaves the continuation dangling and corrupts the
            # front matter; the rewritten value is a single line, so its
            # continuation lines must go with it.
            drop = []
            for j in range(i + 1, len(lines)):
                if lines[j].strip() and lines[j][:1] in (" ", "\t"):
                    drop.append(j)
                    continue
                break
            for j in reversed(drop):
                del lines[j]
            lines[i] = f"状态: {_yaml_quote(value)}"
            note = "replaced"
            break
    else:
        insert_at = None
        for i, line in enumerate(lines):
            m = re.match(r"^([^\s:：#][^:：]*?)\s*[:：]", line)
            if m and m.group(1).strip() in _PREFIX_KEYS:
                insert_at = i + 1
        if insert_at is None:
            insert_at = len(lines)
        lines.insert(insert_at, f"状态: {_yaml_quote(value)}")

    path.write_text(content[:4] + "\n".join(lines) + content[end:], encoding="utf-8")
    return note


def _verify(path: Path) -> tuple[bool, str]:
    """Re-read the written file: front matter must parse and the status must
    read back as a terminal marker."""
    import yaml

    # ⚠ Import through ``_lib.dashboard`` (the same module object
    # ``collect_pending`` comes from) — importing the ``skills._lib.dashboard.*``
    # path would register a SECOND module object for ``improvement_status`` and
    # break the "one cleaner implementation" identity assertion.
    from _lib.dashboard.improvement_status import classify_improvement_status

    content = path.read_text(encoding="utf-8")
    if not content.startswith("---\n"):
        return False, "front matter lost"
    end = content.find("\n---", 4)
    if end == -1:
        return False, "front matter block is not closed"
    try:
        meta = yaml.safe_load(content[4:end])
    except Exception as exc:  # noqa: BLE001 - report, do not raise
        return False, f"yaml parse error: {exc}"
    if not isinstance(meta, dict):
        return False, f"front matter is not a mapping ({type(meta).__name__})"
    status = meta.get("状态") or meta.get("status")
    if not isinstance(status, str) or not status.strip():
        return False, "status did not round-trip"
    terminal, _label = classify_improvement_status(status)
    if not terminal:
        return False, f"status is not terminal after rewrite: {status[:40]}"
    return True, "ok"


def apply_terminal_status(project_root: str, name: str, *, source: str, date: str) -> str:
    """Write the terminal 「状态」 marker of ONE delivered improvement.

    The per-name entry point for callers that deliver a single change and must
    not sweep every other improvement (``rddf-quick`` mode (a)'s archive-side
    closeout). The write path is the same one the batch command uses —
    ``_terminal_marker`` + ``_rewrite_front_matter`` + ``_verify`` — so the two
    callers can never drift apart.

    Args:
        project_root: project root holding ``.rddf/improvements/``.
        name: improvement basename (without ``.md``).
        source: ``"archived"`` or ledger-已实施 (see ``_terminal_marker``).
        date: delivery date (from the archive dir name / ledger row).

    Returns:
        ``"absent"`` (no such improvement file — nothing to do),
        ``"already"`` (already terminal), ``"written"`` (rewritten), or
        ``"failed"`` (unusable file / failed verification).
    """
    import yaml

    from _lib.dashboard.improvement_status import classify_improvement_status

    path = Path(project_root) / ".rddf" / "improvements" / f"{name}.md"
    if not path.is_file():
        return "absent"

    content = path.read_text(encoding="utf-8")
    if not content.startswith("---\n"):
        return "failed"
    end = content.find("\n---", 4)
    if end == -1:
        return "failed"
    try:
        meta = yaml.safe_load(content[4:end])
    except Exception:  # noqa: BLE001 - unusable front matter, report below
        return "failed"
    if not isinstance(meta, dict):
        return "failed"

    raw_status = meta.get("状态") or meta.get("status") or ""
    if not isinstance(raw_status, str):
        raw_status = ""
    if raw_status:
        terminal, _label = classify_improvement_status(raw_status)
        if terminal:
            return "already"

    try:
        _rewrite_front_matter(path, _terminal_marker(source, date), raw_status)
    except (OSError, ValueError):
        return "failed"
    ok, _why = _verify(path)
    return "written" if ok else "failed"


def _print_help() -> None:
    print("usage: rddf migrate-improvement-status [--apply] [--json] [--help]")
    print()
    print("Write the terminal 「状态」 marker of DELIVERED improvements.")
    print()
    print("An improvement is delivered when its change is archived")
    print("(openspec/changes/archive/<date>-<name>/) or the approval ledger")
    print("lists it in its 「## 已实施」 section.  Its front-matter 「状态」")
    print("field must then carry a terminal marker — otherwise `rddf status`")
    print("reports it as `missing status` / `stale status`.")
    print()
    print("Behavior:")
    print("  - READ-ONLY by default: prints the plan and changes nothing.")
    print("  - --apply         rewrite the front matter of every planned file")
    print("  - the date comes from the archive dir name / the ledger's")
    print("    completion time — never invented")
    print("  - an existing status line is PRESERVED (terminal marker first,")
    print("    old text kept as 「· 原记录：…」)")
    print("  - approved-but-not-implemented proposals are SKIPPED (not")
    print("    delivered ⇒ no terminal marker may be written)")
    print("  - every rewritten file is re-parsed and re-checked; a file that")
    print("    fails is reported and left untouched")
    print()
    print("Flags:")
    print("  --apply           Perform the writes (without it: report only)")
    print("  --json            Machine-readable output")
    print("  --help, -h        Show this help")


def cmd_migrate_improvement_status(args: list[str]) -> int:
    """Handle ``rddf migrate-improvement-status``.

    Args:
        args: CLI args (``["--apply"]`` / ``["--json"]`` / ``["--help"]``).

    Returns:
        0 on success (nothing to do, or every planned write applied and
        verified), 1 when at least one file failed.
    """
    apply = False
    as_json = False
    for arg in args:
        if arg in ("--help", "-h"):
            _print_help()
            return 0
        if arg == "--apply":
            apply = True
        elif arg == "--json":
            as_json = True
        else:
            print(f"❌ migrate-improvement-status: unknown argument: {arg}", file=sys.stderr)
            print("   Hint: rddf migrate-improvement-status --help", file=sys.stderr)
            return 2

    project_root = os.environ.get("RDDF_PROJECT_ROOT") or resolve_project_root()
    try:
        from _lib.dashboard import collect_pending
    except Exception as exc:  # noqa: BLE001 - degrade with a clear message
        print(f"❌ migrate-improvement-status: cannot load the dashboard reader: {exc}",
              file=sys.stderr)
        return 1

    try:
        snapshot = collect_pending(project_root)
    except Exception as exc:  # noqa: BLE001 - degrade with a clear message
        print(f"❌ migrate-improvement-status: failed to scan improvements: {exc}",
              file=sys.stderr)
        return 1

    planned: list[dict] = []
    skipped: list[dict] = []
    for diag in snapshot.status_diagnostics:
        if not diag.delivered:
            skipped.append({"name": diag.name, "kind": diag.kind,
                            "reason": "approved but not implemented (not delivered)"})
            continue
        if not diag.date:
            skipped.append({"name": diag.name, "kind": diag.kind,
                            "reason": "no delivery date available"})
            continue
        marker = _terminal_marker(diag.source, diag.date)
        planned.append({
            "name": diag.name,
            "kind": diag.kind,
            "source": diag.source,
            "date": diag.date,
            "old_status": diag.raw_status,
            "marker": marker,
        })

    applied: list[dict] = []
    failed: list[dict] = []
    if apply:
        improvements_dir = Path(project_root) / ".rddf" / "improvements"
        for item in planned:
            path = improvements_dir / f"{item['name']}.md"
            try:
                note = _rewrite_front_matter(
                    path, item["marker"], item["old_status"])
            except (OSError, ValueError) as exc:
                failed.append({"name": item["name"], "error": str(exc)})
                continue
            ok, why = _verify(path)
            if not ok:
                failed.append({"name": item["name"], "error": why})
                continue
            applied.append({**item, "action": note})

    if as_json:
        print(json.dumps({
            "project_root": str(project_root),
            "apply": apply,
            "planned": planned,
            "applied": applied,
            "skipped": skipped,
            "failed": failed,
        }, ensure_ascii=False, indent=2))
        return 1 if failed else 0

    print(f"📋 improvement status migration — {project_root}")
    print(f"   mode: {'APPLY' if apply else 'report only (use --apply to write)'}")
    print()
    if not planned and not skipped:
        print("✅ nothing to do — every delivered improvement records a terminal 状态")
        return 0

    if planned:
        print(f"   {len(planned)} delivered improvement(s) would get a terminal 状态:")
        for item in planned:
            verb = "✅" if apply else "·"
            print(f"   {verb} {item['name']} [{item['kind']}] "
                  f"← 「{item['marker']}」")
    if apply and applied:
        print(f"   applied: {len(applied)}")
    if skipped:
        print(f"   skipped: {len(skipped)}")
        for item in skipped:
            print(f"   · {item['name']} [{item['kind']}] — {item['reason']}")
    if failed:
        print(f"   ❌ failed: {len(failed)}")
        for item in failed:
            print(f"   · {item['name']}: {item['error']}", file=sys.stderr)
        return 1
    if not apply and planned:
        print()
        print("   (dry run — re-run with --apply to write)")
    return 0


if __name__ == "__main__":
    sys.exit(cmd_migrate_improvement_status(sys.argv[1:]))
