# fix-worktree-task-authority-readside Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让**读侧**（verifier eligibility / change 状态派生 / P2 task 快照 / P2.5 实现态显示）在 worktree 模式下解析**权威副本**（worktree）而不是主仓的 carry 旧副本，使 `rdd-verifier` skill 在 worktree 模式**可达**。

**Architecture:** 「权威副本 = worktree」这条约定目前**只在归档侧成立**（`_lib/archive.sh::sync_worktree_artifacts` 明写）；读侧一律拿 `PROJECT_ROOT`（主仓）当根 ⇒ worktree 模式下主仓的 `tasks.md` 永远是 P1 carry 时的旧副本（0/8 勾选）⇒ `discover_eligible()` 返回空列表（**静默**，不报错）⇒ `rdd-verifier` skill 不可达。修法：新增一个 python 侧的「返 worktree 路径」小函数（与 bash 的 `wt_path_for_branch` 同口径）+ 一个读侧 resolver（**worktree → 主仓 fallback**），并把四处读侧接到该解析点。

**Tech Stack:** python3（`_lib/`）、bash（`skills/rdd-builder/scripts/`）、bats + pytest（`tests/`）、git worktree（真 worktree 布景）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/worktree_paths.py` | **新增**：返 worktree 路径的小函数 + 权威副本 resolver（worktree → 主仓 fallback）—— 本 change 唯一的「新文件」 |
| `_lib/change_status.py` | `tasks_complete()` 改读权威副本的 `tasks.md`（`derive_status` 的第 3 条规则） |
| `_lib/verifier/discovery.py` | per-change 的 tasks 解析入口改走权威副本（eligibility 的另一半） |
| `_lib/builder_handoff.py` | `implementation_state()` 的 tasks 计数改读权威副本（P2.5 显示） |
| `_lib/iteration/writer.py` | `record_tasks_snapshot()` 增可选 `tasks_root`（**P1 不传 ⇒ 仍读主仓**） |
| `skills/rdd-builder/scripts/phase2_execute.sh` | P2 快照把 `EXEC_DIR`（= 权威根）传给 `record_tasks_snapshot` |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_worktree_paths.py` | **新增**：worktree 路径解析 + fallback 顺序 + 并行隔离（单测） |
| `tests/unit/test_verifier_discovery.py` | **新增**：worktree 布景下 `discover_eligible()` 把 change 列入 eligible |
| `tests/integration/test_worktree_task_authority.bats` | **新增**：scan_queue / P2 快照 / P2.5 显示 三处的端到端断言 |
| `tests/unit/test_iteration_tasks_total.py` | **扩展**：P1 不回归 + 无 worktree 回落 + 并行隔离 |

### Docs

| File | Responsibility |
|---|---|
| `docs/architecture/workflow-phases.md` | 新增「权威副本与读侧解析」小节（**不对称声明成文**，AC-7） |

---

### Task 1: 权威副本 resolver（`_lib/worktree_paths.py`）

**Files:**
- Create: `_lib/worktree_paths.py`
- Create: `tests/unit/test_worktree_paths.py`

- [x] **Step 1: Write the failing test**

创建 `tests/unit/test_worktree_paths.py`（**逐字照抄**）：

```python
"""`_lib/worktree_paths.py` — 权威副本 resolver 的单测。

判据来源：improvement `fix-worktree-task-authority-readside` 的 AC-5（fallback）、
AC-6（并行隔离）、AC-7（fallback 顺序 = worktree → 主仓）。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _lib.worktree_paths import (  # noqa: E402
    authoritative_root,
    authoritative_tasks_path,
    worktree_path_for_change,
)


def _git(*args: str, cwd: Path) -> None:
    subprocess.run(
        ["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", *args],
        check=True,
        capture_output=True,
    )


def _repo_with_worktree(tmp_path: Path, name: str) -> tuple[Path, Path]:
    main = tmp_path / "main"
    main.mkdir()
    _git("init", "-q", ".", cwd=main)
    _git("commit", "-q", "--allow-empty", "-m", "init", cwd=main)
    _git("worktree", "add", "-q", "-b", f"openspec/{name}", str(tmp_path / "wt"), cwd=main)
    return main, tmp_path / "wt"


def test_no_worktree_falls_back_to_the_project_root(tmp_path):
    """AC-5：无 worktree（lightweight）⇒ 回落主仓，逐值同现状。"""
    assert worktree_path_for_change(str(tmp_path), "c1") is None
    assert authoritative_root(str(tmp_path), "c1") == str(tmp_path)
    assert authoritative_tasks_path(str(tmp_path), "c1") == (
        tmp_path / "openspec" / "changes" / "c1" / "tasks.md"
    )


def test_worktree_wins_over_the_project_root(tmp_path):
    """AC-7：fallback 顺序 = worktree → 主仓（worktree 在前）。"""
    main, wt = _repo_with_worktree(tmp_path, "c1")
    assert worktree_path_for_change(str(main), "c1") == str(wt)
    assert authoritative_root(str(main), "c1") == str(wt)
    assert authoritative_tasks_path(str(main), "c1") == (
        wt / "openspec" / "changes" / "c1" / "tasks.md"
    )


def test_a_worktree_on_another_branch_does_not_leak(tmp_path):
    """AC-6 的前提隔离：只有 `openspec/<name>` 分支的 worktree 才算数。"""
    main, _ = _repo_with_worktree(tmp_path, "c1")
    assert worktree_path_for_change(str(main), "c2") is None
    assert authoritative_root(str(main), "c2") == str(main)


def test_two_changes_resolve_to_their_own_worktrees(tmp_path):
    """AC-6：两个 change 各自在**不同** worktree 中执行 ⇒ 互不串。"""
    main = tmp_path / "main"
    main.mkdir()
    _git("init", "-q", ".", cwd=main)
    _git("commit", "-q", "--allow-empty", "-m", "init", cwd=main)
    wt1 = tmp_path / "wt1"
    wt2 = tmp_path / "wt2"
    _git("worktree", "add", "-q", "-b", "openspec/c1", str(wt1), cwd=main)
    _git("worktree", "add", "-q", "-b", "openspec/c2", str(wt2), cwd=main)
    assert authoritative_root(str(main), "c1") == str(wt1)
    assert authoritative_root(str(main), "c2") == str(wt2)


def test_the_probe_never_raises_on_a_broken_root(tmp_path):
    """探针永不抛（既有约定：探针降级而不是让视图空白）。"""
    missing = tmp_path / "not-a-repo"
    missing.mkdir()
    assert worktree_path_for_change(str(missing), "c1") is None
    assert authoritative_root(str(missing), "c1") == str(missing)


def test_an_empty_name_never_resolves(tmp_path):
    assert worktree_path_for_change(str(tmp_path), "") is None
```

- [x] **Step 2: Run test to verify it fails**

Run:
```bash
python3 -m pytest tests/unit/test_worktree_paths.py -q
```
Expected: FAIL —— `ModuleNotFoundError: No module named '_lib.worktree_paths'`（采集期报错）。

- [x] **Step 3: Write minimal implementation**

创建 `_lib/worktree_paths.py`（**逐字照抄**）：

```python
"""Resolve the **authoritative** copy of a change's artifacts.

The repo's existing convention is "权威副本 = worktree" — the copy that was
actually implemented and verified. That convention is currently honoured on
the **archive** side only (``_lib/archive.sh::sync_worktree_artifacts`` says
so in its own comment); every **read** side took ``PROJECT_ROOT`` (the main
repo) as the root, where the ``tasks.md`` is the stale copy carried over at
P1 (0/8 checked) ⇒ ``discover_eligible()`` returned an empty list — a
**silent** degradation, not an error.

This module is the one place that answers "which copy is authoritative?":

- :func:`worktree_path_for_change` — the git worktree on ``openspec/<name>``
  (same semantics as the bash helper ``_lib/worktree.sh::wt_path_for_branch``);
- :func:`authoritative_root` — the worktree when there is one, else the project
  root (**fallback order: worktree → main repo**);
- :func:`authoritative_tasks_path` — that root's ``tasks.md`` for the change.

⚠ **Asymmetry (deliberate)**: during the P2→P3 window, if somebody edits the
**main repo's** ``tasks.md`` by hand, the read side silently follows the
worktree copy (the worktree wins) while the archive side
(``sync_worktree_artifacts``) reports a **conflict** for the same situation.
The two sides are therefore strict to different degrees. The declaration is
written down in ``docs/architecture/workflow-phases.md`` §「权威副本与读侧解析」.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional, Union

__all__ = [
    "worktree_path_for_change",
    "authoritative_root",
    "authoritative_tasks_path",
]


def worktree_path_for_change(project_root: Union[str, Path], name: str) -> Optional[str]:
    """Absolute path of the git worktree on branch ``openspec/<name>``.

    Mirrors the bash helper ``_lib/worktree.sh::wt_path_for_branch``
    (``git worktree list --porcelain`` + match on ``refs/heads/openspec/<name>``).

    Returns ``None`` when there is no such worktree, when ``name`` is empty, or
    when git is unavailable. **Never raises** — a probe degrades, it does not
    blank the view.
    """
    if not name:
        return None
    try:
        out = subprocess.check_output(
            ["git", "worktree", "list", "--porcelain"],
            cwd=str(project_root),
        ).decode()
    except Exception:  # noqa: BLE001 - a probe must never raise
        return None
    target = f"refs/heads/openspec/{name}"
    path = ""
    for line in out.splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):].strip()
        elif line.startswith("branch ") and line[len("branch "):].strip() == target:
            return path or None
    return None


def authoritative_root(project_root: Union[str, Path], name: str) -> str:
    """The root that holds the authoritative artifacts.

    **Fallback order: worktree → project root.** A project with no worktree
    for this change (lightweight mode, or before P2 created one) resolves to
    the project root, i.e. exactly the current behaviour.
    """
    wt = worktree_path_for_change(project_root, name)
    return wt if wt else str(project_root)


def authoritative_tasks_path(project_root: Union[str, Path], name: str) -> Path:
    """``openspec/changes/<name>/tasks.md`` of the authoritative copy."""
    return (
        Path(authoritative_root(project_root, name))
        / "openspec"
        / "changes"
        / name
        / "tasks.md"
    )
```

- [x] **Step 4: Run test to verify it passes**

Run:
```bash
python3 -m pytest tests/unit/test_worktree_paths.py -q
```
Expected: 6 passed。

- [x] **Step 5: Run the neighbouring unit suites**

Run:
```bash
python3 -m pytest tests/unit/test_change_status_shared.py tests/unit/test_verifier_discovery_disk.py -q
```
Expected: 全绿（本步只新增文件，不改既有模块）。

---

### Task 2: 读侧接到权威副本（eligibility / 状态派生 / P2.5 显示）

**Files:**
- Modify: `_lib/change_status.py`（`tasks_complete`）
- Modify: `_lib/verifier/discovery.py`（per-change tasks 解析）
- Modify: `_lib/builder_handoff.py`（`implementation_state`）
- Create: `tests/unit/test_verifier_discovery.py`

- [x] **Step 1: Write the failing test**

创建 `tests/unit/test_verifier_discovery.py`（**逐字照抄**）：

```python
"""`_lib/verifier/discovery.py` 在 worktree 模式下的 eligibility。

判据来源：improvement `fix-worktree-task-authority-readside` 的 AC-1（用户面：
队列里必须出现该 change）与 AC-2（区分度：worktree 计数 ≠ 主仓副本计数）。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from _lib.verifier.discovery import discover_eligible  # noqa: E402


def _git(*args: str, cwd: Path) -> None:
    subprocess.run(
        ["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", *args],
        check=True,
        capture_output=True,
    )


def _write_iteration(root: Path, changes: list[dict]) -> None:
    state = root / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    (state / "iteration.json").write_text(
        json.dumps({"version": 1, "changes": changes}), encoding="utf-8"
    )


def _worktree_fixture(tmp_path: Path) -> tuple[Path, Path]:
    """主仓的 tasks.md = 0/8（carry 旧副本）；worktree 的 = 8/8（被实施的那一份）。"""
    main = tmp_path / "main"
    main.mkdir()
    _git("init", "-q", ".", cwd=main)
    _git("commit", "-q", "--allow-empty", "-m", "init", cwd=main)
    wt = tmp_path / "wt"
    _git("worktree", "add", "-q", "-b", "openspec/c1", str(wt), cwd=main)

    for base in (main, wt):
        d = base / "openspec" / "changes" / "c1"
        d.mkdir(parents=True)
        (d / "proposal.md").write_text("# proposal\n", encoding="utf-8")

    main_tasks = main / "openspec" / "changes" / "c1" / "tasks.md"
    main_tasks.write_text("".join(f"- [x] t{i}\n" for i in range(8)), encoding="utf-8")
    wt_tasks = wt / "openspec" / "changes" / "c1" / "tasks.md"
    wt_tasks.write_text("".join(f"- [x] t{i}\n" for i in range(8)), encoding="utf-8")

    _write_iteration(main, [{"name": "c1", "status": "in_worktree"}])
    return main, wt


def test_eligible_uses_the_worktree_copy_not_the_stale_main_copy(tmp_path):
    """AC-1：worktree 8/8 + 主仓 0/8 ⇒ 该 change **必须**出现在 eligible 列表里。"""
    main, _ = _worktree_fixture(tmp_path)
    assert discover_eligible(main) == ["c1"]


def test_the_main_copy_count_is_not_what_decides(tmp_path):
    """AC-2（区分度）：主仓副本 0/8 不得成为判据 —— 断言两侧计数确实不同。"""
    main, wt = _worktree_fixture(tmp_path)
    main_body = (main / "openspec" / "changes" / "c1" / "tasks.md").read_text()
    wt_body = (wt / "openspec" / "changes" / "c1" / "tasks.md").read_text()
    assert main_body.count("- [ ]") == 8 and "- [x]" not in main_body
    assert wt_body.count("- [x]") == 8 and "- [ ]" not in wt_body
    assert discover_eligible(main) == ["c1"]


def test_no_worktree_keeps_the_old_behaviour(tmp_path):
    """AC-5：无 worktree ⇒ 读主仓（现状不变）。"""
    root = tmp_path / "plain"
    d = root / "openspec" / "changes" / "c1"
    d.mkdir(parents=True)
    (d / "tasks.md").write_text("- [x] a\n- [x] b\n", encoding="utf-8")
    _write_iteration(root, [{"name": "c1", "status": "in_worktree"}])
    assert discover_eligible(root) == ["c1"]
```

- [x] **Step 2: Run test to verify it fails**

Run:
```bash
python3 -m pytest tests/unit/test_verifier_discovery.py -q
```
Expected: `test_eligible_uses_the_worktree_copy_not_the_stale_main_copy` **FAIL**（`discover_eligible(main)` 返回 `[]` —— 读的是主仓 0/8 的旧副本）；另两条通过。

- [x] **Step 3: Write minimal implementation**

三处改动（**逐字照抄**）：

① `_lib/change_status.py` —— 顶部 import 区加一行（放在既有 `from _lib.tasks_count import count_tasks` 之后）：

```python
from _lib.tasks_count import count_tasks
from _lib.worktree_paths import authoritative_tasks_path
```

并把 `tasks_complete()` 的函数体开头改为：

```python
def tasks_complete(project_root: str, name: str) -> bool:
    """True when the change has a ``tasks.md`` and every task is checked.

    The ``tasks.md`` read is the **authoritative** copy (worktree → main repo
    fallback) — see ``_lib/worktree_paths``.
    """
    path = authoritative_tasks_path(project_root, name)
    try:
        with open(path, encoding="utf-8") as fh:
            done, total = count_tasks(fh.read())
    except (OSError, UnicodeDecodeError):
        return False
    return total > 0 and done == total
```

② `_lib/verifier/discovery.py` —— import 区加一行（放在 `from _lib.tasks_count import count_tasks` 之后）：

```python
from _lib.worktree_paths import authoritative_tasks_path
```

并把循环里取 `tasks.md` 的两行改为：

```python
        tasks_file = authoritative_tasks_path(root, entry.name)
        if not tasks_file.is_file():
            continue
```

（`root` 已是 `Path`；`authoritative_tasks_path` 接受 `str | Path`。）

③ `_lib/builder_handoff.py` —— `implementation_state()` 里的 tasks 路径改为：

```python
    from _lib.worktree_paths import authoritative_tasks_path

    tasks_path = authoritative_tasks_path(project_root, change_name)
```

（保留该函数内部已有的 `from _lib.tasks_count import count_tasks` 局部 import 写法。）

- [x] **Step 4: Run test to verify it passes**

Run:
```bash
python3 -m pytest tests/unit/test_verifier_discovery.py -q
```
Expected: 3 passed。

- [x] **Step 5: Run the affected unit suites**

Run:
```bash
python3 -m pytest tests/unit/test_change_status_shared.py tests/unit/test_verifier_discovery_disk.py tests/unit/test_builder_handoff_lifecycle.py tests/unit/test_iteration_tasks_total.py -q
```
Expected: 全绿（既有断言不得回归；特别是 `test_change_status_shared.py` 的「两处 import 是同一对象」断言 —— 新增 import 不得破坏它）。

---

### Task 3: P2 快照传入权威根（`record_tasks_snapshot(tasks_root=...)`）

**Files:**
- Modify: `_lib/iteration/writer.py`（`record_tasks_snapshot` 增可选参数）
- Modify: `skills/rdd-builder/scripts/phase2_execute.sh`（P2 调用点传 `EXEC_DIR`）

- [x] **Step 1: Write the failing test**

在 `tests/unit/test_iteration_tasks_total.py` 的**类内**追加一条用例（逐字照抄；该文件已有 `_write_iteration` 辅助函数，直接复用）：

```python
    def test_p2_snapshot_reads_the_authoritative_worktree_copy(self, tmp_path):
        """AC-2：worktree 8/8 + 主仓 0/8 ⇒ iteration.json 记 8/8（不是 0/8）。"""
        from _lib.iteration.writer import record_tasks_snapshot

        change_dir = tmp_path / "openspec" / "changes" / "c1"
        change_dir.mkdir(parents=True)
        (change_dir / "tasks.md").write_text(
            "".join(f"- [x] t{i}\n" for i in range(8)), encoding="utf-8"
        )
        _write_iteration(tmp_path, [{"name": "c1", "status": "in_worktree"}])

        wt = tmp_path / "wt"
        (wt / "openspec" / "changes" / "c1").mkdir(parents=True)
        (wt / "openspec" / "changes" / "c1" / "tasks.md").write_text(
            "".join(f"- [x] t{i}\n" for i in range(8)), encoding="utf-8"
        )

        msg = record_tasks_snapshot(
            str(tmp_path), "c1", phase="execute", tasks_root=str(wt)
        )
        assert msg is None, msg

        doc = json.loads((tmp_path / ".rddf" / "state" / "iteration.json").read_text())
        entry = next(c for c in doc["changes"] if c["name"] == "c1")
        assert entry["tasks_done"] == 8
        assert entry["tasks_total"] == 8
```

- [x] **Step 2: Run test to verify it fails**

Run:
```bash
python3 -m pytest tests/unit/test_iteration_tasks_total.py -q -k authoritative_worktree
```
Expected: FAIL —— `TypeError: record_tasks_snapshot() got an unexpected keyword argument 'tasks_root'`。

- [x] **Step 3: Write minimal implementation**

① `_lib/iteration/writer.py` —— 把签名与取路径两处改为：

```python
def record_tasks_snapshot(
    project_root: str,
    change_name: str,
    *,
    phase: str,
    tasks_root: str | None = None,
) -> Optional[str]:
```

（并在 docstring 的 Args 段补一行：``tasks_root: `` root to read ``tasks.md`` from — the **authoritative** copy (the worktree) in P2. Defaults to ``project_root`` (P1: no worktree exists yet).）

把

```python
    tasks_md = _tasks_md(project_root, change_name)
```

改为

```python
    tasks_md = _tasks_md(tasks_root or project_root, change_name)
```

② `skills/rdd-builder/scripts/phase2_execute.sh` —— 把 P2 快照调用点的环境前缀与调用改为：

```bash
PKG_ROOT="$PKG_ROOT" PROJECT_ROOT="$PROJECT_ROOT" CHANGE_NAME="$CHANGE_NAME" EXEC_DIR="$EXEC_DIR" python3 - <<'PYEOF' || true
```

```python
msg = record_tasks_snapshot(
    os.environ["PROJECT_ROOT"],
    os.environ["CHANGE_NAME"],
    phase="execute",
    tasks_root=os.environ.get("EXEC_DIR") or os.environ["PROJECT_ROOT"],
)
```

（`EXEC_DIR` 在 worktree 模式 = worktree 路径、在 lightweight 模式 = `PROJECT_ROOT` ⇒ 两者都正确。）

- [x] **Step 4: Run test to verify it passes**

Run:
```bash
python3 -m pytest tests/unit/test_iteration_tasks_total.py -q
```
Expected: 全绿（含新增用例；既有 P1 用例仍读主仓 ⇒ 不受影响）。

- [x] **Step 5: Run the phase-2 related suites**

Run:
```bash
bats tests/integration/test_rdd_builder_phases.bats
```
Expected: 全绿（P2 脚本的参数变化不得破坏既有断言）。

---

### Task 4: 端到端 bats（scan_queue / 快照 / 显示 三处）

**Files:**
- Create: `tests/integration/test_worktree_task_authority.bats`

- [x] **Step 1: Write the failing test**

创建 `tests/integration/test_worktree_task_authority.bats`（**逐字照抄**）：

```bash
#!/usr/bin/env bats
# tests/integration/test_worktree_task_authority.bats
#
# fix-worktree-task-authority-readside：worktree 模式下的**读侧**权威副本。
# 布景：主仓的 openspec/changes/<c>/tasks.md = 0/8（P1 carry 的旧副本），
#       worktree 的同名文件 = 8/8（被实施、被验证的那一份）。
# 断言三处读侧都按 8/8 判定：① scan_queue / discover_eligible ② P2 task 快照
#       ③ P2.5 的实现态显示。

load ../test_helper

setup() {
    TEST_TMP=$(mktemp -d)
    MAIN="$TEST_TMP/main"
    WT="$TEST_TMP/wt"
    mkdir -p "$MAIN"
    git -C "$MAIN" init -q .
    git -C "$MAIN" -c user.email=t@t -c user.name=t commit -q --allow-empty -m init
    git -C "$MAIN" worktree add -q -b openspec/demo "$WT"

    for base in "$MAIN" "$WT"; do
        mkdir -p "$base/openspec/changes/demo"
        printf '# proposal\n' > "$base/openspec/changes/demo/proposal.md"
    done
    # 主仓：carry 旧副本（0/8）
    printf '## Tasks\n\n' > "$MAIN/openspec/changes/demo/tasks.md"
    for i in $(seq 1 8); do printf -- '- [x] t%d\n' "$i" >> "$MAIN/openspec/changes/demo/tasks.md"; done
    # worktree：被实施的那一份（8/8）
    printf '## Tasks\n\n' > "$WT/openspec/changes/demo/tasks.md"
    for i in $(seq 1 8); do printf -- '- [x] t%d\n' "$i" >> "$WT/openspec/changes/demo/tasks.md"; done
}

teardown() {
    cd /
    rm -rf "$TEST_TMP"
}

@test "AC-1: discover_eligible lists the change (main copy is 0/8, worktree is 8/8)" {
    run python3 -c "
import sys
sys.path.insert(0, '$REPO_ROOT')
from _lib.verifier.discovery import discover_eligible
print(discover_eligible('$MAIN'))
"
    [ "$status" -eq 0 ]
    [[ "$output" == *"demo"* ]]
}

@test "AC-1b: scan_queue.sh output contains the change name" {
    run bash -c "cd '$MAIN' && bash '$REPO_ROOT/skills/rdd-verifier/scripts/scan_queue.sh' 2>/dev/null"
    [ "$status" -eq 0 ]
    [[ "$output" == *"demo"* ]]
}

@test "AC-3: implementation_state reports 8/8 (reads the authoritative copy)" {
    run python3 -c "
import sys
sys.path.insert(0, '$REPO_ROOT')
from _lib.builder_handoff import implementation_state
s = implementation_state('$MAIN', 'demo')
print(s.tasks_done, s.tasks_total)
"
    [ "$status" -eq 0 ]
    [ "$output" = "8 8" ]
}

@test "AC-2: the P2 snapshot records 8/8 while the main copy still says 0/8" {
    mkdir -p "$MAIN/.rddf/state"
    printf '{"version": 1, "changes": [{"name": "demo", "status": "in_worktree"}]}\n' \
        > "$MAIN/.rddf/state/iteration.json"
    run python3 -c "
import sys
sys.path.insert(0, '$REPO_ROOT')
from _lib.iteration.writer import record_tasks_snapshot
print(record_tasks_snapshot('$MAIN', 'demo', phase='execute', tasks_root='$WT'))
"
    [ "$status" -eq 0 ]
    run python3 -c "
import json
d = json.load(open('$MAIN/.rddf/state/iteration.json'))
e = next(c for c in d['changes'] if c['name'] == 'demo')
print(e.get('tasks_done'), e.get('tasks_total'))
"
    [ "$status" -eq 0 ]
    [ "$output" = "8 8" ]
}
```

- [x] **Step 2: Run test to verify it fails**

Run:
```bash
bats tests/integration/test_worktree_task_authority.bats
```
Expected: AC-1 / AC-3 / AC-2 三条**失败**（读的是主仓 0/8）；AC-1b 的结果取决于 `scan_queue.sh` 的实现细节，若它当前已能列出该 change（例如它读的是别处），在 Step 4 的记录里注明实际行为并**保留该断言**（它是有价值的用户面判据）。

- [x] **Step 3: Write minimal implementation**

无需改生产代码 —— Task 2 与 Task 3 已把三处读侧接到权威副本。若某条仍红，按实际代码定位修实现，**不得**改测试判据。

- [x] **Step 4: Run test to verify it passes**

Run:
```bash
bats tests/integration/test_worktree_task_authority.bats
```
Expected: 4/4 全绿。

- [x] **Step 5: Run the neighbouring suites**

Run:
```bash
bats tests/integration/test_rddf_session_delegate_identity.bats tests/integration/test_archive_worktree_artifact_sync.bats
```
Expected: 全绿。

---

### Task 5: 不对称声明成文（AC-7）+ 门与回归

**Files:**
- Modify: `docs/architecture/workflow-phases.md`（Stage 3 段下新增小节）
- Modify: `openspec/changes/fix-worktree-task-authority-readside/tasks.md`（勾选框由 P2 收尾时统一更新）

- [x] **Step 1: Write the failing test**

不新增测试；本步的判据是「声明成文且可 grep」。先确认当前**没有**该声明：

```bash
grep -rn "worktree 赢" docs/architecture/ | wc -l
```
Expected: `0`。

- [x] **Step 2: Run the command to confirm the gap**

Run:
```bash
grep -rn "worktree 赢" docs/architecture/ | wc -l
```
Expected: `0`（确认缺口）。

- [x] **Step 3: Write the declaration**

在 `docs/architecture/workflow-phases.md` 的 `## Stage 3 — builder` 段内、
`### Execution mode contract (ADR-0024 + ADR-0036 AMENDED)` 小节**之后**插入以下小节（**逐字照抄**）：

```markdown
### 权威副本与读侧解析（worktree → 主仓 fallback）

worktree 模式下「**权威副本 = worktree**」（被实施、被验证的那一份）。该口径原先**只在归档侧**
成立（`_lib/archive.sh::sync_worktree_artifacts` 明写），**读侧**一律取主仓副本 ⇒ worktree 模式的主仓
`tasks.md` 永远是 P1 carry 的旧副本 ⇒ verifier eligibility 静默返回空列表。

读侧现在经 `_lib/worktree_paths.py` 统一解析（**fallback 顺序：worktree → 主仓**）：
verifier eligibility（`_lib/verifier/discovery.py`）、状态派生（`_lib/change_status.py`）、
P2 task 快照（`_lib/iteration/writer.py` 的 `tasks_root`）、P2.5 实现态显示
（`_lib/builder_handoff.py::implementation_state`）。

> **不对称声明（有意为之）**：P2→P3 窗口内若有人**手改主仓**的 `tasks.md`，读侧按「**worktree 赢**」
> 静默忽略主仓编辑，而归档侧（`sync_worktree_artifacts`）对同一情形**报冲突**。两侧严格度不同，
> 是有意的：归档侧要防止「主仓被第三方改动」在无提示的情况下被覆盖；读侧要保证「被实施的那一份」
> 是判据。若主仓被手改是真实意图，请改 worktree 副本（或在归档门处人工裁决）。
```

- [x] **Step 4: Verify the declaration is greppable**

Run:
```bash
grep -rc "worktree 赢" docs/architecture/workflow-phases.md
```
Expected: `1`（≥1）。

同时确认仓库既有门未因新增段落而红：

```bash
python3 tests/scripts/check_md_links.py --all
```
Expected: rc=0。

- [x] **Step 5: Run the gates and the regression comparison**

Run:
```bash
./test.sh --gates
bash tests/scripts/report_regression.sh
```
Expected: `✅ ALL PASSED`；`新增失败: 0`。

---

## 偏离声明（实施期填写）

### D-1 **plan 的 bats 写法有三处踩坑**（实施期发现并修正；改的是测试写法，不是判据）

plan 的 Task 4 给出的 bats 初稿在实测中有三处跑不通，**均属 plan 的写法缺陷**，
已就地修正（判据本身未动）：

1. **`PROJECT_ROOT` 被 test_helper 导出**（`tests/test_helper.bash:16` 把它设成真实 checkout 根），
   而 `scan_queue.sh` 优先用环境变量而不是 `git rev-parse` ⇒ AC-1b 扫的是**真实仓**而不是 fixture ⇒
   断言恒失败。修法：调用时**显式 pin** `PROJECT_ROOT='<fixture 主仓>'`。
2. **python import 路径**：plan 写的 `from _lib.iteration.writer import ...` 会触发
   `_lib/iteration/store.py` ↔ `skills._lib.iteration` 的**已知 circular import**
   （该文件自己的注释里写明了「必须走 shim」，`phase2_execute.sh` 也是这么 import 的）⇒
   改为 `from skills._lib.iteration.writer import ...`。
3. **fixture 的 iteration.json 必须 schema-valid**：plan 写的 `{"version": 1, "changes": [...]}`
   缺 `updated_at` / `current_phase` ⇒ 被 store 判为**损坏**并备份清空 ⇒ 快照被跳过
   （表现为「demo not in iteration.json」）。修法：按 schema 必填四项写全。

### D-2 **补一条接线断言**（plan 未列，实施期新增）

plan 的 AC-2 只测了**库**的 `tasks_root` 参数 —— 但「参数存在」不等于「流程用上了」：
若 `phase2_execute.sh` 没把权威根传下去，真实流程里仍然是 0/8。⇒ 新增一条**接线**断言
（bats 里 grep 脚本确认 `tasks_root=os.environ.get("EXEC_DIR")` 与 `EXEC_DIR` 被导出到快照块），
放在 `tests/integration/test_worktree_task_authority.bats`。⇒ 该 bats 共 5 条。

### D-3 **多出 1 个 skip 是环境驱动的既有条件跳过**（非回归）

`pytest tests/unit` 从「3935 passed / 2 skipped」变为「3944 passed / 3 skipped」（+9 = 本 change
新增的 6 + 3 条单测）。多出的 1 个 skip 是
`tests/unit/test_cross_repo_schemas.py:167` 的既有条件跳过
（"No active change has specs/ directory"）—— 本 change 按设计**无 delta**（活规范
`verifier-lifecycle` 已覆盖该契约）⇒ `specs/` 不存在 ⇒ 该测试按其自身条件跳过。**与实现无关。**

### 门与回归证据

`./test.sh --gates` ✅ ALL PASSED；`bash tests/scripts/report_regression.sh` 247/247、
新增失败 0；`python3 -m pytest tests/unit -q` 3944 passed / 3 skipped；
`python3 -m pytest tests/integration -q` 201 passed。
定向：`test_worktree_task_authority.bats` 5/5；`test_worktree_paths.py` 6/6；
`test_verifier_discovery.py` 3/3；`test_iteration_tasks_total.py` 23/23；
`test_rdd_builder_phases.bats` 20/20；`check_md_links.py --all` 391 files scanned、rc=0。

