---
优先级: P1
来源: ADR-0066（2026-12-08，worktree 形态下的 state 根处置）+ 段 1 归档后实测 —— 段 1 已把 mixed 入口在中仓子目录 / linked worktree 下变成长跑拒绝，但 **state-only 入口仍在类外**：`skills/rdd-arch/scripts/write_arch_handoff.sh:13` / `skills/rdd-arch/scripts/arch_quality_report.sh:18` 用 `--show-toplevel` 取根 ⇒ worktree cwd 下 handoff 落 worktree 的 gitignored 副本，arch 阶段自身门禁**假绿通过**，缺陷推迟到 `rdd-planner` 前置条件 #1 才暴露成**硬阻断**（根因不可见）
阶段: phase-4
分类: core-impl
类型: fix
状态: "✅ **已完成并归档**（2026-12-08 归档） · 原记录：已批准（2026-12-08 · planner · metis 第 1 轮 23 条已并 · 3 项待裁决点按建议采纳 · 段 A 待实施，段 B 另开 change）"
主题: 多方对称与回归
依赖: ADR-0066（Proposed；critic 模型不可用待补审）；fix-stage-entry-root-alignment（段 1 已归档 2026-12-08）；fix-worktree-root-resolver-contract（三根 taxonomy）；fix-worktree-state-write-target（mixed 入口守卫）
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

**优先级**: P1 | **来源**: ADR-0066 + 段 1 归档后实测 + metis 第 1 轮 | **阶段**: phase-4 | **分类**: core-impl | **类型**: fix

**主题**: state-only 入口的 state 根归 canonical（三角色拆分 + 双根门 + change worktree 拒绝保护），闭合段 1 留下的类外形态

## metis 结论（第 1 轮 · 2026-12-08 · 23 条 · 已并入）

> 载体规则：planner 写集不含 `.rddf/reviews/` ⇒ 结论落本段。

| # | metis finding | 处置 |
|---|---|---|
| 1 | **必须**：段 A 把 `skills/rdd-arch/SKILL.md:147` 的读路径放段 B ⇒ (b) 下 `rddf arch status` 变盲（ADR D5 明写 MUST 同批） | ✅ 纳入段 A（1 行 + AC-13） |
| 2 | **必须**：两入口是 **sourced 函数**，`exit 3` 会杀 agent shell（连带 `rddf_session_hook_close` 不执行 ⇒ orphan session）；调用点无 `\|\| exit` | ✅ 拒绝契约 = 函数 `return 3` + 调用点 `\|\| exit 3`（`SKILL.md:562-563,595-596` 进 In Scope）+ AC-4 |
| 3 | **必须**：三判据 OR 会把「主仓根 + `openspec/*` 分支 + 树内 change 目录」误拒 | ✅ 判据 2/3 **仅在 `toplevel != main_repo_root`（cwd 是 linked worktree）时生效**；AC-4 补该组合 |
| 4 | **必须**：`_read_handoff` 归属——四个 artifact 检查都从 handoff 取相对路径，只换参数等于没改 | ✅ 写死：handoff 从 `state_root` 读、取出的 `adr_dir`/`roadmap_path`/`architecture_dir`/`adr_pattern` 在 `artifact_root` 下 join；AC-3 两条同时成立 |
| 5 | **必须**：Python `resolve_project_root()` **不读** `RDDF_PROJECT_ROOT`（`_lib/cli/__main__.py:39-120`），bash 侧读 ⇒ 两侧不一致 | ✅ 由 bash 解析 `state_root` 并显式传参给 Python；Python 侧沿用 `os.environ.get("RDDF_PROJECT_ROOT") or resolve_project_root()` 惯例 |
| 6 | **必须**：归一必须在入口层，不能改 resolver | ✅ 技术约束写明 `cd … && pwd -P` 在入口包装层 |
| 7 | **必须**：AC-1 的「grep 不到某形态」是伪机判；正确载体是 ledger 测试 | ✅ AC-1 改为 ledger 断言（registered→aligned + `STATE_ROOT=` 行存在 + 保留恰好一条 `PROJECT_ROOT=` 行） |
| 8 | **必须**：文件面是 6+ 个不是 4 个 | ✅ 改写 In Scope 文件清单 |
| 9 | **必须**：AC-7 语义反了（持久 worktree + `PROJECT_ROOT` 应 rc=0 归一） | ✅ 拆 (a)/(b) 两半；`PROJECT_ROOT` 在 (b) 下就是 artifact 根（不改语义） |
| 10 | **必须**：AC-9 的 `chmod` 在 root 下无效 | ✅ 改为「把 `.rddf/state` 换成普通文件」 |
| 11 | **必须**：段 A 应加 `artifact_root` 字段让跨树覆盖可归因 | ✅ 段 A 写 1 个字段（无消费者逻辑）；fingerprint 留段 B |
| 12 | 高：AC-3/S6 走 gate 层（假红发生在 `_lib/gate.py:376` 的 `strict_wrap`） | ✅ AC-3 增 gate 层断言 |
| 13 | 高：AC-14 缺可复跑命令与基线 | ✅ 照段 1 AC-15 写法补全 |
| 14 | 高：`planner_feedback` 三个字段用哪个根 | ✅ 定根 + 签名兼容 + monkeypatch 断言 |
| 15 | 高：delta 第一条 requirement 塞了两件事 | ✅ 拆成 3 条 requirement（state / artifact 读根 / change worktree 拒绝） |
| 16 | 高：旧 worktree 里的陈旧 handoff 副本 | ✅ 段 A 加「cwd handoff 早于 canonical ⇒ 一行告警」 |
| 17 | 高：`version==1` vs `version:3` 登记无落点 | ✅ **纳入本 change 修**（接受 `version in (1,3)`） |
| 18 | 高：登记项 owner 与 ledger `REGISTERED_TARGETS` 不一致 | ✅ 登记项改为「继承段 1，owner 不变」；不新增第二 owner |
| 19 | 高：AC-11「每步都跑 31 条」成本与事实不符（gates 不含 integration bats） | ✅ 拆三条命令、标时机 |
| 20 | 高：逃生阀对 (a) 放行 = 重采纳 ADR 已否决的备选 2 | ✅ `RDDF_ALLOW_WORKTREE_STATE` **只对 (b) 生效**；(a) 无例外 |
| 21-23 | 低：AC 压到 ~10 条 / 段 B 契约标「非承诺」 / 路径写全 | ✅ 已做（AC 16 条，其中 3 条是新增真风险项） |

## 架构依据

本稿执行 [ADR-0066](../../docs/adr/ADR-0066-worktree-state-root-disposition.md)（Proposed）的 Decision 1 / 2 / 5：

- **Decision 1**：`tool_root`（`BASH_SOURCE` / `PKG_ROOT`）/ `artifact_root`（cwd 的 `--show-toplevel` 物理路径）/ `state_root`（canonical，尊重 `RDDF_PROJECT_ROOT`、submodule ⇒ 自身根、worktree ⇒ canonical）。四个写入落点：`.arch-handoff.json` / `.arch-quality-report.json` / `.planner-feedback.json` / `reflect-friction.log` 全落 `state_root`。
- **Decision 1（Python 门）**：`ArchQualityReport.verify` 双根；**handoff 从 `state_root` 读，取出的相对路径在 `artifact_root` 下 join**。
- **Decision 2**：change worktree 拒绝 / 持久 worktree 归一 / `state_root != main_repo_root` 拒绝 / 逃生阀只对 (b)。
- **Decision 5**：消费者读路径同批对齐（`rdd-arch/SKILL.md:147` 进段 A；`rdd-planner/SKILL.md:242,251` 留段 B —— 见「为什么这样切」）。

**为什么整根替换不行**：会让 quality gate 扫主仓陈旧 ADR（比现状更危险的假绿）；oracle 第 1 轮已列为「修复会反噬」。

## 事实面（2026-12-08 代码核对）

**F1 · 三根同变量**（两入口各一份）：`skills/rdd-arch/scripts/write_arch_handoff.sh` 的 `:17`（source `skill_root.sh`）/`:56,:70`（`sys.path.insert`）= tool root；`:31`（`$PROJECT_ROOT/${DISCOVERED_ROADMAP_PATH}`）+ `_lib/arch_quality_gate.py:646,747` = artifact 读根；`:26`（`mkdir -p "$PROJECT_ROOT/.rddf/state"`）+ `skills/rdd-arch/scripts/write_arch_handoff.py:192-195` = state 写根。`arch_quality_report.sh:18,21,26-27` 同形。

**F2 · 后置钩子同根**：`write_arch_handoff.sh:52-80` 用同一 `PROJECT_ROOT` 跑 reflect（写 `reflect-friction.log`）与 `safe_recompute_planner_feedback(root)`（读 handoff / improvements、写 `.planner-feedback.json`）。

**F3 · artifact 检查依赖 handoff 的相对路径**：`_check_arch_alignment`（`arch_quality_gate.py:645-650`）、`_check_adr_clarity`（`:676-678`）、`adr_shape_findings`（`:372-373`）、`shape_baseline_path`（`:472-475`）都从 `_read_handoff(project_root)` 取路径。⇒ 「artifact 检查换根」不能只改一个参数。

**F4 · 两入口是 sourced 函数**：`write_arch_handoff()`（`write_arch_handoff.sh:12`）、`run_arch_quality_report()`（`arch_quality_report.sh:17`），调用点 `skills/rdd-arch/SKILL.md:562-563,595-596` 均无 `|| exit`。

**F5 · 用户可见症状**：worktree 里跑完 arch ⇒ 主仓 `rddf arch status` / `rddf doctor` 看不到 handoff；`skills/rdd-planner/SKILL.md:242` 相对 cwd 读 ⇒ 硬阻断且报错不提「arch 曾在 worktree 跑过」。

## 范围

> 本稿只交付**段 A**；段 B 契约见文末附录（**非验收、非承诺**）。

**In Scope（段 A）**

1. **三角色拆分**（`write_arch_handoff.sh` / `arch_quality_report.sh`）：`tool_root`（源码 / 全局安装 / 项目本地 `.opencode` 三种布局都要能 source `_lib`）/ `artifact_root` / `state_root`；入口层做 `cd … && pwd -P` 归一，**不改 resolver**。
2. **四个写入落点**（`state_root`）+ `safe_recompute_planner_feedback` 拆 `(artifact_root, state_root=None)`。
3. **Python 双根门**：`verify(artifact_root, state_root)`；handoff 从 `state_root` 读、相对路径在 `artifact_root` 下 join；`_check_handoff_actionable` 接受 `version in (1, 3)`。
4. **形态分治保护**：change worktree 拒绝（三判据，判据 2/3 仅在 linked worktree 下生效）；`state_root != main_repo_root` 拒绝；逃生阀 `RDDF_ALLOW_WORKTREE_STATE=1` **只对持久 worktree**。
5. **函数化拒绝契约**：两入口 `return 3`；`skills/rdd-arch/SKILL.md:562-563,595-596` 的调用点改 `|| exit 3`（并在拒绝时不执行 `rddf_session_hook_close`）。
6. **`write_arch_handoff_env.py` 兼容**：不设 `STATE_ROOT` ⇒ 回落 `PROJECT_ROOT`（`tests/integration/test_arch_handoff_extraction.bats:36-60` 以 `PROJECT_ROOT=` 直接调它）。
7. **`artifact_root` 字段**：handoff 写 1 个字段（无可消费者逻辑）⇒ 让「同一 canonical 文件被另一棵树覆盖」可归因。
8. **陈旧副本告警**：cwd 的 `.rddf/state/.arch-handoff.json` 存在且早于 canonical ⇒ 打印一行告警（不阻断）。
9. **消费者 1 条**：`skills/rdd-arch/SKILL.md:147` 的 `rddf arch status --project-root "$PROJECT_ROOT"` 改为 canonical。
10. **ledger 翻面**：`tests/unit/test_stage_entry_root_write_points.py` 中两文件 `registered`/`state-only-pending` → `aligned`。
11. **既有钉死不回归** + delta（ADDED 3 条 requirement）。

**Out of Scope（段 A）**

- **fingerprint 检测**（`adr_fingerprint` + 消费侧告警）—— 段 B
- **并发确定性测试**（两 worktree 按序写 ⇒ 后者生效）—— 段 B（但段 A 的「窗口变宽」显式登记，见后果）
- **submodule 语义测试**（自身根 vs session 层 superproject）—— 段 B
- **`rdd-planner/SKILL.md:242,251` 的读路径** —— 段 B
- session 层 submodule 统一（ADR D4 不做）
- deps 两入口 + `scripts/approve_proposal.sh`（**继承段 1 的登记项，owner 不变**）
- 不改段 1 已归档产物（守卫 / 测试语义）

## 关键场景

- **S1**：持久 linked worktree 跑 arch ⇒ 四个 state 文件全落 canonical；cwd 的 `.rddf/state/` 不出现；artifact 仍读 cwd。
- **S2**：change worktree 跑任一入口 ⇒ `return 3` → 调用点 `exit 3` + token `change worktree` + 两侧零写入。
- **S3**：手工 `git worktree add ../x`（路径不在 `.rddf/wt/`）⇒ branch `openspec/*` 判据命中 ⇒ 拒绝。
- **S4**：**主仓根 + `openspec/*` 分支 + 树内 change 目录** ⇒ **不拒绝**（判据 2/3 仅在 linked worktree 下生效）。
- **S5**：`PROJECT_ROOT` 设置：持久 worktree ⇒ rc=0 且归一（它是 artifact 根）；change worktree ⇒ 拒绝。
- **S6**：`STRICT_ARCH_GATE=yes` + 持久 worktree ⇒ `_lib/gate.py:376` 的 `strict_wrap(_check_handoff_actionable)` 不 fail。

## 技术约束

- **`state_root` 权威**：bash 用 `skills/_lib/orchestrator_entry.sh:38-63::_resolve_project_root`；Python 用 `os.environ.get("RDDF_PROJECT_ROOT") or resolve_project_root()`（`_lib/cli/archive_cmd.py:26-34` 的既有惯例）。**不用** `_rddf_resolve_state_root`（session 层，submodule ⇒ superproject）。
- **归一位置**：入口包装层；resolver 不动。
- **判据合取**：判据 1（`<state_root>/.rddf/wt/` 前缀）单独生效；判据 2（branch `openspec/*`）/ 3（树内同名 change 目录）**仅在 `toplevel != main_repo_root` 时生效**。
- **拒绝契约**：函数 `return 3` + 调用点 `|| exit 3`；`return` 路径不得写任何文件。
- **逃生阀范围**：`RDDF_ALLOW_WORKTREE_STATE=1` 只对持久 worktree；change worktree 无例外（否则重采纳 ADR 已否决的备选 2）。
- **fail-open**：git / resolver 不可得 / 非 git / bare / detached HEAD ⇒ 放行；写失败**不得**回落 worktree。
- **`planner_feedback` 字段定根**：`worktree_root` / `branch` / `codebase_commit` = artifact 根（诊断语义 = 哪棵树跑的 arch）；lock / 读 handoff / 写 feedback = state 根。签名 `compute_planner_feedback(artifact_root, state_root=None)`，`None` ⇒ 取 artifact。
- **回滚路径**：撤销双根拆分即回现状；`artifact_root` 是 handoff 增量字段（`version: 3` 已存在）⇒ 无数据迁移。
- **公共 API**：`write_arch_handoff_env.py` 的 `PROJECT_ROOT` 仍是主输入（`STATE_ROOT` 可选）；两个 sourced 函数签名不变（只多返回码）。

## 验收标准

- [ ] **AC-1（ledger 翻面 · 机判）** `tests/unit/test_stage_entry_root_write_points.py` 中两文件 `disposition` 从 `registered` 翻为 `aligned`、reason 从 `state-only-pending` 翻为 `state-root-aligned`；两文件仍**恰好一条** `PROJECT_ROOT="${...:-...}"`（语义定为 artifact 根）且**新增** `STATE_ROOT=` 行（断言存在）；`REGISTERED_TARGETS` 仍指向存在的 improvement。**先红后绿**。
- [ ] **AC-2（四个写入落点）** 持久 worktree 跑一次 ⇒ `.arch-handoff.json` / `.arch-quality-report.json` / `.planner-feedback.json` / `reflect-friction.log` 全在 canonical；worktree 侧 `.rddf/state/` 无这四个文件（逐文件断言）。
- [ ] **AC-3（双根 · 两条同时成立）** 构造「artifact 在 A 树、handoff 在 B 树」：① A 树的 ghost ADR 被 `arch_alignment` 检出（False）；② B 树的 handoff 被 `arch_handoff_actionable` 读到（True）；③ gate 层 `_lib/gate.py:376` 的 `strict_wrap(_check_handoff_actionable)` 在 (b) 下不 fail（对照：单根实现 ①② 至少一条反）。
- [ ] **AC-4（change worktree 拒绝 · 三判据 + 合取）** ① 路径前缀命中 ⇒ 拒绝；② 手工 worktree（路径不在 `.rddf/wt/`）branch `openspec/*` ⇒ 拒绝；③ 树内同名 change 目录 ⇒ 拒绝；④ **主仓根 + `openspec/*` 分支 + 树内 change 目录 ⇒ 不拒绝**（合取）；⑤ 持久 worktree ⇒ 不拒绝。
- [ ] **AC-5（假阳反向用例）** 项目自身 clone 在 `/x/.rddf/wt/foo` 且 cwd 是该仓根 ⇒ 放行。
- [ ] **AC-6（state_root 非 canonical）** `RDDF_PROJECT_ROOT` 指向 worktree ⇒ 拒绝 + token `state root is not canonical`；指向 canonical ⇒ 放行。
- [ ] **AC-7（逃生阀 · 两半）** ① change worktree + `RDDF_ALLOW_WORKTREE_STATE=1` ⇒ **仍拒绝**（无例外）；② 持久 worktree + 同一开关 ⇒ 放行且四文件落 canonical；③ `PROJECT_ROOT` 设置：持久 worktree ⇒ rc=0 归一；change worktree ⇒ 拒绝。
- [ ] **AC-8（函数化拒绝契约）** 两入口 `return 3`；`skills/rdd-arch/SKILL.md:562-563,595-596` 的调用点 `|| exit 3`；断言拒绝时 `rddf_session_hook_close` **不执行**（不产生 `sessions.json` 变更）。
- [ ] **AC-9（零写入 + 写失败不回落）** 拒绝形态下两侧 `.rddf` 无新增（逐文件 sha256）；canonical `.rddf/state` 被替换为**普通文件**（写必失败，与 uid 无关）⇒ 非零退出 + 消息；worktree 侧无回退副本。
- [ ] **AC-10（幂等 + 陈旧副本告警）** 持久 worktree 连跑两次 ⇒ 同一 canonical 文件、`arch_complete_revision` 单调递增、无 worktree 副本；worktree 侧遗留的旧 handoff ⇒ 一行告警（不阻断）。
- [ ] **AC-11（`write_arch_handoff_env.py` 兼容）** 只设 `PROJECT_ROOT` 直接调它 ⇒ 行为不变（`test_arch_handoff_extraction.bats:36-60` 绿）；设 `STATE_ROOT` ⇒ state 落该根。
- [ ] **AC-12（`version` 兼容）** `_check_handoff_actionable` 接受 `version in (1, 3)`：写者产出 `version: 3` 时该 check **不**报永久 warning（对照：现状每次都报）。
- [ ] **AC-13（消费者 · arch status）** `skills/rdd-arch/SKILL.md:147` 改用 canonical 根；在持久 worktree 下 `rddf arch status` 能读到 handoff（不是 `No .arch-handoff.json yet`）。
- [ ] **AC-14（安装布局）** `tool_root` 在源码仓 / 全局安装（`~/.agents/skills`）/ 项目本地 `.opencode` 三种布局下都能 source 到 `_lib`（三种各一条断言）。
- [ ] **AC-15（既有钉死不回归 · 三件事分开）** ① `bats tests/integration/test_worktree_stage_guard.bats`（31 条）在**每个 commit 前**跑；② `./test.sh --gates`（隔离 + ruff + mypy + doctor structural）**每个 commit**；③ `./test.sh --quick`（pytest unit + smoke）**每个 commit**。三者命令不同、不得互相替代。
- [ ] **AC-16（delta 可机判）** `openspec validate --strict` 绿；3 条 requirement 各带独立 scenario 且 WHEN/THEN 非恒真；`**语义要求**` body 不含 `|`（生成器按 `split("|")` 取 5 段）。
- [ ] **AC-17（语料 + 结构门 · 可复跑）** `python3 tests/fixtures/refresh_proposals_corpus_snapshot.py` 已刷新且 `python3 -m pytest tests/unit/test_generate_full_proposal_corpus.py -q` 绿；`python3 skills/rdd-doctor/scripts/doctor_main.py --gate structural` 在基线 / 实现两侧输出**逐行相同**（warning 类别集合相等）。

## 交付分段

| 段 | 内容 | 前置 | 状态 |
|---|---|---|---|
| **段 A** | 三角色 + 四写入落点 + 双根门 + 形态分治保护 + 函数化拒绝 + env 兼容 + `artifact_root` 字段 + 陈旧副本告警 + `arch status` 读路径 + ledger 翻面 + delta | ADR-0066（Proposed 可起草；**P1 完成前需 critic 补审转 Accepted**） | **本稿交付** |
| **段 B** | `adr_fingerprint` 检测 + 并发确定性 + submodule 语义测试 + `rdd-planner/SKILL.md:242,251` 读路径 | 段 A 归档 | 另开 change |

**为什么这样切**：段 A 必须自带「防半真」的保护（change worktree 拒绝）与「自身可见」的出口（`arch status`），否则修好后症状从「planner 不可见」挪成「arch 自身不可见」。段 B 只做「跨树覆盖可检测」与剩余读路径。

## 段 B 契约（附录 · 非验收、非承诺）

> 段 B 的判据在它自己的 change 里定义；本段**不是**本 change 的承诺，也不是勾选项。

- 指纹：`artifact_root` + `adr_fingerprint`（`adr_count` + 排序后 `completed_adr_ids` 哈希）进 handoff 与 quality report；消费侧不匹配 ⇒ 告警不阻断。
- 并发：两 worktree 按序写 ⇒ 最终内容与 revision 等于后一个写者。
- submodule：arch phase 内 handoff 落自身根、`sessions.json` 落 superproject（断言两条具体路径）。
- 消费者：`rdd-planner/SKILL.md:242,251` 与 `roadmap_migrate.sh:29` 登记。

## delta 需求（段 A）

**delta**: added arch-state-root-in-worktree

**语义要求**: arch-state-root-alignment | state-only 上游阶段入口（rdd-arch 的两个入口）SHALL 把 `.arch-handoff.json` / `.arch-quality-report.json` / `.planner-feedback.json` / `reflect-friction.log` 写到 canonical 项目根，并在 change worktree 外保持可执行 | persistent-worktree-normalizes-state | cwd 是 linked worktree（非 change worktree）且未设逃生阀 | 四个 state 文件全部出现在 canonical 根，cwd 的 `.rddf/state` 不出现它们 ;; artifact-read-root-independent | state-only 入口 MUST 从当前工作树 toplevel 读 ADR / roadmap / theme doc，且 artifact 读根 MUST 不随 state 落点变化；handoff 的路径字段 MUST 在 artifact 根下解析 | artifact-read-root-stays-on-cwd | worktree 里新建一个 ADR 后运行 quality report | 该新 ADR 出现在报告的扫描集合中，而 handoff 从 canonical 根读取 ;; change-worktree-rejection | state-only 入口 SHALL 在 change worktree 中拒绝执行并返回非零码与固定 token `change worktree` | change-worktree-rejected | cwd 位于 `<state_root>/.rddf/wt/` 之下，或 cwd 是 linked worktree 且 branch 为 `refs/heads/openspec/*`，或 cwd 是 linked worktree 且工作树内存在与 branch 同名的 `openspec/changes/<c>/` | 入口返回非零码，stderr 含 token `change worktree` 与 canonical 根路径，且两侧均不写入任何 state 或 artifact 文件

## 登记项（继承段 1 · owner 不变）

分类表 `disposition = registered` 的条目**仍指向 `.rddf/improvements/fix-stage-entry-root-alignment.md` 的 §登记项**（`tests/unit/test_stage_entry_root_write_points.py:84-87` 的 `REGISTERED_TARGETS` 未变）。本稿**不新增**第二 owner，只把两文件翻成 `aligned`：

| 条目 | 事实 | 处置 | owner |
|---|---|---|---|
| `skills/deps/scripts/deps_iteration_sync.sh:26` | 写 `iteration.json` | registered | 段 1 §登记项 |
| `skills/deps/scripts/deps_render_report.sh:27` | 写 `.rddf/state/.deps-output.md` | registered | 段 1 §登记项 |
| `scripts/approve_proposal.sh:24` | `RDDF_PROJECT_ROOT` 变体 | registered | 段 1 §登记项 |
| `skills/propose/**` | legacy skill | legacy | ADR-0025 |

## 实施建议

- 走 **rdd-builder** 常规路径（非 rdd-quick）：内部签名（`verify`）、新 delta capability、6 个实现文件 + 3 个测试面。
- 建议 3 个 commit，**每个都必须单独可验证**：
  1. 三角色 + 四写入落点（`state_root` 先落地，含 `safe_recompute_planner_feedback` 拆参 + env 兼容）
  2. Python 双根门 + `version in (1,3)`（依赖 ① 的 `state_root` 才能造出「两棵树」的红）
  3. 形态分治保护 + 函数化拒绝 + `arch status` 读路径 + ledger 翻面 + delta
- AC-15 的三条命令在每个 commit 前都跑；`bats` 只跑目标文件（31 条），不跑全量 integration。

## 裁决结论（2026-12-08 · 用户已确认，3/3 按建议采纳）

1. **ADR-0066 补审时机** ⇒ **采纳**：P1 完成前必须补审转 Accepted；届时 critic 仍不可用 ⇒ 按「用户批准单审豁免」处理并写入审稿记录。
2. **`version in (1,3)`** ⇒ **采纳纳入本 change**（接受 1 与 3，消掉每次真实 run 的永久 warning）。
3. **段 B 是否合并** ⇒ **采纳不合并**：段 A 已含 `arch status` 出口，不留盲区；段 B 另开 change。

**对段 A 的影响**：无阻塞，可立即立项（P0 前置：improvement 已批准 + planner-handoff 已登记）。
