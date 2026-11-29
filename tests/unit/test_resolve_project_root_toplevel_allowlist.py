"""AC2：`toplevel` 的每一处命中必须属于「子模块分支 / 被禁示例 / 历史说明」之一（design D-13）。

不允许出现第 ④ 类：把 toplevel 表述为 project root 的**行为表述**。

判据（可机判）：
- 每处命中必须落在 ALLOWED 之一（子模块分支的实现与说明）；
- 且不得命中 FORBIDDEN（把 toplevel 表述成 project root 的行为句）；
- 且 SSOT（contract YAML）与 skill 层 wrapper 的 docstring 必须用「canonical root / 主仓根」表述。
"""
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

TARGETS = [
    "_lib/cli/__main__.py",
    "_lib/_python_resolve_project_root.py",
    "_lib/_resolve_project_root_contract.yaml",
    "_lib/orchestrator_entry.sh",
    "skills/_lib/orchestrator_entry.sh",
    # 已归档 capability spec（canonical-root 契约面）：标题里的 toplevel 是**场景守恒规则的
    # 已知代价**（改名会让旧场景被逐字保留 + 新场景追加 ⇒ 两条 THEN 矛盾）⇒ 标题行豁免。
    "openspec/specs/consolidate-resolve-project-root-helpers/spec.md",
    "openspec/specs/add-skill-layer-resolve-project-root-helper/spec.md",
]

# 子模块分支的正确实现 / 说明（逐条登记，不留通配）。
ALLOWED_SUBSTRINGS = (
    "r_toplevel",
    '["git", "rev-parse", "--show-toplevel"],',
    'git -C "$PWD" rev-parse --show-toplevel 2>/dev/null',
    "(NOT ``--show-toplevel``)",
    "``--show-toplevel`` would return the worktree root instead",
    "The canonical root is NOT the raw `git rev-parse --show-toplevel`",
    "working tree root via ``--show-toplevel``",
    "``--show-toplevel`` still returns the immediate",
    "=> --show-toplevel.",
    # spec 里的否定式表述（canonical root **不是** toplevel）
    "not the raw `git rev-parse --show-toplevel` output",
)

# 把 toplevel 表述成 project root 的行为句（一律不允许）。
FORBIDDEN_SUBSTRINGS = (
    "return `git rev-parse --show-toplevel` output",
    "returns the git toplevel",
    "return git toplevel",
    "git toplevel probe",
)


def test_no_toplevel_as_project_root_behavior_statement():
    offenders = []
    for rel in TARGETS:
        for lineno, line in enumerate((REPO / rel).read_text(encoding="utf-8").splitlines(), 1):
            if "toplevel" not in line:
                continue
            if line.startswith("#### Scenario:"):
                # 场景**标题**豁免：openspec 的场景守恒按名字键控 ⇒ 改名会留下旧场景
                # （逐字保留）+ 新场景 ⇒ 两条 THEN 矛盾而 validate 仍绿（D 形态）。
                continue
            if any(bad in line for bad in FORBIDDEN_SUBSTRINGS):
                offenders.append(f"{rel}:{lineno}: [行为表述] {line.strip()}")
            elif not any(ok in line for ok in ALLOWED_SUBSTRINGS):
                offenders.append(f"{rel}:{lineno}: [未登记的命中] {line.strip()}")
    assert not offenders, "出现「把 toplevel 当 project root」的行为表述：\n" + "\n".join(offenders)


def test_contract_yaml_states_canonical_root_semantics():
    text = (REPO / "_lib" / "_resolve_project_root_contract.yaml").read_text(encoding="utf-8")
    assert "canonical project root" in text, "contract YAML 未用 canonical root 表述"
    assert "main repo root" in text, "contract YAML 未写明 worktree ⇒ 主仓根"
    assert "submodule" in text, "contract YAML 未写明 submodule ⇒ 自身根"


def test_skill_wrapper_docstring_states_canonical_root():
    text = (REPO / "_lib" / "_python_resolve_project_root.py").read_text(encoding="utf-8")
    assert "canonical root" in text, "wrapper docstring 未用 canonical root 表述"
