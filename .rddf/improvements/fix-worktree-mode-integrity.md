---
优先级: P1
来源: 2026-11-29 合并立项（planner）—— 合并 `fix-worktree-commit-gate-deadlock` 与 `fix-worktree-change-artifact-drift`；两份原稿的证据来自
  change `fix-commit-gate-generator-fake-green` 的 P2/P3 实测；metis 1 轮已并入
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已拆分并全部交付（2026-11-29 拆分；子项 2026-11-29 ~ 11-30 全部归档）—— 面 A 段 1 = `fix-worktree-root-resolver-contract`（归档 2026-11-29）；面 A 段 2 = `fix-canonical-root-contract-spec`（归档 2026-11-29）+ `fix-canonical-root-wrapper-spec`（归档 2026-11-30），前置 `fix-spec-delta-modified-body-duplication`（归档 2026-11-29）；面 B + 面 C = `fix-worktree-archive-artifact-integrity`（归档 2026-11-30）。本条目为拆分容器，本身不再实施（已移出 `proposals_ready`）
主题: worktree 模式的三个不可用面 —— 提交门恒红 / 归档读陈旧 artifacts / 门根不一致
revision_count: 1
last_feedback_id: feedback-20261128-001
last_feedback_at: '2026-11-28T18:17:30+00:00'
feedback_status: needs-revision
---

**优先级**: P1 | **来源**: 合并立项 + metis 审稿 | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

## metis 结论（2026-11-29 · 1 轮 · 载体=头部段）

- **合并的事实依据要改**：原稿说「两面的改动点重叠 `phase3_archive.sh`」——**不成立**。面 A 只碰两个 `tests/unit/*` + 一份契约 YAML；面 B 碰 `phase3_archive.sh` + `_lib/archive.sh` ⇒ **文件零重叠**。⇒ 保留**一个 improvement**（同一事故、同一证据面），但**必须落成两个 change**：面 A 是 hotfix（不等面 B 的 ADR），面 B 先出权威副本规则。
- **面 A 的根因写错了**：6 条红不是「用例断言 toplevel」，而是 `test_resolve_project_root_contract_python.py:32` 用
  `PROJECT_ROOT = Path(__file__).resolve().parents[2]` 当期望值 —— worktree 里这个常量是 worktree 路径 ⇒ 所有 `== PROJECT_ROOT` 断言全红。
  更关键：仓内**有两份互相矛盾的契约** —— `skills/_lib/_resolve_project_root_contract.yaml::invariant_git_probe` 写「返回 toplevel」，
  docstring / ADR-0033 写「linked worktree ⇒ 主仓根」。⇒ 必须**先定 SSOT，再改用例**（含重命名 `..._returns_toplevel_...`）。
- **面 B 的权威副本必须是 worktree**，且**基线要靠 P2 记录**（per-file sha256 at carry）⇒ 原稿写「不改 P2 carry 清单」**与方案自相矛盾**，已改为 In Scope。
- **同步只能挂在 `openspec_tracked=false` 分支**（tracked=true 靠 merge 带回；在主仓预写会让 merge 因 dirty 失败）。
- **守卫判据原稿写错**：查「主 spec 内不得有同名」在归档前**永远绿**。正确判据是**跨副本交集**：
  delta 里某 requirement 的 scenario 名 ∩ 现有 spec 同 requirement 的 scenario 名 = ∅。
- **门根不一致是更便宜的第三个面**：`archive.sh:1024`（tracked=false）用 `main_root` 做 tasks_root，`1054`（tracked=true）用 `wt_path`
  ⇒ worktree 里勾完 tasks、门读主仓副本 ⇒ 0 completed 拒归档。已升为 AC。
- **AC1 换便宜等价判据**（session 级 1 个临时 worktree + 直接调 resolver），**AC5 的变异降级**为参数化假 impl / PR 证据（不进 CI 判据位）。
- 已改：范围表 / 权威副本规则 / 同步挂点 / 守卫判据 / 门根统一 / AC 重写 / 边界清单。

**主题**: worktree 模式的三个不可用面 —— 提交门恒红 / 归档读陈旧 artifacts / 门根不一致

## 架构依据

`rdd-builder` 有 worktree 与 lightweight 两种模式（ADR-0024 / ADR-0036）。2026-11-29 的
change `fix-commit-gate-generator-fake-green` 在 **worktree 模式**下连撞三处，最终只能人工裁决降级 lightweight。

### 面 A — worktree 内 `commit-gate` 恒红

- `test_resolve_project_root_contract_python.py` 的 5 条 + `test_skills_lib_python_resolve_project_root.py` 的 1 条，
  主仓 24 passed / **worktree 6 failed**（同日两处实测）；
- 直接原因：期望值来自 `PROJECT_ROOT = Path(__file__).resolve().parents[2]`（worktree 里 = worktree 路径），
  实现按 ADR-0033 返回**主仓根** ⇒ 断言全红；
- 深层原因：仓内**两份契约冲突**（见 metis 结论第 2 条）；
- 后果：`commit-gate` 的 `verify_commands` 含 `./test.sh --quick`（含 pytest unit）⇒ **worktree 模式的 change 无法提交**（fail-closed）。

### 面 B — 归档读主仓的**陈旧** change artifacts

- P2 的 `_carry_artifacts` 只**单向搬入**；P3 在 `openspec_tracked=false` 时**回主仓归档** ⇒ worktree 内对 delta 的修正不生效；
- 实测：delta 在 worktree 内已修好（同名场景 1 条），归档后主 spec 出现**两条同名、THEN 矛盾**的场景，
  而 `openspec validate --specs` 报 **169 passed / 0 failed**（openspec 只按场景名查守恒，查不出重复标题）。

### 面 C — gate root 不一致（metis 新增）

`_lib/archive.sh:1024`（tracked=false）以 `main_root` 为 tasks_root，`:1054`（tracked=true）以 `wt_path` 为 tasks_root
⇒ worktree 内勾完 `tasks.md`，门读主仓副本 ⇒ 「0 个完成任务」拒归档（与面 B 同源、更致命且修起来更便宜）。

## 权威副本规则（面 B 的 design 必答题，先定后改）

**worktree 副本为权威**；基线 = **P2 carry 时刻记录的 per-file sha256**（写进 builder handoff）。四格真值表：

| 主仓副本 | worktree 副本 | 动作 |
|---|---|---|
| == 基线 | == 基线 | 无差异 ⇒ 不做任何事 |
| == 基线 | ≠ 基线 | **覆盖**主仓副本（worktree 赢），逐文件记录覆盖清单 |
| ≠ 基线 | == 基线 | **fail-closed**：主仓被第三方改过 ⇒ 指名到文件（不静默择一） |
| ≠ 基线 | ≠ 基线 | **fail-closed**：两侧都动过 ⇒ 指名到文件 |

补充：worktree 侧**无此文件**而主仓有 ⇒ 删除语义（`cp` 不删）⇒ 需逐文件差集删除并记录；
同名等长但内容不同 ⇒ 走 sha256 比较，不比 mtime。

## 范围

### 面 A（hotfix，先落，不等面 B）

- **定 SSOT**：`skills/_lib/_resolve_project_root_contract.yaml::invariant_git_probe` 改为三分支
  （主仓 ⇒ 主仓根 / linked worktree ⇒ **主仓根** / submodule ⇒ 自身根），与 `_lib/cli/__main__.py` 的 docstring 和
  ADR-0033 的行为矩阵**逐条一致**；
- 两份测试文件的期望值来源改为**显式主仓根**（不得再用 `Path(__file__).parents[2]`），并**重命名**
  `test_invariant_git_probe_returns_toplevel_when_in_repo`；
- 便宜守卫：pytest **session 级建 1 个**临时 linked worktree，直接对两个 impl 调 `resolve_project_root(start_dir=wt)` 断言 == 主仓根
  （**不**在 worktree 里跑 pytest 子集 —— 那才是分钟级且易假绿：`git worktree add` 建出的是 HEAD 版本）。

### 面 B + C（归档一致性，需先出权威副本规则）

- `phase2_execute.sh::_carry_artifacts` 记录**每文件 sha256 基线**到 builder handoff（本稿 In Scope）；
- `phase3_archive.sh`：**只在 `openspec_tracked=false` 分支**、`archive_premerge_check` 之后、`openspec archive` 之前同步；
  tracked=true 分支**不得**预写主仓（会让 merge 因 dirty 失败）；
- 归档前**跨副本场景交集预检**：delta 的 requirement 内 scenario 名 ∩ 现有 spec 同 requirement 内 scenario 名 = ∅ ⇒ 否则拒绝并指名；
- 归档前把目标 spec 备份到 `.rddf/state/`（`openspec/` 不在 git ⇒ 没有 revert 兜底）；
- **统一 gate root**：worktree 模式下 `archive_gate_check <name> <wt_path>`；
- pin 测试：人为造重名 ⇒ 断言 `openspec validate --specs` **仍然绿**（证明本地守卫必要，防半年后被删）。

**Out of Scope**：

- 不改 `commit-gate` 的判据（D3 / 三判据 / `verify_commands` 选型）；
- 不动 `--quick` 的组成；
- 不改 `openspec archive` 的语义（第三方 CLI）；
- 不把「同名 Scenario 守卫」扩成通用 spec linter（只做上面那一条交集判据）。

## 关键场景

1. linked worktree 内调 `resolve_project_root` ⇒ 返回主仓根（现状：测试断言的是 worktree 根 ⇒ 红）。
2. worktree 内改 delta ⇒ 归档后主 spec 的该 requirement 下**恰好 1 条**该场景且 THEN 为新语义。
3. 主仓副本被第三方改过 ⇒ 同步 fail-closed 并指名文件。
4. worktree 内勾完 tasks ⇒ 归档门读到 `tasks_done == tasks_total > 0`（现状读到 0 而拒）。
5. tracked=true 分支 ⇒ 不做同步（靠 merge 带回）。
6. lightweight 模式 ⇒ 行为不变。

## 技术约束

- 面 A：SSOT 只能有一份；YAML / docstring / ADR / 用例四处任一不一致即视为假绿；
- 面 B：同步**只**覆盖 `openspec/changes/<name>` + `.rddf/plans/<name>.md`（禁 `git add -A`）；差异判定用 sha256；
- 守卫必须在 `openspec archive` **之前**跑（之后无法 revert）；
- 两个面**分开提交、分开关**，任一可独立回滚。

## 验收标准

- [ ] **AC1（红→绿 · 面 A）** session 级 1 个临时 linked worktree：`resolve_project_root(wt) == 主仓根`（两个 impl）+
      submodule 场景 == 自身根 ⇒ 修复前红；
- [ ] **AC2（面 A 的 SSOT）** `_resolve_project_root_contract.yaml` / docstring / ADR-0033 / 两份用例**四处一致**
      （断言关键字同源），且旧名 `..._returns_toplevel_...` 已重命名；
- [ ] **AC3（红→绿 · 面 B 同步）** fixture：worktree 内改 delta 后归档 ⇒ 断言「主 spec 的该 requirement 下**恰好 1 条**该场景，
      且 THEN 为新语义」（不是「反映新语义」这种不可机判的说法）；
- [ ] **AC4（四格真值表）** 4 个 fixture 覆盖 metis 表格的四行，断言覆盖 / 拒绝 / 指名字段；
- [ ] **AC5（守卫）** 人为造一条与既有场景同名的 delta 场景 ⇒ 归档前拒绝并指名；
      同一 fixture 下断言 `openspec validate --specs` **仍然绿**（pin 住「validate 抓不到」）；
- [ ] **AC6（面 C）** worktree 内勾完 tasks.md ⇒ 归档门放行（现状 0 completed ⇒ 红）；
- [ ] **AC7（可恢复）** 归档前目标 spec 已备份到 `.rddf/state/`，断言备份存在且可还原；
- [ ] **AC8（lightweight 非回归）** 既有归档用例全绿；轻量路径不做同步。
- [ ] **AC9（门）** `./test.sh --full --regression` 全绿（或仅 `KNOWN_FAILURES` 已登记项）；`openspec validate --all`（0 failed；本仓的门 —— `--all --strict` 在全仓本就红，不是门）。

## Capabilities

- MUST: worktree 模式的 change 能提交、能归档（面 A / C）。
- MUST: 归档用的 artifacts 与验收时一致，且冲突 fail-closed 指名（面 B）。
- MUST: 同 requirement 下的跨副本场景重名被本地守卫拦下（openspec 查不出）。
- MUST NOT: 用宽粒度同步把别的 change 改动带进来；不得只放宽判据来「让 worktree 绿」。

## Impact

| 面 | 影响 |
|---|---|
| `skills/_lib/_resolve_project_root_contract.yaml`、`_lib/cli/__main__.py` docstring、ADR-0033 表格 | 面 A 的 SSOT |
| `tests/unit/test_resolve_project_root_contract_python.py`、`test_skills_lib_python_resolve_project_root.py` | 面 A 的 6 条 + 新增 1 条 |
| `skills/rdd-builder/scripts/phase2_execute.sh` | 面 B 的基线记录 |
| `skills/rdd-builder/scripts/phase3_archive.sh`、`_lib/archive.sh` | 面 B 的同步 / 守卫 / 备份；面 C 的 gate root |
| 所有 worktree 模式的 change | 解除「无法提交 / 归档陈旧 / 门根错位」三个死锁 |

## 边界（design 阶段必须逐条裁决）

- **worktree 创建失败会静默退回主仓**（`phase2_execute.sh:164-168` 把 `WT_PATH` 设成 `$PROJECT_ROOT` 且**不更新 handoff 的 mode**）
  ⇒ 同步逻辑会遇到 `src == dst`；
- **worktree 目录被删 / `prune` 后仍注册** ⇒ `phase3_archive.sh:99` exit 3（与同步无关，但同属可用性）；
- **同名 Scenario 跨 requirement = 合法** ⇒ 守卫必须**按 requirement 作用域**，全局计数会误报；
- **DELETED / MODIFIED requirement 的删除语义**（单 `cp` 不删）；
- **并发**：两个 change 同时 worktree 模式 ⇒ `switch_to_default_branch` + `commit_archive_moves` 争用主仓 HEAD；
- **`.rddf/state/` 在 worktree 里不存在** ⇒ 若有人在 worktree 内直接调 `mark_iteration_archived`，会写到 worktree 侧的 `.rddf/state`；
- `test_invariant_cwd_fallback_returns_cwd_when_no_git` 硬编码 `/tmp`（worktree / CI 里 `/tmp` 未必非 git）。

## Feedback

### feedback-20261128-001

- **source**: rdd-builder
- **kind**: needs-revision
- **created_at**: 2026-11-28T18:17:30+00:00
- **ref_change**: fix-worktree-root-resolver-contract
- **resolution**: open

#### Body

**① kind**: needs-revision（plan_drift —— 需改 AC / plan 才能继续）

**② 阻塞点（实测，2026-11-29）**

- 本稿 AC2 把契约面写成「四处一致」（contract YAML / docstring / ADR-0033 / 两份用例）。实测契约面是**六处 + 一个实现分歧**：
  - `openspec/specs/consolidate-resolve-project-root-helpers/spec.md`：requirement `contract-file-defines-4-invariants`（`invariant_git_probe` … `return git toplevel`）、scenario `bash helper returns git toplevel`（`SHALL return git rev-parse --show-toplevel output`）、scenario `python wrapper returns git toplevel`、scenario `python CLI returns git toplevel`；
  - `openspec/specs/add-skill-layer-resolve-project-root-helper/spec.md`：scenario `wrapper resolves correctly without env injection`（`THEN … which returns the git toplevel` / `AND … return the git toplevel as the project root`）。
- `skills/_lib/orchestrator_entry.sh::_resolve_project_root`（第 34-46 行）实际用 `git -C "$PWD" rev-parse --show-toplevel` ⇒ **在 linked worktree 内返回 worktree 根**。
- 实测三实现分歧（临时 linked worktree `/tmp/opencode/wt-probe`，HEAD e8ea7d85）：
  - `_lib.cli.__main__.resolve_project_root()` → `/workspace/main/rdd-workflow`（主仓根）
  - `skills._lib._python_resolve_project_root.resolve_project_root()` → `/workspace/main/rdd-workflow`
  - `bash _resolve_project_root()` → `/tmp/opencode/wt-probe`（worktree 根）
  ⇒ 与 `contract-file-defines-4-invariants` 的「all 3 implementations MUST satisfy」**互相矛盾**（这不是措辞问题，是既有实现分歧）。
- 6 条红已精确复现：worktree 内 `pytest tests/unit/test_resolve_project_root_contract_python.py tests/unit/test_skills_lib_python_resolve_project_root.py` ⇒ **6 failed / 18 passed**（主仓全绿）。失败面比原描述宽：除 `invariant_git_probe_*` 2 条外，还有 `test_python_cli_does_not_honor_env_override`、`invariant_env_override_empty_falls_through` 2 条、`test_behavioral_parity_with_dispatcher_resolver` —— 都是 `PROJECT_ROOT = Path(__file__).resolve().parents[2]` 在 worktree 内取到 worktree 路径导致的 `== str(PROJECT_ROOT)` 断言。

**③ 需要什么决策**

1. **bash helper 是否一并统一到主仓根**（behavior change）：改成则 orchestrator 在 worktree 内解析到主仓 ⇒ `.rddf` 落点从 worktree 变主仓（与 ADR-0033「worktree-safe / 状态集中到主仓」的既定目标一致，但属**运行时行为变更**，且需同步改 `tests/unit/test_resolve_project_root_contract_bash.sh` 的 toplevel 断言）；不改则必须在契约里显式写成「bash 层例外」，否则「3 实现同一不变式」永远不成立。
2. **两份既有 capability 是否出 MODIFIED delta**：本 change 修改 contract YAML 的 `invariant_git_probe` 语义 ⇒ 直接违反 `consolidate-resolve-project-root-helpers` 已归档的 requirement 正文。不出 delta 则归档后 spec 与代码互斥（且 openspec validate 查不出）。
3. **improvement 缺 `**delta**` + `**语义要求**` 两行**：P0 已明确「未声明 delta ⇒ 不生成 spec delta」。补这两行属 planner 的产物（`fix-worktree-root-resolver-contract` 现为 builder 机械派生的子稿，父稿 `fix-worktree-mode-integrity` 已批准但未声明 delta）。
4. **AC2 的面数**：四处 → 六处（含两份 spec）+ 1 个实现（bash helper），并把「bash 层取舍」写成可判定的 AC。

**④ 已完成 / 未完成**

- 已完成：P0 approve 跑通（`proposal.md` + `builder-handoff` approval_status=approved + iteration 注册）；6 条红与三实现分歧的实测取证；`openspec/changes/` 之外的写盘为零。
- 未完成：本 change 的任何代码改动（P1 design / tasks 未开）。**无半截实现**。

**⑤ 建议的下一步指令草案**

> planner：修订 `fix-worktree-mode-integrity`（或直接修订子稿 `fix-worktree-root-resolver-contract`）—— ① 补 `**delta**: modified consolidate-resolve-project-root-helpers, add-skill-layer-resolve-project-root-helper` + `**语义要求**`（三分支表述）；② AC2 由「四处」扩为六处 + 1 实现；③ 对 ③.1 的 bash helper 取舍给出结论（统一 / 显式例外），并据此调整 Capabilities；然后 builder 重跑 P0 生成 proposal + spec delta。

