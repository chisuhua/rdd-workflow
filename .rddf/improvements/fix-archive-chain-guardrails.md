---
优先级: P1
来源: lesson-mining i19 归档实测（2027-01-02）
阶段: phase-2
分类: core-impl
类型: debt
状态: "✅ **已完成并归档**（2027-01-02 归档） · 原记录：已批准（2027-01-02 · planner 审查通过 + 修订（metis 1 轮 27 条逐条应答全采纳；ARCHIVE_AUTO_MERGE 撤出 —— 与 ADR-0061 正面冲突，改为 visibility-only）· metis 真审查 1 轮）"
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# fix-archive-chain-guardrails

**优先级**: P1 | **来源**: lesson-mining i19 归档实测（2027-01-02）
**阶段**: phase-2 | **分类**: core-impl
**类型**: debt
**主题**: 阶段步骤化执行
**副题**: 归档链上 4 处护栏缺位 —— 手工 merge 没人被告知、tasks_done 挂在一个可跳过的步骤上、cleanup 会污染索引、归档改主 spec 会打破冻结清单

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2027-01-02）

> 本轮为 3 份草稿合并的 1 轮 metis（覆盖草稿清单见文末）。metis 输出是**材料**不是判据；
> 以下逐条核实后应答，核实依据 = 本仓代码只读复核（行号以本仓当前 HEAD 为准）。

### 本草稿的 findings（27 条）逐条应答

| # | finding | 应答 | 处置 |
|---|---|---|---|
| A3-1 | 第 ① 条真正要的是「未合入不再靠人脑缓存」，自动 merge 不是目标 | **采纳** | 范围收敛为 **visibility**（P2.5 之前可见 + 可复制命令 + handoff 记录）；自动 merge 移出范围 |
| A3-2 | 第 ③ 条真正要的是「归档提交内容 == 本次归档各自产生的改动」这一不变量 | **采纳** | 不变量写进「架构依据」与 Acceptance；「按 hunk 暂存」降级为实现手段之一 |
| A3-3 | `ARCHIVE_AUTO_MERGE` 与 **ADR-0061 正面冲突**（`:107` 备选 A / `:110` 备选 D 明确拒绝在 tracked=false 分支执行 `git merge`，理由是授权主体错位 / 工具不该越权写） | **采纳**（推翻我给用户的建议） | **移出 In Scope**；写入 Out Scope + 升级路径（需 architect 先出 ADR-0061 delta） |
| A3-4 | 与既有 `ARCHIVE_ALLOW_UNMERGED=yes`（`_lib/archive.sh:618-628`）关系未定（语义相斥：放行后仍删分支，有丢代码风险） | **采纳** | 写死：**本稿不新增任何绕过开关**；既有 `ARCHIVE_ALLOW_UNMERGED` 语义不动；AC 断言两者不同时出现 |
| A3-5 | `needs_manual_merge` 的写入点在 P3 才跑 ⇒ P2.5 永远看不到 | **采纳** | 写入点改到 **P2.5 之内/之前**（只读探针）；AC 断言「不跑 P3 也可见」 |
| A3-6 | 审计路径取 `${RDDF_PROJECT_ROOT:-$PWD}` ⇒ worktree 模式下写进 gitignored 的 worktree `.rddf/state/`，cleanup 后丢失 | **采纳** | 本稿无新增 bypass；若未来有，必须显式传 `RDDF_PROJECT_ROOT=<main_root>`（写入技术约束） |
| A3-7 | 第 ② 条没有指名任何可执行挂点；且不传 `tasks_root=authoritative_root(...)` 时读的是主仓旧 tasks.md | **采纳** | 挂点指名：`archive_gate_check` 入口 / `phase3_archive.sh:212`（两路径共用）；必须传 `tasks_root=authoritative_root(...)` |
| A3-8 | 「按 hunk 暂存」没有非交互算法；多数失败形态其实是「文件只被别的会话改、sweep 根本没碰」 | **采纳** | 降级为最小不变量：「**只暂存本次 sweep 改过的文件**；sweep 前已脏 ⇒ 不暂存 + 显式告警」；不要求 hunk 级算法 |
| A3-9 | 本仓 `openspec_tracked=false` ⇒ 归档分支**不做 commit** ⇒ 症状是**索引污染**（挡后续人工 merge / 随下次人工提交被带走），不是「被归档提交带走」 | **采纳** | 症状叙述改双模式；AC 拆两条（tracked=true / tracked=false） |
| A3-10 | 「判红」与「不阻断」互相抵消 | **采纳** | 第 ④ 条钉死退出码与重跑语义（见 A3-21） |
| A3-11 | 必须复用 `test_spec_requirement_length.py::_very_long_for`（含 `_strip_injected` 第二口径），禁止重写解析 | **采纳** | 技术约束写死「复用既有解析，不重写」 |
| A3-12 | `ARCHIVE_AUTO_MERGE` 属越权 + 过度设计 | **采纳** | 同 A3-3 |
| A3-13 | 「按 hunk 暂存」过度设计 | **采纳** | 同 A3-8 |
| A3-14 | AC-4 的「幂等不覆盖更大值」是 `writer.py:129-134` 的既有行为 ⇒ 恒绿条款 | **采纳** | AC-4 改为对**新挂点**的断言（不跑 P2.5 也刷新） |
| A3-15 | 第 ④ 条「判红」与 Impact「不阻断」抵消 | **采纳** | 同 A3-10 |
| A3-16 | 缺「**不跑 P3** 也能看到 `needs_manual_merge`」的 AC | **采纳** | 新增 AC-1（探针在 P2.5 阶段即可见） |
| A3-17 | 缺 `ARCHIVE_ALLOW_UNMERGED` × `ARCHIVE_AUTO_MERGE` 优先级 AC | **采纳（改写）** | 本稿不引入 AUTO_MERGE ⇒ 改为「本稿不新增绕过开关；既有开关语义不变」的断言 |
| A3-18 | 缺「审计落 main root」的 AC | **采纳** | 移出 AUTO_MERGE 后本稿无新审计；保留技术约束（未来任何 bypass 必须显式传 main root） |
| A3-19 | 缺第 ③ 条的两个反例 AC（仅他人改 / 同文件各改一行） | **采纳** | 新增 AC-4（两夹具） |
| A3-20 | 缺 `openspec_tracked=false` 路径的 AC | **采纳** | 并入 AC-4 / AC-5 |
| A3-21 | 缺第 ④ 条的**退出码 + 幂等重跑** AC | **采纳** | 新增 AC-6（退出码 + change 已归档后重跑的行为） |
| A3-22 | 缺「`openspec` CLI 不可用 / stdout 非 JSON」时的显式失败 AC | **采纳** | 并入 AC-6 |
| A3-23 | `archive_premerge_check` 返回 2（无法判定）时不得写 `needs_manual_merge` | **采纳** | 技术约束写死三态消费（0/1/2），并入 AC-1 |
| A3-24 | 第 ① 条自动 merge 与第 ③ 条索引污染互相踩（`git merge` 要求 index clean） | **采纳（改写）** | 自动 merge 已移出；保留「③ 必须先于任何 git 写操作」的实施顺序约束 |
| A3-25 | lightweight 路径也调 `archive_premerge_check`，只改 `_lib/archive.sh` 会让一条路径悄无声息地不生效 | **采纳** | 两路径同形覆盖写入 What Changes 与 AC |
| A3-26 | change 不在 `iteration.json` 时是 no-op + warning；`archived` 状态提前 return（挂点在 `mark_iteration_archived` 之后就是 no-op） | **采纳** | 挂点约束写死「必须在 `mark_iteration_archived` 之前」+ AC 覆盖「不在 iteration.json ⇒ warning」 |
| A3-27 | `very long` 是 **advisory**；测试在 CLI 缺失或 `openspec/specs/` 不存在时 `pytest.skip` ⇒ 门若依赖 CLI，环境缺 CLI 时静默通过（假绿） | **采纳** | AC-6 写死「CLI 缺失 / JSON 解析失败 ⇒ 显式失败或可见 skip，不得静默 pass」 |

### 与用户先前决策的偏差（须显式记录）

用户在设计评审时选择「默认提示 + **opt-in 自动合并**（`ARCHIVE_AUTO_MERGE=yes`）」。
metis 的 A3-3 / A3-12 复核出该方向与 **ADR-0061 的决策原文**正面冲突
（`docs/adr/ADR-0061-archive-gate-refuses-unmerged-branch.md:45`：「归档**不执行** `git merge`（保持现状）」；
`:107`/`:110` 的备选 A/D 明确拒绝，理由是**授权主体错位 / 工具不该越权写主干**）
⇒ 本稿按证据收敛为**只做 visibility**，自动合并移入 Out Scope，并给出升级路径
（若确需自动合并 ⇒ 由 architect 先出 ADR-0061 delta，本稿不越权改决策）。

## 架构依据

2027-01-02 收尾 `lesson-mining-2026-12-31-每日会话教训候选-175-类-i19`（worktree 模式，
本仓 `git.openspec_tracked=false`）时实测到 4 处护栏缺位。前两条**不是未实现**，
而是「已实施但挂点选错 / 契约没落到人眼前」：

1. **归档前的「合入主干」这一步全靠人记忆**。
   ADR-0061 规定 `openspec_tracked=false` 的仓里归档**不代劳 merge**；
   `archive_premerge_check` 会以「分支尚未合入」拒绝（`_premerge_rc == 1`）。
   这本身是**有意设计**（ADR-0061：归档不代劳合并，但未合入不得归档），
   但拒绝信息只在归档那一刻出现 ⇒ 谁在 P2 结束时把分支合入主干，全靠人记得。
   i19 实测：分支领先 master 1 个提交、验收已 passed、worktree 与分支双双滞留，
   直到人工 `git merge --no-ff` 才过得了门。
   （`fix-worktree-archive-branch-merge` 已实施于 2026-11-18 —— 它实现的是「拒绝 + 提示」，不是「谁来做这一步」。）

2. **`iteration.json` 的 `tasks_done` 挂在一个可跳过的步骤上**。
   `fix-iteration-tasks-snapshot-midflow` 已实施（2026-12-18，commit `ca31daaa`），
   但唯一的**中途**刷新点是 `skills/rdd-builder/scripts/phase2_5_review.sh:64-68`
   （`record_tasks_snapshot(..., phase="execute")`）。P2.5 一旦没走，
   验收通过后 `tasks_done` 仍停在 P2 初始值。i19 实测：tasks.md 已 7/7、verification `passed`，
   `iteration.json` 仍记 `tasks_done: 0`（直到归档才「按归档目录计数」改成 7）。
   ⇒ 进度真值只在 worktree 的 tasks.md 里，registry 对外撒谎。

3. **cleanup 的白名单会把别的会话的未提交改动弄进索引**。
   `_lib/post_archive_cleanup.sh` 的 `_WHITELIST_MODIFIED_PATTERNS` 含
   `.rddf/improvement-suggestions.md`，命中后**整份文件** `git add`（`:250-258` 收集、`:278` add）。
   i19 实测输出：`🧹 staged: .rddf/improvement-suggestions.md` —— 而该文件里的未提交改动
   是**另一个会话**的 i20 候选行。
   ⚠ **本仓症状不是「被归档提交带走」**：`openspec_tracked=false` 的归档路径**不做 commit**
   （`archive.sh:1594` 注释「No commit here」）⇒ 真实后果是**索引被污染**：
   ① `git merge` 要求 index 干净 ⇒ 索引脏会**挡住**随后的人工合并；
   ② 这份 staged 内容会随**下一次人工提交**被带走。
   （在 `openspec_tracked=true` 的仓里，同一 bug 才会表现为「归档提交夹带他人改动」。）

4. **归档会改主 spec ⇒ 可能打破 `test_spec_requirement_length` 的 very-long 冻结清单**。
   `openspec archive` 把 change 的 delta 合进 `openspec/specs/`，Requirement 正文随之变长；
   超过 500 字符即被 `openspec validate` 判 `very long`。
   本仓上个 change `fix-archive-moves-commit-and-amend-guard` 归档时真踩中：
   `archive-auto-commit` 的 requirements[1]（518→1245 字符）与 requirements[3]（700→1490）
   跨过阈值 ⇒ 冻结清单（65→67）失效 ⇒ 全量回归红，且**是在归档之后才发现**。

## 范围

- **In Scope**：
  1. **合入前置于人可见（visibility）**：在 **P2.5 之内/之前**加一个**只读探针**
     （检查实现分支是否已进默认分支），未合入时：
     - P2.5 的用户可见输出给出可复制命令；
     - builder handoff 记录 `needs_manual_merge` + 分支名 + 可复制命令。
     ⚠ **默认归档口径一字不改**（仍按 ADR-0061 拒绝）。
     ⚠ 三态消费：`archive_premerge_check` 返回 **2（无法判定）** 时**不得**写 `needs_manual_merge`。
  2. **tasks_done 刷新点与 P2.5 解耦**：把快照刷新挂到**P3 入口**的共用路径
     （`archive_gate_check` / `phase3_archive.sh:212`），**必须传
     `tasks_root=authoritative_root(...)`**（照 `phase2_5_review.sh:63-68`），
     且**必须在 `mark_iteration_archived` 之前**（`writer.py:115-120` 对 archived 是 no-op）。
     P2.5 的刷新保留（幂等）。
  3. **cleanup 只暂存本次 sweep 改过的文件**：`_WHITELIST_MODIFIED_PATTERNS` 命中的文件，
     若**在 sweep 之前就已被他人改脏** ⇒ **不暂存 + 显式告警**（含文件路径与「留待人工处理」指引）；
     只暂存 sweep 自己产生的改动。
  4. **归档后 spec 体量门**：`openspec archive` 之后跑一次 very-long 体量检查
     （**复用** `tests/unit/test_spec_requirement_length.py::_very_long_for`，含 `_strip_injected`
     第二口径，**禁止重写解析**），命中则**点名** spec id + `requirements[N]` + 当前字符数，
     并给出「更新冻结清单」的指引。
- **Out Scope**：
  - 改 ADR-0061 的**决策**（归档不代劳合并）⇒ **不做**自动合并。
    升级路径：若确需 `ARCHIVE_AUTO_MERGE` 之类的 opt-in 自动合并 ⇒ 需 **architect 先出 ADR-0061 delta**
    （改备选 A/D 结论 + 授权口径 + 审计口径），不在本稿范围。
  - 改既有 `ARCHIVE_ALLOW_UNMERGED=yes` 的语义（它是「放行未合入」，且放行后仍会删分支 ⇒ 有丢代码风险）。
  - 改 `git.openspec_tracked` 的语义、或给该路径加归档提交。
  - 跨会话共享状态面的分片（`iteration.json` 多写者）—— 另案（backlog：iteration-json-multi-writer-sharding）。
  - 改 `test_spec_requirement_length.py` 的阈值或冻结清单内容本身（本稿只加门，不动数值）。

## 关键场景

- GIVEN 分支未合入 WHEN 走到 **P2.5**（尚未跑 P3）
  THEN P2.5 输出含可复制命令 + handoff 含 `needs_manual_merge`（**不跑 P3 也可见**）
- GIVEN 分支未合入 WHEN 跑 P3
  THEN 行为与今天**逐字一致**（拒绝 + 可复制命令 + 退出码 3）
- GIVEN 无法判定（`archive_premerge_check` 返回 2） WHEN 跑探针
  THEN **不**写 `needs_manual_merge`（不假报「需人工」）
- GIVEN **未走 P2.5**、tasks.md 为 7/7 WHEN 读 `iteration.json`
  THEN `tasks_done` 仍为 7（worktree 权威根）
- GIVEN 主仓有**别的会话**的未提交改动（同一文件，sweep 未碰） WHEN 跑 `post_archive_cleanup`
  THEN 该文件**不入索引** + 显式告警
- GIVEN 归档把某 Requirement 推过 500 字符 WHEN 归档后
  THEN 体量门报红并**指名**（spec id + `requirements[N]` + 字符数）

## 技术约束

- MUST NOT 改变 ADR-0061 的默认口径（无 opt-in 时，行为与今天**逐字一致**）。
- MUST NOT 新增任何绕过开关（既有 `ARCHIVE_ALLOW_UNMERGED` / `FORCE_BRANCH_DELETE` 语义不动，
  且不得与本稿的探针混用）。
- MUST NOT 改动 `openspec_tracked=false` 路径的「归档免提交」语义。
- MUST `needs_manual_merge` 的写入走三态消费（返回 2 ⇒ 不写）。
- MUST 新增的 tasks 刷新点传 `tasks_root=authoritative_root(...)`，且跑在 `mark_iteration_archived` 之前。
- MUST cleanup 不把「sweep 前已脏」的文件放进索引（无论 tracked 真假）。
- MUST 体量门命中时必须**指名**（spec id + `requirements[N]`），不得只报「有变化」；
  MUST 复用既有 `_very_long_for` 解析（不重写第二份 `_strip_injected` 口径）。
- MUST 体量门在 `openspec` CLI 缺失 / stdout 非 JSON 时**显式失败或可见 skip**，不得静默通过。
- SHOULD 任何未来的 bypass 类操作显式传 `RDDF_PROJECT_ROOT=<main_root>`
  （`_lib/bypass_audit.sh:37-40` 默认取 `$PWD` ⇒ worktree 模式下审计会写进 gitignored 目录并在 cleanup 后丢失）。
- SHOULD 两条归档路径（worktree `archive_change` / lightweight `phase3_archive.sh:247-258`）**同形覆盖**。

## Why

这 4 条的共同点不是「功能缺失」，而是**护栏挂在不产生信号的地方**：

- 拒绝信息出现在归档那一刻 ⇒ 人只在卡住时才看到 ⇒ 「为什么卡住」的知识全靠人脑内缓存；
- 进度刷新挂在 P2.5 ⇒ P2.5 一跳过，进度真值就断了 ⇒ registry 与磁盘长期不一致；
- cleanup 按文件整份暂存 ⇒ 在**单会话**仓里没问题，在**多会话并行**的仓里会污染索引
  （进而挡住 `git merge`、或随下次人工提交被带走）；
- spec 体量门在归档**之后**才由全量回归间接暴露 ⇒ 发现点与引入点相隔一整轮。

值得强调的是第 2、4 条的教训形态：**「已实施的改进」不等于「改进在真实路径上成立」**。
`fix-iteration-tasks-snapshot-midflow` 与 `fix-worktree-archive-branch-merge` 都已归档，
但它们的生效点（挂点、触发时机）在真实路径上不成立。护栏的价值不在「写了」，
而在「**在正确的时点、对正确的对象产生信号**」。

第 3 条则是多会话并行这一新形态带来的债：单会话假设下的「整份暂存」在共享工作树里
变成了「替别人提交 / 挡住别人的合并」。

而第 1 条还有一个更硬的约束：**归档不该替人写主干**（ADR-0061）。
所以正确的解法不是「让工具自动 merge」，而是**让「需要人 merge」这件事在恰当的时点可见** ——
工具越权写主干会引入「授权主体错位」，那是架构决策，不是一个实现细节。

## What Changes

1. **P2.5 前的只读探针**（visibility）
   - 在 `skills/rdd-builder/scripts/phase2_5_review.sh` 的 review 决策**之前**插入一个只读检查：
     复用 `archive_premerge_check` 的判定（**不得**改变其语义），未合入时：
     - 打印可复制命令；
     - 写 builder handoff：`needs_manual_merge` + 分支名 + 命令。
   - **三态消费**：返回 2（无法判定）⇒ 不写 `needs_manual_merge`，只打印「无法判定」提示。
   - 两条归档路径同形：`phase3_archive.sh` 的 lightweight 分支（`:247-258`）也要能看到该状态。
2. **tasks_done 刷新点**（P3 入口，共用路径）
   - 在 `archive_gate_check` 之后 / `phase3_archive.sh:212` 附近插入
     `record_tasks_snapshot(project_root, name, phase="execute", tasks_root=authoritative_root(...))`，
     **必须**用 worktree 权威根；**必须**在 `mark_iteration_archived` 之前。
   - change 不在 `iteration.json` ⇒ 保留 writer 既有的 warning（P0 owns creation），不静默。
3. **cleanup 暂存口径**
   - `_lib/post_archive_cleanup.sh`：白名单命中的文件，在 sweep **开始前**先记录其 git 状态；
     仅当该文件**不是** sweep 前就已改脏时，才允许进入暂存；
     sweep 前已脏 ⇒ **不暂存** + 显式告警（「留待人工处理」+ 文件路径）。
   - 本仓（tracked=false）下的直接后果：索引保持干净 ⇒ 后续人工 `git merge` 不被挡住。
4. **归档后 spec 体量门**
   - `openspec archive` 成功后跑体量检查，**复用** `tests/unit/test_spec_requirement_length.py::_very_long_for`
     的解析口径（含 `_strip_injected` 第二口径）；
   - 命中 ⇒ 点名 spec id + `requirements[N]` + 字符数 + 「更新冻结清单」的指引；
   - `openspec` CLI 缺失 / stdout 非 JSON ⇒ 显式失败或可见 skip（不静默 pass）。
5. 测试：`tests/integration/` 新增 bats 用例覆盖 4 个场景
   （探针可见性 / 跳过 P2.5 仍刷新 / cleanup 不污染索引（两夹具）/ 体量门点名）。

## Capabilities

- **可见的合入前置**：分支未合入这件事在 P2.5 阶段即可见，而不是归档时才被拒。
- **进度真值不变量**：「验收通过 ⇒ `iteration.json` 的 `tasks_done` 与 tasks.md 一致」不依赖 P2.5 是否执行。
- **并行会话安全**：归档链路不污染索引（tracked=false 下不挡人工合并，tracked=true 下不夹带他人改动）。
- **归档的 spec 影响可见**：本次归档把哪个 spec 的哪个 Requirement 推过阈值，当场可知。

## Impact

- **影响面**：`_lib/archive.sh`（探针复用点）、`skills/rdd-builder/scripts/phase2_5_review.sh`（探针）、
  `phase3_archive.sh`（刷新点 + lightweight 同形）、`_lib/post_archive_cleanup.sh`（暂存口径）
  —— 全部落在归档链上，影响**所有** change 的 P2.5 / P3。
- **兼容性**：
  - 默认路径逐字不变（归档的拒绝行为、JSON 形状、既有 bats 断言一律不动）⇒ 对既有自动化零冲击。
  - 新增的探针**只读**，不改变任何判定结果。
  - cleanup 改为「只暂存 sweep 自己改过的文件」⇒ 归档后的**索引内容**可能变少
    （他人改动不再被暂存）—— 这是修正而非回归；但依赖「整份暂存」的下游假设需排查（本次未发现）。
  - 体量门是**新增诊断**，不改归档结果本身（是否阻断见 AC-6 的钉死口径）。
- **风险**：
  - 探针若实现成「有副作用的检查」（如真的去 merge 或改状态）⇒ 越权；约束为**只读**。
  - tasks 刷新点若跑在 `mark_iteration_archived` 之后 ⇒ 恒 no-op（既有语义）⇒ 顺序须在实现里钉死并有 AC。
  - 「sweep 前已脏」的判定依赖记录时机（须在 sweep 前取快照）⇒ 顺序须钉死。
- **不做**：不动 ADR-0061 的决策、不新增绕过开关、不动 `openspec_tracked` 语义、不做跨会话状态分片。

## Acceptance

- [ ] **AC-1（合入前置可见 · 不跑 P3）**：分支未合入时，**在 P2.5 阶段**（未跑 P3）
      P2.5 输出含可复制命令、builder handoff 含 `needs_manual_merge`；
      `archive_premerge_check` 返回 2（无法判定）时**不**写该字段（bats 断言）。
- [ ] **AC-2（默认口径不变）**：分支未合入时跑 P3 ⇒ 拒绝 + 可复制命令 + 退出码 3，
      与今天的输出**逐字一致**（回归用例钉住）。
- [ ] **AC-3（进度不变量 · 跳过 P2.5）**：**不跑 P2.5**、worktree tasks.md 为 7/7 时，
      读 `iteration.json` 的 `tasks_done` 仍为 7（证明走的是 worktree 权威根）；
      change 不在 `iteration.json` 时保留既有 warning 语义。
- [ ] **AC-4（cleanup 不污染索引）**：两个隔离夹具 ——
      ① 某文件**只被他人改**、sweep 未碰 ⇒ 该文件**不入索引** + 显式告警；
      ② 同一文件他人改一行 + sweep 改一行 ⇒ 索引里**只有** sweep 那行；
      两条都断言「索引中不含他人那行」。
- [ ] **AC-5（tracked=false 专项）**：在 `openspec_tracked=false` 下跑完整 P3 ⇒
      ① 索引保持干净（后续人工 `git merge --no-ff` **不被挡住**，用一次真实合并验证）；
      ② 下一次人工提交**不含**他人未提交改动。
- [ ] **AC-6（体量门）**：归档把某 Requirement 推过 500 字符 ⇒ 门**指名**
      （spec id + `requirements[N]` + 字符数）并给出冻结清单更新指引；
      退出码与「`openspec archive` 已成功后」的语义钉死（归档已完成时门不得回滚已发生的归档）；
      change 已归档后**重跑**的行为明确（幂等、不重复归档）；
      `openspec` CLI 缺失 / stdout 非 JSON ⇒ 显式失败或可见 skip，**不得**静默 pass。
- [ ] **AC-7（两路径同形）**：worktree 路径与 lightweight 路径对上述 4 个场景的行为一致
      （各跑一遍同一组断言）。
- [ ] **AC-8（回归）**：`tests/integration/test_commit_archive_moves.bats`、
      `tests/integration/test_archive_amend_guard.bats`、
      `tests/unit/test_spec_requirement_length.py` 与 `./test.sh --gates` 全绿。
