# fix-rdd-quick-closeout-gaps Implementation Plan

> **架构前提**：ADR-0067（Accepted 2026-12-09）。本计划是它的实施分解；AC 的唯一真源是
> `openspec/changes/fix-rdd-quick-closeout-gaps/proposal.md` 的 `### Task 10: 升级路径只写回执（AC-3）

**服务 AC-3**

- [x] **Step 1: Write the failing test** —— `--outcome escalated` 应写 `dispatch_quick_outcome` 且账本一字不动。
- [x] **Step 2: Run test to verify it fails** —— 入口无 `--outcome` ⇒ 报 unknown option。
- [x] **Step 3: Write minimal implementation** —— `quick_closeout --outcome escalated`：只调 `_qc_write_outcome`，不跑 finalize；只接受 `escalated`；无 builder-handoff ⇒ exit 2 零写。
- [x] **Step 4: Run test to verify it passes** —— `test_quick_closeout.bats` 第 25-27 条绿。
- [x] **Step 5: Defer commit**

### Task 11: improvement `状态:` 写回（AC-12）

**服务 AC-12**

- [x] **Step 1: Write the failing test** —— 收口后 improvement 文件 `状态:` 仍为 `待审查`（probe A）。
- [x] **Step 2: Run test to verify it fails** —— 第 28 条红。
- [x] **Step 3: Write minimal implementation** —— 新增 `_lib/cli/migrate_improvement_status_cmd.py::apply_terminal_status`（复用同一写盘路径），收口在 cleanup 之后调用它；顺带修 `_rewrite_front_matter` 对多行 plain scalar 的处理（只替换首行会把续行留成悬空）。
- [x] **Step 4: Run test to verify it passes** —— 第 28 条 + 单测 4 条（含多行 scalar）绿。
- [x] **Step 5: Defer commit**

### Task 12: `--assume-mode-a` 第三守卫（AC-17）

**服务 AC-17**

- [x] **Step 1: Write the failing test** —— 归档目录在、账本无条目、无 handoff ⇒ 现为 exit 0 且凭空建 builder-handoff（probe 17）。
- [x] **Step 2: Run test to verify it fails** —— 第 29 条红。
- [x] **Step 3: Write minimal implementation** —— 该组合 ⇒ exit 2 零写。
- [x] **Step 4: Run test to verify it passes** —— 第 29 条绿；`SKILL.md` / 架构文档的 escalation 口径同步。
- [x] **Step 5: Defer commit**

## Acceptance`（21 条）。
> 计划内不再复制 AC 正文，只标「本 Task 服务哪几条 AC」。

## File Structure

### Production Code

- `_lib/quick_closeout.sh`（**新**）—— mode (a) 收口入口。纯库 + 直接执行 fail loud。
- `_lib/iteration/post_archive.py`（改）—— `sync_iteration_after_archive` 增可选 `plan_path`。
- `_lib/iteration/repair.py`（改）—— `force_mark_archived` 增可选 `plan_path`。
- `skills/rdd-quick/scripts/cleanup_context.sh`（改）—— `--reason` 增 `unverified`。

### Documentation / Contracts

- `skills/rdd-quick/SKILL.md`（改）—— P4 单入口 + Hard Constraints 按 mode 分治。
- `docs/architecture/v4-pipeline-data-flow.md`（改）—— 三处互补口径统一。
- `openspec/changes/fix-rdd-quick-closeout-gaps/specs/add-rdd-quick-skill/spec.md`（**已手写**，P0 之后补）—— MODIFIED delta。

### Tests

- `tests/unit/test_iteration_plan_path_param.py`（新）
- `tests/integration/test_quick_closeout.bats`（新）
- `tests/integration/test_rdd_quick.bats`（改 —— SKILL 断言）
- `tests/integration/test_rdd_quick_isolation.bats`（改 —— 理由注释）

## Tasks

### Task 1: `plan_path` 参数化（TDD red→green）

**服务 AC-4**（`plan_path` 指向 `quick-<change>.md`，传参即覆盖）

**Files:**
- Modify: `_lib/iteration/post_archive.py`（`sync_iteration_after_archive` 签名 `+ plan_path: str | None = None`）
- Modify: `_lib/iteration/repair.py`（`force_mark_archived` 同上）
- Test: `tests/unit/test_iteration_plan_path_param.py`

- [x] **Step 1: Write the failing test** —— 三个用例：① 不传 `plan_path` ⇒ 字段缺失时仍写 `.rddf/plans/<change>.md`（既有行为）；② 传 `plan_path=".rddf/plans/quick-x.md"` 且条目已有 `.rddf/plans/x.md` ⇒ **被覆盖**；③ 传参且条目无该字段 ⇒ 写入传入值。
- [x] **Step 2: Run test to verify it fails** —— `python3 -m pytest tests/unit/test_iteration_plan_path_param.py -q` ⇒ ②③ 红（`TypeError: unexpected keyword`）。
- [x] **Step 3: Write minimal implementation** —— 两个函数各加 `plan_path` 形参；内部 `if plan_path is not None: fields["plan_path"] = plan_path`（**放在**既有 `if "plan_path" not in existing` 之后以覆盖它），`force_mark_archived` 同步。
- [x] **Step 4: Run test to verify it passes** —— 目标绿 + `python3 -m pytest tests/unit/ -k iteration -q`。
- [x] **Step 5: Defer commit**

### Task 2: `cleanup_context.sh --reason` 增 `unverified`

**服务 AC-9**（半完成态的审计与清理理由）

**Files:**
- Modify: `skills/rdd-quick/scripts/cleanup_context.sh`（`:43-46` 的两值白名单 + 用法文案）
- Test: `tests/integration/test_quick_closeout.bats`（Task 3 会建；此处只加该条用例）

- [x] **Step 1: Write the failing test** —— `cleanup_context.sh --reason unverified` 退出 0 且删掉 context 文件；`--reason bogus` 退出 2。
- [x] **Step 2: Run test to verify it fails** —— 直接跑脚本 ⇒ `unverified` 被拒（exit 2）。
- [x] **Step 3: Write minimal implementation** —— 白名单加 `unverified`，错误信息文案同步。
- [x] **Step 4: Run test to verify it passes** —— 两条都绿。
- [x] **Step 5: Defer commit**

### Task 3: `_lib/quick_closeout.sh` — 形态与 mode 判定

**服务 AC-5 / AC-7 / AC-17 / AC-20**

**Files:**
- Create: `_lib/quick_closeout.sh`
- Test: `tests/integration/test_quick_closeout.bats`

- [x] **Step 1: Write the failing test** —— ① 直接 `bash _lib/quick_closeout.sh` ⇒ exit 2 且 stderr 说明「是库不是脚本」（照 `post_archive_cleanup.sh` 尾段）；② `source` 后 `quick_closeout` 无参 ⇒ exit 2；③ mode 判定三来源各一条：context 存在 / 只有 builder-handoff `dispatched_to_quick` / 只有磁盘事实（`quick-<n>.md` + archive 目录）⇒ 均判 mode (a)；④ 三来源皆缺 + 无 `--assume-mode-a` ⇒ 判 mode (b) 并告警；⑤ `--assume-mode-a` 但 change 不存在 ⇒ exit 2 且零写。
- [x] **Step 2: Run test to verify it fails** —— 文件不存在。
- [x] **Step 3: Write minimal implementation** —— 纯库骨架：`if [ "${BASH_SOURCE[0]}" = "$0" ]; then ... exit 2`；`_quick_closeout_mode()` 三来源 + 逃生阀；`quick_closeout()` 参数校验后暂只 echo 判定结果。
- [x] **Step 4: Run test to verify it passes** —— 目标绿。
- [x] **Step 5: Defer commit**

### Task 4: 收口主体（archive + 记账 + 收尾）

**服务 AC-1 / AC-2 / AC-3 / AC-11 / AC-12 / AC-13**

**Files:**
- Modify: `_lib/quick_closeout.sh`
- Test: `tests/integration/test_quick_closeout.bats`

- [x] **Step 1: Write the failing test** —— fixture 预置 change（proposal + iteration 条目 `proposed` + planner-handoff 两名单含它 + builder-handoff `dispatched_to_quick`）⇒ 跑收口 ⇒ 断言 AC-1（status=archived、`archive_commit_sha` 两态）/ AC-2（两名单均空）/ AC-3（`dispatch_quick_outcome=completed`）/ AC-11（逐调用点：`archive_spec_preflight`、二次归档守卫、`post_archive_cleanup`、`sync_iteration_after_archive`、`prune_change_from_handoff`、`collect_l2_count_wrapper`、`update_builder_handoff` 均被调 —— 用 `set -x` 日志或 PATH 替身断言）/ AC-12（fixture improvement 从「已批准」移到「已实施」）/ AC-13（tracked=false ⇒ HEAD 不变、无新 commit、归档目录 untracked）。
- [x] **Step 2: Run test to verify it fails** —— 主体未实现。
- [x] **Step 3: Write minimal implementation** —— 按 ADR-0067 Decision 9 顺序实现：脏工作区守卫 → delta 预检 → 二次归档守卫 → `openspec archive --yes`（目录已在则跳过）→ 记账同批（`sync_iteration_after_archive(plan_path=…)` + `prune` + `collect_l2` + `update_builder_handoff`）→ `post_archive_cleanup` → `git commit --amend` **仅 tracked=true**。
- [x] **Step 4: Run test to verify it passes** —— 目标绿；`_lib/archive.sh` sha256 不变。
- [x] **Step 5: Defer commit**

### Task 5: 失败语义与断点恢复

**服务 AC-9 / AC-14 / AC-16**

**Files:**
- Modify: `_lib/quick_closeout.sh`
- Test: `tests/integration/test_quick_closeout.bats`

- [x] **Step 1: Write the failing test** —— ① 让 iteration 写入失败 ⇒ exit 3 + `quick closeout failed:`；② archive 成功但记账失败 ⇒ 输出 `partial` + 审计**一行** `outcome=unverified`（只统计 `append_history.py` 写的行）；③ plan 的 `## Acceptance` 为空 ⇒ exit 2（不靠 `archive_gate_check` 顺手拒）；④ `iteration.json` **文件**缺失 ⇒ exit 3（不静默 0）；⑤ 断点注入 `RDDF_QUICK_CLOSEOUT_FAULT=before-cleanup|after-cleanup` ⇒ 重跑后状态与正常路径一致（无重复归档目录 / 无重复剪枝 / 审计不多行）。
- [x] **Step 2: Run test to verify it fails** —— 失败路径未实现。
- [x] **Step 3: Write minimal implementation** —— 每步读回自证；退出码 3 只用于「归档成功但记账失败」；`partial` 与审计写入；故障注入点。
- [x] **Step 4: Run test to verify it passes** —— 目标绿。
- [x] **Step 5: Defer commit**

### Task 6: 守卫（幂等 / 脏工作区 / 逃生阀不继承 / worktree）

**服务 AC-8 / AC-18 / AC-19 / AC-20**

**Files:**
- Modify: `_lib/quick_closeout.sh`
- Test: `tests/integration/test_quick_closeout.bats`

- [x] **Step 1: Write the failing test** —— ① 连跑两次 ⇒ 第二次**不调 `openspec archive`**（替身断言）+ 归档目录数不变 + `iteration.json` mtime 不变；② 非白名单 staged 改动 ⇒ exit 2；③ `SKIP_POST_ARCHIVE_CLEANUP=yes` / `SKIP_ARCHIVE_AUTO_COMMIT=yes` 下两函数**仍被调用**（逃生阀不继承）；④ `project_root != state_root` ⇒ exit 2。
- [x] **Step 2: Run test to verify it fails** —— 守卫未实现。
- [x] **Step 3: Write minimal implementation** —— 幂等短路；脏工作区白名单；环境变量屏蔽；双根断言。
- [x] **Step 4: Run test to verify it passes** —— 目标绿。
- [x] **Step 5: Defer commit**

### Task 7: `SKILL.md` 按 mode 分治 + 单入口

**服务 AC-10 / AC-15**

**Files:**
- Modify: `skills/rdd-quick/SKILL.md`
- Modify: `tests/integration/test_rdd_quick.bats`（保留两条 + 新增一条）
- Modify: `tests/integration/test_rdd_quick_isolation.bats`（`:144` 理由注释）

- [x] **Step 1: Write the failing test** —— ① SKILL.md 正文含 `quick_closeout.sh`；② 既有两条（`generate_tasks_md.py` / `sync_ac_to_proposal.py`）仍绿；③ SKILL.md 内**不存在**「`skills/rdd-quick/**` 写 `iteration.json`」的指令（grep 判豁免句在 mode 分治段内）。
- [x] **Step 2: Run test to verify it fails** —— ①③ 红。
- [x] **Step 3: Write minimal implementation** —— P4 改单入口；Hard Constraints `:253` / `:343` / `:345` / `:347` 按 mode 分治；isolation 注释更新。
- [x] **Step 4: Run test to verify it passes** —— 目标绿 + `bash tests/scripts/check_test_isolation.sh`。
- [x] **Step 5: Defer commit**

### Task 8: 架构文档口径 + delta 校验

**服务 AC-14（delta 部分）**

**Files:**
- Modify: `docs/architecture/v4-pipeline-data-flow.md`（`:466-468` / `:600` / `:601`）
- Verify: `openspec/changes/fix-rdd-quick-closeout-gaps/specs/add-rdd-quick-skill/spec.md`

- [x] **Step 1: Write the failing test** —— `grep -n "dispatch_quick_outcome" docs/architecture/v4-pipeline-data-flow.md` 的三处口径不再互斥（同一写入方）。
- [x] **Step 2: Run test to verify it fails** —— 三处仍互斥。
- [x] **Step 3: Write minimal implementation** —— 三处统一为「归档侧收口入口」。
- [x] **Step 4: Run test to verify it passes** —— `openspec validate fix-rdd-quick-closeout-gaps --strict` 绿；grep 断言绿。
- [x] **Step 5: Defer commit**

## Acceptance`（21 条）。
> 计划内不再复制 AC 正文，只标「本 Task 服务哪几条 AC」。

## File Structure

### Production Code

- `_lib/quick_closeout.sh`（**新**）—— mode (a) 收口入口。纯库 + 直接执行 fail loud。
- `_lib/iteration/post_archive.py`（改）—— `sync_iteration_after_archive` 增可选 `plan_path`。
- `_lib/iteration/repair.py`（改）—— `force_mark_archived` 增可选 `plan_path`。
- `skills/rdd-quick/scripts/cleanup_context.sh`（改）—— `--reason` 增 `unverified`。

### Documentation / Contracts

- `skills/rdd-quick/SKILL.md`（改）—— P4 单入口 + Hard Constraints 按 mode 分治。
- `docs/architecture/v4-pipeline-data-flow.md`（改）—— 三处互补口径统一。
- `openspec/changes/fix-rdd-quick-closeout-gaps/specs/add-rdd-quick-skill/spec.md`（**已手写**，P0 之后补）—— MODIFIED delta。

### Tests

- `tests/unit/test_iteration_plan_path_param.py`（新）
- `tests/integration/test_quick_closeout.bats`（新）
- `tests/integration/test_rdd_quick.bats`（改 —— SKILL 断言）
- `tests/integration/test_rdd_quick_isolation.bats`（改 —— 理由注释）

## Tasks

### Task 1: `plan_path` 参数化（TDD red→green）

**服务 AC-4**（`plan_path` 指向 `quick-<change>.md`，传参即覆盖）

**Files:**
- Modify: `_lib/iteration/post_archive.py`（`sync_iteration_after_archive` 签名 `+ plan_path: str | None = None`）
- Modify: `_lib/iteration/repair.py`（`force_mark_archived` 同上）
- Test: `tests/unit/test_iteration_plan_path_param.py`

- [x] **Step 1: Write the failing test** —— 三个用例：① 不传 `plan_path` ⇒ 字段缺失时仍写 `.rddf/plans/<change>.md`（既有行为）；② 传 `plan_path=".rddf/plans/quick-x.md"` 且条目已有 `.rddf/plans/x.md` ⇒ **被覆盖**；③ 传参且条目无该字段 ⇒ 写入传入值。
- [x] **Step 2: Run test to verify it fails** —— `python3 -m pytest tests/unit/test_iteration_plan_path_param.py -q` ⇒ ②③ 红（`TypeError: unexpected keyword`）。
- [x] **Step 3: Write minimal implementation** —— 两个函数各加 `plan_path` 形参；内部 `if plan_path is not None: fields["plan_path"] = plan_path`（**放在**既有 `if "plan_path" not in existing` 之后以覆盖它），`force_mark_archived` 同步。
- [x] **Step 4: Run test to verify it passes** —— 目标绿 + `python3 -m pytest tests/unit/ -k iteration -q`。
- [x] **Step 5: Defer commit**

### Task 2: `cleanup_context.sh --reason` 增 `unverified`

**服务 AC-9**（半完成态的审计与清理理由）

**Files:**
- Modify: `skills/rdd-quick/scripts/cleanup_context.sh`（`:43-46` 的两值白名单 + 用法文案）
- Test: `tests/integration/test_quick_closeout.bats`（Task 3 会建；此处只加该条用例）

- [x] **Step 1: Write the failing test** —— `cleanup_context.sh --reason unverified` 退出 0 且删掉 context 文件；`--reason bogus` 退出 2。
- [x] **Step 2: Run test to verify it fails** —— 直接跑脚本 ⇒ `unverified` 被拒（exit 2）。
- [x] **Step 3: Write minimal implementation** —— 白名单加 `unverified`，错误信息文案同步。
- [x] **Step 4: Run test to verify it passes** —— 两条都绿。
- [x] **Step 5: Defer commit**

### Task 3: `_lib/quick_closeout.sh` — 形态与 mode 判定

**服务 AC-5 / AC-7 / AC-17 / AC-20**

**Files:**
- Create: `_lib/quick_closeout.sh`
- Test: `tests/integration/test_quick_closeout.bats`

- [x] **Step 1: Write the failing test** —— ① 直接 `bash _lib/quick_closeout.sh` ⇒ exit 2 且 stderr 说明「是库不是脚本」（照 `post_archive_cleanup.sh` 尾段）；② `source` 后 `quick_closeout` 无参 ⇒ exit 2；③ mode 判定三来源各一条：context 存在 / 只有 builder-handoff `dispatched_to_quick` / 只有磁盘事实（`quick-<n>.md` + archive 目录）⇒ 均判 mode (a)；④ 三来源皆缺 + 无 `--assume-mode-a` ⇒ 判 mode (b) 并告警；⑤ `--assume-mode-a` 但 change 不存在 ⇒ exit 2 且零写。
- [x] **Step 2: Run test to verify it fails** —— 文件不存在。
- [x] **Step 3: Write minimal implementation** —— 纯库骨架：`if [ "${BASH_SOURCE[0]}" = "$0" ]; then ... exit 2`；`_quick_closeout_mode()` 三来源 + 逃生阀；`quick_closeout()` 参数校验后暂只 echo 判定结果。
- [x] **Step 4: Run test to verify it passes** —— 目标绿。
- [x] **Step 5: Defer commit**

### Task 4: 收口主体（archive + 记账 + 收尾）

**服务 AC-1 / AC-2 / AC-3 / AC-11 / AC-12 / AC-13**

**Files:**
- Modify: `_lib/quick_closeout.sh`
- Test: `tests/integration/test_quick_closeout.bats`

- [x] **Step 1: Write the failing test** —— fixture 预置 change（proposal + iteration 条目 `proposed` + planner-handoff 两名单含它 + builder-handoff `dispatched_to_quick`）⇒ 跑收口 ⇒ 断言 AC-1（status=archived、`archive_commit_sha` 两态）/ AC-2（两名单均空）/ AC-3（`dispatch_quick_outcome=completed`）/ AC-11（逐调用点：`archive_spec_preflight`、二次归档守卫、`post_archive_cleanup`、`sync_iteration_after_archive`、`prune_change_from_handoff`、`collect_l2_count_wrapper`、`update_builder_handoff` 均被调 —— 用 `set -x` 日志或 PATH 替身断言）/ AC-12（fixture improvement 从「已批准」移到「已实施」）/ AC-13（tracked=false ⇒ HEAD 不变、无新 commit、归档目录 untracked）。
- [x] **Step 2: Run test to verify it fails** —— 主体未实现。
- [x] **Step 3: Write minimal implementation** —— 按 ADR-0067 Decision 9 顺序实现：脏工作区守卫 → delta 预检 → 二次归档守卫 → `openspec archive --yes`（目录已在则跳过）→ 记账同批（`sync_iteration_after_archive(plan_path=…)` + `prune` + `collect_l2` + `update_builder_handoff`）→ `post_archive_cleanup` → `git commit --amend` **仅 tracked=true**。
- [x] **Step 4: Run test to verify it passes** —— 目标绿；`_lib/archive.sh` sha256 不变。
- [x] **Step 5: Defer commit**

### Task 5: 失败语义与断点恢复

**服务 AC-9 / AC-14 / AC-16**

**Files:**
- Modify: `_lib/quick_closeout.sh`
- Test: `tests/integration/test_quick_closeout.bats`

- [x] **Step 1: Write the failing test** —— ① 让 iteration 写入失败 ⇒ exit 3 + `quick closeout failed:`；② archive 成功但记账失败 ⇒ 输出 `partial` + 审计**一行** `outcome=unverified`（只统计 `append_history.py` 写的行）；③ plan 的 `## Acceptance` 为空 ⇒ exit 2（不靠 `archive_gate_check` 顺手拒）；④ `iteration.json` **文件**缺失 ⇒ exit 3（不静默 0）；⑤ 断点注入 `RDDF_QUICK_CLOSEOUT_FAULT=before-cleanup|after-cleanup` ⇒ 重跑后状态与正常路径一致（无重复归档目录 / 无重复剪枝 / 审计不多行）。
- [x] **Step 2: Run test to verify it fails** —— 失败路径未实现。
- [x] **Step 3: Write minimal implementation** —— 每步读回自证；退出码 3 只用于「归档成功但记账失败」；`partial` 与审计写入；故障注入点。
- [x] **Step 4: Run test to verify it passes** —— 目标绿。
- [x] **Step 5: Defer commit**

### Task 6: 守卫（幂等 / 脏工作区 / 逃生阀不继承 / worktree）

**服务 AC-8 / AC-18 / AC-19 / AC-20**

**Files:**
- Modify: `_lib/quick_closeout.sh`
- Test: `tests/integration/test_quick_closeout.bats`

- [x] **Step 1: Write the failing test** —— ① 连跑两次 ⇒ 第二次**不调 `openspec archive`**（替身断言）+ 归档目录数不变 + `iteration.json` mtime 不变；② 非白名单 staged 改动 ⇒ exit 2；③ `SKIP_POST_ARCHIVE_CLEANUP=yes` / `SKIP_ARCHIVE_AUTO_COMMIT=yes` 下两函数**仍被调用**（逃生阀不继承）；④ `project_root != state_root` ⇒ exit 2。
- [x] **Step 2: Run test to verify it fails** —— 守卫未实现。
- [x] **Step 3: Write minimal implementation** —— 幂等短路；脏工作区白名单；环境变量屏蔽；双根断言。
- [x] **Step 4: Run test to verify it passes** —— 目标绿。
- [x] **Step 5: Defer commit**

### Task 7: `SKILL.md` 按 mode 分治 + 单入口

**服务 AC-10 / AC-15**

**Files:**
- Modify: `skills/rdd-quick/SKILL.md`
- Modify: `tests/integration/test_rdd_quick.bats`（保留两条 + 新增一条）
- Modify: `tests/integration/test_rdd_quick_isolation.bats`（`:144` 理由注释）

- [x] **Step 1: Write the failing test** —— ① SKILL.md 正文含 `quick_closeout.sh`；② 既有两条（`generate_tasks_md.py` / `sync_ac_to_proposal.py`）仍绿；③ SKILL.md 内**不存在**「`skills/rdd-quick/**` 写 `iteration.json`」的指令（grep 判豁免句在 mode 分治段内）。
- [x] **Step 2: Run test to verify it fails** —— ①③ 红。
- [x] **Step 3: Write minimal implementation** —— P4 改单入口；Hard Constraints `:253` / `:343` / `:345` / `:347` 按 mode 分治；isolation 注释更新。
- [x] **Step 4: Run test to verify it passes** —— 目标绿 + `bash tests/scripts/check_test_isolation.sh`。
- [x] **Step 5: Defer commit**

### Task 8: 架构文档口径 + delta 校验

**服务 AC-14（delta 部分）**

**Files:**
- Modify: `docs/architecture/v4-pipeline-data-flow.md`（`:466-468` / `:600` / `:601`）
- Verify: `openspec/changes/fix-rdd-quick-closeout-gaps/specs/add-rdd-quick-skill/spec.md`

- [x] **Step 1: Write the failing test** —— `grep -n "dispatch_quick_outcome" docs/architecture/v4-pipeline-data-flow.md` 的三处口径不再互斥（同一写入方）。
- [x] **Step 2: Run test to verify it fails** —— 三处仍互斥。
- [x] **Step 3: Write minimal implementation** —— 三处统一为「归档侧收口入口」。
- [x] **Step 4: Run test to verify it passes** —— `openspec validate fix-rdd-quick-closeout-gaps --strict` 绿；grep 断言绿。
- [x] **Step 5: Defer commit**

### Task 9: 回归

**服务 AC-6 / AC-21**

- [x] **Step 1: Write the failing test** —— 无新增测试；跑既有全量。
- [x] **Step 2: Run test to verify it fails** —— 先跑一次基线（预期因上面改动而红或绿，记录）。
- [x] **Step 3: Write minimal implementation** —— 修回归。
- [x] **Step 4: Run test to verify it passes** —— `./test.sh --gates` + `--quick` 全绿；ADR-0047 D8 四锁 sha256 不变；`check_test_isolation.sh` 通过。
- [x] **Step 5: Defer commit**

## Acceptance

> 唯一真源 = `openspec/changes/fix-rdd-quick-closeout-gaps/proposal.md` 的 `## Acceptance`（21 条）。
> 本计划的任务→AC 映射已在每个 Task 头标注；此处不复制，避免双源漂移。

## 顺序与依赖

```
Task 1 ─┐
Task 2 ─┼─→ Task 3 ─→ Task 4 ─→ Task 5 ─→ Task 6 ─→ Task 7 ─→ Task 8 ─→ Task 9
        │
        └─（Task 1/2 互不依赖，可先做，且各含独立单测）
```

Task 3 依赖 Task 1（收口要传 `plan_path`）与 Task 2（失败路径要写 `unverified` 清理理由）。
