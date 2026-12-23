---
优先级: P1
priority: P1
来源: "2026-12-22 归档 fix-hook-provider-verdict-completeness / ac-verdict-cache-schema-v3-drift 时全量回归暴露（./test.sh --full 带 --cov 时 test_event_log CPU 预算恒按 0.25s 判）"
阶段: phase-2
分类: quality-gate
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-23 归档） · 原记录：已批准（2026-12-22 · planner 审查通过 + 修订（metis 1 轮全采纳：主 shell 落点清单 / 去掉探针选项改 env 镜像守卫 / 补 --python 仍 310 files OK 与 --quick 不产工件 AC / 修正行号与 token 数 / 升 P1）· metis 真审查 1 轮）"
生成时间: 2026-12-23
主题: 阶段步骤化执行
依赖: 无 ADR（口径依据 = 已归档 change `add-test-coverage-baseline-gate` + improvement `fix-flaky-perf-assertion-blocks-commit-gate`）
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# fix-coverage-file-env-export-lost

**主题**: 阶段步骤化执行

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 2 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M-1 主 shell 落点未列清单：`test.sh` 有 4 处置 `COVERAGE_COLLECT=1`（`--full` / `--python` / `--unit` / `--integration`），且 `mkdir -p .rddf/state` 在 `_coverage_args` 内（子壳）——删掉后 `--unit` 写数据文件会因父目录不存在失败 | **采纳**：新增 `_coverage_begin()`（主 shell `mkdir -p .rddf/state` + `export COVERAGE_FILE`），4 处分支各在 `run_pytest_*` 之前调用；`_coverage_args` 只打印 4 个 flag |
| M-2 「探针跑 `./test.sh --unit`」是递归套件依赖（无先例） | **采纳**：删掉该选项；改为在 `tests/unit/test_ci_local_mirror.py` 增第 4 层「env 镜像」+ 断言 `_coverage_args` 函数体内不含 `export` |
| M-3 缺 `--python` 仍过门 / `--quick`·`--gates` 不产工件 / 单步是否 reset 的 AC | **采纳**：AC-1 加 `310 files OK`；AC-6 补 `--quick`/`--gates` 不产覆盖率工件；单步 `--unit/--integration` 维持不 reset（写死） |
| M-4 事实与行号偏差（`_coverage_args` 是 4 个 token；行号 331-338 / 340-343 / 345-357）；`依赖: ADR-0036` 疑似模板残留 | **采纳**：正文行号/token 数按现状改；`依赖` 改引归档 change + 预算口径 improvement |
| M-5 优先级：当前 master `./test.sh --full` 必红 ⇒ 阻塞全量回归门 | **采纳**：升 **P1** |
| M-6 尊重外部预设 `COVERAGE_FILE`（调试/CI 已设） | **采纳**：用 `${COVERAGE_FILE:-.rddf/state/.coverage}`（未设时默认，已设时不覆盖） |
| M-7 `.coverage.*` 通配删除范围过宽 | **采纳**：只删确切文件名 `.coverage`（根）+ `.rddf/state/.coverage` |
| M-8 与 worktree 假红提案交叉（两者都动覆盖率口径，可合并一 change） | **采纳**：Impact 写明可同 change 落地（建议先本项） |

## Why

`test.sh` 的覆盖率采集把 `COVERAGE_FILE` 设在了**进程替换子壳**里，导出不会回流到
`run_pytest_unit` / `run_pytest_integration` 的 pytest 进程 ⇒ 本地 `./test.sh --unit/--python/--full`
跑 pytest 时 `COVERAGE_FILE` 为空。三个后果：

1. **`.coverage` 落错位置 + `--cov-append` 跨次累积**：coverage.py 默认写 `.coverage`（仓库根），
   而 `_reset_coverage_state` 只删 `.rddf/state/.coverage` 与 `.rddf/state/coverage.json` ⇒
   旧数据文件永不清，`--cov-append` 把历史数据并入本次报告（实测根下 `.coverage` 存在 118784B，
   `.rddf/state/.coverage` 不存在）。
2. **`test_event_log.py` 的 CPU 预算在覆盖率插桩下恒按 0.25s 判**：
   `tests/unit/test_event_log.py:78-82` 的 `_QUERY_CPU_BUDGET_S = 1.0 if os.environ.get("COVERAGE_FILE") else 0.250`，
   而覆盖插桩把该查询推到 ~320-332ms ⇒ `./test.sh --full` 下红（裸跑 9 passed）。
3. **本地与 CI 环境不一致**：CI 用 step 级 `env: COVERAGE_FILE: .rddf/state/.coverage`
   （`.github/workflows/test.yml:174,179`）⇒ CI 是 1.0s 预算 + `.rddf/state/.coverage`，本地不是。
   `tests/unit/test_ci_local_mirror.py` 只比对命令串、不比对 env ⇒ 该漂移无守卫。

**代码位置**：`test.sh:331-338`（`_coverage_args` 内 `export COVERAGE_FILE=".rddf/state/.coverage"`，
输出 4 个 token：`--cov=_lib --cov=skills --cov-append --cov-report=json:.rddf/state/coverage.json`）、
`:340-343`（`_reset_coverage_state` 只删 `.rddf/state/` 下两文件）、
`:345-357`（`run_pytest_unit` / `run_pytest_integration` 用 `mapfile -t cov < <(_coverage_args)`）。

**实测复现（2026-12-22，master）**：

```
python3 -m pytest tests/unit/test_event_log.py -q --cov=_lib --cov-append --cov-report=
→ FAILED test_query_10k_events_within_cpu_budget（Query took 331.7ms CPU (must be < 250ms CPU)）
COVERAGE_FILE=/tmp/opencode/cov python3 -m pytest tests/unit/test_event_log.py -q --cov=_lib --cov-append --cov-report=
→ 9 passed
python3 -m pytest tests/unit/test_event_log.py -q      # 无 --cov
→ 9 passed
bash -c 'f(){ export FOO=1; }; mapfile -t x < <(f); echo "FOO=[$FOO]"'  # 证明 export 不回流
→ FOO=[]
```

## What Changes

**In Scope**:

- 新增 `_coverage_begin()`（**主 shell**：`mkdir -p .rddf/state` + `export COVERAGE_FILE="${COVERAGE_FILE:-.rddf/state/.coverage}"`），
  在 `main()` 的 4 处 `COVERAGE_COLLECT=1` 分支（`--full` / `--python` / `--unit` / `--integration`）各调用一次；
  `_coverage_args` 只打印 4 个 `--cov*` flag（删掉 `export` 与 `mkdir`）；
- `_reset_coverage_state` 增加删根 `.coverage`（确切文件名，不用通配）；
- 守卫：`tests/unit/test_ci_local_mirror.py` 增第 4 层「env 镜像」——CI `Python unit tests` /
  `Python integration tests` 两 step 的 `env.COVERAGE_FILE` 值必须与 `test.sh` 导出的默认值一致；
  并断言 `_coverage_args` 函数体内不含 `export`（防回归到子壳写法）。

**Out of Scope**:

- 不改覆盖率阈值 / 账本（`tests/KNOWN_COVERAGE.txt`）、不改 `check_coverage_baseline.py` 判定逻辑；
- 不改 `test_event_log.py` 的 0.25s / 1.0s 预算口径（预算本身是 `fix-flaky-perf-assertion-blocks-commit-gate` 定案的）；
- 不修 worktree 下 coverage baseline gate 假红（另案：`fix-worktree-coverage-baseline-false-red`）；
- 单步 `--unit` / `--integration` 维持「不 reset」（现状），本稿不改该语义。

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **(A) 主 shell `_coverage_begin()`** | 4 处 `COVERAGE_COLLECT=1` 分支在主 shell 里 `mkdir -p` + `export`；`_coverage_args` 只打印 flags；`_reset_coverage_state` 同时删根 `.coverage` | **推荐**：最小改动、语义与 CI 一致；`--cov-report=json:` 已显式指定路径不受影响 |
| (B) 每个 pytest 调用前用 `env COVERAGE_FILE=... python3 -m pytest` 前缀 | 不动全局 env | 可接受但重复；`_coverage_args` 仍要拆出 env 行，写法更绕 |
| (C) 改 `test_event_log.py` 不看 `COVERAGE_FILE` 改看别的信号 | 改预算判据 | 拒绝：预算口径已有定案，根因是 env 未生效不是判据错 |

**推荐 (A)**。

### 具体动作

1. `test.sh`：
   - 新增 `_coverage_begin()`（主 shell 函数，内含 `mkdir -p .rddf/state` 与
     `export COVERAGE_FILE="${COVERAGE_FILE:-.rddf/state/.coverage}"`）；
   - `main()` 的 `full` / `python` / `unit` / `integration` 四分支在 `run_pytest_*` 前调用 `_coverage_begin`；
   - `_coverage_args` 只保留 `printf '%s\n' --cov=_lib --cov=skills --cov-append --cov-report=json:.rddf/state/coverage.json`；
   - `_reset_coverage_state` 增加 `rm -f .coverage`（根下历史遗留，确切文件名）。
2. `tests/unit/test_ci_local_mirror.py` 增第 4 层「env 镜像」：读 `.github/workflows/test.yml` 的
   `Python unit tests` / `Python integration tests` step 的 `env.COVERAGE_FILE`，断言与 `test.sh` 导出值一致；
   并断言 `_coverage_args` 函数体内不含 `export`。

## Acceptance

- [ ] **AC-1（env 生效 + 落点）**：`rm -f .coverage && ./test.sh --python` ⇒ `.rddf/state/.coverage` 存在、仓库根 `.coverage` 不存在；`python3 tests/scripts/check_coverage_baseline.py` 仍打印 `✅ … 310 files OK`（exit 0）
- [ ] **AC-2（不跨次累积）**：预置根 `.coverage` 与 `.rddf/state/.coverage` 后跑 `./test.sh --python` ⇒ 跑完根 `.coverage` 不存在（入口被 reset 删掉、且本次不再生成）
- [ ] **AC-3（event_log 预算口径生效）**：`COVERAGE_FILE=.rddf/state/.coverage python3 -m pytest tests/unit/test_event_log.py -q --cov=_lib --cov-append --cov-report=` ⇒ 9 passed；无 `--cov` 仍 9 passed
- [ ] **AC-4（CI 不变 + env 镜像守卫）**：`.github/workflows/test.yml` 的 `COVERAGE_FILE` step env 保留不动；`tests/unit/test_ci_local_mirror.py` 的第 4 层断言 CI env 与 `test.sh` 导出值一致
- [ ] **AC-5（守卫能红）**：删掉 `_coverage_begin` 的 `export`（或改回子壳写法）⇒ 第 4 层守卫测试必红
- [ ] **AC-6（非覆盖率路径不受影响）**：`./test.sh --quick` / `--gates` 不生成 `.rddf/state/.coverage`、不修改已有的 `.rddf/state/.coverage`（前后 sha256 不变）
- [ ] **AC-7（门）**：`python3 -m pytest tests/unit/test_coverage_baseline_gate.py tests/unit/test_ci_local_mirror.py -q`、`./test.sh --gates` 全绿；改本 improvement 正文须同 commit 刷新语料快照（先 `git add` 再 `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`，`python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q` 绿）

## Capabilities

- **MUST**：`./test.sh` 的覆盖率采集在 pytest 进程内设置 `COVERAGE_FILE=.rddf/state/.coverage`（未预设时；与 CI 一致），数据文件落 `.rddf/state/.coverage`。
- **MUST**：`_reset_coverage_state` 删除实际数据文件（含根下遗留 `.coverage`），`--cov-append` 不跨次累积。
- **MUST NOT**：不得改 `test_event_log.py` 的 0.25s / 1.0s 预算口径，不得改 `KNOWN_COVERAGE.txt` 阈值。

## Impact

- 触及：`test.sh`（`_coverage_begin` / `_coverage_args` / `_reset_coverage_state` / 4 处 `COVERAGE_COLLECT=1` 分支）、
  `tests/unit/test_ci_local_mirror.py`（第 4 层 env 镜像）。
- 不受影响：CI 工作流、`check_coverage_baseline.py`、`KNOWN_COVERAGE.txt`、`test_event_log.py`。
- 风险：低（env 变量语义）；`--cov-report=json:.rddf/state/coverage.json` 路径已显式指定，不依赖 `COVERAGE_FILE`。
- 关联：与 `fix-worktree-coverage-baseline-false-red` 同域（都动覆盖率口径）⇒ 可同 change 落地（建议先本项，因后者验证需在绿的全量门上观察）。
- 回滚：单文件 revert。
