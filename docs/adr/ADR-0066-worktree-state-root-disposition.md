# ADR-0066: Worktree 形态下的 state 根处置 —— state-only 入口的三角色拆分与 change worktree 拒执行

> **Status**: Accepted（2026-12-08）—— oracle 第 1 轮 REJECT 的 10 条全部闭合；critic **连续不可用**（`Model unavailable`），经用户明确批准「oracle 单审 + 内置自检」豁免后转 Accepted（见审稿记录）；2026-12-08 勘误见文末修订段
> **Date**: 2026-12-08
> **Author**: architect
> **Relates to**: [ADR-0033](ADR-0033-submodule-aware-project-root-resolution.md)（submodule 根）、[ADR-0064](ADR-0064-session-layering-contract.md)（session 层 stateRoot）；三段 taxonomy 出自已归档 change `fix-worktree-root-resolver-contract`；相邻居卫裁决出自已归档 change `fix-worktree-state-write-target`
> **关联 change**: 段 A = `align-arch-state-root-in-worktree`（**已归档** 2026-12-08，验收 14 pass / 3 partial / 0 fail）；段 B = `align-arch-state-root-diagnostics`（**已归档** 2026-12-08，验收 9 pass / 0 partial / 0 fail，含已知边界见验收报告）
> **AC 映射**: 段 A：V-1→AC-1/AC-3、V-2→AC-2、V-3→AC-2、V-4→AC-4/AC-5、V-5→AC-6、V-6→AC-7、V-7→AC-3/AC-17（ADR 可见性半）、V-8→AC-10、V-9→AC-9、V-12→AC-13；段 B：V-7 的 fingerprint 比对半→AC-4/AC-5、V-10→AC-4/AC-5（**行为已交付；「两棵 worktree 按序写」的直接断言缺失**，见审稿记录）、V-11→AC-7（**本篇 V-11 与 Decision 4-2 的措辞与代码不符**——sessions.json 实落 submodule 自身根、ledger 落 superproject，**错在 ADR 文本**；见审稿记录 errata）、V-12→AC-8（默认读空 + resolver 命中已断言；**本篇要求的「两条读路径各一条断言」只落了 1 条命令级**，见审稿记录）
> **审稿报告**: `.rddf/reviews/adr-0066-worktree-state-root-disposition.md`（oracle REJECT → 10 条已闭合；critic model unavailable ⇒ 经用户批准单审豁免后于 2026-12-08 转 Accepted；段 A / 段 B 交付与遗留见该文件）

## 背景

`rdd-arch` 的两个入口（`write_arch_handoff.sh`、`arch_quality_report.sh`）只**写 state**，但**读 artifact**（ADR / roadmap / theme doc）。今天两者都用 `PROJECT_ROOT="${PROJECT_ROOT:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"`，一个变量同时承担三个角色〔2026-12-08 勘误：见文末修订段〕：

| 角色 | 用法 | 位置 |
|---|---|---|
| **tool root** | 定位 `_lib/`、`sys.path` | `write_arch_handoff.sh:17,56,70` |
| **artifact 读根** | 读 ADR / roadmap / theme doc | `:31`；`arch_quality_gate.py:646,747` |
| **state 写根** | 写 `.rddf/state/**` | `:26`；`write_arch_handoff.py:192` |

实测后果链（2026-12-08 复跑）：worktree 里跑 arch ⇒ handoff 落 worktree 的 gitignored 副本且无报错 ⇒ `arch_quality_report.sh` 读**同一个** worktree 根 ⇒ **arch 门假绿** ⇒ 消费者（`_lib/gate.py`、`arch_quality_gate.py:70,706`、`adr_catalog.py:127`）从 canonical 根读不到 ⇒ `rdd-planner` 前置 #1 硬阻断，根因不可见。

### 初稿漏掉的五个失败模式（代码核对，2026-12-08）

1. **「state-only」名不副实**：`write_arch_handoff.sh:52-80` 的后置钩子用同一个 root 跑 reflect（写 `reflect-friction.log`）与 `safe_recompute_planner_feedback(root)`（**读** handoff / improvements、**写** `.planner-feedback.json`）。只挪 handoff 的落点会让 feedback 继续落 worktree，且用「已被迁走的 handoff」判成「无 arch」⇒ ADR-0042 反馈链静默分裂。
2. **Python 门是单根签名**：`ArchQualityReport.verify(project_root)` 把 artifact 扫描与 handoff 检查绑在 `ctx = {"project_root": ...}`（`arch_quality_gate.py:783-802`）。只拆 bash 变量 ⇒ 传 artifact 根则 handoff 读不到（假红，`STRICT_ARCH_GATE=yes` 直接 exit 1）、传 state 根则扫主仓陈旧 ADR（假绿）。
3. **消费者名单不完整**：`rdd-planner/SKILL.md:242,251` 按 **cwd 相对路径**读 `.rddf/state/.arch-handoff.json`；`rdd-arch/SKILL.md:147` 跑 `rddf arch status --project-root "$PROJECT_ROOT"`，而 `:235/:294/:431` 把它设为 `--show-toplevel`。归一到 canonical 后，这两条读路径仍读 worktree 空目录。
4. **`adr_count` 与 artifact 集无任何消费者比对**；且 `_check_handoff_actionable` 要求 `version == 1`（`arch_quality_gate.py:723`）而写者写 `version: 3`（`write_arch_handoff.py:183`）⇒ 今天每次真实 run 都带一条**永久 warning**，该 check 不能当陈旧信号用。〔2026-12-08 勘误：见文末修订段〕
5. **「A 树的裁决 + B 树的状态」**：report 写 canonical、`verify()` 扫 artifact_root ⇒ canonical 消费者会把 worktree 的裁决当成 canonical 的裁决。

### 两个必须分开的 worktree 形态

- **(a) change worktree**：`rdd-builder` P2 建的 `<project>/.rddf/wt/<change>/`（`phase2_execute.sh:100` 固定 branch `openspec/<change>`）。artifact 权威副本在这棵树里，arch 本应在建树前跑完。
- **(b) 持久 worktree**：用户项目本身就是 linked worktree。canonical = 主仓是既定语义，arch 必须能跑。

## 决策

### Decision 1 — 三角色 + 写入落点逐条写死；Python 门必须双根

两个入口 MUST 分开命名三个根：

```
tool_root     = 脚本所在包根（BASH_SOURCE / PKG_ROOT）—— source _lib、sys.path
artifact_root = 当前工作树 toplevel（cwd 的 --show-toplevel，物理路径）—— 读 ADR / roadmap / theme doc
state_root    = _resolve_project_root() —— 写 .rddf/state/**
```

`state_root` 的**唯一权威**是 `skills/_lib/orchestrator_entry.sh::_resolve_project_root`（bash）/
`_lib/cli/__main__.py::resolve_project_root`（Python）：尊重 `RDDF_PROJECT_ROOT`、submodule ⇒ 自身根、worktree ⇒ canonical。**不用** `_rddf_resolve_state_root`（session 层，submodule ⇒ superproject，见 Decision 4）。

**每个写入点的落点**（缺一条即本决策不成立）：

| 产物 | 落点 | 说明 |
|---|---|---|
| `.arch-handoff.json` | `state_root` | 消费者（gate / planner）从 canonical 读 |
| `.arch-quality-report.json` | `state_root` | 裁决与 handoff 同根，避免「A 树裁决 B 树状态」 |
| `.planner-feedback.json` | `state_root` | `safe_recompute_planner_feedback` 的**写**端 |
| `reflect-friction.log` | `state_root` | reflect 引擎的 log 落点 |

`safe_recompute_planner_feedback(root)` MUST 拆成 `(artifact_root, state_root)`：
- **读** handoff / 写 feedback ⇒ `state_root`
- **读** improvements / roadmap / ADR 引用 ⇒ `artifact_root`

`ArchQualityReport.verify(...)` MUST 接收双根（或显式 `handoff_path`）：
- artifact 扫描（`_check_arch_alignment` / `_check_adr_clarity` / `_check_adr_shape` / `_check_file_size`）⇒ `artifact_root`
- `_check_handoff_actionable` ⇒ `state_root` 下的 handoff

理由：只拆 bash 变量会让 Python 门在 (b) 产出「假红」（读不到 canonical handoff ⇒ `STRICT_ARCH_GATE=yes` 直接失败）或「假绿」（扫主仓陈旧 ADR）。V-1 必须覆盖这条，否则 change 的 AC 全绿而门本身错。

### Decision 2 — 按形态分治：change worktree 拒绝，持久 worktree 归一

先解析 `state_root`（Decision 1 的权威），再判形态：

| 形态 | 行为 |
|---|---|
| 主仓根 / 主仓子目录 | 不触发（state 本就落对） |
| **(b) 持久 linked worktree** | **归一**：state 写 `state_root`（= canonical），artifact 读根留在 cwd |
| **(a) change worktree** | **rc=3 拒绝**，token `change worktree` |
| `state_root` != `main_repo_root`（例如 `RDDF_PROJECT_ROOT` 指向 worktree） | **rc=3 拒绝**，token `state root is not canonical` |
| 独立逃生阀 `RDDF_ALLOW_WORKTREE_STATE=1` | 放行（显式承担 artifact 与 state 分居的后果） |

**change worktree 的可机判判据**（OR 集合，任一成立即 (a)）：

1. cwd 的物理路径以 `<state_root>/.rddf/wt/` 为**字面前缀**（两侧都 `pwd -P` 后比较）；
2. cwd 的 branch 是 `refs/heads/openspec/*`（`git rev-parse --abbrev-ref HEAD`）；
3. cwd 工作树内存在 `openspec/changes/<c>/proposal.md` 且 `<c>` == branch 名去掉 `openspec/` 前缀。

理由：纯路径前缀会**假阴**（手工 `git worktree add ../x`、别名路径、`.rddf/wt` 之外的历史树 ⇒ 静默落入 (b)，缺陷复活）。2/3 是语义证据，覆盖路径之外的手工树。

**反向用例**（必须有机判测试）：项目自身 clone 在 `/x/.rddf/wt/foo` 但 cwd 已是该仓根 ⇒ 判据里的 `<state_root>` 是 `/x/.rddf/wt/foo`，前缀只剩它自己的 `.rddf/wt/` ⇒ 不误伤。

**逃生阀必须是独立开关**：`PROJECT_ROOT` 不能当逃生阀——`rdd-arch/SKILL.md:235/294/431` 自己就会设 `PROJECT_ROOT=$(git rev-parse --show-toplevel …)`，agent 把 bash block 拼进同一 shell 时守卫会把它当成「用户显式选择」而放行 ⇒ (a)(b) 两道防线同时失效。`RDDF_PROJECT_ROOT` 是 **resolver 输入**（影响 state_root），不是逃生阀；若它把 state_root 指离 canonical ⇒ 按上表拒绝。

### Decision 3 — 并发：拒绝硬仲裁，但采纳「记录 + 检测」

**不接受**裸 last-writer-wins。初稿的类比（「P2/P2.5/P3 本就在 worktree 里写主仓 state」）是 **keyed vs unkeyed 的类别错误**：那些文件按 change 键控（`.rddf/state/builder/<c>.json`），覆盖不同 key 无害；`.arch-handoff.json` 是**无键单例**，覆盖就是语义替换。两个持久 worktree（hotfix + feature）会互相覆盖 ADR 集，而 `arch_complete_revision` 单调递增让「最后写者」永远看起来最新 ⇒ `planner_feedback.py:312-322` 的 2-revision 陈旧检测判「新鲜」，即使内容来自另一棵树。

- **拒绝**跨树硬仲裁（不引入锁/来源拒绝机制）。
- **采纳**记录 + 检测：handoff 与 `.arch-quality-report.json` MUST 写
  `artifact_root`（物理路径，诊断用）与 `adr_fingerprint`（`adr_count` + 排序后的 `completed_adr_ids` 的哈希）。
  消费者（`gate.py` / `arch_quality_gate.py`）在「自己读到的 ADR 集 hash」≠「handoff 的 fingerprint」时**告警**（不阻断）。
- 只写 `artifact_root` 不够：绝对路径不可移植、worktree 删掉后不可判；fingerprint 才能让消费者自行判陈旧。

### Decision 4 — submodule：state 落自身根；登记两条真实组合

- state-only 入口的 `state_root` 用项目根层语义（submodule ⇒ **自身根**），与 ADR-0033 一致。
- session 层（ADR-0064 Decision 2 / `rddf_session_hooks.sh:63-64`）submodule ⇒ **superproject**。本 ADR **不**统一，登记两条真实组合：

1. **submodule 自身是 linked worktree**：`main_repo_root` 的 submodule 分支直接返回 `--show-toplevel`（`_lib/worktree.sh:76-81`），**绕过 worktree 归一** ⇒ state 落进该 submodule 的 worktree 副本。本 ADR 的 (b) 未覆盖它；登记为已知缺口（不得按 (b) 假装已修）。
2. **同一 arch phase 内两棵树**：arch-done 写 handoff 后立刻 `rddf_session_hook_close`（`rdd-arch/SKILL.md:566-570`）⇒ submodule 里 handoff 在自身根、`sessions.json` 在 superproject。这不是「跨层」，是**同一 phase 内分裂**。

### Decision 5 — 影响面约束：消费者读路径必须同批对齐（否则只是把症状搬家）

以下读路径在 (b) 归一到 canonical 后仍会读 worktree 空目录，MUST 纳入 change 范围（不是「另案」）：

| 读路径 | 现状 | 处置 |
|---|---|---|
| `rdd-planner/SKILL.md:242,251` | 相对 cwd 读 `.rddf/state/.arch-handoff.json` | 改为经 `rddf arch status` 或显式 root |
| `rdd-arch/SKILL.md:147` | `rddf arch status --project-root "$PROJECT_ROOT"`，而 `:235/:294/:431` 把它设为 `--show-toplevel` | 改为 canonical resolver |
| `skills/roadmap/scripts/roadmap_migrate.sh:29` | backup/restore handoff | 只读；登记，不改 |

## 备选方案

| # | 选项 | 结论 | 理由 |
|---|---|---|---|
| 1 | 保持现状（state 落 cwd） | 否决 | 静默丢失 + arch 门假绿，缺陷推迟到 planner 才暴露（实测） |
| 2 | 一律归一到 canonical（不分形态） | 否决 | **不是**「quality gate 扫陈旧副本」（fingerprint 能检测），而是 **(a) 下 planner 会拿到描述未合并 ADR 的 handoff —— 没有跨树语义合并**，这是语义错。以后加指纹也不会让它变可行 |
| 3 | 一律拒绝（含持久 worktree） | 否决 | (b) 是 ADR-0033 行为矩阵里的合法主路径，拒绝会让用户无法在 linked checkout 跑 arch |
| 4 | **按形态分治 + 三角色拆分**（选中） | **采纳** | 修 state 不碰 artifact 读面；(a) 的拒绝理由可机判 |
| 5 | 双写（cwd 与 canonical 各一份） | 否决 | 两份真源、读侧无仲裁，下一次缺陷会变成「读哪份」 |
| 6 | 只记 `workspace_root` 作诊断 | 否决 | 不可移植、worktree 删后不可判、不能让消费者判陈旧（改用 `artifact_root + adr_fingerprint`） |
| 7 | 把 quality report 留在 worktree 保「裁决与 artifact 同树」 | 否决 | 等于恢复第二份 state 真源（同选项 5） |

## 后果 / 代价

**正面**

- state 单一真相（canonical）；arch 门不再假绿；planner 前置不再静默阻断。
- artifact 读根不动 ⇒ worktree 里新建的 ADR 仍被 discovery / quality gate 看到。
- fingerprint 让「跨树覆盖」变成可检测事件，而不是无声的语义替换。

**负面**

- (b) 下主仓 CLI 读到的 handoff 可能引用仅存在于该 worktree 的 ADR（半真状态）——文档必须写明「artifact 以 cwd 为准」。
- (a) 的拒绝把「worktree 已存在时重跑 arch」从静默失败变硬失败（与 P0/P1.5 的既有先验顺序一致）。
- 新增 `artifact_root` 连续两代字段/指纹 ⇒ schema 面变化（handoff 已是 `version: 3`）。

**风险（显式登记）**

- **跨树覆盖**：保留（仅检测）。两个持久 worktree 并发时 fingerprint 会告警，但最终内容仍是后写者。
- **submodule 双语义**：Decision 4 的两条组合保持现状。
- **submodule 是 worktree**：Decision 4-1 的缺口未修，登记。
- **canonical 不可写**：state-only 入口 MUST 响亮失败（非零 + 消息），**不得**回落 worktree。
- **`.arch-handoff.json.lock` 跨树共享**（timeout 10s）：慢盘/高并发可能超时；本 ADR 不缓解。
- `_check_handoff_actionable` 的 `version == 1` 与写者 `version: 3` 冲突是**既有缺陷**（永久 warning），独立立项修；本 ADR 不以它为陈旧信号。〔2026-12-08 勘误：见文末修订段〕

**回滚路径**：撤销两个入口的双根拆分即回到现状（state 落 cwd）；`artifact_root` / `adr_fingerprint` 是 handoff 的**增量字段**（`version: 3` 已存在），回滚时消费者忽略即可，**无数据迁移**；本 ADR 未引入锁或仲裁机制 ⇒ 无额外并发状态需要回滚。

## Verification（可勾选验收判据）

> 前瞻判据；段 2 change 立项后由 planner 映射为 AC 编号。

- [ ] **V-1（三角色 + 双根门）** 两入口的 `tool_root` / `artifact_root` / `state_root` 分别可观察；`ArchQualityReport.verify` 的 artifact 扫描用 `artifact_root`、handoff 检查用 `state_root`（各一条断言；只有拆 bash 变量而 Python 用单根 ⇒ 本条红）。
- [ ] **V-2（四个写入落点）** worktree 内跑一次 arch ⇒ `.arch-handoff.json` / `.arch-quality-report.json` / `.planner-feedback.json` / `reflect-friction.log` 全部出现在 `state_root`；worktree 侧 `.rddf/state` 无这些文件。
- [ ] **V-3（持久 worktree 归一）** 在 linked worktree 里写 handoff ⇒ 文件出现在 canonical；worktree 侧不存在。
- [ ] **V-4（change worktree 拒绝 · 含假阴/假阳）** 三条判据各自单测（路径前缀 / branch `openspec/*` / 树内 change 目录）；**手工 `git worktree add ../x` 的树同样 rc=3**（假阴）；cwd 已是 `/x/.rddf/wt/foo` 仓根 ⇒ 放行（假阳）。
- [ ] **V-5（state_root 非 canonical 拒绝）** `RDDF_PROJECT_ROOT` 指向 worktree ⇒ rc=3 + token `state root is not canonical`；指向 canonical ⇒ 放行。
- [ ] **V-6（逃生阀）** `RDDF_ALLOW_WORKTREE_STATE=1` ⇒ (a)(b) 均放行；未设 ⇒ 按上表；`PROJECT_ROOT` **单独设置不构成放行**（skill 自设场景用例）。
- [ ] **V-7（artifact 读根不回归）** worktree 里新建 ADR ⇒ discovery / quality gate 看到它；`handoff.adr_count` 与该树 ADR 集一致（用 fingerprint 比对，告警不阻断）。
- [ ] **V-8（幂等 + revision 单调）** 连跑两次 ⇒ 同一 canonical 文件、`arch_complete_revision` 单调递增、无 worktree 副本。
- [ ] **V-9（写失败不回落）** canonical `.rddf/state` 只读 ⇒ 非零 + 消息；worktree 侧无回退副本。
- [ ] **V-10（并发确定性）** 两 worktree 按固定顺序写 ⇒ 最终内容与 revision 等于**后一个**写者的 payload；fingerprint 不匹配时 gate 告警。
- [ ] **V-11（submodule 语义可机判）** 在 submodule（非 worktree）内跑 arch ⇒ handoff 落 submodule 自身根；`rddf_session_hook_close` 写 `sessions.json` 到 superproject ⇒ 断言「两文件路径分别是什么」，不写「被标注」。
- [ ] **V-12（消费者对齐）** `rdd-planner` 的两个读路径与 `rdd-arch` 的 `arch status` 调用点在 (b) 下都命中 canonical handoff（各一条断言）。

## 未决 / 不在本篇范围

- `_check_handoff_actionable` 的 `version == 1` vs 写者 `version: 3`（既有缺陷，独立立项）。〔2026-12-08 勘误：见文末修订段〕
- session 层 submodule 语义统一（Decision 4 只登记）。
- deps 两个 state-only 入口与 `scripts/approve_proposal.sh` 的归一（另案，见 `fix-stage-entry-root-alignment` 登记项）。
- mixed 入口守卫（段 1，已归档）。

## 修订 2026-12-08（段 A / 段 B 交付后的勘误）

本段只记录**事实性勘误**，**不取代**本篇任何决策（ADR 不可变原则见 `docs/architecture/extension-points.md`；增补范式同 [ADR-0017](ADR-0017-rddf-session.md) 文末修订段）。正文各句保留**签批时**的字面表述（其行号指针亦为签批时快照），今日事实集中在本段。

**已勘误**

1. **背景首句**（两个入口「今天」共用一个 `PROJECT_ROOT` 变量承担三个角色）：段 A 已把该变量拆成三个角色 —— `ARTIFACT_ROOT`（artifact 读根）/ `STATE_ROOT`（canonical 写根）/ `TOOL_ROOT`（工具包定位）；`PROJECT_ROOT` 保留为 artifact 根的默认值来源与导出别名。
2. **背景失败模式 4**：
   - `adr_count` **至今无任何消费者拿它与 artifact 集比对**（它是 handoff schema 的必填字段；`_lib/recommender.py` 以 `adr_count < 1` 作恢复路由输入）—— 该半句仍成立；被补上的是**集合**这一半：handoff 携带 `adr_fingerprint`，与消费者自身 ADR 集不一致时产生一条**非阻断** notice。
   - `version == 1` vs 写者 `version: 3` 造成的**永久 warning 已消失**（就本篇点名的 `_check_handoff_actionable` 而言）：它接受 `version` 1 与 3；`rddf doctor` 的 arch-audit 检查仍只接受 1 / 2（另案，见下）。
3. **后果章风险行**：「独立立项修」已由段 A 顺手修掉（`_check_handoff_actionable` 接受 1 与 3）；本篇「不以它为陈旧信号」的结论不变。
4. **未决章条目**：`version == 1` vs `version: 3` **已解决（段 A）**，保留为历史登记 —— 签批时判为独立立项，实际由兄弟 change 顺手修掉。

**登记不改（另案）**

- **Decision 3** 对 `adr_fingerprint` payload 的描述（本篇写作「`adr_count` + 排序后 `completed_adr_ids` 的哈希」，实现只哈希 id 集）—— 实现为准；改 Decision 属决策面修订。
- 背景章表格与 Decision 5 表中**签批时快照**的行号指针与「现状：相对 cwd 读」等表述 —— 统一刷新属另案。
- `_check_handoff_actionable` 的 docstring 仍写「`version` is 1」，与实现（接受 1 与 3）不一致 —— 属实现面（builder 域），另案。
- `rddf doctor` 的 arch-audit 检查仍只接受 `version` 1 / 2（`skills/rdd-doctor/scripts/checks/arch_audit_check.py`）⇒ 写者产出 `version: 3` 时它仍报一条 WARNING —— 同根因的滞后消费者，属实现面（builder 域），另案。

逐条证据见 `.rddf/reviews/adr-0066-worktree-state-root-disposition.md`。
