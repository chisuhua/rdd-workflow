# fix-stage-entry-root-alignment — 验收报告

- **判据来源**：`openspec/changes/fix-stage-entry-root-alignment/proposal.md` 的 `## Acceptance`（17 条，逐条取自已批准的 improvement）
- **实现锚点**：`openspec/fix-stage-entry-root-alignment` 分支 tip `0a7a00ab`（worktree `.rddf/wt/fix-stage-entry-root-alignment`）
- **判定**：17/17 pass，0 fail；`verification_state = passed`
- **已用轮次**：1（首次验收）
- **verdict cache**：`.rddf/state/verifier/.ac-verdict-fix-stage-entry-root-alignment.json`（本报告引用它，不另写判定）

## 逐条判定（摘要；证据全量见 verdict cache）

| AC | 判定 | 关键证据 |
|---|---|---|
| AC-1 形态 × rc | pass | 31 条 bats 覆盖 12 种形态；两条目标用例先红后绿 |
| AC-2 5 入口 × 2 条 + token | pass | worktree 根 5 条 + 子目录循环 5 条；token 与优先级有机判断言 |
| AC-3 零写入 | pass | worktree 与子目录两侧 sha256 清单不变；`<cwd>/.rddf` 不存在 |
| AC-4 18 不变 + 1 翻转 + 新增 | pass | diff 逐条核对；31 条全绿 |
| AC-5 执行模式不保守化 | pass | 拒绝后主仓 `.rddf` 全量不变；正向对照含 `execution_mode_decision` |
| AC-6 universe 有界 | pass | 显式 10 文件 + universe 外 32 基线断言 |
| AC-7 schema 机判 | pass | 三组枚举 + registered 指向真实 improvement |
| AC-8 分类表自测 | pass | 4 canary + 两次变异（未登记/过期）实测双红，恢复绿 |
| AC-9 既有钉死不回归 | pass | `--gates` + `--quick` 全绿（4037 passed） |
| AC-10 env 矩阵 | pass | 单设 RDDF_ => 3（消息点名不生效）、双设不同 => 0、指向 worktree => 0、空串 => 3 |
| AC-11 bash -n | pass | `_lib/worktree.sh` rc=0；无 shellcheck |
| AC-12 测试隔离门 | pass | `check_test_isolation.sh` 绿 |
| AC-13 rc=3 调用方 | pass | 5 个入口 `\|\| exit $?`；无「3 当可重试」命中 |
| AC-14 delta 可机判 | pass | `validate --strict` 绿；同名场景块逐字相同 + 新场景追加 |
| AC-15 语料 + 结构门 | pass | 语料 350 条测试绿；structural gate 在基线/实现两侧 warning 集合逐条相同 |
| AC-16 文档反回归 | pass | 旧措辞 4 文件 × 4 短语归零 |
| AC-17 反向演练（PR 证据） | pass | 两次变异红/绿记录保留，不入归档门 |

## 失败项 / 路由

无。未触发 `implementation_gap` / `proposal_drift` 路由。

## 实施期发现（记录，不阻断）

1. **AC-15 文本与工具名不符**：improvement 里写的 `rddf doctor --gate structural` 实际入口是
   `python3 skills/rdd-doctor/scripts/doctor_main.py --gate structural`（`rddf doctor` 是只读摘要，不转发 gate）。
   本报告以「同一 gate 在基线 / 实现两侧结果相等」为机判口径，AC 文本的修订留给下次 planner 轮
   （不改已批准文本，避免为一行措辞回退整轮）。
2. **AC-10 的期望修正**：单设 `RDDF_PROJECT_ROOT` 时守卫**不放行**（rc=3）——守卫只读 `PROJECT_ROOT`。
   原草案的「RDDF_PROJECT_ROOT 优先」假设不适用于守卫（只适用于 Python resolver）。测试已按实际语义写。

## 遗留清扫（本次范围内）

- 无新增 TODO / FIXME / 半截实现 / 注释掉的代码 / 临时调试日志。
- 无被 skip 的测试；无未替换的 mock。
- `git stash@{0}`（A 的早期重复实现）已在实施前对比并 `drop`（当时的守卫判据不含子目录收紧，已被归档实现取代）。
- worktree 工作树干净（`git status --porcelain` 为空）。

## 复现命令

```bash
bats tests/integration/test_worktree_stage_guard.bats
python3 -m pytest tests/unit/test_stage_entry_root_write_points.py -q
./test.sh --gates
./test.sh --quick
openspec validate fix-stage-entry-root-alignment --strict
```
