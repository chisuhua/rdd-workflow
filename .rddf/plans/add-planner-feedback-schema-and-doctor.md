# add-planner-feedback-schema-and-doctor Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 给 `.rddf/state/.planner-feedback.json` 建立机读契约（JSON Schema）+ 诊断面（doctor category），并修掉「畸形条目静默掉出计数」「损坏文件被静默覆盖」「外部追加条目被 recompute 删除」「`--recompute` 双锁丢写」四个缺陷。

**Architecture:** 一份新 schema 文件（required 取「compute ∩ router-bootstrap」的交集，enum 从代码常量生成）+ 一个新 doctor category（`_CHECKERS` 1:1 接线，S0–S3 四检查项，id 写在 `snippet` 前缀，不进任何 gate）+ `_lib/planner_feedback.py` 内三个数据保全改动（`_safe_summary` 统一构造、损坏拒写、保留规则修正）+ `--recompute` 收敛到单临界区。全部改动只碰 rdd-workflow 自身工具面，不改任何对外契约的**既有**语义（迁移语义、读语义、owner 都不动）。

**Tech Stack:** Python 3.12（stdlib + `jsonschema`）、pytest、bash（doctor 脚本）、JSON Schema draft-07。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/schemas/planner_feedback_schema.json` | **新建** —— `.planner-feedback.json` 的机读契约（顶层 required 取交集、items `additionalProperties:false`、三个 enum） |
| `_lib/schemas/__init__.py`（若存在） | 不改动；仅在需要暴露路径常量时追加一个 `PLANNER_FEEDBACK_SCHEMA` 常量 |
| `_lib/planner_feedback.py` | 改 5 处：新增 `_safe_summary()`；4 处 `compute_summary([FeedbackEntry(**e)…])` 改走它；新增 `_read_feedback_raw()`（显式 `json.load`，区分损坏 vs 空）；`compute_planner_feedback` 的保留规则；`recompute_planner_feedback` 损坏拒写 |
| `_lib/cli/planner_cmd.py` | `--recompute` 分支改调 `recompute_planner_feedback()`（单临界区） |
| `skills/rdd-doctor/scripts/checks/planner_feedback_check.py` | **新建** —— S0/S1/S2/S3 四个检查项 |
| `skills/rdd-doctor/scripts/doctor_main.py` | `_CHECKERS` 加一项 `"planner-feedback"`（**不进** `_GATES`） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_planner_feedback_schema.py` | **新建** —— schema 文件存在、接受现状文件、required/enum 与 dataclass/常量集合相等（AC-1、AC-2） |
| `tests/unit/test_doctor_planner_feedback_check.py` | **新建** —— S0/S1/S2/S3 各自的判别力 + 本仓零新增 + `categories_checked` 断言 + gate 守卫（AC-3、AC-4、AC-5、AC-6、AC-11） |
| `tests/unit/test_planner_feedback_safety.py` | **新建** —— `_safe_summary`、损坏拒写（字节不变）、保留规则 D2、`--recompute` 单临界区（AC-7、AC-8、AC-9、AC-12） |
| `tests/unit/test_planner_feedback_concurrency.py` | **新建** —— 50 线程范式下总数守恒 + 锁纪律静态断言（AC-10、AC-13） |
| `tests/unit/test_doctor_main.py` | 既有守卫（`_CHECKERS` 与 checks 目录 1:1）—— **本改动会让它自动跟随**，无需改断言 |

---

### Task 1: schema 文件与「集合不漂移」守卫

**Files:**
- Create: `_lib/schemas/planner_feedback_schema.json`
- Create: `tests/unit/test_planner_feedback_schema.py`
- Read: `_lib/planner_feedback.py:42-81`（`VALID_KINDS` / `VALID_SEVERITIES` / `VALID_STATUSES` / `FeedbackEntry`）

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_planner_feedback_schema.py
"""Tests for the planner-feedback JSON Schema (AC-1 / AC-2)."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import jsonschema

from _lib.planner_feedback import (
    VALID_KINDS,
    VALID_SEVERITIES,
    VALID_STATUSES,
    FeedbackEntry,
)

_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = _ROOT / "_lib" / "schemas" / "planner_feedback_schema.json"


def test_schema_file_exists():
    assert SCHEMA_PATH.is_file(), "缺 _lib/schemas/planner_feedback_schema.json"


def test_schema_accepts_current_repo_file():
    data = json.loads((_ROOT / ".rddf" / "state" / ".planner-feedback.json").read_text())
    jsonschema.validate(data, json.loads(SCHEMA_PATH.read_text()))  # 零错误


def test_required_set_equals_dataclass_required_fields():
    schema = json.loads(SCHEMA_PATH.read_text())
    required = set(schema["properties"]["feedbacks"]["items"]["required"])
    expected = {
        f.name
        for f in dataclasses.fields(FeedbackEntry)
        if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING
    }
    assert required == expected


def test_enums_match_code_constants():
    schema = json.loads(SCHEMA_PATH.read_text())
    item = schema["properties"]["feedbacks"]["items"]["properties"]
    assert set(item["kind"]["enum"]) == set(VALID_KINDS)
    assert set(item["severity"]["enum"]) == set(VALID_SEVERITIES)
    assert set(item["status"]["enum"]) == set(VALID_STATUSES)


def test_items_forbid_extra_keys():
    schema = json.loads(SCHEMA_PATH.read_text())
    assert schema["properties"]["feedbacks"]["items"]["additionalProperties"] is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_schema.py -v`
Expected: FAIL —— `test_schema_file_exists` 报「缺 _lib/schemas/planner_feedback_schema.json」。

- [ ] **Step 3: Write minimal implementation**

新建 `_lib/schemas/planner_feedback_schema.json`（draft-07），三个 enum 的取值**从代码常量抄成字面量**并由 Step 1 的单测锁住（生成器不引入，避免 schema 生成脚本成为第二套真源）：

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "$id": "https://rdd-workflow.local/schemas/planner_feedback_schema.json",
  "title": "planner-feedback-v1",
  "type": "object",
  "required": ["schema", "version", "owner", "feedbacks", "summary"],
  "additionalProperties": true,
  "properties": {
    "schema": {"const": "planner-feedback-v1"},
    "version": {"type": "integer", "minimum": 1},
    "owner": {"const": "rdd-planner"},
    "branch": {"type": "string"},
    "worktree_root": {"type": "string"},
    "codebase_commit": {"type": "string"},
    "arch_handoff_revision": {"type": "integer", "minimum": 0},
    "state_revision": {"type": "integer", "minimum": 0},
    "planner_state_last_sync_at": {"type": "string"},
    "feedbacks": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "feedback_id", "kind", "severity", "status", "fingerprint", "proposal",
          "theme", "related_adr_ids", "message", "suggested_action",
          "created_at", "last_seen_at", "acknowledged_at", "resolved_at",
          "resolved_by", "dismissed_at", "dismissed_by", "computed_from"
        ],
        "properties": {
          "feedback_id": {"type": "string"},
          "kind": {"enum": ["unmapped_proposal", "coverage_gap", "adr_drift", "roadmap_staleness"]},
          "severity": {"enum": ["critical", "warning", "info"]},
          "status": {"enum": ["open", "acknowledged", "resolved", "dismissed"]},
          "fingerprint": {"type": "string"},
          "proposal": {"type": "string"},
          "theme": {"type": "string"},
          "related_adr_ids": {"type": "array", "items": {"type": "string"}},
          "message": {"type": "string"},
          "suggested_action": {"type": "string"},
          "created_at": {"type": "string"},
          "last_seen_at": {"type": "string"},
          "acknowledged_at": {"type": ["string", "null"]},
          "resolved_at": {"type": ["string", "null"]},
          "resolved_by": {"type": ["string", "null"]},
          "dismissed_at": {"type": ["string", "null"]},
          "dismissed_by": {"type": ["string", "null"]},
          "computed_from": {
            "type": "object",
            "required": ["state_revision", "arch_handoff_revision"],
            "properties": {
              "state_revision": {"type": "integer", "minimum": 0},
              "arch_handoff_revision": {"type": "integer", "minimum": 0},
              "codebase_commit": {"type": "string"},
              "adr_fingerprint": {"type": "string"}
            },
            "additionalProperties": true
          },
          "stale": {"type": "boolean"},
          "reopened_count": {"type": "integer", "minimum": 0},
          "advisory_warning": {"type": ["string", "null"]}
        }
      }
    },
    "summary": {
      "type": "object",
      "required": ["open_critical", "open_warning", "open_info", "acknowledged", "resolved", "dismissed"],
      "properties": {
        "open_critical": {"type": "integer", "minimum": 0},
        "open_warning": {"type": "integer", "minimum": 0},
        "open_info": {"type": "integer", "minimum": 0},
        "acknowledged": {"type": "integer", "minimum": 0},
        "resolved": {"type": "integer", "minimum": 0},
        "dismissed": {"type": "integer", "minimum": 0}
      },
      "additionalProperties": true
    }
  }
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_planner_feedback_schema.py -v`
Expected: 6 passed。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更将在 archive 阶段统一提交。

---

### Task 2: doctor category `planner-feedback`（S0–S3）

**Files:**
- Create: `skills/rdd-doctor/scripts/checks/planner_feedback_check.py`
- Modify: `skills/rdd-doctor/scripts/doctor_main.py`（`_CHECKERS` 加一项）
- Create: `tests/unit/test_doctor_planner_feedback_check.py`
- Read: `skills/rdd-doctor/scripts/checks/roadmap_backup_check.py:1-45`（同族 check 的写法）

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_doctor_planner_feedback_check.py
"""Tests for the doctor category `planner-feedback` (AC-3/4/5/6/11)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import doctor_main


def _seed(tmp_path: Path, data: dict) -> Path:
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    path = state / ".planner-feedback.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _entry(**overrides) -> dict:
    base = {
        "feedback_id": "pf-20261215-001",
        "kind": "unmapped_proposal",
        "severity": "warning",
        "status": "open",
        "fingerprint": "fp-1",
        "proposal": "demo",
        "theme": "",
        "related_adr_ids": [],
        "message": "m",
        "suggested_action": "a",
        "created_at": "2026-12-15T00:00:00+00:00",
        "last_seen_at": "2026-12-15T00:00:00+00:00",
        "acknowledged_at": None,
        "resolved_at": None,
        "resolved_by": None,
        "dismissed_at": None,
        "dismissed_by": None,
        "computed_from": {"state_revision": 1, "arch_handoff_revision": 0},
        "stale": False,
    }
    base.update(overrides)
    return base


def _doc(entries, summary=None) -> dict:
    return {
        "schema": "planner-feedback-v1",
        "version": 1,
        "owner": "rdd-planner",
        "feedbacks": entries,
        "summary": summary or {
            "open_critical": 0, "open_warning": len(entries),
            "open_info": 0, "acknowledged": 0, "resolved": 0, "dismissed": 0,
        },
    }


def _run(tmp_path: Path):
    findings, checked = doctor_main.aggregate_findings(category="planner-feedback")
    return findings, checked


def test_category_is_wired_and_reports_checked(monkeypatch, tmp_path):
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    findings, checked = doctor_main.aggregate_findings(category="planner-feedback")
    assert checked == ["planner-feedback"]
    assert findings == []


def test_corrupted_file_is_critical(monkeypatch, tmp_path):
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    (state / ".planner-feedback.json").write_text('{"schema": "planner-fe', encoding="utf-8")
    findings, _ = doctor_main.aggregate_findings(category="planner-feedback")
    assert any(f.snippet.startswith("S0:") and f.severity.name == "CRITICAL" for f in findings)


def test_malformed_entry_is_reported_with_id(monkeypatch, tmp_path):
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    bad = _entry(feedback_id="pf-bad-001")
    bad.pop("fingerprint")
    bad["from_builder"] = True
    _seed(tmp_path, _doc([bad]))
    findings, _ = doctor_main.aggregate_findings(category="planner-feedback")
    hits = [f for f in findings if f.snippet.startswith("S1:")]
    assert len(hits) == 1
    assert "pf-bad-001" in hits[0].snippet


def test_summary_mismatch_is_reported(monkeypatch, tmp_path):
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    _seed(tmp_path, _doc([_entry()], summary={
        "open_critical": 0, "open_warning": 0, "open_info": 0,
        "acknowledged": 0, "resolved": 0, "dismissed": 0,
    }))
    findings, _ = doctor_main.aggregate_findings(category="planner-feedback")
    assert any(f.snippet.startswith("S2:") for f in findings)


def test_category_not_in_any_gate():
    for name, gate in doctor_main._GATES.items():
        assert "planner-feedback" not in gate.get("categories", []), f"{name} 不该包含该 category"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_doctor_planner_feedback_check.py -v`
Expected: FAIL —— `aggregate_findings(category="planner-feedback")` 返回 `([], [])`（category 不存在），断言 `checked == ["planner-feedback"]` 失败。

- [ ] **Step 3: Write minimal implementation**

新建 `skills/rdd-doctor/scripts/checks/planner_feedback_check.py`（**显式 `json.load`，不得经 `read_planner_feedback`** —— 它把损坏吞成空 schema）：

```python
"""rdd-doctor category: planner-feedback (per add-planner-feedback-schema-and-doctor).

Checks `.rddf/state/.planner-feedback.json`:
- S0 (CRITICAL): file is corrupt (json.load raises) — must NOT be masked as "empty"
- S1 (WARNING): entry cannot be constructed as FeedbackEntry (missing / extra / bad enum)
- S2 (WARNING): summary counters disagree with the actual entries
- S3 (WARNING): schema file missing or top-level `schema` != "planner-feedback-v1"

Pure read-only; never writes the state file.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from doctor_render import Finding, Severity


def _feedback_path(project_root: Path) -> Path:
    return project_root / ".rddf" / "state" / ".planner-feedback.json"


def _schema_path(project_root: Path) -> Path:
    return project_root / "_lib" / "schemas" / "planner_feedback_schema.json"


def _constructible(entry: dict) -> bool:
    from _lib.planner_feedback import FeedbackEntry
    try:
        FeedbackEntry(**entry)
    except (TypeError, ValueError):
        return False
    return True


def _group_counts(entries: list) -> dict:
    counts = {"open_critical": 0, "open_warning": 0, "open_info": 0,
              "acknowledged": 0, "resolved": 0, "dismissed": 0}
    for e in entries:
        if e.get("status") == "open":
            sev = e.get("severity")
            if sev == "critical":
                counts["open_critical"] += 1
            elif sev == "warning":
                counts["open_warning"] += 1
            else:
                counts["open_info"] += 1
        elif e.get("status") in counts:
            counts[e["status"]] += 1
    return counts


def run(project_root: Path | None = None) -> List[Finding]:
    import os

    if project_root is None:
        project_root = Path(os.environ.get("RDDF_PROJECT_ROOT", "."))

    path = _feedback_path(project_root)
    if not path.is_file():
        return []

    findings: List[Finding] = []
    rel = str(path.relative_to(project_root))

    try:
        with path.open(encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        findings.append(Finding(
            severity=Severity.CRITICAL, category="planner-feedback", file=rel,
            line=None, snippet=f"S0: state file unreadable/corrupt: {exc}",
            fix_hint="back up .rddf/state/.planner-feedback.json, then repair it by hand",
        ))
        return findings

    entries = data.get("feedbacks") or []
    bad = [e for e in entries if not _constructible(e)]
    if bad:
        shown = bad[:10]
        listing = ", ".join(str(e.get("feedback_id", "?")) for e in shown)
        findings.append(Finding(
            severity=Severity.WARNING, category="planner-feedback", file=rel,
            line=None,
            snippet=(f"S1: {len(bad)} entr(ies) cannot be constructed as FeedbackEntry: "
                     f"{listing}" + (f" (+{len(bad) - 10} more)" if len(bad) > 10 else "")),
            fix_hint="remove the malformed entries or fix their fields",
        ))

    summary = data.get("summary") or {}
    actual = _group_counts(entries)
    if summary:
        diff = {k: (summary.get(k, 0), actual[k]) for k in actual if summary.get(k, 0) != actual[k]}
        if diff:
            detail = "; ".join(f"{k}: summary={s} actual={a}" for k, (s, a) in sorted(diff.items()))
            findings.append(Finding(
                severity=Severity.WARNING, category="planner-feedback", file=rel,
                line=None, snippet=f"S2: summary disagrees with entries — {detail}",
                fix_hint="recompute the file (rddf planner feedback --recompute) or fix summary by hand",
            ))

    schema_file = _schema_path(project_root)
    if not schema_file.is_file():
        findings.append(Finding(
            severity=Severity.WARNING, category="planner-feedback", file=rel,
            line=None, snippet="S3: schema file _lib/schemas/planner_feedback_schema.json is missing",
            fix_hint="add the schema file (per add-planner-feedback-schema-and-doctor)",
        ))
    elif data.get("schema") != "planner-feedback-v1":
        findings.append(Finding(
            severity=Severity.WARNING, category="planner-feedback", file=rel,
            line=None, snippet=f"S3: top-level schema = {data.get('schema')!r} (expected 'planner-feedback-v1')",
            fix_hint="align the file with the schema version",
        ))

    return findings
```

并在 `skills/rdd-doctor/scripts/doctor_main.py` 的 `_CHECKERS` 里加一行（**不要**加进 `_GATES`）：

```python
    "planner-feedback": "checks.planner_feedback_check.run",
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_doctor_planner_feedback_check.py tests/unit/test_doctor_main.py -v`
Expected: 全部 passed（`test_doctor_main.py` 的 1:1 结构断言自动跟随）。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 3: `_safe_summary` —— 统一 4 处条目构造

**Files:**
- Modify: `_lib/planner_feedback.py:182-253`（`acknowledge` / `resolve` / `dismiss` / `prune_resolved` 四处 `compute_summary([FeedbackEntry(**e) …])`）
- Create: `tests/unit/test_planner_feedback_safety.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_planner_feedback_safety.py
"""Data-safety tests for .planner-feedback.json handling (AC-7/8/9/12)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from _lib.planner_feedback import acknowledge_feedback, read_planner_feedback


def _entry(fid: str = "pf-ok-001") -> dict:
    return {
        "feedback_id": fid, "kind": "unmapped_proposal", "severity": "warning",
        "status": "open", "fingerprint": f"fp-{fid}", "proposal": "demo", "theme": "",
        "related_adr_ids": [], "message": "m", "suggested_action": "a",
        "created_at": "2026-12-15T00:00:00+00:00", "last_seen_at": "2026-12-15T00:00:00+00:00",
        "acknowledged_at": None, "resolved_at": None, "resolved_by": None,
        "dismissed_at": None, "dismissed_by": None,
        "computed_from": {"state_revision": 1, "arch_handoff_revision": 0},
        "stale": False,
    }


def _seed(tmp_path: Path, entries, summary=None) -> Path:
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    path = state / ".planner-feedback.json"
    doc = {
        "schema": "planner-feedback-v1", "version": 1, "owner": "rdd-planner",
        "feedbacks": entries,
        "summary": summary or {"open_critical": 0, "open_warning": len(entries), "open_info": 0,
                               "acknowledged": 0, "resolved": 0, "dismissed": 0},
    }
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def test_acknowledge_survives_one_malformed_entry(tmp_path, capsys):
    bad = _entry("pf-bad-001")
    bad.pop("fingerprint")
    bad["from_builder"] = True
    _seed(tmp_path, [_entry(), bad])
    ok = acknowledge_feedback(str(tmp_path), "pf-ok-001")
    assert ok is True
    err = capsys.readouterr().err
    assert "skipped 1" in err
    doc = json.loads((tmp_path / ".rddf" / "state" / ".planner-feedback.json").read_text())
    statuses = {e["feedback_id"]: e["status"] for e in doc["feedbacks"]}
    assert statuses["pf-ok-001"] == "acknowledged"
    assert "pf-bad-001" in statuses  # 畸形条目不被静默删除
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_safety.py::test_acknowledge_survives_one_malformed_entry -v`
Expected: FAIL —— `acknowledge_feedback` 抛 `TypeError`（`FeedbackEntry(**e)` 对多出的 `from_builder` 键报错）。

- [ ] **Step 3: Write minimal implementation**

在 `_lib/planner_feedback.py` 新增（放在 `compute_summary` 附近）：

```python
def _safe_summary(entries: list) -> tuple:
    """Build the summary from the entries that can be constructed.

    Returns ``(summary, skipped)``.  ``skipped`` counts entries that are
    structurally invalid (missing / extra keys, bad enum) — they stay in the
    file (they are evidence), they just do not contribute to the counters.
    """
    built = []
    skipped = 0
    for e in entries:
        try:
            built.append(FeedbackEntry(**e))
        except (TypeError, ValueError):
            skipped += 1
    return compute_summary(built), skipped


def _warn_skipped(skipped: int) -> None:
    if skipped:
        print(f"⚠ skipped {skipped} unparseable feedback entr(ies)", file=sys.stderr)
```

并把 4 处调用改成：

```python
    summary, skipped = _safe_summary(data["feedbacks"])
    data["summary"] = summary
    _warn_skipped(skipped)
```

（`acknowledge_feedback` / `resolve_feedback` / `dismiss_feedback` / `prune_resolved_feedback` 各一处；`prune_resolved_feedback` 用的是 `kept` 列表 ⇒ 同样走 `_safe_summary(kept)`。）

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_planner_feedback_safety.py -v`
Expected: passed。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 4: 损坏文件拒绝覆写（S0 的执行侧）

**Files:**
- Modify: `_lib/planner_feedback.py:357-376`（`recompute_planner_feedback`）+ 新增 `_read_feedback_raw()`
- Modify: `tests/unit/test_planner_feedback_safety.py`

- [ ] **Step 1: Write the failing test**

```python
def test_recompute_refuses_to_overwrite_corrupt_file(tmp_path, capsys):
    path = _seed(tmp_path, [_entry()])
    path.write_text('{"schema": "planner-fe', encoding="utf-8")
    before = path.read_bytes()
    with pytest.raises(RuntimeError):
        recompute_planner_feedback(str(tmp_path))
    assert path.read_bytes() == before
    assert "corrupt" in capsys.readouterr().err.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_safety.py::test_recompute_refuses_to_overwrite_corrupt_file -v`
Expected: FAIL —— 现状 recompute 不抛异常，且文件被**空 schema 覆写**（`before != after`）。

- [ ] **Step 3: Write minimal implementation**

在 `_lib/planner_feedback.py` 新增显式读取（**不**复用 `read_planner_feedback_unlocked`，它把损坏吞成空 schema）：

```python
def _read_feedback_raw(project_root: str) -> dict:
    """Read the feedback file, raising on corruption (never returns an empty schema).

    ``read_planner_feedback_unlocked`` swallows ``JSONDecodeError`` and returns
    an empty schema — which turns "the file is corrupt" into "the file has no
    entries", so a recompute would overwrite the whole thing.  This helper is
    the fail-closed counterpart.
    """
    path = _feedback_path(project_root)
    if not os.path.exists(path):
        return _empty_schema(project_root)
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        raise RuntimeError(
            f"planner feedback file is corrupt ({path}): {exc}; "
            "back it up and repair it by hand before recomputing"
        ) from exc
```

并把 `recompute_planner_feedback` 的 prior 读取改成它：

```python
    if prior is None:
        prior = _read_feedback_raw(state_root)
```

（`compute_planner_feedback` 内部同样改用它当 prior；`recompute_planner_feedback` 的 `except Exception` 兜底必须让 `RuntimeError` 冒泡而不是被吞 —— 检查 `:378-395` 的 `safe_recompute_planner_feedback`，它**应当**吞，但 `recompute_planner_feedback` 本体不得吞。）

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_planner_feedback_safety.py -v`
Expected: passed。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 5: 保留规则修正（D2）—— 外部追加的 open 条目不再被删

**Files:**
- Modify: `_lib/planner_feedback.py:592-594`（`compute_planner_feedback` 的合并段）
- Modify: `tests/unit/test_planner_feedback_safety.py`

- [ ] **Step 1: Write the failing test**

```python
def test_external_open_entry_survives_recompute(tmp_path):
    external = _entry("pf-ext-001")
    external["fingerprint"] = "fp-external-not-produced-now"
    _seed(tmp_path, [external])
    recompute_planner_feedback(str(tmp_path))
    doc = read_planner_feedback(str(tmp_path))
    ids = {e["feedback_id"] for e in doc["feedbacks"]}
    assert "pf-ext-001" in ids
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_safety.py::test_external_open_entry_survives_recompute -v`
Expected: FAIL —— 现状只保留 `resolved`/`dismissed` ⇒ 该条目被删。

- [ ] **Step 3: Write minimal implementation**

`_lib/planner_feedback.py:592-594` 的保留段改为：

```python
    for fp, prior_e in prior_entries.items():
        if fp not in new_fps:
            # Keep every entry this round did not produce — including
            # externally appended `open` ones (ADR-0043 §5 routes builder
            # `ac-fail` entries into this very file).  The old rule kept
            # only resolved/dismissed, which silently deleted them on the
            # next recompute.
            merged.append(prior_e)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_planner_feedback_safety.py tests/unit/test_planner_feedback_resolved_revival.py -v`
Expected: passed（既有 revival 语义用例仍绿：fingerprint 命中时 `resolved` 仍会被复活为 `open`，那是**另一条**路径）。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 6: `--recompute` 收敛到单临界区

**Files:**
- Modify: `_lib/cli/planner_cmd.py:255-258`
- Modify: `tests/unit/test_planner_feedback_safety.py`

- [ ] **Step 1: Write the failing test**

```python
def test_recompute_branch_uses_single_critical_section():
    src = (Path(__file__).resolve().parents[2] / "_lib" / "cli" / "planner_cmd.py").read_text()
    branch = src.split('if ns.recompute:')[1].split("return 0")[0]
    assert "recompute_planner_feedback" in branch
    assert "write_planner_feedback" not in branch
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_safety.py::test_recompute_branch_uses_single_critical_section -v`
Expected: FAIL —— 现状分支里是 `compute_planner_feedback()` + `write_planner_feedback()`。

- [ ] **Step 3: Write minimal implementation**

`_lib/cli/planner_cmd.py` 的 `--recompute` 分支改为：

```python
            if ns.recompute:
                from _lib.planner_feedback import recompute_planner_feedback
                try:
                    recompute_planner_feedback(str(project_root))
                except RuntimeError as exc:
                    sys.stderr.write(f"ERROR: {exc}\n")
                    return 1
                sys.stdout.write("✓ Recomputed planner feedback\n")
                return 0
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_planner_feedback_safety.py -v`
Expected: passed。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 7: 并发与锁纪律（AC-10 / AC-13）

**Files:**
- Create: `tests/unit/test_planner_feedback_concurrency.py`
- Read: `tests/unit/test_planner_feedback_lifecycle_atomic.py:133-139`（50 线程范式）

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_planner_feedback_concurrency.py
"""Concurrency + lock-discipline guards (AC-10 / AC-13)."""
from __future__ import annotations

import json
from pathlib import Path
from threading import Thread

from _lib.planner_feedback import acknowledge_feedback, read_planner_feedback


def _seed(tmp_path: Path, n: int = 20) -> Path:
    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    entries = [{
        "feedback_id": f"pf-{i:03d}", "kind": "unmapped_proposal", "severity": "warning",
        "status": "open", "fingerprint": f"fp-{i}", "proposal": "demo", "theme": "",
        "related_adr_ids": [], "message": "m", "suggested_action": "a",
        "created_at": "2026-12-15T00:00:00+00:00", "last_seen_at": "2026-12-15T00:00:00+00:00",
        "acknowledged_at": None, "resolved_at": None, "resolved_by": None,
        "dismissed_at": None, "dismissed_by": None,
        "computed_from": {"state_revision": 1, "arch_handoff_revision": 0}, "stale": False,
    } for i in range(n)]
    path = state / ".planner-feedback.json"
    path.write_text(json.dumps({
        "schema": "planner-feedback-v1", "version": 1, "owner": "rdd-planner",
        "feedbacks": entries,
        "summary": {"open_critical": 0, "open_warning": n, "open_info": 0,
                    "acknowledged": 0, "resolved": 0, "dismissed": 0},
    }), encoding="utf-8")
    return path


def test_concurrent_acknowledge_keeps_every_entry(tmp_path):
    _seed(tmp_path, 20)
    errors = []

    def worker(i: int) -> None:
        try:
            acknowledge_feedback(str(tmp_path), f"pf-{i:03d}")
        except Exception as exc:  # pragma: no cover - surfaced via errors list
            errors.append(exc)

    threads = [Thread(target=worker, args=(i,)) for i in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    doc = read_planner_feedback(str(tmp_path))
    assert len(doc["feedbacks"]) == 20  # 条目总数守恒


def test_lock_functions_do_not_nest_public_read_write():
    src = (Path(__file__).resolve().parents[2] / "_lib" / "planner_feedback.py").read_text()
    # 锁内的调用只允许 *_unlocked 变体（FileLock 是 flock、不可重入）
    for fn in ("acknowledge_feedback", "resolve_feedback", "dismiss_feedback",
               "prune_resolved_feedback"):
        body = src.split(f"def {fn}(")[1].split("\ndef ")[0]
        assert "read_planner_feedback(" not in body, f"{fn} 在锁内调了公共 read"
        assert "write_planner_feedback(" not in body, f"{fn} 在锁内调了公共 write"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_concurrency.py -v`
Expected: FAIL —— 现状 4 处生命周期函数在锁内调 `read_planner_feedback()` / `write_planner_feedback()`（自锁风险）。

- [ ] **Step 3: Write minimal implementation**

把 4 处生命周期函数的锁内读写换成 `_read_feedback_raw()` / `_write_planner_feedback_unlocked()`：

```python
def acknowledge_feedback(project_root: str, feedback_id: str) -> bool:
    lock = _lock_path(project_root)
    with FileLock(lock, timeout=10.0):
        data = _read_feedback_raw(project_root)
        for e in data.get("feedbacks", []):
            if e.get("feedback_id") == feedback_id:
                e["status"] = "acknowledged"
                e["acknowledged_at"] = _now_iso()
                summary, skipped = _safe_summary(data["feedbacks"])
                data["summary"] = summary
                _write_planner_feedback_unlocked(project_root, data)
                _warn_skipped(skipped)
                return True
    return False
```

（`resolve` / `dismiss` / `prune` 同形；`prune` 的 prior 读取用 `_read_feedback_raw`，写用 `_write_planner_feedback_unlocked`。）

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_planner_feedback_concurrency.py tests/unit/test_planner_feedback_lifecycle_atomic.py -v`
Expected: passed（既有原子性用例仍绿）。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 8: 全量回归与本仓自检（AC-1/6/13 的整体验证）

**Files:**
- Modify: `tests/unit/test_planner_feedback_schema.py`（补「本仓零新增」断言，见 AC-6）

- [ ] **Step 1: Write the failing test**

```python
def test_current_repo_state_file_has_no_findings(monkeypatch):
    """AC-6: the new category must find nothing in this repo (0/0) — and prove it ran."""
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(_ROOT))
    findings, checked = doctor_main.aggregate_findings(category="planner-feedback")
    assert checked == ["planner-feedback"]
    assert findings == []
```

（放在 `tests/unit/test_doctor_planner_feedback_check.py` 更合适 —— 需 `import doctor_main`。）

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_doctor_planner_feedback_check.py -v`
Expected: 若实现正确则直接 passed（本步是**回归确认**，不是预期失败）。

- [ ] **Step 3: Write minimal implementation**

无需新代码 —— 本步只确认全仓现状与 AC-6 一致；若有 finding，说明 S1/S2 实现与现存文件不符，必须修实现（不是改期望）。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/ -q`
Expected: 全绿（当前基线 4068 passed / 3 skipped）。

Run: `./test.sh --gates`
Expected: 全绿（新增 doctor category **不进 gate** ⇒ 不影响；但 1:1 结构断言会跑）。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更在 archive 阶段统一提交。
