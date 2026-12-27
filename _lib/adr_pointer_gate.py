"""ADR 指针解析闸（薄壳，复用 ``_lib.adr_namespace`` 单一解析器）。

配置（``.rddf/project.yaml`` 的 ``adr`` 段）::

    adr:
      namespaces: [{prefix: "ADR-CEP-", digits: 4}]
      pointer_scan: ["roadmap.md", "docs/architecture/*.md"]   # 可选；缺省 = roadmap + architecture_dir/*.md
      pointer_exclude: ["docs/legacy/**", "openspec/changes/archive/**"]

语义（AC 来源：``openspec/changes/make-adr-namespace-and-pointer-gate-configurable``）：

- **未解析引用**：扫描面内引用到的 ADR id 不在 ``adr_dir`` 既有 ADR 集合中 ⇒ finding；
- **grandfather 基线**（``.rddf/config/adr-pointer-baseline.json``，键 = ``(file, canonical_ref)`` 计数）：
  基线内既有命中不报红；超出基线计数 / 新 ``(file, ref)`` 必红；基线缺失或为空且存在命中
  ⇒ 失败（不得把全部命中当存量放行）；闸**不改写**基线；
- **缩表入口**：``--write-baseline`` 是唯一写入口（首次创建允许；之后只减不增 —— 增长拒绝且
  不触碰文件；tmp + ``os.replace`` 原子写）；
- **排除类**：``adr.pointer_exclude`` 命中的路径不计入基线、不报红、不触发失明；
- **失明防护**（形态无关探针 ``ADR_TOKEN_PROBE``）：扫描面内有 ADR 类文本但当前形态解析零引用
  ⇒ finding 文案含「失明」+ 失败；无 ADR 类文本 / 空扫描面 ⇒ 不报失明。

CLI::

    python3 -m _lib.adr_pointer_gate [--project-root R] [--state-root S]
                                      [--write-baseline] [--json]

Exit codes: 0 通过 / 写基线成功；1 有违规或基线被拒（含读写错误）；2 用法或环境错。
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

from _lib.adr_namespace import (
    count_reference_ids,
    has_adr_like_tokens,
    load_namespaces,
    resolve_existing_ids,
)

__all__ = [
    "BASELINE_REL",
    "PointerBaselineError",
    "PointerGateResult",
    "check_pointer_gate",
    "main",
    "pointer_baseline_path",
    "read_pointer_baseline",
    "write_pointer_baseline",
]

BASELINE_REL = ".rddf/config/adr-pointer-baseline.json"
SCHEMA_VERSION = 1

_DEFAULT_ROADMAP = "roadmap.md"
_DEFAULT_ARCH_DIR = "docs/architecture"
_DEFAULT_ADR_DIR = "docs/adr"


class PointerBaselineError(Exception):
    """Bad/missing baseline, or a refused baseline write (ratchet)."""


@dataclass
class PointerGateResult:
    project_root: str
    scanned_files: int = 0
    unresolved: list[dict] = field(default_factory=list)
    blindness: bool = False
    findings: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    baseline_error: str | None = None
    passed: bool = True

    def as_dict(self) -> dict:
        return {
            "project_root": self.project_root,
            "scanned_files": self.scanned_files,
            "unresolved": self.unresolved,
            "blindness": self.blindness,
            "findings": self.findings,
            "problems": self.problems,
            "baseline_error": self.baseline_error,
            "passed": self.passed,
        }


def pointer_baseline_path(project_root: str | Path) -> Path:
    return Path(project_root) / BASELINE_REL


def _read_handoff(project_root: str | Path, state_root: str | Path | None = None) -> dict:
    path = (
        Path(state_root or project_root) / ".rddf" / "state" / ".arch-handoff.json"
    )
    defaults = {
        "roadmap_path": _DEFAULT_ROADMAP,
        "architecture_dir": _DEFAULT_ARCH_DIR,
        "adr_dir": _DEFAULT_ADR_DIR,
    }
    if not path.is_file():
        return defaults
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defaults
    if not isinstance(data, dict):
        return defaults
    for key, default in defaults.items():
        value = data.get(key)
        if not isinstance(value, str) or not value.strip():
            data[key] = default
    return {k: data[k] for k in defaults}


def _adr_section(project_root: str | Path) -> dict:
    yaml_file = Path(project_root) / ".rddf" / "project.yaml"
    if not yaml_file.is_file():
        return {}
    try:
        import yaml

        cfg = yaml.safe_load(yaml_file.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}
    if not isinstance(cfg, dict):
        return {}
    adr = cfg.get("adr")
    return adr if isinstance(adr, dict) else {}


def _as_str_list(value: object) -> list[str] | None:
    if value is None:
        return None
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return [value] if value.strip() else None
    if isinstance(value, list):
        items = [v.strip() for v in value if isinstance(v, str) and v.strip()]
        return items or None
    return None


def _pointer_config(project_root: str | Path) -> tuple[list[str] | None, list[str]]:
    adr = _adr_section(project_root)
    return _as_str_list(adr.get("pointer_scan")), _as_str_list(adr.get("pointer_exclude")) or []


def _expand_globs(project_root: Path, globs: list[str]) -> list[Path]:
    files: dict[str, Path] = {}
    for pattern in globs:
        try:
            matches = project_root.glob(pattern)
        except (ValueError, NotImplementedError):
            continue
        for path in matches:
            if path.is_file():
                files[str(path.resolve())] = path.resolve()
    return [files[k] for k in sorted(files)]


def _is_excluded(rel: str, exclude_globs: list[str]) -> bool:
    for pattern in exclude_globs:
        if fnmatch.fnmatch(rel, pattern):
            return True
        if pattern.endswith("/") and rel.startswith(pattern):
            return True
        if rel == pattern.rstrip("/"):
            return True
    return False


def _scan_files(
    project_root: Path,
    state_root: str | Path | None,
) -> list[Path]:
    scan_globs, exclude_globs = _pointer_config(project_root)
    if scan_globs is None:
        handoff = _read_handoff(project_root, state_root)
        scan_globs = [handoff["roadmap_path"], f"{handoff['architecture_dir']}/*.md"]
    files = _expand_globs(project_root, scan_globs)
    root = project_root.resolve()
    result: list[Path] = []
    for path in files:
        if "0000-template" in path.name:
            continue
        try:
            rel = path.relative_to(root).as_posix()
        except ValueError:
            continue
        if _is_excluded(rel, exclude_globs):
            continue
        result.append(path)
    return result


def read_pointer_baseline(
    project_root: str | Path, *, require_non_empty: bool = True
) -> dict:
    """Read the ledger → ``{file: {canonical_ref: count}}``.

    Guard 1: missing / malformed / empty (when *require_non_empty*) raises
    :class:`PointerBaselineError` — an empty ledger cannot tell old debt from
    new debt.
    """
    path = pointer_baseline_path(project_root)
    if not path.is_file():
        if require_non_empty:
            raise PointerBaselineError(
                f"基线文件不存在：{path}（先跑 --write-baseline 生成）"
            )
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PointerBaselineError(f"基线不可解析：{path}（{exc}）") from exc
    if not isinstance(data, dict):
        raise PointerBaselineError(f"基线结构非法：{path} 顶层必须是 dict")
    entries = data.get("entries")
    if not isinstance(entries, dict):
        raise PointerBaselineError(f"基线结构非法：{path} 缺 entries 映射")
    for fname, refs in entries.items():
        if not isinstance(refs, dict):
            raise PointerBaselineError(
                f"基线结构非法：{path} 的 {fname} 必须是 dict"
            )
        for ref, count in refs.items():
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                raise PointerBaselineError(
                    f"基线结构非法：{path} 的 {fname} -> {ref} 必须是非负整数"
                )
    if require_non_empty and not any(entries.values()):
        raise PointerBaselineError(
            f"基线为空：{path} —— 空账本无法区分存量与新增，指针闸不得据此放行"
        )
    return entries


def _collect_hits(
    project_root: Path,
    state_root: str | Path | None,
) -> dict:
    """Scan the pointer surface and collect per-file unresolved reference counts."""
    namespaces, problems = load_namespaces(project_root)
    handoff = _read_handoff(project_root, state_root)
    files = _scan_files(project_root, state_root)
    existing = resolve_existing_ids(
        project_root, handoff["adr_dir"], namespaces=namespaces
    )
    per_file: dict[str, dict[str, int]] = {}
    unresolved: dict[str, dict[str, int]] = {}
    probed_any = False
    referenced_total = 0
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = path.relative_to(project_root.resolve()).as_posix()
        if has_adr_like_tokens(text):
            probed_any = True
        counts = count_reference_ids(text, namespaces)
        if counts:
            per_file[rel] = counts
            referenced_total += sum(counts.values())
        missing = {ref: n for ref, n in counts.items() if ref not in existing}
        if missing:
            unresolved[rel] = missing
    return {
        "namespaces": namespaces,
        "problems": problems,
        "files": len(files),
        "unresolved": unresolved,
        "probed_any": probed_any,
        "referenced_total": referenced_total,
    }


def check_pointer_gate(
    project_root: str | Path, *, state_root: str | Path | None = None
) -> PointerGateResult:
    """Run the ADR pointer gate on *project_root* (read-only — never writes)."""
    root = Path(project_root)
    result = PointerGateResult(project_root=str(root))
    hits = _collect_hits(root, state_root)
    result.scanned_files = hits["files"]
    result.problems = list(hits["problems"])
    for problem in result.problems:
        result.findings.append(f"配置问题：{problem}")

    unresolved: dict[str, dict[str, int]] = hits["unresolved"]
    if unresolved:
        try:
            entries = read_pointer_baseline(root, require_non_empty=True)
        except PointerBaselineError as exc:
            result.baseline_error = str(exc)
            result.findings.append(f"基线缺失/为空：{exc}")
            entries = {}
        for rel in sorted(unresolved):
            for ref in sorted(unresolved[rel]):
                count = unresolved[rel][ref]
                allowed = entries.get(rel, {}).get(ref, 0) if entries else 0
                if count > allowed:
                    result.unresolved.append(
                        {
                            "file": rel,
                            "ref": ref,
                            "count": count,
                            "baseline": allowed,
                        }
                    )
                    if entries:
                        result.findings.append(
                            f"{rel}: 未解析 ADR 引用 {ref}（{count} 次 > 基线 {allowed}）"
                        )
                    else:
                        result.findings.append(
                            f"{rel}: 未解析 ADR 引用 {ref}（{count} 次；无可用基线）"
                        )

    if hits["probed_any"] and hits["referenced_total"] == 0:
        result.blindness = True
        result.findings.append(
            "解析器可能失明：扫描面内存在 ADR 类引用文本，但当前编号形态解析不到任何引用"
            "（检查 adr.namespaces 配置）"
        )

    result.passed = not result.findings
    return result


def write_pointer_baseline(
    project_root: str | Path, *, state_root: str | Path | None = None
) -> dict:
    """Rewrite the ledger from current unresolved hits — **the only write path**.

    First creation (missing/empty ledger) is allowed; after that the ledger can
    only shrink (growth is refused before the file is touched). Atomic write
    via tmp + ``os.replace``.
    """
    root = Path(project_root)
    hits = _collect_hits(root, state_root)
    new_entries: dict[str, dict[str, int]] = {}
    for rel in sorted(hits["unresolved"]):
        new_entries[rel] = {
            ref: count for ref, count in sorted(hits["unresolved"][rel].items())
        }

    existing = read_pointer_baseline(root, require_non_empty=False)
    if existing:
        growth = []
        for rel, refs in new_entries.items():
            for ref, count in refs.items():
                allowed = existing.get(rel, {}).get(ref, 0)
                if count > allowed:
                    growth.append(f"{rel} -> {ref}（{allowed} -> {count}）")
        if growth:
            raise PointerBaselineError(
                "ratchet 拒绝增长：基线只允许缩小，新增未解析引用必须先修文档/配置"
                "（不是记进基线）：" + "；".join(growth[:5])
            )

    payload = {"schema_version": SCHEMA_VERSION, "entries": new_entries}
    path = pointer_baseline_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp, path)
    return payload


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m _lib.adr_pointer_gate",
        description="ADR pointer resolution gate (adr.namespaces / baseline / blindness).",
    )
    parser.add_argument("--project-root", default=None)
    parser.add_argument("--state-root", default=None)
    parser.add_argument("--write-baseline", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    ns = _build_parser().parse_args(argv)
    root = Path(ns.project_root or os.environ.get("RDDF_PROJECT_ROOT") or ".")
    if not root.is_dir():
        print(f"❌ project root 不存在：{root}", file=sys.stderr)
        return 2
    try:
        if ns.write_baseline:
            payload = write_pointer_baseline(root, state_root=ns.state_root)
            total = sum(len(v) for v in payload["entries"].values())
            print(
                f"baseline written: {pointer_baseline_path(root)}"
                f" ({len(payload['entries'])} files / {total} refs)"
            )
            return 0
        result = check_pointer_gate(root, state_root=ns.state_root)
    except PointerBaselineError as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    if ns.json:
        print(
            json.dumps(
                result.as_dict(), ensure_ascii=False, indent=2, sort_keys=True
            )
        )
    else:
        for finding in result.findings:
            print(finding)
        if result.passed:
            print(
                f"OK: {result.scanned_files} file(s) scanned, 0 unresolved ADR references"
            )
    return 0 if result.passed else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
