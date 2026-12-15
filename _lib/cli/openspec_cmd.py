"""``rddf openspec`` — OpenSpec-side policies.

Sub-actions:

- ``quota`` — open-change count against `.rddf/project.yaml`
  (`openspec.proposed_limit`; absent or `0` means unlimited).
- ``baseline`` — archived spec deltas must be promoted to effective specs
  (`openspec/specs/<capability>/spec.md`), with an explicit shrink-only
  allowlist configurable via `.rddf/project.yaml`
  (`openspec.spec_baseline.allowlist`).

The verdict itself lives in :mod:`_lib.openspec_quota` /
:mod:`_lib.spec_baseline` — this module is only argument parsing + rendering,
so the CLI and doctor categories can never disagree.

Exit codes: ``0`` pass · ``1`` violation · ``2`` usage/configuration/structure
error.
"""
from __future__ import annotations

import json
import os
import sys

import _lib.openspec_quota as openspec_quota
import _lib.spec_baseline as spec_baseline

_USAGE = """usage: rddf openspec <sub-action> [options]

Sub-actions:
  quota      Report/gate the number of open change directories
             (openspec/changes/ minus archive/) against the project's cap.

  baseline   Verify archived spec deltas were promoted to effective specs
             (openspec/specs/<capability>/spec.md).

usage: rddf openspec quota [--json] [--limit N]

Report the number of open change directories (openspec/changes/ minus
archive/) against the project's cap.

The cap comes from .rddf/project.yaml:

    openspec:
      proposed_limit: 3      # 0 or absent = unlimited

Options:
  --json        machine-readable output: {"active", "limit", "ok"}
                (limit is null when unlimited; on a config error the object
                is {"error", "active": null, "limit": null, "ok": false})
  --limit N     override the configured cap for this run
                (0 = unlimited; negative / non-integer ⇒ exit 2)
  -h, --help    this message

usage: rddf openspec baseline [--quiet] [--project-root PATH]

Every capability that appeared under openspec/changes/archive/*/specs/*/spec.md
must have an effective spec at openspec/specs/<capability>/spec.md containing
## Purpose + ## Requirements (and no delta-only sections).

Historical gaps are exempted by an allowlist (tab-separated
<capability>\\t<archive change>\\t<reason>). Its path comes from
.rddf/project.yaml (default: .rddf/spec-baseline-allowlist.txt):

    openspec:
      spec_baseline:
        allowlist: tools/spec_baseline_allowlist.txt

Options:
  --quiet             only print details on failure (the scale line is always printed)
  --project-root P    evaluate the tree at P (default: $RDDF_PROJECT_ROOT or cwd)
  -h, --help          this message

Exit codes: 0 = pass · 1 = unexempted gap / structural problem ·
            2 = usage, configuration, or project structure error
"""


def _project_root() -> str:
    """Env override → canonical resolver (never the raw cwd anti-pattern).

    Imported lazily from `__main__` (where it is defined): the
    `skills._lib.cli` re-export is a PEP 562 `__getattr__` and therefore
    invisible to mypy.
    """
    from _lib.cli.__main__ import resolve_project_root

    return os.environ.get("RDDF_PROJECT_ROOT") or resolve_project_root()


def _emit_error(message: str, *, as_json: bool) -> None:
    if as_json:
        print(json.dumps(
            {"error": message, "active": None, "limit": None, "ok": False},
            ensure_ascii=False,
        ))
    else:
        print(f"❌ openspec quota: {message}", file=sys.stderr)


def _parse_quota_args(args: list[str]) -> tuple[bool, int | None, int | None]:
    """Return (as_json, limit_override, exit_code).

    `exit_code` is None unless the arguments themselves are unusable.
    """
    as_json = False
    limit: int | None = None
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--json":
            as_json = True
            index += 1
        elif arg == "--limit":
            if index + 1 >= len(args):
                _emit_error("--limit 需要一个值（0 表示不限）", as_json=as_json)
                return as_json, None, 2
            raw = args[index + 1]
            try:
                limit = int(raw)
            except ValueError:
                _emit_error(f"--limit 需要整数，得到 {raw!r}", as_json=as_json)
                return as_json, None, 2
            index += 2
        else:
            _emit_error(f"未知参数 {arg!r}（可用: --json, --limit N, --help）", as_json=as_json)
            return as_json, None, 2
    return as_json, limit, None


def _cmd_quota(args: list[str]) -> int:
    if args and args[0] in ("-h", "--help"):
        print(_USAGE, end="")
        return 0

    as_json, limit, early_exit = _parse_quota_args(args)
    if early_exit is not None:
        return early_exit

    try:
        result = openspec_quota.evaluate(_project_root(), override=limit)
    except openspec_quota.QuotaConfigError as exc:
        _emit_error(str(exc), as_json=as_json)
        return 2

    if as_json:
        print(json.dumps(
            {"active": result.active, "limit": result.limit, "ok": result.ok},
            ensure_ascii=False,
        ))
    else:
        limit_text = "unlimited" if result.limit is None else f"limit {result.limit}"
        verdict = "✅ OK" if result.ok else "❌ EXCEEDED"
        print(f"OpenSpec change quota: {result.active} active / {limit_text} → {verdict}")
        if not result.ok and result.limit is not None:
            print(f"   archive {result.active - result.limit} change(s), "
                  "or raise openspec.proposed_limit")
    return 0 if result.ok else 1


def _cmd_baseline(args: list[str]) -> int:
    quiet = False
    project_root: str | None = None
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in ("-h", "--help"):
            print(_USAGE, end="")
            return 0
        if arg == "--quiet":
            quiet = True
            index += 1
        elif arg == "--project-root":
            if index + 1 >= len(args):
                print("❌ openspec baseline: --project-root 需要一个值", file=sys.stderr)
                return 2
            project_root = args[index + 1]
            index += 2
        else:
            print(
                f"❌ openspec baseline: 未知参数 {arg!r}（可用: --quiet, --project-root P, --help）",
                file=sys.stderr,
            )
            return 2

    root = project_root or _project_root()
    try:
        result = spec_baseline.evaluate(root)
    except (
        spec_baseline.SpecBaselineConfigError,
        spec_baseline.SpecBaselineStructureError,
    ) as exc:
        print(f"❌ openspec baseline: {exc}", file=sys.stderr)
        return 2

    if not result.ok or not quiet:
        print("=" * 68)
        print("spec baseline guard")
        print("=" * 68)
        print(f"archive 里的 capability : {len(result.caps)}")
        print(f"openspec/specs/ 已有目录 : {len(result.existing)}")
        print(f"缺口（无生效 spec）      : {len(result.missing)}")
        print()

    if result.unexempted:
        print(
            f"❌ 未豁免缺口 {len(result.unexempted)} 项 —— 新增能力 MUST 走 `openspec archive`"
            f"（它会自动提升 spec）；确属历史遗留请登记进 {result.allowlist_path}："
        )
        for cap in result.unexempted:
            print(f"   - {cap}   ← 来自 {result.caps[cap][0]}")
        print()

    if result.structural:
        print(f"❌ 生效 spec 结构问题 {len(result.structural)} 项：")
        for problem in result.structural:
            print(f"   - {problem}")
        print()

    if not quiet and result.stale:
        print(f"ℹ️ 陈旧豁免 {len(result.stale)} 项（已不是缺口，建议从豁免清单删除）：")
        for cap in result.stale[:10]:
            print(f"   - {cap}")
        if len(result.stale) > 10:
            print(f"   … 另有 {len(result.stale) - 10} 项")
        print()

    if not quiet and result.multi:
        print(
            f"ℹ️ 提示 {len(result.multi)} 项 capability 被多个 change 改过"
            f" ⇒ 生效 spec 可能只反映首次提升（内容新鲜度需人工裁决，本守卫不判）："
        )
        for cap, count in sorted(result.multi.items(), key=lambda x: -x[1])[:8]:
            print(f"   - {cap}: {count} 个 delta")
        if len(result.multi) > 8:
            print(f"   … 另有 {len(result.multi) - 8} 项")
        print()

    # Output contract: exemption scale must be visible even when green.
    print(
        f"豁免 {len(result.allow)} 项 / 未豁免缺口 {len(result.unexempted)} 项 / "
        f"结构问题 {len(result.structural)} 项"
    )
    if result.ok:
        print("✓ spec baseline OK")
        return 0
    print("✗ spec baseline FAILED")
    return 1


def cmd_openspec(args: list[str]) -> int:
    """Handle ``rddf openspec <sub-action>``. Returns a process exit code."""
    if not args or args[0] in ("-h", "--help"):
        print(_USAGE, end="")
        return 0

    action = args[0]
    if action == "quota":
        return _cmd_quota(args[1:])
    if action == "baseline":
        return _cmd_baseline(args[1:])
    print(f"❌ openspec: 未知子动作 {action!r}（可用: quota, baseline）", file=sys.stderr)
    return 2
