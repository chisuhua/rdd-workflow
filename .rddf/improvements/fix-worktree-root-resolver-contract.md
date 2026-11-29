---
优先级: P1
来源: 拆自 `fix-worktree-mode-integrity`（planner 2026-11-29 批准）；r2 按 builder `feedback-20261128-001` 扩面；r3 按 metis 第 2 轮结论重写
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已落地（2026-11-29 归档 `2026-11-29-fix-worktree-root-resolver-contract` · 段 1；批准于 planner 2026-11-29 r3）· 段 2（两份 capability 的 MODIFIED delta）待 `fix-spec-delta-modified-body-duplication` 落完后另开 change
主题: 消灭 root-resolver 的 dual-root —— 三个实现、六处断言面、两份副本一致，先解除 worktree 提交死锁
---

**优先级**: P1 | **来源**: 拆自父稿 + builder 实测 + metis 2 轮 | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: 消灭 root-resolver 的 dual-root —— 三个实现、六处断言面、两份副本一致，先解除 worktree 提交死锁

> 本稿是父稿 `fix-worktree-mode-integrity` 的**面 A 切分**。面 B / 面 C 由 `fix-worktree-archive-artifact-integrity` 承接。

## 修订记录

**r2（触发 = builder `feedback-20261128-001`）**：契约面 4→6、发现第三个实现、6 条红的面更宽。

**r3（触发 = metis 第 2 轮）**，采纳的纠偏：

1. **`orchestrator_entry.sh` 有两份逐字节相同的副本**（`_lib/` 与 `skills/_lib/`，各 3547 B，`diff` 为空），
   而 `install.sh:161-162` **只**拷 `skills/_lib/` 那份 ⇒ r2 的 Impact 只列一份 = 必然制造新漂移。载体现已裁决（见「决策 2」）。
2. **「六处」混了三类强度不同的东西** ⇒ 改成带「性质」列的枚举表，并把 AC2 的「逐条同义」（不可机判）
   降级为 **allowlist grep**（可机判）。
3. **新增「三个根」这一层**：tool root ≠ project root ≠ worktree root。`skills/rdd-arch/scripts/arch_env_check.sh:39`
   用 toplevel 定位 `$PROJECT_ROOT/_lib/env_checks.sh` 是**故意**的 tool-root 用法 ⇒ 不是漏网，禁止一起清。
4. **`tests/unit/test_resolve_project_root_contract_bash.sh` 会在修完 A 后由绿转红**（r2 完全没提）：
   它的 `PROJECT_ROOT` 来自 `tests/test_helper.bash:16` 的 `REPO_ROOT`（= checkout 根，**不是** git toplevel）
   ⇒ worktree 内今天绿（helper 返回 worktree 根 == REPO_ROOT），对齐后必红。已补 AC3。
5. **第二份 capability delta 降级为另一个 change**（理由见「范围 · 段 2」）：`add-skill-layer-...` 的
   scenario 在「主仓子目录」语境为真，只在 worktree 语境不精确 ⇒ 不是互斥，不值得为它引入
   「临时源 + 同一生成器」这种不可判的 off-carrier 步骤。
6. **变异演练从验收项降级为 PR 证据**（verifier 无法机判）。
7. **循环依赖已切断**：`fix-spec-delta-modified-body-duplication` 的 AC3 不再拿本稿当语料（见该稿）。
8. **两段交付**：本 change 只做「代码 + 用例 + 文档」，**不带 delta**（P0 需 `skip_specs: true`）；
   两份 capability 的 MODIFIED delta 归段 2，等生成器修好后再做。

## 三个根（本 change 的总纲）

| 根 | 含义 | 谁该用它 | 本 change |
|---|---|---|---|
| **tool root** | rdd-workflow 自身的代码在哪（`_ORCHESTRATOR_DIR` / `$(git rev-parse --show-toplevel)` 定位 `_lib/`） | 工具脚本找自己的 `_lib`、`skills` | **不改**（`arch_env_check.sh:39` 属此类） |
| **project root**（canonical） | 用户项目根，worktree 内归一到**主仓**，`.rddf/state` 落这里 | `resolve_project_root` / bash helper / `RDDF_PROJECT_ROOT` | **本 change 对齐** |
| **worktree root** | 当前 checkout 的工作树（`--show-toplevel`） | git 操作、文件定位 | 不对外暴露为 project root |

r2 把三者当一个根讨论，这是「六处还是第七处」争执的来源。判据：**该调用点的用途是「找工具代码」还是「找用户项目状态」**。

## 架构依据

`rdd-builder` 有 worktree 与 lightweight 两种模式（ADR-0024 / ADR-0036）。2026-11-29 的 change
`fix-commit-gate-generator-fake-green` 在 **worktree 模式**下无法提交：

- 6 条 `resolve_project_root` 用例在 linked worktree 内恒红（主仓 24 passed / worktree 6 failed，两处实测）；
- 直接原因：期望值来自 `PROJECT_ROOT = Path(__file__).resolve().parents[2]`（worktree 里 = worktree 路径），
  实现按 ADR-0033 返回**主仓根** ⇒ `== str(PROJECT_ROOT)` 全红；
- 后果：`commit-gate` 的 `verify_commands` 含 `./test.sh --quick`（内含 pytest unit）⇒ **worktree 模式的 change 无法提交**。

三实现现状（同一 linked worktree 内实测）：

| resolver | 返回 |
|---|---|
| `_lib.cli.__main__.resolve_project_root()` | 主仓根 |
| `skills._lib._python_resolve_project_root.resolve_project_root()` | 主仓根 |
| `skills/_lib/orchestrator_entry.sh::_resolve_project_root`（bash） | **worktree 根** |

`orchestrator_entry.sh:46-52` 把该值以 `RDDF_PROJECT_ROOT` 注入 python orchestrator ⇒ worktree 内
orchestrator 的 `.rddf/state` 落到 worktree，与 ADR-0033「让 `.rddf/state/` 写入集中到主仓库」相反。

## 契约面枚举（带性质）

| # | 位置 | 性质 | 本 change |
|---|---|---|---|
| 1 | `_lib/_resolve_project_root_contract.yaml:41`（`invariant_git_probe` 正文） | 可执行契约（SSOT） | 改写为按上下文表述 |
| 2 | `_lib/cli/__main__.py:7,52-63,76` | 实现 + docstring | 改 docstring；`:76` 的 `--show-toplevel` 属**子模块分支，勿动** |
| 3 | `_lib/_python_resolve_project_root.py:3`（docstring 写 "submodule-aware git toplevel probe"） | 描述性散文 | 改写表述（r2 漏列） |
| 4 | `_lib/orchestrator_entry.sh:39` | 实现（副本 A） | 对齐三分支 |
| 5 | `skills/_lib/orchestrator_entry.sh:39` | 实现（副本 B，全局安装面） | 对齐三分支，且与副本 A **逐字节一致** |
| 6 | `openspec/specs/consolidate-resolve-project-root-helpers/spec.md:11,42` | spec requirement（受 openspec 约束） | **段 2** 用 MODIFIED delta 改写 |
| 7 | `openspec/specs/add-skill-layer-resolve-project-root-helper/spec.md:17-18` | spec requirement（仅 worktree 语境不精确） | **段 2**（见「范围 · 段 2」的理由） |
| 8 | `tests/unit/test_resolve_project_root_contract_bash.sh:8,38-49,53-61` | 用例（会由绿转红） | 改期望值来源 + `/tmp` → `mktemp -d` |
| 9 | `tests/unit/test_resolve_project_root_contract_python.py:32` 等 | 用例（今天红） | 期望值来源改显式主仓根 |
| 10 | `skills/_lib/README.md:232` | 已与决策一致（写「worktree 归一到主仓」） | 不改（显式写「勿动」） |

**已确认不需改**：`skills/_lib/README.md:172,225,232-233`、`skills/_lib/INDEX.md:10`、`USAGE.md:46,49-50`（submodule 语义）。

**已知幽灵引用**：ADR-0033 引用的 `tests/integration/test_execute_main_root.bats` **在仓库里不存在**
（`find tests -name '*main_root*'` 无输出）⇒ 不得在 plan 里当既有守卫引用。

## 决策

### 决策 1：bash helper 统一到主仓根

| 备选 | 后果 | 结论 |
|---|---|---|
| **A. 三分支对齐（主仓 ⇒ 主仓根 / worktree ⇒ 主仓根 / submodule ⇒ 自身根 / 其余 ⇒ 兜底）** | 三实现一致；worktree 内 orchestrator state 回主仓；与 ADR-0033 既定策略一致 | **采纳** |
| B. bash 层保留 toplevel，契约写成「bash 层例外」 | 三实现永久不一致；state 在 worktree 与主仓之间分裂 | 拒绝 |
| C. 只改用例，不动 bash helper 与 spec | 字面「能提交」达成，spec 与代码继续互斥 | 拒绝 |

### 决策 2：实现载体 —— 编辑两份副本 + 一致性断言（**方案 A**）

| 备选 | 后果 | 结论 |
|---|---|---|
| **A. 编辑 `_lib/` 与 `skills/_lib/` 两份，并加机判断言「两份必须逐字节相同」** | `install.sh` 不动；漂移由测试拦住（今天只靠人的记忆） | **采纳** |
| B. 把 `skills/_lib/` 那份改成 forwarder（对齐 `skills/_lib/worktree.sh`） | **全局安装会自递归**：`install.sh:161-162` 只把 `skills/_lib/orchestrator_entry.sh` 装到 `~/.agents/skills/_lib/`，不装 `~/.agents/_lib/` ⇒ forwarder 找不到 canonical ⇒ source 自己 | 拒绝（除非同时改 `install.sh` 的安装清单，超出本 change） |
| C. 两份各自维护、不做一致性断言 | 三个月后再漂移，且无任何测试能发现 | 拒绝 |

## 范围

### 段 1（本 change，P1 hotfix，可直接 P1→P2→P3）

1. **SSOT 改写**：`_lib/_resolve_project_root_contract.yaml::invariant_git_probe` 按上下文表述
   （主仓 ⇒ 主仓根 / linked worktree ⇒ **主仓根** / submodule ⇒ **自身根** / 非 git ⇒ cwd），
   与 `_lib/cli/__main__.py` docstring、ADR-0033 行为矩阵、bash helper 逐条一致；
2. **三实现对齐**：两份 `orchestrator_entry.sh` 的 `_resolve_project_root` 加 submodule 优先分支 +
   `--git-common-dir` 三分支（含 `*) dirname "$common_dir"` 兜底），**锚点仍用 `$PWD`**（不得改用
   `_ORCHESTRATOR_DIR` —— 那会破坏「全局安装服务第三方项目」的既有意图）；
3. **用例改造**：python 两个文件期望值来源改显式主仓根（不得用 `Path(__file__).parents[2]`），
   重命名 `test_invariant_git_probe_returns_toplevel_when_in_repo`（名字里的 `toplevel` 会撒谎）；
   **bats 文件**期望值来源改为 canonical-root 派生（不得用 `${PROJECT_ROOT}`），两处 `/tmp` → `mktemp -d`；
4. **一致性断言**：新增「两份 `orchestrator_entry.sh` 必须逐字节相同」的测试；
5. **便宜守卫**：pytest **session 级**（`tmp_path_factory`）建 1 个 `git worktree add --detach` 的
   linked worktree，直接对三个 resolver 断言 == 主仓根；teardown 双清理（`git worktree remove --force` +
   `git worktree prune`，失败路径也要跑）；`git` / `worktree` 不可用时 `pytest.skip`（skip-not-fail）；
6. **文档**：`skills/_lib/README.md` 的「已知语义边界」段补「bash helper 已对齐」；
   `_lib/_python_resolve_project_root.py` docstring 去掉 "toplevel" 表述。

### 段 2（另一个 change，前置 = `fix-spec-delta-modified-body-duplication` 已落）

- 两份 capability 的 MODIFIED delta（`consolidate-...` 是**真矛盾**：无条件断言 toplevel；
  `add-skill-layer-...` 是**语境不精确**）。段 2 不在本 change，理由：delta 生成器当前会拼接旧正文
  （`fix-spec-delta-modified-body-duplication`），且 P0 的 `**delta**` 载体只支持一个 capability。

**本 change 不带 delta** ⇒ P0 必须设 `skip_specs: true`（openspec 允许「纯 tooling / 文档」形态），
且**不得**在 improvement 里声明 `**delta**` 头（否则 `phase0_approval.sh:174-200` 会在 P0 生成一份残缺 delta 并落盘）。

**Out of Scope**：

- 面 B（归档读陈旧 artifacts）与面 C（gate root 不一致）⇒ `fix-worktree-archive-artifact-integrity`；
- 段 2 的 delta ⇒ 另一个 change；
- 不改 `commit-gate` 判据、不动 `--quick` 的组成、不改 `openspec archive` 语义；
- **不改 ~200 处 `--show-toplevel`**（ADR-0033 已列 Out of Scope）。其中
  `skills/rdd-arch/scripts/arch_env_check.sh:39` 属 **tool root** 用法（定位 `$PROJECT_ROOT/_lib/env_checks.sh`），
  **故意如此**；`install.sh:295,403,427,443` 同属 tool root；`README.md:463` 描述的是这批调用的通用模式，
  与本 change 的 resolver 无关 ⇒ 不在此改（如需统一表述，另案）；
- 不加第四个 resolver、不把 resolver 抽成新模块、不实现 nested worktree 语义（ADR-0033 留未来）。

## 关键场景

1. linked worktree 内调三个 resolver ⇒ 都返回**主仓根**（现状：bash 返回 worktree 根、python 用例红）。
2. 主仓内调用 ⇒ 返回主仓根（现状绿，保持）。
3. submodule 内调用 ⇒ 返回**自身工作树根**（既有行为，不得回退）。
4. `RDDF_PROJECT_ROOT` 显式 override ⇒ 优先（bash 用 `-n`、python 用真值判断；`""` 仍走 git 探测 ——
   `test_invariant_env_override_empty_falls_through` 已把这条钉成契约，不得改成「空串 = override」）。
5. lightweight 模式（无 worktree）⇒ 全部行为不变。
6. 全局安装 + 用户项目是 linked worktree ⇒ 解析到**用户主仓根**（见「跨仓行为变更」）。

## 技术约束

- 两份 `orchestrator_entry.sh` 必须逐字节相同；实现必须与 `_lib/worktree.sh::main_repo_root()` **同分支结构**
  （submodule 优先 / `--git-common-dir` 三条 case + 兜底）；**锚点语义不强制相同**（`main_repo_root` 用 `pwd` 物理路径，
  helper 用 `$PWD` 逻辑路径）⇒ design 必须写明这条差异，并给「符号链接 cwd」下的期望行为；
- `_lib/cli/__main__.py:76` 的 `--show-toplevel` 是**子模块分支的正确实现**，不得在「清 toplevel」时误删；
- 守卫规格：`tmp_path_factory`（session 级，**不是** `tmp_path`）+ `git worktree add --detach` +
  teardown 双清理（`remove --force` + `prune`，失败路径也要跑）+ `shutil.which("git")` 缺失或
  `worktree` 不可用时 `pytest.skip`；
- 不得在临时 worktree 里跑整套 pytest（`git worktree add` 建出的是 HEAD 版本 ⇒ 假绿）；
- requirement 正文（段 2 才用）须 ≤ 500 字符（`openspec validate` 的 very long 阈值）；
- 若 design 认为契约应反向（worktree ⇒ worktree 根），必须先改实现 + docstring + ADR，**再**改用例。

## 验收标准

- [ ] **AC1（红→绿 · 三实现）** `tmp_path_factory` 建 1 个 detached linked worktree：三个 resolver
      （两份 bash 副本各一次 + python wrapper + python CLI）在同一 worktree 内均返回**主仓根**；
      submodule 场景返回自身根；`RDDF_PROJECT_ROOT` override 仍优先 ⇒ 修复前红
      （实测基线：6 failed / 18 passed + bash 返回 worktree 根）；
- [ ] **AC2（allowlist，可机判）** `grep -rn 'toplevel' _lib/cli/__main__.py _lib/_python_resolve_project_root.py
      _lib/_resolve_project_root_contract.yaml _lib/orchestrator_entry.sh skills/_lib/orchestrator_entry.sh`
      的每一处命中都属以下之一：① 子模块分支的正确实现；② 被禁止用法的示例/注释；③ 历史说明。
      出现第四类（把 toplevel 当作 project root 的行为表述）即红；
- [ ] **AC3（bats 用例）** `tests/unit/test_resolve_project_root_contract_bash.sh` 的期望值来源改为 canonical-root
      派生（`git -C "$REPO_ROOT" rev-parse --git-common-dir` 派生，不得用 `${PROJECT_ROOT}`），两处 `/tmp` 改 `mktemp -d`；
      该文件在**worktree 内**跑也必须全绿（今天绿是因为期望值误等于 worktree 根，改 helper 后会红 ⇒ 是该用例先红后修的证据）；
- [ ] **AC4（两份副本不漂移）** 新增断言：`cmp -s _lib/orchestrator_entry.sh skills/_lib/orchestrator_entry.sh`（或内容 hash 相等）；
      并在「全局安装布局」（`~/.agents/skills/_lib/` 只有一份副本）下验证 helper 行为与源码布局一致；
- [ ] **AC5（非回归）** 主仓内三个用例文件全绿；`./test.sh --quick` 绿 **且** 显式跑上述 bats 文件绿
      （`--quick` **不含** bats unit，见 `test.sh` 的 quick 组成 ⇒ 不能只靠 quick 声称已验证）；
      orchestrator 在主仓内解析结果不变、lightweight 归档路径行为不变；
- [ ] **AC6（跨仓行为快照）** 全局安装 + 用户项目是 linked worktree ⇒ `RDDF_PROJECT_ROOT` = **用户主仓根**，
      `.rddf/state` 落用户主仓（不是 worktree）；文档写明可用 `RDDF_PROJECT_ROOT` 显式 override；
- [ ] **AC7（门）** `./test.sh --full --regression` 全绿（或仅 `KNOWN_FAILURES` 已登记项）；
      `openspec validate --all --strict` valid；`test_spec_requirement_length.py` 绿（very-long 零增量）。

**变异演练（PR 证据，不进 AC checkbox）**：① python `resolve_project_root` 的 worktree 分支改回 toplevel
⇒ AC1 红；② bash helper 改回 `--show-toplevel` ⇒ AC1 红；③ 两份副本改成不同内容 ⇒ AC4 红。
每条附命令 + 输出摘要到 PR 描述（verifier 无法机判，故不作验收项）。

## Capabilities

- MUST: worktree 模式的 change 能通过 `commit-gate`。
- MUST: 三个 resolver 在同一上下文返回同一 project root（主仓根 / submodule 自身根）。
- MUST: `_lib/` 与 `skills/_lib/` 两份 `orchestrator_entry.sh` 逐字节一致（并由测试锁定）。
- MUST NOT: 把 tool root 用途的 `--show-toplevel`（`arch_env_check.sh`、`install.sh`）改掉；
  不得只放宽用例来「让 worktree 绿」；不得用 `_ORCHESTRATOR_DIR` 当锚点。

## 跨仓行为变更（批准前需知晓）

对齐后，**全局安装**的第三方项目若**本身是 linked worktree**，rdd-workflow 会把 `.rddf/state/` 写到他们的
**主仓**而不是当前 checkout。这条与 ADR-0033 的既定策略一致（python CLI 今天已是此行为），
但 bash 层的行为会随之改变 ⇒ 已列入 AC6 与文档。若不接受，替代路径是「保留 bash 层 toplevel + 契约写例外」
（决策 1 的备选 B，已拒绝，理由见上）。

## Impact

| 面 | 影响 |
|---|---|
| `_lib/_resolve_project_root_contract.yaml` | SSOT 正文 |
| `_lib/cli/__main__.py` | docstring 行为矩阵（实现不动，`:76` 子模块分支保留） |
| `_lib/_python_resolve_project_root.py` | docstring |
| `_lib/orchestrator_entry.sh`、`skills/_lib/orchestrator_entry.sh` | 两份副本对齐 + 一致性断言 |
| `docs/adr/ADR-0033-*.md` | 行为矩阵补「第三个实现」；顺手删掉对不存在文件的引用（`test_execute_main_root.bats`）—— 仅此一处措辞，不改决策 |
| `tests/unit/test_resolve_project_root_contract_python.py`、`test_skills_lib_python_resolve_project_root.py` | 期望值来源 + 重命名 |
| `tests/unit/test_resolve_project_root_contract_bash.sh` | 期望值来源 + `/tmp` + worktree 下运行 |
| 新增：worktree 守卫用例 / 两份副本一致性用例 | AC1 / AC4 |
| `skills/_lib/README.md` | 「已知语义边界」段补 bash helper 已对齐 |
| 所有 worktree 模式的 change | 解除「无法提交」死锁 |

## 边界（design 必须逐条裁决）

- **符号链接 cwd**（macOS `/tmp→/private/tmp`、CI workspace symlink）：`$PWD`（逻辑）与 `pwd`（物理）不一致 ⇒
  helper 与 `main_repo_root()` 可能给出不同字符串；必须给期望行为并测一例；
- **`--git-common-dir` 不以 `/.git` 结尾**（bare repo / `git init --separate-git-dir` / `core.worktree`）⇒
  落到 `*) dirname "$common_dir"` 兜底；只照抄两条 case 会返回父目录；
- **`$PWD` 会随阶段脚本 `cd` 漂移** ⇒ 注入的 `RDDF_PROJECT_ROOT` 也随之漂移；改动后漂移后果更大（跨 worktree 边界写 state），需在 design 写明是否锚定调用时的 cwd；
- **nested worktree（worktree 套 submodule）**：`--show-superproject-working-tree` 非空 ⇒ 走 submodule 分支 ⇒
  返回 worktree 内那个 submodule 的根（合理但需显式声明）；守卫**不得**对它断言「主仓根」；
- **`orchestrator_run` 吞 stderr**（`orchestrator_entry.sh:66,75,82` 全 `2>/dev/null || true`）⇒ helper 的失败模式在
  orchestrator 路径上不可观测；design 需说明错根时如何被发现；
- **安装面差异**：源码安装下两份副本都在；全局安装只有 `skills/_lib/` 一份 ⇒ 行为必须一致（AC4）；
- **`RDDF_PROJECT_ROOT=""`**：见关键场景 4，不得改成「空串 = override」。

## metis 预算

- 父稿已用 1 轮；本子稿 r2 另起 1 轮（已用，结论已并入 r3）。
- 预算用尽 ⇒ r3 不再送 metis；若批准前仍需第三方意见，应显式授权（不默默再跑）。
