"""Spec baseline guard — archived spec deltas MUST be promoted to effective specs.

`openspec/changes/archive/<change>/specs/<capability>/spec.md` is a **change
description** (delta); `openspec/specs/<capability>/spec.md` is the **effective
contract**. Archiving by hand (`git mv`) instead of `openspec archive` skips
the promotion — then a later change writing `## MODIFIED Requirements` targets a
baseline that does not exist and the review argument rests on a false premise.

Checks:

1. Every capability that appeared under an archived change's `specs/*/spec.md`
   has an effective spec at `openspec/specs/<capability>/spec.md`.
2. That effective spec has `## Purpose` + `## Requirements` and contains no
   delta-only section (`## ADDED/MODIFIED/REMOVED/RENAMED Requirements`).
3. Historical gaps may be exempted by an allowlist (tab-separated
   `<capability>\t<archive change>\t<reason>`), and stale exemptions are
   reported (the allowlist is "shrink-only").

Config (`.rddf/project.yaml`, optional):

    openspec:
      spec_baseline:
        allowlist: tools/spec_baseline_allowlist.txt

Default allowlist path is `.rddf/spec-baseline-allowlist.txt` (relative to the
project root). Relative paths are resolved against the project root; the file
is optional — absent means "no exemptions".

Exit-code contract is carried by `_lib/cli/openspec_cmd.py`:
0 = pass · 1 = unexempted gap / structural problem · 2 = config or project
structure error.
"""
from __future__ import annotations

import collections
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

CONFIG_FILE = ".rddf/project.yaml"
CONFIG_SECTION = "openspec"
CONFIG_SUBSECTION = "spec_baseline"
ALLOWLIST_KEY = "allowlist"

DEFAULT_ALLOWLIST = ".rddf/spec-baseline-allowlist.txt"
ARCHIVE_REL = "openspec/changes/archive"
SPECS_REL = "openspec/specs"

# delta-only top-level sections — appearing in an effective spec means the
# delta was copied instead of promoted.
DELTA_HEADER = re.compile(
    r"^## (?:ADDED|MODIFIED|REMOVED|RENAMED) Requirements\s*$", re.MULTILINE
)
PURPOSE_HEADER = re.compile(r"^## Purpose\s*$", re.MULTILINE)
REQ_HEADER = re.compile(r"^## Requirements\s*$", re.MULTILINE)


class SpecBaselineConfigError(Exception):
    """`.rddf/project.yaml` carries an unusable `openspec.spec_baseline` value."""


class SpecBaselineStructureError(Exception):
    """The project has no `openspec/specs/` directory (cannot evaluate)."""


@dataclass(frozen=True)
class SpecBaselineResult:
    """Outcome of one baseline evaluation."""

    caps: dict[str, list[str]]
    existing: set[str]
    allow: dict[str, str]
    missing: list[str]
    unexempted: list[str]
    structural: list[str]
    stale: list[str]
    multi: dict[str, int]
    allowlist_path: Path

    @property
    def ok(self) -> bool:
        return not self.unexempted and not self.structural


def _load_config(project_root: str) -> dict[str, Any]:
    """Read `.rddf/project.yaml`; return {} when absent/empty."""
    path = os.path.join(project_root, CONFIG_FILE)
    try:
        with open(path, encoding="utf-8") as handle:
            raw = yaml.safe_load(handle)
    except FileNotFoundError:
        return {}
    except yaml.YAMLError as exc:
        raise SpecBaselineConfigError(
            f"{CONFIG_FILE}: YAML 解析失败（{exc}）"
        ) from exc
    except OSError as exc:
        raise SpecBaselineConfigError(
            f"{CONFIG_FILE}: 无法读取（{exc}）"
        ) from exc

    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise SpecBaselineConfigError(
            f"{CONFIG_FILE}: 顶层必须是 mapping，得到 {type(raw).__name__}"
        )
    return dict(raw)


def resolve_allowlist_path(project_root: str) -> Path:
    """Return the configured allowlist path (default `.rddf/spec-baseline-allowlist.txt`).

    Raises :class:`SpecBaselineConfigError` when the configured value is not a
    non-empty string. A missing file is valid (no exemptions).
    """
    data = _load_config(project_root)
    section = data.get(CONFIG_SECTION)
    if section is None:
        raw_value: Any = DEFAULT_ALLOWLIST
    else:
        if not isinstance(section, dict):
            raise SpecBaselineConfigError(
                f"{CONFIG_FILE}: `{CONFIG_SECTION}:` 段必须是 mapping，"
                f"得到 {type(section).__name__}"
            )
        sub = section.get(CONFIG_SUBSECTION)
        if sub is None:
            raw_value = DEFAULT_ALLOWLIST
        else:
            if not isinstance(sub, dict):
                raise SpecBaselineConfigError(
                    f"{CONFIG_FILE}: `{CONFIG_SECTION}.{CONFIG_SUBSECTION}` 段必须是 "
                    f"mapping，得到 {type(sub).__name__}"
                )
            if ALLOWLIST_KEY not in sub:
                raw_value = DEFAULT_ALLOWLIST
            else:
                value = sub[ALLOWLIST_KEY]
                if not isinstance(value, str) or not value.strip():
                    raise SpecBaselineConfigError(
                        f"{CONFIG_FILE}: `{CONFIG_SECTION}.{CONFIG_SUBSECTION}."
                        f"{ALLOWLIST_KEY}` 必须是非空字符串，得到 {value!r}"
                    )
                raw_value = value.strip()

    path = Path(raw_value)
    if not path.is_absolute():
        path = Path(project_root) / path
    return path


def load_allowlist(path: Path) -> dict[str, str]:
    """capability -> reason from a tab-separated allowlist; missing file = {}."""
    if not path.is_file():
        return {}
    out: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("\t")]
        cap = parts[0]
        if cap:
            out[cap] = parts[2] if len(parts) > 2 else ""
    return out


def scan_archive(archive_dir: Path) -> dict[str, list[str]]:
    """capability -> [archived change names]."""
    caps: dict[str, list[str]] = collections.defaultdict(list)
    if not archive_dir.is_dir():
        return caps
    for change in sorted(archive_dir.iterdir()):
        specs_dir = change / "specs"
        if not change.is_dir() or not specs_dir.is_dir():
            continue
        for spec in sorted(specs_dir.glob("*/spec.md")):
            caps[spec.parent.name].append(change.name)
    return caps


def spec_problems(specs_dir: Path, cap: str) -> list[str]:
    """Structural problems of the effective spec (empty = compliant)."""
    path = specs_dir / cap / "spec.md"
    if not path.is_file():
        return [f"{cap}: 缺少 openspec/specs/{cap}/spec.md"]
    text = path.read_text(encoding="utf-8", errors="replace")
    problems: list[str] = []
    if DELTA_HEADER.search(text):
        problems.append(
            f"{cap}: 生效 spec 含 delta 专属节（## ADDED/MODIFIED/REMOVED/RENAMED Requirements）"
            f" ⇒ 手抄了 delta，必须改走 openspec archive 重新合并"
        )
    if not PURPOSE_HEADER.search(text):
        problems.append(f"{cap}: 生效 spec 缺 `## Purpose`")
    if not REQ_HEADER.search(text):
        problems.append(f"{cap}: 生效 spec 缺 `## Requirements`")
    return problems


def evaluate(project_root: str) -> SpecBaselineResult:
    """Evaluate the spec baseline under ``project_root``.

    Raises :class:`SpecBaselineConfigError` for an unusable project.yaml and
    :class:`SpecBaselineStructureError` when `openspec/specs/` is absent.
    """
    root = Path(project_root)
    specs_dir = root / SPECS_REL
    archive_dir = root / ARCHIVE_REL
    allowlist_path = resolve_allowlist_path(project_root)

    if not specs_dir.is_dir():
        raise SpecBaselineStructureError(f"{specs_dir} 不存在 —— 不是 openspec 仓库根？")

    caps = scan_archive(archive_dir)
    allow = load_allowlist(allowlist_path)
    existing = {p.name for p in specs_dir.iterdir() if p.is_dir()}

    missing = sorted(c for c in caps if c not in existing)
    unexempted = [c for c in missing if c not in allow]
    stale = sorted(c for c in allow if c not in missing)

    structural: list[str] = []
    for cap in sorted(c for c in caps if c in existing):
        structural.extend(spec_problems(specs_dir, cap))

    multi = {c: n for c, n in ((c, len(v)) for c, v in caps.items()) if n > 1}

    return SpecBaselineResult(
        caps=dict(caps),
        existing=existing,
        allow=allow,
        missing=missing,
        unexempted=unexempted,
        structural=structural,
        stale=stale,
        multi=multi,
        allowlist_path=allowlist_path,
    )
