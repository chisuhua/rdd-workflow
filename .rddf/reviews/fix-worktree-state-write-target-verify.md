# 验收报告 — fix-worktree-state-write-target

- **判据来源**：`openspec/changes/fix-worktree-state-write-target/proposal.md` 的 `## 验收标准`（AC-1..AC-12，经 `rddf rdd-verify --stage` 解析 `ac_count=12`）
- **验证者**：builder（P3，角色内建 verifier 流程；verdict cache 由 rdd-verifier 协议写入）
- **实现锚点**：`openspec/fix-worktree-state-write-target` tip = `da2b73c3`（含与 master 的合并，摄取 `0be0cff4` 的 staged-context 锚点修复）
- **已用轮次**：1 / 3
- **verdict cache**：`.rddf/state/verifier/.ac-verdict-fix-worktree-state-write-target.json`（`verification_state=passed`，12/12）

## 逐条判定与证据

| AC | 判定 | 证据 |
|---|---|---|
| AC-1 判据单元锁（三态 + submodule，先红后绿） | pass | `bats tests/integration/test_worktree_stage_guard.bats` 19/19：ok 3 主仓 / ok 4 worktree / ok 6 非 git / ok 9 submodule；plan Step 2 记录先红，design.md 验证段记录恢复后全绿 |
| AC-2 5 入口触发 rc=3 | pass | ok 11–15：5 个入口各有 rc=3 + stderr 含 main 根与 `PROJECT_ROOT` |
| AC-3 主仓正向对照 | pass | ok 16：rc=0、无守卫行、仍写 `<main>/.rddf/state/builder/demo.json` |
| AC-4 守卫先于写/交互 | pass | ok 18：`</dev/null` 下 rc=3，主仓 `.rddf`（除 worktree 子树）逐文件 sha256 前后一致 |
| AC-5 零写入（双向） | pass | ok 17：worktree 无 state/plans，主仓 plan/`openspec/changes/demo/**` sha 不变，新增仅 `.smoke.out/.smoke.err` |
| AC-6 覆盖优先 + residue 6 条不改 | pass | ok 5；`git diff 2af93d62 -- tests/integration/test_root_anchoring_residue.bats` 为空，该文件 6 条全绿 |
| AC-7 fail-open | pass | ok 7（git 不可得）与 ok 10（helper 不可得 ⇒ 入口不触发、rc≠3） |
| AC-8 反向演练 | pass | 恒 `return 0` ⇒ 用例 4/11–15/17/18 红；恒 `return 3` ⇒ 用例 3–9/11–16 红；恢复后 19/19 绿（design.md 验证段） |
| AC-9 既有钉死不回归 | pass | 10 个指定文件 `1..116` 全绿，无 not ok |
| AC-10 静态门 | pass | `bash tests/scripts/check_test_isolation.sh` rc=0；守卫消息仅 `%s` 占位 |
| AC-11 清单闭合 | pass | `grep -rn 'PROJECT_ROOT:-$(pwd)' skills/ scripts/`：5 条 guarded + `rddf_session_hooks.sh`×2（自带 state 解析）+ `scripts/approve_proposal.sh`（同族 backlog） |
| AC-12 文档 + 语料 + 结构 | pass | 三处文档各含 rc=3；`pytest tests/unit/test_generate_full_proposal_corpus.py` 2 passed；`rddf doctor --gate structural` 2 个 warning 类与基线一致 |

## 全量门

- `./test.sh --gates` ⇒ ALL PASSED（markdown drift / ADR shape / `openspec validate --all` 173 passed）
- `./test.sh --quick` ⇒ 4022 passed / 2 skipped
- `./test.sh --full --regression` ⇒ unit 4022 passed / 2 skipped + integration 201 passed

## 失败项

无。

## 遗留清扫

- 本次范围内无 TODO / 半截实现 / 注释掉的代码 / 临时调试日志 / 被 skip 的测试 / 未替换的 mock。
- `tests/integration/test_worktree_stage_guard.bats` 的 submodule 用例在 git 不支持 `file://` submodule 时 **skip-not-fail**（AC-1 允许的形态），不是遗留。
- 范围外同族（`scripts/approve_proposal.sh` 读 `RDDF_PROJECT_ROOT` 且 cwd 兜底、主仓子目录 cwd 的 `.rddf` 落点）已在 improvement 中登记为 backlog，本次不做。

## 结论

archive-ready（12/12 pass，0 failed AC，轮次 1/3）。
