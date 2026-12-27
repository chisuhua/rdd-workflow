# add-worktree-context-parity-check Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** `.rddf/project.yaml` 的 `git.context_paths` 声明式携带「被 gitignore 但被仓内判据依赖」的上下文子树到 worktree（只补缺失 / 不覆盖 / 不删除）+ 常规文件集合 parity 检出 + doctor gitignore 子路径 3×3 真值表。

**Architecture:** 新模块 `_lib/worktree_context_parity.py`（`read_context_paths` / `validate_context_paths` / `carry_context_paths` / `missing_context_files` + CLI `carry`/`check`）；`phase2_execute.sh::_carry_artifacts` 内单一 helper `_carry_worktree_context`（主路径与 lightweight→worktree 降级路径共用；`RDDF_CONTEXT_CARRY=0` 仅测试开关；输出全走 stderr）；`skills/rdd-doctor/scripts/checks/gitignore_check.py` 子路径识别 + 真值表；`_lib/schemas/config_schema.json` 的 `git.properties` 增 `context_paths`。

**Tech Stack:** Python 3.12 stdlib（os/shutil/pathlib/json/argparse/yaml）、bash、bats/pytest。

---

## File Structure

| File | Responsibility |
|---|---|
| `_lib/worktree_context_parity.py`（新增） | 配置读取 / 路径校验 / carry（只补缺失）/ parity（常规文件集合）/ CLI |
| `_lib/schemas/config_schema.json`（改） | `git.properties.context_paths`（array of string） |
| `skills/rdd-builder/scripts/phase2_execute.sh`（改） | `_carry_artifacts` 内 `_carry_worktree_context`（单一路径 + stderr + `RDDF_CONTEXT_CARRY=0`） |
| `skills/rdd-doctor/scripts/checks/gitignore_check.py`（改） | `openspec/<子路径>` 排除识别 + 3×3 真值表 |
| `tests/unit/test_worktree_context_parity.py`（新增） | 模块单测 + CLI + 配置读取 |
| `tests/unit/test_gitignore_check_subpath.py`（新增） | doctor 真值表 5 格 |
| `tests/integration/test_worktree_context_parity.bats`（新增） | P2 端到端 / 判别力 / 重跑 / 输出通道 |
| `skills/rdd-builder/SKILL.md` / `USAGE.md` / `skills/rdd-doctor/SKILL.md` | 文档同步 |

---

### Task 1: `_lib/worktree_context_parity.py` — 配置读取 + 路径校验 + 文件收集（AC-8 / AC-9 / AC-12）

- [x] **Step 1: Write the failing test** — `tests/unit/test_worktree_context_parity.py`：`read_context_paths`（YAML list / 缺文件 / 缺键 / 空列表 / 非列表 ⇒ 行为）；`validate_context_paths` 六类无效（空项 / 绝对路径 / `..` / `.` / `.rddf/wt/...` / 不存在 / 非目录）逐条具名 reason；`_regular_files` 只计常规文件（symlink 不计、空目录不产生条目）。
- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_worktree_context_parity.py -q`
- [x] **Step 3: Write minimal implementation** — 新模块（见 Architecture）；`_regular_files(base)` 用 `os.walk(followlinks=False)` 跳过 symlink 目录与文件。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 2: carry / parity 语义（AC-7 / AC-12 / AC-13 模块层）

- [x] **Step 1: Write the failing test** — `carry_context_paths`：主仓有 worktree 无 ⇒ 复制；已存在内容不同 ⇒ 不覆盖、进 `skipped`；worktree 独有文件不被删；symlink 不复制；同路径主仓/worktree（同目录）⇒ no-op。`missing_context_files`：删除一个文件后返回其相对项目根路径；齐备返回 `[]`。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation** — `carry_context_paths` / `missing_context_files`（`paths=None` 时读配置；常规文件集合比对；不写共享 `artifact_baseline`）。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 3: CLI `carry` / `check`（AC-2 / AC-3 / AC-8 / AC-11）

- [x] **Step 1: Write the failing test** — `carry`：未配置 `context_paths` ⇒ 零输出 exit 0；无效项 ⇒ stderr 含该项原文与 `无效`/`invalid` 且 exit 0；skipped/parity 缺失 ⇒ stderr 具名。`check`：缺失 ⇒ stdout 逐行打印缺失相对路径 + exit 1；齐备 ⇒ exit 0。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation** — `main(argv)` argparse（`carry`/`check` + `--main` + `--worktree`）；`python3 -m _lib.worktree_context_parity`；无 `__main__` 副作用。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 4: `phase2_execute.sh` 接线（AC-1 / AC-2 / AC-4 / AC-10 / AC-11 / AC-13）

- [x] **Step 1: Write the failing bats test** — `tests/integration/test_worktree_context_parity.bats`：声明 `git.context_paths` ⇒ 新建 worktree 内子树常规文件集合与主仓一致（AC-1）；未声明 ⇒ 无复制且输出不含 `上下文`/`context`（AC-2）；`RDDF_CONTEXT_CARRY=0` ⇒ 文件缺失（判别力 AC-4）；重跑：wt 内改动保留 + 缺失补齐 + 既有不覆盖（AC-13）；stdout 不含上下文字样（AC-11）；两建树路径经 `_carry_artifacts`（源码断言，AC-10）。
- [x] **Step 2: Run test to verify it fails** — `bats tests/integration/test_worktree_context_parity.bats`
- [x] **Step 3: Write minimal implementation** — `_carry_artifacts` 末尾调用 `_carry_worktree_context`；`PYTHONPATH="$PKG_ROOT" python3 -m _lib.worktree_context_parity carry --main "$PROJECT_ROOT" --worktree "$EXEC_DIR"` 输出统一转 stderr；`RDDF_CONTEXT_CARRY=0` 跳过；`_lib/worktree_context_parity.py` 不存在时静默跳过。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 5: `config_schema.json` 同步（AC-9）

- [x] **Step 1: Write the failing test** — `git.context_paths`（array of string）在 `config_schema.json` 中可校验通过；缺该键仍通过；错误类型（string）被拒。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation** — `_lib/schemas/config_schema.json` 的 `git.properties` 增 `context_paths`。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 6: doctor `gitignore` 子路径 3×3 真值表（AC-5 / AC-6）

- [x] **Step 1: Write the failing test** — `tests/unit/test_gitignore_check_subpath.py`：tracked 未设 + `openspec/changes/archive/` ⇒ 1 条 WARNING 具名 `.gitignore`；tracked=false + 仅子路径 ⇒ WARNING 具名 `.gitignore` 且含 `git.context_paths`；tracked=false + `openspec/changes/` + `openspec/schemas/` ⇒ `[]`（本仓形态）；tracked=true/未设 + 无排除 ⇒ `[]`；tracked=false + 无排除 ⇒ 既有 WARNING 不变；tracked=true + 仅子路径 ⇒ WARNING。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation** — `_gitignore_entries` 返回 `(has_whole, has_changes, subpaths)`；`run()` 按真值表分支（既有四 bats 场景逐字不变）。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 7: 文档同步（AC-14）

- [x] **Step 1: Write the failing test** — 断言 `skills/rdd-builder/SKILL.md` 与 `USAGE.md` 含 `git.context_paths`；`skills/rdd-doctor/SKILL.md` 的 gitignore 段含子路径形态描述。
- [x] **Step 2: Run test to verify it fails**
- [x] **Step 3: Write minimal implementation** — 三处文档更新。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 8: 收口门（AC-6 / AC-14）

- [x] **Step 1:** `./test.sh --gates` 全绿。
- [x] **Step 2:** `./test.sh --quick` 全绿；全量回归 `./test.sh --full --regression` 无新增失败（跑完按需 `git checkout -- _lib/post_flow_wrap.sh`）。
- [x] **Step 3:** 验收报告 `.rddf/reviews/add-worktree-context-parity-check-verify.md` 逐条 AC 工具证据。
- [x] **Step 4: Defer commit**

---

## Acceptance 覆盖对照

| AC | Task |
|---|---|
| AC-1 新建 worktree 文件集与主仓一致 | Task 2 + Task 4 |
| AC-2 未配置零影响（含负前置） | Task 3 + Task 4 |
| AC-3 parity 检出（CLI exit 1 + 路径） | Task 2 + Task 3 |
| AC-4 判别力（`RDDF_CONTEXT_CARRY=0`） | Task 4 |
| AC-5 doctor 真值表 | Task 6 |
| AC-6 既有用例全绿 | Task 6 + Task 8 |
| AC-7 只补缺失/不覆盖/不删除 | Task 2 |
| AC-8 无效项提示 | Task 1 + Task 3 |
| AC-9 配置 + schema | Task 1 + Task 5 |
| AC-10 单一入口 `_carry_artifacts` | Task 4 |
| AC-11 输出全走 stderr | Task 3 + Task 4 |
| AC-12 symlink / 空目录政策 | Task 1 + Task 2 |
| AC-13 P2 重跑幂等 | Task 2 + Task 4 |
| AC-14 文档 + 门 | Task 7 + Task 8 |
