# quick-fix-rdd-quick-ac-bridge

> **rdd-quick 旁路（ADR-0047 / ADR-0048 mode a，从 rdd-builder P0 选项 5 派发）** —— 本计划文件是 AC 的**唯一来源**。

**Goal**: 让 rdd-quick 的 AC 桥接真正到达 rdd-verifier：消费端 `_AC_SECTION_HEADERS` 接受带后缀的段头；生产端接受已勾选的 AC（`- [x]` / `- [X]`）；同步与重跑幂等到字节。

**Architecture**: 只放宽**消费端**一条正则（生产端段头形态不动，避免破既有精确断言）；生产端只改 AC 正则 + `Generated:` 保留 + 时区感知时间。两侧互不依赖，可各自单独回滚。

**Tech Stack**: Python 3.12（stdlib）、pytest、bats。

**Complexity triage（P1）**: planner advisory = `simple`（`.planner-handoff.json::recommended_route`），无跨阶段契约变更 ⇒ simple 分支，跳过 Metis/Oracle 复审。

---

### Task 1: 消费端接受带后缀的 AC 段头

**Files:**
- Modify: `_lib/verifier/protocol.py`（`_AC_SECTION_HEADERS`）
- Modify: `skills/rdd-verifier/SKILL.md`（段头 regex 文档）
- Test: `tests/unit/test_rdd_verifier_protocol.py`

- [x] **Step 1: Write the failing test** —— 三个用例：① `## Acceptance (from rdd-quick plan)` 段内的 AC 能被 `parse_acs` 解析（条数与 description 非空）；② `## 验收标准` / `## Acceptance Criteria` / plain `## Acceptance` 仍可解析（不收紧）；③ 双段共存时取**第一个**段且不出现空段。
- [x] **Step 2: Run test to verify it fails** —— `python3 -m pytest tests/unit/test_rdd_verifier_protocol.py -q` ⇒ ① 红。
- [x] **Step 3: Write minimal implementation** —— `_AC_SECTION_HEADERS` 改为允许可选括号后缀（`(?:\([^)]*\))?`），其余不动。
- [x] **Step 4: Run test to verify it passes** —— 目标绿 + `python3 -m pytest tests/unit/ -k verifier_protocol -q`。
- [x] **Step 5: Defer commit**

### Task 2: 生产端接受两态 AC + 字节幂等

**Files:**
- Modify: `skills/rdd-quick/scripts/sync_ac_to_proposal.py`
- Test: `tests/integration/test_rdd_quick_verifier_compat.bats`

- [x] **Step 1: Write the failing test** —— bats 追加：① plan 混写 `- [ ]` / `- [x]` / `- [X]` ⇒ 同步条数 = AC 总数、段内全未勾选；② 同步后 `_lib.verifier.protocol.parse_acs(proposal)` 条数 = plan AC 数；③ 连跑两次 ⇒ proposal 字节一致（`Generated:` 不刷新）。
- [x] **Step 2: Run test to verify it fails** —— ① 红（同步 0 条）。
- [x] **Step 3: Write minimal implementation** —— `AC_LINE_PATTERN` 接受 `[ xX]`；`Generated:` 在替换已有段时保留原值；`datetime.utcnow()` → `datetime.now(timezone.utc)`。
- [x] **Step 4: Run test to verify it passes** —— 目标 bats 全绿（含既有 6 条）。
- [x] **Step 5: Defer commit**

## Acceptance

> **判定**：见 `.rddf/reviews/fix-rdd-quick-ac-bridge-verify.md`（本段是判据清单；勾选状态不表示进度）。

- [ ] AC-1: plan 的 `## Acceptance` 混写 `- [ ]` / `- [x]` / `- [X]` ⇒ 同步条数等于 plan 中 AC 条数；proposal 段内全部为未勾选。
- [ ] AC-2: proposal 原本无 `## Acceptance` ⇒ 同步后 `_lib.verifier.protocol.parse_acs(proposal)` 返回与 plan 等量 AC 且每条 `description` 非空；把 `_AC_SECTION_HEADERS` 还原成旧版 ⇒ 本 AC 必红。
- [ ] AC-3: 连跑两次 ⇒ proposal 字节完全一致（`Generated:` 保留原值）；既有 6 条 `test_rdd_quick_verifier_compat.bats` 用例仍全绿。
- [ ] AC-4: `./test.sh --gates` + `--quick` 全绿；`check_test_isolation.sh` 通过；`_lib/archive.sh` / `select_worktree.sh` / `tasks_writeback.sh` sha256 不变。
