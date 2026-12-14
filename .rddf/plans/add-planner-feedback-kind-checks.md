# add-planner-feedback-kind-checks Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 `compute_planner_feedback()` 真正产出词表内另外 3 种 kind —— `roadmap_staleness`（排期指向不存在的主题）、`coverage_gap`（主题空转）、`adr_drift`（arch-handoff 与 ADR 目录漂移，按方向分 warning / critical）。

**Architecture:** 三个检测器并列在既有 `unmapped_proposal` 分支旁，**只读**三份既有数据源 —— Phase Skeleton（`_lib/populate_lib._parse_main_doc_phase_skeleton`，给 Theme + Status）、合法 project_id 集合（`_lib/planner_attach.list_valid_projects` = skeleton Theme ∪ fragment `主题`）、ADR 目录（`_lib/adr_catalog.scan_adr_catalog`，pattern 走 `_resolve_adr_pattern_for_caller` 4 步链）。另需新读 `.planner-state.json::active_projects`。id 一律**数值比较**、`ADR-0000` 排除。**不扩** `VALID_KINDS`（三个 kind 已在词表内）。

**Tech Stack:** Python 3.12（stdlib）、pytest。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/planner_feedback.py` | 改 1 处：`compute_planner_feedback()` 增加三个检测器；新增私有 helper `_current_active_projects()` / `_theme_equivalence_classes()` / `_normalize_adr_id()` |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_planner_feedback_kind_checks.py` | **新建** —— 三个 kind 的判别力 + 哨兵 + 等价类 + 数值归一 + 模板排除 + id 稳定（AC-1…AC-9） |

---

### Task 1: 数据源 —— active_projects / Phase Skeleton / 合法集合

**Files:**
- Modify: `_lib/planner_feedback.py`（新增私有 helper）
- Create: `tests/unit/test_planner_feedback_kind_checks.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_planner_feedback_kind_checks.py
"""Tests for the three new planner-feedback kinds (AC-1..AC-9)."""
from __future__ import annotations

import json
from pathlib import Path

from _lib.planner_feedback import compute_planner_feedback


SKELETON = """# Roadmap

## Phase Skeleton
| Phase | Theme | Status | Started | Done |
|-------|-------|--------|---------|------|
| phase-3 | 流程定制层 | active | | |
| phase-4 | 多方对称 + 回归 (P1-P3, 后续) | active | | |
"""


def _project(tmp_path: Path, *, skeleton: str = SKELETON, fragment_themes: list[str] | None = None,
             active: list[dict] | None = None) -> Path:
    root = tmp_path
    (root / ".rddf" / "roadmap").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "state").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "improvements").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "roadmap.md").write_text(skeleton, encoding="utf-8")
    if fragment_themes is not None:
        frag = root / ".rddf" / "roadmap" / "phases"
        frag.mkdir(parents=True, exist_ok=True)
        (frag / "phase-4.md").write_text(
            "---\nid: phase-4\nkind: phase\nstatus: active\n"
            f"主题: [{', '.join(fragment_themes)}]\n---\n",
            encoding="utf-8",
        )
    (root / ".rddf" / "state" / ".planner-state.json").write_text(json.dumps({
        "current_sprint": "sprint-2026-12",
        "state_revision": 1,
        "active_projects": active or [],
        "unmapped_proposals": [],
    }), encoding="utf-8")
    return root


def _kinds(data: dict) -> set:
    return {e["kind"] for e in data["feedbacks"]}


def test_no_roadmap_produces_no_roadmap_kinds(tmp_path):
    """AC-4 哨兵：没有 roadmap ⇒ 两类 roadmap kind 都不产出（否则全部 active_projects 被判悬空）。"""
    root = tmp_path / "bare"
    (root / ".rddf" / "state").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "improvements").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "state" / ".planner-state.json").write_text(json.dumps({
        "state_revision": 1,
        "active_projects": [{"project_id": "任意主题", "phase": "phase-1", "proposal": "x"}],
        "unmapped_proposals": [],
    }), encoding="utf-8")
    data = compute_planner_feedback(str(root))
    assert "roadmap_staleness" not in _kinds(data)
    assert "coverage_gap" not in _kinds(data)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_kind_checks.py -v`
Expected: 该用例当前**通过**（检测器还不存在 ⇒ 两种 kind 都不产出）—— 本步是**基线确认**；真正的失败点在 Task 2。

- [ ] **Step 3: Write minimal implementation**

在 `_lib/planner_feedback.py` 新增：

```python
def _current_active_projects(state_root: str) -> List[Dict[str, Any]]:
    """Read `.planner-state.json::active_projects` (empty list when absent)."""
    path = os.path.join(state_root, ".rddf", "state", ".planner-state.json")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return []
    projects = data.get("active_projects") or []
    return [p for p in projects if isinstance(p, dict)]


def _theme_equivalence_classes(project_root: str) -> Dict[str, List[str]]:
    """Map phase_id → the set of theme spellings that refer to it.

    The Phase Skeleton writes one spelling, the phase fragment may write
    another (`phase-4.md`: 多方对称与回归 vs 多方对称 + 回归 (P1-P3, 后续)).
    Both are legal project_ids (`planner_attach.list_valid_projects`), so a
    detector that compares strings would report a false "dangling theme".
    """
    classes: Dict[str, List[str]] = {}
    for rec in _parse_phase_skeleton(project_root):
        classes.setdefault(rec.phase_id, []).append(rec.theme)
    for phase_id, themes in _fragment_themes_by_phase(project_root).items():
        bucket = classes.setdefault(phase_id, [])
        for t in themes:
            if t not in bucket:
                bucket.append(t)
    return classes
```

（`_parse_phase_skeleton` / `_fragment_themes_by_phase` 是对 `populate_lib._parse_main_doc_phase_skeleton` 与 fragment `主题` 的薄封装；**不新写解析逻辑**，只做归组。）

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_planner_feedback_kind_checks.py -v`
Expected: passed。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 2: `roadmap_staleness` 检测器

**Files:**
- Modify: `_lib/planner_feedback.py`（`compute_planner_feedback`）
- Modify: `tests/unit/test_planner_feedback_kind_checks.py`

- [ ] **Step 1: Write the failing test**

```python
def test_dangling_theme_is_reported(tmp_path):
    root = _project(tmp_path, active=[
        {"project_id": "不存在的��题", "phase": "phase-3", "proposal": "demo"},
    ])
    data = compute_planner_feedback(str(root))
    stale = [e for e in data["feedbacks"] if e["kind"] == "roadmap_staleness"]
    assert len(stale) == 1
    assert "不存在的��题" in stale[0]["message"]
    assert stale[0]["severity"] == "warning"


def test_legal_alias_theme_is_not_reported(tmp_path):
    """AC-6：fragment 别名（多方对称与回归）是合法 project_id ⇒ 不得报悬空。"""
    root = _project(tmp_path, fragment_themes=["多方对称与回归", "多方对称 + 回归 (P1-P3, 后续)"],
                    active=[{"project_id": "多方对称与回归", "phase": "phase-4", "proposal": "demo"}])
    data = compute_planner_feedback(str(root))
    assert "roadmap_staleness" not in _kinds(data)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_kind_checks.py -v`
Expected: FAIL —— `roadmap_staleness` 尚未产出。

- [ ] **Step 3: Write minimal implementation**

在 `compute_planner_feedback()` 的 `unmapped_proposal` 分支之后追加：

```python
    # --- roadmap_staleness: an active project points at a theme that does not exist ---
    valid_projects = _valid_project_ids(project_root)
    dangling: Dict[str, List[str]] = {}
    for proj in _current_active_projects(state_root):
        pid = proj.get("project_id") or ""
        if pid and pid not in valid_projects:
            dangling.setdefault(pid, []).append(proj.get("proposal") or "?")
    for pid, proposals in sorted(dangling.items()):
        fingerprint = compute_fingerprint(
            kind="roadmap_staleness", proposal=proposals[0], theme=pid,
            related_adr_ids=[], reason="dangling_project_theme",
        )
        feedback_id = f"pf-{date_prefix}-{counter:03d}"
        counter += 1
        new_feedbacks.append(FeedbackEntry(
            feedback_id=feedback_id, kind="roadmap_staleness", severity="warning",
            status="open", fingerprint=fingerprint, proposal=proposals[0], theme=pid,
            related_adr_ids=[],
            message=(f"{len(proposals)} active project(s) reference the unknown theme "
                     f"'{pid}': {', '.join(sorted(proposals))}"),
            suggested_action=("attach the projects to an existing theme, or add that theme "
                              "to the Phase Skeleton / phase fragment"),
            created_at=now_iso, last_seen_at=now_iso,
            acknowledged_at=None, resolved_at=None, resolved_by=None,
            dismissed_at=None, dismissed_by=None,
            computed_from={"state_revision": state_rev, "arch_handoff_revision": arch_handoff_rev,
                           "codebase_commit": codebase_commit, "adr_fingerprint": adr_fp},
        ))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_planner_feedback_kind_checks.py -v`
Expected: passed。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 3: `coverage_gap` 检测器（主题等价类）

**Files:**
- Modify: `_lib/planner_feedback.py`
- Modify: `tests/unit/test_planner_feedback_kind_checks.py`

- [ ] **Step 1: Write the failing test**

```python
def test_empty_theme_is_reported_as_info(tmp_path):
    root = _project(tmp_path, active=[
        {"project_id": "流程定制层", "phase": "phase-3", "proposal": "demo"},
    ])
    data = compute_planner_feedback(str(root))
    gaps = [e for e in data["feedbacks"] if e["kind"] == "coverage_gap"]
    assert len(gaps) == 1
    assert gaps[0]["severity"] == "info"
    assert "多方对称 + 回归 (P1-P3, 后续)" in gaps[0]["theme"]


def test_attaching_to_fragment_alias_clears_the_gap(tmp_path):
    """AC-5：attach 到 fragment 别名 ⇒ skeleton 主题不得再报空转。"""
    root = _project(tmp_path, fragment_themes=["提案生成阶段 — 自动跨仓分析"],
                    active=[{"project_id": "提案生成阶段 — 自动跨仓分析", "phase": "phase-1", "proposal": "demo"}])
    data = compute_planner_feedback(str(root))
    gaps = [e for e in data["feedbacks"] if e["kind"] == "coverage_gap"]
    assert not any("提案生成阶段" in g["theme"] for g in gaps)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_kind_checks.py -v`
Expected: FAIL —— `coverage_gap` 尚未产出。

- [ ] **Step 3: Write minimal implementation**

追加（等价类按 `phase_id` 归组，一个 phase 的任一拼写有 active 提案 ⇒ 整组不算空转）：

```python
    # --- coverage_gap: an active theme has no project at all ---
    classes = _theme_equivalence_classes(project_root)
    active_themes = {p.get("project_id") or "" for p in _current_active_projects(state_root)}
    covered = set()
    for _phase_id, themes in classes.items():
        if any(t in active_themes for t in themes):
            covered.update(themes)
    for rec in _parse_phase_skeleton(project_root):
        if rec.status != "active":
            continue
        if rec.theme in covered:
            continue
        fingerprint = compute_fingerprint(
            kind="coverage_gap", proposal=rec.theme, theme=rec.theme,
            related_adr_ids=[], reason="theme_without_project",
        )
        feedback_id = f"pf-{date_prefix}-{counter:03d}"
        counter += 1
        new_feedbacks.append(FeedbackEntry(
            feedback_id=feedback_id, kind="coverage_gap", severity="info", status="open",
            fingerprint=fingerprint, proposal=rec.theme, theme=rec.theme, related_adr_ids=[],
            message=f"theme '{rec.theme}' ({rec.phase_id}) has no active project",
            suggested_action=("attach a proposal to this theme; if it is not planned, "
                              "annotate it on the roadmap (Status vocabulary TBD)"),
            created_at=now_iso, last_seen_at=now_iso,
            acknowledged_at=None, resolved_at=None, resolved_by=None,
            dismissed_at=None, dismissed_by=None,
            computed_from={"state_revision": state_rev, "arch_handoff_revision": arch_handoff_rev,
                           "codebase_commit": codebase_commit, "adr_fingerprint": adr_fp},
        ))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_planner_feedback_kind_checks.py -v`
Expected: passed。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 4: `adr_drift` 检测器（两方向 + 记录集 + 排除模板 + 数值比较）

**Files:**
- Modify: `_lib/planner_feedback.py`
- Modify: `tests/unit/test_planner_feedback_kind_checks.py`

- [ ] **Step 1: Write the failing test**

```python
def _handoff(tmp_path: Path, *, completed=(), pending=()) -> Path:
    path = tmp_path / ".rddf" / "state" / ".arch-handoff.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "adr_dir": "docs/adr", "adr_pattern": "ADR-*.md",
        "completed_adr_ids": list(completed), "pending_adr_ids": list(pending),
        "adr_count": len(completed) + len(pending),
    }), encoding="utf-8")
    return path


def _adr(tmp_path: Path, *ids: str) -> None:
    d = tmp_path / "docs" / "adr"
    d.mkdir(parents=True, exist_ok=True)
    for i in ids:
        (d / f"ADR-{i}-x.md").write_text("# ADR\n", encoding="utf-8")


def test_handoff_referencing_missing_adr_is_critical(tmp_path):
    root = _project(tmp_path)
    _adr(root, "0001", "0002")
    _handoff(root, completed=["0001", "9999"])
    data = compute_planner_feedback(str(root))
    drift = [e for e in data["feedbacks"] if e["kind"] == "adr_drift"]
    assert len(drift) == 1
    assert drift[0]["severity"] == "critical"
    assert "9999" in drift[0]["message"]


def test_disk_ahead_of_handoff_is_warning(tmp_path):
    root = _project(tmp_path)
    _adr(root, "0001", "0002", "0003")
    _handoff(root, completed=["0001"])
    data = compute_planner_feedback(str(root))
    drift = [e for e in data["feedbacks"] if e["kind"] == "adr_drift"]
    assert len(drift) == 1
    assert drift[0]["severity"] == "warning"
    assert "ADR-0000" not in drift[0]["message"]


def test_pending_ids_count_as_recorded(tmp_path):
    """AC-3：pending 的 id 在磁盘存在 ⇒ 不得报 critical。"""
    root = _project(tmp_path)
    _adr(root, "0001", "0030")
    _handoff(root, completed=["0001"], pending=["0030"])
    data = compute_planner_feedback(str(root))
    assert not [e for e in data["feedbacks"] if e["kind"] == "adr_drift" and e["severity"] == "critical"]


def test_template_adr_is_excluded(tmp_path):
    """AC-2：`ADR-0000` 是模板 ⇒ 不得计入差额。"""
    root = _project(tmp_path)
    _adr(root, "0000", "0001")
    _handoff(root, completed=["0001"])
    data = compute_planner_feedback(str(root))
    drift = [e for e in data["feedbacks"] if e["kind"] == "adr_drift"]
    assert len(drift) == 1
    assert drift[0]["severity"] == "warning"


def test_three_digit_adr_ids_do_not_produce_false_positives(tmp_path):
    """AC-2：3 位 ADR 仓 ⇒ 数值比较，不因 `%04d` 而报假缺失。"""
    root = _project(tmp_path)
    _adr(root, "001")
    (root / ".rddf" / "project.yaml").write_text(
        "adr:\n  pattern: '^ADR-(\\d{3})-.*\\.md$'\n", encoding="utf-8")
    _handoff(root, completed=["001"])
    data = compute_planner_feedback(str(root))
    assert not [e for e in data["feedbacks"] if e["kind"] == "adr_drift"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_kind_checks.py -v`
Expected: FAIL —— `adr_drift` 尚未产出。

- [ ] **Step 3: Write minimal implementation**

追加（**不得**用 handoff 的 `adr_pattern`（glob）当 regex 用）：

```python
    # --- adr_drift: the arch handoff and the ADR directory disagree ---
    handoff = _read_arch_handoff(state_root)
    if handoff and handoff.get("completed_adr_ids") is not None:
        recorded = {i for i in (handoff.get("completed_adr_ids") or []) + (handoff.get("pending_adr_ids") or [])}
        pattern = _resolve_adr_pattern_for_caller(project_root)
        catalog = scan_adr_catalog(project_root, adr_dir=handoff.get("adr_dir") or "docs/adr",
                                   adr_pattern=pattern)
        on_disk = {_normalize_adr_id(m.adr_id) for m in catalog.values()}
        on_disk.discard("ADR-0000")  # 模板
        recorded_norm = {_normalize_adr_id(i) for i in recorded}
        missing = sorted(recorded_norm - on_disk)
        extra = sorted(on_disk - recorded_norm)
        if missing:
            ... severity="critical", message=f"handoff references {len(missing)} ADR(s) not on disk: {', '.join(missing[:10])}"
        elif extra:
            ... severity="warning", message=f"{len(extra)} ADR(s) on disk are not recorded in the handoff (handoff generated at {handoff.get('arch_complete_at')})"
```

`_normalize_adr_id`：

```python
def _normalize_adr_id(raw: str) -> str:
    """Normalize an ADR id to `ADR-<digits>` — numeric compare, no zero padding.

    The repo has 4-digit ADRs; ChipForge uses 3-digit (ADR-0023 in
    `adr_catalog` docstring) ⇒ `%04d` would fabricate a mismatch.
    """
    digits = re.sub(r"\D", "", raw or "")
    return f"ADR-{digits}" if digits else (raw or "")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_planner_feedback_kind_checks.py -v`
Expected: passed。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 5: computed_from / stale 与 id 稳定

**Files:**
- Modify: `tests/unit/test_planner_feedback_kind_checks.py`

- [ ] **Step 1: Write the failing test**

```python
def test_new_entries_carry_computed_from_and_are_not_stale(tmp_path):
    """AC-7：新条目必须带版本三元组 ⇒ 第二次 compute 后 stale 仍为 false。"""
    root = _project(tmp_path, active=[{"project_id": "不存在的��题", "phase": "phase-3", "proposal": "demo"}])
    first = compute_planner_feedback(str(root))
    second = compute_planner_feedback(str(root))
    for e in second["feedbacks"]:
        if e["kind"] in ("roadmap_staleness", "coverage_gap", "adr_drift"):
            assert set(e["computed_from"]) >= {"state_revision", "arch_handoff_revision"}
            assert e["stale"] is False


def test_feedback_ids_are_stable_across_computes(tmp_path):
    """AC-8：连续两次 compute 的 id 集合相同（新 detector 不得扰动 id 分配）。"""
    root = _project(tmp_path, active=[{"project_id": "不存在的��题", "phase": "phase-3", "proposal": "demo"}])
    first = compute_planner_feedback(str(root))
    second = compute_planner_feedback(str(root))
    assert {e["feedback_id"] for e in first["feedbacks"]} == {e["feedback_id"] for e in second["feedbacks"]}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_kind_checks.py -v`
Expected: 本步在实现到位后**通过**（AC-7 / AC-8 是守护型断言；若实现缺 `computed_from` 三元组则红）。

- [ ] **Step 3: Write minimal implementation**

无需新代码 —— 新条目已在 Task 2/3/4 的构造里带齐 `computed_from` 三元组；本步确认。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_planner_feedback_kind_checks.py -v`
Expected: passed。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 6: 既有检测不回归 + 全量回归

**Files:**
- Modify: `tests/unit/test_planner_feedback_kind_checks.py`

- [ ] **Step 1: Write the failing test**

```python
def test_unmapped_proposal_detection_is_unchanged(tmp_path):
    """AC-9：既有 unmapped_proposal 的判定与计数不受影响。"""
    root = tmp_path / "imp"
    (root / ".rddf" / "improvements").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "state").mkdir(parents=True, exist_ok=True)
    (root / ".rddf" / "improvements" / "no-theme.md").write_text(
        "---\n优先级: P1\n---\n# x\n", encoding="utf-8")
    data = compute_planner_feedback(str(root))
    unmapped = [e for e in data["feedbacks"] if e["kind"] == "unmapped_proposal"]
    assert len(unmapped) == 1
    assert unmapped[0]["severity"] == "critical"  # P1 ⇒ critical
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_kind_checks.py -v`
Expected: passed（既有行为本就不变；本步是**回归确认**）。

- [ ] **Step 3: Write minimal implementation**

无需新代码 —— 确认既有分支未被触碰。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/ -q`
Expected: 全绿（当前基线 4068 passed / 3 skipped）。

Run: `./test.sh --gates`
Expected: 全绿。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更在 archive 阶段统一提交。
