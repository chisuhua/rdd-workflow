# fix-roadmap-reindex-fix-hint Implementation Plan

> **For agentic workers:** Implement this plan task-by-task, following the TDD 5-step structure below. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把已存在但未接线的 `refresh-fragments` 接进 `rddf roadmap` CLI；把 4 处指向假命令的 roadmap fix_hint 改指 `rddf roadmap refresh-fragments`；用回环测试锁住「照 hint 跑能修好」。

**Architecture:** `_lib/cli/roadmap_cmd.py` 的 `_SUBCOMMAND_MAP` / 顶层 flag / `_help_text` 三处接线（同 `--update-agent-md` 先例）；4 处 hint 文案替换；测试覆盖 CLI 可执行性 + hint 内容 + grep + 回环。

**Tech Stack:** Python 3.11 + bash + bats

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `_lib/cli/roadmap_cmd.py` | 注册 `refresh-fragments` 子命令 + `--refresh-fragments` 顶层 flag + help 文本 |
| `skills/roadmap/scripts/roadmap_refresh_fragments.sh` | 头部 usage 与真实命令同步 |
| `skills/rdd-doctor/scripts/checks/roadmap_feature_check.py` | `:139` 与 `:155` 的 fix_hint 改指 `rddf roadmap refresh-fragments` |
| `skills/rdd-doctor/scripts/checks/roadmap_phases_check.py` | `:92` 的 fix_hint 改指 `rddf roadmap refresh-fragments` |
| `_lib/roadmap_md_integrity.py` | `:118` 的 fix_hint 改指 `rddf roadmap refresh-fragments` |

### Tests

| File | Responsibility |
|---|---|
| `tests/integration/test_roadmap_refresh_fragments_cli.bats`（新） | CLI `--help` / `refresh-fragments --help` / 顶层 flag；4 处 fix_hint 内容；grep 0 残留；回环（drift → refresh → 0 findings） |

---

### Task 1: `refresh-fragments` CLI 接线（AC-1）

**Files:**
- Modify: `_lib/cli/roadmap_cmd.py`
- Modify: `skills/roadmap/scripts/roadmap_refresh_fragments.sh`
- Test: `tests/integration/test_roadmap_refresh_fragments_cli.bats`

- [x] **Step 1: Write the failing test**

新建 bats：`PROJECT_ROOT="$REPO_ROOT" python3 _lib/cli/roadmap_cmd.py --help` 输出含 `refresh-fragments`；`python3 _lib/cli/roadmap_cmd.py refresh-fragments --help` exit 0；`--refresh-fragments --help` exit 0。

- [x] **Step 2: Run test to verify it fails**

`bats tests/integration/test_roadmap_refresh_fragments_cli.bats` ⇒ 预期 RED（未知子命令）。

- [x] **Step 3: Write minimal implementation**

`_SUBCOMMAND_MAP` 加 `"refresh-fragments": "scripts/roadmap_refresh_fragments.sh"`；首参 `--refresh-fragments` 特判（同 `--update-agent-md`）；`_help_text()` 增条目；同步脚本头 usage 为 `rddf roadmap refresh-fragments` / `rddf roadmap --refresh-fragments`。

- [x] **Step 4: Run test to verify it passes**

`bats tests/integration/test_roadmap_refresh_fragments_cli.bats` ⇒ GREEN。

- [x] **Step 5: Defer commit**

P2 聚合提交。

---

### Task 2: 4 处 fix_hint 改指真实命令 + 回环（AC-2 / AC-3 / AC-4）

**Files:**
- Modify: `skills/rdd-doctor/scripts/checks/roadmap_feature_check.py:139,155`
- Modify: `skills/rdd-doctor/scripts/checks/roadmap_phases_check.py:92`
- Modify: `_lib/roadmap_md_integrity.py:118`
- Test: `tests/integration/test_roadmap_refresh_fragments_cli.bats`

- [x] **Step 1: Write the failing test**

补断言：4 处 fix_hint 含 `rddf roadmap refresh-fragments` 且不含 `--reindex` / `add-feature (re-fragment-index)`；`rg -n 'rddf roadmap --reindex' _lib skills/rdd-doctor/scripts/checks` 0 行；回环：临时项目 drift fixture → `rddf roadmap refresh-fragments` → `roadmap_feature_check` / `roadmap_phases_check` 的 index-drift findings 为空。

- [x] **Step 2: Run test to verify it fails**

`bats tests/integration/test_roadmap_refresh_fragments_cli.bats` ⇒ 新增用例 RED。

- [x] **Step 3: Write minimal implementation**

4 处 hint 改 `rddf roadmap refresh-fragments`（可附手工备选）。

- [x] **Step 4: Run test to verify it passes**

`bats tests/integration/test_roadmap_refresh_fragments_cli.bats` + `pytest tests/unit/test_roadmap_refresh_fragments.py tests/unit/test_roadmap_feature_check.py -q` + `./test.sh --gates` ALL PASSED。

- [x] **Step 5: Defer commit**

同 Task 1：P2 聚合提交。
