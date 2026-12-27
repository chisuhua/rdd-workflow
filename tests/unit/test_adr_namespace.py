"""`_lib/adr_namespace.py` — ADR 编号形态 / canonical id / 失明探针（单一真源）。

AC 来源：`openspec/changes/make-adr-namespace-and-pointer-gate-configurable/proposal.md`
（AC-4/AC-9/AC-11/AC-13/AC-15）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from _lib.adr_namespace import (  # noqa: E402
    ADR_TOKEN_PROBE,
    AdrNamespace,
    DEFAULT_DIGITS,
    DEFAULT_NAMESPACE,
    DEFAULT_PREFIX,
    canonical_number,
    canonicalize_id,
    count_reference_ids,
    extract_id_from_filename,
    extract_reference_ids,
    handoff_id,
    has_adr_like_tokens,
    load_namespaces,
    resolve_existing_ids,
)


def _write_project(root: Path, namespaces) -> None:
    rddf = root / ".rddf"
    rddf.mkdir(parents=True, exist_ok=True)
    lines = ["adr:", "  namespaces:"]
    for ns in namespaces:
        lines.append(f"    - prefix: {json.dumps(ns['prefix'])}")
        if "digits" in ns:
            lines.append(f"      digits: {ns['digits']}")
    (rddf / "project.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _touch(path: Path, content: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


# ── 缺省形态（AC-11）───────────────────────────────────────────────────────


def test_default_namespace_without_config(tmp_path):
    namespaces, problems = load_namespaces(tmp_path)
    assert problems == []
    assert namespaces == [DEFAULT_NAMESPACE]
    assert DEFAULT_NAMESPACE.prefix == DEFAULT_PREFIX == "ADR-"
    assert DEFAULT_NAMESPACE.digits == DEFAULT_DIGITS == 4
    assert AdrNamespace("ADR-", 4) == DEFAULT_NAMESPACE


def test_default_reference_extraction_is_unchanged(tmp_path):
    text = "see ADR-0001 and ADR-CEP-0001 and xADR-0002 and ADR-00012"
    assert extract_reference_ids(text) == {"ADR-0001"}
    assert count_reference_ids("ADR-0001 then ADR-0001 and ADR-9999") == {
        "ADR-0001": 2,
        "ADR-9999": 1,
    }


def test_default_filename_extraction(tmp_path):
    assert extract_id_from_filename("ADR-0001-foo.md") == "ADR-0001"
    assert extract_id_from_filename("ADR-0001.md") == "ADR-0001"
    assert extract_id_from_filename("ADR-CEP-0001-foo.md") is None
    assert extract_id_from_filename("adr-0001-foo.md") is None
    assert extract_id_from_filename("adr-0001-foo.md", ignore_case=True) == "ADR-0001"


# ── 系列形态 / 多族 / digits=0（AC-9）───────────────────────────────────────


def test_series_namespace_parses_series_refs(tmp_path):
    _write_project(tmp_path, [{"prefix": "ADR-CEP-", "digits": 4}])
    namespaces, problems = load_namespaces(tmp_path)
    assert problems == []
    assert [n.prefix for n in namespaces] == ["ADR-CEP-"]
    assert extract_reference_ids("ADR-CEP-0001 and ADR-0002", namespaces) == {"ADR-CEP-0001"}
    assert extract_id_from_filename("ADR-CEP-0012-slug.md", namespaces) == "ADR-CEP-0012"


def test_multi_family_coexistence(tmp_path):
    _write_project(tmp_path, [
        {"prefix": "ADR-CEP-", "digits": 4},
        {"prefix": "ADR-DGPU-", "digits": 4},
    ])
    namespaces, problems = load_namespaces(tmp_path)
    assert problems == []
    text = "ADR-CEP-0001, ADR-DGPU-0002, ADR-0003"
    assert extract_reference_ids(text, namespaces) == {"ADR-CEP-0001", "ADR-DGPU-0002"}
    assert extract_id_from_filename("ADR-CEP-0001-a.md", namespaces) == "ADR-CEP-0001"
    assert extract_id_from_filename("ADR-DGPU-0002-b.md", namespaces) == "ADR-DGPU-0002"


def test_digits_zero_allows_unpadded_ids(tmp_path):
    _write_project(tmp_path, [{"prefix": "ADR-X", "digits": 0}])
    namespaces, problems = load_namespaces(tmp_path)
    assert problems == []
    assert extract_reference_ids("see ADR-X12 now", namespaces) == {"ADR-X12"}
    assert extract_id_from_filename("ADR-X12-slug.md", namespaces) == "ADR-X12"


# ── canonical / handoff id / 跨树归一（AC-13）──────────────────────────────


def test_handoff_id_and_canonicalize_id():
    assert handoff_id("ADR-0012") == "0012"
    assert handoff_id("ADR-CEP-0012") == "CEP-0012"
    assert canonicalize_id("0001") == "ADR-0001"
    ns = [AdrNamespace("ADR-CEP-", 4)]
    assert canonicalize_id("CEP-0012", ns) == "ADR-CEP-0012"
    assert canonicalize_id("ADR-CEP-0012", ns) == "ADR-CEP-0012"
    assert canonicalize_id("0001", ns) == "ADR-0001"


def test_canonical_number():
    assert canonical_number("ADR-0001") == 1
    assert canonical_number("ADR-CEP-0012") == 12
    assert canonical_number("ADR-X12") == 12


def test_resolve_existing_ids_skips_templates(tmp_path):
    _write_project(tmp_path, [{"prefix": "ADR-CEP-", "digits": 4}])
    _touch(tmp_path / "docs" / "adr" / "ADR-CEP-0001-a.md")
    _touch(tmp_path / "docs" / "adr" / "ADR-CEP-0000-template.md")
    _touch(tmp_path / "docs" / "adr" / "README.md")
    assert resolve_existing_ids(tmp_path, "docs/adr") == {"ADR-CEP-0001"}


# ── 非法配置 fallback（AC-15）───────────────────────────────────────────────


def test_invalid_namespace_config_falls_back_with_problems(tmp_path):
    rddf = tmp_path / ".rddf"
    rddf.mkdir()
    (rddf / "project.yaml").write_text("adr:\n  namespaces: []\n", encoding="utf-8")
    namespaces, problems = load_namespaces(tmp_path)
    assert namespaces == [DEFAULT_NAMESPACE]
    assert problems and "回退" in problems[0]

    (rddf / "project.yaml").write_text(
        "adr:\n  namespaces:\n    - {prefix: '', digits: 4}\n    - {prefix: 'ADR-CEP-', digits: -1}\n",
        encoding="utf-8",
    )
    namespaces, problems = load_namespaces(tmp_path)
    assert namespaces == [DEFAULT_NAMESPACE]
    assert len(problems) >= 2

    (rddf / "project.yaml").write_text("adr: [not, a, mapping]\n", encoding="utf-8")
    namespaces, problems = load_namespaces(tmp_path)
    assert namespaces == [DEFAULT_NAMESPACE]
    assert problems


def test_broken_yaml_falls_back_with_problem(tmp_path):
    rddf = tmp_path / ".rddf"
    rddf.mkdir()
    (rddf / "project.yaml").write_text("adr:\n  namespaces: [unclosed\n", encoding="utf-8")
    namespaces, problems = load_namespaces(tmp_path)
    assert namespaces == [DEFAULT_NAMESPACE]
    assert any("解析失败" in p for p in problems)


def test_adr_token_probe_is_shape_agnostic():
    assert has_adr_like_tokens("ADR-ZZZ-0001")
    assert has_adr_like_tokens("see ADR-CEP-0012 and ADR-X12")
    assert not has_adr_like_tokens("no references here")
    assert ADR_TOKEN_PROBE.search("ADR-ZZZ-0001") is not None
