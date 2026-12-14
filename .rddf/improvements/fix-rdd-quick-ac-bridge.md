---
优先级: P1
来源: 2026-12-08 实测（rdd-quick 跑 `fix-arch-version-consumer-drift`）—— `sync_ac_to_proposal.py` 的段头 `## Acceptance (from rdd-quick plan)` **不被** `_lib/verifier/protocol.py` 的 `_AC_SECTION_HEADERS`（`^##\s+(?:验收标准|Acceptance Criteria|Acceptance)\s*$`）匹配 ⇒ 实测 `parse_acs` 返回 `[]`；对照 plain `## Acceptance` 返回 2 条。该桥接自 v2.1 引入以来**从未生效**，本 change 只是恰好有 improvement 自带的 `## Acceptance` 段兜住
阶段: phase-4
分类: core-impl
类型: fix
状态: "✅ **已完成并归档**（2026-12-09 归档） · 原记录：待审查（2026-12-08 · builder 起草 · metis 第 1 轮已并 · 无 ADR 冲突）"
主题: 多方对称与回归
依赖: ADR-0047（rdd-quick 旁路）、ADR-0048（mode a）；`inline-ac-verifier-into-rdd-verifier` spec 只要求协议「specify AC extraction rules」，未钉死正则 ⇒ 本稿是修复，不需 delta
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

**优先级**: P1 | **来源**: 2026-12-08 实测 | **阶段**: phase-4 | **分类**: core-impl | **类型**: fix

**主题**: rdd-quick 的 AC 桥接真正到达 verifier（判据必须消费端可观测）

## 架构依据

`skills/rdd-quick/SKILL.md` 的 P4 与 ADR-0048 amendment 都声称 `sync_ac_to_proposal.py` 把 plan 的 AC 同步给 rdd-verifier。实测两侧都不通：

| 环节 | 现状 | 实测 |
|---|---|---|
| 生产端 AC 正则 | `^- \[ \]\s*(.+)$` | AC 勾成 `- [x]` ⇒ 同步 0 条（2026-12-08 实际撞到） |
| 消费端段头 | `^##\s+(?:验收标准\|Acceptance Criteria\|Acceptance)\s*$` | 带后缀的段头不匹配 ⇒ `parse_acs` 返回 `[]` |

⇒ 桥接自 v2.1 起**从未生效**。上一轮 `quick-v2.1-fix-rdd-quick-archive-verifier-gaps` 的 AC 只断言「段落被追加」，没有断言「消费者读得到」——判据强度不足是本缺陷的根因。

**修法选择（metis 建议 1）**：不按「proposal 有没有 `## Acceptance`」在生产端分治（那会撞 `tests/integration/test_rdd_quick_verifier_compat.bats:46,65` 对精确段头的钉死，且在真实 mode (a) proposal 里永远不改任何东西——因为 proposal 一律自带 `## Acceptance`）。改为**放宽消费端**：`_AC_SECTION_HEADERS` 允许可选的括号后缀。一行改动、生产端零分支，双段共存时自然取第一个（原段），行为不变。

## 范围

**In Scope**

1. `_lib/verifier/protocol.py`：`_AC_SECTION_HEADERS` 允许 `## Acceptance` 的可选括号后缀（`(?:\([^)]*\))?` 形态）；其余解析逻辑不动。
2. `skills/rdd-quick/scripts/sync_ac_to_proposal.py`：AC 正则接受 `- [ ]` / `- [x]` / `- [X]`，输出统一未勾选；`Generated:` 行在重跑时**保留原值**（字节级幂等）；`datetime.utcnow()` 改 `datetime.now(timezone.utc)`。
3. `skills/rdd-verifier/SKILL.md`：段头 regex 文档同步（三写法 + 可选后缀）。
4. 测试：`tests/unit/test_rdd_verifier_protocol.py`（后缀段头可解析）、`tests/integration/test_rdd_quick_verifier_compat.bats`（勾选态 AC + 消费端可达 + 字节幂等）。

**Out of Scope**

- 归档收口（iteration / planner-handoff / builder-handoff）—— 已独立为 `fix-rdd-quick-closeout-gaps`（需 ADR-0047 增补）。
- 其它 skill 的 AC 段写法。
- `openspec` CLI 行为。

## 关键场景

- **S1**：plan 的 AC 全勾选 ⇒ 同步条数 = plan AC 数，proposal 段内全部未勾选。
- **S2**：proposal 原本无 `## Acceptance` ⇒ 同步后 `parse_acs` 能读到全部 AC。
- **S3**：proposal 原本已有 `## Acceptance` ⇒ `parse_acs` 仍读原段（第一条命中即止），段数不变、不出现空段。
- **S4**：连跑两次 ⇒ proposal 字节完全一致（`Generated:` 不刷新）。

## 技术约束

- **消费端只放宽、不收紧**：既是修复也是向后兼容；任何原本可解析的写法必须仍可解析。
- **不改 segment 段头形态**（保留 `## Acceptance (from rdd-quick plan)`），避免破既有 bats 的精确断言。
- **负控制必做**：把消费端正则还原成旧版 ⇒ AC-2 必须变红（证明判据有判别力）。
- **回滚**：消费端一行可单独回退；生产端正则可单独回退（互不依赖）。

## 验收标准

- [ ] **AC-1（AC 正则两态）** plan 的 `## Acceptance` 混写 `- [ ]` / `- [x]` / `- [X]` ⇒ 同步条数等于 plan 中 AC 条数；proposal 段内全部为未勾选。**先红后绿**。
- [ ] **AC-2（消费端可达 · 带负控制）** proposal 原本无 `## Acceptance` ⇒ 同步后 `_lib.verifier.protocol.parse_acs(proposal)` 返回与 plan 等量 AC 且每条 `description` 非空；把 `_AC_SECTION_HEADERS` 还原成旧版 ⇒ 本 AC 必红。
- [ ] **AC-3（幂等到字节）** 连跑两次 ⇒ proposal 字节完全一致（`Generated:` 保留原值）；既有 6 条 `test_rdd_quick_verifier_compat.bats` 用例仍全绿（含「精确段头恰出现 1 次」的断言）。
- [ ] **AC-4（不回归 + 锁）** `./test.sh --gates` + `--quick` 全绿；`bash tests/scripts/check_test_isolation.sh` 通过；`_lib/archive.sh` / `select_worktree.sh` / `tasks_writeback.sh` sha256 不变。

## Impact

- **行为面**：quick 同步的 AC 从「写进去没人读」变为 verifier 真能读；勾选过的 AC 不再丢失。
- **兼容面**：所有原本可解析的段头仍可解析（只放宽）；proposal 双段时取第一个（原段），行为不变。
- **流程留痕**：本稿由 builder 起草（planner owns improvement）。留痕三行写进验收报告：起草者 / 批准人 / 写入者 + 日期 + 用户口令原文。
- **不在本稿**：iteration / handoff 收口、Stage 1 Hook 检测、无 delta P0 的 `skip_specs`（各自另案）。
