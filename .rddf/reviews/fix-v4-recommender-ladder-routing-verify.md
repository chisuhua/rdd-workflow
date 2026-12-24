# 验收材料 — fix-v4-recommender-ladder-routing

> **状态**: 验收通过 — 12/12 AC pass（verdict cache: `.rddf/state/verifier/.ac-verdict-fix-v4-recommender-ladder-routing.json`）
> change: `fix-v4-recommender-ladder-routing` · 实施分支 `openspec/fix-v4-recommender-ladder-routing`

## 实施摘要

- `_lib/recommender.py`：
  - v4 分支解除短路，按 **verifier → builder（四路信号）→ planner → arch → 兜底** 排列；
  - 新增内部 helper `_approved_slugs` / `_improvement_statuses` / `_classify_status` /
    `_pending_proposals` / `_approved_without_change` / `_roadmap_file` / `_verifier_pending`
    （**全部复用既有单一真源**：`_lib/dashboard/improvement_status.py` 的 `classify_improvement_status`、
    `_lib/state_reader.py::read_improvement_entries`、`_lib/worktree_paths.py::list_change_names`、
    `_lib/core/rddf_paths.py::candidates`、`_lib/verifier/discovery.py::discover_eligible`）；
  - 第 7 级 roadmap 判定改走 `_roadmap_file`（`.rddf/roadmap.md` → `arch-handoff.roadmap_path` → `<root>/roadmap.md`）；
  - 每档 `reason` 含命中的信号标识（change 名 / 条数 / slug / worktree 路径）。
- `_lib/cli/guide_cmd.py`：状态面板 roadmap 行改显示**实际解析路径**（调同一个 `_roadmap_file`，不复制解析）。
- `tests/unit/test_recommender.py`：新增 `TestV4LadderSignals`（14 例）+ `TestV4LadderBoundaries`（4 例）。
- `tests/unit/test_cli_guide.py`：新增 2 例（面板路径显示 / worktree cwd 规范根）。

**不新增产品模块**：终态词表**复用** `_lib/dashboard/improvement_status.py`（未新建 `_lib/improvement_status.py`）。

## AC 逐条证据

| AC | 证据 |
|---|---|
| AC-1（rdd-verifier 档存在且可判） | `tests/unit/test_recommender.py::TestV4LadderSignals::test_implemented_change_recommends_rdd_verifier`（fixture: tasks 全勾 + 无归档 ⇒ `rdd-verifier`，`reason` 含 change 名）；`_lib/cli/__init__.py:148` 注册描述含 `rdd-verifier` |
| AC-2（rdd-planner 档可达 + 变异能红） | `::test_pending_proposal_recommends_rdd_planner`（fixture: `待审查` 且不在已批准表 ⇒ `rdd-planner`，`reason` 含「未审查提案」+ slug）；变异 A 见下 |
| AC-3（rdd-builder 档 · 四路信号） | `::test_awaiting_builder_change_on_disk_executes` / `::test_awaiting_builder_change_not_on_disk_generates` / `::test_approved_without_change_recommends_rdd_builder`（`reason` 含「已批准待建 change」+ slug）+ 既有 worktree 三级测试保持绿 |
| AC-4（rdd-arch 不误触 + 路径回退链） | `::test_roadmap_in_rddf_is_honoured` / `::test_arch_handoff_roadmap_path_still_honoured` / `::test_legacy_root_roadmap_still_honoured` / `::test_no_roadmap_recommends_rdd_arch_when_nothing_else` |
| AC-4b（空流水线兜底） | `::test_fallback_when_nothing_pending`（四档无信号 ⇒ `rdd-planner` + reason 含「无待验收」「无待执行」「无待审提案」，confidence high） |
| AC-5（guide 面板路径） | `tests/unit/test_cli_guide.py::test_panel_shows_resolved_roadmap_path_v4` + 本仓实跑（见下） |
| AC-6（本仓实测三态） | 本仓实跑：见下「本仓实测」 |
| AC-7（终态判定复用既有单一真源） | `::TestV4LadderBoundaries::test_no_duplicate_terminal_vocabulary`（`_lib/improvement_status.py` 不存在；`TERMINAL_MARKERS: tuple` 在 `_lib/` 内仅 1 处定义）+ `::test_terminal_statuses_are_not_pending`（8 种终态样本均不计待审）+ `::test_deferred_proposal_is_not_pending`（`已推迟` 单列，非待审） |
| AC-8（fail-open 边界） | `::TestV4LadderBoundaries::test_no_improvements_dir_does_not_raise` / `::test_approved_ledger_missing_does_not_flip_terminal_to_pending` / `::test_git_unavailable_does_not_raise` |
| AC-9（worktree cwd 口径） | `tests/unit/test_cli_guide.py::test_worktree_cwd_resolves_state_to_main_repo`（真 `git worktree add` 夹具）+ 本仓在 worktree cwd 实跑 `rddf guide` 读到主仓 state（见下） |
| AC-10（变异留证） | 见下「变异验证」 |
| AC-11（门） | `./test.sh --gates` ⇒ ALL PASSED（worktree 内实跑，见下） |

## 本仓实测（在 worktree cwd 运行，canonical 根 = 主仓）

```
$ python3 -c "from _lib.cli.guide_cmd import cmd_guide; cmd_guide([])"   # cwd = worktree
🔍 项目状态扫描
   .rddf/roadmap.md:    ✅ 存在
   .arch-handoff.json:   ✅ 存在
   .planner-handoff.json:✅ 存在
   iteration.json:       ✅ 存在
   worktrees:            1
  💡 建议: rdd-builder
     变更生成：已批准待建 change: fix-deferral-registration-noise, fix-planner-handoff-objective-drift, fix-v4-phase-status-handoff-read
```

- 面板显示 **`.rddf/roadmap.md ✅ 存在`**（改动前为 `roadmap.md ❌ 缺失`）⇒ AC-5 实测；
- 推荐 = `rdd-builder` + reason 含「已批准待建 change: <slug>」（本 change 的 change 目录已建 ⇒ 不在列）⇒ AC-6 ①；
- worktree cwd 下读到的仍是**主仓** state（`.planner-handoff.json` 在主仓）⇒ AC-9 实测。

## 变异验证（AC-10）

**变异 A（回退 v4 短路）**：把 v4 分支改回「`planner-handoff` 存在即 return `rdd-builder`」（即改动前的 `:212-217`）。

```
$ python3 -m pytest tests/unit/test_recommender.py -q \
    -k "pending_proposal_recommends_rdd_planner or fallback_when_nothing_pending or verifier or approved_without_change"
FAILED tests/unit/test_recommender.py::TestV4LadderSignals::test_implemented_change_recommends_rdd_verifier
FAILED tests/unit/test_recommender.py::TestV4LadderSignals::test_verifier_beats_builder_when_both_signal
FAILED tests/unit/test_recommender.py::TestV4LadderSignals::test_approved_without_change_recommends_rdd_builder
FAILED tests/unit/test_recommender.py::TestV4LadderSignals::test_pending_proposal_recommends_rdd_planner
FAILED tests/unit/test_recommender.py::TestV4LadderSignals::test_fallback_when_nothing_pending
5 failed, 51 deselected in 1.07s
```
⇒ **5 例全红**（含 AC-2 的 `test_pending_proposal_recommends_rdd_planner`）⇒ 守卫有判别力。

**变异 B（roadmap 路径改回根目录直拼）**：把 `_roadmap_file` 改成 `os.path.join(project_root, "roadmap.md")` 直拼。

```
$ python3 -m pytest tests/unit/test_recommender.py tests/unit/test_cli_guide.py -q -k "roadmap or panel"
FAILED tests/unit/test_recommender.py::TestV4LadderSignals::test_roadmap_in_rddf_is_honoured
FAILED tests/unit/test_recommender.py::TestV4LadderSignals::test_arch_handoff_roadmap_path_still_honoured
FAILED tests/unit/test_cli_guide.py::test_panel_shows_resolved_roadmap_path_v4
3 failed, 10 passed, 59 deselected in 2.66s
```
⇒ **3 例全红**（含 AC-4 / AC-5 两条）⇒ 守卫有判别力。

**恢复**：两次变异后均从备份恢复实现，复跑 `tests/unit/test_recommender.py tests/unit/test_cli_guide.py tests/unit/test_stage_consumers_agreement.py -q` ⇒ **82 passed**。

## 定向回归

```
$ python3 -m pytest tests/unit/test_recommender.py tests/unit/test_cli_guide.py \
    tests/unit/test_stage_consumers_agreement.py tests/unit/test_state_reader.py \
    tests/unit/test_workflow_synthesizer.py tests/unit/test_debt_record_path_separation.py -q
167 passed in 25.86s
```

## 门

```
$ ./test.sh --gates        # worktree 内
⇒ ALL PASSED（详见提交日志 / 后续 verifier 复跑）
```

## 遗留 / 注意

- 语料快照：本批 4 个 change 并行时由**最后归档**的那个统一刷新（本 change 未改 improvement 正文，快照未刷新）。
- AC-6 的 ②/③（4 份 change 建好后 / 归档后）属**后续时点**的实测，本 change 归档时由 verifier 复看。


## 验收结论（rdd-verifier · 12/12 AC pass）

| AC（context 编号） | 原始 AC | 状态 | 关键证据 |
|---|---|---|---|
| AC-1 | AC-1（rdd-verifier 档） | pass | `test_implemented_change_recommends_rdd_verifier` + `_lib/cli/__init__.py:148` + 主仓 `rddf guide` 实测 |
| AC-2 | AC-2（rdd-planner 档 + 变异） | pass | `test_pending_proposal_recommends_rdd_planner`；变异 A ⇒ 5 failed |
| AC-3 | AC-3（rdd-builder 四路信号） | pass | `test_awaiting_builder_*` ×2 + `test_approved_without_change_recommends_rdd_builder` + 既有 worktree 三级 |
| AC-4 | AC-4（rdd-arch 不误触 + 回退链） | pass | 4 组 roadmap fixture（含 `arch-handoff.roadmap_path` 保留） |
| AC-5 | AC-4b（空流水线兜底） | pass | `test_fallback_when_nothing_pending` |
| AC-6 | AC-5（guide 面板路径） | pass | `test_panel_shows_resolved_roadmap_path_v4` + 主仓实测 `.rddf/roadmap.md ✅ 存在`；变异 B ⇒ 3 failed |
| AC-7 | AC-6（本仓实测三态） | pass | ① 实测 rdd-builder + 已批准待建 change；实现完成后实测 rdd-verifier（冲突裁决）；②③ fixture 覆盖。**注**：② 的措辞按「建好即 rdd-builder」，实际实现完成后按阶梯顺序走 rdd-verifier —— 已在 improvement 触发条件表写明「verifier 优先于 builder」 |
| AC-8 | AC-7（终态复用既有真源） | pass | `_lib/improvement_status.py` 不存在；`TERMINAL_MARKERS: tuple` 仅 1 处；8 终态样本 + `已推迟` 单列 |
| AC-9 | AC-8（fail-open 边界） | pass | `TestV4LadderBoundaries` 4 例（无 improvements 目录 / approved 缺失 / git 不可用） |
| AC-10 | AC-9（worktree cwd） | pass | `test_worktree_cwd_resolves_state_to_main_repo` + worktree cwd 实测读主仓 state |
| AC-11 | AC-10（变异留证） | pass | 本文件 § 变异验证（A：5 failed；B：3 failed） |
| AC-12 | AC-11（门） | pass | `./test.sh --gates` ALL PASSED（主仓 merge 后）；语料快照测试 2 passed |

**失败项**：无。**路由**：无需打回。
