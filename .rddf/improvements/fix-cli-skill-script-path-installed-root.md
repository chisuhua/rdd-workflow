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
状态: 待审查
---

**优先级**: P0 | **来源**: 2026-12-15 HydraForge spoke 实测 | **阶段**: phase-4 | **分类**: core-impl | **类型**: fix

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
- 引入单一 Python 解析 helper（如 `_lib/skill_root.py::resolve_skill_script(skill, rel)`；
  实现可镜像 `_lib/skill_root.sh` 的顺序并加**包根**兜底/优先项，具体顺序须在实装时
  确定并被测试锁定）：
  - 项目本地安装优先：`<project>/.opencode/skills/<name>/<rel>`；
  - 包自身携带的 `skills/<name>/<rel>`（source checkout / 全局安装均可用，
    对应 `Path(__file__)` 所在包根；`doctor_cmd.py:34-35` 同一基准）；
  - `~/.agents/skills/<name>/<rel>`（per-skill 全局安装形态）；
  - `$RDD_WORKFLOW_SRC/skills/<name>/<rel>`（显式开发源）。
- 7 个 handler 的脚本查找全部改用该 helper（上表 7 项）。
- `init_cmd.py` 分开 **source root（包根）** 与 **target root（`args[0]` 或
  `RDDF_PROJECT_ROOT`）**：`_INSTALL_SOURCES` 检查与复制源取包根；默认 target 保持
  `str(project_root)` 不变。
- 回归守卫：新增测试扫描 `_lib/cli/*.py`，禁止再出现「以 `project_root / "skills"`（含
  `Path(project_root) / f"skills/..."` 形态）定位 skill 脚本」的写法（白名单为空）。
- 新增集成测试：临时 spoke（git init，无 `skills/`）+ 全局/包安装形态下
  `rddf roadmap list-features` 不再报 script-not-found（exit ≠ 3）。

**Out of Scope**:
- 不改 bash skill 脚本本体（`skills/**/*.sh` 的 internal root 逻辑属另一话题）。
- 不搬动/重命名 `skills/` 目录，不改 `skills/INSTALL.md` / 安装器布局。
- 不改 `_NO_STATE_CHECK` 或 `resolve_project_root()`。
- 不改 `--help` 的 dispatcher 短路行为。

## What Changes

- 新增 `_lib/skill_root.py`（Python 解析器；若已有等价模块则复用），含：
  `resolve_skill_dir(skill_name, project_root=None) -> Path` /
  `resolve_skill_script(skill_name, rel, project_root=None) -> Path`（找不到时抛清晰错误
  或返回 None 由调用方报错；统一错误文案）。
- 修改 7 个 handler 的 `_SUBCOMMAND_MAP`/script 构造用上述 helper；保持原有 `cwd=
  str(project_root)`（子进程仍需在目标项目运行，只是**脚本体**从安装根取）。
- 修改 `_lib/cli/init_cmd.py`：源根 = 包根（`skills`, `_lib`, `package.json`,
  `skills/cli/rddf.sh` 在该根下都存在）；`project_root` 仅作默认 target。
- 新测试：
  - `tests/unit/test_cli_skill_script_resolution.py`：各 handler 模拟 spoke（临时目录，
    无 `skills/`）解析到包内脚本；项目本地 `.opencode/skills/<name>` 存在时优先；
  - 静态反模式守卫（0 命中 `project_root / "skills"`）；
  - `init` 从临时 spoke（cwd=spoke，含 `.rddf/state`）以 `<target>` 参数调用 ⇒ 成功
    安装且源来自包根。

## Acceptance

- [ ] **AC-1（spoke 可用）** 临时 git 项目（无 `<tmp>/skills/`，无 `RDDF_WORKFLOW_SRC` 干扰）
  下执行 `rddf roadmap list-features`（或等价无害子命令）**不再**报
  `roadmap: script not found` / exit 3；脚本实际取自安装根（可由测试注入 marker 验证）。
- [ ] **AC-2（7 handler 全覆盖）** `roadmap` / `builder` / `contract-check` / `deps` /
  `sync-hub` / `watch-hub` / `rdd-hub-bootstrap` 的脚本查找全部走统一 helper（测试对每项
  断言解析路径存在）；存在静态扫描测试断言 `_lib/cli/*.py` 中
  `project_root / "skills"` 与 `Path(project_root) / f"skills/` 形态 0 命中。
- [ ] **AC-3（项目本地优先）** `<project>/.opencode/skills/<name>/<rel>` 存在（如用 marker
  文件模拟）时解析结果为该项目本地路径（与 `_lib/skill_root.sh` 顺序一致）；否则回退
  包根。
- [ ] **AC-4（init 源/目标分离）** 在临时 spoke（cwd=临时 spoke，含 `.rddf/state`）执行
  `rddf init <target>` 成功（不报 `找不到源文件`），且
  `<target>/.opencode/skills/rdd-workflow/` 下存在 `skills/`、`_lib/`、`package.json`、
  `rddf.sh`；源来自包根而非 `<spoke>/skills`。
- [ ] **AC-5（回归）** `./test.sh --gates` 绿；从源 checkout 仓根运行 `rddf roadmap
  list-features` / 原相关测试行为不变（原脚本定位 `<repo>/skills/...` 结果一致）。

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
