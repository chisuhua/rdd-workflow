#!/usr/bin/env python3
"""sync_skill_manifest.py — 新增 skill 的注册清单同步器。

写集（唯一，用户 2026-12-07 B2 裁决）：``package.json::skills[]`` +
``skills/INSTALL.md``（子技能表行 + 4 处计数锚点）。``USAGE.md`` / ``README.md`` /
``AGENTS.md`` / ``overview.md`` / ``skills-and-handoff.md`` 的散文计数由
``verify_onboarding.sh`` 输出动作清单，本脚本不改。

模式：
  默认       按白名单原子写 + 写后回读校验；陈旧项只报不删
  --check    只比对；有差异 exit 1（不写盘）
  --dry-run  打印 unified diff；不写盘；恒 exit 0
  --count    打印 canonical skill 数（供 verify_onboarding.sh 复用，避免逻辑第二份）
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from functools import partial
from pathlib import Path
from typing import Callable, Union

EXCLUDE_DIRS = {"_lib", "__pycache__", "cli"}
DEPRECATED_RE = re.compile(r"metadata:.*deprecated:", re.DOTALL)

# INSTALL.md 计数锚点白名单：2 条正则覆盖 4 个锚点（:4/:22/:72 的「N 个子技能」
# 共 3 处 + :18 的「当前 N 个」1 处）。命中数与预期不符 ⇒ 拒绝静默跳过。
# 元组 = (pattern, 数字所在 group 序号, 期望命中数, 说明) —— 按 group span 精确替换；
# 不能用 `pattern.sub("N")`（那会替换整个 match，把「当前」这类前缀一起吃掉）。
INSTALL_COUNT_ANCHORS = (
    (re.compile(r"(\d+)(?=\s*个\s*子技能)"), 1, 3, "N 个子技能（:4 / :22 / :72）"),
    (re.compile(r"(当前\s*)(\d+)(?=\s*个)"), 2, 1, "当前 N 个（:18）"),
)

TABLE_ROW_RE = re.compile(r"^\|\s*`([A-Za-z0-9._-]+)`\s*\|")
SKILLS_BLOCK_RE = re.compile(r'"skills"\s*:\s*\[[^\[\]]*\]', re.DOTALL)


class SyncError(RuntimeError):
    """配置/格式异常 —— 一律 fail-loud，不静默降级。"""


def _atomic_write_text() -> Callable[[Union[str, Path], str], None]:
    """取 `_lib/core/atomic_write.py::atomic_write_text`（按脚本位置定位包根）。

    `parents[3]` 在三种布局下都成立：仓内 `skills/<name>/scripts`、
    全局安装 `~/.agents/skills/<name>/scripts`（install.sh 建的是 symlink，resolve 后回到仓根）、
    项目内安装 `.opencode/skills/rdd-workflow/skills/<name>/scripts`。
    找不到 ⇒ fail-loud（**不**退回非原子写；`--project-root` 指向的用户项目本就没有 `_lib/`）。
    """
    root = Path(__file__).resolve().parents[3]
    if (root / "_lib" / "core" / "atomic_write.py").is_file():
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from _lib.core.atomic_write import atomic_write_text

        return atomic_write_text
    raise SyncError(
        f"找不到 {root}/_lib/core/atomic_write.py（需在 rdd-workflow 仓或全局安装下运行）"
    )


def discover_canonical(root: Path) -> list[str]:
    """磁盘上的 canonical skill 名（排除 _lib/__pycache__/cli 与 deprecated shim）。"""
    names: list[str] = []
    for skill_md in sorted((root / "skills").glob("*/SKILL.md")):
        name = skill_md.parent.name
        if name in EXCLUDE_DIRS:
            continue
        if DEPRECATED_RE.search(skill_md.read_text(encoding="utf-8")):
            continue
        names.append(name)
    return names


def read_package_skills(text: str) -> list[str]:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SyncError(f"package.json 解析失败: {exc}") from exc
    skills = payload.get("skills", [])
    if not isinstance(skills, list):
        raise SyncError("package.json 的 skills 不是数组")
    return [str(s) for s in skills]


def read_install_table(text: str) -> list[str]:
    names = []
    for line in text.splitlines():
        match = TABLE_ROW_RE.match(line)
        if match:
            names.append(match.group(1))
    return names


def merged_names(canonical: list[str], existing: list[str]) -> list[str]:
    """canonical ∪ 现有未知条目 —— 陈旧项保留（可能有人正在别处创建），只报不删。"""
    unknown = [n for n in existing if n not in canonical]
    return sorted(set(canonical) | set(unknown))


def render_skills_block(names: list[str]) -> str:
    body = ",\n".join(f'    "{n}"' for n in names)
    return f'"skills": [\n{body}\n  ]'


def assert_only_skills_block_changed(old: str, new: str) -> None:
    """写盘前的格式保真守卫：除 skills 块外必须逐字相同。"""
    placeholder = '"skills": []'
    if SKILLS_BLOCK_RE.sub(placeholder, old) != SKILLS_BLOCK_RE.sub(placeholder, new):
        raise SyncError("package.json 除 skills 块外发生了其它改动（拒绝写盘）")


def write_package_json(text: str, names: list[str]) -> str:
    new_text, hits = SKILLS_BLOCK_RE.subn(lambda _m: render_skills_block(names), text, count=1)
    if hits != 1:
        raise SyncError(f'package.json 的 "skills" 数组块命中 {hits} 次（期望 1）')
    payload = json.loads(new_text)          # 写后回读校验（含 JSON 可解析）
    if payload.get("skills") != names:
        raise SyncError("package.json 写后回读校验失败：skills[] 与期望不一致")
    assert_only_skills_block_changed(text, new_text)
    return new_text


def _replace_group(match: "re.Match[str]", *, group: int, value: str) -> str:
    """只替换 match 中指定 group 的文本，保留其余前缀/后缀。"""
    start, end = match.span(group)
    base = match.group(0)
    offset = match.start()
    return base[: start - offset] + value + base[end - offset :]


def write_install_md(text: str, names: list[str], description: str | None) -> str:
    """INSTALL.md：追加缺失表行（表尾）+ 重写 4 个计数锚点。

    锚点命中数与白名单不符 ⇒ fail-loud（句式变更时拒绝静默跳过）。
    已存在的表行**不改** —— 人工润色的用途描述不得被覆盖。
    """
    table_names = read_install_table(text)
    missing = [n for n in names if n not in table_names]
    if missing and not description:
        raise SyncError(
            "INSTALL.md 需追加表行，但未提供 --description（人工中文一句话用途）: "
            + ", ".join(missing)
        )

    for pattern, group, expected, label in INSTALL_COUNT_ANCHORS:
        found = len(pattern.findall(text))
        if found != expected:
            raise SyncError(
                f"INSTALL.md 计数锚点命中 {found} 次、期望 {expected} 次（{label}）"
                "；句式疑似变更 ⇒ 拒绝静默跳过，请先更新白名单"
            )

    new_text = text
    for pattern, group, _expected, _label in INSTALL_COUNT_ANCHORS:
        new_text = pattern.sub(
            partial(_replace_group, group=group, value=str(len(names))), new_text
        )

    if missing:
        lines = new_text.splitlines()
        rows = [i for i, line in enumerate(lines) if TABLE_ROW_RE.match(line)]
        if not rows:
            raise SyncError("INSTALL.md 未找到子技能表（无 `| \\`name\\` |` 行）")
        insert_at = rows[-1] + 1
        lines[insert_at:insert_at] = [f"| `{n}` | {description} |" for n in missing]
        new_text = "\n".join(lines) + ("\n" if new_text.endswith("\n") else "")
    return new_text


def diff_report(root: Path) -> dict[str, list[str]]:
    """集合比对：missing = 磁盘有清单无；stale = 清单有磁盘无。"""
    canonical = discover_canonical(root)
    existing = read_package_skills((root / "package.json").read_text(encoding="utf-8"))
    table = read_install_table((root / "skills" / "INSTALL.md").read_text(encoding="utf-8"))
    return {
        "missing_package": [n for n in canonical if n not in existing],
        "stale_package": [n for n in existing if n not in canonical],
        "missing_table": [n for n in canonical if n not in table],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="sync skill registration manifests")
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--check", action="store_true", help="只比对，不写盘")
    parser.add_argument("--dry-run", action="store_true", help="打印 diff，不写盘")
    parser.add_argument("--count", action="store_true", help="打印 canonical skill 数")
    parser.add_argument("--description", default=None,
                        help="追加 INSTALL.md 表行时用的人工中文一句话用途")
    args = parser.parse_args(argv)

    root = Path(args.project_root).resolve()
    if args.count:
        print(len(discover_canonical(root)))
        return 0

    pkg_path = root / "package.json"
    inst_path = root / "skills" / "INSTALL.md"
    pkg_text = pkg_path.read_text(encoding="utf-8")
    inst_text = inst_path.read_text(encoding="utf-8")
    canonical = discover_canonical(root)
    names = merged_names(canonical, read_package_skills(pkg_text))

    if args.dry_run:
        planned = (
            (pkg_path, pkg_text, write_package_json(pkg_text, names)),
            (inst_path, inst_text, write_install_md(inst_text, names, args.description)),
        )
        for path, old_text, new_text in planned:
            if old_text == new_text:
                continue
            sys.stdout.writelines(
                difflib.unified_diff(
                    old_text.splitlines(keepends=True),
                    new_text.splitlines(keepends=True),
                    fromfile=f"a/{path.relative_to(root)}",
                    tofile=f"b/{path.relative_to(root)}",
                )
            )
        return 0

    report = diff_report(root)
    if report["stale_package"]:
        print("⚠️  清单中存在磁盘上没有的条目（不删除，需人工确认）: "
              + ", ".join(report["stale_package"]), file=sys.stderr)
    if args.check:
        for key, label in (("missing_package", "package.json::skills[] 缺"),
                           ("missing_table", "skills/INSTALL.md 表缺")):
            if report[key]:
                print(f"❌ {label}: {', '.join(report[key])}")
        if report["stale_package"]:
            print(f"❌ package.json::skills[] 陈旧项: {', '.join(report['stale_package'])}")
        return 1 if report["missing_package"] or report["missing_table"] or report["stale_package"] else 0

    new_pkg = write_package_json(pkg_text, names)
    new_inst = write_install_md(inst_text, names, args.description)

    write = _atomic_write_text()
    if new_pkg != pkg_text:
        write(pkg_path, new_pkg)
        print(f"✅ package.json::skills[] 已同步（{len(names)} 项）")
    else:
        print("✅ package.json::skills[] 已是最新")
    if new_inst != inst_text:
        write(inst_path, new_inst)
        print(f"✅ skills/INSTALL.md 已同步（表行 + 4 处计数 = {len(names)}）")
    else:
        print("✅ skills/INSTALL.md 已是最新")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SyncError as exc:
        print(f"❌ {exc}", file=sys.stderr)
        sys.exit(2)
