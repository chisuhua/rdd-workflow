# 验收报告 — fix-phase2-scripts-pkg-root-global-install

> 实现分支：`openspec/fix-phase2-scripts-pkg-root-global-install`（tip `26ca0ee7`）
> worktree：`.rddf/wt/fix-phase2-scripts-pkg-root-global-install`
> 执行模式：worktree（`files=9>2`）
> 已用轮次：**1**（预算 3）
> 判定文件：`.rddf/state/verifier/.ac-verdict-fix-phase2-scripts-pkg-root-global-install.json`（`codebase_commit = 26ca0ee7`）
> 审查记录：metis 1 轮（planner 批准阶段，见 improvement `## metis 结论`）

## 1. 判据来源

`openspec/changes/fix-phase2-scripts-pkg-root-global-install/proposal.md` 的 `## Acceptance` 段 —— **6 条**（AC-1 … AC-6）。

## 2. 逐条判定（每条都有工具证据）

| AC | 判定 | 证据 |
|---|---|---|
| **AC-1（symlink 三要素 · 判别性）** | **pass** | 修复前 `bats tests/integration/test_pkg_root_symlink_layout.bats` ⇒ RED（输出 `实现状态：tasks 0/0`，state 落 worktree pwd）；修复后 5/5 ok：`phase2_5_review.sh` 从 linked worktree cwd 经 symlink 调用解析真实包根 + state 落 canonical main（`review_status=merge`，worktree 侧无文件）；`phase2_execute.sh` 同样 canonical state root、无嵌套 worktree |
| **AC-2（PKG_ROOT 无 ImportError）** | **pass** | 同一测试断言输出无 `No module named`、无 `RDD_PKG_ROOT_UNRESOLVED`，且打印 `实现状态：tasks 2/2` |
| **AC-3（9 点位全覆盖）** | **pass** | `test_pkg_root_symlink_layout.bats` AC-3 用例遍历 8 文件断言 `readlink -f` 且无裸 `dirname "${BASH_SOURCE[0]:-$0}"/../../..`；`bash -n` 8 脚本通过 |
| **AC-4（脚本所属包优先 + 三布局不回归）** | **pass** | 项目本地 `.opencode/skills/rdd-workflow` 布局用例 ok；既有 `test_phase25_shows_implementation_state` / `test_phase_auto_approve` / `test_worktree_cwd_scripts` 16/16 ok；dev checkout 由既有套件覆盖 |
| **AC-5（失败语义固定）** | **pass** | AC-5 用例：复制 `phase2_5_review.sh` 到无 `_lib` 假布局运行 ⇒ 输出含 `RDD_PKG_ROOT_UNRESOLVED`；退出码与既有行为一致（2/3/5/7 含义未动） |
| **AC-6（门）** | **pass** | `./test.sh --gates` ALL PASSED（openspec validate 175/175）；`./test.sh --full --regression`（worktree）ALL PASSED（未评估 0 / 已知失败 4 / **新增失败 0**；unit 4270 passed / 5 skipped；integration 201 passed） |

## 3. 全量验证

- worktree `./test.sh --gates --no-color` ⇒ ALL PASSED
- worktree `BATS_TIMEOUT=300 BATS_TIMEOUT_RETRY=300 ./test.sh --full --regression --no-color` ⇒ ALL PASSED（0 新增失败）
- `bats tests/integration/test_pkg_root_symlink_layout.bats` ⇒ 5/5 ok
- `pytest tests/unit/test_stage_entry_root_write_points.py -q` ⇒ 10 passed

## 4. 实施期注记

- 9 点位统一 `readlink -f "${BASH_SOURCE[0]:-$0}"` 物理解析后上溯 `../../..`（先例 `doctor.sh:18`）；`_resolve_pkg_root` 只改首层 `here`，tier 兜底保留。
- 失败语义：既有 fallback 不变 + stderr token `RDD_PKG_ROOT_UNRESOLVED`；未新增/改退出码。
- 未做全量 helper 收敛（`另案（backlog：pkg-root-helper-consolidation）`）；未审计 `resolve_rdd_lib_dir` tier 顺序（`另案（backlog：resolve-rdd-lib-dir-tier-audit）`）。

## 5. 遗留清扫

| 项 | 结论 |
|---|---|
| TODO / 半截实现 / 注释掉的代码 | 无 |
| 临时调试日志 / print | 无新增（只有固定 token 的 stderr） |
| 被 skip 的测试 / 未替换的 mock | 无新增 skip/mock |
| 临时 fallback | 既有 fallback 保留（按 AC-5 定案），非临时 |
| 范围外 | 其他 skill 的同类推导、helper 收敛、`resolve_rdd_lib_dir` tier 顺序未动 |

## 6. 已用轮次

- verifier 验收：**1 轮**（预算 3）—— 6/6 AC pass
