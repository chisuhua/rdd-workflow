---
优先级: P1
来源: 2026-12-17 OpenCode 会话调用史复盘（knowledge-tranformer ses_d7dd3030）—— phase2_5_review/phase2_execute 在全局安装 symlink 布局下回落 pwd
阶段: phase-2
分类: bugfix
类型: fix
状态: "draft"
主题: 阶段步骤化执行
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**优先级**: P1 | **来源**: 2026-12-17 OpenCode 会话调用史复盘（KT ses_d7dd3030） | **阶段**: phase-2 | **分类**: bugfix | **类型**: fix

**主题**: 阶段步骤化执行

## 架构依据

`skills/rdd-builder/scripts/phase2_5_review.sh` 与 `phase2_execute.sh` 的 `_rddf_state_root()` 通过脚本 `../../..` 推导 pkg 根，并在找不到 `$pkg/_lib/worktree.sh` 时回落 `pwd`；`phase2_5_review.sh` 的 `PKG_ROOT` 也直接取 `../../..` 无兜底。全局安装/skill 级 symlink 布局下该推导可能解析到缺少 `_lib` 的目录，导致状态根/包根错误（实测回落 pwd），影响 handoff/state 写入与 python import。

## 范围

### In Scope
- 修复 `phase2_5_review.sh`、`phase2_execute.sh`（必要时同类 phase 脚本）在全局安装 symlink 布局下的 pkg/state root 解析。
- 复用已验证的包根解析策略（与 `_resolve_pkg_root`/skill_root 一致）并保留 dev checkout 优先。
- 增加脚本级/集成回归测试覆盖全局安装布局。

### Out of Scope
- 不改变 phase2/phase2.5 业务语义与退出码契约（除缺失依赖时的明确报错）。
- 不重构所有 rdd-builder 脚本（本次聚焦实测受影响脚本）。

## Why

builder 阶段脚本在全局安装场景下选错根会把状态写到错误位置或导入失败，造成流程中断/状态丢失，破坏“第三方项目可直接使用全局安装”的基本契约。

## What Changes

- 为 `phase2_5_review.sh` 引入与 `phase2_execute.sh` 同级的 pkg-root 兜底解析。
- 让 `_rddf_state_root()` 在 pkg 解析失败时按已知安装位置兜底，不静默以 `pwd` 作为错误根（或在无法定位时给出明确错误）。
- 补充 smoke/integration 测试覆盖 symlink/global-install 布局。

## Acceptance

- [ ] 在模拟全局安装（skill 级 symlink）布局下运行 `phase2_5_review.sh`/`phase2_execute.sh`，能正确解析 pkg root 与 state root。
- [ ] 找不到 `_lib/worktree.sh` 时不再静默写入错误 cwd 状态；行为可诊断。
- [ ] 现有 worktree/phase2/phase2.5 测试不回归。

## Capabilities

- `builder-scripts`: phase2/phase2.5 在全局安装布局下正确解析包根与状态根。

## Impact

- 正面：修复全局安装场景下 builder 阶段状态落点错误。
- 风险：根解析顺序调整可能影响 dev checkout；需保持“脚本所属包优先”。
- 兼容：仅增强解析与错误可诊断性。

## 验收标准

- [ ] 新增回归测试覆盖全局安装 symlink 布局并通过。
- [ ] 实测复现路径（KT 场景）不再回落到错误 `pwd`。
