---
优先级: P2
来源: 2026-12-08 change `fix-worktree-state-write-target` 归档后审稿（critic SF-1 + build 实测 F2/F3）—— 该 change 把「上游阶段入口在 linked worktree cwd 下静默丢失 state」变成 rc=3 拒绝，但**只覆盖 5 个 mixed 入口**；同形态的 state-only 入口（rdd-arch）与「主仓子目录」形态仍在类外，且已归档 improvement 的 AC-11「清单闭合」用的是字面 grep ⇒ 匹配不到 `--show-toplevel` / `RDDF_PROJECT_ROOT` 变体，**字面为真而类未闭合**
阶段: phase-4
分类: core-impl
类型: fix
状态: "✅ **已完成并归档**（2026-12-08 归档） · 原记录：已批准（2026-12-08 · planner · metis 第 1 轮 15 条 finding 已逐条并入 · 4 个待裁决点按建议采纳 · 段 1 待实施，段 2 另开 change）"
主题: 段 1 = cwd 身份判定 + 有界分类表（机制）；段 2 = state-only 入口的 state 根归一（依赖两个待裁决点）
依赖: fix-worktree-state-write-target（已归档 2026-12-08，守卫 `guard_stage_script_cwd`）；fix-worktree-root-resolver-contract（已归档，三个根的 taxonomy + canonical-root 契约）；fix-spec-delta-modified-body-duplication（已归档 2026-11-29，delta 载体形态已可用）
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

**优先级**: P2 | **来源**: 归档后审稿（critic SF-1 + 实测）+ metis 第 1 轮 | **阶段**: phase-4 | **分类**: core-impl | **类型**: fix

**主题**: 段 1 = cwd 身份判定 + 有界分类表（机制，让下一次出现新根写法时**机制自己会红**）；段 2 = state-only 入口的 state 根归一（依赖两个待裁决点）

## metis 结论（第 1 轮 · 2026-12-08 · 权威轮 · 已并入）

> 载体规则：planner 写集不含 `.rddf/reviews/` ⇒ metis 结论落**本段**（不另开审稿文件）。

| # | metis finding | 处置 |
|---|---|---|
| 1 | **必须**：把「state-only」改成三角色显式拆分（tool / artifact / state），否则「整根换 canonical」会让 quality gate 扫主仓陈旧 ADR ⇒ 假绿 | ✅ 采纳（段 2 的硬约束 + AC-13） |
| 2 | **必须**：裁决 change worktree (a) 与「用户项目本身是 linked worktree」(b) 两种语义 | ✅ 采纳（拆成段 1/段 2；段 2 以两个待裁决点为闸门） |
| 3 | **必须**：AC-8 与既有测试直接矛盾（`test_worktree_stage_guard.bats:132-139` 断言「主仓子目录 ⇒ 0」） | ✅ 采纳（AC-9 改写为「18 条不变 + 1 条按本 change 翻转 + 新增 N 条」） |
| 4 | **必须**：AC-6 从「全仓 grep 表」改成有界 manifest + 可自测扫描器（key 用 `(file, pattern_id)`；`registered` 必须指向存在的 improvement） | ✅ 采纳（段 1 的 AC-11 + 分类表 schema） |
| 5 | **必须**：delta 载体二选一（生成器单模式，`**delta**: modified <cap>` ⇒ MODIFIED，否则 ⇒ ADDED，**不能同时**） | ✅ 采纳（段 1 只 MODIFIED；段 2 的 ADDED 归另开 change） |
| 6 | **必须**：AC-4 二选一（deps 两项要么进 In Scope，要么移出 AC + 真实 backlog 引用） | ✅ 采纳（移出段 1，进「登记项」段 2，并指向本文件） |
| 7 | **高**：补齐缺失 AC（arch_quality_report / artifact 读根不回归 / 其他 state 文件 / 幂等 / env 矩阵 / 写失败 / 并发 / 安装布局 / isolation / `bash -n` / delta validate / 分类表自测） | ✅ 全部采纳（AC-10..AC-20） |
| 8 | **高**：事实面改写成用户可见症状 | ✅ 采纳（「用户可见症状」列） |
| 9 | **高**：收紧后 Bash 守卫**严格强于** Python `_is_in_worktree`，「同族判据」需加限定；文档反回归清单要补全（含本轮 A commit 引入的措辞） | ✅ 采纳（AC-16 + 措辞修正） |
| 10 | **必须**：指定唯一 state-root 权威（现有 3 套 resolver 对 env / submodule 的语义各不相同） | ✅ 采纳（技术约束「唯一权威」段） |
| 11 | **中**：F3 症状补强（`task_count=None` ⇒ fail-closed worktree） | ✅ 采纳（已核实 `_lib/builder_deps.py:117-151` docstring 明写该语义） |
| 12 | **中**：AC-10「无新增 WARNING」不可机判 | ✅ 采纳（改为 known-failures baseline 比对 + 快照 hash 断言） |
| 13 | **中**：分类表的无主条目（`legacy` / `registered` 必须有 owner） | ✅ 采纳（`legacy` 指向 ADR-0025；`registered` 指向本文件「登记项」段） |
| 14 | **低**：AC-7 变异演练降级（同族 improvement 已因「verifier 无法机判」降过一次，不重犯） | ✅ 采纳（降为 PR 证据） |
| 15 | **低**：实现载体建议（`--path-format=absolute`；两侧 `cd … && pwd -P`；谓词用「pwd -P == 物理 toplevel 且非 linked worktree」） | ✅ 采纳（技术约束段） |

## 交付分段（为什么拆）

metis #13 的判断成立：把「state 根归一 + 守卫收紧 + 分类表 + 文档 + delta」塞进一个 P2 change 不匹配其风险面。参考同族先例 `fix-worktree-root-resolver-contract`（段 1 / 段 2 两段交付）。

| 段 | 内容 | 前置 | 状态 |
|---|---|---|---|
| **段 1** | 守卫谓词收紧（cwd 身份判定）+ 有界分类表 + 文档反回归 + delta（**只 MODIFIED** guard requirement） | 无（语义已定） | **本稿交付** |
| **段 2** | state-only 入口的 state 根归一（rdd-arch 两入口 + 三角色拆分 + env 矩阵 + 并发风险） | **待裁决点 1 / 2**（见末段） | 本稿只留事实与分析，**另开 change** |

## 架构依据

既有契约已定好「根」的标准答案，本稿**不发明第四套**：

- `_lib/_resolve_project_root_contract.yaml`（schema v1，4 invariant）：canonical root = 主仓根（linked worktree 内也归一到主仓，ADR-0033）；`RDDF_PROJECT_ROOT` 优先；非 git ⇒ cwd。已有 3 套实现 + 契约测试（`tests/unit/test_resolve_project_root_contract_bash.sh` / `..._python.py` / `test_resolve_project_root_worktree_guard.py`）。
- 三个根的 taxonomy（`fix-worktree-root-resolver-contract` 决策 1）：**tool root**（工具代码在哪）、**project root**（canonical，state 落这里）、**worktree root**（artifact 权威副本）。`arch_env_check.sh:39` 用 toplevel 定位 `$PROJECT_ROOT/_lib/env_checks.sh` 属**故意的 tool-root 用法** ⇒ 既有裁决：不是漏网，禁止一起清。
- per-root 规则（`2026-12-05-add-worktree-script-smoke-matrix/design.md:20-21`）：**state → canonical 主仓根，artifacts → worktree**。已归档 change 据此**拒绝**做根解析分治（那 5 个入口混有 artifact 读写），改为 fail-loud 守卫。

### 本稿与已归档裁决的关系（必须显式写明）

已归档 `2026-12-08-fix-worktree-state-write-target/design.md:29,38` 曾以「会扩大触发面」为由**否决**把「主仓子目录」判为缺陷。本稿**段 1 取代该否决**，理由 = F3 实测（子目录形态下 `phase1_5_deps.sh` 静默在源码树里写出 `.rddf/state/`，且执行模式判定按缺失输入 fail-closed）。否决的适用范围仅限「mixed 入口」；段 1 的收紧只针对 mixed 入口，state-only 入口的处理在段 2。

## 事实面（2026-12-08 实测；含用户可见症状）

**F1 · rdd-arch 的 state-only 入口在 worktree cwd 下落错根**

| 脚本 | 根默认值 | 写点 | 读侧 |
|---|---|---|---|
| `skills/rdd-arch/scripts/write_arch_handoff.sh:13` | `--show-toplevel \|\| pwd` | `:26 mkdir -p "$PROJECT_ROOT/.rddf/state"` → `.arch-handoff.json`（+ `reflect-friction.log`、`.planner-feedback.json`） | `_lib/gate.py:_check_arch_handoff_exists` / `_lib/arch_quality_gate.py:70,706` / `_lib/adr_catalog.py:127` → `Path(project_root)/".rddf"/"state"/".arch-handoff.json`，project_root = **canonical 主仓根** |
| `skills/rdd-arch/scripts/arch_quality_report.sh:18` | 同上 | `.rddf/state/.arch-quality-report.json`；**并读**同一根下的 ADR / theme doc / Python 文件（`arch_quality_report.sh:26` → `ArchQualityReport.verify(project_root)`） | 同上 |

**用户可见症状**：在 worktree 里跑完 arch → 写入侧**无报错**；`arch_quality_report.sh` 读**同一个** worktree 根 ⇒ **arch 阶段自身门禁假绿通过**；随后 `rdd-planner` 的前置条件 #1（`skills/rdd-planner/SKILL.md:8,242`，handoff 是其 PRIMARY 数据源）从 canonical 根读不到 ⇒ **硬阻断 / 数据缺失**。现象 = 「arch 显示成功、planner 卡住、根因不可见」。

⚠ `write_arch_handoff.sh` 的同一个 `PROJECT_ROOT` 同时扮演**三个角色**（`L17` source `skill_root.sh` + `L56/L70` 的 `sys.path.insert` = tool root；`L31` / `_lib/discover-arch-artifacts.sh:32` / `write_arch_handoff.py:150,159` = artifact 读根；`L26` / `write_arch_handoff.py:192` = state 写根）⇒ **整根换 canonical 会让 quality gate 扫主仓陈旧 ADR（假绿）**；只换 state 路径才是本稿段 2 的本意。

**F2 · 同形态的其他 state-only 入口（登记为段 2 backlog，本段不动实现）**

- `skills/deps/scripts/deps_iteration_sync.sh:26` → 写 `iteration.json`（**项目级 registry**）
- `skills/deps/scripts/deps_render_report.sh:28` → 写 `.rddf/state/.deps-output.md`
- `skills/propose/scripts/propose_change.sh:53` → 写 `roadmap-state.json` + `iteration.json`（**legacy skill**：ADR-0025 已由 rdd-planner 取代）
- `scripts/approve_proposal.sh:24` → `RDDF_PROJECT_ROOT` 变体，写 `.rddf/state/.cross-repo-*.json*`

**F3 · 「主仓子目录」形态是静默的（段 1 的直接对象）**

- `phase1_5_deps.sh` 在主仓**子目录** cwd 下 ⇒ **静默**写出 `<subdir>/.rddf/state/builder/<c>.json`；`.gitignore:10` 的 `.rddf/state/` 是**锚定根**的模式，嵌套路径不被忽略（`git check-ignore` rc=1）⇒ 在 `git status` 里留垃圾树。
- 附带后果：`compute_mode_inputs` 从子目录读不到 `tasks.md` / plan ⇒ `task_count=None` ⇒ 按 `_lib/builder_deps.py:117-151` 的 docstring「None = unknown → **fail-closed (worktree)**」⇒ **执行模式判定被静默地保守化**（`execution_mode_decision` 按缺失输入拍板）。
- 另外 4 个入口在该形态下是**响亮失败**（需要 `$PROJECT_ROOT/openspec/changes/<c>/` 存在）⇒ 静默的是 `phase1_5_deps`。

**F4 · 比较前必须两侧归一（实现约束）**

`_lib/worktree.sh::main_repo_root:86-94` 把相对 `--git-common-dir` 拼成 `$(pwd)/$common_dir` 后取 `dirname` ⇒ 在主仓子目录返回 `/repo/sub/..`（**未折叠**、未解 symlink）⇒ 「cwd 是否等于 canonical root」若按字符串比较会假阴 ⇒ 两侧都要 `cd … && pwd -P`。

**F5 · 判据关系（措辞修正）**

bash 两侧都做 symlink 物理解析（`--absolute-git-dir` vs `cd … && pwd -P`），Python 两侧用 `os.path.abspath`（不解析 symlink）；实测主仓（经 symlink 路径）bash rc=0 / Python `False`、linked worktree（经 symlink 路径）bash rc=3 / Python `True` ⇒ **行为一致**。⚠ **段 1 收紧后 Bash 守卫将严格强于 Python `_is_in_worktree`**（多拒绝「主仓子目录」）⇒ 文档必须写「相关但不等价：Bash 额外拒绝主仓子目录」，不能再写「同族判据」而不加限定。

**F6 · 已归档 change 的「清单闭合」口径不足**

AC-11 的判据是 `grep -rn 'PROJECT_ROOT:-$(pwd)' skills/ scripts/` ⇒ 只覆盖字面 `$(pwd)` 变体；`--show-toplevel || pwd`（F1/F2）与 `RDDF_PROJECT_ROOT` 变体不在口径内 ⇒「无未分类命中」字面为真，**类未闭合**。

## 范围

> 本 change 只交付**段 1**（段 2 另开 change，契约见文末「段 2 契约」）。

**In Scope（段 1）**

1. **守卫谓词收紧**（mixed 入口那 5 个）：判据从「不是 linked worktree」改为「**cwd 的身份必须是项目根**」——
   - 推荐实现（metis #15）：`pwd -P`（物理 cwd）== `git rev-parse --show-toplevel` 的**物理路径**，且该 toplevel **不是** linked worktree（`--absolute-git-dir != --git-common-dir`）⇒ 天然覆盖「主仓子目录」，且对 separate-git-dir / `GIT_WORK_TREE` 更稳；
   - 显式 `PROJECT_ROOT` / `RDDF_PROJECT_ROOT` ⇒ **仍然放行**（逃生阀语义不变；`tests/e2e/script/test_rdd_builder_smoke.bats:41-53` 与 `tests/e2e/agent/scenarios/{b_e1..b_e5,p_e1,p_e8}.json` 依赖它）；
   - 拒绝消息给**固定 token**（`linked worktree` / `subdirectory of the project root`），并规定两者同时命中时的理由优先级；
   - fail-open 不变（git / helper 不可得 ⇒ 放行）。
2. **有界分类表 + 可自测扫描器**（把 F6 的口径补成真闭合）：
   - universe = **写 `.rddf/state/**` 的 stage 入口**（不是全仓 88 处 `show-toplevel`）；
   - 条目 key = `(file, pattern_id)`（不用行号）；两个正交字段：`root_role ∈ {tool, artifact, state}`、`disposition ∈ {aligned, guarded, read-only, waived, legacy, registered}`；
   - `reason` 用**枚举**（不是自由文本）；`registered` 必须指向**存在的** improvement 文件 + 锚点；`legacy` 必须指向删除依据（ADR-0025）；
   - 与既有 `tests/unit/test_resolve_project_root_toplevel_allowlist.py` 的 TARGETS **显式互斥**（该测试管 resolver/spec 表述，本表管 stage 入口脚本）—— metis #4 指出的重叠必须消掉；
   - 扫描器**自测**：canary fixture 覆盖每种已知根写法；新增未登记写法 ⇒ 红；表内过期条目（不再命中）⇒ 红。
3. **文档反回归**：三处活文档 + `_lib/worktree.sh` 的 docstring 同步「收紧后」语义，并清掉旧措辞（见 AC-16）。
4. **delta**：**只 MODIFIED** `consolidate-resolve-project-root-helpers` 的 `upstream-stage-scripts-fail-loud-in-worktree`（加「主仓子目录」场景 + 收紧后的消息 token）；段 2 的 ADDED 归另开 change（生成器单模式，不能同时 MODIFIED + ADDED）。

**Out of Scope（段 1）**

- state-only 入口的 state 根归一（段 2，含 rdd-arch）
- read-only 脚本（`adr_shape_check.sh` / `arch_done_gate.sh` / `arch_env_check.sh` / `propose_quality_hook.sh`）
- tool-root 用法（`arch_env_check.sh:39`，既有裁决）
- `docs/legacy/**`；`skills/propose/**`（legacy，ADR-0025）；`skills/deps/**`；`scripts/approve_proposal.sh`（以上进「登记项」段 2）
- **守卫不覆盖 agent 直接写 `.rddf/state/**` 的路径**（不可机械判；已在活文档登记）
- 不改 P2/P2.5/P3（它们本来就在 worktree 里跑，state 已归一）
- 不新增第四套根解析实现
- **不回改已归档产物**（`openspec/changes/archive/2026-12-08-fix-worktree-state-write-target/**`、已归档 improvement、spec delta）

## 关键场景

- **S1**：主仓**子目录**跑 `phase1_5_deps.sh` ⇒ rc=3 + 固定 token `subdirectory of the project root`（今天：静默在源码树里长出 `.rddf/`，且 `execution_mode_decision` 按 `task_count=None` 保守化）
- **S2**：linked worktree 跑任一 mixed 入口 ⇒ rc=3 + token `linked worktree`（今天行为不变）
- **S3**：主仓根跑上述入口 ⇒ 不触发（今天行为不变）
- **S4**：显式 `PROJECT_ROOT` / `RDDF_PROJECT_ROOT` ⇒ 放行（逃生阀语义不变）
- **S5**：新增一种「根默认取 cwd」写法 ⇒ 分类表测试红（今天：没有任何机制会发现）
- **S6**：分类表里的条目不再命中 ⇒ 测试红（今天：过期条目永久存活）

## 技术约束

- **唯一 state-root 权威（段 1 不改 state 根，但必须先定，否则段 2 会造第四套）**：现有三套 resolver 语义各不相同 —— `_lib/worktree.sh::main_repo_root`（锚 `pwd` 物理路径、不读 env、submodule ⇒ 自身根）；`skills/_lib/orchestrator_entry.sh::_resolve_project_root`（锚 `$PWD` 逻辑路径、**优先 `RDDF_PROJECT_ROOT`**、submodule ⇒ 自身根）；`skills/rddf-session/scripts/rddf_session_hooks.sh::_rddf_resolve_state_root`（`--path-format=absolute`、submodule ⇒ **superproject**，与 ADR-0033 相反）⇒ **段 2 必须点名用哪一套**，并把 session hooks 与 ADR-0033 的分歧登记为已知项。
- **两侧归一再比较**：任何「cwd 身份」判定，两侧都 `cd … && pwd -P`（物理路径）后再比字符串。
- **优先用 `git rev-parse --path-format=absolute --git-common-dir`**（sessions 已在用）替代手工 `$(pwd)/…` + `dirname`，保留旧 git fallback。
- **逃生阀语义不变**：显式 `PROJECT_ROOT` / `RDDF_PROJECT_ROOT` ⇒ 放行；但必须登记「`skills/rdd-arch/SKILL.md:235/294/431` 会先设 `PROJECT_ROOT=$(git rev-parse --show-toplevel …)` ⇒ 若同一 shell 接着 source 入口脚本，按「显式覆盖」判定会**跳过守卫**」这一现实边界（段 1 的形态：守卫在 mixed 入口；段 2 的形态：state-only 入口的 env 优先级矩阵）。
- **fail-open 保持**：git / helper 不可得 ⇒ 放行（诊断型守卫，不是安全门）。
- **rc=3 的既有解读**：调用方（CI / 包装器 / `orchestrator_run`）是否把 3 当可重试或吞掉 stderr ⇒ 需 grep 确认（AC-17）。
- **回滚路径**：revert 代码提交 + 回退文档 / 分类表条目即可（无持久化格式、无公开 API、无状态迁移）。

## 验收标准

**段 1**

- [ ] **AC-1（形态 × 期望 rc 表 · 机判）** helper 用例覆盖：主仓根 ⇒ 0；**主仓子目录 ⇒ 3**；linked worktree 根 ⇒ 3；linked worktree 子目录 ⇒ 3；非 git ⇒ 0；git 不可得 ⇒ 0；submodule 根/子目录 ⇒ 0（fail-open）；bare ⇒ 0（fail-open，**不得写到仓外**）；`--separate-git-dir` ⇒ 0（**旧谓词放行、新谓词不得假阳**）；`GIT_DIR`/`GIT_WORK_TREE` ⇒ 0；symlink cwd（主仓 / worktree 两条）⇒ 与物理路径一致；显式 `PROJECT_ROOT` ⇒ 0。**先红后绿**。
- [ ] **AC-2（mixed 入口 × 5 · 固定 token）** 5 个入口各 2 条：主仓子目录 ⇒ rc=3 且 stderr 含固定 token `subdirectory of the project root`；linked worktree ⇒ rc=3 且含 `linked worktree`；两者同时命中（worktree 子目录）⇒ 理由优先级固定且机判。
- [ ] **AC-3（零写入）** 子目录 / worktree 两种拒绝形态下：主仓与 cwd 两侧 `.rddf/` 均无新增文件（逐文件 sha256 比对），且**不产生** `<cwd>/.rddf/` 垃圾树。
- [ ] **AC-4（既有测试的翻转关系）** `tests/integration/test_worktree_stage_guard.bats` 的现状是 19 条，其中「主仓子目录 ⇒ 0」那条**必须按本 change 翻转** ⇒ 断言改为「**18 条逐字不变 + 1 条按本 change 翻转 + 新增 N 条子目录/双形态用例**」，并在 change 的验证段列出被改动的测试文件与行。
- [ ] **AC-5（执行模式不被保守化）** 子目录调用被拒 ⇒ 不产生 `execution_mode_decision`；正对照：主仓根调用 ⇒ `execution_mode_decision` 的 `task_count` 取自主仓真实 `tasks.md`（非 `None`）。
- [ ] **AC-6（分类表 universe 有界）** 扫描器只覆盖「写 `.rddf/state/**` 的 stage 入口」清单；清单外的命中**不计入**（并有断言：universe 外的命中数不增长）。
- [ ] **AC-7（分类表 schema 机判）** 每条 key = `(file, pattern_id)`；`root_role ∈ {tool, artifact, state}`、`disposition ∈ {aligned, guarded, read-only, waived, legacy, registered}`；`reason` 必须是枚举值；`registered` 指向的 improvement 文件**必须存在**；`legacy` 必须引用 ADR-0025 之类的依据。
- [ ] **AC-8（分类表自测）** canary fixture 覆盖全部已知根写法（`${PROJECT_ROOT:-$(pwd)}`、`${PROJECT_ROOT:-$(git rev-parse --show-toplevel …)}`、`--show-toplevel || pwd`、`RDDF_PROJECT_ROOT:-$(pwd)`、`local PROJECT_ROOT=…`）；**新增未登记写法 ⇒ 红**；**表内过期条目 ⇒ 红**。
- [ ] **AC-9（既有钉死不回归 · 改写后）** 已归档 change 的其余 18 条守卫用例、`test_root_anchoring_residue.bats`（6 条）、`test_phase_root_anchoring.bats`、`test_rdd_builder_phase0_*`（4 个）、`tests/e2e/script/test_worktree_cwd_scripts.bats`、`tests/unit/test_resolve_project_root_contract_{bash.sh,python.py}`、`test_resolve_project_root_toplevel_allowlist.py`、`test_resolve_project_root_worktree_guard.py` 全绿；**逃生阀语义未变**（`tests/e2e/script/test_rdd_builder_smoke.bats:41-53` 与 `tests/e2e/agent/scenarios/*` 依赖显式 `PROJECT_ROOT`）。
- [ ] **AC-10（env 优先级矩阵）** `PROJECT_ROOT` / `RDDF_PROJECT_ROOT` 的组合：未设 / 单设 `PROJECT_ROOT` / 单设 `RDDF_PROJECT_ROOT` / 双设同值 / 双设不同值 / 指向 worktree / 指向主仓子目录 ⇒ 期望值逐条写进用例（**显式覆盖 ⇒ 放行**是硬约束）。
- [ ] **AC-11（`bash -n` + shellcheck）** 改动的脚本与 helper 全部 `bash -n` 通过（有 shellcheck 则跑）。
- [ ] **AC-12（测试隔离门）** `bash tests/scripts/check_test_isolation.sh` 绿（守卫消息里的 `.rddf/…` / `openspec/changes/…` 字面量须锚定或标 `# isolation-ok:`）。
- [ ] **AC-13（rc=3 的调用方解读）** grep 调用方（`set -e` / `|| exit` / `if rc == 3` / `orchestrator_run`）⇒ 无「把 3 当可重试」或「吞 stderr 后继续」的路径；若有 ⇒ 登记并给出处置。
- [ ] **AC-14（delta 可机判）** `openspec validate --strict` 绿；生成的 MODIFIED 段**逐字保留**既有场景 `worktree-cwd-rejected-loudly`，**新增**子目录场景，旧正文不重复（按 `fix-spec-delta-modified-body-duplication` 已定的载体形态）。
- [ ] **AC-15（语料 + 结构门 · 可机判）** `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py` 已刷新且 `tests/unit/test_generate_full_proposal_corpus.py` 绿；`rddf doctor --gate structural` 的 WARNING 集合与 `tests/KNOWN_FAILURES.txt` 基线**逐条相等**（不是「无新增」这种不可机判说法）。
- [ ] **AC-16（文档反回归 · 含本轮 A commit 引入的措辞）** 活文档与代码注释同步收紧后语义；并在活文档里 grep 旧措辞为 0：`主仓及其子目录…放行`、`同源`、`主仓及其任意子目录` ⇒ 涉及 `docs/architecture/workflow-phases.md`（含 2026-12-08 那次 A commit 写入的「主仓**及其子目录**两者相等 ⇒ 放行」）、`_lib/worktree.sh` 的 docstring、`skills/rdd-builder/SKILL.md`、`skills/rdd-planner/SKILL.md`。
- [ ] **AC-17（反向演练 · 降级为 PR 证据）** 判据恒 false / 恒 true ⇒ 对应用例分别变红；恢复后全绿。**结果记入 PR 描述，不作为 verifier 判据**（同族先例 `fix-worktree-root-resolver-contract:35,195`）。

## 段 2 契约（另开 change · 不进本 change 的 Acceptance）

> 段 2 的验收判据在段 2 自己的 change 里定义；下面三条只作**契约预告**，不是本 change 的 AC（生成器只抽「## 验收标准」段 ⇒ 置于此处不会进 proposal 的 `## Acceptance`）。

- **段 2-AC-1（三角色拆分）** `write_arch_handoff.sh` / `arch_quality_report.sh` 显式拆成 `tool_root`（`BASH_SOURCE`/`PKG_ROOT`）/ `artifact_root`（cwd 的 toplevel，读 ADR / roadmap / theme doc）/ `state_root`（canonical，写 `.rddf/state/**`）；**只换 state 路径**，artifact 读根不变。
- **段 2-AC-2（artifact 读根不回归）** 在 worktree 里新建 ADR ⇒ discovery / quality gate 仍能**看到**它；`handoff.adr_count` 与 worktree 的 ADR 集一致（防止「整根换 canonical ⇒ 扫主仓陈旧 ADR」的假绿）。
- **段 2-AC-3（其余 state 文件 + 幂等 + 写失败 + 并发）** `reflect-friction.log` / `.planner-feedback.json` / `arch_complete_revision` 的落点 = canonical；连跑两次 ⇒ 同一 canonical 文件、`arch_complete_revision` 单调递增、无 worktree 副本；canonical 不可写 ⇒ **响亮失败，不回退到 worktree 写**；两个 worktree 并发 ⇒ 显式接受 last-writer-wins（裁决已定）并登记。

## delta 需求（段 1）

**delta**: modified consolidate-resolve-project-root-helpers

**语义要求**: upstream-stage-scripts-fail-loud-in-worktree | 上游阶段脚本（P0 / P1 / P1.5 / planner entry / planner exit）在 cwd 身份不是项目根且未显式设置 PROJECT_ROOT / RDDF_PROJECT_ROOT 时 SHALL 以 rc=3 拒绝执行，原因二选一：cwd 位于 linked worktree，或 cwd 是主仓的子目录（非根）；stderr SHALL 给出可执行的 canonical 项目根路径与固定原因 token（`linked worktree` / `subdirectory of the project root`）；显式 PROJECT_ROOT / RDDF_PROJECT_ROOT 覆盖优先；本要求不改变任何写点落点，artifact 仍以当前工作树为权威副本 | subdir-of-main-repo-rejected-loudly | cwd 是主仓的子目录（不是根）且 PROJECT_ROOT 未设置时运行任一上游阶段脚本 | 脚本以 rc=3 退出，stderr 含固定 token `subdirectory of the project root` 与 canonical 根路径，且不写入任何 state 或 artifact 文件

- **MODIFIED** `consolidate-resolve-project-root-helpers` → `upstream-stage-scripts-fail-loud-in-worktree`：补「主仓子目录 ⇒ rc=3」场景 + 收紧后的固定消息 token + 「显式覆盖仍放行」。
- 载体形态：`generate_full_proposal.py:596-657` 是**单模式**（`**delta**: modified <cap>` ⇒ MODIFIED；否则 ⇒ ADDED）⇒ **段 1 只能 MODIFIED**；段 2 的 ADDED `stage-entry-state-root-alignment` 归另开 change。
- 若 P0 决定段 1 不带 delta ⇒ 必须在 proposal 里显式 `skip_specs`（**不得**同时声称要 delta）。

## 登记项（段 2 backlog · 本稿内的 owner）

分类表中 `disposition = registered` 的条目**指向本节**（不另开 improvement 文件，避免第二份草案再走一轮 metis）：

| 条目 | 事实 | 处置 | 依据 |
|---|---|---|---|
| `skills/deps/scripts/deps_iteration_sync.sh:26` | 写 `iteration.json`（项目级 registry） | registered（段 2 候选） | 本文件 §登记项 |
| `skills/deps/scripts/deps_render_report.sh:28` | 写 `.rddf/state/.deps-output.md` | registered（段 2 候选） | 本文件 §登记项 |
| `skills/propose/scripts/propose_change.sh:53` | 写 `roadmap-state.json` + `iteration.json` | legacy | ADR-0025（canonical 路径 = rdd-planner stage entry） |
| `scripts/approve_proposal.sh:24` | `RDDF_PROJECT_ROOT` 变体，写 `.rddf/state/.cross-repo-*.json*` | registered（段 2 候选，频次低） | 本文件 §登记项 |
| `docs/legacy/**` | v2 已归档脚本 | legacy | 归档目录本身 |

## 实施建议

- 走 **rdd-builder** 常规路径（非 rdd-quick）：触及既有 helper 语义 + 既有契约测试 + 新的分类表扫描器，**公共行为契约面**。
- 段 1 建议拆成 3 个 commit：① 守卫谓词收紧 + 形态用例（含既有那条翻转）；② 分类表 + 扫描器自测；③ 文档反回归 + delta 载体。
- 先跑 AC-1/AC-4 的红→绿，再扩 AC-6..AC-8。

## 裁决结论（2026-12-08 · 用户已确认，4/4 按建议采纳）

1. **段 2 语义 · change worktree (a) vs 持久 worktree (b)** ⇒ **采纳倾向方案**：段 2 采用三角色拆分（`state_root` = canonical、`artifact_root` = cwd 的 toplevel、`tool_root` = `BASH_SOURCE`/`PKG_ROOT`），并规定「cwd 位于 `<project>/.rddf/wt/**`（change worktree）⇒ 拒绝执行」。理由：(a) 下 arch 的 artifact 在 worktree、state 归主仓会产生「描述主仓不存在的 ADR」的半真状态，而 arch 本应在建树前跑；(b) 是 ADR-0033 的既定语义，必须能跑。
2. **段 2 并发** ⇒ **采纳**：显式接受 last-writer-wins 并登记（per-root 规则早已规定 state → canonical，P2/P2.5/P3 就是从 worktree 写主仓 state）⇒ 不引入来源记录机制。
3. **deps 两项** ⇒ **采纳**：段 1 不做，`disposition = registered` 指向本稿 §登记项（段 2 候选），不留「若仅登记则写理由」这类逃生条款。
4. **段 1 delta** ⇒ **采纳**：带 delta，且**只 MODIFIED** `upstream-stage-scripts-fail-loud-in-worktree`（生成器单模式，见 §delta 需求）。

**对段 1 的影响**：无阻塞。上述 4 条中只有 1、2 约束段 2（另开 change），3、4 已按裁决写进本文的登记项与 delta 需求段。
