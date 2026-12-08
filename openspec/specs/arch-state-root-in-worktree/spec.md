# arch-state-root-in-worktree Specification

## Purpose
TBD - created by archiving change align-arch-state-root-in-worktree. Update Purpose after archive.

## Requirements

### Requirement: arch-state-root-alignment

state-only 上游阶段入口（rdd-arch 的两个入口）SHALL 把 `.arch-handoff.json` / `.arch-quality-report.json` / `.planner-feedback.json` / `reflect-friction.log` 写到 canonical 项目根，并在 change worktree 外保持可执行

#### Scenario: persistent-worktree-normalizes-state

- **WHEN** cwd 是 linked worktree（非 change worktree）且未设逃生阀
- **THEN** 四个 state 文件全部出现在 canonical 根，cwd 的 `.rddf/state` 不出现它们

### Requirement: artifact-read-root-independent

state-only 入口 MUST 从当前工作树 toplevel 读 ADR / roadmap / theme doc，且 artifact 读根 MUST 不随 state 落点变化；handoff 的路径字段 MUST 在 artifact 根下解析

#### Scenario: artifact-read-root-stays-on-cwd

- **WHEN** worktree 里新建一个 ADR 后运行 quality report
- **THEN** 该新 ADR 出现在报告的扫描集合中，而 handoff 从 canonical 根读取

### Requirement: change-worktree-rejection

state-only 入口 SHALL 在 change worktree 中拒绝执行并返回非零码与固定 token `change worktree`

#### Scenario: change-worktree-rejected

- **WHEN** cwd 位于 `<state_root>/.rddf/wt/` 之下，或 cwd 是 linked worktree 且 branch 为 `refs/heads/openspec/*`，或 cwd 是 linked worktree 且工作树内存在与 branch 同名的 `openspec/changes/<c>/`
- **THEN** 入口返回非零码，stderr 含 token `change worktree` 与 canonical 根路径，且两侧均不写入任何 state 或 artifact 文件
