# p0-improvement-source-resolution Specification

## Purpose
TBD - created by archiving change fix-p0-improvement-change-name-coupling. Update Purpose after archive.

## Requirements

### Requirement: p0-improvement-source-resolution

系统 SHALL 按四级优先级解析 P0 的 improvement 来源（CLI `--from-improvement` > builder handoff `improvement_name` > basename 回落 > 失败），并在执行路由（case 1 / case 5，含 auto-pick 自动落入）既无 proposal.md 又解析不到 improvement 时非零退出且指名缺失路径与两个出口；豁免 MUST 只取决于工件存在性而非路由触发方式。

#### Scenario: 一个 improvement 派生两个 change

- **WHEN** change-1 已归档、change-2 无同名 improvement 文件、以 `--from-improvement` 指向源 improvement 进 P0
- **THEN** 系统 SHALL 生成 `## Acceptance` 段与源 improvement 逐字节一致的 proposal.md，并 MUST 在头部发射机读字段 `ac_sharing: full` / `source_improvement` / `siblings`；AND 解析结果 SHALL 写入 builder handoff 供 P0 重入复用
