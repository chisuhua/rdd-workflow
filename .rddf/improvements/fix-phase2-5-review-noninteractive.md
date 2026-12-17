---
优先级: P3
来源: 2026-12-17 OpenCode 会话调用史复盘（rdd-workflow 调用链）—— phase2_5_review 非交互场景需手工 pipe
阶段: phase-2
分类: ux
类型: fix
状态: "draft"
主题: 阶段步骤化执行
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**优先级**: P3 | **来源**: 2026-12-17 OpenCode 会话调用史复盘 | **阶段**: phase-2 | **分类**: ux | **类型**: fix

**主题**: 阶段步骤化执行

## 架构依据

`skills/rdd-builder/scripts/phase2_5_review.sh` 在无 `--auto-approve` 时通过 `read -r -p "Choose [1-4]:"` 读取 stdin；在非交互执行（CI/agent shell 无 TTY）下会阻塞或失败，需要调用方手工 `printf '1\n' | ...`。脚本已支持 `--auto-approve`，但缺少显式的非交互检测与可操作提示/兜底。

## 范围

### In Scope
- 为 phase2_5_review 增加非交互场景的明确行为（报错提示或受控兜底）。
- 文案提示 `--auto-approve`/输入方式。
- 补测试覆盖非交互输入行为。

### Out of Scope
- 不改变 4 选项语义与 review_status 写入契约。
- 不移除人工交互模式。

## Why

非交互执行是 agent/自动化常见场景；当前行为不透明，容易造成卡住或误用。

## What Changes

- 检测 stdin 非 TTY（或 read 失败）时给出明确错误与示例，或支持明确的环境变量兜底（需避免隐式默认选择）。
- 更新 SKILL/脚本注释（如需要）。

## Acceptance

- [ ] 非交互无 `--auto-approve` 时，脚本快速失败并给出可操作提示（包含 `--auto-approve` 示例）。
- [ ] `--auto-approve` 与交互输入行为保持不变。
- [ ] 新增测试覆盖非交互路径。

## Capabilities

- `builder-review-noninteractive`: phase2.5 review 在非交互环境行为可诊断、可控。

## Impact

- 正面：减少 agent 自动化卡点。
- 风险：行为变化可能影响依赖 stdin 阻塞的旧脚本；需以明确报错替代静默阻塞。
- 兼容：保留显式参数路径。

## 验收标准

- [ ] 在无 TTY 环境执行脚本得到明确提示并退出非 0（除非显式 auto-approve）。
- [ ] 现有 phase2_5 review 测试通过。
