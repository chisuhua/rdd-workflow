"""``rddf roadmap`` subcommand handler.

Thin subprocess wrapper that dispatches to the ``roadmap`` skill's
scripts based on the first positional argument (subcommand):

- ``migrate`` → ``skills/roadmap/scripts/roadmap_migrate.sh``
- ``validate-fragments`` → ``skills/roadmap/scripts/roadmap_validate_fragments.sh``
- ``list-features`` → ``skills/roadmap/scripts/roadmap_list_features.sh``
- ``update-agent-md`` → ``skills/roadmap/scripts/roadmap_update_agent_md.sh``
- ``--update-agent-md`` (top-level flag) → ``skills/roadmap/scripts/roadmap_update_agent_md.sh``
- ``--help`` (or no subcommand) → print help text

Args after the subcommand are forwarded verbatim; exit codes propagate
transparently.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from skills._lib.cli import resolve_project_root  # noqa: E402  (per fix-33-handlers)
from _lib.skill_root import missing_script_error, resolve_skill_script  # noqa: E402


def _help_text() -> str:
    return """rddf roadmap — 路线图管理子命令

用法:
  rddf roadmap <subcommand> [args...]
  rddf roadmap --update-agent-md  (顶层 flag, 等价于 update-agent-md 子命令)

子命令:
  migrate             迁移扁平 roadmap 到 hierarchical 结构
    --dry-run            演练模式
    --execute --yes      真实迁移
    --rollback <dir>     回滚到备份

  validate-fragments    校验 fragment 引用 (8 规则 R1-R8)
    STRICT_ROADMAP_REFS_GATE=yes  升级 WARNING→CRITICAL
    SKIP_ROADMAP_REFS_GATE=yes    跳过校验

  add-feature           创建 feature fragment (rddf roadmap add-feature <name> ...)
    --phase-refs p1,p2,...   Required. Comma-separated phase IDs
    --theme "<text>"         Required. Single-line 主题
    --status a|d|x           Optional. Default: active
    --force                  Optional. Overwrite existing feat-<name>.md

  list-features         列出所有 feature fragments (rddf roadmap list-features)
    --format table|json|yaml  Optional. Default: table
    --no-archived             Optional. Exclude archived features
    --fragments-dir <path>    Optional. Override default .rddf/roadmap

  update-agent-md       重写 AGENTS.md AUTO 哨兵段 (rddf roadmap update-agent-md)
    --agents-md <path>        Optional. Override default AGENTS.md
    --fragments-dir <path>    Optional. Override default .rddf/roadmap

  refresh-fragments     刷新 .rddf/roadmap.md AUTO-INDEX + AGENTS.md AUTO block (rddf roadmap refresh-fragments)
    --main-doc <path>         Optional. Override default .rddf/roadmap.md
    --agents-md <path>        Optional. Override default AGENTS.md
    --fragments-dir <path>    Optional. Override default .rddf/roadmap

  list-objectives       列出所有 objective (rddf roadmap list-objectives)
    --status active|deferred|completed|archived   Optional. Filter by status
    --format table|json                            Optional. Default: table

  show-objective        渲染单个 objective (rddf roadmap show-objective <id>)
    <id>                  Required. Objective ID (without 'objective-' prefix or with)

  add-objective         创建新 objective 骨架 (rddf roadmap add-objective <id> ...)
    <id>                  Required. Objective ID
    --theme "<text>"      Required. One-sentence objective
    --priority P0|P1|P2   Optional. Default: P1
    --status active|deferred  Optional. Default: active
    --force               Optional. Overwrite existing objective

  revise-objective      交互式修订 objective (rddf roadmap revise-objective <id>)
    <id>                  Required. Objective ID

  archive-objective     归档 objective (rddf roadmap archive-objective <id>)
    <id>                  Required. Objective ID

  deps-objective        派生 §7/§8/§9.5 DAG (rddf roadmap deps-objective <id>)
    <id>                  Required. Objective ID

  snapshot-objective    写入 §9.5 日期戳 DAG 快照 (rddf roadmap snapshot-objective <id>)
    <id>                  Required. Objective ID

  --update-agent-md    顶层 flag, 等价于 update-agent-md 子命令
  --refresh-fragments  顶层 flag, 等价于 refresh-fragments 子命令

使用 env var:
  SPEC_WORKFLOW_ROADMAP_FRAGMENTS_DIR 覆盖默认 .rddf/roadmap
"""


def cmd_roadmap(args: list[str]) -> int:
    """Handle ``rddf roadmap``.

    Args:
        args: CLI args. First positional arg is the subcommand,
            remaining args are forwarded to the subcommand script.
            Special case: ``--update-agent-md`` as first arg maps to
            ``update-agent-md`` subcommand (per proposal AC top-level flag).

    Returns:
        Exit code from the subcommand script, or 0 for ``--help``.
    """
    project_root = Path(
        os.environ.get("RDDF_PROJECT_ROOT") or resolve_project_root()
    )

    if not args or args[0] in ("--help", "-h"):
        print(_help_text())
        return 0

    # Top-level flag form: `rddf roadmap --update-agent-md ...`
    # Maps to update-agent-md subcommand (per proposal AC).
    if args[0] == "--update-agent-md":
        subcommand = "update-agent-md"
        sub_args = args[1:]
    elif args[0] == "--refresh-fragments":
        subcommand = "refresh-fragments"
        sub_args = args[1:]
    else:
        subcommand = args[0]
        sub_args = args[1:]

    _SUBCOMMAND_MAP = {
        "migrate": "scripts/roadmap_migrate.sh",
        "validate-fragments": "scripts/roadmap_validate_fragments.sh",
        "add-feature": "scripts/roadmap_add_feature.sh",
        "list-features": "scripts/roadmap_list_features.sh",
        "update-agent-md": "scripts/roadmap_update_agent_md.sh",
        "refresh-fragments": "scripts/roadmap_refresh_fragments.sh",
        # objective subcommands (per add-objective-tracking, ADR-NNNN)
        "list-objectives": "scripts/objective_list.sh",
        "show-objective": "scripts/objective_show.sh",
        "add-objective": "scripts/objective_add.sh",
        "revise-objective": "scripts/objective_revise.sh",
        "archive-objective": "scripts/objective_archive.sh",
        "deps-objective": "scripts/objective_deps.sh",
        "snapshot-objective": "scripts/objective_snapshot.sh",
    }

    if subcommand not in _SUBCOMMAND_MAP:
        print(
            f"❌ 未知子命令: {subcommand}",
            file=sys.stderr,
        )
        print(_help_text())
        return 2

    rel = _SUBCOMMAND_MAP[subcommand]
    script = resolve_skill_script("roadmap", rel, project_root)

    if script is None:
        print(
            missing_script_error("roadmap", f"skills/roadmap/{rel}"),
            file=sys.stderr,
        )
        return 3

    result = subprocess.run(
        ["bash", str(script), *sub_args],
        cwd=str(project_root),
    )
    return result.returncode


if __name__ == "__main__":
    sys.exit(cmd_roadmap(sys.argv[1:]))