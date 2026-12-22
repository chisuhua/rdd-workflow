---
优先级: P2
priority: P2
来源: "2026-12-20 验收覆盖缺口审计 G-3（.rddf/reviews/verify-gap-audit-2026-12-20.md）"
阶段: phase-2
分类: quality-gate
类型: feature
状态: "✅ **已完成并归档**（2026-12-22 归档） · 原记录：待审查"
生成时间: 2026-12-20
主题: 阶段步骤化执行
依赖: ADR-0068
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# add-test-coverage-baseline-gate

**主题**: 阶段步骤化执行

## 审稿记录

metis 1 轮（2026-12-20，四份合并，本份 1 轮在预算内）。逐条处置（承重结论已本会话复核）：

- **采纳 P0-1（`--gates` 口径错）**：核实 `test.sh:5,395` —— `--gates` 是 4 道静态门、~10-20s、**不跑 pytest**
  ⇒ 原 AC-4「CI step 与 `./test.sh --gates` 同源」会把静态门预算打爆。已改为与 `./test.sh --python` 同源。
- **采纳 P0-2（「shrink-only」被混用）**：本仓该词指 `KNOWN_FAILURES.txt` / `KNOWN_UNEVALUATED.txt` 的
  **账本行只准删**（`comm -13`，`test.yml:220-232,242-255`），与本稿的**per-file 下限棘轮**是两种机制。
  已删掉类比措辞，规则写死到字段级。
- **采纳 P0-3（键格式）**：定为**相对文件路径**，不用 module 名——`skills/_lib/*.py` 是 identity-merge shim
  （`sys.modules[__name__] = _lib.X`），按模块名会出 `_lib.foo` / `skills._lib.foo` 双键。
- **采纳 P0-4（两段采集）**：CI 的 unit 与 integration 是两个 step（`test.yml:172-176`），
  `test.sh` 亦分两次调 ⇒ 已写明 `--cov-append` 合并后才比对，单跑不比基线。
- **采纳 P1（确定性 / 镜像契约 / 新删模块 / .coverage 落点 / pin 版本 / CI 反制）**：全部补进 What Changes 与 Acceptance。
  其中 `.coverage` 核实**不在 `.gitignore`**（grep `coverage` 零命中）；
  松 pin 前车之鉴核实见 `tests/unit/test_ci_local_mirror.py:3-6` docstring。
- **采纳 P1（Capabilities 暗示过宽）**：bats 与 shell 不在采集范围 ⇒ 已收窄措辞。
- **改判**：metis 建议 AC-2 用「人工把分支置为不可达」——改为**可复现 fixture**（临时副本 + 最小模块对照），
  并把 stdout 存档位置写死，避免「必须留实测记录」这类不可判表述。

## 架构依据

本仓无覆盖率采集，已核实：`ls .coveragerc setup.cfg` → 不存在；`pyproject.toml` 无 coverage 配置；
`grep -rn "\-\-cov" test.sh .github/workflows/test.yml requirements.txt` → 零命中。

相关门也不在验收路径上：`_lib/gate.py:406` 的 `ship_done.tests_pass` 只判 pass/fail
（实现 `_lib/gate.py:331-337` 实际跑 `pytest tests/unit/ -q` 且**不传 cwd**——
与该 check 在文档里的 `pytest tests/ -v` 描述不符），且 `GateMechanism` 本身无生产调用点
（见 `wire-gate-mechanism-transitions`）。`AGENTS.md` 的「Archive 前全量回归门」自述为
「当前 `archive_gate_check()` 只检查 `tasks.md` 完成度，未自动化强制该门」。

## 范围

- In Scope: Python 侧覆盖率采集 + **per-file 下限棘轮**账本 + 一条 CI step + `./test.sh --python` 镜像。
- Out Scope: 不追绝对阈值（不设「全局 80%」）；**bats / shell 不采集**；不改 pytest runner；
  不为覆盖率补写测试（补测试由各 change 自带）；不动 `KNOWN_FAILURES.txt` / `KNOWN_UNEVALUATED.txt` 两个账本。

## Why

「AC 全过」不等于「实现被测到」。现有回归可见性只有两类：**跑红了**（`KNOWN_FAILURES.txt`）与
**没跑**（`KNOWN_UNEVALUATED.txt`），没有「跑到了哪一行」。新代码落在无测试路径上时全量仍是绿的。

## What Changes

1. `requirements.txt` 增加 **`pytest-cov==<固定版本>`**（本仓有松 pin 导致 CI 长期红的先例，
   `tests/unit/test_ci_local_mirror.py:3-6`）；`test.sh --python` / `--unit` / `--integration` 透传
   `--cov=_lib --cov=skills --cov-append --cov-report=json:.rddf/state/coverage.json`，
   并设 `COVERAGE_FILE=.rddf/state/.coverage`（`.coverage` 当前**不在** `.gitignore` ⇒ 同时补 ignore 条目）。
2. 新增账本 `tests/KNOWN_COVERAGE.txt`，每行 `<相对文件路径>\t<下限百分比>`；
   **比较规则唯一**：实测取 `floor` 到 0.1 百分点，`实测 < 下限 ⇒ exit 1`；比较脚本落
   `tests/scripts/check_coverage_baseline.py`，读 `coverage.json` 的 `files` 键。
3. 生效范围只在**合并口径**上：`--python`（unit+integration 合并后）与 CI 全量。
   `--unit` / `--integration` 单跑 ⇒ 采集但不比对。
4. CI 增 step `Coverage baseline gate (per-file ratchet)`，命令与 `./test.sh --python` 共用同一脚本与同一账本；
   该 step 要么镜像进 `test.sh` 的 `MIRRORED_COMMANDS`，要么写进 `NOT_MIRRORED` 并给理由
   （`tests/unit/test_ci_local_mirror.py:38,62-64` 双向核查）。
5. `./test.sh --gates` **不接**覆盖率（保持 4 道静态门 ~10-20s 预算）。
6. 旁路 `SKIP_COVERAGE=1` + `SKIP_COVERAGE_REASON`，调 `_lib/bypass_audit.sh::audit_bypass_log`（`:48`）；
   另加 CI 反制 step（照 `test.yml:234-241` 对 `SKIP_UNEVALUATED_GATE` 的写法）。
7. 首次落账本时把 per-file 实测数字、CI 时长增幅（现全量 `--full --regression` 约 15min，见 `AGENTS.md`）
   写进本 improvement 的实施记录小节。

## Acceptance

- [ ] 跑完 `./test.sh --python` ⇒ `.rddf/state/coverage.json` 存在且可解析；工作树无残留未跟踪 `.coverage`
- [ ] **确定性**：同一 commit 连跑两次 `./test.sh --python` ⇒ 比较脚本读到的 per-file 数值完全相等
- [ ] **判别力（可复现 fixture）**：临时副本内把一个被测模块的一处分支改为不可达 ⇒ 该文件跌破下限 ⇒ 比较脚本 exit 1；该次 stdout 存档到本 improvement 的实施记录
- [ ] 账本每行都对应磁盘上存在的文件 ⇒ **孤儿行 ⇒ exit 1**；重构删除文件 ⇒ 同步删行（允许，与 `test.yml:220` 同向）
- [ ] 账本外的新文件：比较脚本按 `0 < 下限` 判定 ⇒ 该 change 必须补测试或新增一行并在实施记录登记；不得静默放行
- [ ] `coverage.json` 的 `files` 键中**同一物理文件不得出现两个键**（identity-merge shim 双键回归防护）；出现即脚本 exit 1
- [ ] `--unit` 单跑 ⇒ 采集但不比对（脚本被跳过，stderr 有说明），不产生假红
- [ ] `python3 -m pytest tests/unit/test_ci_local_mirror.py -q` 绿（新 step 已归入 `MIRRORED_COMMANDS` 或 `NOT_MIRRORED`）
- [ ] CI 里设了 `SKIP_COVERAGE` ⇒ 反制 step 红（形态照 `test.yml:234-241`）；本地带理由旁路 ⇒ `.rddf/state/.bypass-audit.jsonl` 多一行
- [ ] CI 时长增幅有实测数字记录在案，且未进入 `--gates` 路径

## Capabilities

- 新增「实现是否被 Python 测试触及」的可见性维度（**明确不含 bats/shell**），与 KNOWN_FAILURES / KNOWN_UNEVALUATED 并列成第三账本。
- 提供 **per-file 下限棘轮**形态（账本 + floor 比较），可与 `wire-gate-mechanism-transitions` 的
  「冻结基线 + 只拦新增」共用同一脚本约定，避免长出两套基线机制。

## Impact

- 触及：`requirements.txt`、`test.sh`、`.github/workflows/test.yml`、`.gitignore`、
  `tests/scripts/`（新增比较脚本 + 用例）、新文件 `tests/KNOWN_COVERAGE.txt`。
- 风险 1：CI 变慢 ⇒ 只在 unit+integration 采集，不进 bats 层。
- 风险 2：本仓有 11 个 accepted 失败（`tests/KNOWN_FAILURES.txt`）⇒ 失败用例会影响覆盖率数字，
  首次基线必须在**当前 KNOWN_FAILURES 状态下**采集，并在账本头注明采集条件。
- 风险 3：并行会话是本仓常态（见 `AGENTS.md` 抬 `BATS_TIMEOUT` 那段）⇒ `coverage.json` 覆盖写有竞争，
  缓解：写带 PID 的临时文件再原子改名（复用 `_lib/core/atomic_write`）。
- 顺序约束：与 `wire-gate-mechanism-transitions` 同改 `.github/workflows/test.yml`，
  与 `align-gate-at-archive`（`fix-verifier-ac-source-adr-gap`）都可能新增比较脚本
  ⇒ **三者不得并行分派**，且比较脚本只允许一份实现。
- **决策回填（2026-12-20）**：`ADR-0068` D6-④/Out Scope 已定「账本 + 只拦新增」为共用约定，
  且**禁止**把新家族（含本稿的覆盖率账本、`unmapped_verification`）塞进
  `docs/adr/.adr-shape-baseline.json` —— 冻结基线已把 163 项形态债永久化，新家族入基线即复制同一失败。
  故本稿账本文件落 `tests/KNOWN_COVERAGE.txt` 而非 shape 基线，且比较脚本须与 ADR-0068 的守卫共用一套形态。

## 实施记录

- **per-file 基线数字**（2026-12-22，当前 `KNOWN_FAILURES.txt` 状态下采集）：`tests/KNOWN_COVERAGE.txt`
  共 **310 行**（`_lib/**` + `skills/**`，floor 到 0.1 百分点；其中 20 行 floor 0.0）。
  采集口径 = `./test.sh --python`（unit + integration 合并、`--cov=_lib --cov=skills --cov-append`）。
- **两次运行一致性**：同 commit 连跑两次 `./test.sh --python` ⇒ `coverage.json` 的 310 个文件
  `percent_covered` 逐键完全相等（diff = 0）；两次均 `coverage baseline gate: 310 files OK`。
- **判别力 fixture stdout**（临时副本 `pkg/mod.py` 的 `else` 分支改为不可达，测试只覆盖 `x>0`）：
  ```
  ❌ coverage baseline gate failed:
    - below floor: pkg/mod.py (measured 75.0 < floor 100.0)
  FIXTURE_RC=1
  ```
- **CI 时长**（本地实测）：`pytest unit` 无覆盖率（quick，同机）**299s** → `--python` 含覆盖率
  **404~409s**（+~105-110s）；`pytest integration` **52s**；`--python` 整体 wall **7m38s / 7m41s**。
  CI 侧只给既有 unit / integration 两个 step 追加 coverage 参数（不新增 pytest 进程）+
  1 条比较 step（<1s）；`./test.sh --gates` 路径不接覆盖率（预算不变）。
- **回归修复**：`test_event_log.py::test_query_10k_events_within_cpu_budget` 在覆盖率插桩下
  CPU 时间 ~253ms > 250ms 原预算 ⇒ 仅在 `COVERAGE_FILE` 存在时把预算放宽到 1.0s（裸跑仍 0.25s）。
