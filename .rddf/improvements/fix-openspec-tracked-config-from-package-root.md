---
优先级: P1
来源: 2026-12-17 OpenCode 会话调用史复盘（rdd-workflow 调用链）—— 目标项目无 `_lib/project_config.sh` 时 openspec_tracked 被忽略
阶段: phase-2
分类: bugfix
类型: fix
状态: "draft"
主题: 阶段步骤化执行
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**优先级**: P1 | **来源**: 2026-12-17 OpenCode 会话调用史复盘 | **阶段**: phase-2 | **分类**: bugfix | **类型**: fix

**主题**: 阶段步骤化执行

## 架构依据

多处脚本通过 `"$project_root/_lib/project_config.sh"` 是否存在来决定能否读取 `.rddf/project.yaml` 的 `git.openspec_tracked`：`_lib/env_checks.sh:95-97`、`_lib/ship_execution_mode.sh:93-95`、`_lib/archive.sh:1277-1279,1631-1633`、`skills/rdd-builder/scripts/phase3_archive.sh:202-204`、`_lib/discover-arch-artifacts.sh:173`。对使用全局安装/包安装的 spoke 项目，目标项目根通常没有 `_lib/project_config.sh`，导致配置被静默忽略。

## 范围

### In Scope
- 让 openspec_tracked 配置加载不依赖目标项目根存在 `_lib/project_config.sh`。
- 统一从 rdd-workflow 包根/已安装位置解析 `project_config.sh`（或等价实现）后读取目标项目 `.rddf/project.yaml`。
- 覆盖 archive/env_checks/ship_execution_mode/phase3_archive/discover-arch-artifacts 受影响路径。

### Out of Scope
- 不改变 `project.yaml` schema。
- 不修改 openspec_tracked 的业务默认值语义。

## Why

`openspec_tracked=false` 是 spoke/异构项目的关键配置。静默忽略会让 archive/env/执行模式按 tracked 路径运行，产生错误分支选择或误报。

## What Changes

- 抽取/复用“从包根定位 project_config.sh”的 helper（bash）。
- 替换受影响脚本中的项目根守卫为包根守卫；项目根仅用于定位 `.rddf/project.yaml`。
- 增加集成测试：目标项目有 `.rddf/project.yaml` 但无 `_lib/project_config.sh` 时仍能读取 openspec_tracked。

## Acceptance

- [ ] 目标项目无 `_lib/project_config.sh` 但有 `.rddf/project.yaml(git.openspec_tracked=false)` 时，受影响脚本按 false 生效。
- [ ] rdd-workflow 仓库自身（项目根含 `_lib/project_config.sh`）行为不回归。
- [ ] 新增回归测试覆盖至少 archive/env_checks/ship_execution_mode 一条路径。

## Capabilities

- `project-config-loading`: 在全局安装/目标项目场景正确加载 `openspec_tracked`。

## Impact

- 正面：spoke 项目配置不再被静默忽略。
- 风险：包根解析错误会影响配置加载；需保留明确 fallback/报错。
- 兼容：仅修复加载来源，不改变配置键。

## 验收标准

- [ ] 复现“目标项目无 `_lib/project_config.sh`”场景，openspec_tracked=false 被读取。
- [ ] 受影响脚本回归测试通过。
