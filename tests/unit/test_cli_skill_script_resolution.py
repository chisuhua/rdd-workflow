"""Tests for ``_lib/skill_root.py`` (fix-cli-skill-script-path-installed-root).

AC-2: the 9 path-construction points resolve via the unified helper + AST guard.
AC-3: tier order locked (package root -> project-local bundle -> ~/.agents/skills
      -> $RDD_WORKFLOW_SRC); $HOME unset skips safely; all-miss returns None.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from _lib import skill_root


# ---------------------------------------------------------------------------
# tier order
# ---------------------------------------------------------------------------

@pytest.fixture
def tiers(tmp_path, monkeypatch):
    """Build an isolated 4-tier world and patch the helper's package root."""
    pkg = tmp_path / "pkg"
    proj = tmp_path / "proj"
    home = tmp_path / "home"
    src = tmp_path / "src"
    (pkg / "skills" / "demo" / "scripts").mkdir(parents=True)
    (pkg / "_lib").mkdir()
    monkeypatch.setattr(skill_root, "_PKG_ROOT", pkg)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("RDD_WORKFLOW_SRC", str(src))

    def put(root: Path, name: str = "demo", rel: str = "scripts/x.sh") -> Path:
        p = root / "skills" / name / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("# marker\n")
        return p

    return {"pkg": pkg, "proj": proj, "home": home, "src": src, "put": put}


def test_tier1_package_root_wins(tiers):
    p_pkg = tiers["put"](tiers["pkg"])
    tiers["put"](tiers["proj"] / ".opencode" / "skills" / "rdd-workflow")
    tiers["put"](tiers["home"] / ".agents")
    tiers["put"](tiers["src"])
    assert skill_root.resolve_skill_script("demo", "scripts/x.sh", tiers["proj"]) == p_pkg


def test_tier2_project_local_bundle(tiers):
    p_local = tiers["put"](tiers["proj"] / ".opencode" / "skills" / "rdd-workflow")
    tiers["put"](tiers["home"] / ".agents")
    tiers["put"](tiers["src"])
    assert skill_root.resolve_skill_script("demo", "scripts/x.sh", tiers["proj"]) == p_local


def test_tier3_home_agents(tiers):
    p_home = tiers["put"](tiers["home"] / ".agents")
    tiers["put"](tiers["src"])
    assert skill_root.resolve_skill_script("demo", "scripts/x.sh", tiers["proj"]) == p_home


def test_tier4_rdd_workflow_src(tiers):
    p_src = tiers["put"](tiers["src"])
    assert skill_root.resolve_skill_script("demo", "scripts/x.sh", tiers["proj"]) == p_src


def test_home_unset_skips_tier3(tiers, monkeypatch):
    monkeypatch.delenv("HOME", raising=False)
    p_src = tiers["put"](tiers["src"])
    assert skill_root.resolve_skill_script("demo", "scripts/x.sh", tiers["proj"]) == p_src


def test_all_miss_returns_none(tiers):
    assert skill_root.resolve_skill_script("demo", "scripts/nope.sh", tiers["proj"]) is None
    assert skill_root.resolve_skill_dir("demo-missing", tiers["proj"]) is None


def test_resolve_skill_dir_uses_tier_order(tiers):
    # `other-demo` exists only in the project-local bundle tier (not in pkg).
    d_local = tiers["proj"] / ".opencode" / "skills" / "rdd-workflow" / "skills" / "other-demo"
    d_local.mkdir(parents=True)
    assert skill_root.resolve_skill_dir("other-demo", tiers["proj"]) == d_local
    # `demo` exists in the package root tier → that wins.
    assert skill_root.resolve_skill_dir("demo", tiers["proj"]) == tiers["pkg"] / "skills" / "demo"


def test_resolve_lib_script_package_root_first(tiers):
    pkg_lib = tiers["pkg"] / "_lib" / "archive.sh"
    pkg_lib.write_text("#!/bin/sh\n")
    local_lib = tiers["proj"] / ".opencode" / "skills" / "rdd-workflow" / "_lib" / "archive.sh"
    local_lib.parent.mkdir(parents=True)
    local_lib.write_text("#!/bin/sh\n")
    assert skill_root.resolve_lib_script("archive.sh", tiers["proj"]) == pkg_lib
    pkg_lib.unlink()
    assert skill_root.resolve_lib_script("archive.sh", tiers["proj"]) == local_lib
    assert skill_root.resolve_lib_script("missing.sh", tiers["proj"]) is None


def test_project_root_defaults_from_env(tiers, monkeypatch):
    p_local = tiers["put"](tiers["proj"] / ".opencode" / "skills" / "rdd-workflow")
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tiers["proj"]))
    assert skill_root.resolve_skill_script("demo", "scripts/x.sh") == p_local


# ---------------------------------------------------------------------------
# the 9 path-construction points resolve from the package root
# ---------------------------------------------------------------------------

_NINE_SKILL_SCRIPTS = [
    ("roadmap", "scripts/roadmap_migrate.sh"),
    ("rdd-builder", "scripts/phase0_approval.sh"),
    ("contract-check", "scripts/contract_check.py"),
    ("deps", "scripts/cross_repo_cli.py"),
    ("sync-hub", "scripts/sync_hub.py"),
    ("watch-hub", "scripts/watch_hub.py"),
    ("rdd-hub-bootstrap", "scripts/init_hub.sh"),
]


def test_skill_script_points_resolve_from_package_root(tmp_path):
    pkg_root = skill_root._PKG_ROOT
    for skill, rel in _NINE_SKILL_SCRIPTS:
        got = skill_root.resolve_skill_script(skill, rel, tmp_path)
        assert got is not None and got.is_file(), (skill, rel)
        assert got.resolve().is_relative_to(pkg_root.resolve()), (skill, got)


def test_lib_script_point_resolves_from_package_root(tmp_path):
    got = skill_root.resolve_lib_script("archive.sh", tmp_path)
    assert got is not None and got.is_file()
    assert got.resolve().is_relative_to((skill_root._PKG_ROOT / "_lib").resolve())


# ---------------------------------------------------------------------------
# AST guard: no `project_root / "skills"` path construction in _lib/cli
# ---------------------------------------------------------------------------

CLI_DIR = Path(__file__).resolve().parents[2] / "_lib" / "cli"


def _skill_div_linenos(source: str) -> list[int]:
    tree = ast.parse(source)
    lines = source.splitlines()
    hits: set[int] = set()
    for node in ast.walk(tree):
        if not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)):
            continue
        parts: list[ast.AST] = []
        cur: ast.AST = node
        while isinstance(cur, ast.BinOp) and isinstance(cur.op, ast.Div):
            parts.append(cur.right)
            cur = cur.left
        parts.append(cur)
        if not any(isinstance(p, ast.Constant) and p.value == "skills" for p in parts):
            continue
        leftmost = parts[-1]
        name = leftmost.id if isinstance(leftmost, ast.Name) else ""
        if "root" not in name.lower() or "source_root" in name.lower():
            continue
        span = lines[node.lineno - 1:(node.end_lineno or node.lineno)]
        if any("guard-allow" in ln for ln in span):
            continue
        hits.add(node.lineno)
    return sorted(hits)


def test_no_project_root_skills_path_construction_in_cli():
    violations = []
    for f in sorted(CLI_DIR.glob("*.py")):
        src = f.read_text(encoding="utf-8")
        for lineno in _skill_div_linenos(src):
            violations.append(f"{f.name}:{lineno}")
    assert not violations, (
        "CLI handler 仍以 project_root / \"skills\" 定位 skill 脚本: " + ", ".join(violations)
    )


def test_ast_guard_self_check_multiline_form_is_caught():
    src = (
        "def f(project_root):\n"
        "    script = (\n"
        "        project_root\n"
        '        / "skills"\n'
        '        / "demo" / "x.sh"\n'
        "    )\n"
    )
    assert len(_skill_div_linenos(src)) >= 1


def test_ast_guard_self_check_other_var_name_is_caught():
    src = 'script = proj_root / "skills" / "INSTALL.md"\n'
    assert len(_skill_div_linenos(src)) >= 1


def test_ast_guard_allowlist_marker_silences_a_line():
    src = 'script = proj_root / "skills" / "INSTALL.md"  # guard-allow: target-project detection\n'
    assert _skill_div_linenos(src) == []
