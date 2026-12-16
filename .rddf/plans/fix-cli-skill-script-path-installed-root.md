# fix-cli-skill-script-path-installed-root Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** CLI 的 skill 脚本查找不再以 target project 的 `project_root / "skills"` 为基准：新增 `_lib/skill_root.py` 统一 helper（包根优先 + tier 回退）；9 个路径构造点全部迁移；init 源/目标分离 + self-install 守卫；统一失败语义；AST 守卫 + e2e 挂载。

**Architecture:** helper tier 顺序（定案）= 包根 `<pkg_root>/skills/<name>/<rel>` → `<proj>/.opencode/skills/rdd-workflow/skills/<name>/<rel>` → `$HOME/.agents/skills/<name>/<rel>` → `$RDD_WORKFLOW_SRC/skills/<name>/<rel>`；`resolve_lib_script` 走 `<pkg_root>/_lib/<rel>` 等；找不到返回 `None`，调用方统一报错 + return 3。不动 `resolve_project_root()`；子进程 cwd 仍为 project_root。

**Tech Stack:** Python；pytest（AST 守卫）+ bats。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/skill_root.py`（新） | `resolve_skill_dir` / `resolve_skill_script` / `resolve_lib_script`（包根优先、tier 回退、None） |
| `_lib/cli/roadmap_cmd.py` | 子命令脚本路径走 helper + 缺失统一 return 3 |
| `_lib/cli/builder_cmd.py` | phase 脚本路径走 helper + 缺失统一 return 3 |
| `_lib/cli/contract_check_cmd.py` | 脚本路径走 helper + 缺失统一 return 3 |
| `_lib/cli/deps_cmd.py` | `cross_repo_cli.py` 走 helper + 缺失统一 return 3 |
| `_lib/cli/sync_hub_cmd.py` | `sync_hub.py` 走 helper + 缺失统一 return 3 |
| `_lib/cli/watch_hub_cmd.py` | `watch_hub.py` 走 helper + 缺失统一 return 3 |
| `_lib/cli/rdd_hub_bootstrap_cmd.py` | `init_hub.sh` 走 helper + 缺失统一 return 3 |
| `_lib/cli/archive_cmd.py` | 解析到包根 `_lib/archive.sh`（不是 compat shim） |
| `_lib/cli/init_cmd.py` | source root = 包根；target = 参数 / RDDF_PROJECT_ROOT；self-install 守卫；文案 |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_cli_skill_script_resolution.py`（新） | tier 顺序锁定 + 9 解析点 + AST 守卫（含自检） |
| `tests/unit/test_cli_init.py` | fake_repo 夹具改按包根 source-root；self-install 用例 |
| `tests/integration/test_global_install_external_project.bats` | 新增 2–3 case（临时 spoke 真实子命令） |
| `skills/INSTALL.md` | 双根解析一行说明 |

---

### Task 1: `_lib/skill_root.py` helper + tier 测试（AC-3）

**Files:**
- Create: `_lib/skill_root.py`
- Create: `tests/unit/test_cli_skill_script_resolution.py`

- [x] **Step 1: 写 tier 顺序测试** — tmp 层：包根命中；包根缺 → `<proj>/.opencode/skills/rdd-workflow/skills/<name>`；再 `$HOME/.agents/skills/<name>`；再 `$RDD_WORKFLOW_SRC`；`$HOME` 未设安全跳过；全缺返回 `None`。
- [x] **Step 2: 跑测试确认红** → `python3 -m pytest tests/unit/test_cli_skill_script_resolution.py -q`
- [x] **Step 3: 写 `_lib/skill_root.py`** — API：`resolve_skill_dir` / `resolve_skill_script` / `resolve_lib_script`；`project_root=None` 时 `os.environ.get("RDDF_PROJECT_ROOT") or resolve_project_root()`（函数内延迟 import 防环）。
- [x] **Step 4: 跑测试确认绿**；**Step 5: Defer commit**。

### Task 2: 9 路径构造点迁移 + 失败语义统一（AC-1 / AC-2 / AC-6）

**Files:**
- Modify: `_lib/cli/roadmap_cmd.py` / `builder_cmd.py` / `contract_check_cmd.py` / `deps_cmd.py` / `sync_hub_cmd.py` / `watch_hub_cmd.py` / `rdd_hub_bootstrap_cmd.py` / `archive_cmd.py`

- [x] **Step 1: roadmap** — `_SUBCOMMAND_MAP` 用 `resolve_skill_script("roadmap", "scripts/<file>", project_root)`；缺失统一 `❌ roadmap: 脚本缺失于 <path>（安装损坏，请重跑 install.sh）` + return 3。
- [x] **Step 2: builder** — `_cmd_run` / `_cmd_phase` 的 script_path 用 helper（`skills/rdd-builder/scripts/{phase}_{name}.sh`）。
- [x] **Step 3: contract_check / deps / sync_hub / watch_hub / rdd_hub_bootstrap** — script 用 helper + 缺失预检 return 3。
- [x] **Step 4: archive** — `_resolve_archive_sh` 用 `resolve_lib_script("archive.sh", project_root)`（包根真实现），缺失统一文案 + return 3（原 return 1）。
- [x] **Step 5: 跑相关测试** — `pytest tests/unit/test_builder_cli.py tests/unit/test_deps_cmd.py -q` 全绿；**Step 6: Defer commit**。

### Task 3: `init_cmd.py` source/target 分离 + self-install 守卫（AC-4 / AC-6）

**Files:**
- Modify: `_lib/cli/init_cmd.py`
- Modify: `tests/unit/test_cli_init.py`

- [x] **Step 1: source root = 包根** — `Path(__file__).resolve().parents[2]`；`_INSTALL_SOURCES` 与 copytree/shim 用 source_root；default target 保持 `project_root`。
- [x] **Step 2: self-install 守卫** — `source_root.resolve() == target.resolve()` ⇒ 友好提示 + return 1（不抛、不半复制）。
- [x] **Step 3: 文案** — 错误文案打印 source root（不再打印 `RDDF_PROJECT_ROOT`）。
- [x] **Step 4: 改 `test_cli_init.py` 夹具** — fake_repo 不再充当 source root（monkeypatch source root / 用 marker 断言来自包根）；加 self-install 用例；全绿；**Step 5: Defer commit**。

### Task 4: AST 守卫 + e2e + 文档（AC-2 / AC-7）

**Files:**
- Modify: `tests/unit/test_cli_skill_script_resolution.py`
- Modify: `tests/integration/test_global_install_external_project.bats`
- Modify: `skills/INSTALL.md`

- [x] **Step 1: AST 守卫** — `ast` 扫 `_lib/cli/*.py`：`BinOp(Div)` 链含 `"skills"` 常量且左值名含 root ⇒ 报红；`migrate_improvements_cmd.py:104` 用 `# guard-allow: target-project detection` 放行；自检（多行写法报红）。
- [x] **Step 2: e2e bats** — `test_global_install_external_project.bats` 增 2–3 case：临时 spoke（git init，无 skills/）+ `rddf roadmap list-features` / `rddf rdd-hub-bootstrap --help` 等不报 script-not-found。
- [x] **Step 3: INSTALL.md** — 双根解析一行说明。
- [x] **Step 4: 跑测试** — `bats tests/integration/test_global_install_external_project.bats` 绿；**Step 5: Defer commit**。

### Task 5: 全量回归门（AC-5）

**Files:**
- Test: `tests/unit/test_cli_skill_script_resolution.py`

- [x] **Step 1: gates** — `./test.sh --gates` 全绿。
- [x] **Step 2: quick** — `./test.sh --quick` 全绿。
- [x] **Step 3: Defer commit**。
