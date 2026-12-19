---
优先级: P1
来源: 2026-12-17 OpenCode 会话调用史复盘（rdd-workflow 调用链）—— 目标项目无 `_lib/project_config.sh` 时 openspec_tracked 被忽略
阶段: phase-2
分类: bugfix
类型: fix
主题: 阶段步骤化执行
状态: "✅ **已完成并归档**（2026-12-18 归档） · 原记录：已批准（2026-12-17 · planner 审查通过 + 修订（metis 1 轮 11 条全采纳：6 点位扩为全部 project.yaml 读取点 / PROJECT_ROOT 逐点固定 / 唯一定位方式 / 负前置判别场景 / bool+字符串 / 缓存与 PyYAML 移出 Out of Scope）· metis 真审查 1 轮）"
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**优先级**: P1 | **来源**: 2026-12-17 OpenCode 会话调用史复盘（rdd-workflow 调用链） | **阶段**: phase-2 | **分类**: bugfix | **类型**: fix

**主题**: 阶段步骤化执行

## metis 结论（planner 阶段固定审查者 · 1 轮）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **`discover-arch-artifacts.sh:173` 口径矛盾** | 它读的是 `adr.pattern` 不是 `openspec_tracked`，In Scope 却以 `openspec_tracked` 限定 | **采纳**：In Scope 扩为**全部 project.yaml 读取点**（5 个 `openspec_tracked` 点位 + 1 个 `adr.pattern` 点位 = 6 点位），Why 明写两类消费 |
| M-2 **仅换 source 路径不够：`PROJECT_ROOT` 未固定** | `project_config.sh:38-50` 的 `project_yaml_get` 用 `${PROJECT_ROOT:-git rev-parse --show-toplevel}` 定位 yaml / 落缓存；`archive.sh:1277` 用 `$main_root`，与 `$PROJECT_ROOT`/cwd 可能不同（worktree 场景）⇒ 仍可能读错项目 | **采纳**：In Scope 逐点固定 `PROJECT_ROOT` 到实际目标根（`env_checks`→`$project_root`、`ship_execution_mode`→`$_project_root`、`archive`→`$main_root`、`phase3_archive`→lightweight 的 `$PROJECT_ROOT`、`discover-arch-artifacts`→`$PROJECT_ROOT`）；单列 AC-2 |
| M-3 **双 AC 段自身违规** | 草稿同时 `## Acceptance` 与 `## 验收标准`，只取后者 ⇒ 核心 AC 被丢弃 | **采纳**：合并为单一 `## Acceptance` 段（本文件已修） |
| M-4 **定位方式不唯一**（“或等价实现”） | `dirname BASH_SOURCE` / `resolve_rdd_lib_dir` / `$PKG_ROOT` 三者在不同布局结果不同 | **采纳**：定案 —— `_lib/*.sh` 内用库自身目录 `dirname "${BASH_SOURCE[0]}"`（先例 `_lib/quick_closeout.sh:238-240` 的 `_QC_LIB_DIR`）；`skills/*/scripts/*.sh` 用已解析的 `$PKG_ROOT`（`phase3_archive.sh` 已有）；**删除“或等价实现”**，禁止新增 loader |
| M-5 **AC3 只要求“至少一条路径”判别力不足** | 允许半截修复 | **采纳**：改为逐点 6 点位断言（或 helper 单测 + 每调用点断言） |
| M-6 **现有测试无判别力** | `test_archive_gate_tracked_false.bats:26`、`test_archive_with_openspec_tracked_false.bats:29` 都把 `_lib/project_config.sh` 拷/链到临时项目根 ⇒ 修复前后都过 | **采纳**：新增测试**不放** `_lib/` 到目标项目根，显式负前置 `[ ! -f "$proj/_lib/project_config.sh" ]`；修复前该用例必须 RED |
| M-7 缺“观测值会从 true 变 false”的说明 | 修复后行为反转需纳入验收 | **采纳**：Why/Impact 写明；AC-4 断言该反转在配置层面生效且既有仓自身不回归 |
| M-8 布尔形态判定三处不一致 | `archive.sh:1283` 比 `false|False`，`ship_execution_mode.sh:100-102` 比四种；修复后配置真生效，形态不一致会暴露 | **采纳**：AC 覆盖 YAML bool `false` 与字符串 `"false"` 两种写法（两种都生效） |
| M-9 **缓存陈旧 / YAML 解析失败静默默认 true** | `project_config.sh:46-53` 的空 `{}` 缓存不刷新；`_load_project_config_python` 解析失败打 ERROR 返回 `{}` ⇒ 默认 true | **采纳（另案）**：Out of Scope，登记 `另案（backlog：project-config-cache-and-pyyaml-failure-semantics）` |
| M-10 AI slop：逐点内联一套 guard | 6 份 repeat | **采纳**：见 M-4（单一做法，不新 loader）；并接受 6 点位各自复用同一行式（不强制抽取 helper） |
| M-11 失败路径语义未写 | PyYAML 缺失 / yaml 坏 → 静默默认 true | **采纳**：归 M-9 的 `另案（backlog：project-config-cache-and-pyyaml-failure-semantics）` 范围；本次不改变该语义，Out of Scope 写明 |

## 架构依据

多处脚本通过 `"$project_root/_lib/project_config.sh"` 是否存在来决定能否读取 `.rddf/project.yaml`：

| 点位 | 读的键 | 现行 guard |
|---|---|---|
| `_lib/env_checks.sh:95-97` | `git.openspec_tracked` | `[ -f "$project_root/.rddf/project.yaml" ] && [ -f "$project_root/_lib/project_config.sh" ]` |
| `_lib/ship_execution_mode.sh:93-95` | `git.openspec_tracked` | `[ -f "$_project_root/..." ] && [ -f "$_project_root/_lib/project_config.sh" ]` |
| `_lib/archive.sh:1277-1279` | `git.openspec_tracked` | `[ -f "$main_root/..." ] && [ -f "$main_root/_lib/project_config.sh" ]` |
| `_lib/archive.sh:1631-1633` | `git.openspec_tracked`（`commit_archive_moves`） | 同上 |
| `skills/rdd-builder/scripts/phase3_archive.sh:202-204` | `git.openspec_tracked`（lightweight） | `[ -f "$PROJECT_ROOT/..." ] && [ -f "$PROJECT_ROOT/_lib/project_config.sh" ]` |
| `_lib/discover-arch-artifacts.sh:173` | `adr.pattern` | `local _helper="${PROJECT_ROOT:-.}/_lib/project_config.sh"; [ -f "$_helper" ]` |

对使用全局安装 / 包安装的 spoke 项目，目标项目根通常**没有** `_lib/project_config.sh`，
上述 guard 整条不成立 ⇒ `.rddf/project.yaml` 被静默忽略（`openspec_tracked` 回落默认 `true`、
`adr.pattern` 回落默认）。

**正确先例**：`_lib/quick_closeout.sh:238-240` 用库自身目录（`$_QC_LIB_DIR/project_config.sh`）
定位 —— `_lib/` 是包的一部分，不依赖目标项目根。`_lib/project_config.sh:44-50` 的
`project_yaml_get` 用 `${PROJECT_ROOT:-$(git rev-parse --show-toplevel ...)}` 定位目标项目
`.rddf/project.yaml` ⇒ 调用方必须把 `PROJECT_ROOT` 固定到**实际目标项目根**（不是 cwd 猜）。

## 范围

### In Scope

- 6 个点位（见上表）改为从**包根**定位 `project_config.sh`：
  - `_lib/*.sh` 内：`dirname "${BASH_SOURCE[0]}"`（同 `_lib/quick_closeout.sh` 先例）；
  - `skills/rdd-builder/scripts/phase3_archive.sh`：用已解析的 `$PKG_ROOT/_lib/project_config.sh`；
  - 删除“或等价实现”，不新增第二套 loader / tier 列表。
- 逐点把 `PROJECT_ROOT` 固定到实际目标根再调 `project_yaml_get`：
  `env_checks`→`$project_root`、`ship_execution_mode`→`$_project_root`、`archive`→`$main_root`
  （两处）、`phase3_archive`→lightweight 的目标根、`discover-arch-artifacts`→`$PROJECT_ROOT`。
- 新增集成测试：目标项目有 `.rddf/project.yaml` 但**无 `_lib/project_config.sh`**（负前置断言）。

### Out of Scope

- 不改变 `project.yaml` schema。
- 不修改 `git.openspec_tracked` / `adr.pattern` 的默认值语义（无 yaml ⇒ 保持默认 `true` / 默认 pattern）。
- 不修 `_lib/project_config.sh:46-53` 的空 `{}` 缓存不刷新问题 —— `另案（backlog：project-config-cache-and-pyyaml-failure-semantics）`。
- 不改变 `_load_project_config_python` 在 PyYAML 缺失 / YAML 解析失败时打 ERROR + 回落 `{}`（静默默认 true）的语义 —— 同上 `另案（backlog：project-config-cache-and-pyyaml-failure-semantics）`。
- 不审计 `skill_root.sh::resolve_rdd_lib_dir` 的 tier 顺序 —— `另案（backlog：resolve-rdd-lib-dir-tier-audit）`。
- 不改 `_lib/quick_closeout.sh`（已是正确先例）。
- 不改 `archive.sh` 等处的业务分支语义（只改配置读取来源与根固定）。

## Why

`openspec_tracked=false` 是 spoke/异构项目的关键配置。静默忽略会让 archive/env/执行模式按 tracked
路径运行，产生错误分支选择或误报；修复后同一项目的**观测值会从 `true` 变为 yaml 里的 `false`**
（现状即 bug 的副作用，这是预期行为变化）。`adr.pattern` 读取点同属一类静默忽略。

## What Changes

- 6 点位把 `project_config.sh` 的定位从 `$<project>/_lib/` 改为包根（`dirname BASH_SOURCE` 或 `$PKG_ROOT`）。
- 逐点固定 `PROJECT_ROOT` 到目标项目根后再 `project_yaml_get`（防读错项目 / 读错 yaml）。
- 新增回归测试（目标项目无 `_lib/project_config.sh`；负前置断言；bool 与字符串两写形态）。

## Acceptance

- [ ] **AC-1（逐点 6 点位 · 判别性）** 目标项目有 `.rddf/project.yaml`（`git.openspec_tracked: false` / `adr.pattern` 非默认）且**无 `_lib/project_config.sh`**（负前置断言 `[ ! -f "$proj/_lib/project_config.sh" ]`）：6 个点位（`env_checks` / `ship_execution_mode` / `archive` ×2 / `phase3_archive` / `discover-arch-artifacts`）全部按配置值生效（逐点位断言，**不允许只测一条**）。修复前该用例必须 RED。
- [ ] **AC-2（固定 PROJECT_ROOT = 目标根）** 当目标根与 cwd / `$PROJECT_ROOT` 不同（如 `archive` 的 `$main_root` 场景）时，读的是**该目标根**的 `.rddf/project.yaml`（构造两目录不同配置断言读的是目标根，不是 cwd 的）。
- [ ] **AC-3（负前置必备）** 新测试不把 `_lib/project_config.sh` 放到/链到目标项目根；既有 `test_archive_gate_tracked_false.bats` / `test_archive_with_openspec_tracked_false.bats` 因会放 `_lib` 无判别力，新测试须独立覆盖该缺口。
- [ ] **AC-4（形态 + 仓库自身不回归）** YAML bool `false` 与字符串 `"false"` 两种写法均生效；rdd-workflow 仓库自身（项目根含 `_lib/`）行为不回归；无 `.rddf/project.yaml` 时保持默认 `true` 不变。
- [ ] **AC-5（门）** 受影响脚本既有测试 + 新增测试通过；`./test.sh --gates` 全绿。

## Capabilities

- `project-config-loading`: 在全局安装 / 目标项目场景正确加载 `openspec_tracked` 与 `adr.pattern`（从包根定位 helper + 目标根固定）。

## Impact

- 正面：spoke 项目配置不再被静默忽略；`openspec_tracked=false` / `adr.pattern` 真正生效。
- 行为变化：配置被正确读取后，同一 spoke 项目观测值可能从 `true` 变为 `false`（预期）。
- 风险：包根定位错误会影响配置加载；已按 M-4 定案单一做法并保留既有 fallback。
- 兼容：不改变配置键与默认值语义。
- 回滚：6 点位分别单点可回退。
