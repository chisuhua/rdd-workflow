# fix-p0-improvement-change-name-coupling Implementation Plan

> 按 TDD 5 步逐 task 推进。决策真源：`docs/adr/ADR-0065-p0-input-contract.md`；实施路径与护栏：`openspec/changes/fix-p0-improvement-change-name-coupling/design.md`（S1-S7 / G-1~G-7）。

**Goal:** 让 rdd-builder P0 的输入来源可显式指定、可持久重入、缺失即失败（不再静默出骨架或静默降级到 case 5），并为「一 improvement 派生多 change」提供机读归属字段。

**Architecture:** 在 `phase0_approval.sh` 内实现四级来源解析 + 入口判定（早于 auto-pick）；`_lib/builder_handoff.py` 持久化 `improvement_name`；`generate_full_proposal.py` 新增机读归属字段发射；`_lib/archive.sh` 的 file-presence guard 接入同一解析并让「取不到来源」可见。

**Tech Stack:** bash（`phase0_approval.sh`、bats）、Python 3.11（`generate_full_proposal.py`、`builder_handoff.py`）、pytest/bats、openspec CLI 1.14.3。

---

## File Structure

### Production

| File | Responsibility |
|---|---|
| `skills/rdd-builder/scripts/phase0_approval.sh` | 四级来源解析（S1）、入口 fail-loud 与豁免 E1-E4（S3）、`AC_COUNT` 归一（S4）、handoff 写入（S2） |
| `_lib/builder_handoff.py` | `improvement_name` 字段读写（merge 语义复用现有 `update_builder_handoff`） |
| `skills/rdd-builder/scripts/generate_full_proposal.py` | 发射 `ac_sharing` / `source_improvement` / `siblings` 机读字段（S5 python 侧） |
| `_lib/archive.sh` | file-presence guard 接入同一解析 + 可见告警（S6） |
| `skills/rdd-builder/SKILL.md` | P0 输入契约段；`:86-89` 与 `:102-110` 内部不一致对齐（S7） |

### Tests

| File | Responsibility |
|---|---|
| `tests/integration/test_rdd_builder_phase0_source_resolution.bats` | 新增：解析四级、冲突、穿越、同名幂等、重入 |
| `tests/integration/test_rdd_builder_phase0_missing_source.bats` | 新增：E1-E4 全矩阵（含 auto-pick 落入 case 5）+ 两种静默形态 |
| `tests/integration/test_rdd_builder_phase0_auto_pick.bats` | 既有 24 条（G-1：只读，不得改写语义） |
| `tests/unit/test_generate_full_proposal_ac_sharing.py` | 新增：机读字段发射 + AC 段逐字节一致 |
| `tests/unit/test_archive_artifact_guard_source.py` | 新增：guard 走同一解析、无来源时可见告警 |

---

### Task 1: 钉死两条静默链的现状（先红）

**Files:** Create: `tests/integration/test_rdd_builder_phase0_missing_source.bats`

- [x] **Step 1: Write the failing test** —— 两条用例编码**期望**行为（非现状）：① 无 proposal 无 improvement + advisory=simple ⇒ P0 非零退出且 stderr 含两个缺失路径；② improvement 存在但 `## Acceptance` 段 0 条 ⇒ 非零退出。fixture 用 `mktemp -d` 造独立项目根（含 `.rddf/project.yaml` 与 `.rddf/state/`）。
- [x] **Step 2: Run test to verify it fails** —— `bats tests/integration/test_rdd_builder_phase0_missing_source.bats`；预期：①实际 exit 0 且 auto-pick 落 case 5（实测链），②实际 exit 0 并产出 0-AC proposal。**必须看到这两条红**，否则 fixture 没复现到链路上。
- [x] **Step 3: Write minimal implementation** —— 只做**最窄**的一档：`HAS_PROPOSAL` 与 `HAS_IMPROVEMENT` 都为假时无条件非零退出（含指名缺失路径）。完整豁免矩阵（E2/E3/E4 与「不拦反馈路由」）留到 Task 4，避免一次改到底导致测试与实现无法对应。
- [x] **Step 4: Run test to verify it fails** —— 重跑 Step 2，确认红的**原因**是行为缺失（非 fixture 报错，如 `command not found` / 目录不存在）。
- [x] **Step 5: Defer commit**

### Task 2: `AC_COUNT` 数值归一（S4）

**Files:** Modify: `skills/rdd-builder/scripts/phase0_approval.sh:54-66`; Test: 同上 bats 追加用例

- [x] **Step 1: Write the failing test** —— 断言 `grep -c` 无命中时脚本对外报告的 `AC count:` 行是**单个整数**（`[[ "$(… | grep -oE 'AC count: [0-9]+')" =~ ^"AC count: "[0-9]+$ ]]`），且无 `integer expression expected` 出现在 stderr。
- [x] **Step 2: Run test to verify it fails** —— 预期 FAIL，输出含 `AC_COUNT="0\n0"` 造成的 bash 报错。
- [x] **Step 3: Write minimal implementation** —— `:58`/`:62` 的 `\|\| echo 0` → `\|\| true`；紧随 `${AC_COUNT:-0}` 之后加 `[[ "$AC_COUNT" =~ ^[0-9]+$ ]] \|\| AC_COUNT=0`。
- [x] **Step 4: Run test to verify it passes** —— Step 1 用例转绿；同时 `bats tests/integration/test_rdd_builder_phase0_auto_pick.bats` 全绿（G-1 约束）。
- [x] **Step 5: Defer commit**

### Task 3: 来源解析四级 + 冲突（S1）

**Files:** Modify: `skills/rdd-builder/scripts/phase0_approval.sh`（参数解析块 + 函数）; Test: `tests/integration/test_rdd_builder_phase0_source_resolution.bats`

- [x] **Step 1: Write the failing test** —— 覆盖：①`--from-improvement X` 命中 X；②无参数时读 handoff `improvement_name`；③两者皆无时回落 basename；④①②冲突 ⇒ 非零退出且 stderr 同时指名两个来源；⑤`--from-improvement ../../etc/passwd` 被拒；⑥传入与 change 同名 ⇒ 与无参等价（输出一致）。
- [x] **Step 2: Run test to verify it fails** —— 预期 6 条全红（`--from-improvement` 目前是未知参数）。
- [x] **Step 3: Write minimal implementation** —— 参数循环新增 `--from-improvement)` 分支；解析函数按 ①>②>③ 取值并置 `RESOLUTION_SOURCE`；④冲突时 `exit 2`；⑤校验用 resolve + parent 判定（形状同 `_lib/planner_attach.py:52-58`）。
- [x] **Step 4: Run test to verify it passes** —— 6 条转绿。
- [x] **Step 5: Defer commit**

### Task 4: 入口 fail-loud 与豁免 E1-E4（S3，G-4）

**Files:** Modify: `skills/rdd-builder/scripts/phase0_approval.sh`; Test: `test_rdd_builder_phase0_missing_source.bats`

- [x] **Step 1: Write the failing test** —— 在 Task 1 的最窄实现之上补齐豁免矩阵：`HAS_PROPOSAL` 真 ⇒ {case 1 显式、case 5 显式、`--dispatch-quick`、auto-pick 落入 case 5} 四路 exit 0；`HAS_PROPOSAL` 假且无 improvement ⇒ 同四路**全部非零**（尤其 auto-pick 自动落 case 5 那条）；路由 2/3/4 在源缺失时仍按 ADR-0048 原退出码工作（E4）；case 5 + 仅 improvement ⇒ 拒绝并提示先走 case 1（E3）。
- [x] **Step 2: Run test to verify it fails** —— 预期「都缺 ⇒ auto-pick 静默 case 5」这条红得最明显（现 exit 0 且写出 `ac_count: 0` 的 rdd-quick-context）。
- [x] **Step 3: Write minimal implementation** —— 判定块插在 `AC_COUNT` 计算之后、auto-pick 之前；算 `HAS_PROPOSAL`/`HAS_IMPROVEMENT`；按 E1-E4 决定 `exit 2` 或继续；`:214` 的 `leaving proposal.md as skeleton` 文案改为如实通告（proposal 已存在时不再谎称 skeleton）。
- [x] **Step 4: Run test to verify it passes** —— Task 1 的两条 + 本 task 矩阵全绿；按 design.md **S8** 处理既有 auto-pick bats：12 条有 proposal 的原样仍绿，`:176` 那条改为 advisory=complex（保留 `AC count: 1` 与 `from .rddf/improvements` 断言），并新增一条「无 proposal + 有 improvement ⇒ case 5 被 E3 拒绝」用例。
- [x] **Step 5: Defer commit**

### Task 5: handoff 持久化与重入（S2）

**Files:** Modify: `_lib/builder_handoff.py`, `phase0_approval.sh`; Test: `test_rdd_builder_phase0_source_resolution.bats` 追加

- [x] **Step 1: Write the failing test** —— ①P0 成功后 `.rddf/state/builder/<change>.json` 含 `improvement_name`；②不带 CLI 参数重跑 P0 仍解析到同一来源（日志含 `resolution: handoff`）；③既有 handoff 字段（`approval_status` 等）不被覆盖丢失（merge 语义）。
- [x] **Step 2: Run test to verify it fails** —— 预期 ①② 红。
- [x] **Step 3: Write minimal implementation** —— `update_builder_handoff(..., improvement_name=...)` 写入；解析顺序里 handoff 值在 CLI 之后；不新增 schema 字段（`additionalProperties: true`）。
- [x] **Step 4: Run test to verify it passes** —— 三条转绿；`tests/unit/test_builder_handoff.py` 全绿。
- [x] **Step 5: Defer commit**

### Task 6: 机读归属字段（S5，两侧）

**Files:** Modify: `generate_full_proposal.py`, `phase0_approval.sh`; Test: `tests/unit/test_generate_full_proposal_ac_sharing.py`

- [x] **Step 1: Write the failing test** —— ①派生 change 的 proposal.md 头部含 `**ac_sharing**: full`、`**source_improvement**: <name>`、`**siblings**:` 且 siblings 元素键为 `change`/`archived_at`/`commit`（未归档兄弟只有 `change`）；②proposal 的 `## Acceptance` 段与源 improvement 同段**逐字节一致**；③常规路径（change 名==improvement 名）也发射同样的字段（无特例分叉）。
- [x] **Step 2: Run test to verify it fails** —— 预期全红（当前无发射逻辑，`grep -c ac_sharing` = 0）。
- [x] **Step 3: Write minimal implementation** —— python 侧在 proposal 头部注入字段（入参从 env 取 `SOURCE_IMPROVEMENT` / `SIBLING_CHANGES`）；bash 侧把 S1 结果与兄弟列表（读 `iteration.json` + handoff）传入。**不得**复制 improvement 文件（G-5）。
- [x] **Step 4: Run test to verify it passes** —— 三条转绿；`tests/unit/test_generate_full_proposal_corpus.py` 与 `.rddf/improvements/` 计数不变（AC-9）。
- [x] **Step 5: Defer commit**

### Task 7: archive guard 接入同一解析（S6，第 4 处硬编码）

**Files:** Modify: `_lib/archive.sh:758-759`; Test: `tests/unit/test_archive_artifact_guard_source.py`

- [x] **Step 1: Write the failing test** —— ①派生 change（无同名 improvement）归档时，file-presence guard 用 handoff 的 `improvement_name` 找到源并真正 cross-check What Changes 文件表（构造一个缺失文件 ⇒ guard 报出该路径）；②handoff 也无来源时 ⇒ 输出**可见告警**（含 change 名与「来源未知」措辞），而非静默跳过。
- [x] **Step 2: Run test to verify it fails** —— 预期 ① 红（现在直接跳过）、② 红（现在无任何输出）。
- [x] **Step 3: Write minimal implementation** —— 从 handoff 读 `improvement_name` 回落 basename；改 `if [ -f … ]` 为「找到就跑，找不到就 warn」两支；判据强度不变（默认 WARN，`RDDF_REQUIRE_FILES_PRESENT=yes` 仍 BLOCK）。
- [x] **Step 4: Run test to verify it passes** —— 两条转绿；`bats tests/integration/test_fix_worktree_archive_artifact_integrity.bats`（如涉及）全绿。
- [x] **Step 5: Defer commit**

### Task 8: 文档对齐 + 全量收口（S7 + AC-10）

**Files:** Modify: `skills/rdd-builder/SKILL.md`, `generate_full_proposal.py:3`; Test: 全量门

- [x] **Step 1: Write the failing test** —— 文档一致性断言（单测读文件）：SKILL.md 中 P0 输入契约段须含「四级来源解析 / 入口 fail-loud / 豁免只认工件存在性」三句要点，且 `:86-89` 与 `:102-110` 不再互相矛盾（同一文件中出现两种 Primary 结论即红）；`generate_full_proposal.py` docstring 不再写 `<name>.md` 硬约定。
- [x] **Step 2: Run test to verify it fails** —— 预期红（当前两处不一致）。
- [x] **Step 3: Write minimal implementation** —— 改写 SKILL.md 的 P0 输入段与 `generate_full_proposal.py:3` docstring；只写 ADR-0065 已定的内容，不新增决策。
- [x] **Step 4: Run test to verify it passes** —— 文档断言绿；`./test.sh --gates` 绿；`BATS_TIMEOUT=120 BATS_TIMEOUT_RETRY=240 ./test.sh --full --regression` 无新增失败；逐条回填 AC-1~AC-10 与 ADR-0065 V-1~V-8 的证据。
- [x] **Step 5: Defer commit** —— worktree 内聚合 commit（`git add` 与 `git commit` 分两次调用，commit 单独成段）。

## TDD 顺序偏离声明（不隐瞒）

- **完整红→绿**：Task 1 / Task 4（E1 与 E3 的两条静默链）—— 先写期望行为的 bats，实跑确认 7 条全红（含「都缺 ⇒ 现 exit 0 并静默落 case 5」），再实现。
- **红绿合并（偏离，如实记录）**：Task 3（来源解析 D2）与 Task 6（机读归属 D5）的实现与测试在同一批编辑里落地，测试写完即为绿（13/13）。事后以**变异测试**核验其判别力（不是预测，是实跑）：移除 CLI 显式来源分支并保持 bash 语法有效后，`test_rdd_builder_phase0_source_resolution.bats` 有 **8/13 条转红**（test 1/2/6/7/8/9/10/11），恢复实现后 13/13 复绿 ⇒ 断言确实绑住新行为。期间一次变异因删块未同步改 `elif` 导致语法错误（全红），该次结果**作废不计**——它证明的是脚本坏了，不是测试有判别力。Task 2 的归一断言（test 7）在实现前即绿，属**回归护栏**而非驱动用例，同样如实标注。
- Task 5（handoff 持久化）的三条判据落在 `test_rdd_builder_phase0_source_resolution.bats` 的 test 3 / 8 / 9，未另建文件。
