"""ADR 系列命名端到端：四消费点 + 指针闸 + 跨树兼容 + schema/配置 fallback。

AC 来源：`openspec/changes/make-adr-namespace-and-pointer-gate-configurable/proposal.md`
（AC-4/AC-10/AC-11/AC-12/AC-13/AC-14/AC-15/AC-16）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "skills" / "rdd-doctor" / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "skills" / "rdd-arch" / "scripts"))

from _lib.arch_quality_gate import ArchQualityReport  # noqa: E402
from _lib.adr_pointer_gate import check_pointer_gate, main as gate_main  # noqa: E402
import write_arch_handoff as wah  # noqa: E402

from checks import arch_audit_check  # noqa: E402
from _lib import adr_index_generator  # noqa: E402


def _touch(path: Path, content: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _write_namespaces(root: Path, namespaces) -> None:
    rddf = root / ".rddf"
    rddf.mkdir(parents=True, exist_ok=True)
    cfg = {"adr": {"namespaces": [
        {"prefix": n["prefix"], **({"digits": n["digits"]} if "digits" in n else {})}
        for n in namespaces
    ]}}
    (rddf / "project.yaml").write_text(yaml.dump(cfg), encoding="utf-8")


def _series_repo(tmp_path: Path, *, dangling: bool = False) -> Path:
    _write_namespaces(tmp_path, [
        {"prefix": "ADR-CEP-", "digits": 4},
        {"prefix": "ADR-DGPU-", "digits": 4},
    ])
    _touch(tmp_path / "docs" / "adr" / "ADR-CEP-0001-a.md", "# ADR-CEP-0001\n\n> **状态**: 已采纳\n")
    _touch(tmp_path / "docs" / "adr" / "ADR-DGPU-0002-b.md", "# ADR-DGPU-0002\n\n> **状态**: 已采纳\n")
    refs = "ADR-CEP-0001 ADR-DGPU-0002"
    if dangling:
        refs += " ADR-CEP-0099"
    _touch(tmp_path / "roadmap.md", f"**当前阶段**: phase-1\n\n- {refs}\n")
    _touch(tmp_path / "docs" / "architecture" / "overview.md", f"- {refs}\n")
    return tmp_path


# ── AC-4 单一真源源码断言 ────────────────────────────────────────────────────


def test_no_runtime_consumer_defines_its_own_four_digit_pattern():
    consumers = [
        REPO_ROOT / "_lib" / "arch_quality_gate.py",
        REPO_ROOT / "skills" / "rdd-doctor" / "scripts" / "checks" / "arch_audit_check.py",
        REPO_ROOT / "_lib" / "adr_index_generator.py",
        REPO_ROOT / "skills" / "rdd-arch" / "scripts" / "write_arch_handoff.py",
    ]
    for path in consumers:
        text = path.read_text(encoding="utf-8")
        assert "adr_namespace" in text, path.name
        assert r"ADR-(\d{4})" not in text, path.name
        assert r"ADR-(\d{4})\b" not in text, path.name
        assert "_ADR_REF_RE" not in text, path.name
    ns_src = (REPO_ROOT / "_lib" / "adr_namespace.py").read_text(encoding="utf-8")
    assert "ADR_TOKEN_PROBE" in ns_src


# ── AC-9 / AC-11 系列去端到端三路径 ──────────────────────────────────────────


def test_series_repo_three_paths(tmp_path):
    root = _series_repo(tmp_path)

    report = ArchQualityReport.verify(str(root))
    assert report.detail["arch_alignment"]["passed"] is True, report.detail["arch_alignment"]

    findings = arch_audit_check.run(root)
    snippets = " | ".join(f.snippet for f in findings)
    assert "latest: ADR-DGPU-0002" in snippets
    assert "ADR-0000" not in snippets

    assert gate_main(["--project-root", str(root)]) == 0


def test_series_dangling_reference_fails_gate(tmp_path, capsys):
    root = _series_repo(tmp_path, dangling=True)
    assert gate_main(["--project-root", str(root)]) == 1
    assert "ADR-CEP-0099" in capsys.readouterr().out
    result = check_pointer_gate(root)
    assert result.unresolved[0]["ref"] == "ADR-CEP-0099"


# ── AC-10 arch_audit_check 显式措辞（无族匹配，不含 ADR-0000） ────────────────


def test_arch_audit_no_family_match_never_reports_adr_0000(tmp_path):
    _write_namespaces(tmp_path, [{"prefix": "ADR-CEP-", "digits": 4}])
    _touch(tmp_path / "docs" / "adr" / "ADR-0001-legacy.md", "# ADR-0001\n")
    findings = arch_audit_check.run(tmp_path)
    snippets = " | ".join(f.snippet for f in findings)
    assert "no ADR id matched the configured namespace" in snippets
    assert "ADR-0000" not in snippets


def test_default_repo_audit_unchanged(tmp_path):
    _touch(tmp_path / "docs" / "adr" / "ADR-0001-a.md", "# ADR-0001\n")
    findings = arch_audit_check.run(tmp_path)
    snippets = " | ".join(f.snippet for f in findings)
    assert "latest: ADR-0001" in snippets


# ── AC-12 arch_alignment 失明防护 ────────────────────────────────────────────


def test_arch_alignment_blindness_sets_message(tmp_path):
    _write_namespaces(tmp_path, [{"prefix": "ADR-CEP-", "digits": 4}])
    _touch(tmp_path / "docs" / "adr" / "ADR-CEP-0001-a.md", "# x\n")
    _touch(tmp_path / "roadmap.md", "see ADR-ZZZ-0001\n")
    report = ArchQualityReport.verify(str(tmp_path))
    detail = report.detail["arch_alignment"]
    assert detail["passed"] is False
    assert "失明" in detail.get("message", "")
    assert "arch_alignment" in report.warnings


def test_arch_alignment_invalid_config_message(tmp_path):
    _write_namespaces(tmp_path, [{"prefix": "", "digits": -1}])
    _touch(tmp_path / "docs" / "adr" / "ADR-0001-a.md", "# x\n")
    _touch(tmp_path / "roadmap.md", "ADR-0001\n")
    detail = ArchQualityReport.verify(str(tmp_path)).detail["arch_alignment"]
    assert detail["passed"] is False
    assert "配置问题" in detail.get("message", "")


# ── AC-13 write_arch_handoff + 跨树兼容 ──────────────────────────────────────


def test_write_arch_handoff_series_ids_and_default_unchanged(tmp_path):
    _write_namespaces(tmp_path, [{"prefix": "ADR-CEP-", "digits": 4}])
    _touch(tmp_path / "docs" / "adr" / "ADR-CEP-0001-a.md", "# x\n")
    _touch(tmp_path / "docs" / "adr" / "ADR-CEP-0002-b.md", "# y\n")
    result = wah.write_arch_handoff(
        project_root=str(tmp_path),
        discovered_adr_dir="docs/adr",
        discovered_roadmap_path="roadmap.md",
        discovered_architecture_dir="docs/architecture",
        discovered_adr_pattern="ADR-*.md",
    )
    assert result["completed_adr_ids"] == ["CEP-0001", "CEP-0002"]

    # default family unchanged
    other = tmp_path / "plain"
    _touch(other / "docs" / "adr" / "ADR-0001-a.md", "# x\n")
    res2 = wah.write_arch_handoff(
        project_root=str(other),
        discovered_adr_dir="docs/adr",
        discovered_roadmap_path="roadmap.md",
        discovered_architecture_dir="docs/architecture",
        discovered_adr_pattern="ADR-*.md",
    )
    assert res2["completed_adr_ids"] == ["0001"]


def test_cross_tree_notice_with_legacy_handoff_is_absent(tmp_path):
    """旧格式 handoff（completed_adr_ids: ["0001"]）+ 新 resolver ⇒ 不新增误报。"""
    _touch(tmp_path / "docs" / "adr" / "ADR-0001-a.md", "# x\n")
    _touch(tmp_path / "roadmap.md", "ADR-0001\n")
    state = tmp_path / ".rddf" / "state"
    _touch(state / ".arch-handoff.json", json.dumps({
        "adr_dir": "docs/adr",
        "roadmap_path": "roadmap.md",
        "architecture_dir": "docs/architecture",
        "adr_pattern": "ADR-*.md",
        "artifact_root": str(tmp_path),
        "completed_adr_ids": ["0001"],
    }))
    from _lib.arch_fingerprint import adr_fingerprint

    handoff = json.loads((state / ".arch-handoff.json").read_text(encoding="utf-8"))
    handoff["adr_fingerprint"] = adr_fingerprint(["0001"])
    (state / ".arch-handoff.json").write_text(json.dumps(handoff), encoding="utf-8")
    report = ArchQualityReport.verify(str(tmp_path))
    assert not any("adr_fingerprint" in n for n in report.notices), report.notices


# ── AC-14 adr_index_generator 系列仓 + 缺省不变 ──────────────────────────────


def test_adr_index_generator_series_readme(tmp_path):
    _write_namespaces(tmp_path, [{"prefix": "ADR-CEP-", "digits": 4}])
    adr_dir = tmp_path / "docs" / "adr"
    _touch(adr_dir / "ADR-CEP-0001-a.md", "# ADR-CEP-0001 A\n\n> **状态**: 已采纳\n")
    adrs = adr_index_generator.scan_adrs(adr_dir)
    assert [a["number"] for a in adrs] == ["CEP-0001"]
    table = adr_index_generator.render_table(adrs)
    assert "[ADR-CEP-0001]" in table
    readme = adr_dir / "README.md"
    readme.write_text(
        "# ADR\n\n<!-- ADR_INDEX_START -->\n" + table + "\n<!-- ADR_INDEX_END -->\n\n"
        "1 ADRs. see ADR-CEP-0001\n",
        encoding="utf-8",
    )
    assert adr_index_generator.check_readme(readme) == []
    readme.write_text(readme.read_text(encoding="utf-8") + "\nsee ADR-CEP-0099\n", encoding="utf-8")
    findings = adr_index_generator.check_readme(readme)
    assert any("unknown ADR reference ADR-CEP-0099" in f for f in findings), findings


def test_adr_index_generator_default_scan_unchanged():
    adrs = adr_index_generator.scan_adrs(REPO_ROOT / "docs" / "adr")
    assert len(adrs) >= 35
    assert all(a["number"].isdigit() for a in adrs)


# ── AC-15 schema + 配置读取口径 ──────────────────────────────────────────────


def _clean_env(monkeypatch):
    import os

    for k in list(os.environ):
        if k.startswith("RDDF_"):
            monkeypatch.delenv(k, raising=False)


def _make_parser(tmp_path):
    from _lib.config import ConfigParser

    return ConfigParser(project_root=str(tmp_path))


def test_config_schema_namespaces_scan_exclude_valid(tmp_path, monkeypatch):
    _clean_env(monkeypatch)
    rddf = tmp_path / ".rddf"
    rddf.mkdir()
    (rddf / "project.yaml").write_text(yaml.dump({"adr": {
        "namespaces": [{"prefix": "ADR-CEP-", "digits": 4}],
        "pointer_scan": ["roadmap.md"],
        "pointer_exclude": ["docs/legacy/**"],
    }}), encoding="utf-8")
    cfg = _make_parser(tmp_path).parse()
    assert cfg["adr"]["namespaces"][0]["prefix"] == "ADR-CEP-"


@pytest.mark.parametrize("namespaces", [
    "ADR-CEP-",
    [{"digits": 4}],
    [{"prefix": "ADR-CEP-", "digits": -1}],
    [{"prefix": "ADR-CEP-", "other": 1}],
])
def test_config_schema_rejects_invalid_namespaces(tmp_path, monkeypatch, namespaces):
    from _lib.config import ConfigError

    _clean_env(monkeypatch)
    rddf = tmp_path / ".rddf"
    rddf.mkdir()
    (rddf / "project.yaml").write_text(
        yaml.dump({"adr": {"namespaces": namespaces}}), encoding="utf-8"
    )
    with pytest.raises(ConfigError):
        _make_parser(tmp_path).parse()


# ── AC-16 文档同步 ──────────────────────────────────────────────────────────


def test_docs_mention_namespaces_and_pointer_gate():
    arch = (REPO_ROOT / "skills" / "rdd-arch" / "SKILL.md").read_text(encoding="utf-8")
    usage = (REPO_ROOT / "USAGE.md").read_text(encoding="utf-8")
    for text in (arch, usage):
        assert "adr.namespaces" in text
        assert "adr-pointer-baseline.json" in text
        assert "失明" in text
        assert "pointer_exclude" in text
