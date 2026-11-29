---
优先级: P1
来源: 段 2（父稿 `fix-worktree-mode-integrity` 面 A 段 2）；前置 `fix-spec-delta-modified-body-duplication` 已于 2026-11-29 归档；metis 第 1 轮（2026-11-29）
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已落地（2026-11-30 归档 `2026-11-30-fix-canonical-root-wrapper-spec` · capability = add-skill-layer-resolve-project-root-helper；very-long 冻结清单 -1）
主题: 让 skill 层 wrapper 的 capability spec 与已落地的 canonical-root 契约对齐（契约面之二）
---

**优先级**: P1 | **来源**: 父稿面 A 段 2（前置已归档）+ metis 1 轮 | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: 让 skill 层 wrapper 的 capability spec 与已落地的 canonical-root 契约对齐（契约面之二）

**delta**: modified add-skill-layer-resolve-project-root-helper

**语义要求**: skill-layer-python-wrapper | modifies: add-skill-layer-resolve-project-root-helper `skills/_lib/_python_resolve_project_root.py` SHALL expose a single `resolve_project_root()` function that mirrors the bash helper. Resolution flow: 1) `RDDF_PROJECT_ROOT` when set; 2) otherwise `_lib.cli.__main__.resolve_project_root()` (submodule-aware git probe per ADR-0033) returning the canonical project root; 3) `os.getcwd()` fallback outside any git repo. | wrapper resolves correctly without env injection | a skill script imports `from skills._lib._python_resolve_project_root import resolve_project_root` and invokes it from a project subdirectory (no `RDDF_PROJECT_ROOT` env var) | the wrapper SHALL call `_lib.cli.__main__.resolve_project_root()` and return the canonical project root — the main repo root for a main repo AND for a linked worktree, and the submodule's own root inside a submodule

## 架构依据

姊妹稿 `fix-canonical-root-contract-spec` 处理的是 `consolidate-resolve-project-root-helpers`；
本稿处理**另一份** capability —— `add-skill-layer-resolve-project-root-helper`（skill 层 wrapper）。

它与已落地的 canonical-root 契约同样互斥（1 个 requirement 正文 + 1 个场景的 THEN）：

| 位置 | 现有断言 |
|---|---|
| `skill-layer-python-wrapper` 正文第 2 步 | 「…call `_lib.cli.__main__.resolve_project_root()` (submodule-aware git probe per ADR-0033)」—— 语义没错，但没说是 canonical root |
| scenario `wrapper resolves correctly without env injection` | 「…which returns the git toplevel」/「AND the wrapper SHALL return the git toplevel as the project root」 |

⇒ 与实现（wrapper 委托给 CLI resolver，CLI resolver 返回 **canonical root**）不一致；
`openspec validate` **不报**（它不比对 spec 与代码）。

**与姊妹稿的分工**：两份 capability 各自的 delta 由**各自的 change** 产出 ——
`delta_target_capability` 只解析**一个** capability 名（`fix-spec-delta-modified-body-duplication` 的
proposal 明确把「单 capability 限制」列为**另案**）⇒ 用「一个 change + 载体文件绕过」会引入仓内未支持的机制。

## 决策

### D-1 场景**标题**保留，只改正文与 THEN

与姊妹稿同：场景改名 ⇒ 旧场景被逐字保留 + 新场景追加 ⇒ 两条 THEN 矛盾而 validate 仍绿（D 形）⇒ 禁止。
本稿的标题 `wrapper resolves correctly without env injection` **不含 toplevel** ⇒ 本稿无标题残留。

### D-2 `- **AND**` 行会被载体压成 THEN（机制事实）

载体的场景块只有 `- **WHEN**` 与 `- **THEN**` 两行 ⇒ 本场景原有的第 3 行
（`- **AND** the wrapper SHALL return the git toplevel as the project root`）**会被整体替换**掉
⇒ 其语义并入新的 THEN（canonical root 三分支）⇒ **不是漏改，是替换**。

### D-3 `modifies:` 需要一次文档化变换

CI 跑 `python3 skills/_lib/validate_delta_targets.py <change>`（`.github/workflows/test.yml:146`），
它从 MODIFIED requirement body 前 5 行找 `modifies: <cap>`，找不到就回落成 change 自己的名字 ⇒ 目标判为不存在 ⇒ CI 红。
载体是**单行** ⇒ `modifies:` 与正文同行 ⇒ 生成后做一次**机械变换**把 `modifies: <cap>` 拆成独立行
（与仓内既有 7 处写法一致）。

## 范围

**In Scope**：

1. `add-skill-layer-resolve-project-root-helper` 的 `skill-layer-python-wrapper` 正文 + 1 个场景块
   （`wrapper resolves correctly without env injection` 被同名替换；`- **AND**` 行并入新的 THEN）；
   其余既有场景（`wrapper honors RDDF_PROJECT_ROOT override` / `wrapper does not trigger circular import` /
   `no-direct-dispatcher-import` / `behavior-parity-with-dispatcher`）**逐字保留**；
2. **常驻漂移守卫**：把本 capability 的主 spec 加入 `tests/unit/test_resolve_project_root_toplevel_allowlist.py`
   的 TARGETS（与姊妹稿共用同一个守卫文件）；
3. 归档后的**收口 commit**（`git.openspec_tracked=false` ⇒ 归档流程不提交 `openspec/specs/**`）。

**Out of Scope**：

- 不改任何**代码**；不改场景标题（不需要改）；不动 delta 生成器与 openspec 语义；
- 不改另一份 capability（⇒ 姊妹稿）；
- 不写 `## Purpose`（全仓 150/165 份 spec 都是占位，已有独立立项结论）。

## 验收标准

- [ ] **AC1（token 级 allowlist · 常驻）** 本 capability 的主 spec 进入
      `tests/unit/test_resolve_project_root_toplevel_allowlist.py` 的 TARGETS；**除 `#### Scenario:` 标题行外**，
      每处 `toplevel` 必须命中登记 allowlist（唯一合法项 = 否定式表述）⇒ 修复前红、修复后绿；
- [ ] **AC2（场景守恒 · 可判形式）** 每个 requirement 内 `#### Scenario:` 标题的**有序列表**与归档前逐条相同，
      且 delta 块内**未追加**新场景；
- [ ] **AC3（归档前 fail-fast）** change-local delta 过 AC1 的同一判据 **且**
      `python3 _lib/validate_delta_targets.py <change>` ⇒ **exit 0**；
- [ ] **AC4（同义 · 可判）** 主 spec 正文含 canonical project root / main repo root / submodule 三个分支关键词；
- [ ] **AC5（very-long 按预期 -1）** 该 capability 的 `requirements[0]` 从 `FROZEN_VERY_LONG` **消失**
      ⇒ `FROZEN_TOTAL` 按预期 -1、冻结清单同步更新；
- [ ] **AC6（结构不倒退 + 范围门）** `test_spec_requirement_form.py` 全仓形态扫描仍绿；
      `git diff --stat openspec/specs/**` **恰为 1 个文件**，改动只落在 1 个 requirement 正文 + 1 个场景块；
- [ ] **AC7（归档后收口 commit）** `git status --short openspec/specs/` **为空**，且有一条提交信息含该 spec 路径；
- [ ] **AC8（门）** 语料快照已刷新且本 improvement **已入库**；`openspec validate --all` ⇒ 0 failed；
      `pytest tests/unit/` 全绿；`./test.sh --full --regression` 全绿（或仅已登记的既有失败）。

## Capabilities

- MUST: 该 capability spec 的 git-probe 语义与**已落地的契约与实现**一致（canonical root 三分支）。
- MUST: 场景守恒（既有场景名的有序列表逐条不变、不追加新场景）。
- MUST: 漂移判据**常驻**（allowlist pytest 覆盖主 spec）。
- MUST NOT: 改名场景；不得手写 delta；不得跳过归档后的收口提交。

## Impact

| 面 | 影响 |
|---|---|
| `openspec/specs/add-skill-layer-resolve-project-root-helper/spec.md` | 1 个 requirement 正文 + 1 个场景块 |
| `tests/unit/test_resolve_project_root_toplevel_allowlist.py` | TARGETS 加入本 capability 的主 spec |
| `tests/unit/test_spec_requirement_length.py` | `FROZEN_TOTAL` -1、`FROZEN_VERY_LONG` 删 1 条 |
| `tests/fixtures/proposals_corpus_snapshot.json` | 本 improvement 入库 ⇒ 语料快照刷新 |

## 边界

- **归档失败/半写** ⇒ `git restore openspec/specs/` 回滚；
- **主 spec 被别的 change 同时改** ⇒ 归档前确认该 capability 未被其它 change 的 delta 覆盖；
- **delta 落点目录名拼错** ⇒ openspec 可能新建 capability ⇒ AC3 的 fail-fast 覆盖；
- **全局安装面**：`skills/_lib/…` 是用户看得见的路径，canonical `_lib/…` 只在源码仓 ⇒ 正文给两个路径；
- **`## Purpose` 仍是占位符**：全仓债，独立立项。
