"""`_lib/adr_pointer_gate.py` — ADR 指针解析闸（基线 / 排除类 / 失明防护）。

AC 来源：`openspec/changes/make-adr-namespace-and-pointer-gate-configurable/proposal.md`
（AC-1/AC-2/AC-3/AC-5/AC-6/AC-7/AC-8/AC-9/AC-15/AC-16）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from _lib.adr_pointer_gate import (  # noqa: E402
    PointerBaselineError,
    check_pointer_gate,
    main,
    pointer_baseline_path,
    read_pointer_baseline,
    write_pointer_baseline,
)


def _touch(path: Path, content: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _write_project(root: Path, *, namespaces=None, scan=None, exclude=None) -> None:
    lines = ["adr:"]
    if namespaces is not None:
        lines.append("  namespaces:")
        for ns in namespaces:
            lines.append(f"    - prefix: {json.dumps(ns['prefix'])}")
            lines.append(f"      digits: {ns.get('digits', 4)}")
    if scan is not None:
        lines.append(f"  pointer_scan: {json.dumps(scan)}")
    if exclude is not None:
        lines.append(f"  pointer_exclude: {json.dumps(exclude)}")
    rddf = root / ".rddf"
    rddf.mkdir(parents=True, exist_ok=True)
    (rddf / "project.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


SERIES = [{"prefix": "ADR-CEP-", "digits": 4}]


def _series_project(tmp_path: Path) -> Path:
    _write_project(tmp_path, namespaces=SERIES)
    _touch(tmp_path / "docs" / "adr" / "ADR-CEP-0001-a.md", "# ADR-CEP-0001\n")
    _touch(tmp_path / "roadmap.md", "**当前阶段**: phase-1\n\n- ADR-CEP-0001\n")
    _touch(tmp_path / "docs" / "architecture" / "overview.md", "ADR-CEP-0001\n")
    return tmp_path


# ── AC-1 系列引用被解析 / 悬空引用报出 ─────────────────────────────────────


def test_series_dangling_reference_is_reported(tmp_path):
    root = _series_project(tmp_path)
    _touch(tmp_path / "roadmap.md", "**当前阶段**: phase-1\n\n- ADR-CEP-0001\n- ADR-CEP-0099\n")
    result = check_pointer_gate(root)
    assert result.passed is False
    assert result.unresolved == [
        {"file": "roadmap.md", "ref": "ADR-CEP-0099", "count": 1, "baseline": 0}
    ]
    assert any("ADR-CEP-0099" in f and "roadmap.md" in f for f in result.findings)
    assert result.blindness is False


def test_series_clean_project_passes(tmp_path):
    root = _series_project(tmp_path)
    result = check_pointer_gate(root)
    assert result.passed is True, result.findings


def test_cli_exit_codes(tmp_path, capsys):
    root = _series_project(tmp_path)
    assert main(["--project-root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "OK" in out

    _touch(tmp_path / "roadmap.md", "ADR-CEP-0099\n")
    assert main(["--project-root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "ADR-CEP-0099" in out

    assert main(["--project-root", str(tmp_path / "nope")]) == 2
    assert "不存在" in capsys.readouterr().err


def test_cli_json_sorted_keys(tmp_path, capsys):
    root = _series_project(tmp_path)
    assert main(["--project-root", str(root), "--json"]) == 0
    raw = capsys.readouterr().out.strip()
    data = json.loads(raw)
    assert raw == json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)
    assert data["passed"] is True


# ── AC-2 / AC-3 失明防护 ───────────────────────────────────────────────────


def test_blindness_when_tokens_exist_but_no_reference_parses(tmp_path):
    _write_project(tmp_path, namespaces=SERIES)
    _touch(tmp_path / "docs" / "adr" / "ADR-CEP-0001-a.md", "# x\n")
    _touch(tmp_path / "roadmap.md", "see ADR-ZZZ-0001\n")
    result = check_pointer_gate(tmp_path)
    assert result.blindness is True
    assert result.passed is False
    assert any("失明" in f for f in result.findings)


def test_no_blindness_without_adr_like_text(tmp_path):
    _write_project(tmp_path, namespaces=SERIES)
    _touch(tmp_path / "roadmap.md", "no references in this file\n")
    result = check_pointer_gate(tmp_path)
    assert result.blindness is False
    assert result.passed is True


def test_no_blindness_on_empty_scan_surface(tmp_path):
    _write_project(tmp_path, namespaces=SERIES)
    result = check_pointer_gate(tmp_path)
    assert result.scanned_files == 0
    assert result.blindness is False
    assert result.passed is True


# ── AC-5 / AC-6 基线三 guard ────────────────────────────────────────────────


def test_missing_baseline_with_findings_fails(tmp_path):
    root = _series_project(tmp_path)
    _touch(tmp_path / "roadmap.md", "ADR-CEP-0099\n")
    assert not pointer_baseline_path(root).exists()
    result = check_pointer_gate(root)
    assert result.passed is False
    assert result.baseline_error and "基线文件不存在" in result.baseline_error
    assert any("基线缺失/为空" in f for f in result.findings)


def test_empty_baseline_with_findings_fails(tmp_path):
    root = _series_project(tmp_path)
    _touch(tmp_path / "roadmap.md", "ADR-CEP-0099\n")
    baseline = pointer_baseline_path(root)
    baseline.parent.mkdir(parents=True, exist_ok=True)
    baseline.write_text(json.dumps({"schema_version": 1, "entries": {}}), encoding="utf-8")
    with pytest.raises(PointerBaselineError):
        read_pointer_baseline(root)
    result = check_pointer_gate(root)
    assert result.passed is False
    assert result.baseline_error


def test_no_findings_without_baseline_passes(tmp_path):
    root = _series_project(tmp_path)
    result = check_pointer_gate(root)
    assert result.passed is True


def test_baseline_allows_existing_and_blocks_growth_and_new_ref(tmp_path):
    root = _series_project(tmp_path)
    _touch(tmp_path / "roadmap.md", "ADR-CEP-0099\n")  # 1 unresolved
    write_pointer_baseline(root)
    baseline = pointer_baseline_path(root)
    before = baseline.read_bytes()
    assert check_pointer_gate(root).passed is True
    # gate never rewrites the baseline
    assert baseline.read_bytes() == before

    # same file, same ref, count grows 1 -> 2 ⇒ red
    _touch(tmp_path / "roadmap.md", "ADR-CEP-0099 ADR-CEP-0099\n")
    result = check_pointer_gate(root)
    assert result.passed is False
    assert result.unresolved == [
        {"file": "roadmap.md", "ref": "ADR-CEP-0099", "count": 2, "baseline": 1}
    ]

    # same count but a NEW dangling ref in the same file ⇒ red (key includes ref text)
    _touch(tmp_path / "roadmap.md", "ADR-CEP-0088\n")
    result = check_pointer_gate(root)
    assert result.passed is False
    assert result.unresolved[0]["ref"] == "ADR-CEP-0088"


def test_baseline_error_on_malformed_file(tmp_path):
    root = _series_project(tmp_path)
    _touch(tmp_path / "roadmap.md", "ADR-CEP-0099\n")
    baseline = pointer_baseline_path(root)
    baseline.parent.mkdir(parents=True, exist_ok=True)
    baseline.write_text("{not json", encoding="utf-8")
    result = check_pointer_gate(root)
    assert result.passed is False
    assert result.baseline_error and "不可解析" in result.baseline_error


# ── AC-7 --write-baseline 缩表入口 ──────────────────────────────────────────


def test_write_baseline_ratchet_and_atomic(tmp_path, capsys):
    root = _series_project(tmp_path)
    _touch(tmp_path / "roadmap.md", "ADR-CEP-0099\n")
    assert main(["--project-root", str(root), "--write-baseline"]) == 0
    capsys.readouterr()
    baseline = pointer_baseline_path(root)
    assert baseline.is_file()
    assert not baseline.with_name(baseline.name + ".tmp").exists()
    assert json.loads(baseline.read_text(encoding="utf-8"))["entries"] == {
        "roadmap.md": {"ADR-CEP-0099": 1}
    }

    # growth ⇒ refused, file byte-identical, exit 1
    _touch(tmp_path / "roadmap.md", "ADR-CEP-0099\nADR-CEP-0077\n")
    before = baseline.read_bytes()
    assert main(["--project-root", str(root), "--write-baseline"]) == 1
    assert "ratchet" in capsys.readouterr().err
    assert baseline.read_bytes() == before
    with pytest.raises(PointerBaselineError):
        write_pointer_baseline(root)

    # shrink (remove the ref) ⇒ write succeeds, gate turns green
    _touch(tmp_path / "roadmap.md", "ADR-CEP-0001\n")
    assert main(["--project-root", str(root), "--write-baseline"]) == 0
    capsys.readouterr()
    assert json.loads(baseline.read_text(encoding="utf-8"))["entries"] == {}
    assert check_pointer_gate(root).passed is True


# ── AC-8 排除类 ─────────────────────────────────────────────────────────────


def test_excluded_paths_not_reported_not_baselined_not_blind(tmp_path):
    _write_project(
        tmp_path,
        namespaces=SERIES,
        scan=["roadmap.md", "docs/legacy/*.md"],
        exclude=["docs/legacy/**"],
    )
    _touch(tmp_path / "docs" / "adr" / "ADR-CEP-0001-a.md", "# x\n")
    _touch(tmp_path / "roadmap.md", "ADR-CEP-0001\n")
    _touch(tmp_path / "docs" / "legacy" / "old.md", "ADR-CEP-9999\n")
    result = check_pointer_gate(tmp_path)
    assert result.passed is True
    assert result.scanned_files == 1  # legacy excluded
    write_pointer_baseline(tmp_path)
    entries = json.loads(pointer_baseline_path(tmp_path).read_text(encoding="utf-8"))["entries"]
    assert "docs/legacy/old.md" not in entries


def test_excluded_blindness_does_not_trigger(tmp_path):
    # only ADR-like text sits in the excluded path ⇒ no blindness (not scanned)
    _write_project(
        tmp_path,
        namespaces=SERIES,
        scan=["roadmap.md", "docs/legacy/*.md"],
        exclude=["docs/legacy/**"],
    )
    _touch(tmp_path / "roadmap.md", "plain text\n")
    _touch(tmp_path / "docs" / "legacy" / "old.md", "ADR-ZZZ-0001\n")
    result = check_pointer_gate(tmp_path)
    assert result.blindness is False
    assert result.passed is True


# ── AC-9 多族 / digits=0 ────────────────────────────────────────────────────


def test_multifamily_and_digitless_namespace(tmp_path):
    _write_project(
        tmp_path,
        namespaces=[
            {"prefix": "ADR-CEP-", "digits": 4},
            {"prefix": "ADR-DGPU-", "digits": 4},
            {"prefix": "ADR-X", "digits": 0},
        ],
    )
    _touch(tmp_path / "docs" / "adr" / "ADR-CEP-0001-a.md", "# a\n")
    _touch(tmp_path / "docs" / "adr" / "ADR-DGPU-0002-b.md", "# b\n")
    _touch(tmp_path / "docs" / "adr" / "ADR-X12-c.md", "# c\n")
    _touch(tmp_path / "roadmap.md", "ADR-CEP-0001 ADR-DGPU-0002 ADR-X12\n")
    assert check_pointer_gate(tmp_path).passed is True
    _touch(tmp_path / "roadmap.md", "ADR-CEP-0001 ADR-CEP-0099\n")
    result = check_pointer_gate(tmp_path)
    assert not result.passed
    assert result.unresolved[0]["ref"] == "ADR-CEP-0099"


# ── AC-15 默认扫描面 / 模板 / 非法配置 ──────────────────────────────────────


def test_default_scan_surface_is_roadmap_and_theme_docs(tmp_path):
    _write_project(tmp_path, namespaces=SERIES)
    _touch(tmp_path / "docs" / "adr" / "ADR-CEP-0001-a.md", "# a\n")
    _touch(tmp_path / "roadmap.md", "ADR-CEP-0001\n")
    _touch(tmp_path / "docs" / "architecture" / "overview.md", "ADR-CEP-0001\n")
    _touch(tmp_path / "docs" / "architecture" / "ADR-0000-template.md", "ADR-CEP-9999\n")
    _touch(tmp_path / "unrelated" / "notes.md", "ADR-CEP-9999\n")
    result = check_pointer_gate(tmp_path)
    assert result.passed is True
    assert result.scanned_files == 2  # roadmap + theme doc (template + unrelated skipped)


def test_invalid_namespace_config_is_explicit_not_silent(tmp_path):
    rddf = tmp_path / ".rddf"
    rddf.mkdir()
    (rddf / "project.yaml").write_text(
        "adr:\n  namespaces:\n    - {prefix: '', digits: -1}\n", encoding="utf-8"
    )
    _touch(tmp_path / "roadmap.md", "no refs\n")
    result = check_pointer_gate(tmp_path)
    assert result.problems
    assert any("配置问题" in f for f in result.findings)
    assert result.passed is False
