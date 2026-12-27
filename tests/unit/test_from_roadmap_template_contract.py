"""模板双契约（AC-5）：from_roadmap 模板产物 ⇒ 跑 gate + 生成器 5 段检查 + Acceptance ≥3 checkbox。"""
from __future__ import annotations

import importlib.util
import pathlib
import subprocess
import sys

_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

_FROM_ROADMAP = _ROOT / "skills" / "add-improve" / "scripts" / "from_roadmap.py"
_GATE = _ROOT / "skills" / "rdd-workflow-brainstorm" / "scripts" / "pre_create_brainstorm_check.sh"
_GEN_DIR = _ROOT / "skills" / "rdd-builder" / "scripts"


def _load(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _gate_ok(project_root: pathlib.Path, proposal_file: pathlib.Path) -> tuple[bool, str]:
    r = subprocess.run(
        ["bash", str(_GATE), str(proposal_file), "--project-root", str(project_root)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    return r.returncode == 0, r.stderr + r.stdout


def test_from_roadmap_template_satisfies_both_contracts(tmp_path: pathlib.Path) -> None:
    theme = "测试主题"
    project = tmp_path / "proj"
    (project / ".rddf" / "roadmap" / "phases").mkdir(parents=True)
    (project / ".rddf" / "roadmap" / "phases" / "phase-1.md").write_text(
        f"---\nid: phase-1\n主题: {theme}\n---\n", encoding="utf-8"
    )

    mod = _load("from_roadmap_mod", _FROM_ROADMAP)
    md = mod._build_content(
        "from-roadmap-phase-1-arch-design",
        theme,
        "phase-1/arch-design",
        "phase-1",
        "arch-design",
        "rationale",
    )
    proposal = tmp_path / "proposal.md"
    proposal.write_text(md, encoding="utf-8")

    ok, out = _gate_ok(project, proposal)
    assert ok, out

    if str(_GEN_DIR) not in sys.path:
        sys.path.insert(0, str(_GEN_DIR))
    gen = _load("gen_fp_roadmap_contract", _GEN_DIR / "generate_full_proposal.py")
    out_md = gen.generate_full_proposal("from-roadmap-x", md)
    assert "(TBD" not in out_md
    for sec in ("## Why", "## What Changes", "## Capabilities", "## Impact"):
        body = out_md.split(sec, 1)[1].split("\n## ", 1)[0].strip()
        assert body, f"empty generated section: {sec}"
    assert out_md.split("## Acceptance", 1)[1].count("- [ ]") >= 3
