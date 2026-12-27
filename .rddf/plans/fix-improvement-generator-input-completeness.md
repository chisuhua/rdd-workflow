# fix-improvement-generator-input-completeness Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 把「新建门禁契约 (A)」与「P0 生成器输入契约 (B)」钉到同一份单一真源上：5 段候选标题常量化、生成器缺段显式拒绝（exit 1，不产出空段）、门禁增补 `关键场景`、模板双契约保证、doctor advisory 巡检面、add-improve 待审池提醒。

**Architecture:** 新增 `_lib/improvement_section_contract.py`（`GENERATOR_INPUT_CANDIDATES` + 契约 A 的必需章节组）；`generate_full_proposal.py` 引用常量并把「缺段」从静默空串改为 `MissingGeneratorInputError`（`__main__` → exit 1；「标题缺失」与「存在但空白」两种文案）；`pre_create_brainstorm_check.sh` 通过 python 读常量（删 bash 数组）+ 增补 `关键场景`/`Scenarios`；`from_roadmap.py` / `from_issue.py` 模板保证同时满足两契约；新增 doctor category `improvement-generator-input`（advisory）；`phase0_approval.sh` 生成失败不留空目录；`add-improve` 对待审池缺段稿给可见提醒（只提示不写盘）。

**Tech Stack:** Python 3.12 stdlib、bash、bats-core；doctor lazy-import check 模式。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/improvement_section_contract.py`（新增） | 单一真源：`GENERATOR_INPUT_CANDIDATES`（5 段 → 候选标题）+ `GATE_REQUIRED_SECTION_GROUPS`（契约 A 必需章节组） |
| `skills/rdd-builder/scripts/generate_full_proposal.py` | 引用候选常量；`MissingGeneratorInputError`；缺段/空白两种文案；exit 1；acceptance 判据用 `_extract_section_raw(...).strip()` |
| `skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh` | Check 1 读单一真源（python 读 `GATE_REQUIRED_SECTION_GROUPS`，删 bash 数组）+ 增补 `关键场景`/`Scenarios`；注释头同步 |
| `skills/add-improve/scripts/from_roadmap.py` / `from_issue.py` | 模板产出必然同时满足两契约（去 `验收标准` 占位抢占；from_issue 补 `Why`/`What Changes`/`Acceptance`/`Capabilities`/`Impact`/`**主题**:`） |
| `skills/rdd-doctor/scripts/checks/improvement_generator_input_check.py`（新增） | category `improvement-generator-input`：每份缺段 improvement 一条 Finding；摘要 = 分段计数 + 名单 + 确认时点 |
| `skills/rdd-doctor/scripts/doctor_main.py` | `_CHECKERS` 注册 + `_GATES["advisory"]` 加入该 category（blocking=False） |
| `skills/rdd-builder/scripts/phase0_approval.sh` | proposal 生成失败后**不留下**空 `openspec/changes/<name>/` 目录 |
| `skills/add-improve/scripts/check_pending_drafts.py`（新增） | 对 `improvement-suggestions.md` 状态列 `待审` 的稿报缺段（点名缺失段），只提示不写文件 |
| 文档 | `add-improve/SKILL.md`（7 段口径）、brainstorm `SKILL.md:33`、`pre_create_brainstorm_check.sh` 注释头、`rdd-doctor/SKILL.md`（usage 行 + 概览表） |

### Tests / Fixtures

| File | Responsibility |
|---|---|
| `tests/unit/test_improvement_section_contract.py`（新增） | 单一真源结构 + 三向一致漂移断言（gate/生成器/doctor/单测同一常量） |
| `tests/unit/test_generate_full_proposal.py` | 23 处调用 fixture 补 `## 关键场景`；空输入/缺 Acceptance 断言改为「拒绝」；新增缺段/空白文案断言 |
| `tests/unit/test_generate_full_proposal_scope_table.py` / `test_generate_full_proposal_why_length.py` | 14 + 3 处调用 fixture 补 `## 关键场景` |
| `tests/unit/test_generate_full_proposal_corpus.py` + `tests/fixtures/refresh_proposals_corpus_snapshot.py` | 快照增「拒绝集」字段（`expected: refused`）并刷新 |
| `tests/integration/test_brainstorm_hardgate.bats` | `write_complete` 补 `## 关键场景`；新增「缺 `关键场景` ⇒ exit 1」反例 |
| `tests/integration/test_phase0_partial_artifact.py` | 生成失败后目录不存在（`not exists()`）端到端断言 |
| `tests/integration/test_rdd_doctor.bats` / `test_doctor_layout.bats` / `test_rdd_doctor_skills_md_sync.bats` | 新 category 适配（usage/概览表/数量断言） |
| `tests/unit/test_doctor_improvement_generator_input.py`（新增） | 合成夹具必须报出漏段（不自证）；无目录 ⇒ 0 finding |
| `tests/unit/test_add_improve_pending_draft_check.py` 或 bats（新增） | 待审池缺段提醒文案可 grep；运行前后文件不变（不写盘） |
| `tests/unit/test_from_roadmap_template_contract.py` / `test_from_issue_template_contract.py`（新增） | 模板产物 → 跑 gate + 生成器 5 段检查 + `## Acceptance` ≥3 checkbox |

---

### Task 1: 单一真源 `_lib/improvement_section_contract.py` + 生成器缺段拒绝

**Files:**
- Create: `_lib/improvement_section_contract.py`
- Modify: `skills/rdd-builder/scripts/generate_full_proposal.py`
- Test: `tests/unit/test_improvement_section_contract.py`（新建）
- Test: `tests/unit/test_generate_full_proposal.py`（适配 23 处 + 新断言）

- [x] **Step 1: Write the failing test**

新建 `tests/unit/test_improvement_section_contract.py`：

```python
from _lib.improvement_section_contract import (
    GENERATOR_INPUT_CANDIDATES,
    GATE_REQUIRED_SECTION_GROUPS,
)


def test_generator_candidates_five_segments():
    assert set(GENERATOR_INPUT_CANDIDATES) == {
        "why", "scope", "scenarios", "constraints", "acceptance",
    }
    assert GENERATOR_INPUT_CANDIDATES["scenarios"] == ["关键场景", "Scenarios"]
    assert GENERATOR_INPUT_CANDIDATES["acceptance"] == [
        "验收", "验收标准", "Acceptance", "Acceptance Criteria",
    ]


def test_gate_required_groups_include_key_scenarios():
    groups = [tuple(g) for g in GATE_REQUIRED_SECTION_GROUPS]
    assert ("关键场景", "Scenarios") in groups
    flat = {c for g in groups for c in g}
    for sec in ("架构依据", "范围", "Why", "What Changes",
                "Acceptance", "Capabilities", "Impact"):
        assert sec in flat


def test_scenarios_group_is_the_generator_scenarios_apiary():
    gen = [tuple(GENERATOR_INPUT_CANDIDATES["scenarios"])]
    assert ("关键场景", "Scenarios") in [tuple(g) for g in GATE_REQUIRED_SECTION_GROUPS]
    assert gen == [("关键场景", "Scenarios")]
```

在 `tests/unit/test_generate_full_proposal.py` 追加：

```python
from generate_full_proposal import MissingGeneratorInputError


def test_missing_scenarios_raises_with_named_section():
    md = SAMPLE_IMPROVEMENT.replace("## 关键场景", "## 无关段", 1)  # 去掉就变缺段
    # 说明：下面的 negative 用例需要一份**真缺 关键场景** 的文本
    assert "## 关键场景" not in SAMPLE_IMPROVEMENT_MISSING_SCENARIOS
    with pytest.raises(MissingGeneratorInputError) as ei:
        generate_full_proposal("fix-x", SAMPLE_IMPROVEMENT_MISSING_SCENARIOS)
    msg = str(ei.value)
    assert "scenarios" in msg and "关键场景" in msg and "Scenarios" in msg


def test_empty_scenarios_body_has_distinct_message():
    md = SAMPLE_IMPROVEMENT.replace("## 关键场景\n\n...", "## 关键场景\n\n")
    with pytest.raises(MissingGeneratorInputError) as ei:
        generate_full_proposal("fix-x", md)
    assert "存在但为空" in str(ei.value)


def test_empty_improvement_now_refuses():
    with pytest.raises(MissingGeneratorInputError):
        generate_full_proposal("fix-empty", "# fix-empty\n")
```

> 另：把 `SAMPLE_IMPROVEMENT` / `TABLE_IMPROVEMENT` 等 fixture 补上 `## 关键场景` 段（`- GIVEN ... WHEN ... THEN ...`），否则既有 23 处调用会在严格化后全部拒绝；`test_generate_full_proposal_handles_missing_acceptance` / `handles_empty_improvement` 改为 `pytest.raises(MissingGeneratorInputError)`；`test_generate_full_proposal_generates_skeleton_for_invalid_input`（`None`）保持 `TypeError`。
> 同步给 `test_generate_full_proposal_scope_table.py`（3 处）与 `test_generate_full_proposal_why_length.py`（14 处）的 fixture 补 `## 关键场景`。

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_improvement_section_contract.py -q`
Expected: FAIL（`improvement_section_contract` 不存在）

- [x] **Step 3: Write minimal implementation**

新建 `_lib/improvement_section_contract.py`：

```python
"""improvement 章节契约的单一真源（契约 A = brainstorm HARD-GATE；契约 B = P0 生成器输入）。"""
from __future__ import annotations

GENERATOR_INPUT_CANDIDATES: dict[str, list[str]] = {
    "why": ["Why", "架构依据"],
    "scope": ["范围", "What Changes", "Scope"],
    "scenarios": ["关键场景", "Scenarios"],
    "constraints": ["技术约束", "Capabilities", "Constraints"],
    "acceptance": ["验收", "验收标准", "Acceptance", "Acceptance Criteria"],
}

# 契约 A：每组任一候选标题命中即算该章节存在
GATE_REQUIRED_SECTION_GROUPS: list[tuple[str, ...]] = [
    ("架构依据",),
    ("范围",),
    ("Why",),
    ("What Changes",),
    ("Acceptance",),
    ("Capabilities",),
    ("Impact",),
    ("关键场景", "Scenarios"),
]
```

在 `generate_full_proposal.py` 顶部加：

```python
from _lib.improvement_section_contract import GENERATOR_INPUT_CANDIDATES

class MissingGeneratorInputError(ValueError):
    """5 段生成器输入缺失或正文空白 ⇒ 拒绝生成（CLI exit 1）。"""
    def __init__(self, problems: list[str]):
        self.problems = list(problems)
        super().__init__(
            "proposal: 缺少生成器输入段 ⇒ 拒绝生成：\n"
            + "\n".join(f"  - {p}" for p in self.problems)
        )
```

`generate_full_proposal()` 里（替换 5 处字面量候选）：

```python
    cand = GENERATOR_INPUT_CANDIDATES
    problems: list[str] = []

    def _heading_present(cands):
        return any(re.search(rf"^## {re.escape(c)}\s*$", improvements_md, re.M) for c in cands)

    def _need(seg, cands, body):
        if not _heading_present(cands):
            problems.append(
                f"缺少生成器输入段 `{seg}`（可接受来源标题：{' / '.join(cands)}）")
        elif not body.strip():
            problems.append(
                f"段 `{seg}` 存在但为空（可接受来源标题：{' / '.join(cands)}）")

    why_cands = cand["why"]
    why_head = _extract_section(improvements_md, [why_cands[0]])
    why_legacy = _extract_section(improvements_md, [why_cands[1]])
    why = (f"{why_head}\n\n{why_legacy}" if why_head and why_legacy and why_head != why_legacy
           else (why_head or why_legacy))
    _need("why", why_cands, why)

    scope = _extract_section(improvements_md, cand["scope"], warn_ambiguous=True)
    _need("scope", cand["scope"], scope)

    scenarios = _extract_section(improvements_md, cand["scenarios"])
    _need("scenarios", cand["scenarios"], scenarios)

    constraints = _extract_section(improvements_md, cand["constraints"])
    _need("constraints", cand["constraints"], constraints)

    acceptance_raw = _extract_section_raw(improvements_md, cand["acceptance"])
    _need("acceptance", cand["acceptance"], acceptance_raw)
    if problems:
        raise MissingGeneratorInputError(problems)
    acceptance = _extract_section(improvements_md, cand["acceptance"])
    # 既有 raw 覆盖逻辑不变（判据 = 组装时实际采用值 = raw.strip()）
    if acceptance_raw.strip() and acceptance_raw.startswith("\n") and acceptance_raw.endswith("\n"):
        acceptance = acceptance_raw[1:-1]
```

`__main__` 的默认分支（proposal 生成）：

```python
        try:
            body = generate_full_proposal(change_name, text, improvement_name=source)
        except MissingGeneratorInputError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            sys.exit(1)
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_improvement_section_contract.py tests/unit/test_generate_full_proposal.py tests/unit/test_generate_full_proposal_scope_table.py tests/unit/test_generate_full_proposal_why_length.py -q`
Expected: PASS（全绿；含新拒绝断言）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 2: `pre_create_brainstorm_check.sh` 读单一真源 + 增补 `关键场景` + 跨契约断言

**Files:**
- Modify: `skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh`
- Test: `tests/integration/test_brainstorm_hardgate.bats`

- [x] **Step 1: Write the failing test**

`tests/integration/test_brainstorm_hardgate.bats`：
- `write_complete` 的 fixture 加 `## 关键场景` 段（如 `- GIVEN x WHEN y THEN z`）
- 追加两条：

```bash
@test "brainstorm-hardgate: 缺 ## 关键场景 fails (exit 1)" {
    write_complete "$PROPOSAL"
    awk '/^## 关键场景$/{skip=1} skip&&/^## /&&!/^## 关键场景$/{skip=0} !skip{print}' "$PROPOSAL" > "$PROPOSAL.tmp"
    mv "$PROPOSAL.tmp" "$PROPOSAL"
    run bash "$REPO_ROOT/skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh" "$PROPOSAL" --project-root "$TEST_PROJECT_ROOT"
    [ "$status" -eq 1 ]
    [[ "$output" == *"关键场景"* ]]
}

@test "跨契约：过 gate 的稿 ⇒ 生成器 5 段非空 + Acceptance ≥3 checkbox" {
    write_complete "$PROPOSAL"
    run bash "$REPO_ROOT/skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh" "$PROPOSAL" --project-root "$TEST_PROJECT_ROOT"
    [ "$status" -eq 0 ]
    run python3 - "$PROPOSAL" "$TEST_PROJECT_ROOT" <<'PY'
import os, sys
sys.path.insert(0, os.environ["REPO_ROOT"])
from skills.rdd_builder.scripts.generate_full_proposal import generate_full_proposal
md = open(sys.argv[1], encoding="utf-8").read()
out = generate_full_proposal("x", md)
assert "- [x]" in out.split("## Acceptance", 1)[1]
PY
    [ "$status" -eq 0 ]
}
```

> `write_complete` 已有 7 段 + `**主题**:`（匹配 roadmap）。补 `关键场景` 后 gate 仍绿。

- [x] **Step 2: Run test to verify it fails**

Run: `bats tests/integration/test_brainstorm_hardgate.bats`
Expected: FAIL（新用例「缺关键场景」status=0 不是 1）

- [x] **Step 3: Write minimal implementation**

`pre_create_brainstorm_check.sh`：

```bash
# Check 1: 必需章节（单一真源 `_lib/improvement_section_contract.py`）
_PKG_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
REQUIRED_GROUPS="$(PYTHONPATH="$_PKG_ROOT:${PYTHONPATH:-}" python3 - <<'PY'
from _lib.improvement_section_contract import GATE_REQUIRED_SECTION_GROUPS
for g in GATE_REQUIRED_SECTION_GROUPS:
    print("\x1f".join(g))
PY
)"
while IFS= read -r group; do
    [ -z "$group" ] && continue
    found=0
    IFS=$'\x1f' read -r -a cands <<< "$group"
    for c in "${cands[@]}"; do
        if section_exists "$IMPROVEMENT_FILE" "$c"; then found=1; break; fi
    done
    if [ "$found" -eq 0 ]; then
        FAILURES+=("missing section: ## ${cands[0]}")
    fi
done <<< "$REQUIRED_GROUPS"
# Check 2: ## Why / ## What Changes 的重复检查保持原样（双计，见注释）
```

> 删掉原 Check 1 的 7 个硬编码章节名（bash 数组）；Check 2 / Check 3 / Check 4 / Check 5 与 `theme_matches` 函数体**不动**；
> 更新文件头注释（`:10-16`）的章节清单口径（含 `关键场景`）。
> `_PKG_ROOT` 兜底：`_lib` 不存在时回落到 `~/.agents/skills/rdd-workflow`（全局安装布局）——与其它 script 相同的候选链。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/integration/test_brainstorm_hardgate.bats`
Expected: 全绿（含新 2 条）

- [x] **Step 5: Defer commit**

---

### Task 3: 模板双契约（`from_roadmap.py` / `from_issue.py`）

**Files:**
- Modify: `skills/add-improve/scripts/from_roadmap.py`（去掉 `## 验收标准` 占位抢占）
- Modify: `skills/add-improve/scripts/from_issue.py`（补 `Why`/`What Changes`/`Acceptance`/`Capabilities`/`Impact`/`**主题**:`）
- Test: `tests/unit/test_from_roadmap_template_contract.py`、`tests/unit/test_from_issue_template_contract.py`（新建）

- [x] **Step 1: Write the failing test**

```python
"""模板双契约（AC-5）：模板产物 ⇒ 跑 gate + 生成器 5 段检查 + Acceptance ≥3 checkbox。"""
import importlib.util, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); sys.modules[name] = m
    spec.loader.exec_module(m); return m


def _gate_ok(tmp_path, md):
    proj = tmp_path / "proj"
    (proj / ".rddf" / "roadmap" / "phases").mkdir(parents=True)
    (proj / ".rddf" / "roadmap" / "phases" / "p.md").write_text("主题: 测试主题\n", encoding="utf-8")
    f = proj / "x.md"
    f.write_text(md, encoding="utf-8")
    r = subprocess.run(["bash", str(REPO / "skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh"),
                        str(f), "--project-root", str(proj)], capture_output=True, text=True)
    return r.returncode == 0, r.stderr


def test_from_roadmap_template_satisfies_both_contracts(tmp_path):
    ...  # 调用 from_roadmap 的 build_template（实际函数名以读代码为准）
    ok, err = _gate_ok(tmp_path, md)
    assert ok, err
    out = gen.generate_full_proposal("x", md)
    assert out.split("## Acceptance", 1)[1].count("- [x]") >= 3
```

> 实现细节：两个模板里都要有 7 段 + `关键场景` + `**主题**:` 行；**`## 验收标准` 占位段要从 `from_roadmap.py` 删除**（或有 ≥3 checkbox —— 二选一，保证生成器 acceptance 候选序第一位不取到占位符而取到 checkbox 段）；from_issue 需补 `## Why` / `## What Changes` / `## Capabilities` / `## Impact` / `## Acceptance`（≥3 checkbox）与正文 `**主题**: <theme>`（没有 theme 时可写「未指定」但必须满足 gate 的主题匹配规则——见 `theme_matches` 双向子串：需要一个可匹配 roadmap 的值；**从 roadmap 主题读取一个默认值**或接受 `--theme`）。若 from_issue 无法拿到 theme，接受测试用 fixture 的 roadmap 主题匹配。

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_from_roadmap_template_contract.py tests/unit/test_from_issue_template_contract.py -q`
Expected: FAIL（模板缺段 / 占位抢占）

- [x] **Step 3: Write minimal implementation**

- `from_roadmap.py`：删 `## 验收标准` 占位段（保留 `## Acceptance` 3 checkbox；`## 关键场景` 已有）。
- `from_issue.py`：补 `## Why` / `## What Changes`（In/Out Scope 基础分子） / `## Capabilities` / `## Impact` / `## Acceptance`（3 个 checkbox），并给正文加 `**主题**: <theme>`（来源：`--theme` 或 roadmap 首个主题）；保留原有「上游 Issue 原文」段。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_from_roadmap_template_contract.py tests/unit/test_from_issue_template_contract.py -q` +
`bats tests/integration/test_add_improve_from_roadmap.bats tests/integration/test_from_roadmap_naming.bats`
Expected: 全绿

- [x] **Step 5: Defer commit**

---

### Task 4: `phase0_approval.sh` 生成失败不留空目录

**Files:**
- Modify: `skills/rdd-builder/scripts/phase0_approval.sh`
- Test: `tests/integration/test_phase0_partial_artifact.py`（追加）

- [x] **Step 1: Write the failing test**

在 `tests/integration/test_phase0_partial_artifact.py` 追加：

```python
def test_generator_refusal_leaves_no_empty_change_dir(tmp_path: pathlib.Path) -> None:
    root = _make_project(tmp_path, "# probe\n\n## Why\n\nx\n")  # 缺 关键场景/范围/… ⇒ 生成器拒绝
    res = _run_phase0(root)
    assert res.returncode != 0, res.stdout + res.stderr
    assert not (root / "openspec" / "changes" / "probe").exists()
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/integration/test_phase0_partial_artifact.py -q`
Expected: FAIL（目录仍存在，空）

- [x] **Step 3: Write minimal implementation**

`phase0_approval.sh`：生成流程改为「先在 `mktemp -d` 里写/校验 proposal（+ delta），全部成功后再 `mkdir -p` 目标目录并移动」；或跟踪 `created_dir=1` 并 `trap`/失败分支 `rm -rf`。不改变正常路径行为。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/integration/test_phase0_partial_artifact.py -q`
Expected: PASS

- [x] **Step 5: Defer commit**

---

### Task 5: doctor category `improvement-generator-input`（advisory 巡检面）

**Files:**
- Create: `skills/rdd-doctor/scripts/checks/improvement_generator_input_check.py`
- Modify: `skills/rdd-doctor/scripts/doctor_main.py`（`_CHECKERS` + `_GATES["advisory"]`）
- Modify: `skills/rdd-doctor/SKILL.md`（usage 行 + 概览表）
- Test: `tests/unit/test_doctor_improvement_generator_input.py`（新建）
- Test: `tests/integration/test_rdd_doctor.bats` / `test_doctor_layout.bats` / `test_rdd_doctor_skills_md_sync.bats`（适配）

- [x] **Step 1: Write the failing test**

```python
def test_reports_missing_generator_input_fixture(tmp_path):
    # 合成夹具：一份缺 `## 关键场景` 的 improvement ⇒ 必须报（不自证）
    ...
    findings = run(project_root=tmp_path)
    warn = [f for f in findings if f.severity == Severity.WARNING]
    assert len(warn) >= 1
    assert "scenarios" in warn[0].snippet or "关键场景" in warn[0].snippet


def test_no_improvements_dir_returns_no_findings(tmp_path):
    assert run(project_root=tmp_path) == []


def test_registered_in_advisory_gate_not_structural():
    from doctor_main import _CHECKERS, _GATES
    assert "improvement-generator-input" in _CHECKERS
    assert "improvement-generator-input" in _GATES["advisory"]["categories"]
    assert "improvement-generator-input" not in _GATES["structural"]["categories"]
    assert _GATES["advisory"]["blocking"] is False
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_doctor_improvement_generator_input.py -q`
Expected: FAIL（checker 未实现 / 未注册）

- [x] **Step 3: Write minimal implementation**

新建 `skills/rdd-doctor/scripts/checks/improvement_generator_input_check.py`：

```python
"""Cat: improvement-generator-input — 缺生成器输入段的 improvement（advisory）。"""
from doctor_render import Finding, Severity
from _lib.improvement_section_contract import GENERATOR_INPUT_CANDIDATES


def run(project_root=None):
    # 扫 .rddf/improvements/*.md；按 GENERATOR_INPUT_CANDIDATES 逐段检查标题存在且正文非空
    # 每份缺段稿一条 Finding（snippet 列缺段名）；无目录 ⇒ []
    # 摘要：每条 Finding.snippet 可含「缺段: scenarios, scope」；确认时点用日期字符串
```

`doctor_main.py`：`_CHECKERS["improvement-generator-input"] = "checks.improvement_generator_input_check.run"`；
`_GATES["advisory"]["categories"]` 加入它（`blocking` 仍 False）。
`skills/rdd-doctor/SKILL.md`：usage 行补 `--category improvement-generator-input`；概览表加一行。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_doctor_improvement_generator_input.py -q` +
`bats tests/integration/test_rdd_doctor.bats tests/integration/test_doctor_layout.bats tests/integration/test_rdd_doctor_skills_md_sync.bats`
Expected: 全绿

- [x] **Step 5: Defer commit**

---

### Task 6: `add-improve` 待审池缺段提醒（只提示不写盘）

**Files:**
- Create: `skills/add-improve/scripts/check_pending_drafts.py`
- Modify: `skills/add-improve/SKILL.md`（Phase 2 提醒步骤）
- Test: `tests/unit/test_add_improve_pending_draft_check.py`（新建）

- [x] **Step 1: Write the failing test**

```python
def test_pending_pool_missing_section_is_reported(tmp_path):
    ...  # 构造 .rddf/improvements/foo.md（缺关键场景）+ improvement-suggestions.md 待审行
    out = run(...)
    assert "关键场景" in out or "scenarios" in out
    # 不写任何文件
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    run(...)
    assert before == {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_add_improve_pending_draft_check.py -q`
Expected: FAIL

- [x] **Step 3: Write minimal implementation**

新增脚本：读 `improvement-suggestions.md` 表格状态列 `待审` 的行（链接取 `<name>.md`）→ 对每份读 `.rddf/improvements/<name>.md` → 按单一真源检查 5 段 → 输出「缺段 + 稿名 + 可接受标题」；**只读不写**；退出码 0（提示型）。
`skills/add-improve/SKILL.md`：Phase 2/3 加一句「新建后/待审池提醒：运行 `python3 skills/add-improve/scripts/check_pending_drafts.py --project-root .`」。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_add_improve_pending_draft_check.py -q`
Expected: PASS

- [x] **Step 5: Defer commit**

---

### Task 7: 文档同步 + corpus 快照「拒绝集」

**Files:**
- Modify: `skills/add-improve/SKILL.md`（`7 段` 口径含 `关键场景`）
- Modify: `skills/rdd-workflow-brainstorm/SKILL.md:33`（「固定 5 段」口径同步）
- Modify: `tests/fixtures/refresh_proposals_corpus_snapshot.py` + `tests/fixtures/proposals_corpus_snapshot.json`
- Modify: `tests/unit/test_generate_full_proposal_corpus.py`

- [x] **Step 1: Write the failing test**

在 `test_generate_full_proposal_corpus.py`：对每份 improvement 生成时 `try/except MissingGeneratorInputError`；快照 `items[name]` 允许 `{"labels": ..., "expected": "refused"}`（无 `sha256`）——断言：被拒绝的稿在快照里 `expected == "refused"` 且生成器实际拒绝；未被拒绝的仍比 sha。

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q`
Expected: FAIL（拒绝集字段未实现 / 快照未刷新）

- [x] **Step 3: Write minimal implementation**

- `refresh_proposals_corpus_snapshot.py`：遇 `MissingGeneratorInputError` 记 `{"labels": ..., "expected": "refused"}`（不记 sha256）；
- 刷新快照（`python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`）；
- 文档口径：
  - `skills/add-improve/SKILL.md` 的 7 段清单加 `关键场景`／窗口文案一致；
  - `skills/rdd-workflow-brainstorm/SKILL.md:33` 的「固定 5 段」同步为含 `关键场景` 的契约；
  - `pre_create_brainstorm_check.sh` 注释头口径一致；
  - `rdd-doctor/SKILL.md` usage/概览表（Task 5 已含）。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q`
Expected: PASS

- [x] **Step 5: Defer commit**

---

### Task 8: 收口门（AC-12 零改写 + 全绿）

**Files:**（无生产改动；收尾验证）

- [x] **Step 1: AC-12 零改写断言**

Run: `git diff --name-status <base>...HEAD -- .rddf/improvements`
Expected: 无既有 improvement 的 `M`/`D` 行（本提案自身除外；`proposals_corpus_snapshot.json` 的刷新允许）。

- [x] **Step 2: 全门**

Run: `./test.sh --gates` + `./test.sh --quick` + `./test.sh --full --regression`
Expected: 全绿 / 仅 KNOWN_FAILURES 基线已知失败。

- [x] **Step 3: 记录**

验收报告 `.rddf/reviews/fix-improvement-generator-input-completeness-verify.md` 逐条 AC 给工具证据。

- [x] **Step 4: Defer commit**

---

## Acceptance 覆盖对照

| AC | Task |
|---|---|
| AC-1（缺段拒绝 + 两类文案 + exit 1 + 不产 proposal；范围 0 条目仍 verbatim） | Task 1 |
| AC-2（双契约稿 ⇒ 5 段非空 + Acceptance ≥3 checkbox） | Task 1 + Task 3 |
| AC-3（单一真源 + 三向一致漂移断言） | Task 1 + Task 2 + Task 5 |
| AC-4（跨契约两条断言：缺关键场景 ⇒ gate exit 1；过 gate ⇒ 生成器 5 段非空） | Task 2 |
| AC-5（模板双契约单测） | Task 3 |
| AC-6（doctor category：分段计数 + 名单 + 确认时点；每份一条；无目录 0 finding） | Task 5 |
| AC-7（巡检面不自证；WARNING + advisory 注册；structural 不含它） | Task 5 |
| AC-8（`theme_matches` 不变；增补在 Check 1；Why/What Changes 双计保持） | Task 2 |
| AC-9（文档口径同步 + 3 个 doctor bats 适配） | Task 5 + Task 7 + Task 2 |
| AC-10（测试面迁移 40 处 + 3 bats + partial artifact；快照拒绝集 + 刷新） | Task 1 + Task 7 + Task 4 |
| AC-11（P0 失败不留空目录） | Task 4 |
| AC-12（`.rddf/improvements/` 无既有稿件 M/D） | Task 8 |
| AC-13（add-improve 待审池提醒可 grep + 不写盘） | Task 6 |
| AC-14（`**delta**` / `**语义要求**` 过 doctor improvement-delta-carrier，0 CRITICAL） | 约束既有（实现中不得破坏；Task 8 复核 `rddf doctor --category improvement-delta-carrier`） |
