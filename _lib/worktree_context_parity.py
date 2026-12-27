"""Worktree 上下文子树：声明式携带（carry）+ 常规文件集合 parity。

声明位置：``.rddf/project.yaml`` 的 ``git.context_paths``（相对路径列表）。

语义（与 ``worktree-archive-artifact-integrity`` 的「只覆盖不删除」**不同**）：

- **只补缺失**：目标缺失 ⇒ 复制；目标已存在且内容不同 ⇒ **不覆盖**（worktree 是权威
  副本）并记入 ``skipped``；**永不删除**（不遍历目标侧）。
- 只处理**常规文件**（``os.walk(followlinks=False)`` 跳过 symlink；空目录不算差异）。
- 清单项无效（空 / 绝对路径 / ``..`` / ``.`` / ``.rddf/wt`` 下 / 主仓不存在 / 非目录）
  ⇒ 具名报告，不 abort。
- 未配置 ``git.context_paths``（未设或空列表）⇒ 零输出、零动作。
- 不写共享 ``artifact_baseline``（那是 archive 面的输入）。

CLI::

    python3 -m _lib.worktree_context_parity carry --main <main> --worktree <wt>
    python3 -m _lib.worktree_context_parity check --main <main> --worktree <wt>

``check`` 缺失 ⇒ stdout 逐行打印相对项目根的路径 + exit 1；齐备 ⇒ exit 0。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

__all__ = [
    "CONFIG_KEY",
    "carry_context_paths",
    "main",
    "missing_context_files",
    "read_context_paths",
    "validate_context_paths",
]

CONFIG_KEY = "git.context_paths"

_PROJECT_CONFIG_REL = Path(".rddf") / "project.yaml"
_WT_ROOT_REL = ".rddf/wt"


def read_context_paths(project_root: str | Path) -> list[str]:
    """Read ``git.context_paths`` from ``.rddf/project.yaml``.

    Missing file / missing key / empty list / non-list ⇒ ``[]`` (never raises).
    """
    yaml_file = Path(project_root) / _PROJECT_CONFIG_REL
    if not yaml_file.is_file():
        return []
    try:
        import yaml  # local import: avoid loading yaml for every P2 without a config
    except ImportError:  # pragma: no cover - PyYAML is a hard dependency
        return []
    try:
        cfg = yaml.safe_load(yaml_file.read_text(encoding="utf-8")) or {}
    except Exception:
        return []
    if not isinstance(cfg, dict):
        return []
    git = cfg.get("git")
    if not isinstance(git, dict):
        return []
    raw = git.get("context_paths")
    if raw is None:
        return []
    if isinstance(raw, str):
        # `project_yaml_get` returns a JSON string for lists; accept that shape too.
        try:
            raw = json.loads(raw)
        except ValueError:
            return []
    if not isinstance(raw, (list, tuple)):
        return []
    return [p.strip() for p in raw if isinstance(p, str)]


def validate_context_paths(
    project_root: str | Path, paths: list[str]
) -> tuple[list[str], list[dict]]:
    """Split *paths* into ``(valid_normalized, invalid_entries)``.

    Each invalid entry is ``{"raw": <original>, "reason": <text>}``. The rules
    reject: empty entries, absolute paths, ``..`` traversal, the project root
    itself, the worktree area (``.rddf/wt``), missing paths and non-directories.
    """
    root = Path(project_root).resolve()
    valid: list[str] = []
    invalid: list[dict] = []
    for raw in paths:
        if not isinstance(raw, str):
            invalid.append({"raw": raw, "reason": "非字符串"})
            continue
        s = raw.strip()
        if not s:
            invalid.append({"raw": raw, "reason": "空项"})
            continue
        candidate = Path(s)
        if candidate.is_absolute():
            invalid.append({"raw": raw, "reason": "绝对路径"})
            continue
        if any(part == ".." for part in candidate.parts):
            invalid.append({"raw": raw, "reason": "含 .. 路径片段"})
            continue
        norm = candidate.as_posix().rstrip("/")
        if norm in ("", ".", "./"):
            invalid.append({"raw": raw, "reason": "项目根不可作上下文清单项"})
            continue
        if norm == _WT_ROOT_REL or norm.startswith(_WT_ROOT_REL + "/"):
            invalid.append({"raw": raw, "reason": "指向 .rddf/wt 工作树区域"})
            continue
        target = root / norm
        try:
            resolved = target.resolve()
            resolved.relative_to(root)
        except (OSError, ValueError):
            invalid.append({"raw": raw, "reason": "解析后逃逸项目根"})
            continue
        if not target.exists():
            invalid.append({"raw": raw, "reason": "主仓不存在"})
            continue
        if not target.is_dir():
            invalid.append({"raw": raw, "reason": "非目录"})
            continue
        if norm not in valid:
            valid.append(norm)
    return valid, invalid


def _same_dir(a: Path, b: Path) -> bool:
    try:
        return a.resolve() == b.resolve()
    except OSError:  # pragma: no cover - defensive
        return False


def _regular_files(base: Path) -> list[str]:
    """Relative POSIX paths of regular files under *base* (symlinks skipped)."""
    out: list[str] = []
    if not base.is_dir():
        return out
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        dirnames[:] = [
            d for d in dirnames if not (Path(dirpath) / d).is_symlink()
        ]
        for name in filenames:
            path = Path(dirpath) / name
            if path.is_symlink() or not path.is_file():
                continue
            out.append(path.relative_to(base).as_posix())
    return sorted(out)


def _same_bytes(a: Path, b: Path) -> bool:
    try:
        if a.stat().st_size != b.stat().st_size:
            return False
        with a.open("rb") as fa, b.open("rb") as fb:
            while True:
                chunk_a = fa.read(65536)
                chunk_b = fb.read(65536)
                if chunk_a != chunk_b:
                    return False
                if not chunk_a:
                    return True
    except OSError:
        return False


def carry_context_paths(
    main_root: str | Path,
    worktree_root: str | Path,
    paths: list[str] | None = None,
) -> dict:
    """Copy missing context files from *main_root* into *worktree_root*.

    Only adds missing files; never overwrites an existing different file and
    never deletes anything. Returns
    ``{"copied": [...], "skipped": [...], "invalid": [...], "valid": [...]}``.
    """
    main = Path(main_root)
    wt = Path(worktree_root)
    if paths is None:
        paths = read_context_paths(main)
    valid, invalid = validate_context_paths(main, paths)
    result: dict = {"copied": [], "skipped": [], "invalid": invalid, "valid": valid}
    if _same_dir(main, wt):
        return result
    for rel in valid:
        for sub in _regular_files(main / rel):
            src = main / rel / sub
            dst = wt / rel / sub
            relpath = f"{rel}/{sub}"
            if not dst.exists() and not dst.is_symlink():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                result["copied"].append(relpath)
            elif dst.is_symlink() or not dst.is_file():
                result["skipped"].append(relpath)
            elif not _same_bytes(src, dst):
                result["skipped"].append(relpath)
    return result


def missing_context_files(
    main_root: str | Path,
    worktree_root: str | Path,
    paths: list[str] | None = None,
) -> list[str]:
    """Relative paths (to project root) of context files missing in *worktree_root*."""
    main = Path(main_root)
    wt = Path(worktree_root)
    if paths is None:
        paths = read_context_paths(main)
    valid, _invalid = validate_context_paths(main, paths)
    if _same_dir(main, wt):
        return []
    missing: list[str] = []
    for rel in valid:
        for sub in _regular_files(main / rel):
            target = wt / rel / sub
            if target.is_symlink() or not target.is_file():
                missing.append(f"{rel}/{sub}")
    return sorted(missing)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m _lib.worktree_context_parity",
        description="Worktree context subtree carry / parity check.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("carry", "check"):
        p = sub.add_parser(name)
        p.add_argument("--main", required=True)
        p.add_argument("--worktree", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    ns = _build_parser().parse_args(argv)
    paths = read_context_paths(ns.main)
    if not paths:
        return 0
    if ns.cmd == "carry":
        result = carry_context_paths(ns.main, ns.worktree, paths)
        for item in result["invalid"]:
            print(
                f"⚠️  上下文清单项无效（{item['reason']}）：{item['raw']!r}",
                file=sys.stderr,
            )
        if result["copied"]:
            print(
                f"ℹ️  P2 上下文 carry：已补齐 {len(result['copied'])} 个上下文文件",
                file=sys.stderr,
            )
        if result["skipped"]:
            print(
                "⚠️  P2 上下文 carry：worktree 内已存在且内容不同 ⇒ 不覆盖"
                "（worktree 是权威副本）：",
                file=sys.stderr,
            )
            for item in result["skipped"]:
                print(f"     - {item}", file=sys.stderr)
        missing = missing_context_files(ns.main, ns.worktree, paths)
        if missing:
            print(
                f"⚠️  P2 上下文 parity：worktree 缺失 {len(missing)} 个上下文文件：",
                file=sys.stderr,
            )
            for item in missing:
                print(f"     - {item}", file=sys.stderr)
        return 0

    _valid, invalid = validate_context_paths(ns.main, paths)
    for item in invalid:
        print(
            f"⚠️  上下文清单项无效（{item['reason']}）：{item['raw']!r}",
            file=sys.stderr,
        )
    missing = missing_context_files(ns.main, ns.worktree, paths)
    for item in missing:
        print(item)
    return 1 if missing else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
