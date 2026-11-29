# fix-worktree-root-resolver-contract Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让三个项目根 resolver（python CLI / python skill wrapper / bash helper）在 linked worktree 内返回同一个 **canonical root（主仓根）**，并把测试期望值从「代码所在树」改为「canonical root 派生」——解除 worktree 模式的提交死锁与 state 分裂。

**Architecture:** 不引入新概念，只把 bash helper 的分支结构对齐 `_lib/worktree.sh::main_repo_root()`（submodule 优先 → `--git-common-dir` 三 case + 兜底），并把**测试期望值来源**从 `Path(__file__).parents[2]` / `${PROJECT_ROOT}` 换成**测试侧独立实现**的 canonical-root 派生器（不得 import 被测实现）。两份逐字节相同的 `orchestrator_entry.sh` 副本由「改一份 + 拷贝 + 一致性断言」锁住。**本 change 无 delta**（`skip_specs: true`），spec 侧归段 2。

**Tech Stack:** bash（BATS）、python 3.12（pytest）、git worktree、openspec 1.14.3。

**参考：** `openspec/changes/fix-worktree-root-resolver-contract/design.md`（D-1…D-13 是本 plan 的裁决依据）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/orchestrator_entry.sh` | bash helper：canonical root 三分支（**本 change 的主实现**） |
| `skills/_lib/orchestrator_entry.sh` | 上一行的逐字节副本（全局安装面由 `install.sh` 装这份） |
| `_lib/_resolve_project_root_contract.yaml` | SSOT：`invariant_git_probe` 改为按上下文表述 |
| `_lib/cli/__main__.py` | 只改 docstring 行为矩阵（`:76` 的子模块分支 `--show-toplevel` **不动**） |
| `_lib/_python_resolve_project_root.py` | 只改 docstring（去掉 "toplevel probe" 表述） |
| `docs/adr/ADR-0033-*.md` | In Scope 补第三个实现；删掉对不存在文件的引用（措辞级，不改决策） |
| `skills/_lib/README.md` | 「已知语义边界」段补 bash helper 已对齐 + 符号链接 cwd 的边界 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/_canonical_root.py` | 测试侧 canonical-root 派生器（**独立实现**，不得 import 被测实现） |
| `tests/unit/test_canonical_root_helper.py` | 派生器自身的单测（主仓 / worktree / 非 git 三态） |
| `tests/unit/test_resolve_project_root_worktree_guard.py` | AC1 守卫：linked worktree 内三实现 == 主仓根；teardown 双清理 |
| `tests/unit/test_resolve_project_root_contract_python.py` | 期望值来源改造 + 重命名 + `/tmp` → `tmp_path` |
| `tests/unit/test_skills_lib_python_resolve_project_root.py` | 期望值来源改造 |
| `tests/unit/test_orchestrator_entry_copies_identical.py` | AC4：两份副本逐字节一致 |
| `tests/unit/test_resolve_project_root_toplevel_allowlist.py` | AC2：`toplevel` 命中的 allowlist 判据 |
| `tests/test_helper.bash` | 新增 `canonical_root()` 与 `CANONICAL_ROOT` |
| `tests/unit/test_resolve_project_root_contract_bash.sh` | 期望值来源改造 + 两处 `/tmp` → `mktemp -d` |

---

### Task 1: 测试侧 canonical-root 派生器

**Files:**
- Create: `tests/unit/_canonical_root.py`
- Create: `tests/unit/test_canonical_root_helper.py`

- [x] **Step 1: Write the failing test**

`tests/unit/test_canonical_root_helper.py`：

```python
"""派生器自身的单测：主仓 / linked worktree / 非 git 三态。"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _canonical_root import canonical_root  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


def test_canonical_root_of_main_repo_is_repo_root():
    assert canonical_root(REPO) == REPO.resolve()


def test_canonical_root_in_linked_worktree_is_main_root(tmp_path):
    wt = tmp_path / "wt"
    proc = subprocess.run(
        ["git", "-C", str(REPO), "worktree", "add", "--detach", str(wt), "HEAD"],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        pytest.skip(f"git worktree add 不可用: {proc.stderr[:200]}")
    try:
        assert canonical_root(wt) == REPO.resolve()
    finally:
        subprocess.run(["git", "-C", str(REPO), "worktree", "remove", "--force", str(wt)],
                       capture_output=True, text=True)
        subprocess.run(["git", "-C", str(REPO), "worktree", "prune"], capture_output=True, text=True)


def test_canonical_root_outside_git_is_start_dir(tmp_path):
    assert canonical_root(tmp_path) == tmp_path.resolve()
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_canonical_root_helper.py -q --tb=line`
Expected: FAIL with `ModuleNotFoundError: No module named '_canonical_root'`

- [x] **Step 3: Write minimal implementation**

`tests/unit/_canonical_root.py`：

```python
"""测试侧 canonical root 派生器（**独立实现** —— 不得 import 被测实现，否则自证）。

按 ADR-0033 的三分支：submodule ⇒ 自身根；主仓 / linked worktree ⇒ 主仓根；非 git ⇒ 起始目录。
实现刻意不复用 `_lib/worktree.sh::main_repo_root()` 或任何被测 resolver。
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path


def _git(start_dir: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(start_dir), *args], capture_output=True, text=True, timeout=10
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def canonical_root(start_dir: Path | str) -> Path:
    """canonical root（realpath 归一）。"""
    start = Path(start_dir)
    if _git(start, "rev-parse", "--show-superproject-working-tree"):
        toplevel = _git(start, "rev-parse", "--show-toplevel")
        return Path(os.path.realpath(toplevel or start))
    common = _git(start, "rev-parse", "--git-common-dir")
    if not common:
        return Path(os.path.realpath(start))
    common_path = Path(common)
    if not common_path.is_absolute():
        common_path = start / common_path
    text = str(common_path)
    if text.endswith("/.git"):
        root = common_path.parent
    elif "/.git/worktrees/" in text:
        root = common_path.parent.parent
    else:
        root = common_path.parent
    return Path(os.path.realpath(root))
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_canonical_root_helper.py -q --tb=line`
Expected: PASS（3 passed；worktree 用例若环境不支持 git worktree 则 skip）

- [x] **Step 5: Defer commit**

按仓库约定，execute 阶段不逐任务 commit；所有变更在 archive 阶段统一提交。

---

### Task 2: bash helper 对齐 canonical root（主实现）

**Files:**
- Modify: `_lib/orchestrator_entry.sh:33-44`（`_resolve_project_root`）
- Modify: `skills/_lib/orchestrator_entry.sh:33-44`（逐字节副本）
- Create: `tests/unit/test_resolve_project_root_worktree_guard.py`

- [x] **Step 1: Write the failing test**

`tests/unit/test_resolve_project_root_worktree_guard.py`：

```python
"""AC1 守卫：linked worktree 内，三个 resolver 都必须返回主仓根。

teardown 双清理（remove --force + prune）—— 残留的 <main>/.git/worktrees/<name>
会影响 `git worktree list --porcelain` 驱动的 wt_path_for_branch（D-10）。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _canonical_root import canonical_root  # noqa: E402

MAIN_ROOT = canonical_root(Path(__file__).resolve().parents[2])


@pytest.fixture(scope="session")
def linked_worktree(tmp_path_factory):
    if shutil.which("git") is None:
        pytest.skip("git 不可用（D-9 skip-not-fail）")
    wt = tmp_path_factory.mktemp("wt") / "linked"
    proc = subprocess.run(
        ["git", "-C", str(MAIN_ROOT), "worktree", "add", "--detach", str(wt), "HEAD"],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        pytest.skip(f"git worktree add 不可用: {proc.stderr[:200]}")
    try:
        yield wt
    finally:
        subprocess.run(
            ["git", "-C", str(MAIN_ROOT), "worktree", "remove", "--force", str(wt)],
            capture_output=True, text=True,
        )
        subprocess.run(
            ["git", "-C", str(MAIN_ROOT), "worktree", "prune"], capture_output=True, text=True
        )


def _bash_helper_root(cwd: Path) -> str:
    helper = MAIN_ROOT / "_lib" / "orchestrator_entry.sh"
    proc = subprocess.run(
        ["bash", "-c",
         f'unset RDDF_PROJECT_ROOT; cd "{cwd}"; source "{helper}"; _resolve_project_root'],
        capture_output=True, text=True,
    )
    return proc.stdout.strip()


def test_bash_helper_returns_main_root_in_linked_worktree(linked_worktree):
    assert _bash_helper_root(linked_worktree) == str(MAIN_ROOT)


def test_python_cli_returns_main_root_in_linked_worktree(linked_worktree):
    from _lib.cli.__main__ import resolve_project_root
    assert Path(resolve_project_root(str(linked_worktree))) == MAIN_ROOT


def test_python_wrapper_returns_main_root_in_linked_worktree(linked_worktree):
    from skills._lib._python_resolve_project_root import resolve_project_root
    assert Path(resolve_project_root(str(linked_worktree))) == MAIN_ROOT


def test_env_override_still_wins_in_linked_worktree(linked_worktree):
    from _lib.cli.__main__ import resolve_project_root
    os.environ["RDDF_PROJECT_ROOT"] = "/explicit/override"
    try:
        assert resolve_project_root(str(linked_worktree)) == "/explicit/override"
    finally:
        os.environ.pop("RDDF_PROJECT_ROOT", None)
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_resolve_project_root_worktree_guard.py -q --tb=line`
Expected: FAIL —— `test_bash_helper_returns_main_root_in_linked_worktree` 断言 worktree 根 ≠ 主仓根（现状 bash 返回 `--show-toplevel`）

- [x] **Step 3: Write minimal implementation**

`_lib/orchestrator_entry.sh` 的 `_resolve_project_root`（D-1；**锚点用 `$PWD`**，与现状一致）：

```bash
_resolve_project_root() {
    if [ -n "${RDDF_PROJECT_ROOT:-}" ]; then
        echo "$RDDF_PROJECT_ROOT"
        return
    fi
    # Submodule-aware priority branch (ADR-0033): inside a submodule
    # --git-common-dir points at the superproject's .git/modules/<name> ⇒
    # fall back to --show-toplevel (the submodule's own working tree root).
    local superproject
    superproject=$(git -C "$PWD" rev-parse --show-superproject-working-tree 2>/dev/null) || superproject=""
    if [ -n "$superproject" ]; then
        git -C "$PWD" rev-parse --show-toplevel 2>/dev/null || { pwd; return; }
        return
    fi
    # Worktree-safe: --git-common-dir ⇒ main repo root (D-1, mirrors
    # _lib/worktree.sh::main_repo_root()).
    local common_dir
    common_dir=$(git -C "$PWD" rev-parse --git-common-dir 2>/dev/null) || { pwd; return; }
    case "$common_dir" in
        /*) ;;
        *) common_dir="$PWD/$common_dir" ;;
    esac
    case "$common_dir" in
        */.git) dirname "$common_dir" ;;
        */.git/worktrees/*) dirname "$(dirname "$common_dir")" ;;
        *) dirname "$common_dir" ;;
    esac
}
```

随后**拷贝**副本（保持逐字节相同，D-2）：

```bash
cp -f _lib/orchestrator_entry.sh skills/_lib/orchestrator_entry.sh
```

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_resolve_project_root_worktree_guard.py -q --tb=line`
Expected: PASS（4 passed）

- [x] **Step 5: Defer commit**

---

### Task 3: 两份副本一致性断言（AC4）

**Files:**
- Create: `tests/unit/test_orchestrator_entry_copies_identical.py`

- [x] **Step 1: Write the failing test**

```python
"""AC4：两份 orchestrator_entry.sh 必须逐字节相同（漂移只靠人的记忆 ⇒ 不可接受）。"""
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CANONICAL = REPO / "_lib" / "orchestrator_entry.sh"
INSTALLED = REPO / "skills" / "_lib" / "orchestrator_entry.sh"


def test_orchestrator_entry_copies_are_byte_identical():
    assert CANONICAL.read_bytes() == INSTALLED.read_bytes(), (
        "两份 orchestrator_entry.sh 已漂移：改 _lib/ 那份后必须 cp 到 skills/_lib/（D-2）"
    )
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_orchestrator_entry_copies_identical.py -q --tb=line`
Expected: PASS（本任务前两份已相同 ⇒ 若 PASS 说明 Task 2 的 `cp` 已生效；**若 FAIL 则说明副本漂移**）
⇒ 本任务的价值是**锁住**该不变量，故此步允许直接 PASS（记录即可）。

- [x] **Step 3: Write minimal implementation**

无需实现改动 —— 测试即交付物。若 FAIL：执行 `cp -f _lib/orchestrator_entry.sh skills/_lib/orchestrator_entry.sh`。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_orchestrator_entry_copies_identical.py -q --tb=line`
Expected: PASS

- [x] **Step 5: Defer commit**

---

### Task 4: python 用例的期望值来源改造 + 重命名

**Files:**
- Modify: `tests/unit/test_resolve_project_root_contract_python.py:32`（`PROJECT_ROOT` 常量）、`:97`、`:110`、`:121`
- Modify: `tests/unit/test_skills_lib_python_resolve_project_root.py:22`（`PROJECT_ROOT` 常量）

- [x] **Step 1: Write the failing test**

先在**临时 worktree 内**跑现有用例，记录修复前的红（这是 AC1 的基线证据）：

```bash
git worktree add --detach /tmp/opencode/wt-ac1 HEAD
cd /tmp/opencode/wt-ac1 && python3 -m pytest \
  tests/unit/test_resolve_project_root_contract_python.py \
  tests/unit/test_skills_lib_python_resolve_project_root.py -q --tb=no
# Expected: 6 failed / 18 passed（修复前基线）
cd / && git worktree remove --force /tmp/opencode/wt-ac1
```

（该基线已在本次立项时实测得到：6 failed / 18 passed。）

- [x] **Step 2: Run test to verify it fails**

Expected: 6 failed（worktree 内），主仓内全绿。

- [x] **Step 3: Write minimal implementation**

`tests/unit/test_resolve_project_root_contract_python.py`：

```python
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _canonical_root import canonical_root  # noqa: E402

# 期望值来源 = canonical root（worktree 内归一到主仓），不再是「代码所在树」。
PROJECT_ROOT = canonical_root(Path(__file__).resolve().parents[2])
```

- `test_python_cli_does_not_honor_env_override`（`:83`）与 `test_invariant_env_override_empty_falls_through`（`:97`）
  的断言 `== str(PROJECT_ROOT)` **保持不变**（期望值换了，断言语义不变）；
- `test_invariant_git_probe_returns_toplevel_when_in_repo`（`:110`）**重命名**为
  `test_invariant_git_probe_returns_canonical_root_when_in_repo`（AC2：名字里的 `toplevel` 会撒谎），
  docstring 改为「env var unset AND cwd in git repo → canonical root（worktree 内为主仓根）」；
- `test_invariant_cwd_fallback_returns_cwd_when_no_git`（`:121`）的 `/tmp` 改为
  `monkeypatch.chdir(tmp_path)`（tmp_path 下的目录必定非 git）⇒ 用例签名加 `tmp_path` 参数。

`tests/unit/test_skills_lib_python_resolve_project_root.py` 同样把
`PROJECT_ROOT = Path(__file__).resolve().parents[2]` 换成 `canonical_root(...)`。

- [x] **Step 4: Run test to verify it passes**

Run（主仓内）: `python3 -m pytest tests/unit/test_resolve_project_root_contract_python.py tests/unit/test_skills_lib_python_resolve_project_root.py -q --tb=line`
Expected: PASS（全绿）

Run（worktree 内，复制**改后**的测试文件进去）:
```bash
git worktree add --detach /tmp/opencode/wt-ac1 HEAD
cp tests/unit/test_resolve_project_root_contract_python.py tests/unit/test_skills_lib_python_resolve_project_root.py \
   tests/unit/_canonical_root.py /tmp/opencode/wt-ac1/tests/unit/
cd /tmp/opencode/wt-ac1 && python3 -m pytest tests/unit/test_resolve_project_root_contract_python.py \
  tests/unit/test_skills_lib_python_resolve_project_root.py -q --tb=line
# Expected: PASS（worktree 内也绿 —— 这是死锁解除的证据）
cd / && git worktree remove --force /tmp/opencode/wt-ac1
```

- [x] **Step 5: Defer commit**

---

### Task 5: bats 用例的期望值来源 + `/tmp` 改造（AC3）

**Files:**
- Modify: `tests/test_helper.bash`（新增 `canonical_root()` + `CANONICAL_ROOT`）
- Modify: `tests/unit/test_resolve_project_root_contract_bash.sh:38-61`

- [x] **Step 1: Write the failing test**

先确认现状（bats 用例在 worktree 内**今天绿**，因为期望值误等于 worktree 根）：

```bash
git worktree add --detach /tmp/opencode/wt-bats HEAD
cd /tmp/opencode/wt-bats && bats tests/unit/test_resolve_project_root_contract_bash.sh
# Expected: 全绿（但这是假绿 —— helper 返回 worktree 根 == ${PROJECT_ROOT}）
cd / && git worktree remove --force /tmp/opencode/wt-bats
```

- [x] **Step 2: Run test to verify it fails**

Task 2 改完 helper 后，同一命令应**变红**（helper 返回主仓根 ≠ `${PROJECT_ROOT}`=worktree 根）⇒ 证明该用例今天锁的是错误期望值。

- [x] **Step 3: Write minimal implementation**

`tests/test_helper.bash` 追加：

```bash
# Canonical root（测试侧独立实现；勿 source 被测实现）
canonical_root() {
  local start="${1:-$PWD}"
  local superproject
  superproject=$(git -C "$start" rev-parse --show-superproject-working-tree 2>/dev/null) || superproject=""
  if [ -n "$superproject" ]; then
    git -C "$start" rev-parse --show-toplevel 2>/dev/null || { printf '%s\n' "$start"; return; }
    return
  fi
  local common_dir
  common_dir=$(git -C "$start" rev-parse --git-common-dir 2>/dev/null) || { printf '%s\n' "$start"; return; }
  case "$common_dir" in
    /*) ;;
    *) common_dir="$start/$common_dir" ;;
  esac
  case "$common_dir" in
    */.git) dirname "$common_dir" ;;
    */.git/worktrees/*) dirname "$(dirname "$common_dir")" ;;
    *) dirname "$common_dir" ;;
  esac
}
export CANONICAL_ROOT="$(cd "$(canonical_root "$REPO_ROOT")" && pwd -P)"
```

`tests/unit/test_resolve_project_root_contract_bash.sh`：
- `PROJECT_ROOT` 的期望值改用 `$CANONICAL_ROOT`（两处 `bash helper returns git toplevel` 与
  `bash helper returns env override` 之外的 git probe 断言）；
- 「非 git 目录」用例的 `cd /tmp` 改 `cd "$(mktemp -d)"`（D-8），
  期望值同步改为该临时目录；
- 场景名 `bash helper: invariant_git_probe returns git toplevel` 保留（openspec 场景名守恒靠**场景名**，
  改名会让既有 spec 场景失配；AC2 的 allowlist 只针对实现/文档文件，不含本 bats 文件）。

- [x] **Step 4: Run test to verify it passes**

Run: `bats tests/unit/test_resolve_project_root_contract_bash.sh`
Expected: PASS

Run（worktree 内）:
```bash
git worktree add --detach /tmp/opencode/wt-bats HEAD
cp tests/test_helper.bash /tmp/opencode/wt-bats/tests/
cp tests/unit/test_resolve_project_root_contract_bash.sh /tmp/opencode/wt-bats/tests/unit/
cd /tmp/opencode/wt-bats && bats tests/unit/test_resolve_project_root_contract_bash.sh
# Expected: PASS（worktree 内也绿）
cd / && git worktree remove --force /tmp/opencode/wt-bats
```

- [x] **Step 5: Defer commit**

---

### Task 6: SSOT 契约 YAML 改写 + `toplevel` allowlist 判据（AC2）

**Files:**
- Modify: `_lib/_resolve_project_root_contract.yaml:41-44`（`invariant_git_probe`）
- Create: `tests/unit/test_resolve_project_root_toplevel_allowlist.py`

- [x] **Step 1: Write the failing test**

```python
"""AC2：`toplevel` 的每一处命中必须是「子模块分支 / 被禁示例 / 历史说明」之一（D-13）。

不允许出现第 ④ 类：把 toplevel 表述为 project root 的**行为表述**。
"""
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TARGETS = [
    "_lib/cli/__main__.py",
    "_lib/_python_resolve_project_root.py",
    "_lib/_resolve_project_root_contract.yaml",
    "_lib/orchestrator_entry.sh",
    "skills/_lib/orchestrator_entry.sh",
]

# 允许出现的行（子模块分支的正确实现 / 被禁示例 / 历史说明）—— 逐条登记，不留通配。
ALLOWED_LINE_SUBSTRINGS = (
    # ① 子模块分支的正确实现（ADR-0033）
    '"rev-parse", "--show-toplevel"',
    'rev-parse --show-toplevel 2>/dev/null',
    # ② 被禁止用法的说明 / ③ 历史说明
    "not the raw",
    "not the bare",
    "canonical root",
    "ADR-0033",
    "submodule",
)


def test_no_toplevel_as_project_root_behavior_statement():
    offenders = []
    for rel in TARGETS:
        for lineno, line in enumerate((REPO / rel).read_text(encoding="utf-8").splitlines(), 1):
            if "toplevel" not in line:
                continue
            if any(allowed in line for allowed in ALLOWED_LINE_SUBSTRINGS):
                continue
            offenders.append(f"{rel}:{lineno}: {line.strip()}")
    assert not offenders, "出现「把 toplevel 当 project root」的行为表述：\n" + "\n".join(offenders)
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_resolve_project_root_toplevel_allowlist.py -q --tb=line`
Expected: FAIL —— `_lib/_resolve_project_root_contract.yaml` 的 `invariant_git_probe` 仍写
`return git rev-parse --show-toplevel output`，`_lib/_python_resolve_project_root.py` docstring 仍写
`submodule-aware git toplevel probe`。

- [x] **Step 3: Write minimal implementation**

`_lib/_resolve_project_root_contract.yaml` 的 `invariant_git_probe` 改为按上下文表述：

```yaml
  - id: invariant_git_probe
    semantics: |
      If RDDF_PROJECT_ROOT env var unset/empty AND cwd is inside a git
      repo, return the canonical project root: the main repo root for a
      main repo AND for a linked worktree, and the submodule's own
      working tree root inside a submodule (submodule-aware per ADR-0033).
      The canonical root is NOT the raw `git rev-parse --show-toplevel`
      output when the cwd is a linked worktree.
```

`_lib/_python_resolve_project_root.py` docstring：`submodule-aware git toplevel probe` ⇒
`submodule-aware git probe (canonical root, per ADR-0033)`。

`_lib/cli/__main__.py` docstring 已在行为矩阵里写明主仓根 / submodule 自身根 ⇒ 只需把
「Behavior matrix (ADR-0033 / submodule-aware-project-root)」那句的措辞补上「canonical root」，
**`:76` 的 `--show-toplevel` 子模块分支不动**。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_resolve_project_root_toplevel_allowlist.py -q --tb=line`
Expected: PASS

- [x] **Step 5: Defer commit**

---

### Task 7: 文档同步（ADR / README）

**Files:**
- Modify: `docs/adr/ADR-0033-*.md`（In Scope 补第三个实现；删幽灵文件引用）
- Modify: `skills/_lib/README.md:230-233`（「已知语义边界」段）

- [x] **Step 1: Write the failing test**

无自动化测试（纯文档）；用 grep 判据代替：

```bash
grep -n "orchestrator_entry" docs/adr/ADR-0033-*.md        # 期望：有命中（第三个实现被登记）
grep -n "test_execute_main_root" docs/adr/ADR-0033-*.md    # 期望：无命中（幽灵文件引用已删）
```

- [x] **Step 2: Run test to verify it fails**

Expected: 第一条无命中；第二条有命中。

- [x] **Step 3: Write minimal implementation**

`docs/adr/ADR-0033-*.md` 的 In Scope 增补一行：

```markdown
- `skills/_lib/orchestrator_entry.sh` + `_lib/orchestrator_entry.sh`（同一份的两处副本）`_resolve_project_root` ——
  bash 层的 canonical root 解析（2026-11-29 补：此前只有 Python 两个实现对齐，bash 层仍返回 worktree 根）
```

并把「新增 `tests/integration/test_execute_main_root.bats`」这行改成实际存在的守卫名
（`tests/unit/test_resolve_project_root_worktree_guard.py`）—— 该 bats 文件**在仓库里不存在**。

`skills/_lib/README.md` 的「已知语义边界」段追加：

```markdown
`skills/_lib/orchestrator_entry.sh::_resolve_project_root`（bash 层）已与 Python 两个实现对齐：
worktree 内同样返回 canonical root（主仓根），不再返回 worktree 根。
⚠️ bash 层用**逻辑**路径（`$PWD`），Python 层用**物理**路径（`os.path.abspath`）⇒
符号链接 cwd 下两者字符串可能不同，比较前请 realpath 归一。
```

- [x] **Step 4: Run test to verify it passes**

重跑 Step 1 的两条 grep：期望第一条有命中、第二条无命中。

- [x] **Step 5: Defer commit**

---

### Task 8: 跨仓行为快照（AC6）

**Files:**
- Create: `tests/unit/test_global_install_worktree_project_root.py`

- [x] **Step 1: Write the failing test**

```python
"""AC6：全局安装布局（`~/.agents/skills/_lib/` 只有一份副本）下，helper 的行为与源码布局一致。

用户项目本身是 linked worktree 时 ⇒ 解析到**用户主仓根**（D-11）。
"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(shutil.which("git") is None, reason="git 不可用")
def test_installed_helper_layout_resolves_same_root(tmp_path):
    installed = tmp_path / "agents" / "skills" / "_lib"
    installed.mkdir(parents=True)
    shutil.copy2(REPO / "skills" / "_lib" / "orchestrator_entry.sh", installed / "orchestrator_entry.sh")

    proc = subprocess.run(
        ["bash", "-c",
         f'unset RDDF_PROJECT_ROOT; cd "{REPO}"; source "{installed}/orchestrator_entry.sh"; _resolve_project_root'],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert Path(proc.stdout.strip()).resolve() == REPO.resolve()
```

- [x] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/unit/test_global_install_worktree_project_root.py -q --tb=line`
Expected: PASS（源码布局下行为已对齐）—— 本用例的价值是**锁住全局安装面**，
若 Task 2 只改了一份副本，它会红。

- [x] **Step 3: Write minimal implementation**

无需实现改动；若 FAIL，检查 `skills/_lib/orchestrator_entry.sh` 是否已 `cp` 同步（Task 2 Step 3）。

- [x] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/unit/test_global_install_worktree_project_root.py -q --tb=line`
Expected: PASS

- [x] **Step 5: Defer commit**

---

### Task 9: 门 + 遗留清扫

**Files:**
- Modify: `openspec/changes/fix-worktree-root-resolver-contract/tasks.md`（勾选全部 task）

- [x] **Step 1: Run the full local gate**

Run: `./test.sh --gates`
Expected: ALL PASSED

Run: `./test.sh --full --regression`
Expected: 全绿（或仅 `tests/KNOWN_FAILURES.txt` 已登记项）——
⚠ **`--quick` 不含 bats unit**（`test.sh` 的 quick 组成）⇒ 必须显式跑
`bats tests/unit/test_resolve_project_root_contract_bash.sh`。

- [x] **Step 2: Validate the change**

Run: `openspec validate --all --strict`
Expected: 0 ERROR（本 change `skip_specs: true` ⇒ 零 delta 被接受）

Run: `python3 -m pytest tests/unit/test_spec_requirement_length.py -q`
Expected: PASS（本 change 无 delta ⇒ very-long 计数零增量）

- [x] **Step 3: 遗留清扫**

逐条核对并在 `tasks.md` 记录结论：

- 本 change 范围内是否有 TODO / 半截实现 / 注释掉的代码 / 临时调试日志 / 被 skip 的新增测试？
- 新增守卫的 `pytest.skip` 是否都是 D-9 允许的 skip-not-fail（git 缺失 / worktree 不可用）？
- 是否有未登记的 deferral？若有 ⇒ 按 deferral 规则补「另案（已登记：<slug>）」。

- [x] **Step 4: 勾选 tasks**

把 `openspec/changes/fix-worktree-root-resolver-contract/tasks.md` 里全部 `- [ ]` 改成 `- [x]`。

- [x] **Step 5: Defer commit**

所有变更在 archive 阶段统一提交（worktree 模式下由 P3 聚合 commit）。
