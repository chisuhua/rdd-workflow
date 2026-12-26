# arch-handoff-cross-tree-diagnostics Specification

## Purpose
TBD - created by archiving change align-arch-state-root-diagnostics. Update Purpose after archive.

## Requirements

### Requirement: cross-tree-handoff-detection

handoff 的消费者 SHALL 在 `artifact_root` 与自身工作树不一致时产生一条非阻断 notice；当 handoff 携带 `adr_fingerprint` 时，指纹与当前 ADR 集不一致 SHALL 另行产生一条 notice

#### Scenario: cross-tree-notice-nonblocking

- **WHEN** 消费者在 A 树读到由 B 树写入的 handoff（同 ADR 集）并运行 arch 质量门
- **THEN** 输出一条 artifact_root 相关的 notice，报告 passed 仍为 True，且 strict 模式不将其升级为失败

### Requirement: planner-feedback-fingerprint-staleness

planner feedback 的 stale 判定 SHALL 在 `computed_from.adr_fingerprint` 与当前 ADR 集不一致时判 stale，即使 arch_handoff_revision 未变

#### Scenario: fingerprint-staleness-without-revision-bump

- **WHEN** 另一棵 ADR 集不同的树覆盖了 canonical handoff，revision 递增但 feedback 的 computed_from 记录的是旧指纹并重新计算 planner feedback
- **THEN** 该 feedback 被标记为 stale

### Requirement: submodule-phase-path-split

arch phase 在 submodule 内 SHALL 把 handoff 与 sessions.json 写入 submodule 自身根，而治理 ledger 写入 superproject

#### Scenario: submodule-phase-actual-paths

- **WHEN** 在 git submodule 内完成一次 arch phase
- **THEN** `.arch-handoff.json` 与 `sessions.json` 位于 submodule 根，`ledger.jsonl` 位于 superproject，三条路径均可断言
