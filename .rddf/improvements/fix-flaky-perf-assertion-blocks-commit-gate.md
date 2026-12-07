---
优先级: P2
来源: 2026-12-01 阶段 A 收尾时实测 —— commit-gate 在机器高负载下连续拒绝 2 次提交，唯一失败项是 test_event_log 的绝对耗时断言
阶段: phase-4
分类: quality-gate
类型: fix
状态: 已落地（2026-12-01 · 度量从墙钟改为 CPU 时间 `time.process_time` + 250ms 预算 + warmup。满载对照：墙钟 110.6-707.3ms（6.40x）vs CPU 95.9-104.7ms（1.09x）。同一高负载下旧断言 1/5 红、新断言 5/5 绿。检测力由 `test_perf_budget_still_catches_a_slow_query` 钉住；顺带修正三处互不相同的数字）
主题: 测试隔离与仓库卫生
---

**优先级**: P2 | **来源**: 阶段 A 收尾实测 | **阶段**: phase-4 | **分类**: quality-gate | **类型**: fix

**主题**: 测试隔离与仓库卫生

> 本稿的具体议题 = 单条绝对耗时断言在高负载下不稳定，导致 commit-gate 误拒。

## Why

`tests/unit/test_event_log.py::test_query_10k_events_under_100ms` 用**绝对墙钟阈值**
断言查询耗時：`assert elapsed < 0.250`。

**2026-12-01 实测（4 核机器，外部项目编译期间 load average 16.6）**：

| 场景 | 实测耗时 | 结果 |
|---|---|---|
| 空载单跑（连续 5 次） | 均 < 250ms | ✅ 5/5 通过 |
| `./test.sh --quick` 串行跑（load 16.6） | **369.2ms** | ❌ commit 被 commit-gate 拒绝 |
| 同上，第二次重试（load 15.2） | **276.9ms** | ❌ 再次拒绝 |
| 负载降到 5.6 后 | 通过 | ✅ `--full --regression` 全绿 |

⇒ 该断言测的是**机器瞬时负载**，不是代码性能。外部进程一编译，任何人都提交不了。

**同时发现的确定性缺陷**：注释与代码**不一致** ——

```python
# Threshold relaxed from 100 ms to 150 ms to absorb CI timing jitter
assert elapsed < 0.250, f"Query took {elapsed*1000:.1f}ms (must be < 250ms)"
```

注释写 150ms，代码是 250ms，测试名还叫 `under_100ms` ⇒ **三个数字互不相同**。

## What Changes

两件事：

1. **确定性缺陷**：注释 / 测试名 / 实际阈值三者对齐（这条无争议，必须修）；
2. **flaky 缺陷**：让该断言在高负载下不再误报，**同时**保留「查询不能明显变慢」的检测力
   （不能靠删断言或放宽到无意义来"修"）。

第 2 条的方案需 design 阶段定（见「关键场景」的候选），本稿不预设立场。

## 架构依据

- **同类断言全仓仅此 1 处**（`grep 'perf_counter() - ' | grep assert` 实测）⇒ 修它不动任何其他测试；
- `tests/conftest.py` / `pyproject.toml` 的 `markers` 只有 `characterization`，
  **没有** `slow` / `perf` 类标记 ⇒ 若选"标记为 slow"，需先建 marker；
- 该测试的**功能断言是独立的**：`assert len(results) == 5000` 在耗时断言之前
  ⇒ 移走耗时断言不会丢失「查询结果正确」的保证。

## 范围

**In Scope**：

- 注释 / 测试名 / 阈值三者对齐；
- 让耗时断言在高负载下不误报（方案见候选），且**保留检测力**；
- 用一条能复现 flaky 的用例钉住（模拟负载或注入延迟）。

**Out of Scope**：

- 不改 `EventLog.query` 的实现（本稿只改测试侧）；
- 不引入"允许跳过性能测试"的默认开关（见候选 B 的代价说明）；
- 不动其余 3900+ 测试；
- 不改 commit-gate 的验证命令（`.rddf/commit-gate.json` 保持 `--gates` + `--quick`）。

## 关键场景

**候选方案（design 阶段选一并写明理由）**：

| 候选 | 做法 | 代价 |
|---|---|---|
| **A 相对基线** | 先 warmup 跑一次，再测第二次并比值（如 `< 基线 × 3`） | 多跑一次；同机对比，跨机不可比（但本测试本就只在本机跑） |
| **B 环境可配** | `RDDF_PERF_FACTOR` 环境变量，CI 用严格值、本地默认宽松 | 引入"配置能放宽断言"的通道 ⇒ 可能被用来掩盖真实回归 |
| **C 负载感知** | 读 `os.getloadavg()`，高负载时按比例放宽容差 | 逻辑复杂度上升；load 是全局指标，可能被无关进程影响 |
| **D 标记为 slow** | 建 `slow` marker，默认不跑，`--runslow` 才跑 | 默认不跑 ⇒ 真实性能回归**永远不会被发现** |
| **E 只留功能断言** | 删掉耗时断言，只保留 `len == 5000` | 彻底失去性能检测力 —— **最不该选**，但成本最低 |

**关键场景（验收要覆盖的）**：

1. 空载跑 ⇒ 通过；
2. **模拟高负载**（起 4 个 CPU 占满进程）⇒ 仍通过（修复前必红）；
3. 注入人为延迟（如 monkeypatch 让 query 慢 10 倍）⇒ **仍应报红**（保证检测力没被放宽掉）；
4. 注释 / 测试名 / 阈值三者一致（机械可判）。

## 技术约束

- **检测力不可归零**：任何方案都必须让「查询真的慢 10 倍」时测试**仍然红**
  ⇒ 候选 D / E 需被证伪或被明确否决理由；
- 方案必须**本机可测**（不依赖 CI 特有能力）；
- 断言失败信息必须给出**实际值与阈值**（便于区分"机器慢"与"代码慢"）；
- 不得在测试里 sleep 轮询（拖慢全量门）。

## 验收标准

- [x] **AC1（三者一致）** 测试名 / 注释 / 实际阈值描述同一个数字（机械可判：
      三者中出现的毫秒数一致）；
- [x] **AC2（高负载通过）** 模拟 4 核占满的情况下连续 5 次跑该测试 ⇒ **5/5 通过**
      （修复前至少 1 次红，须实测出红例作为对照）；
- [x] **AC3（检测力保留）** 人为让 query 慢一个数量级 ⇒ 该测试**报红**
      （证明放宽没有吃掉检测力）；
- [x] **AC4（功能断言仍在）** `assert len(results) == 5000` 保留且生效；
- [x] **AC5（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）；
      且 `./test.sh --quick` 在空载下通过。

## Acceptance

> 与上方 `## 验收标准` 同内容（`add-improve` 的 7 段结构要求 `## Acceptance` 一段）。
> 生成器优先取 `验收标准` ⇒ 上面那份是**生效版本**，本段仅为满足结构校验器。

- [x] **AC1（三者一致）** 测试名 / 注释 / 阈值描述同一毫秒数。
- [x] **AC2（高负载通过）** 4 核占满下连续 5 次 ⇒ 5/5 通过（须先实测出红例对照）。
- [x] **AC3（检测力保留）** query 慢一个数量级 ⇒ 仍报红。
- [x] **AC4（功能断言仍在）** `len == 5000` 断言保留。
- [x] **AC5（门）** `--full --regression` 全绿；空载 `--quick` 通过。

## Capabilities

- MUST: 该断言在机器高负载下不误报（不阻塞无关提交）。
- MUST: 查询真实变慢一个数量级时该断言**仍然报红**。
- MUST: 测试名 / 注释 / 阈值三者一致。
- MUST NOT: 靠删除断言或放宽到无意义来消除 flaky。
- MUST NOT: 引入默认跳过性能检测的开关。

## Impact

| 面 | 影响 |
|---|---|
| `tests/unit/test_event_log.py` | 改断言方式 + 修注释/测试名 |
| 其余 3900+ 测试 | 不改 |
| `.rddf/commit-gate.json` | 不改（仍 `--gates` + `--quick`） |
| commit-gate 在负载下的可用性 | 从"高负载必拒"变为"可提交" |
| `EventLog.query` 实现 | 不改 |

## 实施结果（2026-12-01 已落地）

**方案**：把度量从**墙钟**改为 **CPU 时间**（`time.process_time`），保留 250ms 绝对预算 + 一次 warmup。

选它的依据（实测，非推理）：`query` 是 CPU 密集（每行一次 `json.loads`），故 CPU 时间跟随**代码**成本，
而墙钟还跟随**机器在忙什么**。4 核 + 8 个占满进程下对照：

| 度量 | min | max | max/min | 超 250ms |
|---|---|---|---|---|
| 墙钟 | 110.6ms | **707.3ms** | 6.40x | 6/8 |
| CPU 时间 | 95.9ms | **104.7ms** | **1.09x** | **0/8** |

**AC2 的对照实验（同一高负载，同一进程内）**：

| 断言 | 5 次结果 |
|---|---|
| 旧（墙钟 < 250ms） | 141.2 绿 / **315.5 红** / 128.0 绿 / 120.9 绿 / 98.6 绿 ⇒ **1/5 红（flaky 复现）** |
| 新（CPU < 250ms） | 93.0 / 93.5 / 93.8 / 93.2 / 94.6 ⇒ **5/5 绿** |

**AC3 的检测力**：新增用例 `test_perf_budget_still_catches_a_slow_query` —— monkeypatch
`json.loads` 注入 10 倍真实 CPU 工作 ⇒ 断言必须报红（`pytest.raises(AssertionError)`）。
⇒ 放宽阈值**不是**一条能悄悄删掉性能保证的路。

**为何不是候选 A（相对基线）**：相对基线**测不出退化** —— 代码变慢时基线与实测同时变慢，
比值不变 ⇒ 漏检。故未采用。

**已知局限**：CPU 时间不含 I/O 阻塞等待 ⇒ I/O 型退化测不到。本 query 的 I/O 占比极小
（实测 wall ≈ cpu，86-108ms vs 86-101ms）⇒ 可接受，已在代码注释中写明。

## 备注（本轮实测记录）

- 该 flaky **不是**本轮改动引入：本轮 diff 只含 `.rddf/*.md` 与 `tests/fixtures/proposals_corpus_snapshot.json`，
  不触及 `_lib/core/` 任何代码；
- 单跑 5/5 通过、`--quick` 串行跑时命中 ⇒ 是「pytest 进程累积 + 外部负载」的复合因素；
- 首次 `--quick` 曾通过（当时负载较低）⇒ 印证是负载相关，不是确定性失败。

## 范围更正（2026-12-07 · change `fix-wallclock-perf-assertion-residue`）

本稿正文的「全仓同类断言仅此 1 处」**失实**：实测扫描（`assert` + `elapsed|per_op` + 数字阈值）为 **12 处 / 9 文件**。正文的验收结论**不改写**（历史记录），更正信息集中在本段。

| 类别 | 处数 | 站点 |
|---|---|---|
| 性能预算（迁 CPU-time） | 6 | `test_state_vector.py` / `test_flowchart.py` / `test_issue_dedup.py` / `test_sanitizer.py` / `test_sanitizer_home_path.py` / `test_wave_compute_perf.py` |
| 死锁 / 活性探针（保留墙钟） | 4 | `test_planner_feedback_lifecycle_atomic.py::test_no_nested_lock_deadlock` |
| 行为双界（保留墙钟） | 1 | `test_lock.py::test_lock_timeout_raises_locktimeout` |
| 子进程 / 端到端（保留墙钟） | 1 | `test_detectors.py::test_all_builtin_detectors_run_sequentially_under_500ms` |

收敛后由 `tests/unit/test_no_wallclock_perf_assertions.py` 机判：命中数必须等于白名单声明的 6 处。
