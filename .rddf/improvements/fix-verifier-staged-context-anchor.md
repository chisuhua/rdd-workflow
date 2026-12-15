---
优先级: P2
来源: 2026-12-07 change `add-skill-onboarding` 验证期实测（Concern 原挂在已归档提案 `add-skill-onboarding.md`，无人接手）—— `rddf rdd-verify` 的 staged context 把 `codebase_commit` 落成 HEAD（merge commit），而规范与 bash 归档门都用**实现分支 tip** ⇒ agent 照抄 context 的值写 cache ⇒ 归档门判 stale 而拒绝归档
阶段: phase-4
分类: core-impl
类型: fix
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-07 · planner 批准 · metis 真审查 P0 已闭合 · 决定「不回落 HEAD」）"
主题: 多方对称与回归
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

**优先级**: P2 | **来源**: 2026-12-07 验证期实测 | **阶段**: phase-4 | **分类**: core-impl | **类型**: fix

## metis 审查结论（2026-12-07 · 真审查 · 模型 `opencode-go/deepseek-v4.1-flash`）

**判定：不通过**。已按下列 P0/P1 逐条修订（正文的事实链、方案、AC 均已重写）；复审只验 P0 闭合。

| # | finding | 处置 |
|---|---|---|
| P0-1 | **挂错了门**：真正被卡的是 bash 段 `_lib/archive.sh:862`（anchor=分支 tip）→ `:889`（比较 cache 的 `codebase_commit`）→ `:949` `stale` → `:979` 拒绝；python 门 `archive_gate.py:259-269` 判的是 `iteration.json` 的 `verdict_sha`，**不受本 bug 影响** | 事实链已改写为「两条门，只有一条被卡」 |
| P0-2 | **回落 HEAD 是错的**：无分支时两处门必然拒绝（`archive.sh:867` 记 `unknown`；`archive_gate.py:260` 直接 missing）⇒ 回落值永不可通过归档，只会误导 agent | 改为**不回落**：解析不到即 `null`；理由写入正文 |
| P0-3 | **修复层级含混**（调用点 vs protocol 层） | 写死：**改 `protocol.py` 默认**（一处覆盖批量 + `--stage` 两个入口），并说明 `run_one_change:208` 已算出的 `impl_sha` 属「已知冗余，本次不动」 |
| P0-4 | `codebase_commit_source` 三态未定义（显式传值时取什么？`none` 何时出现？） | **砍掉该字段**，来源说明并入已有的 `instruction` 字符串（`protocol.py:198-204` 现在完全没提该字段）⇒ 零 schema 变更 |
| P0-5 | 「必要时升版并同步 `_lib/schemas/` context schema」是**错误前提**（该 schema 不存在，`CONTEXT_SCHEMA_VERSION` 无读端校验） | 技术约束已改为已核实事实；**保持 v1，不升版** |
| P1-6 | 缺**端到端闭环**判据（context 的值能不能让归档门接受） | 新增 AC-3 |
| P1-7 | AC-1 未指明是哪个入口（改在调用点则 `--stage` 仍错） | AC-1 拆为批量 + `--stage` 两条 |
| P1-8 | 缺「分支缺失时不得静默」 | 新增 AC-2（含 `--stage` 输出一行警告） |
| P1-9 | AC-4 后半句（schema 校验）是空判据 | 已删除 |
| P1-10 | AC-5（SKILL.md 不改锚点口径）负向断言不可执行 | 改为「SKILL.md 零改动」的可判定形式；文档改动全部收进 `instruction` |
| P2-11 | 边界缺失（非 git 目录、detached HEAD、超时阈值不一致、分支 tip 落后 dirty worktree、`--re-verify-archived`、并发 stage） | 已补入「边界与不做的事」段 |
| P2-12 | 命中面被低估（主仓 HEAD 因其它 change 合并而前移 = 多 change 波次常态） | 定级理由改为「规范已兜底 ⇒ 非 P1；命中面广 ⇒ 不降 P3」 |
| P2-13 | 3 条单测应合并为 1 个参数化用例；建议走 rdd-quick 而非完整链路 | 已采纳（AC 合并 + 实施建议写明 rdd-quick） |

## 架构依据

「verifier 新鲜度锚点」在本仓有**四处**取值，其中三处一致、一处相反：

| 环节 | 位置 | 取值 |
|---|---|---|
| 规范（唯一真源） | `skills/rdd-verifier/SKILL.md:269,280` | **实现分支 tip**（`git rev-parse --verify --quiet openspec/<change-name>`） |
| 写端代码路径 | `_lib/verifier/branch.py:15` `resolve_implementation_commit` | **分支 tip**（SKILL.md:285 明写「写端代码路径记的就是分支 tip」） |
| **bash 归档门（被本 bug 卡住的那道）** | `_lib/archive.sh:862`（anchor=分支 tip）→ `:889`（比较 cache 的 `codebase_commit`）→ `:949` 打印 `stale` → `:979` 判「no valid verdict cache」并拒绝 | **分支 tip** |
| python 归档门（**不受影响**） | `_lib/verifier/archive_gate.py:259-269`（`iteration.json` 的 `verdict_sha` vs 分支 tip） | 分支 tip，但取值来自 `rdd_verify_cmd.py:274` 写进 loop state 的 `impl_sha`，与 context 无关 |
| **staged context（默认值相反的那处）** | `_lib/verifier/protocol.py:179-180`：`codebase_commit is None` ⇒ `_current_commit(project_root)` = `git rev-parse HEAD` | ❌ **HEAD** |

**更精细的定位（metis 指出，已复核）**：`build_verification_context` 的 `codebase_commit` 参数**早就存在**（`protocol.py:163`），并由 `stage_verification_context` 透传（`:214`、`:225`）—— 但**两个调用点都不传**：

- 批量入口：`_lib/cli/rdd_verify_cmd.py:168` → `_stage_context_runner`；
- `--stage` 入口：`_lib/cli/rdd_verify_cmd.py:474`（`run_verification.sh` 的推荐路径，SKILL.md:292）。

而 `run_one_change` 在 `rdd_verify_cmd.py:208` **已经算好** `impl_sha = resolve_implementation_commit(...)`、并在 `:274` 写进 loop state，却在 `:266` 调用 runner 时把值丢掉。⇒ 真实缺陷是「**调用点丢值**」，被「默认值取 HEAD」兜住了。

**实测（2026-12-07，change `add-skill-onboarding`）**：

```
staged context 的 codebase_commit = bde28139   ← merge commit / HEAD
实现分支 tip                     = 687bf280
```

⇒ agent 照抄 context 的值写 cache ⇒ bash 门按分支 tip 判 ⇒ `verdict cache stale` ⇒ **归档被拒**。

### 为什么不回落 HEAD（本次的核心决定）

无分支时两处门的结果都是拒绝：

- bash 段把 anchor 记成字面量 `"unknown"`（`_lib/archive.sh:867`）；
- python 门直接返回 `openspec/<change> branch missing`（`archive_gate.py:260-264`）。

⇒ **回落的 HEAD 值永远不可能通过归档**，只会误导 agent 把错值写进 cache（正是本次故障的形态）。「空值比错值安全」：空值会暴露「分支不存在」，错值会伪装成可用的锚。轻量模式也会建 `openspec/<change>` 分支（`_lib/archive.sh:431` `lightweight_branch_prepare`）⇒ 「无分支」= 分支准备没做 = 真损坏状态。

## 范围

**In Scope**

1. `_lib/verifier/protocol.py::build_verification_context`：`codebase_commit` 为 `None` 时改取 `resolve_implementation_commit(project_root, change_name)`（**复用** `_lib/verifier/branch.py:15`）；解析不到即 **`None`（null）**，**不回落 HEAD**。
2. `protocol.py` 的 `instruction` 字符串（`:198-204`）补一句：`codebase_commit` = 实现分支 tip，原样写入 cache；**为 null 说明分支不存在，不要写 cache**（`instruction` 现在一个字都没提该字段 ⇒ agent 无从判断）。
3. `--stage` 入口（`rdd_verify_cmd.py:474`）在 `codebase_commit` 为 null 时输出一行警告（分支不存在 / 锚点无法确定）。
4. 测试：批量入口与 `--stage` 入口各 1 条（AC-1），参数化覆盖「分支存在 / 分支缺失 / 显式传值」三态（AC-2/AC-6），外加 1 条端到端闭环（AC-3）与 2 条边界（AC-4/AC-5）。

**Out Scope**

- 不改两道归档门的锚点判定（它们是对的）。
- **不新增 `codebase_commit_source` 字段**（三态未定义 + 加字段即引入 schema 语义面）；来源说明并入 `instruction`。
- **不升 `CONTEXT_SCHEMA_VERSION`**：已核实 `_lib/schemas/` 无 context schema 文件、`CONTEXT_SCHEMA_VERSION`（`protocol.py:70`）无任何读端校验、`SKILL.md:461` 只记版本号不列字段集 ⇒ 纯加性说明进 `instruction`，保持 v1。
- 不改 `skills/rdd-verifier/SKILL.md`（规范是对的；`instruction` 承载 agent 侧指引）。
- 不改 `resolve_implementation_commit` 的实现（复用，不新造根解析）。
- 不修「锚点 = 已提交实现；分支 tip 落后于 dirty worktree」这一既有语义（见「边界与不做的事」）。
- 不做「context 缺 SHA 就拒跑」之类的额外门控。

## 边界与不做的事

- **非 git 目录 / 归档解包目录**：`resolve_implementation_commit` 与 `_current_commit` 都返回 None ⇒ context 的 `codebase_commit` 为 `null`（**不是** HEAD）。agent 侧「写 null 进 cache」与「不写 cache」的差别只体现在 bash 段报错措辞（`:949` vs `:979`），两者都是 fail-closed。
- **detached HEAD**：分支 ref 仍可 `rev-parse --verify` 解析（ref 存在即可）⇒ 不按「当前是否在该分支」判断。
- **超时阈值不一致**：`branch.py:21` 是 10s、`archive_gate.py:128` 是 5s ⇒ 慢 git 下可能出现「context 拿不到、门拿得到」的瞬时分歧；取 null 是安全侧。
- **分支 tip 落后于实际被验内容**：实现改了但没提交到 `openspec/<change>` ⇒ 锚点是旧 tip，门会放行一个未提交的 SHA。**既有语义，不在本条目范围**（避免后续把它算到本条目头上）。
- **`--re-verify-archived` 路径**（`rdd_verify_cmd.py:484-503`）当前不 stage context；归档后分支常被删 ⇒ 若将来接入必然 null。**本次不接入**。
- **并发 stage 同一 change**：已是 temp+rename 原子写（`protocol.py:233-235`）⇒ 无新增风险；但每次 stage 多一个 git 子进程（上限 10s），批量 N 个 change 时注意串行成本。
- **`change_name` 含异常字符**：直接拼进 ref 名 `openspec/<change>`，解析失败返回 None（fail-closed）⇒ 无新增风险。
- **`openspec_tracked=false` + 主仓已切默认分支**：这是 SKILL.md:287 点名的场景，也是本 bug 的典型触发面（主仓 HEAD = 默认分支 tip / merge commit）⇒ 取 null 而非 HEAD。

## 关键场景

- **S1（正常，两入口）** **GIVEN** `openspec/<change>` 分支存在（tip = `T`）；**WHEN** 分别用批量入口与 `--stage` 生成 staged context；**THEN** 两者的 `codebase_commit` 都等于 `T`。
- **S2（无分支）** **GIVEN** 该 change 没有实现分支；**WHEN** 生成 staged context；**THEN** `codebase_commit` 为 `null`（**不是** HEAD），且 `--stage` 输出一行警告。
- **S3（显式传值）** **GIVEN** 调用方显式传 `codebase_commit=X`；**WHEN** 生成 context；**THEN** `codebase_commit == X`（不被覆盖）。

## 技术约束

- 复用 `_lib/verifier/branch.py::resolve_implementation_commit`；**不得**新造分支 tip 解析。
- 修在 `protocol.py`（一处覆盖两个入口）；**不**改 `_stage_context_runner` 的签名（那会要求同时改 `--stage` 分支）。
- `run_one_change:208` 已算出的 `impl_sha` 属**已知冗余**（loop state 用了它，调用点没传）⇒ 本条目不动，留待后续去重。
- `instruction` 是自由文本 ⇒ 追加句子即可，**不引入**新字段、不动 `schema_version`、不改 `_lib/schemas/`。
- 断言只认字段值与 `git rev-parse` 结果，不认日志措辞。

## 验收标准

- [ ] **AC-1（两入口）** 批量入口（`rdd_verify_cmd.py:168` 路径）与 `--stage` 入口（`:474` 路径）**各一条**用例：分支 tip = `T` 时 context 的 `codebase_commit == T`。
- [ ] **AC-2（不回落 + 可见）** 分支缺失时 context 的 `codebase_commit is None`（**断言不是 HEAD**），且 `--stage` 输出含「分支」/`branch` 字样的一行警告；分支存在时无该警告。
- [ ] **AC-3（端到端闭环 · 关键）** 用 context 的 `codebase_commit` 写 verdict cache 后，`_lib/archive.sh:889` 走 **`Reusing verifier verdict cache`** 分支（输出含该 commit），**不是** `verifier verdict cache stale`。
- [ ] **AC-4（非 git 目录）** 在非 git 目录下生成 context ⇒ `codebase_commit is None`（不回落、不报错）。
- [ ] **AC-5（`openspec_tracked=false`）** 主仓在默认分支、`openspec/` 未入库时，`--stage` 的 `codebase_commit` 是 `null` 而非 HEAD。
- [ ] **AC-6（显式传值 + 回归）** 显式传入 `codebase_commit` 时不被覆盖；既有 verifier 单测与集成测试全绿；`SKILL.md` **零改动**（diff 只落在 `_lib/` 与测试文件）。

## delta 需求（载体形态待 rdd-builder P0 裁决）

需要的规范变更：**MODIFIED** `inline-ac-verifier-into-rdd-verifier`（活契约 —— `archive-gate-verification` 已标 `RETIRED` 并由它承接）—— 其两处 Scenario 写的是「`codebase_commit` equal to **current HEAD**」（`spec.md:79`、`:87`），而同仓 `fix-p3-verifier-gate` 写的是「cache 的 `codebase_commit` 必须匹配**分支 tip**」（`spec.md:79`、`:85`）⇒ **活规范内部口径并存且矛盾**，本条目统一为**分支 tip**。

- 语义要求：verdict cache 的 `codebase_commit` SHALL 等于**实现分支 tip**（`git rev-parse --verify --quiet openspec/<change>`）；分支不存在时 SHALL 为 **null**（不得回落 HEAD，理由见正文「为什么不回落 HEAD」）。
- ⚠ **载体形态在本仓尚未裁决**（`fix-proposal-generator-output-fidelity` 的 B3）⇒ 本稿**不写 delta 头行**，由 rdd-builder P0 按裁决后的载体落盘。

## 实施建议

变更体量 = `protocol.py` 一处默认 + 一句 `instruction` + 一条 `--stage` 警告 + 3~4 条测试 ⇒ 符合 rdd-quick 阈值（≤2 files & ≤3 tasks，per ADR-0047）⇒ **建议走 rdd-quick 旁路**（in-place，无 worktree），不必走 improvement→proposal→design→tasks 的完整链路。
