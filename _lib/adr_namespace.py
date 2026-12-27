"""ADR 编号命名空间（编号形态 + canonical ID）—— **单一真源**。

配置（``.rddf/project.yaml``）::

    adr:
      namespaces:
        - {prefix: "ADR-CEP-", digits: 4}
        - {prefix: "ADR-DGPU-", digits: 4}
        - {prefix: "ADR-X", digits: 0}   # 0 = 不零填充（1+ 位数字）

缺省（未配置 ``adr.namespaces``）= 单族 ``ADR-`` + 4 位，行为与改动前逐字一致。

四运行时消费点（``arch_quality_gate.py`` / ``arch_audit_check.py`` /
``adr_index_generator.py`` / ``write_arch_handoff.py``）都引用本模块 —— 不得自造
``ADR-(\\d{4})`` 形态的编号正则。

``ADR_TOKEN_PROBE`` 是**形态无关**的失明探针（``ADR-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*``），
用于发现「扫描面有 ADR 类文本但当前形态解析不到任何引用」；它**不属**编号正则。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

__all__ = [
    "ADR_TOKEN_PROBE",
    "AdrNamespace",
    "DEFAULT_DIGITS",
    "DEFAULT_NAMESPACE",
    "DEFAULT_PREFIX",
    "canonical_number",
    "canonicalize_id",
    "count_reference_ids",
    "extract_id_from_filename",
    "extract_reference_ids",
    "handoff_id",
    "has_adr_like_tokens",
    "load_namespaces",
    "resolve_existing_ids",
]

DEFAULT_PREFIX = "ADR-"
DEFAULT_DIGITS = 4

#: 形态无关的失明探针 —— **不是**编号正则（AC-4 明示例外）。
ADR_TOKEN_PROBE = re.compile(r"ADR-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")


@dataclass(frozen=True)
class AdrNamespace:
    """One ADR id family: ``<prefix><number>`` (``digits=0`` ⇒ no zero padding)."""

    prefix: str
    digits: int = DEFAULT_DIGITS

    def _number_pattern(self) -> str:
        return r"\d+" if self.digits == 0 else rf"\d{{{self.digits}}}"

    def reference_regex(self) -> re.Pattern[str]:
        """Match a reference to this family inside free text (canonical numeric group 1)."""
        return re.compile(
            r"(?<![A-Za-z0-9_])" + re.escape(self.prefix) + f"({self._number_pattern()})\\b"
        )

    def filename_regex(self, *, ignore_case: bool = False) -> re.Pattern[str]:
        """Match an ADR filename of this family (number in named group ``num``)."""
        flags = re.IGNORECASE if ignore_case else 0
        return re.compile(
            r"^" + re.escape(self.prefix) + rf"(?P<num>{self._number_pattern()})(?:-|\.md$)",
            flags,
        )

    def canonical(self, number: str) -> str:
        """Canonical id string (e.g. ``ADR-0001`` / ``ADR-CEP-0001`` / ``ADR-X12``)."""
        if self.digits > 0:
            return f"{self.prefix}{number.zfill(self.digits)}"
        return f"{self.prefix}{number}"


DEFAULT_NAMESPACE = AdrNamespace(DEFAULT_PREFIX, DEFAULT_DIGITS)


def _yaml_adr_section(project_root: str | Path) -> tuple[dict | None, list[str]]:
    """Read the ``adr`` section of ``.rddf/project.yaml`` (missing ⇒ ``(None, [])``)."""
    yaml_file = Path(project_root) / ".rddf" / "project.yaml"
    if not yaml_file.is_file():
        return None, []
    try:
        import yaml
    except ImportError:  # pragma: no cover - PyYAML is a hard dependency
        return None, []
    try:
        cfg = yaml.safe_load(yaml_file.read_text(encoding="utf-8")) or {}
    except Exception as exc:  # YAML errors / OSError
        return None, [f"adr.namespaces: .rddf/project.yaml 解析失败（{exc}）"]
    if not isinstance(cfg, dict):
        return None, ["adr.namespaces: .rddf/project.yaml 顶层不是映射"]
    adr = cfg.get("adr")
    if adr is None:
        return None, []
    if not isinstance(adr, dict):
        return None, ["adr.namespaces: project.yaml 的 adr 段不是映射"]
    return adr, []


def load_namespaces(project_root: str | Path) -> tuple[list[AdrNamespace], list[str]]:
    """Load ``adr.namespaces`` → ``(namespaces, problems)``.

    Missing file / missing key ⇒ ``([DEFAULT_NAMESPACE], [])`` (silent default).
    Invalid config ⇒ fall back to the default **and** return a non-empty
    ``problems`` list (explicit warning — never silent blindness).
    """
    adr, problems = _yaml_adr_section(project_root)
    if adr is None:
        return [DEFAULT_NAMESPACE], problems
    raw = adr.get("namespaces")
    if raw is None:
        return [DEFAULT_NAMESPACE], problems
    if not isinstance(raw, list) or len(raw) == 0:
        problems.append(
            "adr.namespaces 为空或不是列表 ⇒ 回退缺省 ADR-<4 位数字>"
        )
        return [DEFAULT_NAMESPACE], problems
    parsed: list[AdrNamespace] = []
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            problems.append(f"adr.namespaces[{i}] 不是映射（已跳过）")
            continue
        prefix = item.get("prefix")
        digits = item.get("digits", DEFAULT_DIGITS)
        if not isinstance(prefix, str) or not prefix:
            problems.append(f"adr.namespaces[{i}].prefix 缺失或非字符串（已跳过）")
            continue
        if isinstance(digits, bool) or not isinstance(digits, int) or digits < 0:
            problems.append(f"adr.namespaces[{i}].digits 非法（已跳过）：{digits!r}")
            continue
        parsed.append(AdrNamespace(prefix=prefix, digits=digits))
    if not parsed:
        problems.append("adr.namespaces 无有效条目 ⇒ 回退缺省 ADR-<4 位数字>")
        return [DEFAULT_NAMESPACE], problems
    return parsed, problems


def extract_reference_ids(
    text: str, namespaces: list[AdrNamespace] | None = None
) -> set[str]:
    """All canonical ADR ids referenced in *text* (duplicates collapsed)."""
    ns = namespaces if namespaces is not None else [DEFAULT_NAMESPACE]
    found: set[str] = set()
    for namespace in ns:
        for match in namespace.reference_regex().finditer(text):
            found.add(namespace.canonical(match.group(1)))
    return found


def count_reference_ids(
    text: str, namespaces: list[AdrNamespace] | None = None
) -> dict[str, int]:
    """Occurrence counts of canonical ADR ids referenced in *text*."""
    ns = namespaces if namespaces is not None else [DEFAULT_NAMESPACE]
    counts: dict[str, int] = {}
    for namespace in ns:
        for match in namespace.reference_regex().finditer(text):
            canonical = namespace.canonical(match.group(1))
            counts[canonical] = counts.get(canonical, 0) + 1
    return counts


def extract_id_from_filename(
    name: str,
    namespaces: list[AdrNamespace] | None = None,
    *,
    ignore_case: bool = False,
) -> str | None:
    """Canonical ADR id parsed from an ADR filename (``basename``), else ``None``."""
    ns = namespaces if namespaces is not None else [DEFAULT_NAMESPACE]
    for namespace in ns:
        match = namespace.filename_regex(ignore_case=ignore_case).match(name)
        if match:
            return namespace.canonical(match.group("num"))
    return None


def resolve_existing_ids(
    project_root: str | Path,
    adr_dir: str | Path,
    files: list[str | Path] | None = None,
    *,
    ignore_case: bool = False,
    namespaces: list[AdrNamespace] | None = None,
) -> set[str]:
    """Canonical ids of the ADR files in *adr_dir* (template files skipped)."""
    if namespaces is None:
        namespaces, _problems = load_namespaces(project_root)
    root = Path(project_root)
    directory = Path(adr_dir)
    if not directory.is_absolute():
        directory = root / directory
    if files is None:
        file_iter: list[Path] = (
            sorted(p for p in directory.iterdir() if p.is_file())
            if directory.is_dir()
            else []
        )
    else:
        file_iter = [Path(f) for f in files]
    found: set[str] = set()
    for path in file_iter:
        name = path.name
        if "0000-template" in name:
            continue
        canonical = extract_id_from_filename(name, namespaces, ignore_case=ignore_case)
        if canonical:
            found.add(canonical)
    return found


def handoff_id(canonical: str) -> str:
    """Handoff-format id: strip a leading ``ADR-`` (``ADR-0012``→``0012``,
    ``ADR-CEP-0012``→``CEP-0012``); other prefixes pass through unchanged.

    Keeps the existing ``write_arch_handoff`` output format byte-identical for
    the default ``ADR-`` family.
    """
    if canonical.upper().startswith("ADR-"):
        return canonical[4:]
    return canonical


def canonicalize_id(
    raw: str, namespaces: list[AdrNamespace] | None = None
) -> str:
    """Normalize a handoff/canonical id string to canonical form.

    ``"0001"`` → ``ADR-0001``; ``"CEP-0012"`` → ``ADR-CEP-0012``;
    ``"ADR-0001"`` / ``"ADR-CEP-0012"`` stay canonical; unknown shapes fall
    back to the default prefix + raw.
    """
    ns = namespaces if namespaces is not None else [DEFAULT_NAMESPACE]
    text = raw.strip()
    if not text:
        return text
    for namespace in ns:
        if text.startswith(namespace.prefix):
            return text
    for namespace in ns:
        if namespace.prefix.startswith("ADR-"):
            suffix_key = namespace.prefix[4:]
            if suffix_key and text.startswith(suffix_key):
                return "ADR-" + text
            if (
                not suffix_key
                and text.isdigit()
                and (namespace.digits == 0 or len(text) == namespace.digits)
            ):
                return namespace.canonical(text)
    if text.isdigit():
        return DEFAULT_NAMESPACE.canonical(text)
    return text


def canonical_number(canonical: str) -> int:
    """Trailing numeric part of a canonical id (``-1`` when absent)."""
    match = re.search(r"(\d+)$", canonical)
    return int(match.group(1)) if match else -1


def has_adr_like_tokens(text: str) -> bool:
    """Shape-agnostic probe: does *text* contain any ``ADR-...`` token?"""
    return ADR_TOKEN_PROBE.search(text) is not None
