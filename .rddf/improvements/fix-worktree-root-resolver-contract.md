---
优先级: P1
来源: 拆自 `fix-worktree-mode-integrity`（planner 2026-11-29 批准，决议见 `.planner-handoff.json::proposal_split`）—— 面 A：worktree 内 commit-gate 恒红，6 条 root-resolver 判据与两份互相矛盾的契约
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已批准（planner 2026-11-29 拆分决议 · 子稿；父稿 fix-worktree-mode-integrity）
主题: 先定 root-resolver 的 SSOT，再让 6 条判据与它一致 —— 解除 worktree 模式的提交死锁
---

**优先级**: P1 | **来源**: 拆自 `fix-worktree-mode-integrity`（已批准） | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: 先定 root-resolver 的 SSOT，再让 6 条判据与它一致 —— 解除 worktree 模式的提交死锁

> 本稿是父稿 `fix-worktree-mode-integrity` 的**面 A 切分**（父稿状态=已批准；拆分为 two changes 的决议记录在
> `.rddf/state/.planner-handoff.json::proposal_split`）。父稿的面 B / 面 C 由后续 change
> `fix-worktree-archive-artifact-integrity` 承接，**不在本稿范围**。

## 架构依据

`rdd-builder` 有 worktree 与 lightweight 两种模式（ADR-0024 / ADR-0036）。2026-11-29 的 change
`fix-commit-gate-generator-fake-green` 在 **worktree 模式**下无法提交：

- `test_resolve_project_root_contract_python.py` 的 5 条 + `test_skills_lib_python_resolve_project_root.py` 的 1 条，
  主仓 24 passed / **worktree 6 failed**（同日两处实测）；
- 直接原因：期望值来自 `PROJECT_ROOT = Path(__file__).resolve().parents[2]`（worktree 里 = worktree 路径），
  而实现按 ADR-0033 返回**主仓根** ⇒ 断言全红；
- 深层原因：仓内**两份契约互相矛盾** —— `skills/_lib/_resolve_project_root_contract.yaml::invariant_git_probe`
  写「返回 `git rev-parse --show-toplevel`」，而 `_lib/cli/__main__.py::resolve_project_root` 的 docstring 与
  ADR-0033 的行为矩阵写「linked worktree ⇒ **主仓根**」；
- 后果：`commit-gate` 的 `verify_commands` 含 `./test.sh --quick`（内含 pytest unit）⇒
  **worktree 模式的 change 无法提交**（fail-closed）。

## 范围

**In Scope**：

- **定 SSOT（先做）**：`skills/_lib/_resolve_project_root_contract.yaml::invariant_git_probe` 改为三分支
  （主仓 ⇒ 主仓根 / linked worktree ⇒ **主仓根** / submodule ⇒ 自身根），与 `_lib/cli/__main__.py` 的 docstring、
  ADR-0033 的行为矩阵**逐条一致**；
- 两份测试文件的期望值来源改为**显式主仓根**（不得再用 `Path(__file__).parents[2]`），
  并**重命名** `test_invariant_git_probe_returns_toplevel_when_in_repo`（名字里的 `toplevel` 会继续撒谎）；
- 便宜守卫：pytest **session 级建 1 个**临时 linked worktree，直接对两个 impl 调
  `resolve_project_root(start_dir=wt)` 断言 == 主仓根（**不**在 worktree 里跑 pytest 子集 ——
  `git worktree add` 建出的是 HEAD 版本，跑子集会假绿）。

**Out of Scope**：

- 面 B（归档读陈旧 change artifacts）与面 C（gate root 不一致）⇒ 后续 change `fix-worktree-archive-artifact-integrity`；
- 不改 `commit-gate` 的判据（D3 / 三判据 / `verify_commands` 选型）；不动 `--quick` 的组成；
- 不把本稿扩成「root 解析的全面重构」。

## 关键场景

1. linked worktree 内调 `resolve_project_root` ⇒ 返回**主仓根**（现状：测试断言 worktree 根 ⇒ 红）。
2. 主仓内调用 ⇒ 返回主仓根（现状绿，保持）。
3. submodule 内调用 ⇒ 返回**自身工作树根**（既有行为，不得回退）。
4. `RDDF_PROJECT_ROOT` 显式 override ⇒ 优先（既有 invariant，不得回退）。

## 技术约束

- SSOT 只能有一份：YAML / docstring / ADR-0033 / 用例**四处任一不一致即视为假绿**；
- 守卫**不得**在临时 worktree 里跑整套 pytest（分钟级 + HEAD 版本假绿）；只直接调 resolver；
- 临时 worktree 必须建在 pytest 的 tmp 下并保证清理（隔离门要求）；
- 若 design 认为契约应反向（worktree ⇒ worktree 根），必须先改实现 + docstring + ADR，**再**改用例（不可只改一半）。

## 验收标准

- [ ] **AC1（红→绿）** session 级 1 个临时 linked worktree：`resolve_project_root(wt) == 主仓根`（两个 impl）+
      submodule 场景 == 自身根 + `RDDF_PROJECT_ROOT` override 仍优先 ⇒ 修复前红；
- [ ] **AC2（SSOT 四处一致）** `_resolve_project_root_contract.yaml` / `_lib/cli/__main__.py` docstring /
      ADR-0033 行为矩阵 / 两份用例**四处一致**（断言关键字同源），且旧名
      `test_invariant_git_probe_returns_toplevel_when_in_repo` 已重命名；
- [ ] **AC3（非回归）** 主仓内既有 24 条全绿；`test_invariant_cwd_fallback_returns_cwd_when_no_git` 的 `/tmp` 假设
      若在 CI/worktree 下不成立，改为 tmpdir（不得留 flaky）；
- [ ] **AC4（门）** `./test.sh --full --regression` 全绿（或仅 `KNOWN_FAILURES` 已登记项）；
      `openspec validate <change> --strict` valid。

## Capabilities

- MUST: worktree 模式的 change 能通过 `commit-gate`。
- MUST: YAML / docstring / ADR / 用例四处判据一致。
- MUST NOT: 在临时 worktree 里跑整套测试来充守卫；不得只放宽用例来「让 worktree 绿」。

## Impact

| 面 | 影响 |
|---|---|
| `skills/_lib/_resolve_project_root_contract.yaml`、`_lib/cli/__main__.py` docstring、ADR-0033 表格 | SSOT |
| `tests/unit/test_resolve_project_root_contract_python.py`、`test_skills_lib_python_resolve_project_root.py` | 6 条 + 新增 1 条 |
| 所有 worktree 模式的 change | 解除「无法提交」死锁 |
