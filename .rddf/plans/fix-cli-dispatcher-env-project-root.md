# fix-cli-dispatcher-env-project-root Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 修 `_lib/cli/__main__.py` 的 dispatcher 层不消费 `RDDF_PROJECT_ROOT` 的分裂：单次解析 + env 归一化 + state 检查与 handler 注入同源；补测试隔离与契约/文档面。

**Architecture:** 只改 `main()` 的根解析与注入（不动 `resolve_project_root()` 的 git/submodule/worktree 语义）；env 归一化定案 = `strip` → 空视同未设 → `abspath(expanduser(...))`，不做 git 归一化。

**Tech Stack:** Python；pytest（含 `tests/conftest.py` autouse fixture）；YAML 契约。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/cli/__main__.py` | `main()` 单次解析 `project_root`（env 优先）+ `os.environ["RDDF_PROJECT_ROOT"] = project_root` |
| `_lib/_resolve_project_root_contract.yaml` | `layer_specific.python_cli` 描述更新 + `schema_version` 1→2 + `last_updated` |

### Tests

| File | Responsibility |
|---|---|
| `tests/conftest.py` | autouse fixture 快照/恢复 `RDDF_PROJECT_ROOT` |
| `tests/unit/test_cli_dispatcher_project_root_env.py`（新） | AC-1/AC-3：env 优先、`resolve_project_root()` 回落、归一化矩阵、handler 看到的 env |
| `tests/unit/test_resolve_project_root_contract_python.py` | 清 docstring 过时 `:203` 引用 |
| `tests/unit/test_cli_project_root_resolution.py` | 清 docstring 过时 `:203` 引用 |

---

### Task 1: `main()` 单次解析 + env 归一化 + 注入（AC-2）

**Files:**
- Modify: `_lib/cli/__main__.py`

- [x] **Step 1: 写判别性测试** — 新建 `tests/unit/test_cli_dispatcher_project_root_env.py`：`RDDF_PROJECT_ROOT=<A>` + cwd=`<B>`（无 `.rddf/state`）⇒ 解析用 `<A>`；env 未设 + git repo ⇒ `resolve_project_root()`；归一化矩阵（`""` / `"  "` / `"."` / 尾斜杠 / `~`）。
- [x] **Step 2: 跑测试确认红** — `python3 -m pytest tests/unit/test_cli_dispatcher_project_root_env.py -q`。
- [x] **Step 3: 改 `main()`** — `raw = (os.environ.get("RDDF_PROJECT_ROOT") or "").strip()`；非空 ⇒ `os.path.abspath(os.path.expanduser(raw))`，否则 `resolve_project_root()`；state 检查用该值；`os.environ["RDDF_PROJECT_ROOT"] = project_root`（替换 `setdefault`）。
- [x] **Step 4: 跑测试确认绿** — 同命令全绿。
- [x] **Step 5: Defer commit**。

### Task 2: 测试隔离 + 回归（AC-3 / AC-4）

**Files:**
- Modify: `tests/conftest.py`
- Test: `tests/unit/test_cli_dispatcher_project_root_env.py`

- [x] **Step 1: conftest autouse fixture** — 快照/恢复 `RDDF_PROJECT_ROOT`（set 则存值、不 set 则 delenv）。
- [x] **Step 2: 回归** — `python3 -m pytest tests/unit/test_cli_guide.py tests/unit/test_cli_all_subcommands.py tests/unit/test_cli_routing.py tests/unit/test_main_setdefault.py tests/unit/test_cli_project_root_resolution.py tests/unit/test_resolve_project_root_contract_python.py -q` 全绿。
- [x] **Step 3: Defer commit**。

### Task 3: 契约/文档面同步（AC-6 / AC-7）

**Files:**
- Modify: `_lib/_resolve_project_root_contract.yaml`
- Modify: `tests/unit/test_resolve_project_root_contract_python.py`
- Modify: `tests/unit/test_cli_project_root_resolution.py`

- [x] **Step 1: YAML** — `schema_version: 1` → `2`；`last_updated: "2026-12-16"`；`layer_specific.python_cli` 写明「`main()` 消费 `RDDF_PROJECT_ROOT`（归一化后）后注入；`resolve_project_root()` 不读 env」；去掉过时 `:203`。
- [x] **Step 2: 测试 docstring** — 两处 `:203` 行号引用清除（描述改指向 `main()`）。
- [x] **Step 3: AC-7 自检** — Out of Scope「邻项已知、不动 + 理由」表已在 improvement（可 grep 判）。
- [x] **Step 4: Defer commit**。

### Task 4: 回归门（AC-5）

**Files:**
- Test: `tests/unit/test_cli_dispatcher_project_root_env.py`

- [x] **Step 1: `_NO_STATE_CHECK` 不变** — 不修改该集合；旧测覆盖仍在。
- [x] **Step 2: gates** — `./test.sh --gates` 全绿。
- [x] **Step 3: quick** — `./test.sh --quick` 全绿。
- [x] **Step 4: Defer commit**。
