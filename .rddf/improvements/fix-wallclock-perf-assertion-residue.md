---
优先级: P2
来源: 2026-12-03 归档期 commit-gate 实拒（`test_state_vector.py::test_read_write_latency_under_10ms`
  10.18ms vs <10ms）+ 全仓扫描
阶段: phase-4
分类: test-infra
类型: bugfix
状态: ✅ **已完成并归档**（2026-12-07 归档，目录 `2026-12-07-fix-wallclock-perf-assertion-residue`）·
  原记录：已批准（rdd-planner 2026-12-07 · 12 处站点分类已定 + metis 6 条闭合）
主题: 多方对称 + 回归 (P1-P3, 后续)
依赖: ADR-0034
roadmap_ref:
  project_id: 多方对称 + 回归 (P1-P3, 后续)
  phase: phase-4
last_feedback_id: feedback-20261207-001
last_feedback_at: '2026-12-07T10:12:46+00:00'
feedback_status: noted
---

**优先级**: P2 | **来源**: 2026-12-03 提交门实拒 + 实测扫描 | **阶段**: phase-4 | **分类**: test-infra | **类型**: bugfix

**主题**: 多方对称 + 回归 (P1-P3, 后续)

**delta**: 无（纯测试面债务与新增 lint；不改对外契约，无需活规范变更）

## metis 结论（planner 阶段固定审查者，批量 1 轮 · 覆盖本批 6 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| P2-3 slop（**本批最高技术风险**） | 「照 `_assert_query_within_budget` 统一迁移」是过度统一：`test_planner_feedback_lifecycle_atomic.py:183/188/193/198` 是**死锁/活性探针**（文案自述 `(nested lock?)`）——死锁时进程阻塞、CPU time 不涨 ⇒ CPU 判据**恒绿假通过**，探针被改瞎 | **采纳**：先分类再迁移；死锁探针**保留墙钟**并显式列入不迁白名单 |
| P2-3 边界 | `test_lock.py:90` 的 `assert 0.25 < elapsed < 1.0` 是行为双界，且**下界在负载下不会假红**（sleep 只会更久），只需审上界 | **采纳**：分类为「行为双界」，本稿只审上界、不动下界 |
| P2-3 边界 | CPU-time 对 fork/子进程型测试失效（`process_time` 不含子进程）；cgroup CPU 限流下偏差 | **采纳**：写进正文作为分类判据之一，并要求迁移前逐处标注「是否含子进程」 |
| P2-3 歧义 | 「CPU-time 预算」实现未定义（`time.process_time()`？含子线程/子进程？）；「机械判据」形态未定（正则/AST/白名单/落点） | **采纳并定案**：helper 用 `time.process_time()`（进程内 CPU，不含子进程，与 `test_event_log.py` 既有实现同源）；机械判据降级为**单个 pytest lint + 显式白名单**，**不新增 doctor category** |
| P2-3 缺 AC | 缺逐处「变慢仍要能红」自检；缺机判终态计数；「负载下不红」难直接机判 | **采纳**：AC-3 要求迁移后的每一处配自检用例（照 `test_perf_budget_still_catches_a_slow_query` 先例）；AC-4 给可机判终态（命中数==白名单数）；AC-5 把「负载不红」换成可判形式（单跑 + 人为抬负载各记录一次）或明确承认手动验证 |
| P2-3 建议 9 | 已落地提案的「仅此 1 处」声明失实 ⇒ 更正形式要写死：追加「范围更正」段、不改正文验收结论 | **采纳**：AC-6 钉住该形式（区分「更正记录」与「重写历史」） |

## 架构依据

- 2026-12-03 归档收尾时，`./test.sh --quick`（commit 门的声明验证命令）**被拒**：`test_state_vector.py::test_read_write_latency_under_10ms` 实测 `10.18ms`（阈值 `<10ms`），单独复跑 1.47s 内通过 ⇒ 测的是机器瞬时负载而非代码性能。
- 既有正解已在仓内：`tests/unit/test_event_log.py` 用 `_assert_query_within_budget()`（CPU-time 预算）并配 `test_perf_budget_still_catches_a_slow_query` 自检用例 —— 即「放宽不等于删判据」的先例。
- 已落地提案 `.rddf/improvements/fix-flaky-perf-assertion-blocks-commit-gate.md`（状态：已落地）正文写「**全仓同类断言仅此 1 处**」，且只改了 `test_event_log.py`。实测扫描（`assert` + `elapsed|per_op|elapsed_ms` + 数字阈值）：**12 处 / 9 个文件** ⇒ 该范围声明失实，残留面比声明大一个数量级。

## 范围

- **In Scope**
  - 12 处站点**先分类**（下表），再对「性能预算」类（6 处）迁移到 CPU-time helper（`time.process_time()`，与 `test_event_log.py` 同源）。
  - 迁移后的每一处配「变慢仍要能红」的自检用例。
  - 新增单测 lint：禁止再出现「墙钟 + 无白名单」的性能断言形态。
  - 在 `fix-flaky-perf-assertion-blocks-commit-gate.md` 追加「范围更正」段（含 12 处清单），**不改**其正文验收结论。
- **Out Scope**
  - 不改被测代码的性能特征（本稿不优化实现，只修判据形态）。
  - 不新增 doctor category。
  - 不动「死锁/活性探针」「子进程/端到端」与「行为双界」三类断言的语义（除上界审查）。

### 分类（迁移前必须逐处确认，含子进程者尤需注意）

| 类别 | 站点 | 处置 |
|---|---|---|
| 性能预算（进程内 CPU 可判） | `test_state_vector.py:99`、`test_flowchart.py:50`、`test_issue_dedup.py:180`、`test_sanitizer.py:165`、`test_sanitizer_home_path.py:109`、`test_wave_compute_perf.py:18` | 迁 CPU-time helper + 自检用例（**6 处**） |
| 子进程 / 端到端（**禁迁**，2026-12-07 改判） | `test_detectors.py:143` | 保留墙钟 + 白名单带理由。改判依据：9 个 detector 中 3 个无条件 `subprocess.run`（`_lib/loop/detectors.py:94` `git worktree list`、`:209` 与 `:256` `git status --porcelain`）⇒ `time.process_time()` 不含子进程，迁过去测到的是「进程内几乎不干活」⇒ 断言变空壳（假绿）。该测试 docstring 亦自述预算 500→1500→3000ms 抬过两次并"expect CI flakes" ⇒ 它本就是端到端阈值 |
| 死锁 / 活性探针（**禁迁**） | `test_planner_feedback_lifecycle_atomic.py:183/188/193/198` | 保留墙钟；只允许抬阈值并注释理由（CPU 判据对阻塞挂起无判别力） |
| 行为双界 | `test_lock.py:90`（`0.25 < elapsed < 1.0`） | 下界保留（负载下不会假红）；上界单独审查是否需要放宽/改判据 |

## Why

- 提交门在负载下随机红 ⇒ 真实成本已经发生（本次归档收尾被拒一次、重跑一次约 9 分钟）；更坏的是它会诱导使用 `SKIP_LOCAL_GATES=1` 之类的旁路，而旁路本身进 bypass 审计。
- 「全仓仅此 1 处」这类范围声明失实，会让下一位维护者以为问题已了结 —— 属**已归档文档的可信度**问题，必须留下更正痕迹而不是静默重做。
- 死锁探针被误改成 CPU 判据的后果是**假绿**（比红更坏）：分类先于迁移是本稿的硬前提。

## What Changes

- `_lib` 或 `tests/` 内提供共享 helper（落点二选一，实施前定：`tests/_lib/perf_budget.bash` 同级 python helper，或 `tests/unit/_perf_budget.py`）+ 迁移 6 处性能预算断言。
- 新增 `tests/unit/test_no_wallclock_perf_assertions.py`：扫描 `tests/**` 的性能断言形态，命中不在白名单者即红；白名单显式列出「死锁探针 + 子进程端到端 + 行为双界」站点及理由。
- `fix-flaky-perf-assertion-blocks-commit-gate.md` 追加「范围更正（2026-12-03）」段。

## Acceptance

- [ ] **AC-1** 分类表逐处确认落地：**6 处**性能预算迁 CPU-time（state_vector / flowchart / issue_dedup / sanitizer / sanitizer_home_path / wave_compute_perf）；**6 处未被迁移**（planner_feedback ×4 死锁探针 + lock 双界 + detectors 子进程端到端），且在 lint 白名单中带理由登记。
- [ ] **AC-2** 迁移后的每一处仍断言「有上界」：不存在被改成无判据（`grep` 可判：迁移点仍含 `<` 比较）。
- [ ] **AC-3** 每一处迁移点配「人为变慢 ⇒ 断言仍红」的自检用例（照 `test_perf_budget_still_catches_a_slow_query` 形态），共 ≥7 个自检用例。
- [ ] **AC-4** 机判终态成立：`grep -rnE "assert.*(elapsed|per_op).*<[[:space:]]*[0-9]" tests/` 命中数 **等于** lint 白名单条数（白名单当前应为 **6**：planner_feedback ×4 + lock 双界 + detectors 端到端；多一个或少一个即红）。
- [ ] **AC-5** 负载鲁棒性可判形式：记录「空载单跑」与「人为抬负载（并行 ≥N 个 CPU 任务）单跑」两轮结果，两轮均绿；记录落 PR 描述或 `.rddf/reviews/`。
- [ ] **AC-6** `fix-flaky-perf-assertion-blocks-commit-gate.md` 出现「范围更正」段，含 12 处清单与分类结论；其**正文验收结论未被改写**。
- [ ] **AC-7** 死锁探针仍能在真实嵌套锁死锁场景下变红（保留一条构造性用例或书面论证，二者择一并说明选择理由）。
- [ ] **AC-8** `./test.sh --gates` 绿；`bash tests/scripts/report_regression.sh` 无新增失败。

## Capabilities

- 新增守卫能力：性能断言形态可机判（分类白名单 + lint）。
- 无对外行为能力变更。

## Impact

- **影响面**：`tests/unit/`（约 8 个文件的断言改写 + 2 个新测试文件）、`.rddf/improvements/fix-flaky-perf-assertion-blocks-commit-gate.md`（追加更正段）。
- **与既有机制的关系**：沿用 `test_event_log.py` 已有的 CPU-time 预算模式，不另立第二套判据；本稿是该 improvement 的**残留面补完**，不是推翻。
- **风险**：CPU-time 判据对「含子进程/fork」的测试无效 ⇒ 迁移前必须逐处确认（分类表已列）；cgroup CPU 限流环境下的偏差需在 helper 注释里声明。
- **后续挂点（2026-12-07 已发生，改判已落到上表）**：`test_detectors.py:143`（3000ms 大预算）经核实为端到端耗时（3 个 detector 无条件 `subprocess.run`）⇒ 归入「子进程/端到端」类，保留墙钟 + 进白名单；AC-1（7→6 迁 / 5→6 不迁）与 AC-4（白名单 5→6）已同步更正。
- **回滚**：还原断言 + 删两个新测试文件；更正段保留（它是事实记录）。

## Feedback

### feedback-20261207-001

- **source**: rdd-builder
- **kind**: noted
- **created_at**: 2026-12-07T10:12:46+00:00
- **resolution**: open

#### Body

## 实施期发现（2026-12-07 · P0 生成阶段）
Concern: P0 `phase0_approval.sh` 对**无 delta** 的 change（纯测试/工具类）只建 `proposal.md` + 空 `specs/<name>/`，**不落 `.openspec.yaml` 的 `skip_specs: true`**。而 `openspec validate --all` 的规则是「无 delta 且无 skip_specs ⇒ ERROR」⇒ 本 change 第一次提交被 commit-gate 拒（`Change must have at least one delta`），需人工补 yaml 才恢复。
Severity: warning（可自愈，但每个纯测试类 change 都会撞一次；错误文案已提示 `skip_specs`，故不是死路）
Suggested action: P0 在生成 proposal 时，若 improvement 未声明 `**delta**`，则一并写 `openspec/changes/<name>/.openspec.yaml`（`schema: spec-driven` + `skip_specs: true` + goal/affected_areas），与 `proposal.md` 同一次原子写；已有同形态先例（`2026-12-05-add-worktree-script-smoke-matrix` 的 yaml 即手工补的）。
Related ADR: ADR-0025 D1/D2（P0 生成契约）
实测：`./test.sh --gates` 在 `openspec validate --all` 段 FAILED（exit=1），补 yaml 后 173 passed。
