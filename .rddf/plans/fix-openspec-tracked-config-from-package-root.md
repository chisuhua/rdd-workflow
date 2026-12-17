# fix-openspec-tracked-config-from-package-root Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 6 个 `.rddf/project.yaml` 读取点改为从**包根**定位 `project_config.sh`（不依赖目标项目根有 `_lib/`），逐点把 `PROJECT_ROOT` 固定到实际目标根；新增负前置（目标项目无 `_lib/`）回归测试。

**Architecture:** `_lib/*.sh` 内用库自身目录 `dirname "${BASH_SOURCE[0]}"`（先例 `_lib/quick_closeout.sh:238-240`）；`skills/rdd-builder/scripts/phase3_archive.sh` 用已有 `$PKG_ROOT/_lib/project_config.sh`；调用 `project_yaml_get` 前把 `PROJECT_ROOT` 固定到目标根（`$project_root` / `$_project_root` / `$main_root` / `$PROJECT_ROOT`）。

**Tech Stack:** bash 4+ + bats（+ 既有 python helper 读 yaml）

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/env_checks.sh` | `_check_gitignore`：`project_config.sh` 改用库自身目录；`PROJECT_ROOT` 固定 `$project_root` |
| `_lib/ship_execution_mode.sh` | `parse_wave_mode`：`project_config.sh` 改用库自身目录；`PROJECT_ROOT` 固定 `$_project_root` |
| `_lib/archive.sh` | `archive_change`（2 处）+ `commit_archive_moves`：`project_config.sh` 改用 `_LIB_DIR`；`PROJECT_ROOT` 固定 `$main_root` |
| `_lib/discover-arch-artifacts.sh` | `discover_adr_pattern`：`project_config.sh` 改用库自身目录；保持 `PROJECT_ROOT` 为探测目标 |
| `skills/rdd-builder/scripts/phase3_archive.sh` | lightweight 路径：`$PKG_ROOT/_lib/project_config.sh`；`PROJECT_ROOT` 固定目标根 |

### Tests

| File | Responsibility |
|---|---|
| `tests/integration/test_project_config_from_package_root.bats`（新） | 负前置（目标项目无 `_lib/`）：`_check_gitignore` / `parse_wave_mode` / `commit_archive_moves` / `discover_adr_pattern` 按 yaml 生效；`PROJECT_ROOT` 与 cwd 不同时读目标根；bool + 字符串两形态；6 点位 source 级断言 |

---

### Task 1: `env_checks` + `ship_execution_mode` + `discover-arch-artifacts` 从包根加载配置（AC-1 / AC-4）

**Files:**
- Modify: `_lib/env_checks.sh:90-98`
- Modify: `_lib/ship_execution_mode.sh:92-100`
- Modify: `_lib/discover-arch-artifacts.sh:172-180`
- Test: `tests/integration/test_project_config_from_package_root.bats`

- [x] **Step 1: Write the failing test**

新建测试 fixture：临时 git 项目 `proj`，写 `.rddf/project.yaml`（`git.openspec_tracked: false`、`adr.pattern: "CUSTOM-*.md"`）、`.gitignore` 含 `openspec/changes/`、**不放 `_lib/`**（负前置断言 `[ ! -f "$proj/_lib/project_config.sh" ]`）。source `_lib/env_checks.sh` 后在 `proj` 内调 `_check_gitignore` ⇒ 断言 `_GITIGNORE_PROTECTED=yes` 且无反向不一致 warning；source `_lib/ship_execution_mode.sh` 后带 `RDD_SHIP_PARALLEL=yes` 调 `parse_wave_mode` ⇒ 断言 `serial`；source `_lib/discover-arch-artifacts.sh` 后 `PROJECT_ROOT=$proj` 调 `discover_adr_pattern` ⇒ 断言 `CUSTOM-*.md`。

- [x] **Step 2: Run test to verify it fails**

`bats tests/integration/test_project_config_from_package_root.bats` ⇒ 预期 RED（配置被静默忽略，走默认值）。

- [x] **Step 3: Write minimal implementation**

`_lib/env_checks.sh`：`_LIB_DIR_ENV="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"`；`[ -f "$_LIB_DIR_ENV/project_config.sh" ]` + `source` 前 `PROJECT_ROOT="$project_root"`（局部固定或用子 shell 环境）。`ship_execution_mode.sh` / `discover-arch-artifacts.sh` 同法。

- [x] **Step 4: Run test to verify it passes**

`bats tests/integration/test_project_config_from_package_root.bats` ⇒ GREEN。

- [x] **Step 5: Defer commit**

本任务不单独 commit；P2 聚合提交。

---

### Task 2: `archive.sh` 两处 + `phase3_archive.sh` 从包根加载 + `PROJECT_ROOT` 固定（AC-1 / AC-2）

**Files:**
- Modify: `_lib/archive.sh:1277-1279,1631-1633`
- Modify: `skills/rdd-builder/scripts/phase3_archive.sh:202-204`
- Test: `tests/integration/test_project_config_from_package_root.bats`

- [x] **Step 1: Write the failing test**

补测试：① `commit_archive_moves` 在无 `_lib/` 的 `proj`（yaml false）里调用 ⇒ 输出 `SKIPPED (git.openspec_tracked=false)` 且不产生 commit；② `PROJECT_ROOT` 指向别处（yaml true）而 `main_root` 为 `proj`（yaml false）⇒ 仍读 `main_root` 的配置（跳过 commit）。

- [x] **Step 2: Run test to verify it fails**

`bats tests/integration/test_project_config_from_package_root.bats` ⇒ 上述用例 RED。

- [x] **Step 3: Write minimal implementation**

`_lib/archive.sh` 三处改用 `$_LIB_DIR/project_config.sh` 并把 `PROJECT_ROOT="$main_root"` 固定后再 `project_yaml_get`；`phase3_archive.sh` 改 `$PKG_ROOT/_lib/project_config.sh`（`PROJECT_ROOT` 已是 lightweight 目标根）。

- [x] **Step 4: Run test to verify it passes**

`bats tests/integration/test_project_config_from_package_root.bats` ⇒ GREEN。

- [x] **Step 5: Defer commit**

同 Task 1：P2 聚合提交。

---

### Task 3: 6 点位 source 断言 + bool/字符串形态 + 门（AC-3 / AC-4 / AC-5）

**Files:**
- Test: `tests/integration/test_project_config_from_package_root.bats`
- Modify: `_lib/env_checks.sh`
- Modify: `_lib/ship_execution_mode.sh`
- Modify: `_lib/archive.sh`
- Modify: `skills/rdd-builder/scripts/phase3_archive.sh`
- Modify: `_lib/discover-arch-artifacts.sh`

- [x] **Step 1: Write the failing test**

补断言：① 6 点位 source 级（各文件不再用 `$project_root/_lib/project_config.sh` / `$main_root/_lib/project_config.sh` 等目标根守卫）；② yaml `false` 与 `"false"` 两种写法均生效；③ 无 `.rddf/project.yaml` ⇒ 默认 `true` 不变。

- [x] **Step 2: Run test to verify it fails**

未改完前（或逐点未覆盖时）确认 RED。

- [x] **Step 3: Write minimal implementation**

补齐遗漏点位或形态差异。

- [x] **Step 4: Run test to verify it passes**

`bats tests/integration/test_project_config_from_package_root.bats` + 相关既有 bats（`test_archive_gate_tracked_false.bats` / `test_archive_with_openspec_tracked_false.bats` 等）；`./test.sh --gates` ALL PASSED。

- [x] **Step 5: Defer commit**

同 Task 1：P2 聚合提交。
