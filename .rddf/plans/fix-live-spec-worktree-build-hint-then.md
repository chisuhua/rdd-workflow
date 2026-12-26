# fix-live-spec-worktree-build-hint-then Implementation Plan

> **For agentic workers:** Implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 `openspec/specs/worktree-build-hint/spec.md` 的 scenario `A worktree without a build directory gets the hint`
的 WHEN/THEN 改回**真语义**（现状是被旧生成器截断后的错文本：`- **THEN** the Phase 2 output is inspected`），并加常驻守卫防止回流。

**Architecture:** 经 change-local `## MODIFIED Requirements` delta（P0 由 improvement 的 `**delta**` + `**语义要求**`
经 `generate_spec_delta` 产出）在 `openspec archive` 时**按场景名同名替换**（`_compose_modified`）；不改解析器、
不手改主 spec。常驻 pytest 守卫断言真语义 WHEN/THEN 且旧错文本 0 命中（kills 旧截断族回流）。

**Tech Stack:** python 3.12（pytest）、openspec 1.14.3、bash（门）。

**参考:** `openspec/changes/fix-live-spec-worktree-build-hint-then/design.md`；ADR-0069。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `openspec/specs/worktree-build-hint/spec.md` | **唯一产物**：scenario `A worktree without a build directory gets the hint` 的 WHEN/THEN（归档时由 delta 应用） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_live_spec_worktree_build_hint_then.py` | **常驻回归守卫**：真语义 WHEN/THEN 出现 + 旧错文本不出现 + 场景名守恒 |

### Change artifacts（`openspec_tracked=false` ⇒ 不落 git）

| File | Responsibility |
|---|---|
| `openspec/changes/fix-live-spec-worktree-build-hint-then/specs/worktree-build-hint/spec.md` | MODIFIED delta（生成器产出） |

---

### Task 1: 常驻回归守卫 + delta 核对（ADR-0069）

**Files:**
- Create: `tests/unit/test_live_spec_worktree_build_hint_then.py`
- Modify: `openspec/specs/worktree-build-hint/spec.md`

- [ ] **Step 1: 确认 delta 由生成器产出（不手写）**

Run: `grep -c '^## MODIFIED Requirements' openspec/changes/fix-live-spec-worktree-build-hint-then/specs/worktree-build-hint/spec.md`
Expected: `1`；且 `grep -c '^#### Scenario:'` = `1`（同名场景，守恒）

- [ ] **Step 2: 写失败测试（红）**

新建 `tests/unit/test_live_spec_worktree_build_hint_then.py`：
按 `#### Scenario: A worktree without a build directory gets the hint` 取场景块，断言
`- **WHEN** Phase 2 created a worktree whose directory has no \`build/\` and the Phase 2 output is inspected`
与 `- **THEN** stderr contains the fixed hint line and stdout does not`；并断言旧错文本
`- **THEN** the Phase 2 output is inspected` 不在主 spec；断言场景标题有序列表
== `["A worktree without a build directory gets the hint"]`。

Run: `python3 -m pytest tests/unit/test_live_spec_worktree_build_hint_then.py -q`
Expected: FAIL（活规范仍是截断文本）

- [ ] **Step 3: 归档应用 delta（红 → 绿）**

Run: `bash skills/rdd-builder/scripts/phase3_archive.sh fix-live-spec-worktree-build-hint-then`
Expected: 归档成功（`archive_spec_preflight` 通过，`openspec archive` 应用 MODIFIED 到主 spec）

- [ ] **Step 4: 复跑守卫（绿）**

Run: `python3 -m pytest tests/unit/test_live_spec_worktree_build_hint_then.py -q`
Expected: PASS

### Task 2: 归档后收口 + 门（ADR-0069）

**Files:**
- Modify: `openspec/specs/worktree-build-hint/spec.md`
- Create: `tests/unit/test_live_spec_worktree_build_hint_then.py`

- [ ] **Step 1: 收口 commit（`git.openspec_tracked=false` ⇒ 归档不提交 `openspec/specs/**`）**

Run: `git status --short openspec/specs/`
Expected: 只余本 capability 的 `M`；提交后该命令为空，且 commit message 含
`openspec/specs/worktree-build-hint/spec.md`

- [ ] **Step 2: 门**

Run: `openspec validate --all` → 0 ERROR；`openspec validate fix-live-spec-worktree-build-hint-then --strict` → valid；
`./test.sh --gates` → ALL PASSED
