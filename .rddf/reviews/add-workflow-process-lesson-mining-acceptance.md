# add-workflow-process-lesson-mining — 验收报告

> 验收角色：verifier（主会话，role `general`）
> 验收对象：分支 `openspec/add-workflow-process-lesson-mining` 的 tip `67c1e6d153b9d47f1c632ea26a646bed40995330`（已合入 master）
> 已用轮次：**1 / 3**（`RDDF_VERIFIER_MAX_LOOPS`）
> 记账落点：`.rddf/state/verifier/.ac-verdict-add-workflow-process-lesson-mining.json`
> （`schema_version: 3`、`verification_state: passed`、`failed_acs: []`、`ac_fingerprint: 6c2634cf…`）
> 共享审计 `.rddf/state/verifier/.ac-verification.jsonl` 已追加 1 行。
>
> 注：AC-11 指定的证据段文件 **`.rddf/reviews/add-workflow-process-lesson-mining-verify.md`** 是
> **立项期复盘证据基线**（确认时点 2026-12-27，非验收判定）——本报告与它分离，不复用/不覆盖。

## 一、判据来源

- 优先级 2：`openspec/changes/add-workflow-process-lesson-mining/proposal.md` 的
  `## Acceptance` 11 条（与 `.rddf/improvements/add-workflow-process-lesson-mining.md` 一致）。
- 优先级 1（用户口头）：自主推进直到归档；`git push` 仍需用户确认。

## 二、逐条判定

| AC | 判定 | 关键证据（工具可复核） |
|---|---|---|
| AC-1 `mine_workflow_signals.py` 存在 + 4 个检测器（判定口径固定）+ 每条候选带定位 | **pass** | `grep -n '^def detect_'` ⇒ `:88 detect_stage_dangling` / `:110 detect_verifier_without_builder` / `:138 detect_phase_retry` / `:195 detect_handoff_churn`；`DETECTORS` 四元组 `:30`；CLI 片段跑 `rddf_session_events_fragment` ⇒ `counts={'stage_dangling': 3, 'verifier_without_builder': 1, ...}` 且每条 Finding 含 `session_id`/`kind`/`ts`/`owner`（phase_retry 的 detail 列各次 session_id@ts + count；handoff_churn 的 detail 列 tool 名@ts） |
| AC-2 `selftest.sh` 4 新检测器各被夹具触发 + 既有 7 文本检测器断言仍通过 | **pass** | `bash skills/session-lesson-mining/scripts/selftest.sh` ⇒ 输出含 `✓ stage_dangling: 4 · ✓ verifier_without_builder: 1 · ✓ phase_retry: 1 · ✓ handoff_churn 不误报（无 db ⇒ skip）` + `✓ handoff_churn: 1（会话库 session_part tool 行 3 次往返）` + 末行 `自测通过`；bats `ok 1` 断言 7 个文本检测器 `✓ d:` 标记全在 |
| AC-3 干净 `events.jsonl` ⇒ 4 检测器输出均为空 | **pass** | `tests/fixtures/workflow_signals/clean/events.jsonl`（started/completed 成对、verify 有父、同 owner 同 kind 单次）+ 单测 `test_clean_fixture_yields_no_workflow_findings_at_all`；bats `ok 11` 断言 clean 的 4 个 hits 均 `== []` |
| AC-4 P6 不直写 improvements：源码无路径字面量 + 运行前后目录清单相同 | **pass** | `grep -rn "\.rddf/improvements" skills/session-lesson-mining/scripts/*.py` ⇒ 无命中；bats `ok 14` 断言运行前后 `ls .rddf/improvements` 逐项相同 |
| AC-5 缺/空/畸形/截断输入不崩溃 + 退出码固定 + skip 写原因 | **pass** | bats `ok 12`：缺 state 目录 / 缺 `sessions.json` / 行内畸形 JSON / 空 `events.jsonl` ⇒ `status == 0`、输出含 `skip`、JSON `skipped` 非空（绝不写「无问题」） |
| AC-6 只读 + 幂等（两次输出逐字节一致） | **pass** | bats `ok 13`：`find ... sha256sum` 前后相同；两次 `--format json` 输出 `cmp` 相同；`load_events`/detectors 只读文件与 `sqlite3 mode=ro` 连接 |
| AC-7 4 个判据各为单一纯函数 `(state_dir: Path) -> list[Finding]` + 单测直接调用 + 真实片段红/合成正例绿 | **pass** | `inspect.signature`：3 个 `(state_dir: 'Path') -> 'list[Finding]'`、`detect_phase_retry(state_dir, window_hours=24)`、`detect_handoff_churn(state_dir, *, db_path=None, window_hours=24, handoff_dir=None)`（默认 kwarg 兼容单参调用）；单测 `tests/unit/test_mine_workflow_signals.py` ⇒ **11 passed**（importlib 直接加载模块调函数，不经 CLI/bats）；真实片段 `rddf_session_events_fragment` 红（stage_dangling 3 / verifier 1）、`clean` 绿 |
| AC-8 `SKILL.md` description 与 P6 一致 + `Invoke when` 接受两类产物 | **pass** | `skills/session-lesson-mining/SKILL.md` frontmatter：`Invoke when` 第 2 条含「**可机判的测试**（bats 用例）**或**改进提案候选清单」；bats `ok 15` 断言 `改进提案候选清单`、`### P6`、`可机判的测试` 三处命中 |
| AC-9 fixtures 只含结构字段 + 文件头注明来源与日期 | **pass** | 单测 `test_workflow_signals_fixture_only_structural_fields`（context 键白名单、无 `message` 键、无绝对路径值；`_meta.source/captured_at`；README 含 2026-12-27 + 来源）⇒ 11 passed 之一；复用片 `rddf_session_events_fragment` 已由上一 change 同型断言覆盖 |
| AC-10 `selftest.sh` / `SKILL.md` / `test_session_lesson_mining.bats` 改动为追加（既有断言保留） | **pass** | `git diff --numstat 7fdfa7f0..67c1e6d1` ⇒ `selftest.sh 48/0`、`test_session_lesson_mining.bats 92/0`（**纯追加，0 删除**）；`SKILL.md 26/3`（3 行删除为 AC-8 要求的 description 改写，7 个检测器字面量/既有断言未动，bats `ok 1` 仍断言 7 检测器标记） |
| AC-11 本机实时基线记入 `.rddf/reviews/add-workflow-process-lesson-mining-verify.md` 证据段并注明确认时点（非 AC） | **pass** | 该文件存在（立项期 2026-12-27 落盘）：`悬空 stage = 33` / `stage_verify 无父 8/15` / `handoff tool 调用 94+45`（§0 速览 + §3.2 明细）；本报告不覆盖该文件 |

## 三、失败项与路由建议

无失败项（11/11 pass）。

## 四、遗留清扫复核（验证顺序第 5 步）

- 本次改动文件（`mine_workflow_signals.py` / `selftest.sh` / `SKILL.md` / `README.md` / 新测试 / fixtures）
  grep `TODO|FIXME|XXX|HACK|breakpoint|pdb` ⇒ 无。
- 无注释掉的代码块；tests 无 `skip`（bats 既有 3 个真库用例按其 `skip 原因` 语义保留）。
- 无半截实现：`tasks.md` 6/6 勾选（plan 31 checkbox 全勾）；`phase2_5_review.sh` 报
  `实现状态：tasks 6/6（已完成）`、`review-debt: found=0`。
- 验证顺序 1–3 已跑：`./test.sh --gates` 全绿；单测 11 passed；bats 15/15；selftest 绿；
  全量回归 `./test.sh --full --regression` ⇒ `新增失败: 0` / `✅ ALL PASSED`（EXIT=0；
  unit 4605 passed 7 skipped / integration 184 passed）。
- 范围外观察（未修，已还原）：`_lib/post_flow_wrap.sh` 被 `test_rdd_boot_brief_rename.bats`
  的 `install.sh --global` 沙箱测试脏写 ⇒ 已 `git checkout --` 还原（与本次 change 无关）。

## 五、已用轮次

1 / 3。
