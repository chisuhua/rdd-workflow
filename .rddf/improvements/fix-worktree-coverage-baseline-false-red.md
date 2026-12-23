---
优先级: P2
priority: P2
来源: "2026-12-22 两个 change（fix-hook-provider-verdict-completeness / ac-verdict-cache-schema-v3-drift）在 worktree 模式跑 ./test.sh --full --regression 时 coverage baseline gate 必红"
阶段: phase-2
分类: quality-gate
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-23 归档） · 原记录：已批准（2026-12-22 · planner 审查通过 + 修订（metis 1 轮全采纳：判据复用 _is_in_worktree / 删 .rddf/state 缺失判据 / fail-closed + CI 不跳过 / 夹具规格 / 候选表补 E·F / 文档 AC / 不写 bypass-audit 改 stderr 提示）· metis 真审查 1 轮）"
生成时间: 2026-12-23
主题: 阶段步骤化执行
依赖: ADR-0024（执行模式判定）, ADR-0033（子模块短路）；先落 fix-coverage-file-env-export-lost
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# fix-worktree-coverage-baseline-false-red

**主题**: 阶段步骤化执行

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 2 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M-1 `.rddf/state` 缺失作判据不成立（门执行时它必存在——`test.sh` 已 `mkdir -p` + pytest 写出 `coverage.json`），且会把「报告缺失 ⇒ exit 1」变成静默通过 | **采纳**：删掉该判据；判据改用既有 `_lib/cli/__main__.py::_is_in_worktree` 口径（含子模块短路），抽纯函数并单测 |
| M-2 三套 worktree 判据并存 + `_lib/worktree_paths.py` 无 worktree 判定 | **采纳**：单一判据 = `_is_in_worktree`（`--git-common-dir` vs `--git-dir` + `--show-superproject-working-tree` 短路）；不引用 `worktree_paths.py` 作判据 |
| M-3 缺 fail-closed / CI 不跳过 AC | **采纳**：AC-2 补「主仓缺 `coverage.json` 仍 exit 1」「子模块/无 git/判据异常 ⇒ 按主仓严格」「`$CI` 存在时即使 worktree 也严格」 |
| M-4 夹具不代表真实失败场景 | **采纳**：AC-4 夹具 = 真 `git worktree add` + `.rddf/state/coverage.json` 含 below-floor 行；纯单测夹具用 monkeypatch 判据 |
| M-5 Why 因果未证（11 files below floor 只归因一个 skip） | **采纳**：改为「worktree 相对主仓多出一组环境依赖 skip（至少 `test_planner_feedback_kind_checks.py:420`、`test_planner_feedback_schema.py:84-89`）」+ 列出实测 11 文件清单 |
| M-6 自动 skip 无审计 / 与 bypass-audit 治理关系 | **部分采纳**：**不写** `.bypass-audit.jsonl`（常态模式，写会触发月度阈值噪声；`SPECIFIC_THRESH` 默认 10/月）；改为 **stderr 可见提示** + AGENTS.md 文档 + 单测断言提示 token |
| M-7 候选表缺 (E) bash 侧走 `--single-step` 与 (F) worktree 建时快照拷贝 | **采纳**：两方案入表并给拒绝理由 |
| M-8 AGENTS.md 文档漂移 | **采纳**：AC-5 补「AGENTS.md『Archive 前全量回归门』段加一句 worktree advisory 口径」 |
| M-9 与提案 1 依赖（验证需绿的全量门） | **采纳**：`依赖` 写明先落 `fix-coverage-file-env-export-lost`（或同 change） |
| M-10 「rdd-builder P2 默认 mode=worktree」措辞不准 | **采纳**：改为「worktree 是常见模式（阈值/冲突判定，`_lib/builder_deps.py:43-75`）」 |

## Why

`add-test-coverage-baseline-gate`（`da43f8ad`，2026-12-22 归档）新增的 per-file 覆盖率下限门
（`tests/scripts/check_coverage_baseline.py` + `tests/KNOWN_COVERAGE.txt`）在 **linked worktree** 下恒红：

- worktree 是 rdd-builder P2 的常见执行模式（`.rddf/wt/<change>/`，阈值/冲突判定见 `_lib/builder_deps.py:43-75`）；
  `./test.sh --full --regression` 在 worktree 里跑 `pytest tests/unit/` ⇒ `.rddf/state/` 被 gitignore（`.gitignore:10`）、
  不随 worktree 走 ⇒ 一组依赖真实仓库状态的测试被 skip（至少
  `tests/unit/test_planner_feedback_kind_checks.py:414-423`（`.planner-state.json` 缺失）、
  `tests/unit/test_planner_feedback_schema.py:84-89`（`.planner-feedback.json` 缺失））
  ⇒ 覆盖度无法与账本下限对齐。
- 实测（2026-12-22，两个 change worktree 各自跑 `./test.sh --full --regression`）：
  `coverage baseline gate failed: 11 files below floor`：
  `_lib/loop/detectors.py 77.2<78.0`、`_lib/planner_feedback.py 88.7<95.1`、`_lib/populate_lib.py 16.5<16.6`、
  `skills/rdd-doctor/scripts/checks/layout_check.py 92.4<93.9`、`objective_lifecycle_check.py 69.4<72.2`、
  `planner_feedback_check.py 88.0<90.6`、`proposal_section_check.py 81.2<87.5`、
  `roadmap_feature_check.py 91.9<92.4`、`roadmap_meta_check.py 88.0<90.0`、
  `state_schema_check.py 61.2<74.1`、`tasks_checkbox_check.py 92.6<95.1`；
  而**主仓**跑 `python3 tests/scripts/check_coverage_baseline.py` ⇒ `✅ 310 files OK`。
- 后果：AGENTS.md 强制的「archive 前全量回归门」在 worktree 模式下**永不可能绿**
  ⇒ 逼人无视红或 `SKIP_COVERAGE=1` 旁路，门的意义被侵蚀。

## What Changes

**In Scope**:

- 在 `tests/scripts/check_coverage_baseline.py` 增加「linked worktree ⇒ 不比对（advisory）」分支：
  - 判据 = 与 `_lib/cli/__main__.py:133::_is_in_worktree` **同口径**（`--git-common-dir` vs `--git-dir` 不等，
    且 `--show-superproject-working-tree` 非空 ⇒ 子模块 ⇒ 按主仓严格）；抽成纯函数（可注入 monkeypatch）；
  - 命中 worktree 且 `$CI` 未设 ⇒ stderr 打印固定提示 token + exit 0（不静默）；
  - 其余一切情况（主仓 / 子模块 / git 不可用 / 判据异常 / `$CI` 设）⇒ 维持严格判定（fail-closed）。
- 补守卫测试（真 `git worktree add` 夹具 + monkeypatch 判据夹具）。
- 文档：AGENTS.md「Archive 前全量回归门（MANDATORY）」段加一句 worktree advisory 口径。

**Out of Scope**:

- 不改 `KNOWN_COVERAGE.txt` 的下限值（不靠降阈值消红）；
- 不改 `test_planner_feedback_kind_checks.py` / `test_planner_feedback_schema.py` 的 skip 条件；
- 不改 CI 的 coverage step（CI 在主仓跑，不受影响）；
- 不写 `.bypass-audit.jsonl`（见候选方案表 (A) 说明）；
- 不修 `COVERAGE_FILE` 导出丢失（另案：`fix-coverage-file-env-export-lost`）。

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **(A) worktree 下 coverage gate 降为 advisory（有 stderr 提示、不失败）** | `check_coverage_baseline.py` 检测 linked worktree（`_is_in_worktree` 口径）⇒ stderr 提示 + exit 0；主仓/CI 仍严格 | **推荐**：worktree 的覆盖率口径本就与主仓不同（skip 集不同），主仓/CI 仍严格；改动小、不发明第二套账本 |
| (B) 让 repo-level 测试在 worktree 里读主仓 state（canonical root） | 改 skip 条件读 `git-common-dir` 父目录的 `.rddf/state` | 拒绝：共享可变状态有竞态/污染风险，且未来每个 repo-level 测试都要单独处理 |
| (C) 给 worktree 单独一套账本下限 | 新增 worktree 版 `KNOWN_COVERAGE` | 拒绝：两套账本要同步，复杂度高 |
| (D) 不改（每次 worktree 全量回归都红，靠人工判断） | — | 拒绝：门形同虚设，逼出旁路 |
| (E) bash 侧判定：`test.sh::run_coverage_gate` 在 worktree 调 `check_coverage_baseline.py --single-step` | 判据留在 `_lib/worktree.sh::main_repo_root` 真源，Python 脚本无需新逻辑 | 拒绝（可接受但次优）：直接调用 `check_coverage_baseline.py` 仍红；`--single-step` 文案是「单步运行」语义而非「worktree advisory」，误读风险 |
| (F) worktree 建立时把 `.rddf/state` 必要文件只读快照拷贝（排除 `*.lock`） | 保留 worktree 内严格门 | 拒绝：快照会陈旧（假红/假绿），增加 P2 装配面；属另一层复杂度 |

**推荐 (A)**。

关于「是否写 `.bypass-audit.jsonl`」：**不写**。理由：它是人工 `SKIP_*` 旁路的台账
（`_lib/bypass_audit.sh` 头部说明；`skills/rdd-doctor/scripts/checks/bypass_audit_check.py:36-49`
默认阈值 10/月），worktree 自动 advisory 是常态模式，写进去会按次数触发月度阈值告警噪声。
改用 stderr 可见提示 + 文档 + 单测断言提示 token。

### 具体动作

1. `tests/scripts/check_coverage_baseline.py`：
   - 抽纯函数 `_is_linked_worktree(root: Path) -> bool`（或等价名）：用 `git rev-parse --show-superproject-working-tree`
     （非空 ⇒ False，子模块按主仓严格）+ `--git-common-dir` vs `--git-dir` 比较；git 不可用/异常 ⇒ False（strict）；
   - 入口处：`if _is_linked_worktree(ROOT) and not os.environ.get("CI"):` ⇒ stderr 打印
     `⚠️ coverage baseline gate: linked worktree — ratchet not verified here (run ./test.sh --python in the main repo)` + exit 0；
   - 其余路径行为不变（含 `--single-step`、缺 `coverage.json` 的 exit 1、below floor 的 exit 1）。
2. `tests/unit/test_coverage_baseline_gate.py` 增用例：
   - monkeypatch 判据为 True + `CI` 未设 ⇒ exit 0 + stderr 含提示 token（fixture 带 below-floor 的 coverage.json）；
   - monkeypatch 判据为 True + `CI=1` ⇒ 仍按账本 exit 1；
   - 判据为 False（主仓）⇒ 行为不变（below floor ⇒ exit 1；缺 `coverage.json` ⇒ exit 1）；
   - 真 `git worktree add` 集成用例（`tmp_path` 里 init 主仓 + `git worktree add`，写入 below-floor coverage.json）⇒ exit 0。
3. `AGENTS.md`「Archive 前全量回归门（MANDATORY）」段补一句：
   「worktree 模式下 `coverage baseline gate` 为 advisory（棘轮由主仓 / CI 验证）」。

## Acceptance

- [ ] **AC-1（worktree 不假红）**：真 `git worktree add` 夹具（worktree 内 `.rddf/state/coverage.json` 含 below-floor 行，`CI` 未设）跑 `python3 tests/scripts/check_coverage_baseline.py` ⇒ exit 0 且 stderr 含提示 token（`linked worktree` + `ratchet not verified here`）；`./test.sh --full --regression` 的 coverage step 不再报 below floor
- [ ] **AC-2（fail-closed / 主仓与 CI 仍严格）**：① 主仓夹具（判据 False）below-floor ⇒ exit 1；② 主仓缺 `coverage.json` ⇒ 仍 exit 1；③ `CI=1` 即使判据 True ⇒ 仍按账本判定（below-floor ⇒ exit 1）；④ git 不可用/判据异常 ⇒ 按主仓严格
- [ ] **AC-3（不靠降阈值）**：`tests/KNOWN_COVERAGE.txt` 未改（`git diff` 0 行）
- [ ] **AC-4（守卫测试）**：新增单测覆盖「判据 True + CI 未设 ⇒ exit 0 + 提示 token」「判据 True + CI=1 ⇒ exit 1」「判据 False ⇒ 原行为」「真 worktree 夹具 ⇒ exit 0」；删掉 advisory 分支该测试必红
- [ ] **AC-5（文档同步）**：AGENTS.md「Archive 前全量回归门（MANDATORY）」段含 worktree advisory 一句（与实现一致）
- [ ] **AC-6（门）**：`python3 -m pytest tests/unit/test_coverage_baseline_gate.py -q`、`./test.sh --gates` 全绿；改本 improvement 正文须同 commit 刷新语料快照（先 `git add` 再 `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py`，`python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q` 绿）

## Capabilities

- **MUST**：linked worktree 且 `CI` 未设时，coverage baseline gate 不因 repo-level 测试 skip 报 below floor；stderr 提示可见、不静默。
- **MUST**：主仓 / CI / 子模块 / git 不可用 / 判据异常下，严格判定不变（`KNOWN_COVERAGE.txt` 下限不改）。
- **MUST NOT**：不得用 `SKIP_COVERAGE=1` 静默旁路替代；不得把 `.rddf/state` 缺失当作 worktree 判据。

## Impact

- 触及：`tests/scripts/check_coverage_baseline.py`、`tests/unit/test_coverage_baseline_gate.py`、`AGENTS.md`（一句）。
- 不受影响：`KNOWN_COVERAGE.txt`、CI workflow、`test.sh` 的 coverage 采集参数、`test_planner_feedback_kind_checks.py` / `test_planner_feedback_schema.py`。
- 风险：低；判据须与 `_lib/cli/__main__.py::_is_in_worktree` 同口径（子模块短路 ADR-0033）。
- 关联：需先落 `fix-coverage-file-env-export-lost`（或同 change 落地），否则 worktree `--full` 仍会因 `test_event_log` 红。
- 回滚：单文件 revert。
