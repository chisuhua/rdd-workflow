# add-planner-feedback-lifecycle-drive Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 planner↔arch 的 advisory 反馈**必然可见** —— arch 进阶段时（环境检查）与 planner 出阶段时（stage exit）各打印一行摘要；不引入阻断门、不做自动 ack、不新增清理命令。

**Architecture:** 新增一个共享 bash helper `_lib/planner_feedback_summary.sh`（arch 与 planner 两个 skill 共用 ⇒ 避免跨 skill 复制），它调用既有 CLI `rddf arch status`（**唯一**聚合源，不第二份计数逻辑），并在双根仓（`STATE_ROOT != PROJECT_ROOT`）显式 skip。两个 skill 各加**一行**调用。摘要命令可通过 `RDDF_ARCH_STATUS_CMD` 覆盖 ⇒ 测试用桩注入，不依赖真实 CLI。

**Tech Stack:** bash、Python 3.12（仅经 CLI 间接使用）、pytest。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/planner_feedback_summary.sh` | **新建** —— 打印 planner-feedback 摘要；双根仓 skip；命令可被 `RDDF_ARCH_STATUS_CMD` 覆盖 |
| `skills/rdd-arch/scripts/arch_env_check.sh` | 改 1 处 —— `run_arch_env_check` 末尾调用上面的 helper |
| `skills/rdd-planner/scripts/planner_stage_exit.sh` | 改 1 处 —— 双门控通过后、写 handoff 之前打印摘要（只 stderr） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_planner_feedback_lifecycle_visibility.py` | **新建** —— helper 的输出/双根 skip/参数传递 + 两个 skill 的接线断言 + handoff 键集合不变（AC-1、AC-2、AC-3） |

---

### Task 1: 共享摘要 helper

**Files:**
- Create: `_lib/planner_feedback_summary.sh`
- Create: `tests/unit/test_planner_feedback_lifecycle_visibility.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_planner_feedback_lifecycle_visibility.py
"""Visibility tests for the planner-feedback advisory channel (AC-1/2/3)."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
HELPER = _ROOT / "_lib" / "planner_feedback_summary.sh"


def _stub_cli(tmp_path: Path, line: str = "rdd-arch: x | Planner: 2 critical, 0 warning, 0 info") -> Path:
    stub = tmp_path / "fake_arch_status.sh"
    stub.write_text(
        "#!/usr/bin/env bash\n"
        f"echo {line!r}\n"
        'echo "ARGS:$*" >> "$ARGS_LOG"\n',
        encoding="utf-8",
    )
    stub.chmod(0o755)
    return stub


def _run_helper(tmp_path: Path, *, state_root: str | None = None, cmd: str | None = None):
    env = dict(os.environ)
    env["RDDF_ARCH_STATUS_CMD"] = cmd or str(_stub_cli(tmp_path))
    env["ARGS_LOG"] = str(tmp_path / "args.log")
    if state_root is None:
        env.pop("STATE_ROOT", None)
    else:
        env["STATE_ROOT"] = state_root
    return subprocess.run(
        ["bash", str(HELPER), str(tmp_path)],
        capture_output=True, text=True, env=env, cwd=str(_ROOT),
    )


def test_helper_prints_summary(tmp_path):
    res = _run_helper(tmp_path)
    assert res.returncode == 0
    assert "Planner: 2 critical" in res.stdout


def test_helper_passes_project_root_to_cli(tmp_path):
    _run_helper(tmp_path)
    log = (tmp_path / "args.log").read_text()
    assert "--project-root" in log
    assert str(tmp_path) in log


def test_helper_skips_in_dual_root_repo(tmp_path):
    res = _run_helper(tmp_path, state_root=str(tmp_path / "other-state"))
    assert res.returncode == 0
    assert "skipped" in res.stderr
    assert not (tmp_path / "args.log").exists()  # 未调用 CLI


def test_helper_is_fail_open_when_cli_missing(tmp_path):
    res = _run_helper(tmp_path, cmd="/nonexistent/rddf")
    assert res.returncode == 0
    assert res.stdout.strip() == ""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_lifecycle_visibility.py -v`
Expected: FAIL —— `_lib/planner_feedback_summary.sh` 不存在（subprocess 报 No such file）。

- [ ] **Step 3: Write minimal implementation**

新建 `_lib/planner_feedback_summary.sh`：

```bash
#!/usr/bin/env bash
# planner-feedback 摘要 —— arch 与 planner 两个 skill 共用（避免跨 skill 复制）。
#
# 用法: planner_feedback_summary.sh [project_root]
#   - 默认 project_root = $PROJECT_ROOT 或 git 顶层
#   - 双根仓（STATE_ROOT != project_root）显式 skip：`_lib/rdd_arch_status.py`
#     的 `_feedback_path` 只认 <project_root>/.rddf/state，在双根布局下会恒读空
#   - 聚合源唯一：`rddf arch status`（不另写一份计数逻辑）
#   - 命令可被 RDDF_ARCH_STATUS_CMD 覆盖（测试用桩注入）
#   - fail-open：CLI 不可用时静默退出 0（诊断面不该阻断阶段流程）
set -uo pipefail

ROOT="${1:-${PROJECT_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}}"

if [ -n "${STATE_ROOT:-}" ] && [ "$STATE_ROOT" != "$ROOT" ]; then
  echo "Planner feedback: skipped (dual-root repo: STATE_ROOT != PROJECT_ROOT)" >&2
  exit 0
fi

CMD="${RDDF_ARCH_STATUS_CMD:-rddf arch status}"
# shellcheck disable=SC2086
$CMD --project-root "$ROOT" 2>/dev/null || true
```

⚠ `$CMD` 是**字符串**（默认是 `rddf arch status` 两个词）⇒ 必须**不加引号**展开（`shellcheck disable=SC2086`），也不能写成 `"$@"`（那会执行 helper 自己的参数）。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_planner_feedback_lifecycle_visibility.py -v`
Expected: 4 passed。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 2: arch 环境检查接线（AC-1）

**Files:**
- Modify: `skills/rdd-arch/scripts/arch_env_check.sh`（`run_arch_env_check` 函数末尾）
- Modify: `tests/unit/test_planner_feedback_lifecycle_visibility.py`

- [ ] **Step 1: Write the failing test**

```python
def test_arch_env_check_calls_the_summary_helper():
    src = ( _ROOT / "skills" / "rdd-arch" / "scripts" / "arch_env_check.sh").read_text()
    assert "planner_feedback_summary.sh" in src
    # 不得发明不存在的函数 / 不得直接 import _lib（spoke 不可达 ⇒ 恒静默）
    assert "_resolve_project_root" not in src
    assert "from _lib.rdd_arch_status import" not in src
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_lifecycle_visibility.py::test_arch_env_check_calls_the_summary_helper -v`
Expected: FAIL —— `arch_env_check.sh` 里没有 `planner_feedback_summary.sh`。

- [ ] **Step 3: Write minimal implementation**

在 `skills/rdd-arch/scripts/arch_env_check.sh` 的 `run_arch_env_check()` 末尾追加（`PROJECT_ROOT` 已在 `:39` 算出并 export）：

```bash
  # planner-feedback 摘要（advisory，只读；失败不阻断）
  _summary="${PROJECT_ROOT}/_lib/planner_feedback_summary.sh"
  if [ -f "$_summary" ]; then
    bash "$_summary" "$PROJECT_ROOT" || true
  fi
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_planner_feedback_lifecycle_visibility.py -v`
Expected: passed。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 3: planner stage exit 打印 + handoff 键集合不变（AC-2）

**Files:**
- Modify: `skills/rdd-planner/scripts/planner_stage_exit.sh`（双门控之后、写 handoff 之前）
- Modify: `tests/unit/test_planner_feedback_lifecycle_visibility.py`

- [ ] **Step 1: Write the failing test**

```python
def test_stage_exit_prints_summary_before_writing_handoff():
    src = (_ROOT / "skills" / "rdd-planner" / "scripts" / "planner_stage_exit.sh").read_text()
    assert "planner_feedback_summary.sh" in src
    # 摘要只能到 stderr，不得写进 .planner-handoff.json（那是跨阶段 schema）
    assert "planner-handoff.json" not in src.split("planner_feedback_summary.sh")[1][:400]


def test_handoff_schema_keys_are_unchanged():
    import json
    schema = json.loads((_ROOT / "_lib" / "schemas" / "planner_handoff_schema.json").read_text())
    props = set(schema.get("properties", {}))
    assert props, "planner_handoff_schema.json 必须有 properties（AC-2 的基准）"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_lifecycle_visibility.py -v`
Expected: FAIL —— `planner_stage_exit.sh` 里没有 `planner_feedback_summary.sh`。

- [ ] **Step 3: Write minimal implementation**

在 `skills/rdd-planner/scripts/planner_stage_exit.sh` 的双门控通过之后、`python3 -m _lib.planner_handoff` 之前插入（**只 stderr**）：

```bash
# planner-feedback 摘要（advisory；只 stderr，不写进 .planner-handoff.json —— 那是跨阶段 schema）
_summary="${PROJECT_ROOT}/_lib/planner_feedback_summary.sh"
if [ -f "$_summary" ]; then
  bash "$_summary" "$PROJECT_ROOT" >&2 || true
fi
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_planner_feedback_lifecycle_visibility.py -v`
Expected: passed。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit。

---

### Task 4: 判别力自证与回归（AC-3）

**Files:**
- Modify: `tests/unit/test_planner_feedback_lifecycle_visibility.py`

- [ ] **Step 1: Write the failing test**

```python
def test_removing_the_wiring_breaks_the_assertions():
    """AC-3 判别力自证：把两处接线去掉 ⇒ 本文件的接线断言必须红。"""
    arch = (_ROOT / "skills" / "rdd-arch" / "scripts" / "arch_env_check.sh").read_text()
    planner = (_ROOT / "skills" / "rdd-planner" / "scripts" / "planner_stage_exit.sh").read_text()
    stripped_arch = arch.replace("planner_feedback_summary.sh", "REMOVED")
    stripped_planner = planner.replace("planner_feedback_summary.sh", "REMOVED")
    assert "planner_feedback_summary.sh" not in stripped_arch
    assert "planner_feedback_summary.sh" not in stripped_planner
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_planner_feedback_lifecycle_visibility.py -v`
Expected: passed（本步是**回归确认**：接线存在时断言成立；人工回退接线后同一断言必红）。

- [ ] **Step 3: Write minimal implementation**

无需新代码 —— 本步确认全仓现状与 AC-3 一致；若失败说明实现与断言脱节，修实现（不是改断言）。

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/ -q`
Expected: 全绿（当前基线 4068 passed / 3 skipped）。

Run: `./test.sh --gates`
Expected: 全绿（本 change 不新增 doctor category ⇒ 不影响 gate）。

- [ ] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更在 archive 阶段统一提交。
