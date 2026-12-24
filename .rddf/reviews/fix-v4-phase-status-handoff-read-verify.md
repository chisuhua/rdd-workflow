# 验收材料 — fix-v4-phase-status-handoff-read

> **状态**: 验收通过 — 10/10 AC pass（verdict cache: `.rddf/state/verifier/.ac-verdict-fix-v4-phase-status-handoff-read.json`）
> change: `fix-v4-phase-status-handoff-read` · 实施分支 `openspec/fix-v4-phase-status-handoff-read` · 实施提交 `42999bed`

## 实施摘要

- `_lib/state_reader.py`：新增 `_read_state_json_kind`（`ok` / `missing` / `corrupt`）与
  **唯一**的「有效阶段 handoff」访问器 `read_effective_stage_handoff(project_root) -> (data, kind)`，
  `kind ∈ {v4, v3, corrupt, none}`；**v4 损坏不回退 v3**（显式 corrupt）。
- `_lib/dashboard/__init__.py`：`PlanInfo` 新增 `plan_corrupt: bool`；`collect()` 的 Plan 段改走访问器
  （v4：`planner_complete_at` 原值 + `awaiting_builder` 作 `committed_changes` / `len` 作 `active_changes`，
  缺失或非 list ⇒ 空列表 / 0；v3：旧字段映射不变；corrupt：仅 `plan_corrupt=True`）；
  `ArchInfo.adr_count` 改由 `_lib/adr_catalog.discover_adr_files(project_root)` 派生（不再读 handoff 快照）。
- `_lib/dashboard/renderer.py`：terminal / plain 的 Plan/Ship 行新增 corrupt 显式态
  （`⚠️ … 状态未知（handoff 损坏）` / `[!] … 状态未知（handoff 损坏）`），不再渲染 `not started` / `Ship waiting on plan`。
- `_lib/cli/monitor_cmd.py`：Phase Status 改走访问器（v4 ⇒ `✅ plan done (<planner_complete_at>)`；
  corrupt ⇒ `⚠️ plan handoff 损坏`；v3 ⇒ 旧文案不变）；ADR 计数改 `discover_adr_files` 派生。
- `_lib/cli/validate_cmd.py`：`state_files` 清单补 `.planner-handoff.json`（v3 项保留）。
- 测试：`tests/unit/test_state_reader.py`（+7）、`tests/unit/test_dashboard_phase_handoff.py`（新 9）、
  `tests/unit/test_monitor_phase_status.py`（新 7）、`tests/unit/test_stage_handoff_single_criterion.py`（新 3）、
  `test_dashboard_renderer.py`（1 处 monkeypatch 目标同步改 `read_effective_stage_handoff`）。

**不新增产品模块 / 不自写 glob / 不补写 v3 文件**（`discover_adr_files` 与 `read_effective_stage_handoff` 均为复用/单点新增）。

## AC 逐条证据

| AC | 证据 |
|---|---|
| AC-1（dashboard 双渲染模式） | `tests/unit/test_dashboard_phase_handoff.py::test_v4_plan_done_in_plain_and_terminal_and_json`：plain 含 `[$] Plan  done` + `planner_complete_at` 原值、terminal(`output_file`) 含 `💼 Plan  done`、两者不含 `not started` / `Ship waiting on plan`、json 的 `plan.plan_complete_at` 与原值一致且 `active_changes == 2`；本仓实跑见下 |
| AC-2（monitor 说真话） | 本仓实跑（worktree 代码 + 主仓 state）：`── Phase Status ── / ✅ arch done (69 ADRs) / ✅ plan done (2026-12-22T16:55:34.550706+00:00)`，无 `plan not done` |
| AC-3（ADR 计数磁盘派生） | `discover_adr_files('<repo-root>')[1]` 长度 = 69，与 dashboard / monitor 显示一致；`test_dashboard_adr_count_is_disk_derived` / `test_monitor_adr_count_is_disk_derived`：把 `.arch-handoff.json` 的 `adr_count` 改成 99 后显示值不变 |
| AC-4（v4 优先 / corrupt 显式） | `test_state_reader.py::TestReadEffectiveStageHandoff`（v4 wins、v4 corrupt 不回退、none）；`test_collect_v4_corrupt_no_fallback_to_v3` / `test_v4_corrupt_panels_say_unknown_not_started` / `test_no_handoff_shows_not_started_and_no_stack` |
| AC-5（v3 回退不回归 + 兜底） | `test_collect_v3_fallback_unchanged` / `test_monitor_v3_plan_status_unchanged` / `test_collect_v4_awaiting_builder_missing_or_non_list` |
| AC-6（老 v1.0 handoff） | `test_v4_old_handoff_without_complete_at_shows_not_started` / `test_monitor_v4_old_handoff_without_complete_at_not_done` |
| AC-7（单一判据守卫） | `tests/unit/test_stage_handoff_single_criterion.py`：AST 扫描 `_lib/state_reader.py` 中同时引用两 handoff 文件名的函数 == `["read_effective_stage_handoff"]`；dashboard/monitor 调访问器且不含 `read_plan_handoff`；validate 不含旧 reader（见「已知偏差」） |
| AC-8（validate 清单） | `test_validate_lists_planner_handoff` + 本仓跑 `cmd_validate`：输出含 `✓ .rddf/state/.planner-handoff.json`（同时保留 `− .rddf/state/.plan-handoff.json`） |
| AC-9（守卫能红） | 见下「变异验证」 |
| AC-10（门） | worktree 内 `./test.sh --gates` ⇒ ALL PASSED（含 `openspec validate --all` 182 passed）；`./test.sh --quick` ⇒ ALL PASSED（pytest unit **4427 passed, 6 skipped**）；语料快照按 AC 约定由本批最后归档的 change 统一刷新 |

## 本仓实测（worktree 代码 + 主仓 state）

```
$ RDDF_PROJECT_ROOT=<repo-root> python3 -c "from _lib.cli.monitor_cmd import cmd_monitor; cmd_monitor([])"
── Phase Status ──
✅ arch done (69 ADRs)
✅ plan done (2026-12-22T16:55:34.550706+00:00)
```

```
$ (worktree) python3 -c "collect('<repo-root>') + render(mode='plain')"
|   [v] Arch  complete  (2026-08-15T16:40:59.312736+00:00)
|          ADRs: 69
|   [$] Plan  done  (2026-12-22T16:55:34.550706+00:00)
|          Active changes: 0
|   [+] Ship ready to start
```

（改善前：`ADRs: 31`、`[ ] Plan  not started`、`[ ] Ship waiting on plan`；`rddf monitor`：`✅ arch done (31 ADRs)`、`⏳ plan not done (no .plan-handoff.json)`。）

## 变异验证（AC-9）

**变异 1（访问器退化为只读 v3）**：删掉 `_lib/state_reader.py::read_effective_stage_handoff` 的 v4 分支块
（v4 命中/损坏两支），运行：

```
$ python3 -m pytest tests/unit/test_dashboard_phase_handoff.py -q -k "v4_plan_done"
FAILED tests/unit/test_dashboard_phase_handoff.py::test_v4_plan_done_in_plain_and_terminal_and_json
1 failed, 8 deselected
# 复原（重新加回 v4 分支）后：
$ python3 -m pytest tests/unit/test_dashboard_phase_handoff.py -q -k "v4_plan_done"
1 passed
```

**变异 2（ADR 计数改回读 handoff 快照）**：把 `_lib/dashboard/__init__.py::collect` 与
`_lib/cli/monitor_cmd.py::_render_monitor` 的 `adr_count = len(discover_adr_files(project_root)[1])`
临时改回 `adr_count = arch.get("adr_count")`，运行：

```
$ python3 -m pytest tests/unit/test_dashboard_phase_handoff.py::test_dashboard_adr_count_is_disk_derived \
                     tests/unit/test_monitor_phase_status.py::test_monitor_adr_count_is_disk_derived -q
FAILED tests/unit/test_dashboard_phase_handoff.py::test_dashboard_adr_count_is_disk_derived
FAILED tests/unit/test_monitor_phase_status.py::test_monitor_adr_count_is_disk_derived
2 failed
# 复原后：
2 passed
```

（两次变异均当场复原，复原后复跑全量 unit + `./test.sh --gates` + `./test.sh --quick` 全绿。）

## 已知偏差 / 备注

- **AC-7 的「validate 三处均调用它」**：validate 按本 change 的 Out of Scope（「不改 `rddf validate` 的退出码语义，
  只补清单项」）只列文件存在性、不做 v4/v3 选择 ⇒ 守卫断言改为「validate 不实现选择、不调用旧 reader」。
  单一判据本身（状态选择只在 `state_reader` 一处）已满足。
- **`specs/` delta**：improvement 未声明 `**delta**`（无既有 capability 拥有阶段面板契约）⇒ 按 C1 先例在
  `.openspec.yaml` 置 `skip_specs: true`（`openspec validate --all` 0 failed）。
- **语料快照**：本 change 未改任何 improvement 正文 ⇒ 按 AC-10 由本批最后归档的 change 统一刷新。

## 遗留清扫复核

- 无新增 TODO / FIXME / 注释掉的代码 / 临时调试日志 / 被 skip 的测试 / 未替换 mock；
- 刻意保留：`_lib/state_reader.py` 的旧 `read_plan_handoff` / `read_planner_handoff`（其他调用方仍用，属范围外）；
- 旧 `read_plan_handoff` 在 dashboard / monitor 的调用已移除（防双判据）。
