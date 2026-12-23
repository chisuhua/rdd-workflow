# 验收报告 — add-delegate-session-leak-visibility

> 实现分支：`openspec/add-delegate-session-leak-visibility`（tip `b00f473a`）
> worktree：`.rddf/wt/add-delegate-session-leak-visibility`
> 执行模式：worktree
> 已用轮次：**1**（预算 3）
> 判定文件：`.rddf/state/verifier/.ac-verdict-add-delegate-session-leak-visibility.json`（`codebase_commit = b00f473a061678dd939057f8025606e52ca5e39b`，`ac_fingerprint = 6f013b5212addb9522e0adf0f0fac35415558e607b2d323d70b281b0ec9eb75c`）

## 1. 判据来源

`openspec/changes/add-delegate-session-leak-visibility/proposal.md` 的 `## Acceptance` 段 —— **7 条**（AC-1 … AC-7）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（可机判的可见状态）** | **pass** | `pytest tests/unit/test_rddf_session.py -q` ⇒ 61 passed（含 `test_delegate_staleness_signal_a_pair_readable_no_slot` / `signal_a_pair_has_other_workroot` / `signal_b_ledger_terminal_outcome` / `normal_delegate_not_stale` / `pair_active_long_task_not_misjudged` / `test_sessions_show_and_list_stale_delegate`）。`_commands.py::delegate_staleness`：信号(a) pair 可读且本 work_root 无匹配该 sid 的占槽条目；信号(b) `latest_delegate_outcome` 非空 outcome ⇒ stale。`sessions_cmd.py`：list STATE 列 `STALE`，show 增 `effective_state: stale-delegate`（正常 delegate 输出 `active`） |
| **AC-2（gc 只报告不改 state）** | **pass** | `test_sessions_gc_reports_stale_delegate_but_does_not_mutate` ⇒ gc rc=0、stdout 含 `stale delegate sessions: 1` 与 sid；`sessions.json` 记录 `state` 仍 `active`、sha256 前后一致。`_gc_sessions` 仅 try 只读 `coord.list_sessions()` + print |
| **AC-3（V-7 / ADR-0064 D4 不回归）** | **pass** | 既有 `test_delegate_scope_record_is_not_orphaned_by_heartbeat_timeout`（超阈值后 `check_heartbeat_timeouts() == []`）、`test_delegate_scope_record_is_not_reported_in_readonly_scan`、`test_check_heartbeat_timeouts_marks_orphaned`（local 照常转 orphaned）均 passed；`check_heartbeat_timeouts` 中 `execution_scope == "delegate"` 分支未改 |
| **AC-4（fail-open）** | **pass** | `test_delegate_staleness_fail_open_missing_pair_and_ledger` / `fail_open_corrupt_pair`（pair 缺失/损坏 ⇒ 信号 a 不成立）/ `bad_jsonl_line_skipped`（坏行按行跳过）均 passed；`latest_delegate_outcome` 缺失文件返回 `(None, None)`、坏行跳过 ⇒ 信号 b 不成立；两信号皆不成立返回 False |
| **AC-5（只读契约）** | **pass** | `test_sessions_list_show_readonly_sha256`（list/show 前后 `sessions.json` sha256 不变）+ `test_sessions_gc_reports_stale_delegate_but_does_not_mutate`（gc 同样不变）均 passed；新增逻辑均为读取 + 打印，无写状态调用 |
| **AC-6（回归测试与夹具）** | **pass** | `git show --stat b00f473a` ⇒ `tests/unit/test_rddf_session.py` +334 行（13 个新用例）；覆盖信号 a/b、pair idle 残留、pair active/dispatching 长任务不误判、pair/ledger 缺失与损坏、坏 JSONL、local scope 永不 stale、多 delegate 按 `execution_session_id` 匹配、`RDDF_STATE_ROOT` 指向临时 state_root、list/show/gc CLI 与只读 sha256；旧记录无 `execution_scope` 归一化默认 `local` 由既有 `tests/unit/test_session_normalize.py:27` 覆盖；worktree 内 `./test.sh --full --regression` ⇒ bats 新增失败 0、unit 4375 passed / 6 skipped、integration 184 passed |
| **AC-7（门）** | **pass** | `pytest tests/unit/test_rddf_session.py -q` ⇒ 61 passed；`./test.sh --gates` ⇒ ✅ ALL PASSED（含 openspec validate --all 182 passed / 0 failed）；`./test.sh --full --regression` ⇒ ✅ ALL PASSED（EXIT=0，bats 新增失败 0）；`pytest tests/unit/test_generate_full_proposal_corpus.py -q` ⇒ 2 passed（improvement 正文未改 ⇒ 无需刷新语料快照） |

## 3. 全量验证（worktree `./test.sh --full --regression`，归档前门）

- ✅ ALL PASSED（EXIT=0）：bats regression 新增失败 `0`；pytest unit 4375 passed / 6 skipped；pytest integration 184 passed；coverage baseline gate 在 linked worktree 下为 advisory（`⚠️ ... ratchet not verified here` + `✅ OK`）。

## 4. 实施期注记

- 改动：`skills/rddf-session/scripts/rddf_session_pkg/_commands.py`（`_pair_slot_occupant` 三态化 + `_ledger_file()` + 只读 `delegate_staleness(session)`）、`_lib/cli/sessions_cmd.py`（list STATE `STALE` / show `effective_state: stale-delegate` / gc 计数报告）、`skills/rddf-session/SKILL.md`（stale-delegate 只读派生说明）、`tests/unit/test_rddf_session.py`（+13 用例）；`.openspec.yaml`（`skip_specs: true`）。
- 排除心跳（ADR-0064 D4 / V-7）：`delegate_staleness` 不读 `last_heartbeat`。
- P2.5 用户显式选择 `1) merge`（HARD pause 未被代拍板）。
- 归档期（`openspec_tracked=false`）：先删主仓未跟踪 `.rddf/plans/add-delegate-session-leak-visibility.md`（worktree 副本已随分支提交），再 `git merge --no-ff openspec/add-delegate-session-leak-visibility` 合入 master，然后 `phase3_archive.sh`。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 | 无（`review-debt: found=0`） |
| 临时调试日志 / print | 无新增 |
| 被 skip 的测试 / 未替换的 mock | 无新增 skip/mock |
| 临时 fallback | 无 |
| 范围外 | 未改 `sessions_schema.json` / `_types.py` 状态枚举 / `check_heartbeat_timeouts` / `production` 消费方；未做自动回收；已知残留（active delegate 阻塞 `create_session` / parent 查找）按 proposal 另案 backlog |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 7/7 AC pass
