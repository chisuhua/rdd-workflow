# fix-archive-gate-role-switch-guidance Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `_lib/archive.sh::archive_gate_check` 的 no-valid-verdict-cache 分支提示改为本仓真实可执行下一步（带 change 名的 `rddf rdd-verify <name>` + 真实 SKILL 节名），保留既有 3 条出路，不引 opencode 角色层假命令。

**Architecture:** 仅改 1 处 echo 文案（`_lib/archive.sh` 约 `:979-983`）+ 新增针对该提示的回归测试；因改动 `_lib/archive.sh`，同步重拍 rdd-quick 隔离锁 `LOCKED_ARCHIVE_SH`（先例多次）。

**Tech Stack:** bash 4+ + bats

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/archive.sh` | `archive_gate_check` no-valid-verdict-cache 分支提示文案（带 change 名 / 真实节名 / 1 行下一步 / 保留 3 出路） |

### Tests

| File | Responsibility |
|---|---|
| `tests/integration/test_archive_gate_no_cache_hint.bats`（新） | AC-1..AC-4：带 change 名命令、真实节名、3 出路保留、无 role-switch、双 gate root |
| `tests/integration/test_rdd_quick_isolation.bats` | 重拍 `LOCKED_ARCHIVE_SH`（仅文案改动，门逻辑未动） |

---

### Task 1: 提示文案修改 + 回归测试（AC-1 / AC-2 / AC-3 / AC-4）

**Files:**
- Modify: `_lib/archive.sh:978-985`
- Create: `tests/integration/test_archive_gate_no_cache_hint.bats`

- [x] **Step 1: Write the failing test**

新建 bats：在临时项目（无 verdict cache）分别走 tracked=false / tracked=true 两条 gate root 路径调 `archive_gate_check <change> <root>`；断言输出含 `rddf rdd-verify <change>`（带 change 名）、真实节名 `## LLM Verification Protocol (v2.0 新增 — 核心)`、verdict cache 路径、`SKIP_RDD_VERIFIER=yes` + `RDDF_VERIFIER_BYPASS_REASON`（3 出路保留），且不含 `role-switch`；rc=1。

- [x] **Step 2: Run test to verify it fails**

`bats tests/integration/test_archive_gate_no_cache_hint.bats` ⇒ 预期 RED（当前提示无 change 名 / 节名旧）。

- [x] **Step 3: Write minimal implementation**

改 `_lib/archive.sh` 的 no-valid-verdict-cache 分支 4 行 echo：`rddf rdd-verify $change_name`、真实节名、保留 `.ac-verdict-<name>.json` 与 `SKIP_RDD_VERIFIER` 行。

- [x] **Step 4: Run test to verify it passes**

`bats tests/integration/test_archive_gate_no_cache_hint.bats` ⇒ GREEN；相关既有 archive gate bats 全绿。

- [x] **Step 5: Defer commit**

P2 聚合提交。

---

### Task 2: rdd-quick 隔离锁重拍 + 门（AC-4 / AC-5）

**Files:**
- Modify: `tests/integration/test_rdd_quick_isolation.bats`

- [x] **Step 1: Write the failing test**

已有 `rdd-quick: _lib/archive.sh sha256 unchanged` 会因 `_lib/archive.sh` 改动变红（先跑确认 RED）。

- [x] **Step 2: Run test to verify it fails**

`bats tests/integration/test_rdd_quick_isolation.bats` ⇒ 预期 RED（hash drifted）。

- [x] **Step 3: Write minimal implementation**

重拍 `LOCKED_ARCHIVE_SH` 为当前 `sha256sum _lib/archive.sh`，并按先例加一段 date 注记（仅提示文案改动、门逻辑未动、零污染不变量仍成立）。

- [x] **Step 4: Run test to verify it passes**

`bats tests/integration/test_rdd_quick_isolation.bats` ⇒ 2/2 ok；`bats` 相关 archive gate 套件 + `./test.sh --gates` ALL PASSED。

- [x] **Step 5: Defer commit**

同 Task 1：P2 聚合提交。
