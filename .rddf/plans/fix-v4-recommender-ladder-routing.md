# fix-v4-recommender-ladder-routing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use skill_use("execute") to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 `_lib/recommender.py::scan_state` 在 **v4 项目**里恢复四档可达性（`rdd-verifier` / `rdd-builder` / `rdd-planner` / `rdd-arch`）+ 空流水线兜底；`reason` 带信号标识；roadmap 路径按 v4 口径解析。当前 v4 分支在 `.planner-handoff.json` 存在时**直接短路**到 `rdd-builder`，第 3–10 级全部不可达，且推荐器**没有** `rdd-verifier` 档（与 `_lib/cli/__init__.py:148` 的注册描述矛盾）。

**Architecture:** 单文件阶梯重排（`_lib/recommender.py`，ADR-0062 的单一实现）＋ 一个面板路径修正（`_lib/cli/guide_cmd.py`）。**不新增产品模块** —— 终态判定**复用**既有 `_lib/dashboard/improvement_status.py::classify_improvement_status` 与 `_lib/state_reader.py::read_improvement_entries`；roadmap 路径**复用** `_lib/core/rddf_paths.py::resolve`；verifier 队列**复用** `_lib/verifier/discovery.py::discover_eligible`。

**Tech Stack:** Python 3.11+ stdlib only。无新依赖。

**Boundary contract (ADR-0062 / ADR-0025):**
- 决策阶梯**只**在 `_lib/recommender.py::scan_state` 一处实现（不得新增第二处）；
- 不改 ADR-0062 的决策内容（只补档位与触发条件）；
- 不动 `rddf monitor` / `rddf dashboard`（属 change `fix-v4-phase-status-handoff-read`）；
- 不动 handoff 写入侧（属 change `fix-planner-handoff-objective-drift`）。

**Plan verification:**
- TDD: 每个 Task 先写失败测试 → 跑（红）→ 实现 → 跑（绿）；
- 变异验证（AC-2 / AC-4）：改回短路 ⇒ pending fixture 必红；改回根路径 roadmap ⇒ AC-5 必红；留证写入 `.rddf/reviews/fix-v4-recommender-ladder-routing-verify.md`；
- 收口：`python3 -m pytest tests/unit/ -q` 绿 + `./test.sh --gates` 绿；
- 语料快照：本批 4 个 change 由**最后归档的那个**统一刷新（本 change 不单独刷新；若本 change 最后一个归档则刷新）。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/recommender.py` | 阶梯重排：v4 分支按四档 + 兜底排列；新增 `_pending_proposals` / `_approved_slugs` / `_approved_without_change` / `_roadmap_file` / `_verifier_pending` 内部 helper；`reason` 带信号标识 |
| `_lib/cli/guide_cmd.py` | 状态面板的 roadmap 行改显示**实际解析路径**（不再硬编码 `<root>/roadmap.md`） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_recommender.py` | 四档行为 fixture（tmp 项目）、可达性变异、路径回退链、空流水线兜底、fail-open 边界、worktree cwd 口径、`reason` 信号标识断言 |
| `tests/unit/test_cli_guide.py` | `rddf guide` 面板 roadmap 行显示实际解析路径（含 `.rddf/roadmap.md` 且不含 `❌ 缺失`） |

### Documentation / Verification

| File | Responsibility |
|---|---|
| `.rddf/reviews/fix-v4-recommender-ladder-routing-verify.md` | 验收报告：AC 逐条工具证据 + 变异验证记录（命令 / 前后输出 / 可复现步骤） |

---

### Task 1: 待审 / 已批准 / 待建 change 集合派生（复用既有读取器与分类器）

**Files:**
- `_lib/recommender.py`
- `tests/unit/test_recommender.py`

- [ ] **Step 1: Write the failing test** — 在 `tests/unit/test_recommender.py` 新增 tmp-project fixture 测试：
  - `_pending_proposals(root)`：improvement 状态为 `待审查`（不在已批准表）⇒ 计入；
    `已推迟` ⇒ **不计入**（deferred 不是下一步）；`已批准`（在已批准表）⇒ 不计入；
    `已完成并归档… · 原记录：待审查` / `已实施**` / `已落地` / `已拆分并全部交付` / `已取代` / `已合并` / `已拒绝` / `已作废` ⇒ 全部 `is_terminal=True` ⇒ 不计入；
  - `_approved_without_change(root)`：已批准表含 slug `fix-x` 且 `openspec/changes/fix-x` 不存在 ⇒ 计入；存在 ⇒ 不计入；
  - `_roadmap_file(root)`：`.rddf/roadmap.md` 存在 ⇒ 返回它；仅 `arch-handoff.roadmap_path` 存在 ⇒ 返回它；仅 `<root>/roadmap.md` 存在 ⇒ 返回它；都不存在 ⇒ `None`。
- [ ] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_recommender.py -q -k "pending or approved_without or roadmap_file"` ⇒ 预期 `AttributeError` / `ImportError`（helper 未实现）→ 红。
- [ ] **Step 3: Write minimal implementation** — `_lib/recommender.py` 新增（**复用**既有实现，不写新词表）：
  - `from _lib.state_reader import read_improvement_entries` + `from _lib.dashboard.improvement_status import classify_improvement_status`；
  - `_approved_slugs(project_root) -> set[str]`（`rddf_paths.approved_file` + 既有正则，见 `:270-276`）；
  - `_pending_proposals(project_root) -> list[str]`：`classify_improvement_status(entry["status"])` ⇒ `is_terminal == False` **且** `label != "已推迟"` **且** name `not in _approved_slugs`；
  - `_approved_without_change(project_root) -> list[str]`：approved slugs 中 `openspec/changes/<slug>`（非 archive）**不存在**者；
  - `_roadmap_file(project_root) -> Optional[str]`：`rddf_paths.resolve(project_root, "roadmap.md")` → `arch-handoff.roadmap_path` → `<root>/roadmap.md` → `None`（**保留 arch-handoff 信号**，不得淘汰）。
- [ ] **Step 4: Run test to verify it passes** — 同一命令 ⇒ 全绿。
- [ ] **Step 5: Defer commit** — 不逐 Task 提交；P2 完成后聚合 commit。

---

### Task 2: 阶梯重排（四档 + 兜底）+ reason 信号标识

**Files:**
- `_lib/recommender.py`
- `tests/unit/test_recommender.py`

- [ ] **Step 1: Write the failing test** — 四档行为 fixture + 兜底 + reason 断言：
  - `rdd-verifier`：tmp 项目含 `openspec/changes/x/tasks.md` 全勾 + `proposal.md` ⇒ `scan_state` 返回 `("rdd-verifier", reason, _)` 且 `reason` 含 change 名 `x`（`discover_eligible` 口径：**不看 verdict cache** —— 已验收未归档仍推荐，测试写死该期望）；
  - `rdd-builder`：① v4 handoff `awaiting_builder: ["a"]` ⇒ `("rdd-builder", reason)` 且 `reason` 含 `a`；② 已批准表含 `fix-x` 且 `openspec/changes/fix-x` 不存在 ⇒ `rdd-builder` 且 `reason` 含「已批准待建 change」；③ worktree 存在且任务未完成 ⇒ `rdd-builder`；
  - `rdd-planner`：v4 handoff + 1 份 `待审查` improvement（不在已批准表）⇒ `("rdd-planner", reason)` 且 `reason` 含「未审查提案」与份数；
  - `rdd-arch`：三个 roadmap 路径都不存在 ⇒ `("rdd-arch", ...)`；
  - **兜底（AC-4b）**：四档信号全无 ⇒ `("rdd-planner", reason)` 且 `reason` 含「无待验收」/「无待执行」/「无待审提案」；
  - 优先级冲突：verifier 信号与 builder 信号同时存在 ⇒ 取 `rdd-verifier`。
- [ ] **Step 2: Run test to verify it fails** — `python3 -m pytest tests/unit/test_recommender.py -q -k "v4_ladder or fallback or signal"` ⇒ 红（v4 分支仍短路到 rdd-builder）。
- [ ] **Step 3: Write minimal implementation** — 重写 `scan_state` 的 v4 分支（`_lib/recommender.py:212-230`）：
  - 依次：`_verifier_pending(root)`（`from _lib.verifier.discovery import discover_eligible`）→
    `awaiting_builder` / `_approved_without_change` / 现有 worktree 三级（`:232-247`）→
    `_pending_proposals` → `_roadmap_file is None` → 兜底 `("rdd-planner", "无待验收、无待执行、无待审提案 ⇒ 回到 planner 起草下一批", "high")`；
  - 每档 `reason` 含信号标识（change 名 / 条数 / worktree 路径 / 「已批准待建 change: <slug>」）；
  - 保留 v3 分支与 `:168-193`（corrupt handoff ⇒ rdd-planner）**原样不动**。
- [ ] **Step 4: Run test to verify it passes** — 全绿；并跑 `python3 -m pytest tests/unit/test_recommender.py tests/unit/test_stage_consumers_agreement.py -q` 确认「单一阶梯」结构断言仍绿。
- [ ] **Step 5: Defer commit**。

---

### Task 3: roadmap 路径解析接入 + guide 面板显示实际路径

**Files:**
- `_lib/recommender.py`
- `_lib/cli/guide_cmd.py`
- `tests/unit/test_cli_guide.py`
- `tests/unit/test_recommender.py`

- [ ] **Step 1: Write the failing test** —
  - `test_cli_guide.py`：本仓 `rddf guide` 输出含 `.rddf/roadmap.md` 且**不含** `❌ 缺失`；
  - `test_recommender.py`：`_roadmap_file` 三种回退路径顺序（已在 Task 1 覆盖）＋「`.rddf/roadmap.md` 存在 ⇒ 不得返回 `rdd-arch`」。
- [ ] **Step 2: Run test to verify it fails** — 红（面板仍查 `<root>/roadmap.md`）。
- [ ] **Step 3: Write minimal implementation** —
  - `_lib/cli/guide_cmd.py:64-68`：roadmap 行改为调用 `from _lib.recommender import _roadmap_file`（**同一解析**，不复制逻辑）并显示**实际解析到的相对路径** + 存在与否；`arch-handoff.roadmap_path` 回退同步生效；
  - `recommender.py` 第 7 级（`:249-255`）改为调用 `_roadmap_file`。
- [ ] **Step 4: Run test to verify it passes** — `python3 -m pytest tests/unit/test_cli_guide.py tests/unit/test_recommender.py -q` 全绿。
- [ ] **Step 5: Defer commit**。

---

### Task 4: 边界与 fail-open（不抛栈 + worktree cwd 口径）

**Files:**
- `_lib/recommender.py`
- `tests/unit/test_recommender.py`

- [ ] **Step 1: Write the failing test** — 边界 fixture：
  - 无 `.rddf/improvements/` 目录 ⇒ `scan_state` 不抛栈；
  - `improvement-approved.md` 缺失 / 不可读 ⇒ 不抛栈且返回值写死（`pending` 不再因 `approved=set()` 而恒真 → 断言具体返回值）；
  - `git` 不可用（monkeypatch `subprocess.run` 抛 `FileNotFoundError`）⇒ `openspec_worktrees` 返回 `[]`、整体不抛栈；
  - linked worktree cwd：state 根解析到**主仓**（`.planner-handoff.json` 在主仓）⇒ 不因 cwd 变化误判「无 handoff」；
  - 终态词表复用断言：`TERMINAL_MARKERS` 元组在 `_lib/` 内**只有一处定义**；`_lib/improvement_status.py` **不存在**。
- [ ] **Step 2: Run test to verify it fails** — 红（当前 `approved` 缺失时 `pending=True` 恒真）。
- [ ] **Step 3: Write minimal implementation** — 按测试钉死的返回值收口 fail-open 行为（文件缺失 ⇒ 视为「无待审提案」，不因空集合把 `pending` 拉成真）；worktree cwd 口径用 `rddf_paths` / 现有 state 根解析（不新造解析）。
- [ ] **Step 4: Run test to verify it passes** — 全绿。
- [ ] **Step 5: Defer commit**。

---

### Task 5: 变异验证留证 + 收口门

**Files:**
- `.rddf/reviews/fix-v4-recommender-ladder-routing-verify.md`
- `tests/unit/test_recommender.py`

- [ ] **Step 1: Write the failing test** — 变异可复现性：写出两次变异的前后对比（记录型，不改产品代码）：
  - 变异 A：把 v4 分支改回「planner-handoff 存在即 return rdd-builder」⇒ AC-2 fixture 必红；
  - 变异 B：把 `_roadmap_file` 的 `rddf_paths.resolve` 改回 `"roadmap.md"` 直接拼 ⇒ AC-5 必红。
- [ ] **Step 2: Run test to verify it fails** — 逐次跑对应 fixture，记录**红**输出（证明守卫有判别力）。
- [ ] **Step 3: Write minimal implementation** — 恢复实现（撤销两次变异），把命令 / 前后输出 / 可复现步骤写入 `.rddf/reviews/fix-v4-recommender-ladder-routing-verify.md`；跑 `./test.sh --gates` 确认全绿。
- [ ] **Step 4: Run test to verify it passes** — `python3 -m pytest tests/unit/test_recommender.py tests/unit/test_cli_guide.py -q` 全绿 + `./test.sh --gates` ALL PASSED。
- [ ] **Step 5: Defer commit** — 本 change 的 commit 由 P2 聚合；语料快照由本批**最后归档**的 change 统一刷新。
