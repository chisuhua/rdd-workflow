# fix-rddf-session-phase-lifecycle-consistency — 验收报告

> 验收角色：verifier（主会话，role `general`）
> 验收对象：分支 `openspec/fix-rddf-session-phase-lifecycle-consistency` 的 tip `dc54302b5b06de26263bfdc765ace0f2dd392880`（已合入 master）
> 已用轮次：**1 / 3**（`RDDF_VERIFIER_MAX_LOOPS`）
> 记账落点：`.rddf/state/verifier/.ac-verdict-fix-rddf-session-phase-lifecycle-consistency.json`
> （`schema_version: 3`、`verification_state: passed`、`failed_acs: []`、`ac_fingerprint: f13d25cc…`）
> 共享审计 `.rddf/state/verifier/.ac-verification.jsonl` 已追加 1 行。
> 完整性校验：`--validate-cache-for-archive` / `is_cache_fresh` 见第六节。

## 一、判据来源

- 优先级 2：`openspec/changes/fix-rddf-session-phase-lifecycle-consistency/proposal.md` 的
  `## Acceptance` 10 条（与 `.rddf/improvements/fix-rddf-session-phase-lifecycle-consistency.md`
  的 `## Acceptance` 一致）。
- 优先级 1（用户口头）：连续推进到验收归档；`git push` 仍需用户确认。

## 二、逐条判定

| AC | 判定 | 关键证据（工具可复核） |
|---|---|---|
| AC-1 四条终态入边都落 `phase_completed`，context 含 `session_id`/`kind`/`owner_opencode_session_id`/`end_reason` | **pass** | `_commands.py:351` `_emit_terminal_event`，调用点 `:418`（`update_session_status`）、`:545`（`check_heartbeat_timeouts`）、`:588`（`abandon`）；close hook 手写 append 已删（改由 `update_session_status` 统一落）。单测 `tests/unit/test_rddf_session_terminal_events.py` ⇒ **7 passed**（含超时 orphaned / abandon / failed / completed 四边，逐条断言 context 的 `kind` / `owner_opencode_session_id` / `end_reason`）；bats `tests/integration/test_rddf_session_phase_lifecycle.bats` ⇒ `ok 1`（close hook 落 1 条 `phase_completed`，context 断言同上） |
| AC-2 幂等：预置 `phase_completed` 后再次回收 ⇒ 仍 1 条 | **pass** | 单测 `test_timeout_idempotent_when_event_exists`（7 passed 之一）：预置 1 条后 `check_heartbeat_timeouts()` ⇒ 该 sid 的 `phase_completed` 计数仍为 1；bats `ok 1` 断言 close hook 后 `len(done) == 1` |
| AC-3 `check_heartbeat_timeouts(readonly=True)` 字节不变 | **pass** | 单测 `test_heartbeat_timeout_readonly_writes_nothing`：`sessions.json` 前后字节相等、`events.jsonl` 未创建 |
| AC-4 事件写入失败不阻断状态面 | **pass** | 单测 `test_heartbeat_timeout_event_write_failure_does_not_block`：`events.jsonl` 为目录（append 抛 `IsADirectoryError`）⇒ 返回 `[sid]` 不抛错、状态面仍 `orphaned` |
| AC-5 两面一致性核对函数在一致性夹具上 终态数 == 有 `phase_completed` 数；历史存量如实报告缺项（本机基线 82） | **pass** | `python3 -m _lib.rddf_session_consistency tests/fixtures/rddf_session_consistency` ⇒ `terminal_count=4, with_phase_completed_count=4, missing_count=0`；对真实 `.rddf/state`（主仓）⇒ `terminal_count=106, with_phase_completed_count=24, missing_count=82`（如实报告，不声称已修复历史）；单测 `test_historical_fragment_reports_missing_honestly`（missing=3）与 `test_consistent_fixture_zero_missing` 等 7 passed |
| AC-6 `stage_verify` 缺父 ⇒ `phase_started` context `parent_missing: true` + stdout 可见提示 | **pass** | `rddf_session_hooks.sh:427` `parent_missing = bool(parent_kind) and parent_id is None`；`:449-450` stdout 打印 `⚠️ parent_missing: …`；`:464` `extra_context={"parent_missing": True}`；bats `ok 2`（无 active builder ⇒ `parent_missing is True` + output 含 `parent_missing`）、`ok 3`（有 active builder ⇒ 不标） |
| AC-7 可机判两面一致性核对入口（函数或 CLI），输入 state 目录输出逐 session 对照 + 缺项计数 | **pass** | `_lib/rddf_session_consistency.py::check_consistency(state_dir)`（单测直接调用：`tests/unit/test_rddf_session_consistency.py` 7 passed）；CLI `python3 -m _lib.rddf_session_consistency <state_dir>` 输出 JSON（`test_cli_entry_prints_json` 断言 `json.loads` + `missing_count==0`） |
| AC-8 fixtures 只含结构字段，不含正文/命令/绝对路径，文件头注明来源与日期 | **pass** | 单测 `test_fixture_only_structural_fields`（`ALLOWED_SESSION_KEYS` / `ALLOWED_CONTEXT_KEYS` 白名单、无 `message`、无 `/` 前缀值）与 `test_fixture_header_has_source_and_date`（README 含 `2026-12-27` + 来源；`events.jsonl` 首行 `_meta.source/captured_at`）⇒ 7 passed 之一 |
| AC-9 `.rddf/state/` 仍被 gitignore + `session-lesson-mining` P4 写明流程状态类走 `tests/fixtures/` 片段 | **pass** | `git check-ignore .rddf/state/events.jsonl` ⇒ 命中（输出 `.rddf/state/events.jsonl`，rc=0）；`skills/session-lesson-mining/SKILL.md:127` 写明「`tests/fixtures/` 下的**有界片段**（只含结构字段），**不**依赖 `git archive` 快照」；bats `ok 4` |
| AC-10 `test_workflow_synthesizer_events.py` 未经修改仍全绿 | **pass** | `git diff --name-only e968d204..HEAD -- tests/unit/test_workflow_synthesizer_events.py` 输出 0 行（未改）；`python3 -m pytest tests/unit/test_workflow_synthesizer_events.py -q` ⇒ **18 passed** |

## 三、失败项与路由建议

无失败项（10/10 pass）。

## 四、遗留清扫复核（验证顺序第 5 步）

- 本次改动文件（`_commands.py` / `rddf_session_hooks.sh` / `SKILL.md` / `_lib/rddf_session_consistency.py` /
  新测试 / fixtures）grep `TODO|FIXME|XXX|HACK|breakpoint|pdb` ⇒ 无。
- 无注释掉的代码块、无被 skip 的测试（`tests/unit/test_rddf_session_consistency.py` 的 `test_repo_state_reports_shape_if_present` 在无 `.rddf/state` 时 skip 并在 reason 写明 `no local .rddf/state`；main repo 有 state ⇒ 实跑通过）。
- 无半截实现：`tasks.md` 6/6 勾选，plan 31 个 checkbox 全勾；`phase2_5_review.sh` 报 `实现状态：tasks 6/6（已完成）`、`review-debt: found=0`。
- 验证顺序 1–3 已跑：`./test.sh --gates` 全绿（主仓 merge 前）；单测 32 passed（3 文件）；bats 4/4；归档前全量回归 `./test.sh --full --regression` ⇒ `新增失败: 0` / `✅ ALL PASSED`（EXIT=0；unit 4595 passed 7 skipped，integration 184 passed，bats regression 0 新增失败）。
- 范围外观察（未修，已还原）：全量回归后 `_lib/post_flow_wrap.sh` 被 `test_rdd_boot_brief_rename.bats` 的 `install.sh --global` 沙箱测试经 `$HOME/.agents/skills/_lib` symlink 脏写 ⇒ 已 `git checkout -- _lib/post_flow_wrap.sh` 还原，未纳入提交（与本次 change 无关，仅记录）。
- 备注：实施期发现测试面的两处必然连带改动已随本 change 提交 —— ① `tests/unit/test_full_pipeline_e2e.py` 的合成「子阶段噪音」事件由 `phase_completed` 改为 `phase_heartbeat`（close 终态补事件改幂等后不再会追加第二条）；② `docs/migration/session-identity-field-rename.md` 的 C 计数复基（C1 27 / C2 14 / C5 378，合计 434）。

## 五、已用轮次

1 / 3。
