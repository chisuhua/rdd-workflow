# fix-planner-handoff-objective-drift Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use skill_use("execute") to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 objective 的**当前**状态有单一新鲜出口（`rddf planner active-objectives`，实时派生自 objective 文件）、提供显式刷新入口（`rddf planner refresh-handoff`，保留事件时间 + 锁 + 原子写 + worktree guard），并让 doctor 的 `objective-lifecycle` 检出「handoff 快照 vs objective 文件」漂移；`skills/rdd-planner/SKILL.md` 注明 `active_objectives` 是历史快照并指向新出口。

**Architecture:** 派生逻辑**已有真源** `_lib/objective_parser.py::collect_active_objectives` ⇒ 抽出记录级函数 `collect_active_objectives_records()`，JSON 版改为其包装（行为不变）；`_lib/cli/planner_cmd.py` 新增两个子命令（只读出口 / 写侧刷新）；doctor 扩展既有 `objective-lifecycle` category（不新增 category）。**不改 handoff schema 字段名**（`planner-handoff-v1`）。

**Tech Stack:** Python 3.11+ stdlib only。无新依赖。锁用既有 `_lib/core/lock.py::FileLock`，原子写用 `_lib/core/atomic_write.py::atomic_write_json`。

**Boundary contract (ADR-0028 / add-objective-aware-planner):**
- 派生逻辑**只实现一次**（`_lib/objective_parser.py::collect_active_objectives_records`）；
- **不改** `.planner-handoff.json` schema（字段名/ v1.2 兼容）；
- **不得**引入「objective 状态变更自动刷新 handoff」的隐式 hook；
- 刷新时**不得**把 `planner_complete_at` 改成 now（事件时间，原值回填；仅在原文件无该字段时才落 now）；
- 不改 `collect_active_objectives` 对 `archive/` 子目录的支持（恒不命中的既有行为，不写断言）；
- 不碰 `rddf guide` / `dashboard` / `monitor` / 治理面。

**Plan verification:**
- TDD：每 Task 先写失败测试 → 跑（红）→ 实现 → 跑（绿）；
- AC-7 顺序：实现后**先跑** `rddf planner refresh-handoff`（刷新本仓 handoff 快照）再跑 `./test.sh --gates`；
- AC-8 变异：把派生函数改成「读 handoff 快照」⇒ AC-2 必红；命令与输出写入 `.rddf/reviews/fix-planner-handoff-objective-drift-verify.md`；
- 收口：`python3 -m pytest tests/unit/ -q` 绿 + `./test.sh --gates` 绿；**本 change 是本批最后归档者 ⇒ 归档 commit 刷新语料快照**。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/objective_parser.py` | 抽出 `collect_active_objectives_records(project_root) -> list[dict]`（唯一派生实现）；`collect_active_objectives()` = `json.dumps(records, ensure_ascii=False)` 包装（行为/签名不变） |
| `_lib/planner_handoff.py` | `write_planner_handoff(..., planner_complete_at: str | None = None)`（缺省 = now，兼容）并改 `atomic_write_json` |
| `_lib/cli/planner_cmd.py` | 新增 `active-objectives [--json]`（只读派生）与 `refresh-handoff`（写侧：锁 + 原子写 + 保留原 `planner_complete_at` + worktree guard + `current_sprint` 用 `f"sprint-{now:%Y-%m}"`） |
| `skills/rdd-doctor/scripts/checks/objective_lifecycle_check.py` | 扩展既有 category：handoff 快照 vs objective 文件不一致 ⇒ WARNING（含 id + 双方状态）；handoff 缺失 ⇒ 不报 |
| `skills/rdd-planner/SKILL.md` | 标注 `active_objectives` 为「写入时点的历史记录」+ 指向 `rddf planner active-objectives` |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_objective_parser_records.py`（新） | AC-1（monkeypatch records 函数 ⇒ 外层 JSON 恰为其序列化）+ AC-6 降级（无目录 / 解析失败 ⇒ `[]`） |
| `tests/unit/test_planner_active_objectives_cmd.py`（新） | AC-2（双集合断言 + 只读 sha256 不变）+ AC-4（refresh-handoff 三约束）+ AC-6（降级退出码 0 / worktree guard）+ tmp 隔离 |
| `tests/unit/test_objective_lifecycle_check.py` | 追加 AC-3 用例（漂移必报 / 改回恢复 / handoff 缺失不报） |
| `tests/unit/test_planner_handoff.py` | 既有断言保持全绿；追加 `planner_complete_at` 可选参数行为 |

### Documentation / Verification

| File | Responsibility |
|---|---|
| `.rddf/reviews/fix-planner-handoff-objective-drift-verify.md` | 验收报告：AC 逐条证据 + AC-7 刷新顺序 + AC-8 变异验证 |

---

### Task 1: 派生单一化（`collect_active_objectives_records`）

**Files:**
- Modify: `_lib/objective_parser.py`
- Test: `tests/unit/test_objective_parser_records.py`（新）

- [x] **Step 1: Write the failing test** — 新文件：

```python
"""AC-1: objective parsing has ONE record-level implementation."""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = str(Path(__file__).resolve().parents[2])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from _lib import objective_parser  # noqa: E402


def test_collect_active_objectives_is_a_pure_wrapper_of_records(tmp_path, monkeypatch):
    sentinel = [{"id": "objective-marker", "status": "active", "marker": True}]
    calls = []

    def fake_records(project_root):
        calls.append(project_root)
        return sentinel

    monkeypatch.setattr(objective_parser, "collect_active_objectives_records", fake_records)
    out = objective_parser.collect_active_objectives(tmp_path)
    assert json.loads(out) == sentinel
    assert out == json.dumps(sentinel, ensure_ascii=False)
    assert len(calls) == 1


def test_records_empty_when_no_objectives_dir(tmp_path):
    assert objective_parser.collect_active_objectives_records(tmp_path) == []
    assert objective_parser.collect_active_objectives(tmp_path) == "[]"


def test_records_active_deferred_only(tmp_path):
    d = tmp_path / ".rddf" / "roadmap" / "objectives"
    d.mkdir(parents=True)
    for name, status in (("objective-a", "active"), ("objective-b", "deferred"),
                         ("objective-c", "completed")):
        (d / f"{name}.md").write_text(
            f"---\nid: {name}\nstatus: {status}\ncreated: 2026-01-01\n"
            f"last_revised: 2026-01-01\nreview_by: 2999-01-01\nowner: rdd-planner\n"
            f"priority: P1\nmanual_deps: []\ntheme: demo\n---\n",
            encoding="utf-8",
        )
    recs = objective_parser.collect_active_objectives_records(tmp_path)
    assert {r["id"]: r["status"] for r in recs} == {
        "objective-a": "active", "objective-b": "deferred",
    }
```

- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_objective_parser_records.py -q` ⇒ 预期 `AttributeError: ... has no attribute 'collect_active_objectives_records'` → 红。
- [x] **Step 3: Write minimal implementation** — `_lib/objective_parser.py`：把现有 `collect_active_objectives` 的循环体整体搬进新函数，原函数改为包装：

```python
def collect_active_objectives_records(project_root: Path | str) -> list[dict[str, Any]]:
    """Derive active/deferred objective records from objective files (single impl)."""
    project_root = Path(project_root)
    obj_dir = project_root / ".rddf" / "roadmap" / "objectives"
    if not obj_dir.is_dir():
        return []

    sys.path.insert(0, str(project_root))
    try:
        from _lib.objective import parse_objective
    except ImportError:
        return []

    records: list[dict[str, Any]] = []
    for f in sorted(obj_dir.glob("*.md")):
        if f.parent.name == "archive":
            continue
        try:
            data = parse_objective(f)
        except (ValueError, OSError):
            continue
        fm = data.get("frontmatter", {})
        if fm.get("status") not in ("active", "deferred"):
            continue
        records.append({
            "id": fm.get("id", f.stem),
            "priority": fm.get("priority", "?"),
            "status": fm.get("status", "?"),
            "review_by": fm.get("review_by", ""),
            "theme": fm.get("theme", "")[:THEME_MAX_LEN],
            "next_sprint_candidates": _parse_candidates(data),
        })
    return records


def collect_active_objectives(project_root: Path | str) -> str:
    """JSON string of :func:`collect_active_objectives_records` (unchanged shape)."""
    return json.dumps(collect_active_objectives_records(project_root), ensure_ascii=False)
```

  （docstring 同步：`collect_active_objectives` 的降级/跳过规则说明保留在新函数上。）
- [x] **Step 4: Run test to verify it passes** — 同一命令全绿；`python3 -m pytest tests/unit/test_planner_handoff.py -q` 无回归。
- [x] **Step 5: Defer commit**。

---

### Task 2: `rddf planner active-objectives`（只读新鲜出口）

**Files:**
- Modify: `_lib/cli/planner_cmd.py`（`_build_parser` 与 `cmd_planner`）
- Test: `tests/unit/test_planner_active_objectives_cmd.py`（新）

- [x] **Step 1: Write the failing test** — 新文件：

```python
"""AC-2 / AC-4 / AC-6: `rddf planner active-objectives` + `refresh-handoff`."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from _lib.cli.planner_cmd import cmd_planner  # noqa: E402


def _obj(root: Path, name: str, status: str) -> None:
    d = root / ".rddf" / "roadmap" / "objectives"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.md").write_text(
        f"---\nid: {name}\nstatus: {status}\ncreated: 2026-01-01\n"
        f"last_revised: 2026-01-01\nreview_by: 2999-01-01\nowner: rdd-planner\n"
        f"priority: P1\nmanual_deps: []\ntheme: demo\n---\n",
        encoding="utf-8",
    )


def _seed_repo(tmp_path: Path) -> Path:
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    _obj(tmp_path, "objective-a", "active")
    _obj(tmp_path, "objective-b", "deferred")
    _obj(tmp_path, "objective-c", "completed")
    return tmp_path


def test_active_objectives_json_double_set(tmp_path, capsys):
    root = _seed_repo(tmp_path)
    rc = cmd_planner(["active-objectives", "--json", "--project-root", str(root)])
    out = json.loads(capsys.readouterr().out)
    active = {r["id"] for r in out if r["status"] == "active"}
    deferred = {r["id"] for r in out if r["status"] == "deferred"}
    assert active == {"objective-a"}
    assert deferred == {"objective-b"}
    assert rc == 0


def test_active_objectives_is_read_only(tmp_path, capsys):
    root = _seed_repo(tmp_path)
    handoff = root / ".rddf" / "state" / ".planner-handoff.json"
    handoff.write_text(json.dumps({"schema": "planner-handoff-v1",
                                   "planner_complete_at": "2026-12-22T16:55:34+00:00"}),
                       encoding="utf-8")
    before = hashlib.sha256(handoff.read_bytes()).hexdigest()
    cmd_planner(["active-objectives", "--json", "--project-root", str(root)])
    capsys.readouterr()
    assert hashlib.sha256(handoff.read_bytes()).hexdigest() == before


def test_active_objectives_degrades_gracefully_without_dir(tmp_path, capsys):
    rc = cmd_planner(["active-objectives", "--json", "--project-root", str(tmp_path)])
    assert rc == 0
    assert json.loads(capsys.readouterr().out) == []


def test_active_objectives_table_mode(tmp_path, capsys):
    root = _seed_repo(tmp_path)
    rc = cmd_planner(["active-objectives", "--project-root", str(root)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "objective-a" in out and "active" in out
```

- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_planner_active_objectives_cmd.py -q` ⇒ 预期 argparse `invalid choice: 'active-objectives'`（SystemExit 2）→ 红。
- [x] **Step 3: Write minimal implementation** — `_lib/cli/planner_cmd.py`：
  - `_build_parser` 加：

```python
    p_ao = sub.add_parser(
        "active-objectives",
        help="Derive current active/deferred objectives from objective files (read-only)",
        parents=[common],
    )
    p_ao.add_argument("--json", action="store_true", help="Output JSON")
```

  - `cmd_planner` 分支（放在 `status` 之前）：

```python
        if ns.subcommand == "active-objectives":
            import json as _json
            from _lib.objective_parser import collect_active_objectives_records
            records = collect_active_objectives_records(project_root)
            if ns.json:
                sys.stdout.write(_json.dumps(records, indent=2, ensure_ascii=False) + "\n")
            else:
                sys.stdout.write("| ID | Priority | Status | Review By | Theme |\n")
                sys.stdout.write("|----|----------|--------|-----------|-------|\n")
                for r in records:
                    sys.stdout.write(
                        f"| {r.get('id', '')} | {r.get('priority', '')} | "
                        f"{r.get('status', '')} | {r.get('review_by', '')} | "
                        f"{r.get('theme', '')} |\n"
                    )
            return 0
```

- [x] **Step 4: Run test to verify it passes** — 同一命令 ⇒ 前 4 个用例 PASS（refresh 用例尚未加）。
- [x] **Step 5: Defer commit**。

---

### Task 3: `rddf planner refresh-handoff`（显式刷新 · 三约束）

**Files:**
- Modify: `_lib/planner_handoff.py`（`write_planner_handoff` 加 `planner_complete_at` 可选参数 + `atomic_write_json`）
- Modify: `_lib/cli/planner_cmd.py`（`refresh-handoff` 子命令）
- Test: `tests/unit/test_planner_active_objectives_cmd.py`（追加）、`tests/unit/test_planner_handoff.py`（追加）

- [x] **Step 1: Write the failing test** — 追加到 `test_planner_active_objectives_cmd.py`：

```python
def test_refresh_handoff_preserves_event_time_and_updates_snapshot(tmp_path, capsys):
    import re
    from datetime import datetime, timezone
    root = _seed_repo(tmp_path)
    handoff = root / ".rddf" / "state" / ".planner-handoff.json"
    handoff.write_text(json.dumps({
        "schema": "planner-handoff-v1", "version": 1, "owner": "rdd-planner",
        "planner_complete_at": "2026-12-22T16:55:34.550706+00:00",
        "current_sprint": "sprint-2026-11",
        "proposals_ready": ["p1"], "proposals_approved_count": 2,
        "features_active": ["feat-a"], "awaiting_builder": ["c1"],
        "recommended_route": "complex",
        "active_objectives": [{"id": "objective-c", "status": "active"}],
    }), encoding="utf-8")
    rc = cmd_planner(["refresh-handoff", "--project-root", str(root)])
    capsys.readouterr()
    assert rc == 0
    doc = json.loads(handoff.read_text(encoding="utf-8"))
    snap = {o["id"]: o["status"] for o in doc["active_objectives"]}
    assert snap == {"objective-a": "active", "objective-b": "deferred"}
    assert doc["planner_complete_at"] == "2026-12-22T16:55:34.550706+00:00"  # event time
    assert doc["current_sprint"] == f"sprint-{datetime.now(timezone.utc):%Y-%m}"
    assert doc["proposals_ready"] == ["p1"]
    assert doc["awaiting_builder"] == ["c1"]
    assert doc["recommended_route"] == "complex"
    assert doc["proposals_approved_count"] == 2
    assert re.match(r"^sprint-\d{4}-\d{2}$", doc["current_sprint"])


def test_refresh_handoff_without_prior_file_sets_complete_at(tmp_path, capsys):
    root = _seed_repo(tmp_path)
    rc = cmd_planner(["refresh-handoff", "--project-root", str(root)])
    capsys.readouterr()
    assert rc == 0
    doc = json.loads((root / ".rddf" / "state" / ".planner-handoff.json").read_text())
    assert doc["planner_complete_at"]
    assert {o["id"]: o["status"] for o in doc["active_objectives"]} == {
        "objective-a": "active", "objective-b": "deferred"}


def test_refresh_handoff_degrades_without_objectives_dir(tmp_path, capsys):
    rc = cmd_planner(["refresh-handoff", "--project-root", str(tmp_path)])
    capsys.readouterr()
    assert rc == 0
    doc = json.loads((tmp_path / ".rddf" / "state" / ".planner-handoff.json").read_text())
    assert doc["active_objectives"] == []


def test_refresh_handoff_refuses_linked_worktree_root(tmp_path, capsys):
    import subprocess
    def _git(*args, cwd=tmp_path):
        subprocess.run(["git", "-C", str(cwd), "-c", "user.email=t@t",
                        "-c", "user.name=t", *args], check=True, capture_output=True)
    _git("init", "-q", ".")
    _git("commit", "-q", "--allow-empty", "-m", "init")
    wt = tmp_path.parent / (tmp_path.name + "-wt")
    _git("worktree", "add", "-q", "-b", "openspec/wt-guard", str(wt))
    rc = cmd_planner(["refresh-handoff", "--project-root", str(wt)])
    out = capsys.readouterr()
    assert rc == 3
    assert "worktree" in (out.err + out.out).lower()
    assert not (wt / ".rddf" / "state" / ".planner-handoff.json").exists()
```

  追加到 `tests/unit/test_planner_handoff.py`（在同一 class 内或文件末尾）：

```python
def test_planner_complete_at_can_be_preserved(tmp_path):
    from _lib.planner_handoff import write_planner_handoff
    handoff = write_planner_handoff(
        str(tmp_path), [], 0, [], "sprint-2026-12",
        planner_complete_at="2026-12-22T16:55:34+00:00",
    )
    assert handoff["planner_complete_at"] == "2026-12-22T16:55:34+00:00"
    import json
    on_disk = json.loads((tmp_path / ".rddf" / "state" / ".planner-handoff.json").read_text())
    assert on_disk["planner_complete_at"] == "2026-12-22T16:55:34+00:00"
```

- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_planner_active_objectives_cmd.py tests/unit/test_planner_handoff.py -q` ⇒ 预期 `invalid choice: 'refresh-handoff'` / `TypeError: unexpected keyword argument 'planner_complete_at'` → 红。
- [x] **Step 3: Write minimal implementation**：
  - `_lib/planner_handoff.py`：
    - `from _lib.core.atomic_write import atomic_write_json`；
    - `write_planner_handoff(..., planner_complete_at: str | None = None)`，字段改为
      `"planner_complete_at": planner_complete_at or datetime.now(timezone.utc).isoformat()`；
    - 写盘改为 `atomic_write_json(handoff_path, handoff, indent=2)`（去掉 `with open(..., "w")`）。
  - `_lib/cli/planner_cmd.py`：
    - `_build_parser` 加 `sub.add_parser("refresh-handoff", help="Refresh handoff snapshot from objective files (explicit)", parents=[common])`；
    - `cmd_planner` 分支：

```python
        if ns.subcommand == "refresh-handoff":
            from _lib.cli import resolve_project_root
            from _lib.core.lock import FileLock
            from _lib.objective_parser import collect_active_objectives_records
            from _lib.planner_handoff import read_planner_handoff, write_planner_handoff

            main_root = Path(resolve_project_root(str(project_root)))
            if main_root.resolve() != project_root.resolve():
                sys.stderr.write(
                    "❌ refresh-handoff 拒绝在 linked worktree 根执行（state 会写进 "
                    f"gitignored 副本）：cwd/--project-root={project_root}；请改用主仓根 "
                    f"{main_root}（或 --project-root {main_root}）\n"
                )
                return 3
            state_dir = project_root / ".rddf" / "state"
            state_dir.mkdir(parents=True, exist_ok=True)
            lock_path = state_dir / ".planner-handoff.json.lock"
            with FileLock(str(lock_path), timeout=10.0):
                current = read_planner_handoff(str(project_root)) or {}
                records = collect_active_objectives_records(project_root)
                now = datetime.now(timezone.utc)
                write_planner_handoff(
                    str(project_root),
                    proposals_ready=list(current.get("proposals_ready") or []),
                    proposals_approved_count=int(current.get("proposals_approved_count") or 0),
                    features_active=list(current.get("features_active") or []),
                    current_sprint=f"sprint-{now:%Y-%m}",
                    awaiting_builder=list(current.get("awaiting_builder") or []),
                    recommended_route=current.get("recommended_route") or "unknown",
                    active_objectives=records,
                    planner_complete_at=current.get("planner_complete_at"),
                )
            sys.stdout.write(
                f"✓ planner-handoff refreshed: active_objectives={len(records)} "
                f"(planner_complete_at preserved)\n"
            )
            return 0
```

    - 文件顶部 import `from datetime import datetime, timezone`。
    - 注意 `resolve_project_root` 在非 git 目录回退到传入锚点 ⇒ tmp 非 git fixture 不会被误拒（实现时验证：`resolve_project_root(str(tmp_path)) == str(tmp_path)`）。
- [x] **Step 4: Run test to verify it passes** — 同上命令 ⇒ 全绿。
- [x] **Step 5: Defer commit**。

---

### Task 4: doctor `objective-lifecycle` 检出 handoff 快照漂移

**Files:**
- Modify: `skills/rdd-doctor/scripts/checks/objective_lifecycle_check.py`
- Test: `tests/unit/test_objective_lifecycle_check.py`（追加）

- [x] **Step 1: Write the failing test** — 追加到 `tests/unit/test_objective_lifecycle_check.py`：

```python
def _handoff(root: Path, objectives: list) -> Path:
    import json
    p = root / ".rddf" / "state" / ".planner-handoff.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "schema": "planner-handoff-v1", "planner_complete_at": "2026-12-22T00:00:00+00:00",
        "active_objectives": objectives,
    }), encoding="utf-8")
    return p


def test_handoff_snapshot_drift_is_warning(tmp_path):
    _objective(tmp_path, "objective-demo", status="completed", review_by="2999-01-01")
    _handoff(tmp_path, [{"id": "objective-demo", "status": "active"}])
    findings = lifecycle.run(tmp_path)
    drift = [f for f in findings if "handoff" in f.snippet and "objective-demo" in f.snippet]
    assert len(drift) == 1
    assert drift[0].severity == Severity.WARNING
    assert "active" in drift[0].snippet and "completed" in drift[0].snippet


def test_handoff_snapshot_matches_no_drift_warning(tmp_path):
    _objective(tmp_path, "objective-demo", status="active", review_by="2999-01-01")
    _handoff(tmp_path, [{"id": "objective-demo", "status": "active"}])
    assert lifecycle.run(tmp_path) == []


def test_missing_handoff_reports_no_drift(tmp_path):
    _objective(tmp_path, "objective-demo", status="active", review_by="2999-01-01")
    assert lifecycle.run(tmp_path) == []


def test_handoff_lists_completed_objective_as_drift(tmp_path):
    _objective(tmp_path, "objective-demo", status="completed", review_by="2999-01-01")
    _handoff(tmp_path, [{"id": "objective-demo", "status": "active"}])
    # fixing the snapshot (remove the completed entry) clears the warning
    _handoff(tmp_path, [])
    assert lifecycle.run(tmp_path) == []
```

- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_objective_lifecycle_check.py -q` ⇒ 预期 drift 用例断言红。
- [x] **Step 3: Write minimal implementation** — `objective_lifecycle_check.py` 文件末尾新增 helper 并在 `run()` 返回前追加：

```python
def _handoff_drift_findings(project_root: Path) -> List[Finding]:
    """Compare the handoff snapshot's active_objectives against objective files.

    A missing handoff ⇒ no findings (no default spam). A corrupt handoff ⇒ no
    findings (bookkeeping must not break doctor). Each drifted objective is one
    WARNING carrying both sides' id + status.
    """
    import json

    handoff_path = project_root / ".rddf" / "state" / ".planner-handoff.json"
    if not handoff_path.is_file():
        return []
    try:
        doc = json.loads(handoff_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return []
    if not isinstance(doc, dict):
        return []
    snapshot = doc.get("active_objectives")
    if not isinstance(snapshot, list):
        return []

    fresh: dict[str, str] = {}
    obj_dir = project_root / ".rddf" / "roadmap" / "objectives"
    if obj_dir.is_dir():
        for f in sorted(obj_dir.glob("*.md")):
            if f.parent.name == "archive":
                continue
            try:
                data = parse_objective(f)
            except (ValueError, OSError):
                continue
            fm = data.get("frontmatter", {})
            oid = fm.get("id", f.stem)
            fresh[oid] = str(fm.get("status"))

    findings: List[Finding] = []
    for item in snapshot:
        if not isinstance(item, dict):
            continue
        oid = item.get("id")
        if not oid:
            continue
        snap_status = item.get("status")
        file_status = fresh.get(oid, "absent")
        if file_status != snap_status:
            findings.append(Finding(
                severity=Severity.WARNING,
                category="objective-lifecycle",
                file=str(handoff_path.relative_to(project_root)),
                line=None,
                snippet=(
                    f"handoff snapshot drift: {oid} snapshot={snap_status} "
                    f"file={file_status}"
                ),
                fix_hint="run `rddf planner refresh-handoff` to refresh the snapshot",
            ))
    return findings
```

  并在 `run()` 末尾 `return findings` 前：`findings.extend(_handoff_drift_findings(project_root))`。
- [x] **Step 4: Run test to verify it passes** — 同一命令 ⇒ 全绿。
- [x] **Step 5: Defer commit**。

---

### Task 5: SKILL.md 文档注明（AC-5）+ 全量门 / 刷新顺序（AC-7）

**Files:**
- Modify: `skills/rdd-planner/SKILL.md`（`Objective-Aware Planning Guidance` 段）
- Test: `tests/unit/test_planner_active_objectives_cmd.py`（追加文档断言）

- [x] **Step 1: Write the failing test** — 追加到 `test_planner_active_objectives_cmd.py`：

```python
def test_skill_doc_marks_handoff_objectives_as_snapshot():
    text = (PROJECT_ROOT / "skills" / "rdd-planner" / "SKILL.md").read_text(encoding="utf-8")
    assert "写入时点的历史记录" in text
    assert "rddf planner active-objectives" in text
```

- [x] **Step 2: Run test to verify it fails** — 断言红。
- [x] **Step 3: Write minimal implementation** — `skills/rdd-planner/SKILL.md` 的
  `**数据源（priority order）**` 列表处改为：

```markdown
**数据源（priority order）**：
1. **PRIMARY（新鲜值）**: `rddf planner active-objectives --json`（实时派生自 `.rddf/roadmap/objectives/*.md`，含每个 active/deferred objective 的 `id/priority/status/review_by/theme/next_sprint_candidates`）
2. **历史快照（只读模式时参考）**: `.rddf/state/.planner-handoff.json::active_objectives` —— 它是**写入时点的历史记录**（每 stage entry/exit 写一次）；当前值以 `rddf planner active-objectives` 为准，快照过期时用 `rddf planner refresh-handoff` 显式刷新。另配 `bash skills/roadmap/scripts/objective_show.sh <id>` 作 per-objective 详细视图。
```

- [x] **Step 4: 本仓刷新（AC-7 顺序）** — 在 worktree 内先跑
  `python3 -m _lib.cli planner refresh-handoff --project-root <main-root>`（刷新主仓 handoff 快照；保留 `planner_complete_at`），再跑 `./test.sh --gates` 与 `python3 -m pytest tests/unit/ -q`。
  ⚠ 注意：门/测试针对 tmp fixture 与主仓 state；刷新主仓 state 时不违反 tmp 隔离（该步是产品动作，不是测试夹具）。
- [x] **Step 5: Defer commit**。

---

### Task 6: 变异验证（AC-8）+ 验收报告 + 语料快照

**Files:**
- Create: `.rddf/reviews/fix-planner-handoff-objective-drift-verify.md`

- [x] **Step 1: 变异（AC-8）** — 临时把 `collect_active_objectives_records` 改成「读 handoff 快照的 `active_objectives`」⇒
  `python3 -m pytest tests/unit/test_objective_parser_records.py::test_records_active_deferred_only tests/unit/test_planner_active_objectives_cmd.py::test_active_objectives_json_double_set -q`
  ⇒ 必红；复原后绿。
- [x] **Step 2: 全量门** — `python3 -m pytest tests/unit/ -q` 绿 + `./test.sh --gates` 绿。
- [x] **Step 3: 验收报告** — 写 `.rddf/reviews/fix-planner-handoff-objective-drift-verify.md`（AC 逐条证据 + AC-7 刷新顺序 + AC-8 变异命令/输出）。注意**不要**写绝对仓库路径（`test_no_hardcoded_workspace_paths` 守卫）。
- [x] **Step 4: 语料快照** — 本 change 是本批最后一个归档者 ⇒ 归档 commit 同 commit 刷新
  `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py` + `python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q` 绿。
- [x] **Step 5: Defer commit** — P2 完成后在 worktree 内聚合 commit。

---

## 自检（self-review）

- **Spec 覆盖**：AC-1（Task 1）/ AC-2（Task 2）/ AC-3（Task 4）/ AC-4（Task 3）/ AC-5（Task 5）/ AC-6（Task 1+2+3）/ AC-7（Task 5）/ AC-8（Task 6）/ AC-9（Task 5+6）。
- **占位符扫描**：无 TBD。
- **类型一致**：`collect_active_objectives_records(project_root)` / `write_planner_handoff(..., planner_complete_at=None)` 在测试与实现间一致。
- **测试隔离**：所有新测试用例写 `tmp_path`，不碰共享 `.rddf/state/`（AC-6）。
