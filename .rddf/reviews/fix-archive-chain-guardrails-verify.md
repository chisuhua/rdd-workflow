# fix-archive-chain-guardrails — Verifier Report

- **Change**: `fix-archive-chain-guardrails`
- **实现 tip**: `916149b9`（分支 `openspec/fix-archive-chain-guardrails`）
- **verdict cache**: `.rddf/state/verifier/.ac-verdict-fix-archive-chain-guardrails.json`（schema v3 · `verification_state=passed` · `failed_acs=[]` · `ac_source=proposal`）
- **ac_fingerprint**: `2f4ab46db935f3d0d6f47f7b515ff60c7d6a2072660ceb9cd01ef37639939158`
- **已用轮次**: 1 / 3
- **判定**: 8 / 8 AC **pass**（0 fail）

## 判据来源

`openspec/changes/fix-archive-chain-guardrails/proposal.md` 的 `## Acceptance` 段（8 条 checkbox，AC-1..AC-8）；与 `.rddf/improvements/fix-archive-chain-guardrails.md` 的 Acceptance 一致。

## 逐条判定 + 证据

| AC | 判定 | 证据（工具 + 命令/输出摘要） |
|---|---|---|
| AC-1（合入前置可见 · 不跑 P3） | pass | ① `bats tests/integration/test_phase25_premerge_probe.bats` → 4 ok：未合入时打印 `merge --no-ff` 可复制命令 + handoff 写 `needs_manual_merge` / `_branch` / `_command`；`archive_premerge_check` 返回 2（非 git）时**不写**字段；已合入清除陈旧字段；worktree 模式同形。② 真实 P2.5 运行（P3 未跑）后 handoff：`needs_manual_merge=True`，`needs_manual_merge_branch=openspec/fix-archive-chain-guardrails`，`needs_manual_merge_command="git -C '/workspace/main/rdd-workflow' merge --no-ff 'openspec/fix-archive-chain-guardrails'"`。③ grep `phase2_5_review.sh`：探针复用 `archive_premerge_check` 三态（rc1 且分支存在 ⇒ 写；rc2 ⇒ 只打印「无法判定」；rc0 ⇒ 清除）。 |
| AC-2（默认口径不变） | pass | ① `git diff 4420339d..916149b9 -- _lib/archive.sh | grep archive_premerge_check` → **无改动行**（判定函数逐字未变）。② `bats tests/integration/test_archive_trunk_gate.bats` → 19 ok。③ 全量回归 `新增失败: 0`（含 `test_archive_with_openspec_tracked_false.bats` / `test_lightweight_branch_and_archive.bats` 的 unmerged P3 ⇒ status 3 + `尚未合入` + `merge --no-ff`、`test_archive_amend_guard.bats`、`test_commit_archive_moves.bats` 全绿）。 |
| AC-3（进度不变量 · 跳过 P2.5） | pass | ① `bats tests/integration/test_p3_entry_refreshes_task_snapshot.bats` → 3 ok：不跑 P2.5、worktree tasks 7/7 ⇒ `iteration.json tasks_done=7`（主仓副本仍 0/7，证明走 `authoritative_root`）；lightweight（无 worktree）变体亦刷新；change 不在 iteration.json ⇒ 保留 `not in iteration.json` warning。② grep `_lib/archive.sh`：`refresh_tasks_snapshot_at_p3` 定义于 :867、`archive_gate_check` 入口 :906 调用；`mark_iteration_archived` 在其后的归档步骤中。 |
| AC-4（cleanup 不污染索引） | pass | `bats tests/integration/test_post_archive_cleanup_staging_scope.bats` → 2 ok：① 仅他人改、sweep 未碰 ⇒ `git diff --cached` 空 + 告警含 `.rddf/improvement-suggestions.md` 与「留待人工处理」；② 同一文件他人改一行 + sweep 改一行 ⇒ index 含 sweep 增量（`[old]` 行已移除）且**不含**他人那行（`other-renamed-by-session`），工作区保留两者。实现：`_pac_stage_sweep_only`（pre-sweep 快照 + `git merge-file -p` 三方合并 + `hash-object`/`update-index`；冲突/缺 blob ⇒ 不暂存 + 告警）。 |
| AC-5（tracked=false 专项） | pass | `bats tests/integration/test_post_archive_tracked_false_index_clean.bats` → 3 ok：lightweight 与 worktree 两条路径跑完整 P3 ⇒ 索引干净；随后真实 `git merge --no-ff` 成功（不再被挡）；下一次人工提交不含他人未提交改动，他人改动仍在工作区。 |
| AC-6（体量门） | pass | ① `python3 -m pytest tests/unit/test_spec_length_gate.py -q` → 8 passed：命中点名 spec id + `requirements[N]` + 当前字符数（501）+ 冻结清单更新指引；冻结匹配 ⇒ rc 0；CLI 缺失 / 非 JSON / 守卫模块缺失 / specs 缺失 ⇒ 可见 skip（rc 2，不静默 pass）。② `bats tests/integration/test_archive_spec_length_gate.bats` → 4 ok：exit 9 + 点名（`demo` / `requirements[0]` / `501` / `字符` / `FROZEN_VERY_LONG`）；归档已落库不回滚（archive 目录存在、iteration archived、handoff `archive_status=archived`）；已归档后重跑 ⇒ 非零且仅一个 archive 目录（不重复归档）；冻结已含 ⇒ exit 0。③ grep `_lib/spec_length_gate.py`：`importlib` 按路径加载 `tests/unit/test_spec_requirement_length.py`，取 `_very_long_for` + `FROZEN_VERY_LONG`（不重写解析）。 |
| AC-7（两路径同形） | pass | 两路径同一组断言：探针（worktree mode 用例 + lightweight 用例）、tasks 刷新（worktree 权威根用例 + lightweight 用例）、cleanup（lightweight e2e + worktree e2e）、体量门（lightweight 用例 + worktree 用例）——全部在 `bats ...` 16 ok 中通过。 |
| AC-8（回归） | pass | ① `BATS_TIMEOUT=120 BATS_TIMEOUT_RETRY=240 ./test.sh --full --regression` → **ALL PASSED**（unit 4835 passed / integration 185 passed / bats 新增失败 0；已知失败 4 为 baseline）。② `./test.sh --gates` → **ALL PASSED**（隔离门 / ruff / mypy strict / doctor structural / markdown drift / ADR shape / openspec validate 185 passed）。③ 指定回归：`test_archive_trunk_gate.bats` 19 ok、`pytest tests/unit/test_spec_length_gate.py` 8 passed、`test_commit_archive_moves.bats` 与 `test_archive_amend_guard.bats` 全量回归全绿。 |

## 失败项与路由建议

无失败项（`failed_acs: []`）。本轮无需路由回 builder / planner。

## 遗留清扫结果（本次范围内）

| 项 | 结果 |
|---|---|
| TODO / FIXME / XXX | 新增代码与测试中 0 处（`git diff` 与未跟踪文件 grep 均空） |
| 半截实现 / 注释掉的代码 | 0 处（4 处护栏实现 + 测试均完整；无注释掉代码块） |
| 临时调试日志 | 0 处（`print`/`echo` 仅用户可见诊断与测试输出） |
| 被 skip 的测试 | 新增测试中 0 处 skip |
| 未替换的 mock | 新增测试中的 `openspec` CLI stub、伪守卫模块、`_very_long_for` 均为有意的测试夹具（隔离在 temp 目录），非临时占位 |
| 临时 fallback | 0 处；`touch_updated_at=False` 与可见 skip 是契约行为而非兜底 |
| 现有断言变更 | 2 处（均有据）：`test_post_archive_cleanup_hook.bats` 的「预脏文件也整份暂存」用例改为「sweep 产生的改动被暂存」（旧断言钉住的正是本 change 要修的 bug）；`test_rdd_quick_isolation.bats` 的 `_lib/archive.sh` sha256 锁按既有先例重锁并注明门判据未变 |

## 备注

- 本 change 的 `openspec/changes/fix-archive-chain-guardrails/` 含 `proposal.md` / `design.md` / `tasks.md`（`skip_specs: true`，无 spec delta）。
- verdict 锚点 `codebase_commit=916149b935d7e5d722f0ab890bbd3f246375c05c` = 实现分支 tip（`git rev-parse openspec/fix-archive-chain-guardrails`）。
