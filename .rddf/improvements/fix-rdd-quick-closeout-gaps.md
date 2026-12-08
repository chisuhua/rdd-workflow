---
优先级: P2
来源: 2026-12-08 实测（rdd-quick 跑 `fix-arch-version-consumer-drift`）+ metis 第 1 轮 18 条 —— 归档后 `iteration.json` 停在 `proposed`、`.planner-handoff.json` 的 `awaiting_builder` 残留、`rdd-quick-context.json` 被 cleanup 删后无法再判 mode、`dispatch_quick_outcome` 全仓无写入方（builder handoff 永远停在 `dispatched_to_quick`）
阶段: phase-4
分类: core-impl
类型: fix
状态: 待审查（2026-12-08 · builder 起草 · metis 18 条已并 · **需 architect 先做 ADR-0047 增补** —— 见「阻塞点」）
主题: 多方对称与回归
依赖: ADR-0047（其 `:87` 明写「不接入 iteration.json」、`:120` 写「完成（无 archive）」—— 与本稿冲突，需增补）；ADR-0048 §决策 3b（mode a 已引入 archive）
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

**优先级**: P2 | **来源**: 2026-12-08 实测 + metis 第 1 轮 | **阶段**: phase-4 | **分类**: core-impl | **类型**: fix

**主题**: quick mode (a) 的归档收口（iteration / planner-handoff / builder-handoff）真正归位

> **本稿拆自 `fix-rdd-quick-closeout-gaps`**：母稿混了「AC 桥接」与「归档收口」两块，规模被低估 2~3 倍且后半与 ADR-0047 冲突。AC 桥接已独立为 `fix-rdd-quick-ac-bridge`（无 ADR 冲突，可先落）；本稿只留收口部分。

## 阻塞点（必须先解）

1. **ADR 层冲突**：`docs/adr/ADR-0047-rdd-quick-bypass-path.md:87` 明写 quick「**不接入** `iteration.json` / `sessions.json` / `roadmap-state.json`」，`:120` 写终点是「完成（无 archive）」。而 ADR-0048 §决策 3b 已让 mode (a) 触发 `openspec archive`。⇒ 本稿要求 mode (a) **回收**既有 iteration 条目，与 ADR-0047 正文相反。**处置**：architect 在 ADR-0047 加 amendment 注记（或标注由 ADR-0048 覆盖），本稿再立项。
2. **spec 冲突**：`openspec/specs/add-rdd-quick-skill/spec.md` 的「zero pollution of the four-stage path」scenario 要求 iteration.json MUST be unchanged ⇒ 需 MODIFIED delta（按 mode 分治），且该 delta 的措辞必须与 ADR 增补一致。

## metis 第 1 轮处置

| # | finding | 处置 |
|---|---|---|
| 2 | mode 判定时点未钉：`cleanup_context.sh` 会删 context ⇒ finalize 若在其后跑永远判 mode b | ✅ 顺序契约写死 `verify → finalize → append_history → cleanup`；mode 判定加第二来源（`.rddf/state/builder/<change>.json::approval_status == dispatched_to_quick`），缺失时按 builder-handoff 判定并告警 |
| 5 | AC-4 的 sessions.json 零写与强制 Stage 1 hook 冲突 | ✅ sessions.json **豁免**；零写只断言 iteration 的 changes[]、roadmap-state.json 逐字节、`.rddf/wt/` 不新增 |
| 6 | AC-6 与 Scope 互斥：`test_rdd_quick.bats:241-251` 断言 SKILL.md 含两脚本名 | ✅ 两条断言改为断言 SKILL.md 指向 `finalize_archive.sh`，并在 AC 里显式写明「这两条被修正」 |
| 7 | `archive_commit_sha` 无条件要求非空与 schema 冲突（`iteration_schema.json:119`） | ✅ 按 `git.openspec_tracked` 两态分别定义 |
| 8 | 「不得创建」与 `force_mark_archived`（`_lib/iteration/post_archive.py:244-262`）语义相反 | ✅ 改为「finalize 前置校验条目存在，缺失则 `quick closeout failed:` 非零」 |
| 9 | 第 4 个僵尸未登记：`dispatch_quick_outcome` 全仓无写入方 | ✅ 纳入本稿（架构文档 `v4-pipeline-data-flow.md:466-468` 说由 builder 侧写），AC 断言值 ∈ `completed\|escalated\|unverified` |
| 12 | 两个 helper 永不非零 ⇒ 退出码不可信 | ✅ 脚本必须**读回**文件自证，区分 `partial`（归档成功但记账失败）与成功 |
| 10 | ADR 层未对账 | ✅ 见「阻塞点 1」 |
| 14 | 0 条 AC / 二次归档未定义 | ✅ 0 AC 判失败；二次归档用 `openspec/changes/archive/*-<name>` 前置判定（规则同 `_lib/archive.sh:740-752`） |
| — | 事实行号错（`:1462`/`:1476` 是注释头） | ✅ 已改为 `:1521`（`mark_iteration_archived` 定义）/`:1487`（prune 定义），调用点 `:1321-1322`/`:1381-1382` |
| 补充 | `plan_path` 悬空：`post_archive` 写 `.rddf/plans/<change>.md`，而 quick 的 plan 是 `quick-<change>.md` ⇒ dashboard 显示 ✅ 但文件不存在。**2026-12-08 实测复现**（本库 `fix-rdd-quick-ac-bridge` 的 iteration 条目即悬空指针） | ✅ 纳入 AC（`plan_path` 必须指向 `quick-<change>.md`） |

## 范围（待 architect 增补后细化）

**In Scope**

1. `skills/rdd-quick/scripts/finalize_archive.sh`（新）：`archive_spec_preflight`（`_lib/archive.sh:1195`）→ `openspec archive --yes` → `commit_archive_moves`（`:1615-1670`）→ **仅 mode (a)** `mark_iteration_archived` + `prune_planner_handoff_change` + 写 `dispatch_quick_outcome`；每步读回自证。
2. `skills/rdd-quick/SKILL.md`：P4 改为单入口脚本 + 顺序契约。
3. `skills/rdd-builder/SKILL.md`：mode (a) 归档后写 `dispatch_quick_outcome` 的那一步（若架构文档指定 builder 侧）。
4. delta：MODIFIED `zero pollution of the four-stage path`（mode 分治）+ ADDED `closeout-reconciles-mode-a`。
5. 测试：`tests/integration/test_rdd_quick.bats`（修正两处 SKILL 断言）、新增 closeout 用例（mode a / mode b / 二次归档 / 0 AC / 部分失败）。

**Out of Scope**

- AC 桥接（`sync_ac_to_proposal.py` 两态 + 段头可见性）—— 已独立为 `fix-rdd-quick-ac-bridge`。
- 无 delta 的 P0 不落 `skip_specs: true` —— 已由 `fix-wallclock-perf-assertion-residue` 登记。
- Stage 1 Hook 缺失检测 —— 另案（待用户裁决）。
- `openspec` 外部 CLI 行为（不 fork、不 monkey-patch）。

## 规模（按 metis 口径，不是「4 个文件」）

`finalize_archive.sh`（新）+ `rdd-quick/SKILL.md` + `rdd-builder/SKILL.md` + `test_rdd_quick.bats` + 新 closeout bats + `openspec/changes/<x>/specs/.../spec.md` + `docs/architecture/v4-pipeline-data-flow.md`（口径同步）≈ 7~8 个文件，其中 2 份是跨阶段契约。

## 验收标准（草案，立项前随 ADR 增补复核）

- [ ] **AC-1（mode a 收口）** fixture 预置该 change 在 iteration（`status=proposed`）与 planner-handoff 两个名单 ⇒ 跑 finalize ⇒ iteration `status=archived`、`archive_commit_sha` 按 `openspec_tracked` 语义取值、两个名单均不含它、builder handoff 的 `dispatch_quick_outcome` 非空。
- [ ] **AC-2（mode b 零写）** 无 context 且无 builder-handoff 标记 ⇒ finalize **拒绝执行**（`skip=iteration (mode b)`）+ iteration 的 `changes[]` 无新增、roadmap-state.json 逐字节不变、`.rddf/wt/` 无新增。
- [ ] **AC-3（cleanup 之后仍可判 mode）** 删掉 context 文件后重跑 ⇒ 仍按 mode (a) 收口（第二来源生效）。
- [ ] **AC-4（幂等 + 二次归档）** 连跑两次：第二次输出「already archived」且不新增第二个归档目录、不重复剪枝。
- [ ] **AC-5（失败不静默）** 人为让 iteration 写入失败 ⇒ 退出非零且输出含 `quick closeout failed:`；归档成功但记账失败 ⇒ 输出 `partial`（不得打印成功）。
- [ ] **AC-6（delta 预检）** 构造重名 scenario ⇒ finalize 在 `openspec archive` 之前拒绝，归档目录不产生。
- [ ] **AC-7（0 条 AC 判失败）** plan 的 `## Acceptance` 为空 ⇒ finalize 非零退出。
- [ ] **AC-8（回归 + 锁）** `tests/integration/test_rdd_quick*.bats`（修正后的）+ `tests/unit/test_quick_*.py` + `./test.sh --gates` + `--quick` 全绿；`_lib/archive.sh` / `select_worktree.sh` / `tasks_writeback.sh` sha256 不变。
- [ ] **AC-9（delta 可机判）** `openspec validate --strict` 绿；MODIFIED 保留原 scenario 并新增 mode 分治 scenario。

## 流程留痕（固定三行，写进验收报告）

- 起草者：builder（代 planner，用户口令「按你推荐的路径实施」）· 日期 2026-12-08
- 批准人：待用户
- 写入者：待定（`awaiting_builder` 由 builder 手写会在下一次 planner stage exit 被整文件覆盖 —— `_lib/planner_handoff.py:85-88`，故留痕以验收报告为准）
