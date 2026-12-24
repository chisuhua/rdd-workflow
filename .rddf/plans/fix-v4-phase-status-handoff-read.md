# fix-v4-phase-status-handoff-read Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use skill_use("execute") to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 `rddf dashboard` / `rddf monitor` 的**阶段面板**在 v4 项目里读 `.planner-handoff.json`（不再只看已不存在的 v3 `.plan-handoff.json`），并让**ADR 计数**由磁盘派生（`_lib/adr_catalog.discover_adr_files`）而不是读 `.arch-handoff.json` 的陈旧 `adr_count` 快照；`rddf validate` 的清单补 `.planner-handoff.json`。

**Architecture:** 在 `_lib/state_reader.py` 新增**唯一**的「有效阶段 handoff」访问器 `read_effective_stage_handoff(project_root) -> tuple[Optional[dict], str]`（`kind ∈ {v4, v3, corrupt, none}`，corrupt **不**回退 v3）；三个消费方（dashboard / monitor / validate）统一走它；ADR 计数统一调用 `_lib/adr_catalog.discover_adr_files(project_root)` 的返回长度。**不新增读取层、不自写 glob、不补写 v3 文件**。

**Tech Stack:** Python 3.11+ stdlib only。无新依赖。

**Boundary contract (ADR-0025 / ADR-0057):**
- 「v4 优先 / v3 回退 / corrupt 显式」的选择**只**在 `_lib/state_reader.py::read_effective_stage_handoff` 一处实现（不得在消费方各写一份）；
- ADR 文件发现的唯一实现是 `_lib/adr_catalog.py::discover_adr_files`（ADR-0057）—— 面板**不得**自写 `glob("ADR-*.md")`；
- 不改 handoff **写入侧**（属 change `fix-planner-handoff-objective-drift`）、不改 `rddf guide` 推荐阶梯（属 `fix-v4-recommender-ladder-routing` 已归档）、不改 `rddf validate` 的退出码语义（恒 0）、不动治理面（`~/.config/opencode/**`）；
- **不补写** `.rddf/state/.plan-handoff.json`（不制造第二份真源）；
- `planner_complete_at` 是**事件时间**：原样展示，不得刷新成 now。

**Plan verification:**
- TDD：每个 Task 先写失败测试 → 跑（红）→ 实现 → 跑（绿）；
- 变异验证（AC-9）：① 把访问器改回只读 v3 ⇒ AC-1 必红；② 把 ADR 计数改回读 `adr_count` ⇒ AC-3 必红；命令与输出写入 `.rddf/reviews/fix-v4-phase-status-handoff-read-verify.md`；
- 收口：`python3 -m pytest tests/unit/ -q` 绿 + `./test.sh --gates` 绿；
- 语料快照：**本批 4 个 change 由最后归档的那个统一刷新**（本 change 不单独刷新）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/state_reader.py` | 新增 `_read_state_json_kind`（区分 missing / corrupt）+ `read_effective_stage_handoff(project_root) -> (data, kind)`（唯一的选择实现） |
| `_lib/dashboard/__init__.py` | `collect()`：Plan 段改走 `read_effective_stage_handoff`（v4/v3/corrupt）；`ArchInfo.adr_count` 改由 `discover_adr_files` 派生；`PlanInfo` 加 `plan_corrupt: bool` |
| `_lib/dashboard/renderer.py` | terminal / plain 两种模式的 Plan/Ship 行加 corrupt 显式态（不显示 `not started` / `Ship waiting on plan`） |
| `_lib/cli/monitor_cmd.py` | Phase Status 改走 `read_effective_stage_handoff`（v4 打印 `plan done (<planner_complete_at>)`、corrupt 打印 `⚠️ plan handoff 损坏`）；ADR 计数改 `discover_adr_files` |
| `_lib/cli/validate_cmd.py` | `state_files` 清单补 `.planner-handoff.json`（v3 项保留） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_state_reader.py` | 访问器单测：v4 优先 / v3 回退 / v4 损坏不回退 / v3 损坏 / 都无 / 非 dict / 只读 |
| `tests/unit/test_dashboard_phase_handoff.py`（新） | dashboard 端到端 fixture：AC-1 双渲染模式 + json、AC-3 dashboard ADR 派生、AC-4 v4 优先 + corrupt、AC-5 v3 回归 + `awaiting_builder` 兜底、AC-6 老 v1.0 handoff |
| `tests/unit/test_monitor_phase_status.py`（新） | monitor Phase Status（AC-2 / AC-3 monitor / corrupt）+ validate 清单（AC-8） |
| `tests/unit/test_stage_handoff_single_criterion.py`（新） | AC-7 单一判据守卫（按文件限定，AST 定位） |

### Documentation / Verification

| File | Responsibility |
|---|---|
| `.rddf/reviews/fix-v4-phase-status-handoff-read-verify.md` | 验收报告：AC 逐条工具证据 + 变异验证记录（命令 / 前后输出 / 可复现步骤） |

---

### Task 1: `read_effective_stage_handoff` 访问器（唯一选择实现）

**Files:**
- Modify: `_lib/state_reader.py`（在 `read_planner_handoff` 之后新增，约 `:143` 后）
- Test: `tests/unit/test_state_reader.py`

- [x] **Step 1: Write the failing test** — 在 `tests/unit/test_state_reader.py` 新增（`project_root` fixture 已有 `.rddf/state/`）：

```python
def _write_json(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_effective_stage_handoff_v4_wins_over_v3(project_root, state_dir):
    _write_json(os.path.join(state_dir, ".planner-handoff.json"),
                {"schema": "planner-handoff-v1", "planner_complete_at": "2026-12-22T16:55:34Z"})
    _write_json(os.path.join(state_dir, ".plan-handoff.json"),
                {"plan_complete_at": "2020-01-01T00:00:00Z", "active_changes": 1})
    data, kind = state_reader.read_effective_stage_handoff(project_root)
    assert kind == "v4"
    assert data["planner_complete_at"] == "2026-12-22T16:55:34Z"


def test_effective_stage_handoff_v3_fallback(project_root, state_dir):
    _write_json(os.path.join(state_dir, ".plan-handoff.json"),
                {"plan_complete_at": "2020-01-01T00:00:00Z", "active_changes": 1})
    data, kind = state_reader.read_effective_stage_handoff(project_root)
    assert kind == "v3"
    assert data["active_changes"] == 1


def test_effective_stage_handoff_v4_corrupt_does_not_fall_back(project_root, state_dir):
    with open(os.path.join(state_dir, ".planner-handoff.json"), "w", encoding="utf-8") as f:
        f.write("{not json")
    _write_json(os.path.join(state_dir, ".plan-handoff.json"), {"active_changes": 1})
    assert state_reader.read_effective_stage_handoff(project_root) == (None, "corrupt")


def test_effective_stage_handoff_v3_corrupt(project_root, state_dir):
    with open(os.path.join(state_dir, ".plan-handoff.json"), "w", encoding="utf-8") as f:
        f.write("{not json")
    assert state_reader.read_effective_stage_handoff(project_root) == (None, "corrupt")


def test_effective_stage_handoff_none(project_root):
    assert state_reader.read_effective_stage_handoff(project_root) == (None, "none")


def test_effective_stage_handoff_non_dict_is_corrupt(project_root, state_dir):
    with open(os.path.join(state_dir, ".planner-handoff.json"), "w", encoding="utf-8") as f:
        f.write("[1, 2, 3]")
    assert state_reader.read_effective_stage_handoff(project_root) == (None, "corrupt")


def test_effective_stage_handoff_is_read_only(project_root, state_dir):
    _write_json(os.path.join(state_dir, ".planner-handoff.json"), {"planner_complete_at": "t"})
    before = sorted(os.listdir(state_dir))
    state_reader.read_effective_stage_handoff(project_root)
    assert sorted(os.listdir(state_dir)) == before
```

- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_state_reader.py -q -k effective_stage_handoff` ⇒ 预期 `AttributeError: module ... has no attribute 'read_effective_stage_handoff'` → 红。
- [x] **Step 3: Write minimal implementation** — `_lib/state_reader.py` 在 `read_planner_handoff` 之后新增：

```python
def _read_state_json_kind(path: str) -> tuple[Optional[dict], str]:
    """Read a state JSON file and classify it as ``ok`` / ``missing`` / ``corrupt``.

    Unlike the ``read_*`` helpers (which collapse missing and corrupt into
    ``None``), callers that must show "unknown" instead of "not started"
    need the distinction.
    """
    if not os.path.exists(path):
        return None, "missing"
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return None, "corrupt"
    if not isinstance(data, dict):
        return None, "corrupt"
    return data, "ok"


def read_effective_stage_handoff(project_root: str) -> tuple[Optional[dict], str]:
    """Effective stage handoff: v4 ``.planner-handoff.json`` first, v3 fallback.

    Returns ``(data, kind)`` with ``kind`` in ``{"v4", "v3", "corrupt", "none"}``.
    A corrupt v4 handoff does NOT fall back to v3 — the stage state is
    explicitly unknown (mirrors the recommender treating it as "planner not
    complete"; never silently switch sources).
    """
    v4_data, v4_kind = _read_state_json_kind(
        _state_path(project_root, ".planner-handoff.json")
    )
    if v4_kind == "ok":
        return v4_data, "v4"
    if v4_kind == "corrupt":
        return None, "corrupt"
    v3_data, v3_kind = _read_state_json_kind(_state_path(project_root, ".plan-handoff.json"))
    if v3_kind == "ok":
        return v3_data, "v3"
    if v3_kind == "corrupt":
        return None, "corrupt"
    return None, "none"
```

- [x] **Step 4: Run test to verify it passes** — 同一命令 ⇒ 7 tests PASS。
- [x] **Step 5: Defer commit** — 不逐 Task 提交；P2 完成后聚合 commit。

---

### Task 2: dashboard `collect()` 读有效阶段 handoff（v4 / v3 / corrupt）

**Files:**
- Modify: `_lib/dashboard/__init__.py`（`PlanInfo` 定义约 `:136-143`；import 块约 `:49-58`；collect Plan 段约 `:363-374`）
- Test: `tests/unit/test_dashboard_phase_handoff.py`（新文件）

- [x] **Step 1: Write the failing test** — 新文件 `tests/unit/test_dashboard_phase_handoff.py`（fixture 见下，后续 Task 3/4 复用同一文件）：

```python
"""Dashboard phase panel reads the effective (v4-first) stage handoff."""
from __future__ import annotations

import json
from pathlib import Path

from skills._lib.dashboard import collect
from skills._lib.dashboard.renderer import render


def _make_project(tmp_path: Path, *, planner_handoff=None, plan_handoff=None, arch_handoff=None):
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    for name, payload in (
        (".planner-handoff.json", planner_handoff),
        (".plan-handoff.json", plan_handoff),
        (".arch-handoff.json", arch_handoff),
    ):
        if payload is None:
            continue
        text = payload if isinstance(payload, str) else json.dumps(payload)
        (state / name).write_text(text, encoding="utf-8")
    return str(tmp_path)


V4_HANDOFF = {
    "schema": "planner-handoff-v1",
    "planner_complete_at": "2026-12-22T16:55:34.550706+00:00",
    "awaiting_builder": ["fix-a", "fix-b"],
}


def test_collect_v4_sets_event_time_and_awaiting_builder(tmp_path):
    root = _make_project(tmp_path, planner_handoff=V4_HANDOFF)
    data = collect(root)
    assert data.plan.plan_complete_at == "2026-12-22T16:55:34.550706+00:00"
    assert data.plan.active_changes == 2
    assert data.plan.committed_changes == ["fix-a", "fix-b"]
    assert data.plan.plan_corrupt is False


def test_collect_v4_awaiting_builder_missing_or_non_list(tmp_path):
    for payload in (
        {"planner_complete_at": "2026-12-22T16:55:34+00:00"},
        {"planner_complete_at": "2026-12-22T16:55:34+00:00", "awaiting_builder": "oops"},
    ):
        root = _make_project(tmp_path, planner_handoff=payload)
        data = collect(root)
        assert data.plan.active_changes == 0
        assert data.plan.committed_changes == []
        assert data.plan.plan_complete_at == "2026-12-22T16:55:34+00:00"


def test_collect_v3_fallback_unchanged(tmp_path):
    root = _make_project(tmp_path, plan_handoff={
        "plan_complete_at": "2020-01-01T00:00:00Z",
        "active_changes": 3,
        "committed_changes": ["old-a"],
    })
    data = collect(root)
    assert data.plan.plan_complete_at == "2020-01-01T00:00:00Z"
    assert data.plan.active_changes == 3
    assert data.plan.committed_changes == ["old-a"]


def test_collect_v4_corrupt_no_fallback_to_v3(tmp_path):
    root = _make_project(
        tmp_path,
        planner_handoff="{not json",
        plan_handoff={"plan_complete_at": "2020-01-01T00:00:00Z", "active_changes": 1},
    )
    data = collect(root)
    assert data.plan.plan_corrupt is True
    assert data.plan.plan_complete_at is None
    assert data.plan.active_changes is None
```

（`tmp_path` 在每个 `for` 迭代复用同一目录 —— `_make_project` 会用新内容覆盖同名文件，无残留问题。）
- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_dashboard_phase_handoff.py -q` ⇒ 预期 `AttributeError: 'PlanInfo' object has no attribute 'plan_corrupt'` / v4 断言失败 → 红。
- [x] **Step 3: Write minimal implementation** — `_lib/dashboard/__init__.py`：
  - import 块加 `read_effective_stage_handoff`（同 `from skills._lib.state_reader import (...)` 内）；
  - `PlanInfo` 加字段 `plan_corrupt: bool = False`（docstring 说明 v4 / v3 / corrupt 三态来源）；
  - `collect()` 的 Plan 段替换为：

```python
    # ---- Section 1 (cont.): Plan handoff ----
    try:
        plan_data, plan_kind = read_effective_stage_handoff(project_root)
    except Exception:
        plan_data, plan_kind = None, "none"
    if plan_kind == "v4":
        awaiting = plan_data.get("awaiting_builder")
        awaiting_list = awaiting if isinstance(awaiting, list) else []
        data.plan = PlanInfo(
            plan_complete_at=plan_data.get("planner_complete_at"),
            committed_changes=[str(x) for x in awaiting_list],
            active_changes=len(awaiting_list),
            ship_started_at=plan_data.get("ship_started_at"),
        )
    elif plan_kind == "v3":
        data.plan = PlanInfo(
            plan_complete_at=plan_data.get("plan_complete_at"),
            committed_changes=list(plan_data.get("committed_changes") or []),
            active_changes=plan_data.get("active_changes"),
            ship_started_at=plan_data.get("ship_started_at"),
        )
    elif plan_kind == "corrupt":
        data.plan = PlanInfo(plan_corrupt=True)
```

  - `ship_started_at` 在 v4 handoff 里不存在 ⇒ `.get()` 返回 `None`（与既有行为一致）。
- [x] **Step 4: Run test to verify it passes** — `python3 -m pytest tests/unit/test_dashboard_phase_handoff.py -q` ⇒ 全绿；再跑 `python3 -m pytest tests/unit/test_dashboard_renderer.py tests/unit/test_dashboard_*.py -q` ⇒ 无回归。
- [x] **Step 5: Defer commit**。

---

### Task 3: renderer 三模式（plain / terminal / json）对 v4 + corrupt 显式态

**Files:**
- Modify: `_lib/dashboard/renderer.py`（terminal `_section_workflow` 约 `:361-395`；plain `_p_section_workflow` 约 `:733-760`）
- Test: `tests/unit/test_dashboard_phase_handoff.py`

- [x] **Step 1: Write the failing test** — 追加到 `tests/unit/test_dashboard_phase_handoff.py`：

```python
def test_v4_plan_done_in_plain_and_terminal_and_json(tmp_path):
    root = _make_project(tmp_path, planner_handoff=V4_HANDOFF)
    data = collect(root)
    plain = render(data, mode="plain")
    # terminal 在非 tty 下会自动降级到 plain ⇒ 用 output_file 绕过 auto-degrade
    terminal = render(data, mode="terminal", output_file=str(tmp_path / "dash.txt"))
    assert "[$] Plan  done" in plain
    assert "2026-12-22T16:55:34.550706+00:00" in plain  # 事件时间原值
    assert "💼 Plan  done" in terminal
    for out in (plain, terminal):
        assert "not started" not in out
        assert "Ship waiting on plan" not in out
    j = json.loads(render(data, mode="json"))
    assert j["plan"]["plan_complete_at"] == "2026-12-22T16:55:34.550706+00:00"
    assert j["plan"]["active_changes"] == 2


def test_v4_corrupt_panels_say_unknown_not_started(tmp_path):
    root = _make_project(
        tmp_path,
        planner_handoff="{not json",
        plan_handoff={"plan_complete_at": "2020-01-01T00:00:00Z", "active_changes": 1},
    )
    data = collect(root)
    plain = render(data, mode="plain")
    terminal = render(data, mode="terminal", output_file=str(tmp_path / "dash.txt"))
    for out in (plain, terminal):
        assert "损坏" in out
        assert "not started" not in out
        assert "Ship waiting on plan" not in out
        assert "2020-01-01T00:00:00Z" not in out  # v3 未被消费
    assert "[!]" in plain         # plain corrupt 行前缀
    assert "⚠️" in terminal        # terminal corrupt 行前缀


def test_v4_old_handoff_without_complete_at_shows_not_started(tmp_path):
    """老 v1.0 handoff（无 planner_complete_at）⇒ 不假装完成。"""
    root = _make_project(tmp_path, planner_handoff={"schema": "planner-handoff-v1", "proposals_ready": []})
    data = collect(root)
    assert data.plan.plan_complete_at is None
    out = render(data, mode="plain")
    assert "[ ] Plan  not started" in out


def test_no_handoff_shows_not_started_and_no_stack(tmp_path):
    root = _make_project(tmp_path)
    data = collect(root)
    out = render(data, mode="plain")
    assert "[ ] Plan  not started" in out
    assert "not started" in out
```

- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_dashboard_phase_handoff.py -q` ⇒ 预期 corrupt 断言失败（尚无「损坏」文案）→ 红。
- [x] **Step 3: Write minimal implementation** — `_lib/dashboard/renderer.py` 两个函数各加 corrupt 分支（**置于 `plan_complete_at` 判断之前**）：

terminal `_section_workflow`：

```python
    # Plan status
    if plan.plan_corrupt:
        lines.append(_content_line("  ⚠️ Plan  状态未知（handoff 损坏）", width))
    elif plan.plan_complete_at:
        lines.append(...)  # 现有分支不动
    ...
    # Ship status
    if plan.plan_corrupt:
        lines.append(_content_line("  ⚠️ Ship  状态未知（plan handoff 损坏）", width))
    elif plan.ship_started_at:
        ...
```

plain `_p_section_workflow`：

```python
    if plan.plan_corrupt:
        out.append(_p_line("  [!] Plan  状态未知（handoff 损坏）", width))
    elif plan.plan_complete_at:
        ...  # 现有分支不动
    ...
    if plan.plan_corrupt:
        out.append(_p_line("  [!] Ship  状态未知（plan handoff 损坏）", width))
    elif plan.ship_started_at:
        ...
```

- [x] **Step 4: Run test to verify it passes** — `python3 -m pytest tests/unit/test_dashboard_phase_handoff.py tests/unit/test_dashboard_renderer.py -q` ⇒ 全绿。
- [x] **Step 5: Defer commit**。

---

### Task 4: ADR 计数改磁盘派生（dashboard `collect` + monitor 两处一次改齐）

**Files:**
- Modify: `_lib/dashboard/__init__.py`（import 块 + collect Arch 段约 `:346-360`）
- Modify: `_lib/cli/monitor_cmd.py`（`_render_monitor` 约 `:194-201`）
- Test: `tests/unit/test_dashboard_phase_handoff.py`（dashboard 侧）+ `tests/unit/test_monitor_phase_status.py`（新文件，monitor 侧）

- [x] **Step 1: Write the failing test** — dashboard 侧追加到 `test_dashboard_phase_handoff.py`：

```python
ARCH_HANDOFF = {
    "arch_complete_at": "2026-08-15T16:40:59.312736+00:00",
    "adr_count": 1,  # 陈旧快照 —— 面板不得读它
}


def _write_adrs(tmp_path, n):
    adr_dir = tmp_path / "docs" / "adr"
    adr_dir.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        (adr_dir / f"ADR-{i:04d}-x.md").write_text(f"# ADR {i}\n", encoding="utf-8")


def test_dashboard_adr_count_is_disk_derived(tmp_path):
    from _lib.adr_catalog import discover_adr_files
    root = _make_project(tmp_path, arch_handoff=ARCH_HANDOFF)
    _write_adrs(tmp_path, 3)
    data = collect(root)
    expected = len(discover_adr_files(Path(root))[1])
    assert expected == 3
    assert data.arch.adr_count == 3  # 不是 handoff 里的 1
    # 改快照不影响显示（证明不再读快照）
    (tmp_path / ".rddf" / "state" / ".arch-handoff.json").write_text(
        json.dumps({**ARCH_HANDOFF, "adr_count": 99}), encoding="utf-8"
    )
    assert collect(root).arch.adr_count == 3
```

  monitor 侧新文件 `tests/unit/test_monitor_phase_status.py`：

```python
"""rddf monitor Phase Status + ADR count read v4 handoff / disk-derived ADRs."""
from __future__ import annotations

import io
import json
from contextlib import redirect_stdout
from pathlib import Path


def _make_project(tmp_path: Path, *, arch_handoff=None, planner_handoff=None, plan_handoff=None):
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    for name, payload in (
        (".arch-handoff.json", arch_handoff),
        (".planner-handoff.json", planner_handoff),
        (".plan-handoff.json", plan_handoff),
    ):
        if payload is None:
            continue
        (state / name).write_text(payload if isinstance(payload, str) else json.dumps(payload), encoding="utf-8")
    return str(tmp_path)


def _capture_monitor(project_root: str) -> str:
    from _lib.cli.monitor_cmd import _render_monitor
    buf = io.StringIO()
    with redirect_stdout(buf):
        _render_monitor(project_root)
    return buf.getvalue()


def _write_adrs(tmp_path, n):
    adr_dir = tmp_path / "docs" / "adr"
    adr_dir.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        (adr_dir / f"ADR-{i:04d}-x.md").write_text(f"# ADR {i}\n", encoding="utf-8")


def test_monitor_adr_count_is_disk_derived(tmp_path):
    from _lib.adr_catalog import discover_adr_files
    root = _make_project(tmp_path, arch_handoff={
        "arch_complete_at": "2026-08-15T16:40:59.312736+00:00", "adr_count": 1,
    })
    _write_adrs(tmp_path, 3)
    assert len(discover_adr_files(Path(root))[1]) == 3
    out = _capture_monitor(root)
    assert "✅ arch done (3 ADRs)" in out
    assert "(1 ADRs)" not in out
```

- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_dashboard_phase_handoff.py::test_dashboard_adr_count_is_disk_derived tests/unit/test_monitor_phase_status.py::test_monitor_adr_count_is_disk_derived -q` ⇒ 预期 `assert 1 == 3` → 红。
- [x] **Step 3: Write minimal implementation**：
  - `_lib/dashboard/__init__.py`：import 块加 `from _lib.adr_catalog import discover_adr_files`；collect Arch 段 `adr_count=arch.get("adr_count")` 改为 `adr_count=len(discover_adr_files(project_root)[1])`（`arch` 为 None 时不建 `ArchInfo`，行为不变）；
  - `_lib/cli/monitor_cmd.py`：在 `_render_monitor` 顶部 import 区加 `from skills._lib.adr_catalog import discover_adr_files`；arch 分支改为：

```python
    arch = read_arch_handoff(project_root)
    if arch is None:
        print("⏳ arch not done (no .arch-handoff.json)")
    else:
        adr_count = len(discover_adr_files(project_root)[1])
        print(f"✅ arch done ({adr_count} ADRs)")
```

- [x] **Step 4: Run test to verify it passes** — 同一命令 ⇒ PASS。
- [x] **Step 5: Defer commit**。

---

### Task 5: monitor Phase Status 读有效 handoff + validate 清单补 v4 文件

**Files:**
- Modify: `_lib/cli/monitor_cmd.py`（`_render_monitor` 内 import 块约 `:104-109` + Phase Status 约 `:203-211`）
- Modify: `_lib/cli/validate_cmd.py`（docstring `:3` + `state_files` 约 `:91-96`）
- Test: `tests/unit/test_monitor_phase_status.py`

- [x] **Step 1: Write the failing test** — 追加到 `tests/unit/test_monitor_phase_status.py`：

```python
def test_monitor_v4_plan_done_with_event_time(tmp_path):
    root = _make_project(tmp_path, arch_handoff={"arch_complete_at": "2026-08-15T16:40:59Z"},
                         planner_handoff={"schema": "planner-handoff-v1",
                                          "planner_complete_at": "2026-12-22T16:55:34+00:00"})
    out = _capture_monitor(root)
    assert "plan done (2026-12-22T16:55:34+00:00)" in out
    assert "plan not done" not in out


def test_monitor_v3_plan_status_unchanged(tmp_path):
    root = _make_project(tmp_path, arch_handoff={"arch_complete_at": "2026-08-15T16:40:59Z"},
                         plan_handoff={"active_changes": 2, "plan_complete_at": "2020-01-01"})
    out = _capture_monitor(root)
    assert "plan done (2 active changes)" in out


def test_monitor_corrupt_handoff_says_damaged(tmp_path):
    root = _make_project(tmp_path, arch_handoff={"arch_complete_at": "2026-08-15T16:40:59Z"},
                         planner_handoff="{not json")
    out = _capture_monitor(root)
    assert "plan handoff 损坏" in out


def test_monitor_none_handoff_says_not_done(tmp_path):
    root = _make_project(tmp_path, arch_handoff={"arch_complete_at": "2026-08-15T16:40:59Z"})
    out = _capture_monitor(root)
    assert "plan not done" in out


def test_validate_lists_planner_handoff(tmp_path, monkeypatch):
    from _lib.cli.validate_cmd import cmd_validate
    root = _make_project(tmp_path)
    monkeypatch.setenv("RDDF_PROJECT_ROOT", root)
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = cmd_validate([])
    out = buf.getvalue()
    assert rc == 0
    assert ".rddf/state/.planner-handoff.json" in out
    assert ".rddf/state/.plan-handoff.json" in out  # v3 项保留
```

- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_monitor_phase_status.py -q` ⇒ 预期 v4 断言失败（现打印 `plan not done`）→ 红。
- [x] **Step 3: Write minimal implementation**：
  - `_lib/cli/monitor_cmd.py`：`from skills._lib.state_reader import (...)` 去掉 `read_plan_handoff`、加 `read_effective_stage_handoff`；Phase Status 的 plan 块替换为：

```python
    plan_data, plan_kind = read_effective_stage_handoff(project_root)
    if plan_kind == "v4":
        if plan_data.get("planner_complete_at"):
            print(f"✅ plan done ({plan_data['planner_complete_at']})")
        else:
            print("⏳ plan not done (planner-handoff has no planner_complete_at)")
    elif plan_kind == "v3":
        n_active = plan_data.get("active_changes")
        if n_active is None:
            n_active = len(plan_data.get("committed_changes") or [])
        print(f"✅ plan done ({n_active} active change{'s' if n_active != 1 else ''})")
    elif plan_kind == "corrupt":
        print("⚠️ plan handoff 损坏")
    else:
        print("⏳ plan not done (no .plan-handoff.json)")
```

  - `_lib/cli/validate_cmd.py`：`state_files` 字典加 `".planner-handoff.json": os.path.join(state_dir, ".planner-handoff.json"),`；docstring Check 3 行的文件清单同步补 `.planner-handoff.json`。
- [x] **Step 4: Run test to verify it passes** — 同一命令 ⇒ 全绿；`python3 -m pytest tests/unit/test_monitor_watch_child_progress.py -q` 无回归。
- [x] **Step 5: Defer commit**。

---

### Task 6: 单一判据守卫（AC-7）+ 变异验证取证（AC-9）

**Files:**
- Create: `tests/unit/test_stage_handoff_single_criterion.py`
- Create/modify: `.rddf/reviews/fix-v4-phase-status-handoff-read-verify.md`（验收报告，由 verify 轮写入）

- [x] **Step 1: Write the failing test** — 新文件 `tests/unit/test_stage_handoff_single_criterion.py`（**按文件限定**，不要求全仓唯一 —— 见 metis M-6）：

```python
"""AC-7: 「v4 优先 / v3 回退」只在 state_reader 一处实现，消费方统一走它。

断言限定在 ``_lib/state_reader.py`` 这一个文件里（``_lib/recommender.py`` /
``_lib/planner_handoff.py`` 也提到这两个文件名，全仓唯一性断言会误红）。
"""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _functions_touching_both_handoffs() -> list[str]:
    src = (ROOT / "_lib" / "state_reader.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        seg = ast.get_source_segment(src, node) or ""
        if '".planner-handoff.json"' in seg and '".plan-handoff.json"' in seg:
            names.append(node.name)
    return names


def test_single_stage_handoff_selection_implementation():
    assert _functions_touching_both_handoffs() == ["read_effective_stage_handoff"]


def test_dashboard_and_monitor_call_the_accessor():
    dash = (ROOT / "_lib" / "dashboard" / "__init__.py").read_text(encoding="utf-8")
    monitor = (ROOT / "_lib" / "cli" / "monitor_cmd.py").read_text(encoding="utf-8")
    assert "read_effective_stage_handoff" in dash
    assert "read_effective_stage_handoff" in monitor
    # 消费方不得自己读旧 v3 reader 做阶段选择
    assert "read_plan_handoff" not in monitor
    assert "read_plan_handoff" not in dash


def test_validate_does_not_implement_selection():
    """validate 只列存在性（Out of Scope：不改 validate 退出码语义），不做 v4/v3 选择。"""
    src = (ROOT / "_lib" / "cli" / "validate_cmd.py").read_text(encoding="utf-8")
    assert "read_plan_handoff" not in src
    assert "read_planner_handoff" not in src
    assert ".planner-handoff.json" in src
```

- [x] **Step 2: Run test** — `python3 -m pytest tests/unit/test_stage_handoff_single_criterion.py -q` ⇒ 若 Task 1-5 都改齐则已绿（本 Task 是守卫，守护的是既有实现；若红 ⇒ 回对应 Task 修）。
- [x] **Step 3: 变异验证（AC-9）** — 两处各做一次，**每次做完立即复原**：
  1. 把 `_lib/dashboard/__init__.py` 的 Plan 段临时改回只走 v3（`read_effective_stage_handoff` → 固定 `plan_kind = "v3"` 的那支）⇒ 跑 `python3 -m pytest tests/unit/test_dashboard_phase_handoff.py -q -k "v4_plan_done"` ⇒ 必须**红**；`git checkout -- _lib/dashboard/__init__.py` 复原（或手动恢复）；
  2. 把 ADR 计数临时改回 `adr_count=arch.get("adr_count")` ⇒ 跑 `python3 -m pytest tests/unit/test_dashboard_phase_handoff.py::test_dashboard_adr_count_is_disk_derived tests/unit/test_monitor_phase_status.py::test_monitor_adr_count_is_disk_derived -q` ⇒ 必须**红**；复原；
  - 记录命令 + 改动 diff + 红/复原输出到 `.rddf/reviews/fix-v4-phase-status-handoff-read-verify.md`。
- [x] **Step 4: 全量门** — `python3 -m pytest tests/unit/ -q` 绿 + `./test.sh --gates` 绿。
- [x] **Step 5: Defer commit** — P2 完成后在 worktree 内聚合 commit。

---

## 自检（self-review）

- **Spec 覆盖**：AC-1（Task 2+3）/ AC-2（Task 5）/ AC-3（Task 4）/ AC-4（Task 1+2+3+5）/ AC-5（Task 2+3）/ AC-6（Task 2+3）/ AC-7（Task 6）/ AC-8（Task 5）/ AC-9（Task 6）/ AC-10（收口：全量门 + 语料快照由本批最后归档者刷新）。
- **占位符扫描**：无 TBD / 「补充测试」类占位 —— 每条 AC 都有具体测试代码。
- **类型/签名一致**：`read_effective_stage_handoff` 全程 `(Optional[dict], str)`；`PlanInfo.plan_corrupt: bool` 在三处测试一致引用。
- **已知偏差说明**：AC-7 原文写「dashboard / monitor / validate 三处均调用它」—— validate 只做**存在性清单**（Out of Scope 明确「不改 validate 退出码语义，只补清单项」），故守卫断言为「validate 不做选择 / 不调用旧 reader」，而非「validate 调访问器」。
