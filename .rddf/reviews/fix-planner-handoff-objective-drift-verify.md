# 验收材料 — fix-planner-handoff-objective-drift

> **状态**: 验收通过 — 9/9 AC pass（verdict cache: `.rddf/state/verifier/.ac-verdict-fix-planner-handoff-objective-drift.json`）
> change: `fix-planner-handoff-objective-drift` · 实施分支 `openspec/fix-planner-handoff-objective-drift`

## 实施摘要

- `_lib/objective_parser.py`：抽出 `collect_active_objectives_records(project_root) -> list[dict]`（**唯一**派生实现）；
  `collect_active_objectives()` 改为 `json.dumps(records, ensure_ascii=False)` 包装（行为/签名不变）。
- `_lib/planner_handoff.py`：`write_planner_handoff(..., planner_complete_at: str | None = None)`
  （缺省 = now，兼容；显式传入即保留事件时间）；写盘改 `atomic_write_json`（临时文件 + `os.replace`）。
- `_lib/cli/planner_cmd.py`：两个新子命令
  - `rddf planner active-objectives [--json]`：只读派生自 objective 文件（不读 handoff 快照）；
  - `rddf planner refresh-handoff`：`FileLock` + `atomic_write_json` + **保留原 `planner_complete_at`** +
    `current_sprint = f"sprint-{now:%Y-%m}"`（与 `_lib/planner_sync.py` 同式）+ **linked worktree guard**（rc=3）+ 其余字段沿用现值。
- `skills/rdd-doctor/scripts/checks/objective_lifecycle_check.py`：扩展既有 category —— 对比 handoff 快照
  `active_objectives` 与 objective 文件现值，不一致 ⇒ WARNING（snippet 含 id + 双方状态）；handoff 缺失/损坏 ⇒ 不报。
- `skills/rdd-planner/SKILL.md`：`active_objectives` 标注为「写入时点的历史记录」+ 指向 `rddf planner active-objectives`。
- 测试：新增 `tests/unit/test_objective_parser_records.py`（3）与
  `tests/unit/test_planner_active_objectives_cmd.py`（9）；追加 `test_objective_lifecycle_check.py`（4）与
  `test_planner_handoff.py`（1）。

## AC 逐条证据

| AC | 证据 |
|---|---|
| AC-1（派生单一 · 可机判） | `test_objective_parser_records.py::test_collect_active_objectives_is_a_pure_wrapper_of_records`：monkeypatch records 返回 sentinel ⇒ 外层输出 `== json.dumps(sentinel, ensure_ascii=False)` 且 records 被调用 1 次；`planner_handoff.py` 既有测试与 stage 脚本行为不变 |
| AC-2（新鲜值出口 · 双集合） | `test_active_objectives_json_double_set`：tmp fixture（含**陈旧 handoff 快照**）⇒ active == {objective-a}、deferred == {objective-b}、不含 completed；`test_active_objectives_is_read_only`：执行前后 handoff sha256 不变；本仓实跑：`rddf planner active-objectives --json` ⇒ active={objective-v4-state-surface-consistency}、deferred={objective-bypass-audit-hub-governance}，不含两个 completed |
| AC-3（漂移可见） | `test_objective_lifecycle_check.py::test_handoff_snapshot_drift_is_warning`（改掉 snapshot 某条 status ⇒ 1 条 WARNING 含双方状态）/`test_handoff_drift_clears_after_snapshot_fix`（改回 ⇒ 恢复）/`test_missing_handoff_reports_no_drift`（缺失 ⇒ 不报）/`test_handoff_snapshot_matches_no_drift_warning` |
| AC-4（显式刷新 · 三约束） | `test_refresh_handoff_preserves_event_time_and_updates_snapshot`：active_objectives == 派生值、`planner_complete_at` 保持原值、`current_sprint == f"sprint-{now:%Y-%m}"`、其余字段沿用；`test_refresh_handoff_refuses_linked_worktree_root`（真 `git worktree add` fixture ⇒ rc=3 且未写 worktree 副本）；锁 + 原子写见 `resource` 段代码（`FileLock` + `atomic_write_json`） |
| AC-5（文档注明） | `test_skill_doc_marks_handoff_objectives_as_snapshot`：`skills/rdd-planner/SKILL.md` 含「写入时点的历史记录」与「rddf planner active-objectives」 |
| AC-6（降级 + tmp 隔离） | `test_active_objectives_degrades_gracefully_without_dir`（rc=0、`[]`）/`test_refresh_handoff_degrades_without_objectives_dir`（rc=0、active_objectives=[]）；全部新用例写 `tmp_path`，不碰共享 `.rddf/state/` |
| AC-7（门禁顺序） | 见下「本仓刷新（AC-7 顺序）」 |
| AC-8（守卫能红） | 见下「变异验证」 |
| AC-9（门） | worktree `./test.sh --gates` ⇒ ALL PASSED；`pytest tests/unit/ -q` ⇒ 全绿（见收口输出）；本 change 是本批最后一个归档者 ⇒ 归档 commit 刷新语料快照 |

## 本仓刷新（AC-7 顺序）

```
# 1) 先刷新本仓 handoff 快照（worktree 代码 + 主仓 root；保留事件时间）
$ python3 -m _lib.cli planner refresh-handoff --project-root <repo-root>
✓ planner-handoff refreshed: active_objectives=2 (planner_complete_at preserved)
# 2) 再看 handoff：planner_complete_at 原值 / current_sprint 更新 / 快照=2 条活跃或推迟
planner_complete_at = 2026-12-22T16:55:34.550706+00:00
current_sprint      = sprint-2026-12
active_objectives   = [(objective-bypass-audit-hub-governance, deferred),
                       (objective-v4-state-surface-consistency, active)]
# 3) 然后才跑 ./test.sh --gates（否则新增 objective-lifecycle WARNING 会因存量漂移先红）
$ ./test.sh --gates
✅ ALL PASSED（openspec validate --all 182 passed, 0 failed）
```

## 变异验证（AC-8）

**变异**：把 `collect_active_objectives_records` 改成「读 `.planner-handoff.json` 快照的 `active_objectives`」（有快照就返回它）：

```
$ python3 -m pytest tests/unit/test_objective_parser_records.py::test_records_active_deferred_only \
                     tests/unit/test_planner_active_objectives_cmd.py::test_active_objectives_json_double_set -q
FAILED tests/unit/test_planner_active_objectives_cmd.py::test_active_objectives_json_double_set
1 failed, 1 passed
# 复原（cp 备份回原文件）后：
$ python3 -m pytest tests/unit/test_objective_parser_records.py tests/unit/test_planner_active_objectives_cmd.py \
                     tests/unit/test_objective_lifecycle_check.py -q
22 passed
```

（fixture 里放了一份**陈旧 handoff 快照**（把 completed 的 objective-c 记为 active）⇒ 读快照的实现必红。）

## 遗留清扫复核

- 无新增 TODO / FIXME / 注释掉的代码 / 临时调试日志 / 被 skip 的测试 / 未替换 mock；
- 未引入新死代码（`collect_active_objectives` 保留为公开包装，既有调用方仍用）；
- 不改 handoff schema（字段名不变）；未引入自动刷新 hook。
