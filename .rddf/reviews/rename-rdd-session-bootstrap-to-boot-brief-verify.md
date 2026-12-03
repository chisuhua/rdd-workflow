# 验收报告 — rename-rdd-session-bootstrap-to-boot-brief

- **change**: `rename-rdd-session-bootstrap-to-boot-brief`（源 improvement `align-rddf-session-delegate-identity` 的派生 change）
- **决策真源**: ADR-0064 Decision 6（`rdd-session-bootstrap` → `rdd-boot-brief`，accepted breaking）；立项通道 = ADR-0065 D2/D3
- **实现分支 tip（判决锚点）**: `3521beaff2af39d57dfeec566367e9710863b735`
- **验收路径**: **`rdd-verifier` skill 产品主路径**（v2.0 内联 LLM Verification Protocol）
  —— 分流三条件本次全部满足，与上一 change 的本地验收路径不同（差异原因见 §3）
- **判决缓存**: `.rddf/state/verifier/.ac-verdict-rename-rdd-session-bootstrap-to-boot-brief.json`
  （schema v2，`codebase_commit` = 分支 tip；`verification_state=passed`，`failed_acs=[]`）
- **loop 状态**: `.rddf/state/verifier/rename-rdd-session-bootstrap-to-boot-brief.json`
  → `route=archive-ready`、`loop_count=0`；audit：`archive-ready` 事件已落
- **已用轮次**: 1 轮（13 pass / 0 partial / 0 fail），无打回

---

## 1. 判据来源

`openspec/changes/rename-rdd-session-bootstrap-to-boot-brief/proposal.md` 的 `## Acceptance` 段
= **13 条**（AC-1 … AC-13），与源 improvement 的该段**逐字节相同**（sha `00ae9daf7945`，
由 ADR-0065 D1「improvement 是生成真源」+ D5「全量共享 + 机读标记」决定；proposal 头部：
`ac_sharing: full` / `source_improvement: align-rddf-session-delegate-identity` /
`siblings: [{change: align-rddf-session-delegate-identity, archived_at: 2026-12-03}]`）。

**归属**（用户裁决的口径：共享 + 计划里写明归属，见本 change `design.md` §1）：

| AC | 交付方 | 判定依据 |
|---|---|---|
| AC-1 ~ AC-10、AC-12、AC-13（12 条） | change-1 `align-rddf-session-delegate-identity`（已归档 `60752bd6`） | **不照抄 change-1 的旧报告**：本次在**合并后的 master**（已含本 change）上重跑对应测试与断言 |
| **AC-11（1 条）** | **本 change** | 改名 + 安装布局 + 迁移说明，按本 change 的实现判定 |

## 2. 逐条判定（13 条，每条 ≥1 工具证据）

| AC | 判定 | 证据（合并后 master 实测） |
|---|---|---|
| AC-1 旧字段名可读 + 归一化幂等不写回 | **pass** 0.9 | `test_session_identity_migration.bats` 2/2；`test_rddf_session_owner_stability.bats` 11/11 |
| AC-2 legacy 数据下 doctor 无 CRITICAL + gates 绿 | **pass** 0.9 | `./test.sh --gates` ✅ ALL PASSED（10 categories：critical=0） |
| AC-3 四类消费者 owner 正确、不静默空白 | **pass** 0.9 | `test_rddf_session_owner_aware.bats` 7/7；`pytest -k 'session or normalize or owner'` 196 passed |
| AC-4 delegate fixture 三字段等值 | **pass** 0.9 | `test_rddf_session_delegate_identity.bats` 8/8 |
| AC-5 pair.json 三例 fail-open | **pass** 0.9 | 同一 delegate 套件 + `test_rddf_session_concurrency.py` |
| AC-6 并发让位三例 | **pass** 0.9 | `test_rddf_session_concurrency.py` + `test_rddf_session_3way_parallel.py` + `test_phase_heartbeat_progress.py` = 18 passed |
| AC-7 投影三例 + ledger 锚点 | **pass** 0.9 | `_commands.py:110-125`：`succeeded→(completed,None)`、`unverified→(completed,'unverified')`、`blocked→(failed,'blocked:<r>')`，词表外不发明状态；`latest_delegate_outcome()` 读 `ledger.jsonl` |
| AC-8 delegate 不因心跳超时转 orphaned | **pass** 0.9 | `test_phase_heartbeat_progress.py` passed |
| AC-9 `owner_source` 七取值 + 文档同步 | **pass** 0.9 | `sessions_schema.json` 实测七值齐备：`cache env opencode-session-aware pair_lookup proc shell_pid trap-shell-pid` |
| AC-10 僵尸层移除 + 契约同步 | **pass** 0.9 | `_lib/session{,_base,_manager,_stats}.py` 四个文件实测全部不存在；`openspec validate --all` 173 passed / 0 failed |
| **AC-11 改名面（本 change 交付）** | **pass** 0.95 | `test_rdd_boot_brief_rename.bats` **9/9**：目录面（新存在旧不存在、脚本可执行）、`SKILL.md name:`、5 处仓内引用 0 命中、skill 自身 4 文件 0 命中、`skills[]` 字典序、迁移说明（sed 行 + 重启提示）、**安装布局**（临时 HOME 跑真实 `install.sh --global` ⇒ 新名 symlink 建好、旧名 broken symlink 被清理）；另由运行时 skill 清单独立确认（`rdd-boot-brief` 可加载、`rdd-session-bootstrap` 已下架） |
| AC-12 术语四类 + 治理仓零改动 | **pass** 0.9 | `multi-session.md` 四类限定词 8 处命中；`git diff --name-only 3827f740..HEAD \| grep -c config/opencode` = **0** |
| AC-13 全量回归无新增失败 | **pass** 0.9 | `./test.sh --full --regression` rc=0：bats **246/246 评估、已知失败 4、新增失败 0**；pytest unit + integration 全绿 |

## 3. 为什么本次能走 skill 主路径（与上一 change 的差异）

上一 change（`fix-p0-improvement-change-name-coupling`）验收时 `discover_eligible()` 返回 `[]`，
只能退回本地验收；**根因**是 worktree 模式下主仓的 `openspec/changes/<name>/tasks.md` 仍是 P1 carry 时的
未勾选副本，而 eligibility 判据读的是**磁盘** tasks.md（`_lib/verifier/discovery.py:111`，
**不读** `iteration.json`）⇒ 该缺陷已登记为 P1 改进项 `fix-worktree-task-authority-readside`。

本次在 P2 定稿后、进入 P2.5 前先用仓库自带函数 `sync_worktree_artifacts` 把权威副本（worktree）同步回主仓
⇒ `rddf rdd-verify --dry-run` 报「Would verify 1 change(s)」⇒ 正式验证走产品主路径。
这是**对已登记缺陷的手动绕行**，不是缺陷被修复。

## 4. 失败项与路由建议

无。`failed_acs = []`、`loop_count = 0`、`route = archive-ready` ⇒ 不打回 builder、不打回 planner。

## 5. 遗留清扫

| 项 | 结果 |
|---|---|
| 旧名悬空引用 | 全仓 grep 命中只剩四类，且逐类在 `design.md` §2 分类表成文：① ADR-0064 决策正文（G-1 不改）② 迁移说明（旧名**必须**出现，否则用户无从替换）③ 已完成 feature 的**已标注历史发现记述** ④ 本 change 自身工件（plan / design / tasks / 新 bats 的断言与注释）；**无任何指向旧路径的活文件指针** |
| ADR 索引一致性 | ADR-0064 Status 与 ADR-0065 Status/关联 change 变更后，`_lib/adr_index_generator.py --write` 已重新生成，`--check` OK（此前 markdown drift 门正是红在这一项） |
| 语料 golden snapshot | 源 improvement 状态行变更导致失配 ⇒ 同 PR 刷新（342 份） |
| 计划/任务勾选 | plan 与 tasks.md 8/8 全勾 |
| 测试隔离 | 新 bats 全程沙箱（`mktemp -d` + `env -u VIRTUAL_ENV` + stub pip3）；`test isolation gate` 绿 |
| 环境副作用 | 本 change 的测试首版曾把 `.pth` 写进真实 venv（D-3），**已恢复原值**（`/home/ubuntu/venv/.../rdd-workflow.pth` → 源码树路径），并在测试里 `env -u VIRTUAL_ENV` 修死；`install.sh --global` 不是天然沙箱这一事实已写进 plan 的遗留挂点 |

## 6. 归档执行记录

| 步 | 动作 | 观测 |
|---|---|---|
| 1 | `sync_worktree_artifacts`（主仓副本 == carry 基线，worktree ≠ 基线 ⇒ 覆盖主仓） | 无冲突，rc=0；主仓 tasks 8/8 |
| 2 | P2.5 派发（用户裁决 **1) merge**） | 显示 `tasks 8/8（已完成）`，`review_status=merge` |
| 3 | `record_tasks_snapshot` 纠正 iteration 计数 | `tasks_done=8 / tasks_total=8` |
| 4 | `git merge --no-ff openspec/<change>` | `6d719f4f`（19 文件；4 处 rename 被 git 识别） |
| 5 | 合并前处置：主仓 plan 文件是同步写入的**已跟踪本地修改**，git 拒绝合并 ⇒ 备份 `/tmp/opencode/plan-synced-rename.md`（sha `ab1fe8fc`）+ `git checkout HEAD --` 复位后合并 | 内容未丢（分支已带同版本） |
| 6 | `rddf rdd-verify`（批量） | `1 change(s) in queue` → `aggregate exit 0 (states: ['passed'])` |

## 7. 复现命令

```bash
bats tests/integration/test_rdd_boot_brief_rename.bats          # 9/9（AC-11 主判据）
rddf rdd-verify --dry-run                                       # Would verify 1 change(s)
rddf rdd-verify                                                 # exit 0, states: ['passed']
./test.sh --gates                                               # ALL PASSED
bash tests/scripts/report_regression.sh                         # 246/246，新增失败 0
python3 _lib/adr_index_generator.py --check                     # index consistent
```
