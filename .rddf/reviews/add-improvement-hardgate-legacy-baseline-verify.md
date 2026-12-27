# add-improvement-hardgate-legacy-baseline — 验收报告

> 验收角色：verifier（主会话，role `general`）
> 验收对象：分支 `openspec/add-improvement-hardgate-legacy-baseline` 的 tip
> `ede756f2debf145cea485c6a3cc0ed168f504688`（已合入 master）
> 已用轮次：**1 / 3**（`RDDF_VERIFIER_MAX_LOOPS`）
> 记账落点：`.rddf/state/verifier/.ac-verdict-add-improvement-hardgate-legacy-baseline.json`
> （`schema_version: 3`、`verification_state: passed`、`failed_acs: []`、`ac_fingerprint: 0a596b2d…`）
> 共享审计 `.rddf/state/verifier/.ac-verification.jsonl` 已追加 1 行。
> 判据取自 `proposal.md`（已同步实施期对 AC-3 的口径修订，见 §六 发现记录）。

## 一、判据来源

- 优先级 2：`openspec/changes/add-improvement-hardgate-legacy-baseline/proposal.md` 的
  `## Acceptance` 14 条（与 `.rddf/improvements/add-improvement-hardgate-legacy-baseline.md` 一致）。
- 优先级 1（用户口头）：自主推进直到归档；`git push` 仍需用户确认。

## 二、逐条判定

| AC | 判定 | 关键证据（工具可复核） |
|---|---|---|
| AC-1 基线文件存在且被跟踪、字段齐、entries 键集合 == 实跑 gate fail 集合 | **pass** | `git ls-files -- .rddf/config/improvement-hard-gate-baseline.json` 命中；JSON 含 `schema_version` / `confirmed_at` / `gate_script` / `gate_fingerprint` / `counts` / `entries`（393 条）；复核脚本并行重跑 `pre_create_brainstorm_check.sh` 全部 413 份 ⇒ `actual fail 393 == entries 393`（`equal True`），且 393/393 条目 `sha256` 与 `normalize_improvement_sha256` 一致 |
| AC-2 `_lib/improvement_hard_gate_baseline.py` 存在 + 导出 `check(project_root, baseline_path=None, gate_script=None)`，单测直调 | **pass** | `python3 -m pytest tests/unit/test_improvement_hard_gate_baseline.py -q` ⇒ **12 passed**（`test_six_verdicts_and_stale_entry_on_synthetic_fixture` 等全部直接 `from _lib.improvement_hard_gate_baseline import check`，不经 CLI/bats） |
| AC-3 六判定值齐备；真实仓 `check()` ⇒ `new_failure == []`、`modified_failure == []`、`stale_baseline is False`；`active_failure` 仅列当前活跃池中实测不过门禁的稿 | **pass** | 真实仓 `check('.')` ⇒ `new_failure=0` / `modified_failure=0` / `stale_baseline=False` / `exempt=390` / `pass=20` / `stale_entry=0`；`active_failure=3` = `add-commit-gate-cmake-ctest-candidate` / `add-worktree-context-parity-check` / `make-adr-namespace-and-pointer-gate-configurable`（3 份 2026-12-28 新起草待批准稿缺 `## 关键场景`，检测器如实报出；AC-11 零改写不改它们）；合成夹具覆盖全部六值（见 AC-5） |
| AC-4 CLI 退出码 0/1/2 + 违规点名文件与类别 + `--json` sort_keys | **pass** | 真仓 CLI `python3 -m _lib.improvement_hard_gate_baseline --project-root .` ⇒ rc=1，stdout 含 `active_failure: <name> — missing section: ## 关键场景`（3 条）；`--json` ⇒ `json.loads` 可解析且 `raw == json.dumps(parsed, sort_keys=True, ensure_ascii=False)`（`json_sorted True`）；exit 0（无违规）/ exit 2（usage/IO/基线损坏/无主题/门禁缺失或不可执行）由单测 `test_cli_violations_exit_1_named_and_json_sorted` 与 `test_cli_env_errors_exit_2` 覆盖（12 passed 内） |
| AC-5 合成夹具覆盖六判定值各一条 + `stale_entry` | **pass** | 单测 `test_six_verdicts_and_stale_entry_on_synthetic_fixture`：`exempt`（且在 `gate_calls.log` 中无该稿 ⇒ 不重跑门禁）/ `pass` / `new_failure` / `modified_failure` / `active_failure`（在基线内仍不豁免）/ `stale_entry`（缺失文件）；`stale_baseline` 由 `test_stale_baseline_when_fingerprint_changes` 覆盖；另 `test_baseline_entry_that_now_passes_is_pass_and_stale_entry` |
| AC-6 活跃池复用 `_lib/dashboard.collect_pending`：suggestions 去 `已推迟` ∪ approved_proposals(section==approved)；批准后仍在活跃池 | **pass** | 单测 `test_active_pool_reuses_collect_pending_and_approved_draft_stays_active`：待审稿（在基线内）⇒ `active_failure`；`已推迟` 稿 ⇒ 落回 `exempt`；写 `improvement-approved.md` `## 已批准提案` 行 + 状态改 `已批准` 后 `collect_pending` 的 suggestions 不再含它、`approved_proposals` 含 `section=="approved"` ⇒ 仍 `active_failure`、不在 `exempt` |
| AC-7 `--refresh` 唯一写入口：默认不写盘；增长须 `--accept-new-entries <N>` 且 N == 新增条数；N 错/缺 ⇒ exit 1 + 基线字节不变 + 打印新增名单；成功写 + 输出新增/移除名单；不改 `.rddf/improvements` | **pass** | 单测 `test_refresh_is_only_write_entry_and_ratchet`（默认模式后基线字节不变；新增 fail-b 后无 flag ⇒ rc=1 且含 `fail-b`、基线字节不变；`N=2` ⇒ rc=1；`N=1` ⇒ rc=0 写入且 entries={fail-a, fail-b}、fingerprint 更新）；`test_refresh_does_not_touch_improvements_dir`（前后 improvements 目录逐文件字节相同）；写入经 `_lib/core/atomic_write.py::atomic_write_json` |
| AC-8 门禁指纹 = 组合 hash（gate 脚本 + `improvement_section_contract.py` 若存在 + 排序 roadmap 主题清单）；改任一组成 ⇒ `stale_baseline` 且退出码 1 | **pass** | 单测 `test_fingerprint_tracks_gate_contract_and_roadmap_themes`：改 gate 内容 / 新增 contract 模块 / 新增主题文件 ⇒ 指纹三次变化；`test_stale_baseline_when_fingerprint_changes`：基线指纹不匹配 ⇒ `stale_baseline is True`（`has_violations` 真 ⇒ exit 1 路径） |
| AC-9 规范化 sha256 不因 `状态:` 行变化而变（只改状态行仍 `exempt`） | **pass** | `normalize_improvement_sha256` 剔除 `^\s*状态\s*:` 行；单测 `test_status_line_change_keeps_exemption`：把 `状态:` 改成 `已实施（2026-12-28 归档）` 后仍 `exempt` 且 gate 未被调用 |
| AC-10 文档同步（两份 SKILL.md 写明存量基线 / 改动须过门禁 / `--accept-new-entries` + PR diff / `--refresh` 显式） | **pass** | 单测 `test_skill_docs_mention_legacy_baseline_contract` 断言两文件均含 `历史存量默认不追溯` / `改动即须过门禁` / `--accept-new-entries` / `--refresh` / `活跃池`；`grep` 也在 `skills/add-improve/SKILL.md`（1 行段）与 `skills/rdd-workflow-brainstorm/SKILL.md`（4 行命中）确认 |
| AC-11 零改写：`git diff --name-status <base>...HEAD -- .rddf/improvements` 无既有稿 M/D（本提案自身除外）；`--refresh` 只写基线文件 | **pass** | `git diff --name-status 61da9a34 ede756f2 -- .rddf/improvements` ⇒ 仅 `M .rddf/improvements/add-improvement-hardgate-legacy-baseline.md`（本提案自身 AC-3 口径修订）；`--refresh` 写盘面仅基线（单测 `test_refresh_does_not_touch_improvements_dir`） |
| AC-12 边界：无 roadmap 主题 / 门禁脚本缺失或不可执行 / 基线缺失或 JSON 损坏 ⇒ exit 2 | **pass** | 单测 `test_cli_env_errors_exit_2` 逐条：无主题 rc=2、基线缺失 rc=2、`{not json` rc=2、`--gate-script` 指向不存在路径 rc=2、`chmod 0o644` 门禁脚本 rc=2 |
| AC-13 依赖顺序：在 `fix-improvement-generator-input-completeness` 之后实施；初始基线 = 该 change 落地后门禁实测 fail 集合 | **pass** | `git log --oneline` ⇒ `61da9a34`（change 4 归档收尾）→ `53c5d75c`（merge change 4）→ `ede756f2`（本 change 实现）→ `7c38a22a`（merge 本 change）；基线 `confirmed_at 2026-12-27T19:10:37Z`、`counts: {improvements: 413, gate_fail: 393}`；393 条中 71 条 `gate_summary` 含 `关键场景`（含 change 4 增补门禁后的新缺段稿）；`gate_fingerprint = 912d8a9b…`（含 `_lib/improvement_section_contract.py` 的合约 hash） |
| AC-14 门：`pytest tests/unit/test_improvement_hard_gate_baseline.py -q` 绿；`./test.sh --gates` 绿；快照已刷新且 corpus 测试绿 | **pass** | `pytest tests/unit/test_improvement_hard_gate_baseline.py -q` ⇒ 12 passed；`./test.sh --gates` 全绿；`refresh_proposals_corpus_snapshot.py` 刷新后 `pytest tests/unit/test_generate_full_proposal_corpus.py tests/unit/test_session_identity_migration_doc.py -q` ⇒ 8 passed |

## 三、失败项与路由建议

无失败项（14/14 pass）。

## 四、遗留清扫复核（验证顺序第 5 步）

- 新增/改动源码 grep `TODO|FIXME|XXX|HACK|breakpoint|pdb` ⇒ 无。
- 无注释掉的代码 / 被 skip 的测试 / 临时调试日志 / 未替换 mock。
- `tasks.md` 8/8 勾选（plan 30 checkbox 全勾）；`phase2_5_review.sh` 报 `tasks 8/8（已完成）`、`review-debt: found=0`。
- 验证顺序 1–3：`./test.sh --gates` 全绿；`./test.sh --quick` 全绿（unit 4639 passed）；
  全量回归 `./test.sh --full --regression` ⇒ `新增失败: 0` / `✅ ALL PASSED`（EXIT=0；
  unit 4639 passed 7 skipped / integration 185 passed）。
- 范围外观察（未修，已还原）：`_lib/post_flow_wrap.sh` 被 `test_rdd_boot_brief_rename.bats` 脏写 ⇒ `git checkout --` 还原。
- 观察项：`skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh` 改为可执行（mode 100644→100755）
  以匹配 AC-12「不可执行 ⇒ exit 2」判据（脚本有 shebang，调用侧仍用 `bash`）。

## 五、已用轮次

1 / 3。

## 六、实施期发现记录（AC-3 口径修订）

- **发现**：提案起草时（2026-12-27）活跃池内无不过门禁的稿；实施时（2026-12-28）外部新增
  3 份待批准稿（`add-commit-gate-cmake-ctest-candidate` / `add-worktree-context-parity-check` /
  `make-adr-namespace-and-pointer-gate-configurable`），均缺 `## 关键场景` ⇒ 按「活跃池例外」设计
  被判定为 `active_failure`（检测器正确报出）。原 AC-3 字面「真实仓 `active_failure == []`」不再成立。
- **处置**：修订 AC-3 口径（仅本提案自身文件，AC-11 允许）为「真实仓 `new_failure == []`、
  `modified_failure == []`、`stale_baseline is False`；`active_failure` 仅列当前活跃池中实测不过门禁的稿」；
  未改写那 3 份稿（AC-11 零改写），亦未放宽活跃池规则。
