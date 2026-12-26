# fix-live-spec-arch-handoff-cross-tree-then Implementation Plan

> **For agentic workers:** Implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 `openspec/specs/arch-handoff-cross-tree-diagnostics/spec.md` 的两条 scenario
（`cross-tree-notice-nonblocking` / `fingerprint-staleness-without-revision-bump`）的 WHEN/THEN 改回**真语义**
（现状是被旧生成器截断后的错文本：`- **THEN** 运行 arch 质量门` / `- **THEN** 重新计算 planner feedback`），
并加常驻守卫防止回流；第 3 条 requirement `submodule-phase-path-split` 未截断 ⇒ 不动。

**Architecture:** 经 change-local `## MODIFIED Requirements` delta（P0 由 improvement 的 `**delta**` + `**语义要求**`
经 `generate_spec_delta` 产出，2 条 requirement）在 `openspec archive` 时**按场景名同名替换**（`_compose_modified`）；
不改解析器、不手改主 spec。常驻 pytest 守卫断言真语义 WHEN/THEN 且旧错文本 0 命中。

**Tech Stack:** python 3.12（pytest）、openspec 1.14.3、bash（门）。

**参考:** `openspec/changes/fix-live-spec-arch-handoff-cross-tree-then/design.md`；ADR-0069。

---

## File Structure

### Production Code

| File | Responsibility |
|---|---|
| `openspec/specs/arch-handoff-cross-tree-diagnostics/spec.md` | **唯一产物**：2 条 scenario 的 WHEN/THEN（归档时由 delta 应用） |

### Tests

| File | Responsibility |
|---|---|
| `tests/unit/test_live_spec_arch_handoff_cross_tree_then.py` | **常驻回归守卫**：2 条 scenario 真语义 WHEN/THEN 出现 + 旧错文本不出现 + 场景名守恒 |

### Change artifacts（`openspec_tracked=false` ⇒ 不落 git）

| File | Responsibility |
|---|---|
| `openspec/changes/fix-live-spec-arch-handoff-cross-tree-then/specs/arch-handoff-cross-tree-diagnostics/spec.md` | MODIFIED delta（生成器产出，2 条 requirement） |

---

### Task 1: 常驻回归守卫 + delta 核对（ADR-0069）

**Files:**
- Create: `tests/unit/test_live_spec_arch_handoff_cross_tree_then.py`
- Modify: `openspec/specs/arch-handoff-cross-tree-diagnostics/spec.md`

- [ ] **Step 1: 确认 delta 由生成器产出（不手写）**

Run: `grep -c '^## MODIFIED Requirements' openspec/changes/fix-live-spec-arch-handoff-cross-tree-then/specs/arch-handoff-cross-tree-diagnostics/spec.md`
Expected: `1`；且 `grep -c '^### Requirement:'` = `2`、`grep -c '^#### Scenario:'` = `2`（同名场景守恒；`submodule-phase-path-split` 不在 delta 内）

- [ ] **Step 2: 写失败测试（红）**

新建 `tests/unit/test_live_spec_arch_handoff_cross_tree_then.py`：
按 scenario 名取场景块，断言
① `cross-tree-notice-nonblocking` → WHEN `消费者在 A 树读到由 B 树写入的 handoff（同 ADR 集）并运行 arch 质量门`、
THEN `输出一条 artifact_root 相关的 notice，报告 passed 仍为 True，且 strict 模式不将其升级为失败`；
② `fingerprint-staleness-without-revision-bump` → WHEN `另一棵 ADR 集不同的树覆盖了 canonical handoff，revision 递增但 feedback 的 computed_from 记录的是旧指纹并重新计算 planner feedback`、
THEN `该 feedback 被标记为 stale`；
旧错文本 `- **THEN** 运行 arch 质量门` / `- **THEN** 重新计算 planner feedback` 不在主 spec；
3 条 scenario 标题有序列表不变；`submodule-phase-path-split` 块逐字不变。

Run: `python3 -m pytest tests/unit/test_live_spec_arch_handoff_cross_tree_then.py -q`
Expected: FAIL（活规范仍是截断文本）

- [ ] **Step 3: 归档应用 delta（红 → 绿）**

Run: `bash skills/rdd-builder/scripts/phase3_archive.sh fix-live-spec-arch-handoff-cross-tree-then`
Expected: 归档成功（`archive_spec_preflight` 通过，`openspec archive` 应用 MODIFIED 到主 spec）

- [ ] **Step 4: 复跑守卫（绿）**

Run: `python3 -m pytest tests/unit/test_live_spec_arch_handoff_cross_tree_then.py -q`
Expected: PASS

### Task 2: 归档后收口 + 门（ADR-0069）

**Files:**
- Modify: `openspec/specs/arch-handoff-cross-tree-diagnostics/spec.md`
- Create: `tests/unit/test_live_spec_arch_handoff_cross_tree_then.py`

- [ ] **Step 1: 收口 commit（`git.openspec_tracked=false` ⇒ 归档不提交 `openspec/specs/**`）**

Run: `git status --short openspec/specs/`
Expected: 只余本 capability 的 `M`；提交后该命令为空，且 commit message 含
`openspec/specs/arch-handoff-cross-tree-diagnostics/spec.md`

- [ ] **Step 2: 门**

Run: `openspec validate --all` → 0 ERROR；`openspec validate fix-live-spec-arch-handoff-cross-tree-then --strict` → valid；
`./test.sh --gates` → ALL PASSED
