---
优先级: P0
来源: >-
  2026-12-15 HydraForge spoke 只读实测：全局安装（~/.agents/skills/rdd-workflow）下
  `rddf roadmap list-features`、`rddf roadmap validate-fragments`、
  `rddf rdd-hub-bootstrap init --help` 均在目标项目内报
  `script not found at /workspace/main/HydraForge/skills/...` 并 exit 3；
  上游 CLI handler 把自带 skill 脚本当成了 target project 的文件。
阶段: phase-4
分类: core-impl
类型: fix
主题: "CLI handler 的 skill 脚本路径解析：目标项目根 → 包 / 安装根"
roadmap_ref:
  project_id: "多方对称 + 回归 (P1-P3, 后续)"
  phase: phase-4
状态: "✅ **已完成并归档**（2026-12-16 归档） · 原记录：已批准（2026-12-16 · planner 审查通过 + 修订（9 路径点 / 包根优先 / 守卫 AST / self-install 守卫 / 失败语义）· metis 1 轮）"
---

**优先级**: P0 | **来源**: 2026-12-15 HydraForge spoke 实测 | **阶段**: phase-4 | **分类**: core-impl | **类型**: fix

## metis 结论（planner 阶段固定审查者 · 1 轮 · 覆盖本批 2 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| D2-1 清单不穷尽（P0） | `_lib/cli/archive_cmd.py:31` 也用 `Path(project_root) / "skills" / "_lib" / "archive.sh"`（且指向 compat shim，不是真实现 `_lib/archive.sh`）⇒ `rddf archive` 在 spoke 同样坏（exit 1） | **采纳**：纳入改造 ⇒ 共 **9 个路径构造点** = 7 skill handler + `archive_cmd` + `init_cmd` source-root；helper 增 `resolve_lib_script(rel, project_root=None)`（archive 解析到包根真实现 `_lib/archive.sh`） |
| D2-2 顺序/布局（P0） | 「项目本地优先」照抄了 `skill_root.sh` 的扁平 `<proj>/.opencode/skills/<name>`；真实项目本地安装布局是 `<proj>/.opencode/skills/rdd-workflow/skills/<name>`；且 `doctor_cmd.py:34-35` / `env_bootstrap_cmd.py:140` / `setup_cmd.py:152` 已直写包根 ⇒ 三种机制并存 | **采纳（定案）**：**包根优先**（与 doctor/env_bootstrap/setup 一致：CLI 用与自身同源的随附脚本）；回退顺序 `<proj>/.opencode/skills/rdd-workflow/skills/<name>` → `~/.agents/skills/<name>` → `$RDD_WORKFLOW_SRC/skills/<name>`；每层由测试锁定。doctor/env_bootstrap/setup 不迁（Out of Scope，行为已正确） |
| D2-3 守卫判据（P0） | 「`project_root / "skills"` 0 命中」会漏跨行写法 / 别的变量名（`proj_root`），也会误伤 `migrate_improvements_cmd.py:104`（故意的 target-project 探测 `proj_root / "skills" / "INSTALL.md"`） | **采纳**：守卫用 AST（`BinOp(Div)` 链含 `"skills"` 常量 + 左值名含 `root`）；`migrate_improvements_cmd.py:104` 用可扫描的 allowlist 标记（`# guard-allow: target-project detection`）；附自检测试（多行形态须报红） |
| D2-4 self-install 自覆盖（P0） | source_root=包根后，项目本地安装下 `source_root == target` ⇒ `shutil.copytree(src, dst, dirs_exist_ok=True)` 同文件自拷 → SameFileError/半复制 | **采纳**：`init_cmd` 加 `source_root.resolve() == target.resolve()` 守卫 → 友好提示 + return（不抛异常）；AC 覆盖 |
| D2-5 失败语义 / 文案（P0） | `deps` / `contract_check` / `sync_hub` / `watch_hub` 无 `is_file()` 预检（缺脚本时 python `can't open file` exit 2）；`archive_cmd` exit 1；`init` 错误文案打印 `RDDF_PROJECT_ROOT`（换 source root 后会误导） | **采纳**：统一「缺失 ⇒ stderr `❌ <sub>: 脚本缺失于 <resolved_path>（安装损坏，请重跑 install.sh）` + return 3」；`init_cmd` 文案改为打印 source root |
| D2-6 AC-1 判别力（P1） | 「exit ≠ 3」不足（有的 handler 本来就没有 3） | **采纳**：AC-1 改为「unit 层断言 `resolve_skill_script(...) == <包根>/skills/<name>/<rel>` 且 `.is_file()`；e2e 断言输出不含 `script not found` / `No such file` / `can't open file`」 |
| D2-7 e2e 挂载（P1） | `tests/integration/test_global_install_external_project.bats` 没被列为挂载点 | **采纳**：该 bats 增 2–3 case（临时 spoke 跑 `roadmap list-features` / `rdd-hub-bootstrap --help` 等无害子命令） |
| D2-8 计数歧义（slop） | 表 8 行 / Impact 写 8 / AC-2 写 7 handler / 正文写 7 handler | **采纳**：统一为「**9 个路径构造点**」枚举（7 skill handler + `archive_cmd` + `init_cmd` source-root） |
| D2-9 「可选 docs」/「或复用」/「须在实装时确定」（slop） | 不确定性留给下一环 | **采纳（定案）**：新文件 `_lib/skill_root.py` + API `resolve_skill_dir(skill_name, project_root=None) -> Path` / `resolve_skill_script(skill_name, rel, project_root=None) -> Path` / `resolve_lib_script(rel, project_root=None) -> Path`；「可选 docs」改为具体条目（`skills/INSTALL.md` 双根解析段一行）或删除 |
| D2-10 未纳入 helper 的三处（P1） | `doctor_cmd.py:34-35` / `env_bootstrap_cmd.py:140` / `setup_cmd.py:152` 直写包根 | **处置**：Out of Scope（行为已正确，与 helper tier 1 同源） |
| D2-11 既有夹具影响（P1） | `tests/unit/test_cli_init.py` 以 `RDDF_PROJECT_ROOT=fake_repo` 当 source root；`tests/unit/test_builder_cli.py:27,100` 造 `<tmp>/skills/rdd-builder/scripts/...` | **处置**：改 source-root 后 `test_cli_init.py` 的 fake_repo 夹具需改为 monkeypatch source root（同批）；`test_builder_cli.py` 以 `subprocess.run` mock 为主，实跑后确认 |

## 架构依据

上游已有正确的双根解析器——`_lib/skill_root.sh`（`resolve_rdd_skill_dir` / `resolve_rdd_lib_dir`）：
按 `$PROJECT_ROOT/.opencode/skills/<name>` → `$HOME/.agents/skills/<name>` →
`$RDD_WORKFLOW_SRC/skills/<name>` 解析 skill 目录，注释明言用于「globally-installed skills
work from ANY project directory」。但 **Python CLI handler 没有使用它**：

| handler | 现状（作为 skill 脚本路径的基准） | 行 |
|---|---|---|
| `_lib/cli/roadmap_cmd.py` | `project_root / "skills" / "roadmap" / "scripts" / ...` | :119-163 |
| `_lib/cli/builder_cmd.py` | `Path(project_root) / f"skills/rdd-builder/scripts/..."` | :137, :225 |
| `_lib/cli/contract_check_cmd.py` | `project_root / "skills" / "contract-check" / ...` | :48 |
| `_lib/cli/deps_cmd.py` | `project_root / "skills" / "deps" / ...` | :80 |
| `_lib/cli/sync_hub_cmd.py` | `project_root / "skills" / "sync-hub" / ...` | :33 |
| `_lib/cli/watch_hub_cmd.py` | `project_root / "skills" / "watch-hub" / ...` | :34 |
| `_lib/cli/rdd_hub_bootstrap_cmd.py` | `project_root / "skills" / "rdd-hub-bootstrap" / ...` | :57 |
| `_lib/cli/init_cmd.py` | 同时把 `project_root` 当 **源包根**（`_INSTALL_SOURCES` 检查在 :56，复制在 :69-91）与默认 target | :51-91 |

对照：`_lib/cli/doctor_cmd.py:34-35` 用包根（`Path(__file__).resolve().parents[2]`）
定位 `skills/rdd-doctor/scripts/doctor.sh` ⇒ doctor 在 spoke 下工作正常。
`rddf <sub> --help` 由 dispatcher 的 help 短路拦截，所以**帮助能显示**，但真实调用才报错。

## Why

**复现**（HydraForge，cwd=/workspace/main/HydraForge，无 `<project>/skills/roadmap/`）：

```text
$ rddf roadmap list-features
❌ roadmap: script not found at /workspace/main/HydraForge/skills/roadmap/scripts/roadmap_list_features.sh
(exit 3)

$ rddf roadmap validate-fragments
❌ roadmap: script not found at /workspace/main/HydraForge/skills/roadmap/scripts/roadmap_validate_fragments.sh
(exit 3)

$ rddf rdd-hub-bootstrap init --help
ERROR: rdd-hub-bootstrap: script not found at /workspace/main/HydraForge/skills/rdd-hub-bootstrap/scripts/init_hub.sh
(exit 3)
```

- 全局安装/已 init 的 spoke 的项目根下**没有** `skills/`（全局安装在 `~/.agents/skills/<name>`；
  project-local 安装在 `<project>/.opencode/skills/rdd-workflow/`）⇒ 上述子命令在所有
  spoke 里恒 exit 3。
- 同一 CLI 内两种解析口径（doctor 包根可用；roadmap/builder/... 目标项目根不可用）
  ⇒ 哪些子命令能用在 spoke 下取决于 handler 作者写法，不可预测。
- `rddf init` 把 source root 与 target project root 混用：带 `RDDF_PROJECT_ROOT=<spoke>`
  从 spoke 调用时，`_INSTALL_SOURCES` 检查看的是 `<spoke>/skills`、`<spoke>/_lib`，
  找不到源；而它应从**包安装根**（CLI 自身所在包）复制。

## 范围

**In Scope**:
- 引入单一 Python 解析 helper **`_lib/skill_root.py`**（新文件）：
  - `resolve_skill_dir(skill_name: str, project_root: str | Path | None = None) -> Path`
  - `resolve_skill_script(skill_name: str, rel: str, project_root: str | Path | None = None) -> Path`
  - `resolve_lib_script(rel: str, project_root: str | Path | None = None) -> Path`
  - `project_root=None` 时取 `os.environ.get("RDDF_PROJECT_ROOT") or resolve_project_root()`
    （helper 不读 env 作为唯一真源，允许显式传参，供测试注入）。
  - **解析顺序（定案，测试锁定）**：
    1. 包根：`<pkg_root>/skills/<name>/<rel>` / `<pkg_root>/_lib/<rel>`（`<pkg_root>` =
       `Path(__file__).resolve().parents[1]`，即 `_lib/` 的父目录；与
       `doctor_cmd.py:34-35` / `env_bootstrap_cmd.py:140` / `setup_cmd.py:152` 同一基准）
    2. 项目本地安装包：`<project_root>/.opencode/skills/rdd-workflow/skills/<name>/<rel>`
    3. per-skill 全局安装：`<HOME>/.agents/skills/<name>/<rel>`（`$HOME` 未设 ⇒ 跳过该层）
    4. 显式开发源：`$RDD_WORKFLOW_SRC/skills/<name>/<rel>`
  - 找不到时返回 `Path | None`（`None`）——调用方统一报「脚本缺失」并 return 3；helper 不抛异常。
- **9 个路径构造点全部改用该 helper / 包根**（不是 7 个 handler）：`roadmap_cmd.py`
  (`:119-163`) / `builder_cmd.py` (`:137,:225`) / `contract_check_cmd.py:48` /
  `deps_cmd.py:80` / `sync_hub_cmd.py:33` / `watch_hub_cmd.py:34` /
  `rdd_hub_bootstrap_cmd.py:57` / **`archive_cmd.py:31`**（解析到包根真实现
  `_lib/archive.sh`，不是 compat shim `skills/_lib/archive.sh`）/ **`init_cmd.py`
  source-root**。
- `init_cmd.py` 分开 **source root（包根）** 与 **target root（`args[0]` 或
  `RDDF_PROJECT_ROOT`）**：`_INSTALL_SOURCES` 检查与复制源取包根；默认 target 保持
  `str(project_root)` 不变；`source_root.resolve() == target.resolve()` 时友好提示并
  return（不抛异常、不半复制）；错误文案打印 source root（不再打印 `RDDF_PROJECT_ROOT`）。
- 失败语义统一（7 skill handler + archive）：解析不到脚本 ⇒
  `stderr: ❌ <sub>: 脚本缺失于 <resolved_path>（安装损坏，请重跑 install.sh）` + `return 3`。
- 回归守卫：AST 守卫扫描 `_lib/cli/*.py` 的 `BinOp(Div)` 链（含 `"skills"` 常量 + 左值名含
  `root`）；`migrate_improvements_cmd.py:104`（故意的 target-project 探测）用可扫描的
  allowlist 标记放行；附自检（多行形态须报红）。
- 新增集成测试：`tests/unit/test_cli_skill_script_resolution.py`（tier 顺序 + 每层路径 +
  9 个解析点）与 `tests/integration/test_global_install_external_project.bats` 新增 2–3 case
  （临时 spoke 跑 `roadmap list-features` 等真实子命令）。

**Out of Scope**:
- 不改 bash skill 脚本本体（`skills/**/*.sh` 的 internal root 逻辑属另一话题）。
- 不搬动/重命名 `skills/` 目录，不改 `skills/INSTALL.md` / 安装器布局（只在该文件加一行
  双根解析说明，若有）。
- 不改 `_NO_STATE_CHECK` 或 `resolve_project_root()`。
- 不改 `--help` 的 dispatcher 短路行为。
- **不迁移** `doctor_cmd.py:34-35` / `env_bootstrap_cmd.py:140` / `setup_cmd.py:152` 到
  helper（已直写包根、与 tier 1 同源，行为正确）。
- 不改 bash `skill_root.sh` 的 tier 顺序（它服务 bash skill 层，不是本 helper 的真源）。
- 不改 `migrate_improvements_cmd.py:104` 的 target-project 探测语义（只加 allowlist 标记）。

## What Changes

- 新增 `_lib/skill_root.py`（Python 解析器，API 见 In Scope）；tier 顺序 = 包根 →
  项目本地安装包 → `~/.agents/skills/<name>` → `$RDD_WORKFLOW_SRC`；找不到返回 `None`。
- 修改 **9 个路径构造点**（7 skill handler + `archive_cmd.py` + `init_cmd.py` source-root）；
  保持原有 `cwd=str(project_root)`（子进程仍在目标项目运行，只是**脚本体**从安装根取）；
  缺失时统一错误文案 + `return 3`。
- 修改 `_lib/cli/init_cmd.py`：源根 = 包根（`Path(__file__).resolve().parents[2]`）；
  `project_root` 仅作默认 target；`source_root.resolve() == target.resolve()` ⇒ 友好提示 +
  return；错误文案打印 source root。
- 新测试：
  - `tests/unit/test_cli_skill_script_resolution.py`：tier 顺序（每层一条）+ 9 个解析点；
  - AST 静态守卫（跨行 + `proj_root` 命名自检）+ `migrate_improvements_cmd.py:104` allowlist；
  - `tests/integration/test_global_install_external_project.bats` 新增 2–3 case（临时 spoke
    跑 `roadmap list-features` 等真实子命令）；
  - `tests/unit/test_cli_init.py` 的 fake_repo 夹具按新 source-root 语义调整。

## Acceptance

- [ ] **AC-1（spoke 可用）** 临时 git 项目（无 `<tmp>/skills/`，无 `RDDF_WORKFLOW_SRC` 干扰）
  下执行 `rddf roadmap list-features`：输出不含 `script not found` / `No such file` /
  `can't open file`；unit 层断言 `resolve_skill_script(...) == <包根>/skills/<name>/<rel>`
  且 `.is_file()`。
- [ ] **AC-2（9 路径点全覆盖 + AST 守卫）** `roadmap` / `builder` / `contract-check` / `deps` /
  `sync-hub` / `watch-hub` / `rdd-hub-bootstrap` / `archive` / `init(source-root)` 的路径构造
  全部走统一 helper 或包根（逐项断言解析路径存在）；AST 守卫对 `_lib/cli/*.py` 的
  `BinOp(Div)` 链含 `"skills"` 常量 + 左值名含 root 报红，`migrate_improvements_cmd.py:104`
  （allowlist 标记）放行，附多行写法自检。
- [ ] **AC-3（tier 顺序锁定）** 包根优先；包根缺该文件时依次回退
  `<proj>/.opencode/skills/rdd-workflow/skills/<name>` → `<HOME>/.agents/skills/<name>` →
  `$RDD_WORKFLOW_SRC/skills/<name>`；每层一条测试（临时目录造层），`$HOME` 未设安全跳过。
- [ ] **AC-4（init 源/目标分离 + self-install 守卫）** 在临时 spoke（cwd=临时 spoke，含
  `.rddf/state`）执行 `rddf init <target>` 成功（不报 `找不到源文件`），
  `<target>/.opencode/skills/rdd-workflow/` 下有 `skills/`、`_lib/`、`package.json`、
  `rddf.sh`；源来自包根（marker 断言）；`source_root == target` 时友好提示且不抛异常、不半复制。
- [ ] **AC-5（回归）** `./test.sh --gates` 绿；从源 checkout 仓根运行 `rddf roadmap
  list-features` 行为不变（`<repo>/skills/...` 结果一致）；`tests/unit/test_cli_init.py` 等
  既有单测（调整夹具后）全绿。
- [ ] **AC-6（失败语义统一 + 文案）** 脚本缺失时 7 skill handler + archive 统一 stderr「脚本
  缺失于 <resolved_path>（安装损坏，请重跑 install.sh）」+ `return 3`；`init` 错误文案打印
  source root 而非 `RDDF_PROJECT_ROOT`。
- [ ] **AC-7（e2e 挂载）** `tests/integration/test_global_install_external_project.bats` 新增
  2–3 个 case：临时 spoke + `rddf roadmap list-features` / `rddf rdd-hub-bootstrap --help`
  等无害子命令不报 script-not-found。

## Capabilities

- `rddf` 的上述 7 类子命令在全局安装 / 项目本地安装的 spoke 中可用（不再要求
  `<project>/skills/` 存在）。
- `rddf init` 可从已安装 CLI 向任意目标目录安装（source root 独立于 target root）。

## Impact

- 影响面：新增 `_lib/skill_root.py`（或复用）+ 8 个 `_lib/cli/*.py` 的路径构造 + 新测试
  （unit + integration）+ 可选 docs 一行。
- 兼容性：保留项目本地 skill 覆盖能力（`.opencode/skills` 优先），source checkout 行为
  不变；原 `<repo>/skills` 路径在源 checkout 下与包根重合（`Path(__file__).parents[2]`）⇒
  旧测试预期不变。
- 风险：若全局安装以 per-skill symlink（`~/.agents/skills/<name>`）而非打包形式存在，
  resolver 需兼顾（由 AC-3/AC-1 覆盖）；子进程 `cwd=project_root` 语义不变。
- 回滚：删除 helper 后恢复原路径构造（单 change 范围）。
