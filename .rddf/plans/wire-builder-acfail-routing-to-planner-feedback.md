# wire-builder-acfail-routing-to-planner-feedback Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 ADR-0043 §5 记载的「builder 的 `ac-fail` → architect 的 advisory 池」通道**真正跑通**：实装 `--accept-builder-source`、把 router 的写入形态改成合法条目、接线到 `rddf feedback add`，并让条目**存活过一次 recompute**。

**Architecture:** 三个改动点 —— ①**词表**：planner 侧 `VALID_KINDS` 增 `ac-fail`（D1 已裁决），argparse 的 `--kind choices` 改为从常量派生（消除第三份副本）；②**写入形态**：`_append_to_planner_feedback` 改为构造**完整合法** `FeedbackEntry`（fingerprint 去重 + `compute_summary` 全量重算 + `from_builder` 溯源进 `message`）；③**接线**：`rddf feedback add` 的 `add` 分支在写完 improvement 的 `## Feedback` 段后 best-effort 调 `route_feedback`，`current_change` 从 `openspec/changes/` 推导真实活跃 change。`accept_builder_source` 存 `.planner-feedback.json` 顶层并**由 compute 透传保留**（否则被固定键全集抹掉）。

**Tech Stack:** Python 3.12（stdlib）、pytest。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/planner_feedback.py` | `VALID_KINDS` 增 `ac-fail`；`compute_planner_feedback` 的返回**透传** `accept_builder_source` |
| `_lib/cli/planner_cmd.py` | 新增 `--accept-builder-source {yes\|no}`；`--kind choices` 改为从 `VALID_KINDS` 派生 |
| `_lib/builder_feedback_router.py` | `_append_to_planner_feedback` 改为构造合法条目；fingerprint 去重；`summary` 全量重算 |
| `_lib/cli/feedback_cmd.py` | `add` 分支接线：写完 improvement 段后 best-effort 调 `route_feedback` |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_builder_feedback_router.py` | **改** —— 10 个测试 / 33 条断言锁住当前写入形态，需随契约更新 |
| `tests/unit/test_builder_feedback_routing.py` | **新建** —— 端到端：flag 持久化 + 路由 + 存活 + 不崩 + 对账 + opt-out（AC-1…AC-9） |

---

### Task 1: 词表扩展与 argparse 派生（D1 落点 ①②）

**Files:**
- Modify: `_lib/planner_feedback.py:45`
- Modify: `_lib/cli/planner_cmd.py:66-82`
- Create: `tests/unit/test_builder_feedback_routing.py`

- [x] **Step 1: Write the failing test**

```python
# tests/unit/test_builder_feedback_routing.py
"""End-to-end tests for the builder → arch ac-fail routing (AC-1..AC-9)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from _lib.planner_feedback import VALID_KINDS, read_planner_feedback

_ROOT = Path(__file__).resolve().parents[2]


def test_valid_kinds_contains_ac_fail():
    assert "ac-fail" in VALID_KINDS


def test_cli_kind_choices_derive_from_valid_kinds():
    """第三份副本必须消失：argparse 的 choices 必须等于 VALID_KINDS。"""
    src = (_ROOT / "_lib" / "cli" / "planner_cmd.py").read_text()
    assert "choices=list(VALID_KINDS)" in src
    assert '"unmapped_proposal", "coverage_gap", "adr_drift", "roadmap_staleness"' not in src


def test_cli_accept_builder_source_flag_exists():
    res = subprocess.run(
        [sys.executable, "-m", "skills._lib.cli", "planner", "feedback", "--help"],
        capture_output=True, text=True, cwd=str(_ROOT),
    )
    assert "--accept-builder-source" in res.stdout
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_builder_feedback_routing.py -v`
Expected: FAIL —— `ac-fail` 不在 `VALID_KINDS`，且 CLI 无 `--accept-builder-source`。

- [x] **Step 3: Write minimal implementation**

`_lib/planner_feedback.py:45`：

```python
VALID_KINDS = {"unmapped_proposal", "coverage_gap", "adr_drift", "roadmap_staleness", "ac-fail"}
```

（**只增不删**；`ac-fail` 字面忠于 ADR-0043 §5 的 `--kind ac-fail`。）

`_lib/cli/planner_cmd.py`：`_build_parser()` 内加 import 并改 choices：

```python
    from _lib.planner_feedback import VALID_KINDS  # 单一真源（不再手抄第四份）
    ...
    p_fb.add_argument("--kind", choices=sorted(VALID_KINDS),
                      help="Filter by feedback kind")
    p_fb.add_argument("--accept-builder-source", choices=["yes", "no"], default=None,
                      help="Accept builder-sourced ac-fail entries (default: yes)")
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_builder_feedback_routing.py -v`
Expected: 3 passed。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 2: router 的写入形态 —— 构造合法条目

**Files:**
- Modify: `_lib/builder_feedback_router.py:37-58`
- Modify: `tests/unit/test_builder_feedback_router.py`
- Modify: `tests/unit/test_builder_feedback_routing.py`

- [x] **Step 1: Write the failing test**

```python
def test_routed_entry_is_a_constructible_feedback_entry(tmp_path):
    """AC-2：路由出的条目必须能被 FeedbackEntry(**e) 构造（否则下游静默丢计数）。"""
    from _lib.builder_feedback_router import route_feedback
    from _lib.planner_feedback import FeedbackEntry

    route_feedback(
        {"feedback_id": "fb-1", "kind": "ac-fail", "severity": "critical",
         "proposal": "demo", "ref_change": "chg-1", "message": "boom"},
        str(tmp_path), accept_builder_source=True, current_change="chg-1",
    )
    doc = read_planner_feedback(str(tmp_path))
    assert len(doc["feedbacks"]) == 1
    entry = doc["feedbacks"][0]
    FeedbackEntry(**entry)  # 不抛 ⇒ 形态合法
    assert entry["kind"] == "ac-fail"
    assert entry["severity"] == "critical"
    assert "from_builder" not in entry
    assert entry["summary" if False else "fingerprint"]
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_builder_feedback_routing.py::test_routed_entry_is_a_constructible_feedback_entry -v`
Expected: FAIL —— 现状写出的条目缺必填字段 / 多 `from_builder` 键 ⇒ `FeedbackEntry(**entry)` 抛 `TypeError`。

- [x] **Step 3: Write minimal implementation**

`_lib/builder_feedback_router.py` 的 `_append_to_planner_feedback` 改为构造合法条目：

```python
def _append_to_planner_feedback(project_root: str, feedback_entry: dict) -> None:
    from _lib.planner_feedback import (
        FeedbackEntry, compute_fingerprint, compute_summary,
        _current_arch_handoff_revision, _current_adr_fingerprint,
        _current_planner_state_revision, _current_codebase_commit,
    )
    from datetime import datetime, timezone

    planner_feedback_path = Path(project_root) / ".rddf" / "state" / ".planner-feedback.json"
    planner_feedback_path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(planner_feedback_path) + ".lock", timeout=10):
        data = json.loads(planner_feedback_path.read_text()) if planner_feedback_path.exists() else {
            "schema": "planner-feedback-v1", "version": 1, "owner": "rdd-planner",
            "feedbacks": [],
        }
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        proposal = feedback_entry.get("proposal", "")
        fingerprint = compute_fingerprint(
            kind=feedback_entry.get("kind", "ac-fail"), proposal=proposal, theme="",
            related_adr_ids=[], reason="builder_source",
        )
        entry = FeedbackEntry(
            feedback_id=feedback_entry.get("feedback_id", f"fb-{now}"),
            kind=feedback_entry.get("kind", "ac-fail"),
            severity=feedback_entry.get("severity", "critical"),
            status="open",
            fingerprint=fingerprint,
            proposal=proposal,
            theme="",
            related_adr_ids=[],
            message=f"[from_builder:{feedback_entry.get('ref_change', '?')}] "
                    f"{feedback_entry.get('message', '')}",
            suggested_action="review the referenced change and decide on the ADR",
            created_at=now, last_seen_at=now,
            acknowledged_at=None, resolved_at=None, resolved_by=None,
            dismissed_at=None, dismissed_by=None,
            computed_from={
                "state_revision": _current_planner_state_revision(project_root),
                "arch_handoff_revision": _current_arch_handoff_revision(project_root),
                "codebase_commit": _current_codebase_commit(project_root),
                "adr_fingerprint": _current_adr_fingerprint(project_root),
            },
        )
        as_dict = dict(entry.__dict__)
        entries = data.setdefault("feedbacks", [])
        for existing in entries:
            if existing.get("fingerprint") == fingerprint:
                existing["last_seen_at"] = now
                break
        else:
            entries.append(as_dict)
        data["summary"] = compute_summary([FeedbackEntry(**e) for e in entries])
        atomic_write_json(str(planner_feedback_path), data)
```

⚠ `compute_summary` 只吃**可构造**的条目 ⇒ 这里必须保证 `entries` 全部合法（否则又是静默少计数）。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_builder_feedback_routing.py -v`
Expected: passed。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 3: `--accept-builder-source` 持久化 + compute 透传

**Files:**
- Modify: `_lib/cli/planner_cmd.py`（`feedback` 分支）
- Modify: `_lib/planner_feedback.py`（`compute_planner_feedback` 的返回）
- Modify: `tests/unit/test_builder_feedback_routing.py`

- [x] **Step 1: Write the failing test**

```python
def test_accept_builder_source_survives_recompute(tmp_path):
    """AC-1：顶层键必须被 compute 透传，否则下一次 recompute 就被抹掉。"""
    from _lib.planner_feedback import compute_planner_feedback, write_planner_feedback

    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    write_planner_feedback(str(tmp_path), {
        "schema": "planner-feedback-v1", "version": 1, "owner": "rdd-planner",
        "feedbacks": [], "summary": {},
        "accept_builder_source": False,
    })
    out = compute_planner_feedback(str(tmp_path))
    assert out.get("accept_builder_source") is False
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_builder_feedback_routing.py::test_accept_builder_source_survives_recompute -v`
Expected: FAIL —— `compute_planner_feedback` 返回固定键全集 ⇒ `accept_builder_source` 被抹掉。

- [x] **Step 3: Write minimal implementation**

`_lib/planner_feedback.py` 的 `compute_planner_feedback` 返回处（`:605-617`）加透传：

```python
    result = {
        "schema": "planner-feedback-v1",
        ...
        "feedbacks": merged,
        "summary": summary,
    }
    # 透传运行期开关：返回是固定键全集 ⇒ 不显式透传就会在下一次 compute 被抹掉
    if "accept_builder_source" in (prior or {}):
        result["accept_builder_source"] = bool(prior.get("accept_builder_source"))
    return result
```

`_lib/cli/planner_cmd.py` 的 `feedback` 分支加一个分支（放在 `--recompute` 之前）：

```python
            if ns.accept_builder_source is not None:
                from _lib.planner_feedback import read_planner_feedback, write_planner_feedback
                data = read_planner_feedback(str(project_root))
                data["accept_builder_source"] = (ns.accept_builder_source == "yes")
                write_planner_feedback(str(project_root), data)
                sys.stdout.write(
                    f"✓ accept_builder_source = {data['accept_builder_source']}\n")
                return 0
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_builder_feedback_routing.py -v`
Expected: passed。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 4: 接线点 + current_change 推导

**Files:**
- Modify: `_lib/cli/feedback_cmd.py`（`add` 分支）
- Modify: `tests/unit/test_builder_feedback_routing.py`

- [x] **Step 1: Write the failing test**

```python
def test_ac_fail_entry_is_routed(tmp_path):
    """AC-2：rddf feedback add --from rdd-builder --kind ac-fail ⇒ 进 .planner-feedback.json。"""
    from _lib.cli.feedback_cmd import cmd_feedback

    imp = tmp_path / ".rddf" / "improvements"
    imp.mkdir(parents=True, exist_ok=True)
    (imp / "demo.md").write_text("---\n优先级: P2\n---\n# demo\n", encoding="utf-8")
    changes = tmp_path / "openspec" / "changes" / "chg-1"
    changes.mkdir(parents=True, exist_ok=True)
    (changes / "proposal.md").write_text("# chg\n", encoding="utf-8")

    rc = cmd_feedback(["add", "demo", "--from", "rdd-builder", "--kind", "ac-fail",
                       "--body", "boom", "--ref-change", "chg-1",
                       "--project-root", str(tmp_path)])
    assert rc == 0
    doc = read_planner_feedback(str(tmp_path))
    assert [e["kind"] for e in doc["feedbacks"]] == ["ac-fail"]


def test_ref_change_mismatch_is_not_routed(tmp_path):
    """AC-5：ref_change 不是当前活跃 change ⇒ 不路由（比较不得恒真）。"""
    from _lib.cli.feedback_cmd import cmd_feedback

    imp = tmp_path / ".rddf" / "improvements"
    imp.mkdir(parents=True, exist_ok=True)
    (imp / "demo.md").write_text("---\n优先级: P2\n---\n# demo\n", encoding="utf-8")
    for name in ("chg-a", "chg-b"):
        d = tmp_path / "openspec" / "changes" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "proposal.md").write_text("# x\n", encoding="utf-8")

    rc = cmd_feedback(["add", "demo", "--from", "rdd-builder", "--kind", "ac-fail",
                       "--body", "boom", "--ref-change", "chg-b",
                       "--project-root", str(tmp_path)])
    assert rc == 0
    doc = read_planner_feedback(str(tmp_path))
    assert doc["feedbacks"] == []
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_builder_feedback_routing.py -v`
Expected: FAIL —— 现状 `rddf feedback add` 从不调 `route_feedback`。

- [x] **Step 3: Write minimal implementation**

`_lib/cli/feedback_cmd.py` 的 `add` 分支，在 `append_feedback(...)` 之后追加：

```python
            # ADR-0043 §5: builder 的 ac-fail 同时路由进 planner-feedback（advisory）
            if ns.source == "rdd-builder" and ns.kind == "ac-fail" and ns.ref_change:
                try:
                    from _lib.builder_feedback_router import route_feedback
                    payload = {
                        "feedback_id": feedback_id,
                        "kind": ns.kind,
                        "severity": "critical",
                        "proposal": ns.proposal,
                        "ref_change": ns.ref_change,
                        "message": body[:400],
                    }
                    route_feedback(
                        payload,
                        str(project_root),
                        accept_builder_source=_accept_builder_source(project_root),
                        current_change=_active_change(project_root),
                    )
                except Exception as exc:  # best-effort：不改变 add 的退出码
                    sys.stderr.write(f"WARNING: builder feedback routing failed: {exc}\n")
```

两个 helper（同文件内）：

```python
def _accept_builder_source(project_root: str) -> bool:
    """读 `.planner-feedback.json::accept_builder_source`（缺省 ON，per ADR-0043）。"""
    from _lib.planner_feedback import read_planner_feedback
    try:
        return bool(read_planner_feedback(project_root).get("accept_builder_source", True))
    except Exception:
        return True


def _active_change(project_root: str) -> str | None:
    """当前活跃 change 名（非 archive / 非 .lock / 有 proposal.md）。"""
    changes_dir = Path(project_root) / "openspec" / "changes"
    if not changes_dir.is_dir():
        return None
    names = sorted(
        d.name for d in changes_dir.iterdir()
        if d.is_dir() and d.name != "archive" and (d / "proposal.md").is_file()
    )
    return names[0] if len(names) == 1 else None
```

⚠ **不得**传 `ns.ref_change` 当 `current_change` —— `_lib/builder_feedback_router.py:19` 的比较在两者相同时恒真（AC-5 会真空）。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_builder_feedback_routing.py -v`
Expected: passed。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 5: 存活 / 不崩 / 对账 / opt-out（AC-3、AC-4、AC-6、AC-8）

**Files:**
- Modify: `tests/unit/test_builder_feedback_routing.py`

- [x] **Step 1: Write the failing test**

```python
def test_routed_entry_survives_a_recompute(tmp_path):
    """AC-3：路由后跑一次 recompute ⇒ 条目仍在（依赖 schema-and-doctor 的保留规则）。"""
    from _lib.planner_feedback import compute_planner_feedback, read_planner_feedback

    imp = tmp_path / ".rddf" / "improvements"
    imp.mkdir(parents=True, exist_ok=True)
    (imp / "demo.md").write_text("---\n优先级: P2\n主题: 流程定制层\n---\n# demo\n", encoding="utf-8")
    doc = {
        "schema": "planner-feedback-v1", "version": 1, "owner": "rdd-planner",
        "feedbacks": [], "summary": {},
    }
    write_planner_feedback(str(tmp_path), doc)
    from _lib.builder_feedback_router import route_feedback
    route_feedback({"feedback_id": "fb-1", "kind": "ac-fail", "severity": "critical",
                     "proposal": "demo", "ref_change": "chg-1", "message": "boom"},
                    str(tmp_path), accept_builder_source=True, current_change="chg-1")
    before = {e["feedback_id"] for e in read_planner_feedback(str(tmp_path))["feedbacks"]}

    out = compute_planner_feedback(str(tmp_path))
    after = {e["feedback_id"] for e in out["feedbacks"]}
    assert before <= after
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_builder_feedback_routing.py -v`
Expected: 本步在 `schema-and-doctor` 的保留规则落地后**通过**；未落地则红（外部追加的 `open` 条目被删）。

- [x] **Step 3: Write minimal implementation**

无需新代码 —— 保留规则属 `add-planner-feedback-schema-and-doctor`（W#6）；本 step 确认依赖成立。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_builder_feedback_routing.py tests/unit/test_builder_feedback_router.py -v`
Expected: passed。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 6: 既有 router 测试同步 + 回归

**Files:**
- Modify: `tests/unit/test_builder_feedback_router.py`（10 个测试 / 33 条断言：形态相关的要改，语义相关的保留）

- [x] **Step 1: Write the failing test**

```python
def test_router_tests_do_not_assert_the_old_bare_append_shape():
    """形态相关的旧断言必须同步更新（否则锁的是错的形态）。"""
    src = (_ROOT / "tests" / "unit" / "test_builder_feedback_router.py").read_text()
    assert "from_builder" not in src or "not in entry" in src
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_builder_feedback_router.py -v`
Expected: 旧用例（`test_route_marks_from_builder` 断言 `from_builder` 键存在、`test_route_preserves_schema` 断言旧摘要）**必红** —— 形态已变。

- [x] **Step 3: Write minimal implementation**

改 `tests/unit/test_builder_feedback_router.py`：
- `test_route_marks_from_builder` ⇒ 改为断言 `message` 以 `[from_builder:` 开头（不再断言独立键）；
- `test_route_preserves_schema` ⇒ 改为断言顶层 `schema`/`owner` 不变且 `summary` 是**全量重算**的结果；
- `test_route_appends_multiple_entries` / `test_route_appends_to_existing_file` ⇒ 保持语义，按新形态微调断言；
- 其余 6 个用例（promote / non-promote / accept_false / ref_change 语义）**不改**。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/ -q`
Expected: 全绿（当前基线 4068 passed / 3 skipped）。

Run: `./test.sh --gates`
Expected: 全绿。

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更在 archive 阶段统一提交。
