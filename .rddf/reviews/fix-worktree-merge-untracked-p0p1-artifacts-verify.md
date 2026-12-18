# 验收报告 — fix-worktree-merge-untracked-p0p1-artifacts

> 实现分支：`openspec/fix-worktree-merge-untracked-p0p1-artifacts`（tip `c01c825f`）
> worktree：`.rddf/wt/fix-worktree-merge-untracked-p0p1-artifacts`
> 执行模式：worktree（`files=3>2`）
> 已用轮次：**1**（预算 3）
> 判定文件：`.rddf/state/verifier/.ac-verdict-fix-worktree-merge-untracked-p0p1-artifacts.json`（`codebase_commit = c01c825f7799be0bdaca769340aac91708b0e524`）
> 审查记录：metis 1 轮（planner 批准阶段，见 improvement `## metis 结论`）

## 1. 判据来源

`openspec/changes/fix-worktree-merge-untracked-p0p1-artifacts/proposal.md` 的 `## Acceptance` 段 —— **6 条**（AC-1 … AC-6）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（tracked=true：merge 前 block）** | **pass** | `bats tests/integration/test_merge_untracked_conflict_check.bats` 7/7 ok：AC-1 用例 `merge_feature_branch` 返回 1，输出含 `merge 预检` + `"impl.py"` + `"openspec/changes/demo/tasks.md"` + `（change 产物）` + `（其它未跟踪 —— 不要代删）` + `处置：`；无 `$MAIN/.git/MERGE_HEAD`；main HEAD 未变 |
| **AC-2（同内容也拒绝）** | **pass** | AC-2 用例：未跟踪 `same.txt` 与分支内容逐字节一致仍返回 1 + 输出 `merge 预检` + `"same.txt"`（fail-closed） |
| **AC-3（tracked=false：指引附诊断）** | **pass** | AC-3 用例：`archive_premerge_check` 返回 1，输出含 `尚未合入` + `merge --no-ff 'openspec/demo'` + `merge 预检` + `"impl.py"` |
| **AC-4（只读 + gitignored + 降级）** | **pass** | AC-4 三个用例：预检前后 `keep.txt` sha256 不变、未跟踪清单不变、文件仍在；gitignored `ignored.txt` 不触发（rc=0、空输出）；非 git / 分支不存在 / detached HEAD 均 rc=0 放行 |
| **AC-5（TOCTOU 兜底）** | **pass** | AC-5 用例（git wrapper 合成 TOCTOU）：merge 失败后重跑预检，输出含 `merge 失败` + `merge 预检` + `"late.txt"` |
| **AC-6（门）** | **pass** | worktree `./test.sh --full --regression --no-color` ⇒ ALL PASSED（EXIT=0；未评估 0 / 已知失败 4 / **新增失败 0**；unit 4270 passed / 5 skipped；integration 201 passed；gates 全绿：isolation / ruff / mypy strict / doctor structural / markdown drift / ADR shape / openspec validate 175 passed）；定向 bats 31 ok / 0 not ok；未改 improvement 正文 ⇒ 语料快照刷新条件未触发 |

## 3. 全量验证

- worktree `BATS_TIMEOUT=300 BATS_TIMEOUT_RETRY=300 ./test.sh --full --regression --no-color` ⇒ ALL PASSED（0 新增失败）
- worktree 定向 bats：`test_merge_untracked_conflict_check.bats`（7）+ `test_rdd_quick_isolation.bats`（2）+ `test_archive_trunk_gate.bats` + `test_merge_verification.bats` ⇒ 31 ok / 0 not ok

## 4. 实施期注记

- `_lib/archive.sh` 新增 `_merge_untracked_conflict_check <main_root> <branch> <default_branch>`（只读；冲突集 = `ls-files --others --exclude-standard` ∩ `diff --name-only <default>..<branch>`；命中打印带引号路径 + change 产物/其它未跟踪归类 + 处置指引；非 git / detached / ref 缺失 / diff 失败一律 rc=0 降级）。
- 接线 1：`merge_feature_branch` merge 前调预检（拒绝即 return 1，不产生 MERGE_HEAD）；merge 失败分支（ff-only / no-ff）重跑预检打印同一诊断（TOCTOU）。
- 接线 2：`_premerge_refuse` 的 `unmerged` 指引在打印 merge 命令后调同一预检（`find_default_branch` 取默认分支）。
- `tests/integration/test_rdd_quick_isolation.bats::LOCKED_ARCHIVE_SH` 重拍为 `98ab33e4a96c530bad5151c305041a2de05e5df7d0ce723595b0f4d211570028` + date 注记（新增只读预检 + 两处接线，门逻辑/退出码/bypass 语义未动）。
- P2.5 用户显式选择 `1) merge`（HARD pause 未被代拍板）。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 | 无 |
| 临时调试日志 / print | 无新增 |
| 被 skip 的测试 / 未替换的 mock | 无新增 skip/mock |
| 临时 fallback | 无 |
| 范围外 | 自动备份/移走（另案 backlog：merge-preflight-auto-backup）、tracked-dirty、`archive_premerge_check` 三态语义、carry 清单均未动 |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 6/6 AC pass
