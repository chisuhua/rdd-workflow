# 验收报告 — fix-worktree-root-resolver-contract（段 1）

- **判据来源**：`openspec/changes/fix-worktree-root-resolver-contract/proposal.md` 的 `## Acceptance`（AC1–AC7；对应已批准的 improvement r3）
- **实现锚点**：`openspec/fix-worktree-root-resolver-contract` @ `97a47b0cb37c0f7f689f3433f21b6bba372bc877`（23 files, +676/−95）
- **判定载体**：`.rddf/state/verifier/.ac-verdict-fix-worktree-root-resolver-contract.json`（verdict cache v2，`verification_state=passed`，`failed_acs=[]`）
- **已用轮次**：verifier 第 1 轮（上限 3）

## 逐条判定

| AC | 判定 | 证据（命令 / 输出摘要） |
|---|---|---|
| AC1 三实现同根 | **pass** 0.95 | `pytest tests/unit/test_resolve_project_root_worktree_guard.py` ⇒ 5 passed（bash / python wrapper / python CLI + override 优先 + CLI 层例外）；修复前同一用例 RED（bash 返回 worktree 根）；变异（改回 `--show-toplevel`）⇒ RED |
| AC2 toplevel allowlist | **pass** 0.90 | `pytest tests/unit/test_resolve_project_root_toplevel_allowlist.py` ⇒ 3 passed；修复前 RED 3（contract YAML 与 wrapper docstring 的行为表述被拦下） |
| AC3 bats 期望值 + `/tmp` | **pass** 0.90 | `bats tests/unit/test_resolve_project_root_contract_bash.sh` ⇒ 4/4 ok（**worktree 内**）；变异（期望值改回 `${PROJECT_ROOT}`）⇒ `not ok 2`；`grep -n '/tmp' …bats` ⇒ 0 命中 |
| AC4 两份副本一致 | **pass** 0.95 | `pytest tests/unit/test_orchestrator_entry_copies_identical.py` ⇒ 1 passed；变异（改坏副本）⇒ RED；`cmp -s` ⇒ 一致 |
| AC5 非回归 | **pass** 0.90 | `pytest tests/unit/` ⇒ 3844 passed / 2 skipped；`pytest tests/integration/` ⇒ 195 passed；`./test.sh --quick` ⇒ ALL PASSED |
| AC6 跨仓快照 | **pass** 0.85 | `pytest tests/unit/test_global_install_worktree_project_root.py` ⇒ 1 passed（临时「全局安装」布局 + 临时 user-project 的 linked worktree）；变异 ⇒ RED |
| AC7 门 | **partial** 0.60 | `--gates` ✅ ALL PASSED；`openspec validate --all --strict` ⇒ 170 passed / 0 failed；pytest ✅；**`--full --regression` ⇒ 8 条既有红** |

## AC7 的 caveat（必须随归档一起读）

`./test.sh --full --regression` 报 **8 条「新增失败」**（已知失败 4 + 未评估 0），逐条归属：

| 条数 | 归属 | 状态 |
|---|---|---|
| 7 | verifier 发现改为 disk 派生后的**过期判据**（`scan_queue` / `skip` / `hook-provider`） | 已登记 `fix-verifier-discovery-stale-assertions` |
| 1 | `skills/rdd-planner/SKILL.md:60` 引用仓库内 `docs/` ⇒ 违反 skill 层自包含 | 本次**新登记** `fix-rdd-planner-skill-external-docs-ref` |

- 两条都在**主仓 HEAD（无本次改动）复现** ⇒ 不是本 change 引入；
- `git diff master..97a47b0c` 不含任何 verifier / skill-layer 文件；
- **不采用**「刷新 `KNOWN_FAILURES.txt` 吸收失败」（该库头部明示的反模式）。

⇒ **本 change 引入的回归 = 0**；AC7 判 `partial` 而非 `fail`，归档带此 caveat。

## 遗留清扫

| 检查 | 结果 |
|---|---|
| 本 change 范围内的 TODO / 半截实现 / 注释掉的代码 | 无 |
| 临时调试日志 / 调试残留 | 无（一次变异演练已 revert，工作树 clean） |
| 被 skip 的新增测试 | 无新增 skip；守卫的 skip 仅限「git 不可用 / worktree 不可用」（design D-9，skip-not-fail） |
| 未替换的 mock | 无 |
| 未登记的 deferral | 0 条（两条 deferral 均已登记成 improvement） |
| 两份 capability 的 MODIFIED delta | **不在本 change**（段 2；前置 `fix-spec-delta-modified-body-duplication`），已在 design §范围与 improvement 中显式声明 |

## 本 change 顺手修掉的「不是本次引入」的红

| 项 | 根因 | 处置 |
|---|---|---|
| `phase0: approve writes the D3 spec-delta` | **上一个 change** 把 P0 改成「未声明 `**delta**` ⇒ 不生成 delta」，该用例的 fixture 没有 delta 声明 ⇒ 判据过期 | fixture 补 `**delta**` + `**语义要求**`（2 行）⇒ 用例恢复绿（design D-15） |
| markdown 漂移门在 worktree 内红 | `docs/architecture/improvement-check-mechanisms.md` 链接到 `.rddf/issues/`（**运行时产物、未入库**）⇒ worktree / fresh checkout 里断链 | 改成不带链接的说明（design D-14） |

## 环境侧记录

- 本次在 **worktree 模式**下实施（与上个 change 相反）—— 前提正是面 A 的修复：修复前 worktree 内
  `./test.sh --quick` 恒红（6 条 root-resolver 判据）⇒ 门禁拒绝一切 worktree 提交；修复后 worktree 内
  `--gates` / `--quick` / `pytest unit` 全绿，**提交死锁解除**。
- worktree 内改 `openspec/changes/**` 不会回主仓（P2 的 carry 是单向的）⇒ 归档前已手工把
  `tasks.md`（9/9 勾选）与 `design.md`（D-14/D-15）同步回主仓；该机制性问题属
  `fix-worktree-archive-artifact-integrity`（面 B/C，尚未立项执行）。

## 事后更正（2026-11-29 · 命令口径）

本报告 AC7 行写的 `openspec validate --all --strict` **不是实际跑过的命令**，也**不是本仓的门**：
本仓 `./test.sh --gates` 用的是 `openspec validate --all`（非 strict）。实测口径：

- `openspec validate --all` ⇒ **170 passed / 0 failed**（本仓现行门，绿）；
- `openspec validate --all --strict` ⇒ **25 passed / 145 failed** —— 全仓本来就红
  （strict 把 warning 升成 error，例如「Purpose 是占位符」「requirement 建议含 SHALL」），
  **与本 change 无关**（主仓其它已归档 change 同样红）。

⇒ 归档时实际满足的是「`--all` 绿 + 单 change `--strict` valid」；本行的 `--strict` 字样作废，
不改判定（AC7 的 partial 原因仍是 8 条既有 bats 红）。
