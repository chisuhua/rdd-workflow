# ADR-0017: rddf-session — 用户视角工作流会话

> **v3.0.0 note**: Originally authored as "spec-workflow". Renamed to "rdd-workflow" in v3.0.0 (2026-07-22). See ADR-0023.


> **状态**: ✅ 已采纳（已实施）；owner 解析 / 并发判定 / schema 字段 / 术语四处条款 2026-12-02 起由 [ADR-0064](ADR-0064-session-layering-contract.md) 增补（见文末修订段）
> **日期**: 2026-07-09
> **决策者**: sisyphus
> **依据**: ADR-0003 (三阶段架构), ADR-0010 (多会话管理), ADR-0016 (arch discovery contract)
> **版本目标**: v2.0.2

## Context

rdd-workflow v2.0 实现了三阶段状态机（`guide-arch` → `guide-plan` → `guide-ship`），但**没有跨 OpenCode 会话的 workflow 上下文连续性**：

- 在 OpenCode session A 中执行 `guide-plan` Phase 2 后中断
- 在 OpenCode session B 中只能看到 `iteration.json` 知道有 proposed changes
- 但**无法知道**之前创建了哪些 artifact、卡在哪一步、是否在并行 worktree 中有未完成工作

ADR-0010 设计了 `SessionCoordinator`/`SessionManager` Python 抽象，但：

1. 这些类从未被 `loop_engine.py` 或任何 skill 导入使用
2. `state_vector.py` 的 schema `additionalProperties: false` 阻止了 ADR-0010 v2.0 设计的 `session_info`/`sub_sessions` 字段写入

## Decision

引入 **`rddf-session`** —— 用户视角的工作流会话抽象，叠加在 v2.0 SessionCoordinator 之上：

1. **项目级 `.rddf/state/sessions.json`**（gitignored）持久化所有 rddf-session 生命周期
2. **`guide-arch`/`guide-plan`/`guide-ship`** 在入口自动创建/查找对应 kind 的 rddf-session
3. **5 分钟心跳刷新 + 30 分钟超时 → orphaned**
4. **跨 OpenCode session 冲突时 4 选项软提示**：放弃/转移/强制/查看
5. **`state_vector.py` schema 放宽**：允许 `session_management.active_sessions[]` 包含 `owner_opencode_session_id` 和 `rddf_session_id` 字段（向后兼容）

## Schema (v1)

rddf-session 必须匹配 `skills/_lib/schemas/sessions_schema.json` v1：

```json
{
  "version": 1,
  "sessions": [
    {
      "session_id": "rds_<12 hex>",
      "kind": "stage_arch | stage_plan | stage_ship",
      "owner_opencode_session_id": "ses_xxx | null",
      "parent_session_id": "rds_yyy | null",
      "goal": {"intent": "guide-arch", "subject": "...", "expected_outcome": "..."},
      "state": "active | completed | failed | orphaned | abandoned",
      "attached_changes": ["change-x"],
      "context_pointer": ".rddf/state/.arch-handoff.json",
      "started_at": "ISO 8601",
      "last_heartbeat": "ISO 8601",
      "ended_at": "ISO 8601 | null",
      "end_reason": "arch-done | heartbeat-timeout | ..."
    }
  ]
}
```

## State Machine

```
        ┌──────────┐
        │  active  │
        └────┬─────┘
             │
   ┌─────────┼──────────┐
   ↓         ↓          ↓
completed  failed    orphaned
   (arch-done / archive)   (gate拒绝)        (心跳>30min)
```

移除 ADR-0010 的 `paused` 状态（arch-done 后不允许"恢复"）。

## Implementation

- **`skills/_lib/rddf_session.py`**: `RddfSessionCoordinator` 封装 SessionCoordinator + 原子写 + 心跳 + 冲突检测（24 单元测试 + 5 集成测试）
- **`skills/_lib/schemas/sessions_schema.json`**: JSON Schema v1 校验
- **`skills/rddf-session.md`**: 用户入口（list/show/resume/abandon/archive-history 5 子命令）
- **修改 `state_vector.py` schema**: 添加 `owner_opencode_session_id` 和 `rddf_session_id` 可选字段到 `active_sessions[]` 项
- **修改 `guide-arch.md`/`guide-plan.md`/`guide-ship.md`**: 入口创建 + 阶段关闭 hooks

## Backward Compatibility

- 完全兼容。rddf-session 是叠加层，不修改 `SessionCoordinator`/`SessionManager` API
- 现有调用者（loop_engine/agents 模块）不被破坏
- `state_vector.py` schema 修改仅添加可选字段，不影响现有字段

## Consequences

### 正面
- **跨 OpenCode session 恢复**：用户在 session B 中可以列出 session A 创建的 rddf-session 并选择继续
- **冲突安全**：4 选项软提示避免静默合并
- **心跳机制**：30 分钟超时自动标记 orphaned，避免无限期悬挂
- **零新依赖**：仅使用 stdlib + 现有 state_vector 原子写模式
- **24 + 5 = 29 个测试覆盖**：create/find/list/update/attach/detach/heartbeat/conflict/transfer/abandon/archive/idempotency/lifecycle/cross-opencode/worktree-decoupling/orphaned-recovery

### 风险
- **schema 修改对 state_vector**：仅添加可选字段，单元测试已覆盖
- **sessions.json 累积过大**：提供 `archive-history` 命令自动迁移历史
- **心跳误判**：5 分钟刷新粒度合理，list/show/resume 自动刷新
- **POSIX-only 锁**：使用 `fcntl.flock`，Windows 需替换

## Migration Plan

### Deployment

1. P0 Schema：sessions_schema.json + state_vector.py schema 放宽（已完成）
2. P1 核心：rddf_session.py + 24 单元测试（已完成）
3. P2 Skill 集成：3 个 guide 技能 hooks + rddf-session.md（已完成）
4. P3 集成测试：5 integration tests（已完成）
5. P4 文档：ADR-0017 + ADR-0010 状态更新 + 用户指南（本次）

### Rollback

删除 `rddf_session.py`、`sessions_schema.json`、`rddf-session.md`，撤销 3 个 guide 技能入口修改。sessions.json 保留无影响（仅不被读取）。

## 修订 2026-12-02（会话四层分离）

本篇的四处条款由 [ADR-0064](ADR-0064-session-layering-contract.md) 增补（**不取代**本篇其余决策）：`owner` 的解析与身份语义、并发判定的权威归属、`sessions.json` 的 schema 字段集、术语约定。

1. **owner 解析**：本篇 Decision §3 与 Schema 段隐含的 owner 解析链（实现载体 `skills/rddf-session/scripts/rddf_session_hooks.sh`：env → 1.5 层 `RDDF_OPENCODE_SESSION_AWARE` 探测（opt-in）→ `~/.cache/rddf-session-owner` → `/proc` 探测 → trap 上下文 shell PID）保留，但**owner 的语义更正为「执行体」**；新增委托链反查 —— 执行体身份以治理面 `pair.json` 中本工作树的**占槽条目**（`state ∈ {dispatching, active}`）为准，delegate 场景下 `front_session_id` 才是发起者。解析来源与场景标记随记录落盘（`owner_source` / `execution_scope`），降级链命中不得被当作确定身份。
2. **并发判定**：本文隐含的「同 kind 阶段单例」不再是对并发控制的唯一权威 —— 让位需**两条同时满足**：治理面存在本工作树的**占槽态**条目，**且**当前会话的 owner 解析命中该条目（本会话正是该占槽执行体）。仅「存在本工作树条目」不构成让位依据（delegate 完成后条目必然残留 `idle`，且槽位管不到主会话）。
3. **schema 字段**：`sessions_schema.json` 的字段集更名 `owner_opencode_session_id` → `execution_session_id`（语义正名：该字段记执行体，非发起者），新增可选字段 `front_session_id` / `owner_source` / `execution_scope`；读时归一化兼容旧字段名，写只写新字段名；**不 bump 版本号**（版本号为能力谱系描述，既有整数已被占用）。
4. **术语**：本篇的 "session" 一律指**工作流会话**（workflow session）；与平台会话 / 治理面工程会话的区分见 ADR-0064 Decision 6 与 `docs/architecture/multi-session.md` 术语表。

## References

- ADR-0003 — 三阶段架构（arch → plan → ship）
- ADR-0010 — 多会话管理（SessionCoordinator/SessionManager）
- ADR-0016 — Arch discovery contract
- `docs/v2-workflow-overview.md` §4.5 rddf-session + 闭环 11
- `docs/v2-multi-session-guide.md` rddf-session 用户指南
- `openspec/changes/add-rddf-session/` — OpenSpec change artifacts

## Cross-Reference

- **spec 2026-07-14** (`docs/superpowers/specs/2026-07-14-rddf-session-binding-design.md`) — extends this ADR with discoverable binding + next-session recommendation. Adds `RddfSessionCoordinator.find_current_binding()` and `find_next_recommendation()` (read-only methods), `rddf-session current` subcommand, and `scan_session_binding()` integration into `guide`. No schema changes.