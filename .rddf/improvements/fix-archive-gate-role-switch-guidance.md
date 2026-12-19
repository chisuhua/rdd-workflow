---
优先级: P2
来源: 2026-12-17 OpenCode 会话调用史复盘（rdd-builder P3 归档门失败场景）
阶段: phase-2
分类: ux
类型: fix
主题: 阶段步骤化执行
状态: "✅ **已完成并归档**（2026-12-18 归档） · 原记录：已批准（2026-12-18 · planner 审查通过 + 修订（metis 1 轮全采纳：不写 opencode role-switch 路径 / hint 改指 `rddf rdd-verify <name>` + 真实节名 / 保留 3 出路断言 / 双 gate root / rc 映射不变 / 快照刷新）· metis 真审查 1 轮）"
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

**优先级**: P2 | **来源**: 2026-12-17 OpenCode 会话调用史复盘 | **阶段**: phase-2 | **分类**: ux | **类型**: fix

**主题**: 阶段步骤化执行

## metis 结论（planner 阶段固定审查者 · 1 轮）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **不得写 opencode 的 role-switch** | 本仓无 `scripts/role-switch.sh`（实现在治理仓 `~/.config/opencode/scripts/`）；本仓不依赖 opencode（`docs/architecture/agent-role-alignment.md:36-38`）；治理侧明禁 AI 代执行 role-switch（`~/.config/opencode/prompts/build.md:216`） | **采纳**：删除全部 role-switch / 角色切换措辞；hint 只引本仓真实能力 —— `rddf rdd-verify <change-name>` + `skills/rdd-verifier/SKILL.md` 的 `## LLM Verification Protocol (v2.0 新增 — 核心)`；AC 断言输出不含 `role-switch` |
| M-2 **两套「verifier」同名歧义** | opencode 治理身份 `verifier`（`role.json`）vs 本仓 skill `rdd-verifier`（`.rddf/state/verifier/**`） | **采纳**：hint 只指 `rdd-verifier`（`rddf rdd-verify`），不引入治理身份概念 |
| M-3 命令必须带 change 名 | 批量 `rddf rdd-verify` 可能扫别的 change；单 change 形式是 `rddf rdd-verify <name>`（`skills/rdd-verifier/SKILL.md:508`） | **采纳**：hint 改为 `rddf rdd-verify <change-name>`（实际替换成 change 名） |
| M-4 引用的节名不存在 | SKILL 真实标题是 `## LLM Verification Protocol (v2.0 新增 — 核心)`（`:144`） | **采纳**：hint 中的节名用真实标题 |
| M-5 「`(如有)` / `必要时`」不可判定 | 是否改 phase3 文案 / 文档无清单 | **采纳**：明确**不改** `skills/rdd-builder/SKILL.md` / docs（进 Out of Scope） |
| M-6 须保留既有 3 条出路 | 现有断言依赖 `SKIP_RDD_VERIFIER` 等字符串（`test_rdd_builder_phase3_archive.bats:87` 等） | **采纳**：3 条出路逐条保留（AC 断言）；不删/不降权 `SKIP_RDD_VERIFIER` 那句 |
| M-7 双 gate root + rc 映射 | 该文案在 tracked=false / tracked=true 两条路径都会打印；rc=1 经 phase3 → exit 7 | **采纳**：AC 两条路径各一断言；rc 映射不变（`test_phase3_return_code_mapping.bats` 等） |
| M-8 边界：未启用角色层的消费仓 / general 默认 | 任何角色文案对未装 opencode 的仓是噪声 | **采纳**：由 M-1 一并解决（hint 不依赖角色层） |
| M-9 AI slop：多行角色说明刷屏 / 角色映射配置层 | 本仓无角色状态载体 | **采纳**：只加 1 行可执行提示，不建抽象层 |
| M-10 快照 AC | 改 improvement 正文需同 commit 刷新语料快照 | **采纳**：批准提交已刷新 `tests/fixtures/proposals_corpus_snapshot.json`；实施期若再改正文亦须刷新 |

## 架构依据

`_lib/archive.sh` 的 `archive_gate_check` 在「无有效 verdict cache」分支（约 `:979-983`）输出三条出路：

```
❌ archive_gate_check: no valid verdict cache for '<name>' (current commit <sha>)
   Run 'rddf rdd-verify' first — the AI agent verifies ACs per
   skills/rdd-verifier/SKILL.md § LLM Verification Protocol and
   writes .rddf/state/verifier/.ac-verdict-<name>.json.
   Or set SKIP_RDD_VERIFIER=yes + RDDF_VERIFIER_BYPASS_REASON to bypass.
```

两处具体问题：
1. 命令未带 `<change-name>`（批量 `rddf rdd-verify` 可能挑别的 change）；
2. 节名口径不精确（真实标题 `## LLM Verification Protocol (v2.0 新增 — 核心)`，`skills/rdd-verifier/SKILL.md:144`），且未给出「本仓真实可执行的下一步」的清晰一行。

**为什么不能写 opencode 的 role-switch**：本仓不依赖 opencode（`docs/architecture/agent-role-alignment.md:36-38`）；
本仓无 `scripts/role-switch.sh`；且治理侧规则明禁 AI 代为执行 role-switch。

## 范围

### In Scope

- 修改 `_lib/archive.sh::archive_gate_check` 的「no valid verdict cache」分支输出：
  - 把 `rddf rdd-verify` 改成带 change 名的 `rddf rdd-verify <change-name>`（实际展开 change 名）；
  - 把 `§ LLM Verification Protocol` 改成真实节名 `## LLM Verification Protocol (v2.0 新增 — 核心)`；
  - 新增 1 行可执行提示（指向 `skills/rdd-verifier/SKILL.md` 的验收流程 + verdict cache 路径）；
  - **保留**既有 3 条出路文案（含 `SKIP_RDD_VERIFIER=yes + RDDF_VERIFIER_BYPASS_REASON`）。
- 更新/新增相关测试断言（两条 gate root 路径 + rc 映射不变）。

### Out of Scope

- **不引入** opencode 治理层路径或 role-switch 脚本（本仓不依赖 opencode；治理侧禁止 AI 代执行 role-switch）。
- 不改变 archive gate 的通过/拒绝逻辑与退出码映射（`archive_gate_check` rc=1 → `phase3_archive.sh` exit 7 不变）。
- 不改变 `SKIP_RDD_VERIFIER` 语义 / 不删该句 / 不后置其顺序。
- 不改 `skills/rdd-builder/SKILL.md` / `skills/rdd-verifier/SKILL.md` / docs。
- 不引入角色映射配置层 / 不自动切角色。
- 不改 stale-cache / incomplete-cache 等其他分支的语义（只改 no-valid-cache 这一处文案）。

## Why

P3 被 gate 拒绝时，agent 需要一条**本仓真实可执行**的下一步（`rddf rdd-verify <change-name>` + 正确的 SKILL 节名），
以减少原地打转或被推向 bypass 的概率。不引入角色层概念（对未装 opencode 的消费仓是噪声且无法执行）。

## What Changes

- `_lib/archive.sh::archive_gate_check` 的 no-valid-verdict-cache 分支文案：带 `<change-name>` 的 `rddf rdd-verify` + 真实节名 + 1 行指引；3 条出路保留。
- 相关测试断言更新（`test_archive_gate_tracked_false.bats` / `test_ac_verifier_archive_gate.bats` 等）。

## Acceptance

- [ ] **AC-1（真实可执行的下一步）** no-valid-verdict-cache 分支输出含 `rddf rdd-verify <change-name>`（实际为 change 名）与真实节名 `## LLM Verification Protocol (v2.0 新增 — 核心)`（或含其关键子串），并含 verdict cache 路径 `.rddf/state/verifier/.ac-verdict-<change-name>.json`。
- [ ] **AC-2（既有 3 条出路保留）** 输出仍含 `rddf rdd-verify`、`SKILL.md`、`SKIP_RDD_VERIFIER=yes + RDDF_VERIFIER_BYPASS_REASON` 等既有措辞（既有断言不回归）。
- [ ] **AC-3（不写假命令/不引治理面）** 输出**不含** `role-switch` / `scripts/role-switch.sh` / 任何 opencode 治理面路径。
- [ ] **AC-4（双 gate root + rc 不变）** tracked=false 与 tracked=true 两条 gate root 路径都能看到该提示（各一断言）；`archive_gate_check` rc=1、`phase3_archive.sh` exit 7 映射不变（`test_phase3_return_code_mapping.bats` 等绿）。
- [ ] **AC-5（门）** 相关既有 archive gate 测试通过；`./test.sh --gates` 全绿；改 improvement 正文时语料快照已随同提交刷新。

## Capabilities

- `archive-gate-ux`: 归档门 no-valid-verdict-cache 失败提示给出本仓真实可执行的下一步（带 change 名的 `rddf rdd-verify` + 正确 SKILL 节名），且不引入不可执行的治理面命令。

## Impact

- 正面：减少 P3 失败后 agent 在 builder 角色下原地打转 / 走 bypass 的摩擦。
- 风险：文案测试易碎 —— 只断言关键提示与关键子串，不断言整段。
- 兼容：不改 gate 语义 / 退出码 / bypass 机制。
