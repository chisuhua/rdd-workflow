"""ADR-0069 AC-5：`**语义要求**` 解析为单一真源（generator 与 doctor 共用）。

- `skills/**/*.py` + `_lib/**/*.py` 中带 `语义要求` 的 `re.compile` 只允许出现在
  `_lib/delta_carrier.py`；
- generator / doctor 引到的 `parse_semantic_requirements` 的 `inspect.getsourcefile`
  指向 `_lib/delta_carrier.py`。
"""
from __future__ import annotations

import importlib
import importlib.util
import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
_SCRIPTS = ROOT / "skills" / "rdd-doctor" / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from _lib.delta_carrier import parse_semantic_requirements  # noqa: E402


def _load_generator():
    path = ROOT / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"
    spec = importlib.util.spec_from_file_location("gen_delta_carrier_ss", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_no_second_semantic_requirement_regex_in_production_code():
    offenders: list[tuple[str, int]] = []
    for base in (ROOT / "skills", ROOT / "_lib"):
        for p in base.rglob("*.py"):
            if "__pycache__" in p.parts:
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
            for lineno, line in enumerate(text.splitlines(), 1):
                if "re.compile" in line and "语义要求" in line:
                    offenders.append((str(p.relative_to(ROOT)), lineno))
    offender_files = {f for f, _ in offenders}
    assert offender_files <= {"_lib/delta_carrier.py"}, offenders
    assert "_lib/delta_carrier.py" in offender_files, offenders


def test_parse_semantic_requirements_source_is_delta_carrier():
    assert Path(inspect.getsourcefile(parse_semantic_requirements)).resolve() == (
        ROOT / "_lib" / "delta_carrier.py"
    ).resolve()


def test_generator_and_doctor_reference_the_same_parser():
    gen = _load_generator()
    doctor = importlib.import_module("checks.improvement_delta_carrier_check")
    for module in (gen, doctor):
        fn = getattr(module, "parse_semantic_requirements", None)
        assert fn is not None, module
        assert Path(inspect.getsourcefile(fn)).resolve() == (
            ROOT / "_lib" / "delta_carrier.py"
        ).resolve()
