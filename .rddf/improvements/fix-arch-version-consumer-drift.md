---
优先级: P2
来源: 'ADR-0066 勘误修订段（2026-12-08）登记的两条 **builder 域**遗留 —— ① `skills/rdd-doctor/scripts/checks/arch_audit_check.py` 仍判 `version not in (1, 2)`，而写者产 `version: 3` ⇒ 用当前写者跑过 arch 的项目，每次 `rddf doctor` 仍报一条 `WARNING: unknown schema version: 3 (expected 1 or 2)`（与 ADR 原文所指的「永久 warning」同根因的**滞后消费者**）；② `_lib/arch_quality_gate.py` 的 `_check_handoff_actionable` docstring 仍写「`version` is 1 (consumer compatibility)」，与实现（接受 1 与 3）矛盾。用户 2026-12-08 口令：切 builder 开个小 change 清掉'
阶段: phase-4
分类: core-impl
类型: fix
状态: "✅ **已完成并归档**（2026-12-08 归档） · 原记录：已批准（2026-12-08 · 用户口令「切 builder 开个小 change 清掉」· rdd-quick 路径 · AC 2 条）"
主题: 多方对称与回归
依赖: ADR-0066（Accepted 2026-12-08，含 2026-12-08 勘误修订段）
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

**优先级**: P2 | **来源**: ADR-0066 勘误段登记的 builder 域遗留（2 处） | **阶段**: phase-4 | **分类**: core-impl | **类型**: fix

**主题**: handoff schema 版本的**滞后消费者**对齐（doctor arch-audit + arch 门 docstring）

## Why

handoff 的写者早已产 `version: 3`（`skills/rdd-arch/scripts/write_arch_handoff.py`），schema 本身也把 `enum` 列为 `[1,2,3]`（`_lib/schemas/arch_handoff_schema.json`）。但**消费者**有两个没跟上：

- **doctor 的 arch-audit**：`skills/rdd-doctor/scripts/checks/arch_audit_check.py` 判 `version not in (1, 2)` ⇒ 写者产 v3 时，它给出一条 `WARNING: unknown schema version: 3 (expected 1 or 2)`。这条 WARNING 恒在，且 arch-audit 属 structural gate 的检查项 ⇒ 每个用当前写者跑过 arch 的项目都被留一条永久噪声。
  （本仓自身没暴露：其 `.rddf/state/.arch-handoff.json` 是 2026-08-15 的 v2 旧件。）
- **arch 门的 docstring**：`_lib/arch_quality_gate.py` 的 `_check_handoff_actionable` 仍宣称「`version` is 1」，而实现已是 `not in (1, 3)` ⇒ 文档与代码互相否定，读者按注释核对会以为实现是错的。

这正是 ADR-0066 原文描述的「永久 warning」同根因的另一处消费者：**段 A 只修了 arch 门那一个**，滞后消费者没被扫到。

## What Changes

1. `skills/rdd-doctor/scripts/checks/arch_audit_check.py`：版本接受集合 `(1, 2)` → `(1, 2, 3)`；finding 文案 `expected 1 or 2` → `expected 1, 2 or 3`。
2. `_lib/arch_quality_gate.py`：`_check_handoff_actionable` 的 docstring 改为与实现一致（接受 `version` 1 与 3），删掉「`version` is 1」这句过时断言。
3. 新增一条单测钉住 doctor 的版本接受集合（1 / 2 / 3 均无 version finding；未知版本仍报），并断言 arch 门 docstring 不再宣称「version is 1」。

## 验收标准

- [ ] **AC-1（doctor 版本接受集合）** `arch_audit_check` 对 `version` 为 1 / 2 / 3 的 handoff **不产生** version finding；对未知版本（如 99）**仍产生**一条 WARNING（不误放行）。**先红后绿**。
- [ ] **AC-2（arch 门 docstring 与实现一致）** `_check_handoff_actionable` 的 docstring 不再出现「`version` is 1」，且明确写出接受 1 与 3；既有 `_check_handoff_actionable` / arch 门测试仍全绿（接受集合本身不变）。

## Capabilities

- **doctor 侧**：arch-audit 的 handoff 版本判定与 schema 的 `enum: [1,2,3]` 对齐（**只改判定集合，不改其他检查、不改 severity 语义**）。
- **arch 门侧**：仅改 docstring（**不碰实现逻辑**，接受集合仍是 `(1, 3)`）。

## Impact

- **行为面**：doctor 的 arch-audit 对 v3 handoff 从「一条 WARNING」变为「一条 INFO（valid）」；其余检查与 severity 语义不变。
- **兼容面**：v1 / v2 的 handoff 判定完全不变（原本就被接受）。
- **不在本 change**：ADR-0066 正文里 Decision 3 对 `adr_fingerprint` payload 的描述（决策面，属 architect）、签批时快照的行号指针统一刷新、其它可能仍判旧版本的消费者（本次只钉 doctor 这一处已实测的）。
- **回滚**：两处改动互相独立，可各自单独回退；回退即恢复「v3 报 WARNING」的旧行为。
