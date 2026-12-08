# quick-fix-arch-version-consumer-drift

> **rdd-quick 旁路（ADR-0047 / ADR-0048 mode a，从 rdd-builder P0 选项 5 派发）** —— 本计划文件是 AC 的**唯一来源**（P3 只读本文件的 `## Acceptance` 段）。

**Goal**: 让 handoff schema 版本的**滞后消费者**跟上写者（写者产 `version: 3`，schema `enum: [1,2,3]`）——① doctor 的 arch-audit 不再对 v3 handoff 报一条永久 WARNING；② arch 门的 `_check_handoff_actionable` docstring 不再宣称「`version` is 1」。

**Architecture**: 两处**互不依赖**的最小改动。doctor 侧只改版本接受集合（`(1, 2)` → `(1, 2, 3)`）与 finding 文案，**不改 severity 语义、不改其它检查**；arch 门侧**只改 docstring**，实现逻辑（`not in (1, 3)`）一字不动。

**Tech Stack**: Python 3.12（stdlib only）、pytest。

**Complexity triage（P1）**: planner advisory = `simple`（`.planner-handoff.json::recommended_route`），AC ≤ 2 ⇒ 走 simple 分支，跳过 Metis/Oracle 复审。用户的 P1 确认 = 2026-12-08 口令「切 builder 开个小 change 清掉」。

---

### Task 1: doctor 的 arch-audit 接受 v3

**Files:**
- Modify: `skills/rdd-doctor/scripts/checks/arch_audit_check.py`
- Test: `tests/unit/test_arch_audit_check.py`（追加）

- [x] **Step 1: Write the failing test** —— 在 `tests/unit/test_arch_audit_check.py` 追加：`version` 为 1 / 2 / 3 的 handoff ⇒ `_check_arch_handoff` **不产生** version finding（INFO 之外无 WARNING）；`version: 99` ⇒ 仍产生一条 WARNING 且 snippet 含 `expected 1, 2 or 3`。
- [x] **Step 2: Run test to verify it fails** —— `python3 -m pytest tests/unit/test_arch_audit_check.py -q` ⇒ 红（v3 触发「unknown schema version: 3」）。
- [x] **Step 3: Write minimal implementation** —— `if version not in (1, 2, 3):` + snippet 文案 `expected 1, 2 or 3`。
- [x] **Step 4: Run test to verify it passes** —— 目标文件绿 + `python3 -m pytest tests/unit/ -k arch_audit -q` 不回归。
- [x] **Step 5: Defer commit**

### Task 2: arch 门 docstring 与实现对齐

**Files:**
- Modify: `_lib/arch_quality_gate.py`（`_check_handoff_actionable` 的 docstring）
- Test: `tests/unit/test_arch_quality_gate.py`（追加）

- [x] **Step 1: Write the failing test** —— 断言 `_check_handoff_actionable.__doc__` 不再包含「`version` is 1」，且明确写出接受 1 与 3。
- [x] **Step 2: Run test to verify it fails** —— 红（docstring 仍写「`version` is 1 (consumer compatibility)」）。
- [x] **Step 3: Write minimal implementation** —— docstring 改为「`version` is 1 or 3 (consumer compatibility; the writer emits 3)」，**实现不动**。
- [x] **Step 4: Run test to verify it passes** —— 目标文件绿 + `python3 -m pytest tests/unit/ -k arch_quality -q` 不回归。
- [x] **Step 5: Defer commit**

## Acceptance

> **判定**：2 / 2 pass（2026-12-08）—— verdict 见 `.rddf/reviews/fix-arch-version-consumer-drift-verify.md`，审计记录见 `.rddf/state/.quick-history.jsonl`。
> 本段的勾选框保持未勾选：它是**判据清单**（quick 路径的 AC 唯一来源，由 `sync_ac_to_proposal.py` 同步到 proposal.md），执行进度记在上方 TDD 步骤的勾选框。

- [ ] AC-1: `arch_audit_check` 对 `version` 为 1 / 2 / 3 的 handoff **不产生** version finding；对未知版本（如 99）**仍产生**一条 WARNING（不误放行）。
- [ ] AC-2: `_check_handoff_actionable` 的 docstring 不再出现「`version` is 1」，且明确写出接受 1 与 3；既有 `_check_handoff_actionable` / arch 门测试仍全绿（接受集合本身不变）。
