"""Stage 入口的**根写法分类表**（change `fix-stage-entry-root-alignment` · 段 1）。

universe = **写 `.rddf/state/**` 的上游阶段入口**（显式 10 文件清单），不是全仓
`--show-toplevel` 的 88 处静态盘点 —— 后者只是把仓库再数一遍，回答不了「哪些写
state 的入口根语义正确」。

判据（全部可机判）：
- 每个 universe 文件都有**恰好一条**「根默认值」行（`PROJECT_ROOT="${...:-...}"`）；
- 每条根默认值行都命中该文件的一条登记 `(file, pattern_id)`（未登记的新写法 ⇒ 红）；
- 每条登记在该文件里**仍然命中**（过期条目 ⇒ 红）；
- `disposition=registered` 指向的 improvement 文件**存在**；
- 每种已知根写法都有 canary fixture 能被识别（正则失效 ⇒ 红）；
- universe 之外的根默认值文件数量等于基线（新增未分类入口 ⇒ 红）。

与 `tests/unit/test_resolve_project_root_toplevel_allowlist.py` **互斥**：那个测试管
resolver / spec 的**表述面**（`toplevel` 不得被表述成 project root）；本测试管 stage
入口的**行为面**（state 写点用哪个根）。

out of universe（逐条给理由，不静默）：
- `phase2_execute.sh` / `phase2_5_review.sh` / `phase3_archive.sh`：本就在 worktree
  里跑，state 根已由 `_rddf_state_root` 归一；
- `_lib/*.sh`：被 source 的库，不是入口；
- `skills/feature/**` / `skills/rdd-verifier/**` / `skills/rdd-doctor/**` /
  `skills/roadmap/**` / `skills/rddf-session/**` / `skills/reconcile-iteration.sh`：
  不写 `.rddf/state/**`（或经 `_rddf_state_root`），不属上游阶段入口；
- `skills/propose/**`：legacy（ADR-0025：canonical 路径 = rdd-planner stage entry）。
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

UNIVERSE = [
    # 5 个 mixed 入口（state + artifact）：本 change 段 1 收紧守卫的对象
    "skills/rdd-builder/scripts/phase0_approval.sh",
    "skills/rdd-builder/scripts/phase1_plan.sh",
    "skills/rdd-builder/scripts/phase1_5_deps.sh",
    "skills/rdd-planner/scripts/planner_stage_entry.sh",
    "skills/rdd-planner/scripts/planner_stage_exit.sh",
    # 2 个 state-only 入口（rdd-arch）：段 2 归一到 canonical
    "skills/rdd-arch/scripts/write_arch_handoff.sh",
    "skills/rdd-arch/scripts/arch_quality_report.sh",
    # deps 两个（项目级 registry / 报告）
    "skills/deps/scripts/deps_iteration_sync.sh",
    "skills/deps/scripts/deps_render_report.sh",
    # RDDF_PROJECT_ROOT 变体
    "scripts/approve_proposal.sh",
]

# (file, pattern_id, root_role, disposition, reason)
ENTRIES = [
    ("skills/rdd-builder/scripts/phase0_approval.sh", "pwd-default", "state", "guarded", "mixed-guarded"),
    ("skills/rdd-builder/scripts/phase1_plan.sh", "pwd-default", "state", "guarded", "mixed-guarded"),
    ("skills/rdd-builder/scripts/phase1_5_deps.sh", "pwd-default", "state", "guarded", "mixed-guarded"),
    ("skills/rdd-planner/scripts/planner_stage_entry.sh", "pwd-default", "state", "guarded", "mixed-guarded"),
    ("skills/rdd-planner/scripts/planner_stage_exit.sh", "pwd-default", "state", "guarded", "mixed-guarded"),
    ("skills/rdd-arch/scripts/write_arch_handoff.sh", "show-toplevel-default", "state", "aligned", "state-root-aligned"),
    ("skills/rdd-arch/scripts/arch_quality_report.sh", "show-toplevel-default", "state", "aligned", "state-root-aligned"),
    ("skills/deps/scripts/deps_iteration_sync.sh", "show-toplevel-default", "state", "registered", "registered-segment-2"),
    ("skills/deps/scripts/deps_render_report.sh", "show-toplevel-default", "state", "registered", "registered-segment-2"),
    ("scripts/approve_proposal.sh", "rddf-project-root-default", "state", "registered", "registered-segment-2"),
]

ROOT_ROLES = {"tool", "artifact", "state"}
DISPOSITIONS = {"aligned", "guarded", "read-only", "waived", "legacy", "registered"}
REASONS = {
    "mixed-guarded",
    "state-root-aligned",
    "registered-segment-2",
    "tool-root-by-design",
    "legacy-adr-0025",
}

# 已知根写法 → 正则（pattern_id 是稳定键；行号会随无关编辑漂移）
PATTERNS = {
    "pwd-default": r'PROJECT_ROOT="\$\{PROJECT_ROOT:-\$\(pwd\)\}"',
    "show-toplevel-default": r'PROJECT_ROOT="\$\{PROJECT_ROOT:-.*--show-toplevel.*\}"',
    "state-root-helper": r'PROJECT_ROOT="\$\{PROJECT_ROOT:-.*_rddf_state_root.*\}"',
    "rddf-project-root-default": r'PROJECT_ROOT="\$\{RDDF_PROJECT_ROOT:-',
    "state-root-default": r'STATE_ROOT="\$\{STATE_ROOT:-',
}

# disposition=registered ⇒ 必须指向真实 improvement（无主债务不允许留在表里）
REGISTERED_TARGETS = {
    "registered-segment-2": "fix-stage-entry-root-alignment",
}

# 当前全仓（skills/ + scripts/，排除 legacy）的根默认值文件数（42）减去 universe（10）。
OUT_OF_UNIVERSE_BASELINE = 32

ROOT_DEFAULT_LINE_RE = re.compile(
    r'(?:local\s+)?PROJECT_ROOT="\$\{(?:PROJECT_ROOT|RDDF_PROJECT_ROOT):-'
)
SCAN_ROOTS = ("skills", "scripts")


def _root_default_lines(rel: str) -> list[str]:
    return [
        line
        for line in (REPO / rel).read_text(encoding="utf-8").splitlines()
        if ROOT_DEFAULT_LINE_RE.search(line)
    ]


def test_universe_files_exist():
    missing = [rel for rel in UNIVERSE if not (REPO / rel).is_file()]
    assert not missing, f"universe 里的文件不存在：{missing}"


def test_each_universe_file_has_exactly_one_root_default():
    bad = {rel: len(_root_default_lines(rel)) for rel in UNIVERSE if len(_root_default_lines(rel)) != 1}
    assert not bad, (
        "每个 universe 文件必须恰好有一条根默认值行；实际：" + repr(bad)
    )


def test_every_root_default_is_registered():
    """未登记的新根写法 ⇒ 红（这是「类闭合」的核心断言）。"""
    offenders = []
    for rel in UNIVERSE:
        patterns = [pid for (f, pid, *_rest) in ENTRIES if f == rel]
        for line in _root_default_lines(rel):
            if not any(re.search(PATTERNS[pid], line) for pid in patterns):
                offenders.append((rel, line.strip()))
    assert not offenders, "存在未登记的根默认值行（请为它登记 pattern_id）：" + repr(offenders)


def test_every_registration_still_matches():
    """过期条目（文件里已不再命中）⇒ 红。"""
    stale = []
    for rel, pid, *_rest in ENTRIES:
        text = (REPO / rel).read_text(encoding="utf-8")
        if not re.search(PATTERNS[pid], text, re.MULTILINE):
            stale.append((rel, pid))
    assert not stale, "登记已过期（该行已不存在，请更新或删除）：" + repr(stale)


def test_registration_schema_is_enumerated():
    for rel, pid, role, disposition, reason in ENTRIES:
        assert pid in PATTERNS, f"{rel}: 未定义的 pattern_id {pid}"
        assert role in ROOT_ROLES, f"{rel}: root_role 非法 {role}"
        assert disposition in DISPOSITIONS, f"{rel}: disposition 非法 {disposition}"
        assert reason in REASONS, f"{rel}: reason 非法 {reason}"


def test_registered_targets_exist():
    for reason, name in REGISTERED_TARGETS.items():
        assert (REPO / ".rddf" / "improvements" / f"{name}.md").is_file(), (
            f"reason={reason} 指向的 improvement 不存在：{name}.md"
        )


def test_canary_fixtures_match_their_patterns():
    fixture_dir = REPO / "tests" / "fixtures" / "stage_entry_root_patterns"
    for pid, pattern in PATTERNS.items():
        canary = fixture_dir / f"{pid}.txt"
        assert canary.is_file(), f"缺少 canary fixture：{canary}"
        assert re.search(pattern, canary.read_text(encoding="utf-8"), re.MULTILINE), (
            f"canary 未被 pattern 命中（pattern 可能写坏了）：{pid}"
        )


def test_out_of_universe_hit_budget():
    """universe 之外的根默认值文件数不增长 ⇒ 新增入口必须显式分类。"""
    files = set()
    for root in SCAN_ROOTS:
        for path in (REPO / root).rglob("*.sh"):
            rel = path.relative_to(REPO).as_posix()
            if "/legacy/" in rel:
                continue
            if ROOT_DEFAULT_LINE_RE.search(path.read_text(encoding="utf-8", errors="ignore")):
                files.add(rel)
    out = files - set(UNIVERSE)
    assert len(out) == OUT_OF_UNIVERSE_BASELINE, (
        f"universe 外的根默认值文件数变了（基线 {OUT_OF_UNIVERSE_BASELINE}，实际 {len(out)}）"
        "⇒ 新增/删除的入口必须判断是否属于 universe（是 ⇒ 加进 UNIVERSE + ENTRIES；"
        "否 ⇒ 更新基线并在 docstring 的 out-of-universe 理由里登记）。"
    )


# 收紧后不得再出现的旧措辞（「主仓及其子目录也放行」「同族判据」）。
DOC_FILES = [
    "docs/architecture/workflow-phases.md",
    "skills/rdd-builder/SKILL.md",
    "skills/rdd-planner/SKILL.md",
    "_lib/worktree.sh",
]
STALE_PHRASES = ("主仓及其子目录", "主仓及其任意子目录", "同族判据", "同源判据")


def test_live_docs_do_not_keep_the_old_wider_allowance():
    offenders = []
    for rel in DOC_FILES:
        text = (REPO / rel).read_text(encoding="utf-8")
        for phrase in STALE_PHRASES:
            if phrase in text:
                offenders.append((rel, phrase))
    assert not offenders, (
        "活文档仍写着收紧前的语义（主仓子目录也放行 / 同族判据）：" + repr(offenders)
    )


STATE_ROOT_ALIGNED_FILES = [
    "skills/rdd-arch/scripts/write_arch_handoff.sh",
    "skills/rdd-arch/scripts/arch_quality_report.sh",
]


def test_aligned_state_only_entries_expose_state_root():
    """段 A 之后两入口必须显式解析 STATE_ROOT（否则只是「两条根默认值」没说谁是谁）。"""
    for rel in STATE_ROOT_ALIGNED_FILES:
        text = (REPO / rel).read_text(encoding="utf-8")
        assert re.search(PATTERNS["state-root-default"], text), (
            f"{rel} 未显式解析 STATE_ROOT —— 对齐后 state 根必须可观察"
        )
