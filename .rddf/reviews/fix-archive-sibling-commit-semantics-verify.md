# 验收报告 — fix-archive-sibling-commit-semantics

- **change**: `fix-archive-sibling-commit-semantics`（源 improvement 同名，1:1 主 change）
- **决策真源**: ADR-0065 Decision 5（`siblings[{change, archived_at, commit}]`）+ 本 change 的
  **AC-1 语义裁决（2026-12-05 用户）** = 候选 ④「实现分支 tip」，与 ADR-0064 的
  "implementation commit = openspec branch tip" 同一概念
- **实现分支 tip（判决锚点）**: `7649c95b928c`（`openspec/fix-archive-sibling-commit-semantics`）
- **验收路径**: **`rdd-verifier` skill 产品主路径** —— 分流三条件全满足，且 `discover_eligible()`
  **无需任何手动同步**即列出该 change（这正是本轮 `fix-worktree-task-authority-readside` 修好的
  读侧路径，属自我验证）
- **判决缓存**: `.rddf/state/verifier/.ac-verdict-fix-archive-sibling-commit-semantics.json`
  （`verification_state=passed`，`failed_acs=[]`）
- **loop 状态**: `route=archive-ready`、`loop_count=0`
- **已用轮次**: 1 轮（6 pass / 0 partial / 0 fail），无打回
- **无活规范 delta**: 补齐的是**记账字段与语义成文**，对外接口形态未变
  ⇒ `.openspec.yaml` 标 `skip_specs: true`

---

## 1. 判据来源

`openspec/changes/fix-archive-sibling-commit-semantics/proposal.md` 的 `## Acceptance` 段 = **6 条**，
由 improvement 同名段逐字生成。其中 **AC-1 与 AC-4 是裁决项**（改进项明文「本稿不预设裁决结果」），
结论由用户在 2026-12-05 给出并回写进改进项（AC 勾选 +「裁决结论」段 + metis B-9 覆盖行）。

## 2. 逐条判定（6 条，每条 ≥1 工具证据；证据均在**合并后的 master** 上重跑）

| AC | 判定 | 证据（合并后 master 实测） |
|---|---|---|
| AC-1 语义裁决成文（候选 ④） | **pass** 0.95 | `grep -c "实现分支 tip" docs/adr/ADR-0065-p0-input-contract.md` ≥1（D5 补充段）；`test_archive_sibling_commit_semantics.bats` **7/7**；改进项「裁决结论」段记录为何不是 ①（本仓实测：① 会把三个真实 change 记成验收报告的 commit `33f03b6d`/`33f03b6d`/`554bae04`，而实现是 `cc37630e`/`6453bf0a`/`93addafa`）、为何不是 ②（分支已删需新机制）、为何不是 ③（需 post-commit hook，仓内已有提案且 hook 会被绕过） |
| AC-2 两个写入入口逐值相等 | **pass** 0.95 | `test_iteration_tasks_total.py` **29 passed**，含 `test_both_archive_entry_points_record_the_same_implementation_commit`（同一布景分别走 `sync_iteration_after_archive` 与 `force_mark_archived`，断言二者都等于预期 sha **且彼此相等**）；实现层面两入口调**同一个** `apply_implementation_commit` ⇒ 由构造保证，不靠两份副本相似 |
| AC-3 幂等 pin（重跑不覆盖） | **pass** 0.9 | `test_the_implementation_commit_is_not_overwritten_on_a_rerun` PASSED（第一次写 `c…40`；把判决缓存改成 `d…40` 后重跑，条目仍是 `c…40`）；helper 首行守卫 `if "implementation_commit_sha" in existing: return`，与既有 `archive_commit_sha` 同规则；另核实 `_has_effective_change` 在 helper **之后**判定 ⇒ 只补这一个字段也算有效变更（不会出现「有值但不写」的反向失效） |
| AC-4 降级形态逐字节确定 | **pass** 0.9 | 同一 bats 的两条用例：「缺 sha ⇒ 形态为 `name:archived_at:`（第三段空，渲染端 `if len(parts) > 2 and parts[2]:` 省略键，且输出不含 `unknown`）」「未归档 ⇒ 只带 `change`」；渲染端**零改动**即满足；「省略」的语义区别已写入 D5 补充段（并诚实写明**两种省略的条目形态本身无法区分**，区别只存在于文档） |
| AC-5 tracked=true 防回归 | **pass** 0.9 | 同一 bats「AC-5 (防回归)」ok：断言 `_lib/archive.sh` 里 `archive_commit_sha=$(git -C "$main_root" rev-parse HEAD` 未被改动；`test_archive_iteration_sync.py` + `test_iteration_repair.py` 全绿；schema 里给 `archive_commit_sha` 加了**反向提示**（归属字段用新字段）⇒ 两个 sha 不易被后来者混用 |
| AC-6 同一 change 归档两次 | **pass** 0.9 | 重跑用例覆盖；`fields` 是单键映射 ⇒ 结构上不可能出现「第二个值」；并如实统计：**390 个已归档条目中 0 个**已有新字段（62 个可从判决缓存回填）⇒ 历史条目当前走 AC-4 降级形态，回填是另一条待裁决项（见 §4） |

## 3. 失败项与路由建议

无。`failed_acs = []`、`loop_count = 0`、`route = archive-ready`。

## 4. 遗留清扫

| 项 | 结果 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 | 无（本次 11 个文件内命中 0） |
| 临时调试日志 | 无 |
| 被 skip 的测试 | 无新增 skip（pytest unit 的 3 个 skip 是既有条件跳过） |
| 未替换的 mock | 无（新测试全部用真实临时目录 + 从真实脚本抽取的代码块） |
| **重复实现** | 已消除：原 plan 设计是两处各写一份取值块 ⇒ 改为共享 `apply_implementation_commit()`，AC-2 由**构造**保证（plan 偏离声明 D-5） |
| **schema 完整性** | 新字段已在 `_lib/schemas/iteration_schema.json` 声明（`additionalProperties` 为 true 时不声明也能写，但 schema 即该文件的字段清单）⇒ D-6 |
| **bats 退出码陷阱** | 我新写的「输出里不应出现 X」断言原写成 `grep -q 'X' f && { false; }` ⇒ **未命中时短路成 rc=1 ⇒ 整条测试判红**（实现其实是对的）⇒ 改为 `run grep` + `[ "$status" -ne 0 ]` ⇒ D-3 |
| **测试复制实现** | plan 初稿让 bats 复刻兄弟块（测副本恒绿）⇒ 改为从 `phase0_approval.sh` **抽取真实那段 python** 执行 ⇒ D-1 |
| lint | `_lib/iteration/{post_archive,repair}.py` 有 3 处 unused import，**主仓基线同样报这 3 处** ⇒ 先存问题、非本次引入；ruff 门只覆盖 `skills/_lib/` ⇒ 本次**不顺手清理**（D-7） |
| **待裁决（不在本稿范围）** | D-8：裁决改成候选 ④ 后，改进项 Out Scope 原来的理由（「HEAD 已移动 ⇒ sha 不可 reconstruct」）**不再成立** —— 分支 tip 是固定 commit 且 62 份判决缓存里都有；`rddf archive-sync --all` 走的正是新 helper 所在路径 ⇒ **零新代码可回填 62 个历史条目**。本稿刻意不做（同一 change 里既改代码又批量改 `iteration.json` 会让失败归因不可区分），交主会话单独决定 |

## 5. 归档执行记录

| 步 | 动作 | 观测 |
|---|---|---|
| 1 | `sync_worktree_artifacts` | 无冲突（两侧相同 ⇒ 由 `fix-archive-artifact-sync-false-conflict` 的修复判为无分歧）；主仓 `tasks.md` 5/5 |
| 2 | P2.5（用户裁决 **merge**） | 显示 `tasks 5/5（已完成）`（读侧正确 ⇒ `fix-worktree-task-authority-readside` 的修复） |
| 3 | `record_tasks_snapshot` → `tasks_done=5 / tasks_total=5` | — |
| 4 | 备份 plan + `git checkout HEAD --` 复位后 `git merge --no-ff` | `8d0140d8` |
| 5 | `rddf rdd-verify` | `1 change(s) in queue` → `aggregate exit 0 (states: ['passed'])` |
| 6 | 全量回归门（归档前强制） | ⚠ **见下方「未闭合项」** |

## 6. 未闭合项（诚实声明）

`./test.sh --full --regression` 所要求的 **bats 回归门本轮未能给出结论**：本机 4 核，其它会话的
C++ 编译（`cc1plus` 跑 CppTLM / HydraForge）把 load 压到 15-21 ⇒ 若干文件 `rc=124 kind=slow`
被判「未评估」，门按设计**fail-closed 拒绝报「0 新增失败」**（这是正确行为，不是失败）。
已按 AGENTS.md 抬预算重试 4 次：默认预算能跑完但有 3 个文件未评估；抬高预算则整轮超出可用墙钟时间。

**为关闭该缺口所做的替代取证**（不改判据、不加豁免）：
- 上一轮 3 个未评估文件**逐个跑实**：44 条用例全绿（含本稿改动的 `test_rdd_builder_phase0_source_resolution.bats` 16/16）；
- 本次重构的**影响面全量单独跑**：282 个相关单测 + 11 个 bats 文件（62 条用例）全绿；
- `./test.sh --gates` 全绿；`mypy --strict` 干净；`ruff` 无新增问题。

⇒ 提交门在负载回落窗口内跑通了 `--gates` + `--quick`（此前一次因同一条**绝对墙钟断言**
`test_state_vector.py::test_read_write_latency_under_10ms` 实拒过 —— 已核实该测试在
**未含本改动的主仓**里同样失败 ⇒ 环境所致，且它正是待审债务
`fix-wallclock-perf-assertion-residue` 登记的条目）。

## 7. 复现命令

```bash
bats tests/integration/test_archive_sibling_commit_semantics.bats     # 7/7
python3 -m pytest tests/unit/test_iteration_tasks_total.py tests/unit/test_implementation_commit_lookup.py -q   # 29/29
grep -c "实现分支 tip" docs/adr/ADR-0065-p0-input-contract.md          # ≥1（裁决成文）
rddf rdd-verify                                                       # exit 0, states: ['passed']
bash tests/scripts/report_regression.sh                               # ⚠ 需在机器空闲时补跑至「未评估 0」
```
