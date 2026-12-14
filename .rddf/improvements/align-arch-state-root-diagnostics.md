---
优先级: P1
来源: ADR-0066（Accepted 2026-12-08）的 V-10 / V-11 / V-12 剩余 + 段 A 归档后实测 —— 段 A 把 state 归 canonical 后，跨树覆盖从「各自 worktree 互不覆盖」变成「同一无键文件静默替换」；`arch_complete_revision` 单调递增让后写者永远看起来最新，而 `_lib/planner_feedback.py:553-556` 的 stale 判定只比 revision ⇒ 「来自另一棵树的内容」被判新鲜。消费者侧 `_lib/gate.py` 的 `_read_arch_handoff_paths` 仍单根读（真实调用方 `_lib/loop/actions.py:350` / `_lib/loop/detectors.py:184`）
阶段: phase-4
分类: core-impl
类型: fix
状态: "✅ **已完成并归档**（2026-12-08 归档） · 原记录：已批准（2026-12-08 · planner · metis 第 1 轮 13 条已并 · 2 项待裁决按建议采纳 · 段 B 不拆）"
主题: 多方对称与回归
依赖: ADR-0066（Accepted）；align-arch-state-root-in-worktree（段 A 已归档 2026-12-08）；fix-worktree-root-resolver-contract（三根 taxonomy）
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

**优先级**: P1 | **来源**: ADR-0066 V-10/V-11/V-12 + 段 A 归档后实测 + metis 第 1 轮 | **阶段**: phase-4 | **分类**: core-impl | **类型**: fix

**主题**: 跨树 handoff 可诊断（artifact_root + fingerprint）+ stale 判定消费 fingerprint + submodule 落点钉死 + planner 读路径

## metis 结论（第 1 轮 · 2026-12-08 · 13 条 · 已并入）

> 载体规则：planner 写集不含 `.rddf/reviews/` ⇒ 结论落本段。

| # | metis finding | 处置 |
|---|---|---|
| 1 | **必须**：F2（planner_feedback 被判新鲜）是主诉，但 11 条 AC 没有一条触 `planner_feedback.py:553-556`（原稿行号 `:312-322` 是 revision reader，写错） | ✅ In Scope 加「stale 判定消费 fingerprint」，AC-3 专门断言；行号改 `:553-556` |
| 2 | **必须**：AC-6 事实错误——`sessions.json` 用 `PROJECT_ROOT`（submodule ⇒ **自身根**，`rddf_session_hooks.sh:492,498,529`），只有 `ledger.jsonl` 走 `_rddf_resolve_state_root`（superproject，`:502`） | ✅ 改为断言**三条实际路径**：handoff 与 `sessions.json` 在 submodule 根、`ledger.jsonl` 在 superproject |
| 3 | **必须**：`GateMechanism`（`_lib/gate.py:404`）**无生产调用方** ⇒ 给它加双根是纯复杂度 | ✅ 消费点改为 `ArchQualityReport`（生产调用）+ `_read_arch_handoff_paths`（真实调用方 `loop/actions.py:350`、`loop/detectors.py:184`）；`gate.py` 只做单参兼容回归 |
| 4 | **必须**：`strict_wrap`（`gate.py:376`）会把 `(False,"warning")` 升级成 fail，与「strict 也不 fail」冲突 | ✅ 告警走**非 check 通道**（`ArchQualityReport.notices`），不进 `warnings`/`failed_checks`；AC-4 显式跑 `STRICT_ARCH_GATE=yes` |
| 5 | **必须**：fingerprint 只对「ADR 集不同」有效；同集跨树覆盖检测不到 | ✅ 加 `artifact_root` 跨树检测（段 A 已写该字段）；AC-4 覆盖同集场景 |
| 6 | **必须**：AC-7「按 SKILL 的命令读」不可执行；`rddf arch handoff` 默认 `--project-root .`，子目录仍读错 | ✅ 钉成 `rddf arch handoff --project-root "$(_resolve_project_root)"`，测试显式传 canonical |
| 7 | **必须**：AC-8 写「roadmap_migrate read-only」不成立（`roadmap_migrate.sh:69-70,296` 会 restore 写），且 `skills/roadmap/**` 不在分类表 universe | ✅ **删除 AC-8**（ADR-0066 已登记） |
| 8 | 高：缺旧 handoff（无 fingerprint）的向后兼容 | ✅ AC-2 |
| 9 | 高：`_read_arch_handoff_paths` 加参需点名回归 | ✅ AC-6 点名 `test_gate_arch_handoff_paths.py` 与 loop 调用方 |
| 10 | 中：delta capability 边界（消费者告警 / submodule 不属于 `arch-state-root-in-worktree` 的 Purpose） | ✅ 新 capability `arch-handoff-cross-tree-diagnostics` |
| 11 | 中：规模重切（回归 AC 合并、环境门控标注） | ✅ AC 压到 9 条；submodule 标为环境门控 |
| 12 | 低：report 双写 fingerprint 制造同步面 | ✅ report 从 handoff **派生**（读取时抄），不独立计算 |
| 13 | 低：`adr_count` vs id 列表语义（文件数 vs id 数、重复 id） | ✅ fingerprint 定义写清：**id 去重后排序**，count 用去重后长度（与 `completed_adr_ids` 一致） |

## 架构依据

执行 [ADR-0066](../../docs/adr/ADR-0066-worktree-state-root-disposition.md)（Accepted）的 Decision 3 / 4 / 5：

- **Decision 3**：拒绝跨树硬仲裁，采纳「记录 + 检测」。段 A 只写了 `artifact_root` 字段；本稿补 `adr_fingerprint` 与**生产调用链**上的告警。
- **Decision 4**：submodule 用项目根层（自身根）；session 层分歧不统一，但 MUST 有测试断言**实际**路径。
- **Decision 5**：`rdd-planner/SKILL.md:242,251` 读路径对齐 canonical。

**段 A 遗留的语义缺口（实测）**：归一让跨树覆盖从「互不影响」变成「静默替换」；`planner_feedback.py:553-556` 的 stale 判定比 revision，而 revision 单调递增 ⇒ 覆盖后仍判新鲜。**本稿真正要修的是这条**（不是「诊断体验」）。

## 事实面（2026-12-08 代码核对）

**F1 · 无键单例 + revision 单调**：`.arch-handoff.json` 无 change 键；段 A 后多个 worktree 写同一文件，后写者永远「最新」。

**F2 · stale 判定只比 revision**：`_lib/planner_feedback.py:553-556` 的 `stale = prior_arch_rev != arch_handoff_rev or prior_state_rev != state_rev` —— fingerprint 不参与。

**F3 · 真实消费点**：`_read_arch_handoff_paths(project_root)`（`_lib/gate.py:75`）被 `_lib/loop/actions.py:350` 与 `_lib/loop/detectors.py:184` 调用；`GateMechanism`（`_lib/gate.py:404`）无生产实例化。

**F4 · planner 读路径**：`skills/rdd-planner/SKILL.md:242,251` 是 prose 数据源说明；可执行出口是 `rddf arch handoff`，而它默认 `--project-root .`（`_lib/cli/rdd_arch_cmd.py:20`）⇒ 子目录/worktree 下读错。

**F5 · submodule 三条路径**：`rddf_session_hooks.sh:492`（`PROJECT_ROOT` = submodule 自身根）⇒ `sessions.json` 在自身根（`:498,529`）；`ledger.jsonl` 走 `_rddf_resolve_state_root` ⇒ superproject（`:502`）。

## 范围

**In Scope（段 B）**

1. **fingerprint 写入**：`write_arch_handoff.py` 写 `adr_fingerprint`；定义：`sha256(json.dumps({"ids": sorted(set(completed_adr_ids))}, sort_keys=True, ensure_ascii=False))[:16]`（空集也有稳定值）。
2. **stale 判定消费 fingerprint**：`_lib/planner_feedback.py` 的 `computed_from` 记录 `adr_fingerprint`；`stale` 增加「fingerprint 变化 ⇒ stale」。
3. **跨树检测（生产调用链）**：
   - `ArchQualityReport` 增加 `notices` 列表（**非 check 通道**，strict 不升级）：`handoff.artifact_root` 归一后 ≠ 消费者 artifact_root ⇒ notice；fingerprint（若 handoff 有）≠ 当前 ADR 集 hash ⇒ notice。
   - `_read_arch_handoff_paths(project_root, *, state_root=None)`：从 `state_root` 读 handoff（默认回落），路径返回不变。
4. **submodule 落点测试**（环境门控）：handoff 与 `sessions.json` 在 submodule 根、`ledger.jsonl` 在 superproject。
5. **planner 读路径**：`skills/rdd-planner/SKILL.md:242,251` 改用 `rddf arch handoff --project-root "$(_resolve_project_root)"`。
6. **delta**：新 capability `arch-handoff-cross-tree-diagnostics`（3 条 requirement）。

**Out of Scope（段 B）**

- 跨树硬仲裁（锁 / 拒绝覆盖）—— ADR Decision 3 否决
- session 层 submodule 语义统一（ADR Decision 4 不做）
- `roadmap_migrate.sh` 的行为（ADR-0066 已登记；它不是 read-only —— restore 会写 handoff，本稿不改）
- `GateMechanism` 双根（无生产调用方）
- 段 A 已归档产物（守卫 / 双根门 / 测试语义）
- report 独立写 fingerprint（改为从 handoff 派生）

## 关键场景

- **S1**：A 树（ADR 集 X）→ B 树（ADR 集 Y）按序写 ⇒ handoff 的 `artifact_root`/revision = B；消费者在 A 树读 ⇒ 两条 notice（artifact_root 不同 + fingerprint 不同）。
- **S2**：同 ADR 集的 A/B 两树按序写 ⇒ fingerprint 相同（不报），但 `artifact_root` 不同 ⇒ **仍有 notice**（这是 fingerprint 的盲区，由 artifact_root 补）。
- **S3**：旧 handoff（无 fingerprint）⇒ 消费者不崩、不报 fingerprint notice（只报 artifact_root，若适用）。
- **S4**：`STRICT_ARCH_GATE=yes` + 跨树 ⇒ notice 可见但 `passed` 仍 True。
- **S5**：submodule 内跑 arch ⇒ handoff 与 `sessions.json` 在自身根、`ledger.jsonl` 在 superproject。
- **S6**：linked worktree 里 `rddf arch handoff --project-root "$(_resolve_project_root)"` ⇒ 输出 canonical 内容。

## 技术约束

- **fingerprint 定义固定**：`ids` 去重排序；不含 `adr_dir`/`adr_pattern`（跨树同集应视为同值，路径漂移由 `artifact_root` 检测）；空集 `{"ids": []}` 的稳定值。
- **告警通道**：`ArchQualityReport.notices: list[str]`；**不**进 `warnings` / `failed_checks` ⇒ `strict_wrap` 不升级。
- **双根用关键字默认**：`_read_arch_handoff_paths(project_root, *, state_root=None)` ⇒ `test_gate_arch_handoff_paths.py` 与 loop 调用方零改动。
- **submodule 用例是环境门控**：不能建 submodule 时 skip，且报告里标「未交付」而不是「通过」。
- **回滚路径**：删 fingerprint 字段与 notices 即回段 A；`computed_from` 的旧值兼容（缺字段 ⇒ 不参与 stale）。
- **不改计划/AC 语义之外的文件**：`roadmap_migrate.sh`、`GateMechanism` 不动。

## 验收标准

- [ ] **AC-1（fingerprint 写入与确定性）** handoff 含 `adr_fingerprint`；同 ADR 集不同文件顺序 ⇒ 同值；重复 id 先去重；空集有稳定值；ADR 集变 ⇒ 值变。**先红后绿**。
- [ ] **AC-2（向后兼容）** 无 `adr_fingerprint` 的旧 handoff ⇒ 消费者不崩、**不**产生 fingerprint notice；`computed_from` 缺该字段 ⇒ stale 判定退回 revision 比较。
- [ ] **AC-3（stale 消费 fingerprint）** 仅 fingerprint 变化（revision 不变）⇒ `stale=true`；fingerprint 与 revision 都不变 ⇒ `false`；这是 F2 的正面修复。
- [ ] **AC-4（跨树 notice · strict 不升级）** 同 ADR 集、`artifact_root` 不同 ⇒ notice 出现（fingerprint notice 不出现）；`STRICT_ARCH_GATE=yes` 下 `report.passed` 仍 True 且 `notices` 非空（**显式 strict 用例**，顺手关掉段 A 的 AC-3 partial）。
- [ ] **AC-5（fingerprint notice）** ADR 集不同 ⇒ fingerprint notice；`notices` 与 `warnings` 分离（后者不含 fingerprint 项）。
- [ ] **AC-6（`_read_arch_handoff_paths` 双根）** `state_root` 给定 ⇒ 从该根读 handoff；既有单参调用零改动（`tests/unit/test_gate_arch_handoff_paths.py` 全绿、`loop/actions.py` 与 `loop/detectors.py` 的调用点不传新参即通过）。
- [ ] **AC-7（submodule 三条实际路径 · 环境门控）** handoff 与 `sessions.json` 在 submodule 根；`ledger.jsonl` 在 superproject；不可建 submodule 的机器上 skip 且报告标注未交付。
- [ ] **AC-8（planner 读路径可机判）** `rddf arch handoff --project-root "$(_resolve_project_root)"` 在 linked worktree 下输出含 canonical 的 `arch_complete_at`/`artifact_root`；`skills/rdd-planner/SKILL.md:242,251` 引用该命令。
- [ ] **AC-9（段 A 回归 + delta + 语料）** 段 A 的 15 条 arch 测试与 31 条守卫全绿；`./test.sh --gates` + `--quick`；`openspec validate --strict`；语料快照刷新且测试绿；structural gate 两侧 warning 集合相同。

## delta 需求

**delta**: added arch-handoff-cross-tree-diagnostics

**语义要求**: cross-tree-handoff-detection | handoff 的消费者 SHALL 在 `artifact_root` 与自身工作树不一致时产生一条非阻断 notice；当 handoff 携带 `adr_fingerprint` 时，指纹与当前 ADR 集不一致 SHALL 另行产生一条 notice | cross-tree-notice-nonblocking | 消费者在 A 树读到由 B 树写入的 handoff（同 ADR 集） | 运行 arch 质量门 | 输出一条 artifact_root 相关的 notice，报告 passed 仍为 True，且 strict 模式不将其升级为失败 ;; planner-feedback-fingerprint-staleness | planner feedback 的 stale 判定 SHALL 在 `computed_from.adr_fingerprint` 与当前 ADR 集不一致时判 stale，即使 arch_handoff_revision 未变 | fingerprint-staleness-without-revision-bump | 另一棵 ADR 集不同的树覆盖了 canonical handoff，revision 递增但 feedback 的 computed_from 记录的是旧指纹 | 重新计算 planner feedback | 该 feedback 被标记为 stale ;; submodule-phase-path-split | arch phase 在 submodule 内 SHALL 把 handoff 与 sessions.json 写入 submodule 自身根，而治理 ledger 写入 superproject | submodule-phase-actual-paths | 在 git submodule 内完成一次 arch phase | `.arch-handoff.json` 与 `sessions.json` 位于 submodule 根，`ledger.jsonl` 位于 superproject，三条路径均可断言

## 裁决结论（2026-12-08 · 用户已确认，2/2 按建议采纳）

1. **段 B 不拆** ⇒ 一个 change 交付 9 条 AC；submodule 用例是**环境门控**（不可建时 skip 并在验收报告标「未交付」，不算通过）。
2. **`roadmap_migrate.sh` 不加注释** ⇒ 只在 ADR-0066 的登记处引用；不改该脚本（它是 backup/restore 写点，不是 read-only）。

**对段 B 的影响**：无阻塞，可立即立项（P0 前置：improvement 已批准 + planner-handoff 已登记）。
