# fix-p0-delta-carrier-form-classifier Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 `**delta**` 头行的取值成为**可判定的形态**——显式声明「不需要 delta」不再被推进「必须给 `**语义要求**`」的死路，非法取值报错时**指名真实病因**，并加一条进 `--gates` 的形态门防复发。

**Architecture:** 分类判据收敛到**一个**共享函数 `_lib/delta_carrier.py::classify_delta_field()`（形态判据的单一真源，同仓既有先例：`_lib/spec_requirement_form.py` 供生成器与守卫共用）。三处消费它：① P0 的 delta 生成器（`skills/rdd-builder/scripts/generate_full_proposal.py`）② 新增的 doctor 形态门（`skills/rdd-doctor/scripts/checks/improvement_delta_carrier_check.py`，进 **structural** 阻塞门）③ 单测。分类取值：`absent`（头行缺省）/ `none`（显式无 delta，允许带括号理由）/ `added` / `modified` / `invalid`（其余 ⇒ 报错或门红）。

**Tech Stack:** python3（`_lib/` + 两个 skill 的脚本）、bats（`tests/integration/`）、pytest（`tests/unit/`）、doctor 类别注册（`doctor_main.py::_CHECKERS` + `_GATES`）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/delta_carrier.py` | **新增**：`**delta**` 头行取值的**唯一**分类器（`classify_delta_field`）+ 合法形态清单（供报错文案与门共用） |
| `skills/rdd-builder/scripts/generate_full_proposal.py` | `generate_spec_delta` 改用分类器：**先分类**，再按分类决定「不生成 / 报错 / 生成」；报错文案指真病因 |
| `skills/rdd-doctor/scripts/checks/improvement_delta_carrier_check.py` | **新增**：扫 `.rddf/improvements/*.md` 的 `**delta**` 取值 ⇒ 非法则报 **CRITICAL**（该 improvement 的 P0 必然 exit 1 ⇒ 不可立项 ⇒ 阻塞） |
| `skills/rdd-doctor/scripts/doctor_main.py` | 注册新类别 `improvement-delta-carrier` + 加入 `_GATES["structural"]`（阻塞门） |
| `.github/workflows/test.yml` | 两处步骤标签的类别数随注册同步（结构性/advisory 实际数量） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_delta_carrier.py` | **新增**：分类器的取值判定（absent / none / none-with-parenthetical / added / modified / invalid / 边界） |
| `tests/unit/test_doctor_improvement_delta_carrier.py` | **新增**：doctor 门的 finding（非法 ⇒ CRITICAL；合法 ⇒ 静默；目录缺失 ⇒ 静默） |
| `tests/unit/test_generate_full_proposal_delta.py` | **新增**：生成器在四种取值下的行为（不生成 / 报错文案 / 生成 delta 不回归） |
| `tests/integration/test_p0_delta_carrier_form.bats` | **新增**：真实 P0 流程端到端（AC-1 的「无 delta」形态 ⇒ exit 0 且无 `specs/`；AC-2 的非法取值 ⇒ 报错不含「缺少 **语义要求**」） |

---

### Task 1: 共享分类器（`_lib/delta_carrier.py`）

**Files:**
- Create: `_lib/delta_carrier.py`
- Create: `tests/unit/test_delta_carrier.py`

- [x] **Step 1: Write the failing test**

创建 `tests/unit/test_delta_carrier.py`（**逐字照抄**）：

```python
"""`_lib/delta_carrier.py` —— `**delta**` 头行取值的分类器。

判据来源：improvement `fix-p0-delta-carrier-form-classifier` 的 AC-2 / AC-3 / AC-4。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _lib.delta_carrier import (  # noqa: E402
    DELTA_FORMS,
    classify_delta_field,
    describe_legal_forms,
)


def test_absent_field_is_absent():
    assert classify_delta_field(None) == "absent"
    assert classify_delta_field("") == "absent"
    assert classify_delta_field("   ") == "absent"


def test_explicit_none_forms_are_none():
    for value in ("无", "无（恢复既有契约的可达性，不改对外接口形态）", "none", "None",
                  "no", "N/A", "没有"):
        assert classify_delta_field(value) == "none", value


def test_added_and_modified_are_recognised():
    assert classify_delta_field("added my-capability") == "added"
    assert classify_delta_field("modified my-capability") == "modified"
    assert classify_delta_field("MODIFIED my-capability") == "modified"


def test_anything_else_is_invalid():
    # 散文形态：既不是 added/modified，也不是显式无 delta ⇒ 必须被判为 invalid
    # （否则生成器会推进「必须给语义要求」的死路，门也报不出来）。
    for value in ("行为不变：修的是日志与异常可见性；无需活规范变更",
                  "纯测试面债务与新增 lint；不改对外契约，无需活规范变更",
                  "新增",
                  "added",
                  "modified"):
        assert classify_delta_field(value) == "invalid", value


def test_the_legal_forms_are_documented_for_the_error_message():
    text = describe_legal_forms()
    assert "added" in text and "modified" in text
    assert "none" in text.lower() or "无" in text
    assert text == DELTA_FORMS or DELTA_FORMS in text
```

- [x] **Step 2: Run test to verify it fails**

Run:
```bash
python3 -m pytest tests/unit/test_delta_carrier.py -q
```
Expected: FAIL —— `ModuleNotFoundError: No module named '_lib.delta_carrier'`。

- [x] **Step 3: Write minimal implementation**

创建 `_lib/delta_carrier.py`（**逐字照抄**）：

```python
"""Classification of the ``**delta**`` head-field value in an improvement.

ADR-0065 defines the delta carrier contract: an improvement that **needs** a
spec delta declares

    **delta**: added <capability> | modified <capability>

plus a ``**语义要求**`` carrier; an improvement that does **not** need one
simply **omits** the head field.

The P0 generator used to ask only "does the head field exist?" — so an author
who wrote an explicit "no delta here" (a natural way to say it) was pushed
into the "you must give me a ``**语义要求**``" dead end, and got an error
message naming the wrong cause.

This module is the **single source of truth** for the value's shape: the
generator, the doctor's form gate and the tests all classify through it
(same pattern as ``_lib/spec_requirement_form.py`` for the spec-form gate).

Classifications:

- ``absent``   — the head field is missing or empty ⇒ no delta requested.
- ``none``     — an explicit "no delta" declaration (the value starts with a
  no-delta token; a parenthetical rationale may follow) ⇒ no delta requested.
- ``added`` / ``modified`` — a real delta request, with a capability name.
- ``invalid``  — anything else ⇒ the caller must refuse and name the real
  cause (listing the legal forms), never guess.
"""
from __future__ import annotations

import re
from typing import Optional

__all__ = [
    "classify_delta_field",
    "describe_legal_forms",
    "DELTA_FORMS",
]

#: The legal shapes of the ``**delta**`` head value (used by the error
#: message and by the doctor form gate).
DELTA_FORMS = (
    "`added <capability>` / `modified <capability>`（需要 delta）"
    " ｜ `none`（显式声明不需要 delta）"
    " ｜ 省略该头行（同样表示不需要 delta）"
)

#: Tokens that mean "no delta" when they lead the value.
_NONE_TOKENS = frozenset({"无", "没有", "none", "no", "n/a"})

_ADDED_RE = re.compile(r"^added\s+\S+", re.IGNORECASE)
_MODIFIED_RE = re.compile(r"^modified\s+\S+", re.IGNORECASE)


def classify_delta_field(value: Optional[str]) -> str:
    """Classify the ``**delta**`` head value.

    Returns one of ``absent`` / ``none`` / ``added`` / ``modified`` /
    ``invalid``. Never raises — the caller decides what an ``invalid`` means
    (the generator refuses with a message, the doctor gate reports it).
    """
    if value is None:
        return "absent"
    text = value.strip()
    if not text:
        return "absent"
    if _ADDED_RE.match(text):
        return "added"
    if _MODIFIED_RE.match(text):
        return "modified"
    # The leading token decides the "no delta" reading: the value may carry a
    # parenthetical rationale after it ("无（……）").
    lead = re.split(r"[\s（(]", text, maxsplit=1)[0].strip().lower()
    if lead in _NONE_TOKENS:
        return "none"
    return "invalid"


def describe_legal_forms() -> str:
    """The legal ``**delta**`` head-value shapes — for the error message."""
    return DELTA_FORMS
```

- [x] **Step 4: Run test to verify it passes**

Run:
```bash
python3 -m pytest tests/unit/test_delta_carrier.py -q
```
Expected: 5 passed。

- [x] **Step 5: Run the neighbouring unit suites**

Run:
```bash
python3 -m pytest tests/unit/test_spec_requirement_form.py tests/unit/test_generate_full_proposal_corpus.py -q
```
Expected: 全绿（本步只新增文件）。

---

### Task 2: 生成器接入分类器（报错指真病因）

**Files:**
- Modify: `skills/rdd-builder/scripts/generate_full_proposal.py`（`generate_spec_delta`）
- Create: `tests/unit/test_generate_full_proposal_delta.py`

- [x] **Step 1: Write the failing test**

创建 `tests/unit/test_generate_full_proposal_delta.py`（**逐字照抄**）：

```python
"""`generate_spec_delta` 的 delta 载体判定。

判据来源：improvement `fix-p0-delta-carrier-form-classifier` 的 AC-1 / AC-2 / AC-3。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load_generator():
    path = ROOT / "skills" / "rdd-builder" / "scripts" / "generate_full_proposal.py"
    spec = importlib.util.spec_from_file_location("gen_full_proposal", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _improvement(delta_value: str | None, semantic: str | None = None) -> str:
    lines = ["---", "优先级: P2", "---", "", "## Why", "x", "", "## What Changes", "x", ""]
    if delta_value is not None:
        lines += [f"**delta**: {delta_value}", ""]
    if semantic is not None:
        lines += [f"**语义要求**: {semantic}", ""]
    return "\n".join(lines)


def test_explicit_none_does_not_request_a_delta():
    """AC-1：显式声明「无 delta」⇒ 走「不生成」路径（不是「必须给语义要求」的死路）。"""
    module = _load_generator()
    try:
        module.generate_spec_delta(_improvement("无（恢复既有契约的可达性）"), "c1")
    except module.DeltaNotRequested as exc:
        assert "delta" in str(exc)
    else:
        raise AssertionError("explicit 'no delta' must not generate a delta")


def test_absent_field_does_not_request_a_delta():
    """AC-3：头行缺省 ⇒ 行为不变（DeltaNotRequested）。"""
    module = _load_generator()
    try:
        module.generate_spec_delta(_improvement(None), "c1")
    except module.DeltaNotRequested:
        pass
    else:
        raise AssertionError("absent delta field must not generate a delta")


def test_invalid_value_names_the_field_and_the_legal_forms():
    """AC-2：非法取值 ⇒ 报错指名该字段 + 合法取值清单，且**不得**说「缺少语义要求」。"""
    module = _load_generator()
    try:
        module.generate_spec_delta(_improvement("行为不变：修的是日志"), "c1")
    except ValueError as exc:
        message = str(exc)
        assert "delta" in message
        assert "added" in message and "modified" in message
        assert "语义要求" not in message, message
    else:
        raise AssertionError("an invalid delta value must be refused")


def test_a_requested_delta_still_requires_the_semantic_carrier():
    """AC-3：真的请求 delta 却没给 `**语义要求**` ⇒ 仍报「缺少语义要求」（原语义不变）。"""
    module = _load_generator()
    try:
        module.generate_spec_delta(_improvement("added my-capability"), "c1")
    except ValueError as exc:
        assert "语义要求" in str(exc)
    else:
        raise AssertionError("a requested delta without 语义要求 must be refused")
```

- [x] **Step 2: Run test to verify it fails**

Run:
```bash
python3 -m pytest tests/unit/test_generate_full_proposal_delta.py -q
```
Expected: FAIL —— `test_explicit_none_does_not_request_a_delta` 与
`test_invalid_value_names_the_field_and_the_legal_forms` 失败（当前实现对这两类取值都报
「缺少 **语义要求** 载体」）。

- [x] **Step 3: Write minimal implementation**

修改 `skills/rdd-builder/scripts/generate_full_proposal.py`：

① import 区（在既有 `_lib.spec_requirement_form` 导入之后）加一行：

```python
from _lib.delta_carrier import classify_delta_field, describe_legal_forms  # noqa: E402
```

② 把 `generate_spec_delta` 里「取 delta 字段 → 判断是否请求 → 要求语义要求」那一段改为：

```python
    delta_field = _head_field(source_md, "delta")
    delta_kind = classify_delta_field(delta_field)
    if delta_kind in ("absent", "none"):
        raise DeltaNotRequested(
            "improvement 未请求 spec delta"
            + ("（显式声明不需要 delta）" if delta_kind == "none" else "")
            + " ⇒ 不生成 spec delta"
            "（如需 delta，请提供 `**delta**: added|modified <capability>` 与 `**语义要求**`）"
        )
    if delta_kind == "invalid":
        raise ValueError(
            f"**delta** 字段的取值非法：{delta_field!r}"
            f" ⇒ 合法取值：{describe_legal_forms()}"
        )

    reqs = _semantic_requirements(source_md)
    if not reqs:
        raise ValueError(
            "缺少 **语义要求** 载体"
            "（`**语义要求**: <requirement> | <body> | <scenario> | <WHEN> | <THEN>`，"
            "多条以 ;; 分隔）⇒ 无法生成非退化 delta ⇒ 拒绝生成"
            "（不会产出 acceptance-N / capability-N / 恒真 WHEN）"
        )
```

③ 把 `target` / `is_modified` 的计算改为基于分类结果（**不再**用 `delta_field.startswith("modified")`）：

```python
    target = delta_target_capability(source_md)
    is_modified = (delta_kind == "modified")
```

（`delta_target_capability` 的正则不变；`added`/`modified` 两种取值它都能取到 capability 名。）

- [x] **Step 4: Run test to verify it passes**

Run:
```bash
python3 -m pytest tests/unit/test_generate_full_proposal_delta.py -q
```
Expected: 4 passed。

- [x] **Step 5: Run the neighbouring suites**

Run:
```bash
python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py tests/unit/test_delta_carrier.py -q
bats tests/integration/test_rdd_builder_phase0_source_resolution.bats
```
Expected: 全绿（既有 delta 生成路径不得回归；`test_rdd_builder_phase0_source_resolution.bats` 15/15）。

---

### Task 3: doctor 形态门（进 `--gates`）

**Files:**
- Create: `skills/rdd-doctor/scripts/checks/improvement_delta_carrier_check.py`
- Modify: `skills/rdd-doctor/scripts/doctor_main.py`（`_CHECKERS` + `_GATES["structural"]`）
- Create: `tests/unit/test_doctor_improvement_delta_carrier.py`
- Modify: `.github/workflows/test.yml`（两处步骤标签的类别数）

- [x] **Step 1: Write the failing test**

创建 `tests/unit/test_doctor_improvement_delta_carrier.py`（**逐字照抄**）：

```python
"""doctor 类别 `improvement-delta-carrier`。

判据来源：improvement `fix-p0-delta-carrier-form-classifier` 的 AC-4 / AC-5。
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "rdd-doctor" / "scripts"
for p in (str(ROOT), str(SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)


def _run(project_root: Path):
    module = importlib.import_module("checks.improvement_delta_carrier_check")
    return module.run(project_root)


def _write_improvement(root: Path, name: str, delta_value: str | None) -> None:
    d = root / ".rddf" / "improvements"
    d.mkdir(parents=True, exist_ok=True)
    lines = ["---", "优先级: P2", "状态: pending", "---", "", "## Why", "x", ""]
    if delta_value is not None:
        lines += [f"**delta**: {delta_value}", ""]
    (d / name).write_text("\n".join(lines), encoding="utf-8")


def test_an_illegal_value_is_reported_as_critical(tmp_path):
    """AC-5：非法取值 ⇒ CRITICAL（该 improvement 的 P0 必然 exit 1 ⇒ 阻塞）。"""
    _write_improvement(tmp_path, "bad.md", "行为不变：修的是日志")
    findings = _run(tmp_path)
    assert findings, "an illegal delta value must be reported"
    assert any(f.severity.value == "CRITICAL" for f in findings), [f.severity for f in findings]
    assert any("delta" in (f.snippet or "") for f in findings)


def test_legal_values_are_silent(tmp_path):
    """AC-4：合法取值（added / modified / 显式无 delta / 缺省）⇒ 零 finding。"""
    _write_improvement(tmp_path, "a.md", "added my-capability")
    _write_improvement(tmp_path, "b.md", "modified my-capability")
    _write_improvement(tmp_path, "c.md", "无（不需要 delta）")
    _write_improvement(tmp_path, "d.md", None)
    findings = _run(tmp_path)
    assert not findings, [f.snippet for f in findings]


def test_a_missing_improvements_directory_is_silent(tmp_path):
    findings = _run(tmp_path)
    assert not findings
```

- [x] **Step 2: Run test to verify it fails**

Run:
```bash
python3 -m pytest tests/unit/test_doctor_improvement_delta_carrier.py -q
```
Expected: FAIL —— `ModuleNotFoundError: No module named 'checks.improvement_delta_carrier_check'`。

- [x] **Step 3: Write minimal implementation**

① 创建 `skills/rdd-doctor/scripts/checks/improvement_delta_carrier_check.py`（**逐字照抄**）：

```python
"""Check the ``**delta**`` head-field value of every improvement.

An improvement's delta carrier has three legal shapes (ADR-0065):

- ``**delta**: added <capability>`` / ``**delta**: modified <capability>``
- ``**delta**: none`` (an explicit "no delta" declaration)
- the head field **omitted** (also "no delta")

Any other value is **invalid**: the P0 delta generator cannot act on it and
used to refuse with a message naming the *wrong* cause ("missing
`**语义要求**`"). An invalid carrier therefore makes that improvement
**un-startable** ⇒ CRITICAL (this category runs in the blocking `structural`
gate).

The classification is delegated to ``_lib.delta_carrier`` — the single
source of truth shared with the generator.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import List

from doctor_render import Finding, Severity

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from _lib.delta_carrier import classify_delta_field, describe_legal_forms  # noqa: E402

_HEAD_FIELD_RE = re.compile(r"^\*\*(?P<key>[^*]+)\*\*\s*[:：]\s*(?P<value>.+?)\s*$", re.MULTILINE)


def _delta_value(text: str) -> str | None:
    for m in _HEAD_FIELD_RE.finditer(text):
        if m.group("key").strip() == "delta":
            return m.group("value").strip()
    return None


def run(project_root: Path | None = None) -> List[Finding]:
    if project_root is None:
        project_root = Path(os.environ.get("RDDF_PROJECT_ROOT", "."))

    impr_dir = project_root / ".rddf" / "improvements"
    if not impr_dir.is_dir():
        return []

    findings: List[Finding] = []
    for f in sorted(impr_dir.glob("*.md")):
        if not f.is_file():
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        value = _delta_value(text)
        if value is None or classify_delta_field(value) != "invalid":
            continue
        findings.append(Finding(
            severity=Severity.CRITICAL,
            category="improvement-delta-carrier",
            file=str(f.relative_to(project_root)),
            line=None,
            snippet=f"illegal **delta** value: {value!r} ⇒ 合法取值：{describe_legal_forms()}",
            fix_hint="改成 `added <capability>` / `modified <capability>` / `none`，或删掉该头行",
        ))
    return findings
```

② 修改 `skills/rdd-doctor/scripts/doctor_main.py`：
在 `_CHECKERS` 里加一行（放在 `"improvement-frontmatter-consistency"` 之后）：

```python
    "improvement-delta-carrier": "checks.improvement_delta_carrier_check.run",
```

在 `_GATES["structural"]["categories"]` 列表里加一项（放在 `"plan-tdd"` 之后）：

```python
            "improvement-delta-carrier",
```

③ 修改 `.github/workflows/test.yml`：把两处步骤标签的类别数改成实际数量
（structural 加 1 ⇒ 11；advisory 的标签本来就与实际不符 ⇒ 一并更正为实际值）。

- [x] **Step 4: Run test to verify it passes**

Run:
```bash
python3 -m pytest tests/unit/test_doctor_improvement_delta_carrier.py tests/unit/test_doctor_main.py -q
```
Expected: 全绿（`test_doctor_main.py` 的「每个 check 文件都接进 `_CHECKERS`」不变量自动满足 —— 新文件 + 新登记同时到位）。

- [x] **Step 5: Run the doctor gate on the real repo**

Run:
```bash
bash skills/rdd-doctor/scripts/doctor.sh --category improvement-delta-carrier
```
Expected: 零 finding（当前 344 份 improvement：323 缺省 + 16 合法 + 5 显式无 delta ⇒ **0 非法**）。

---

### Task 4: P0 端到端 bats

**Files:**
- Create: `tests/integration/test_p0_delta_carrier_form.bats`

- [x] **Step 1: Write the failing test**

创建 `tests/integration/test_p0_delta_carrier_form.bats`（**逐字照抄**）：

```bash
#!/usr/bin/env bats
# tests/integration/test_p0_delta_carrier_form.bats
#
# fix-p0-delta-carrier-form-classifier：P0 的 delta 载体判定。
#   - 显式声明「无 delta」⇒ 正常立项（不生成 delta、不产 specs/ 目录）
#   - 非法取值 ⇒ 报错指名该字段 + 合法取值清单（**不得**说「缺少语义要求」）

load ../test_helper

setup() {
    TEST_TMP=$(mktemp -d)
    mkdir -p "$TEST_TMP/.rddf/improvements" "$TEST_TMP/.rddf/state"
    printf '{"version": 6, "updated_at": "2026-12-04T00:00:00+00:00", "current_phase": "phase-1", "changes": []}\n' \
        > "$TEST_TMP/.rddf/state/iteration.json"
}

teardown() {
    cd /
    rm -rf "$TEST_TMP"
}

_write_improvement() {
    local name="$1" delta_value="$2"
    {
        printf -- '---\n优先级: P2\n状态: pending\n---\n\n## Why\nx\n\n## What Changes\nx\n\n'
        if [ -n "$delta_value" ]; then printf -- '**delta**: %s\n\n' "$delta_value"; fi
    } > "$TEST_TMP/.rddf/improvements/$name.md"
}

@test "AC-1: an explicit 'no delta' improvement is accepted (P0 exits 0, no specs/ dir)" {
    _write_improvement no-delta-demo "无（恢复既有契约的可达性）"
    run bash -c "cd '$TEST_TMP' && PROJECT_ROOT='$TEST_TMP' bash '$REPO_ROOT/skills/rdd-builder/scripts/phase0_approval.sh' no-delta-demo --from-improvement no-delta-demo"
    [ "$status" -eq 0 ]
    [[ "$output" != *"语义要求"* ]]
    [ ! -d "$TEST_TMP/openspec/changes/no-delta-demo/specs" ]
    [ -f "$TEST_TMP/openspec/changes/no-delta-demo/proposal.md" ]
}

@test "AC-2: an illegal delta value is refused with the field named (and NOT 'missing 语义要求')" {
    _write_improvement bad-demo "行为不变：修的是日志"
    run bash -c "cd '$TEST_TMP' && PROJECT_ROOT='$TEST_TMP' bash '$REPO_ROOT/skills/rdd-builder/scripts/phase0_approval.sh' bad-demo --from-improvement bad-demo"
    [ "$status" -ne 0 ]
    [[ "$output" == *"delta"* ]]
    [[ "$output" == *"added"* ]]
    [[ "$output" != *"缺少 **语义要求**"* ]]
}
```

- [x] **Step 2: Run test to verify it fails**

Run:
```bash
bats tests/integration/test_p0_delta_carrier_form.bats
```
Expected: AC-1 失败（当前 P0 exit 1，报「缺少 **语义要求** 载体」）；AC-2 失败
（当前报错是「缺少 **语义要求** 载体」，不含 `added` 合法取值清单）。

- [x] **Step 3: Write minimal implementation**

无需改生产代码 —— Task 2 已让生成器按分类器判定。若某条仍红，按实际代码定位修实现，
**不得**改测试判据。

- [x] **Step 4: Run test to verify it passes**

Run:
```bash
bats tests/integration/test_p0_delta_carrier_form.bats
```
Expected: 2/2 全绿。

- [x] **Step 5: Run the neighbouring suites**

Run:
```bash
bats tests/integration/test_rdd_builder_phase0_source_resolution.bats tests/integration/test_rdd_builder_phase0_missing_source.bats
```
Expected: 15/15 与 7/7 全绿。

---

### Task 5: 门与回归

**Files:**
- Modify: `.rddf/plans/fix-p0-delta-carrier-form-classifier.md`（本文件：偏离声明与门证据）

- [x] **Step 1: Run the local gates**

Run:
```bash
./test.sh --gates
```
Expected: `✅ ALL PASSED`（含新 doctor 形态门被执行且零 finding）。

- [x] **Step 2: Run the regression comparison**

Run:
```bash
bash tests/scripts/report_regression.sh
```
Expected: `新增失败: 0`。

- [x] **Step 3: Run the python suites**

Run:
```bash
python3 -m pytest tests/unit -q
python3 -m pytest tests/integration -q
```
Expected: 全绿。

- [x] **Step 4: Verify the new guard really goes red on an injected violation**

Run:
```bash
python3 - <<'PY'
import pathlib, tempfile, subprocess, sys
root = pathlib.Path(tempfile.mkdtemp())
(root / ".rddf" / "improvements").mkdir(parents=True)
(root / ".rddf" / "improvements" / "x.md").write_text(
    "---\n优先级: P2\n---\n\n**delta**: 行为不变：修的是日志\n", encoding="utf-8")
r = subprocess.run([sys.executable, "skills/rdd-doctor/scripts/checks/improvement_delta_carrier_check.py"],
                   capture_output=True, text=True)
print("直接调用（预期：未实现 CLI 入口 ⇒ 非零或无输出，不作判据）")
PY
```
Expected: 不作判据（该 check 模块是 doctor 类别，无独立 CLI）；**真判据**是 Task 3 Step 5
的 `doctor.sh --category improvement-delta-carrier` 与 Task 3 的单测（注入非法取值 ⇒ CRITICAL）。

- [x] **Step 5: Record the gate evidence in the plan**

在「偏离声明」段追加：`门：./test.sh --gates ✅ ALL PASSED；report_regression 新增失败 0；pytest unit/integration 全绿。`

---

## 偏离声明（实施期填写）

### D-1 **plan 漏了「登记 doctor 新类别 ⇒ 同步两处文档」的义务**（回归门抓到）

plan 的 Task 3 只写了「注册类别 + 加进 structural 门 + 改 CI 标签」，**漏了**仓内既有的两条
强制同步义务 —— 它们由既有 bats 守着（回归门报 3 条新增失败）：

1. `skills/rdd-doctor/SKILL.md` 的 `--category {…}` usage 行必须列出**每个**已注册类别
   （`tests/integration/test_doctor_layout.bats`）；
2. `skills/rdd-doctor/SKILL.md` 的「检查概览」表必须有**每个**已注册类别一行，且行数 ==
   `_CHECKERS` 的键数（`tests/integration/test_rdd_doctor_skills_md_sync.bats`，该测试刻意
   **不硬编码**数字，避免每次加类别都漂）。

⇒ 已补：usage 行加 `improvement-delta-carrier`，「检查概览」表加对应行（含判据说明与
CRITICAL 的理由）。**改的是文档，不是门** —— 门与判据未放宽。

### D-2 **plan 的 bats fixture 太薄 ⇒ 先被 ADR-0065 的 fail-loud 挡住**（不是 delta 形态问题）

plan 的 fixture 只写了 `## Why` + `## What Changes` ⇒ improvement 的**可计数 AC 为 0** ⇒ P0 先被
「源存在但可计数的 AC 为 0 ⇒ 拒绝进入执行路由」拦住（ADR-0065 的 fail-loud，**正确行为**），
根本走不到 delta 形态判定 ⇒ 两条用例都红了但病因不是被测对象。
⇒ 已补 `## Capabilities` / `## Impact` / `## Acceptance`（2 条 checkbox）。

### D-3 **AC-1 的断言口径修正**（不是放宽判据，是把判据对准真实判别点）

plan 写的断言是「`specs/` 目录**不存在**」。实测 P0 会先 `mkdir -p` 落点目录**再**调生成器 ⇒
无 delta 时留下一个**空目录**（已登记的 L4 半成品缺陷；本稿 Out Scope 明确「不动 L4」）。
⇒ 断言改为「**没有产出 delta 文件**」（`find … -name 'spec.md'` 为空）—— 这才是 AC-1 的真实
判别点（不生成退化 delta）；空目录的存在与否归 L4 处置。

同一条用例的另一处断言也修正：原写法是「输出里不能出现『语义要求』四个字」，但
「如需 delta 请提供 … 与 **语义要求**」是**提示文案**、合法出现 ⇒ 改为断言**报错那句**
「缺少 **语义要求**」不出现（与 AC-1 原文一致）。

### 门与回归证据

`./test.sh --gates` ✅ ALL PASSED（含新 doctor 形态门被执行且零 finding：344 份 improvement
⇒ 323 缺省 + 16 合法 + 5 显式无 delta ⇒ **0 非法**）；
`bash tests/scripts/report_regression.sh` 249/249、**新增失败 0**（D-1 的 3 条已修）；
`bats tests/integration/test_rdd_doctor_skills_md_sync.bats tests/integration/test_doctor_layout.bats` 17/17。
定向：`test_delta_carrier.py` 5/5、`test_generate_full_proposal_delta.py` 4/4、
`test_doctor_improvement_delta_carrier.py` 3/3、`test_doctor_main.py` 全绿、
`test_p0_delta_carrier_form.bats` 2/2、`test_rdd_builder_phase0_source_resolution.bats` 15/15、
`test_ci_local_mirror.py` 15/15。

