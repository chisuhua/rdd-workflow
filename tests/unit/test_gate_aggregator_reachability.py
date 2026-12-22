"""D4 聚合器可达守卫（ADR-0068 D4）。

每个**活聚合器**暴露的 check 名必须二选一：

  1. 该聚合器在生产面有入口调用点（grep 到调用点），或
  2. 该 check 名在 `.rddf/config/gate-check-exemptions.txt` 有一行**非空理由**的豁免。

键集合取自三个活聚合器自身（`ArchQualityReport.check_names()` /
`ChangeAlignmentReport.check_names()` / doctor 的 `_GATES`），不硬编码名单，
也不使用已退役的 `GateMechanism.get_registered_check_names()`。
"""
from __future__ import annotations

import importlib
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EXEMPTIONS = REPO_ROOT / ".rddf" / "config" / "gate-check-exemptions.txt"

# 生产面 = 会被真实执行/调度的入口面；tests/ 不算（测试调用不能证明门在流程上）。
_PRODUCTION_GLOBS = (
    "_lib/**/*.py",
    "_lib/**/*.sh",
    "skills/**/*.py",
    "skills/**/*.sh",
    "test.sh",
    ".github/workflows/*.yml",
)


def _production_files() -> list[Path]:
    files: list[Path] = []
    for pattern in _PRODUCTION_GLOBS:
        files.extend(p for p in sorted(REPO_ROOT.glob(pattern)) if p.is_file())
    return files


def _doctor_gates() -> dict:
    scripts = str(REPO_ROOT / "skills" / "rdd-doctor" / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    module = importlib.import_module("doctor_main")
    return module._GATES


def _aggregators() -> list[dict]:
    from skills._lib.arch_quality_gate import ArchQualityReport
    from skills._lib.change_alignment import ChangeAlignmentReport

    gates = _doctor_gates()
    return [
        {
            "name": "ArchQualityReport.verify",
            "defining_file": (REPO_ROOT / "_lib" / "arch_quality_gate.py").resolve(),
            "check_names": ArchQualityReport.check_names(),
            "call_pattern": re.compile(r"ArchQualityReport\.verify\s*\("),
        },
        {
            "name": "ChangeAlignmentReport.verify",
            "defining_file": (REPO_ROOT / "_lib" / "change_alignment.py").resolve(),
            "check_names": ChangeAlignmentReport.check_names(),
            "call_pattern": re.compile(r"ChangeAlignmentReport\.verify\s*\("),
        },
        {
            "name": "rdd-doctor._GATES",
            "defining_file": (REPO_ROOT / "skills" / "rdd-doctor" / "scripts" / "doctor_main.py").resolve(),
            "check_names": sorted({c for spec in gates.values() for c in spec["categories"]}),
            "call_pattern": re.compile(r"doctor\.sh\s+--gate\b|doctor_main\.py\s+--gate\b"),
        },
    ]


def _has_production_call_point(agg: dict) -> bool:
    for path in _production_files():
        if path.resolve() == agg["defining_file"]:
            continue  # 定义处不算调用点
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if agg["call_pattern"].search(text):
            return True
    return False


def _load_exemptions() -> dict[str, str]:
    entries: dict[str, str] = {}
    if not EXEMPTIONS.exists():
        return entries
    for raw in EXEMPTIONS.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, _, reason = line.partition("|")
        entries[name.strip()] = reason.strip()
    return entries


def _collect_problems(exemptions: dict[str, str], aggregators: list[dict] | None = None) -> list[str]:
    problems: list[str] = []
    for agg in aggregators if aggregators is not None else _aggregators():
        if _has_production_call_point(agg):
            continue
        for name in agg["check_names"]:
            if name not in exemptions:
                problems.append(
                    f"{name}: aggregator {agg['name']} has no production call point and no exemption entry"
                )
            elif not exemptions[name].strip():
                problems.append(f"{name}: exemption entry has an empty reason")
    return problems


def test_every_aggregator_check_is_reachable_or_exempted():
    problems = _collect_problems(_load_exemptions())
    assert not problems, "\n".join(problems)


def _fake_unreachable_aggregator() -> dict:
    return {
        "name": "FakeAggregator.verify",
        "defining_file": (REPO_ROOT / "_lib" / "no-such-file.py").resolve(),
        "check_names": ["fake_check"],
        "call_pattern": re.compile(r"NeverCalled\.verify\s*\("),
    }


def test_guard_is_red_under_empty_exemptions_for_unreachable_aggregator():
    """V-3: an aggregator with no production call point is red when unexempted."""
    problems = _collect_problems({}, [_fake_unreachable_aggregator()])
    assert problems
    assert "fake_check:" in problems[0]


def test_guard_turns_green_when_unreachable_checks_are_exempted():
    problems = _collect_problems(
        {"fake_check": "reason"}, [_fake_unreachable_aggregator()]
    )
    assert not problems, "\n".join(problems)


def test_exemption_entries_have_reasons_and_are_not_stale():
    known = {name for agg in _aggregators() for name in agg["check_names"]}
    for name, reason in _load_exemptions().items():
        assert reason.strip(), f"{name}: exemption entry has an empty reason"
        assert name in known, f"{name}: stale exemption (not a check of any live aggregator)"
