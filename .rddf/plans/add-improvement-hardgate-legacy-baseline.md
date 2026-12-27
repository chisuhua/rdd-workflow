# add-improvement-hardgate-legacy-baseline Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 给 brainstorm HARD-GATE 增加**存量基线**（默认不追溯）+ **真棘轮**（`--refresh` 增长须 `--accept-new-entries <N>`）+ **活跃池例外**（已批准未实施/待审稿不得享豁免）+ 门禁组合指纹（改门禁/合约/主题清单 ⇒ `stale_baseline`）。

**Architecture:** 新增 `_lib/improvement_hard_gate_baseline.py`（`check()` + `refresh()` + CLI `python3 -m _lib.improvement_hard_gate_baseline`）；基线文件 `.rddf/config/improvement-hard-gate-baseline.json`（tracked，只存规范化 sha256 + 元数据）；活跃池复用 `_lib/dashboard.collect_pending()`；`--refresh` 为唯一写入口，原子写复用 `_lib/core/atomic_write.py`；门禁调用显式传 `--project-root <project_root>`。

**Tech Stack:** Python 3.12 stdlib（hashlib/json/subprocess/argparse/re/pathlib）、bash gate、bats/pytest。

---

## File Structure

| File | Responsibility |
|---|---|
| `_lib/improvement_hard_gate_baseline.py`（新增） | `check()` / `refresh()` / 判定分类 / 指纹 / 规范化 sha256 / CLI |
| `.rddf/config/improvement-hard-gate-baseline.json`（新增） | 基线（git tracked）：`schema_version` / `confirmed_at` / `gate_script` / `gate_fingerprint` / `counts` / `entries` |
| `tests/unit/test_improvement_hard_gate_baseline.py`（新增） | 合成夹具覆盖六判定值 + `stale_entry` + 活跃池 + refresh 棘轮 + 指纹 + 规范化 + CLI exit 码 |
| `skills/add-improve/SKILL.md` | 存量基线 / 棘轮 / 活跃池例外 说明 |
| `skills/rdd-workflow-brainstorm/SKILL.md` | 同步口径 |

---

### Task 1: 模块骨架 + 六判定值 + `check()`

- [x] **Step 1: Write the failing test** — 合成夹具（临时项目根 + 小 gate 脚本）：`exempt`（基线内 + sha 一致 → gate 不被调用）/ `pass` / `new_failure` / `modified_failure` / `active_failure`（活跃池稿在基线内亦不豁免）/ `stale_baseline`（门禁指纹变）/ `stale_entry`（提示级不计失败）。
- [x] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_improvement_hard_gate_baseline.py -q`
- [x] **Step 3: Write minimal implementation**
  - `check(project_root, baseline_path=None, gate_script=None) -> dict`
  - 判定：活跃池（`collect_pending`：`suggestions` 排除 `status == 已推迟` ∪ `approved_proposals` 的 `section == approved`）内且 gate fail ⇒ `active_failure`；否则基线内且 sha 一致 ⇒ `exempt`（**不重跑 gate**）；gate fail 且基线内 sha 不同 ⇒ `modified_failure`；gate fail 且不在基线 ⇒ `new_failure`；gate pass ⇒ `pass`；基线有而现存无 ⇒ `stale_entry`；`gate_fingerprint` 不一致 ⇒ `stale_baseline`。
  - 规范化 sha256：剔除 `^\s*状态\s*:.*$` 行。
- [x] **Step 4: Run test to verify it passes**
- [x] **Step 5: Defer commit**

### Task 2: 门禁指纹 + 错误路径（exit 2）

- [x] **Step 1: Write the failing test** — 改 gate 脚本 / 合约模块 / roadmap 主题 ⇒ `stale_baseline` True；缺基线 / 损坏 JSON / 无 roadmap 主题 / gate 缺失不可执行 ⇒ 异常 + CLI exit 2。
- [x] **Step 2–4:** 实现 `gate_fingerprint` 组合 hash + `BaselineError` / `GateEnvError` 映射 exit 2。
- [x] **Step 5: Defer commit**

### Task 3: `--refresh` 真棘轮（唯一写入口）

- [x] **Step 1: Write the failing test** — 默认模式不写盘（字节不变）；增长时无 `--accept-new-entries` 或 N≠新增数 ⇒ exit 1 + 基线字节不变 + 打印新增名单；N 正确 ⇒ 写入 + 输出新增/移除名单。
- [x] **Step 2–4:** 实现 `refresh()`（原子写 `atomic_write_json`；只写基线文件；不触碰 `.rddf/improvements/*.md`）。
- [x] **Step 5: Defer commit**

### Task 4: CLI（exit 0/1/2 + `--json` sort_keys）

- [x] **Step 1: Write the failing test** — CLI 违规 exit 1 且点名文件与类别；env/IO/baseline 损坏 exit 2；`--json` 可 `json.loads` 且 `sort_keys=True`；同输入两次逐字节一致。
- [x] **Step 2–4:** 实现 `argparse` CLI + `python3 -m _lib.improvement_hard_gate_baseline`。
- [x] **Step 5: Defer commit**

### Task 5: 活跃池例外（AC-6）

- [x] **Step 1: Write the failing test** — 待审稿被批准、移出 suggestions 表后仍在活跃池（`approved_proposals` section==approved 命中）⇒ 不得落回 exempt；`已推迟` 稿不在活跃池。
- [x] **Step 2–4:** 复用 `_lib/dashboard.collect_pending(project_root)` 计算活跃池并加入断言。
- [x] **Step 5: Defer commit**

### Task 6: 真实仓基线生成 + 跟踪

- [x] **Step 1:** `--refresh --accept-new-entries <N>` 生成基线（N = 当前 fail 集合大小，因为基线初建）并 `git add .rddf/config/improvement-hard-gate-baseline.json`。
- [x] **Step 2:** 真实仓 `check(ROOT)` ⇒ `new_failure == []` / `modified_failure == []` / `stale_baseline is False`；`active_failure` 仅列真实不过门禁的活跃池稿（AC-3 修订口径，见 improvement AC-3）。
- [x] **Step 3:** 断言 `git ls-files` 命中基线文件（AC-1）。
- [x] **Step 4:** `entries` 键集合 == 实跑 gate 的 fail 集合（逐份比对测试）。
- [x] **Step 5: Defer commit**

### Task 7: 文档同步（AC-10）

- [x] **Step 1:** `skills/add-improve/SKILL.md` 与 `skills/rdd-workflow-brainstorm/SKILL.md` 各加一条：历史存量默认不追溯；改动即须过门禁；新增失败只在显式 `--accept-new-entries` 并留 PR diff 时才允许纳入基线；`--refresh` 为显式动作。
- [x] **Step 2:** 断言文案可 grep。
- [x] **Step 3: Defer commit**

### Task 8: 收口门（AC-11 / AC-13 / AC-14）

- [x] **Step 1:** `git diff --name-status <base>...HEAD -- .rddf/improvements` ⇒ 无既有稿 M/D（本提案自身除外）。
- [x] **Step 2:** `python3 -m pytest tests/unit/test_improvement_hard_gate_baseline.py -q` 绿；`./test.sh --gates` 绿；全量回归 `./test.sh --full --regression`。
- [x] **Step 3:** 验收报告 `.rddf/reviews/add-improvement-hardgate-legacy-baseline-verify.md` 逐条 AC 工具证据。
- [x] **Step 4: Defer commit**

---

## Acceptance 覆盖对照

| AC | Task |
|---|---|
| AC-1 基线文件存在/跟踪 + 字段 + entries == fail 集合 | Task 6 |
| AC-2 `_lib/improvement_hard_gate_baseline.py::check()` 单测直调 | Task 1 |
| AC-3 六判定值齐备 + 真实仓无违规 | Task 1 + Task 6 |
| AC-4 CLI 退出码 0/1/2 + 点名 + `--json` sort_keys | Task 4 |
| AC-5 合成夹具六判定值 + stale_entry | Task 1 |
| AC-6 活跃池复用 collect_pending + 批准稿不落 exempt | Task 5 |
| AC-7 `--refresh` 唯一写入口 + 棘轮 + 不写 improvements | Task 3 |
| AC-8 门禁指纹组合 hash ⇒ stale_baseline exit 1 | Task 2 |
| AC-9 规范化 sha256 不因 `状态:` 行变化 | Task 1 |
| AC-10 文档同步（两份 SKILL.md） | Task 7 |
| AC-11 零改写 `.rddf/improvements` | Task 8 |
| AC-12 边界 exit 2 | Task 2 |
| AC-13 依赖顺序（在 change 4 之后实施） | — |
| AC-14 门（单测/--gates/快照） | Task 8 |
