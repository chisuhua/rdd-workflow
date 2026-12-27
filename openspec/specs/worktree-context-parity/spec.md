# worktree-context-parity Specification

## Purpose
TBD - created by archiving change add-worktree-context-parity-check. Update Purpose after archive.

## Requirements

### Requirement: worktree SHALL 按声明式清单携带上下文子树

项目配置 `.rddf/project.yaml` 的 `git.context_paths`（相对路径列表）SHALL 能声明「被 gitignore 但被仓内判据依赖」的子树；worktree 建立时 SHALL 按清单把该子树从主仓复制进 worktree，语义为**只补缺失**（目标已存在且内容不同 ⇒ 不覆盖并告警；永不删除）

#### Scenario: 声明的上下文子树出现在新 worktree

- **WHEN** 项目配置声明了 `git.context_paths` 子树，且从主仓新建一个 worktree
- **THEN** worktree 内该子树存在，常规文件（regular file）集合与主仓逐路径一致

### Requirement: worktree 上下文缺失 SHALL 可检出

worktree 建立后 SHALL 比对主仓与 worktree 在清单子树上的常规文件集合；缺失 SHALL 在 stderr 报出相对项目根的路径，独立检查入口 SHALL 以非零退出码标出

#### Scenario: 上下文文件被删后被检出

- **WHEN** worktree 内一个上下文文件被删除，且上下文 parity 检查运行
- **THEN** 检查报出该文件的相对路径且退出码非零

### Requirement: 未声明上下文子树时行为 SHALL 与现状逐字一致

未配置 `git.context_paths`（未设或空列表）时 SHALL 既不复制子树也不产出上下文相关报告

#### Scenario: 未声明时零影响

- **WHEN** 项目未配置上下文清单，且 worktree 流程运行
- **THEN** 无上下文复制发生，且无上下文相关报告

### Requirement: doctor SHALL 识别 openspec 下的子路径排除形态

`rddf doctor --category gitignore` SHALL 识别 `openspec/<子路径>` 形式的排除条目并落入 3×3 真值表判定：tracked=false 且已有 `openspec/` 或 `openspec/changes/` 合法形态时子路径条目不再额外告警；tracked=false 且仅有子路径排除时 SHALL 报 WARNING 具名 `.gitignore`（子路径排除不满足硬防护契约）；tracked 为 true 或未设且仅有子路径排除时 SHALL 报反向不一致 WARNING 具名 `.gitignore`（不得静默）

#### Scenario: 子路径排除被识别

- **WHEN** `.gitignore` 含 `openspec/changes/archive/` 且 `git.openspec_tracked` 未设，`rddf doctor --category gitignore` 运行
- **THEN** 有一条 WARNING 具名 `.gitignore` 并指出该子路径排除与 tracked 设定不一致
