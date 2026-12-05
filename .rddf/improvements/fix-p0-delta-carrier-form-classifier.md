---
优先级: P2
来源: "2026-12-04 change `fix-worktree-task-authority-readside` 的 P0 立项实测 —— improvement 的 `**delta**: 无（…）` 散文形态让 delta 生成器误报「缺少 **语义要求** 载体」并 exit 1"
阶段: phase-2
分类: core-impl
类型: bugfix
状态: 已实施（2026-12-04 · change `fix-p0-delta-carrier-form-classifier` 归档 = `openspec/changes/archive/2026-12-04-fix-p0-delta-carrier-form-classifier/`；验收 6/6 pass，报告 `.rddf/reviews/fix-p0-delta-carrier-form-classifier-verify.md`；实现 tip 93addafa）
主题: 编排能力完善
roadmap_ref:
  project_id: 编排能力完善
  phase: phase-2
---

**优先级**: P2 | **来源**: 2026-12-04 P0 立项实测 | **阶段**: phase-2 | **分类**: core-impl | **类型**: bugfix

**主题**: 编排能力完善

## 架构依据

ADR-0065 定的 delta 载体契约是：`needs a delta` ⇒ `**delta**: added|modified <capability>`
+ `**语义要求**: <requirement> | <body> | <scenario> | <WHEN> | <THEN>`；**不需要** delta ⇒
**省略该头行**。

但生成器 `skills/rdd-builder/scripts/generate_full_proposal.py::generate_spec_delta` 的判定是：

```python
delta_field = _head_field(source_md, "delta")
if not delta_field:
    raise DeltaNotRequested("improvement 未声明 **delta** ⇒ 不生成 spec delta …")
reqs = _semantic_requirements(source_md)
if not reqs:
    raise ValueError("缺少 **语义要求** 载体 …")
```

⇒ **只要 `**delta**:` 这个头行存在**（无论它的值是什么），就跳过「未声明 delta」分支，
直接要求 `**语义要求**` ⇒ 于是「**显式声明不要 delta**」的写法必然被拒。

实测形态：仓内有 **5 份** improvement 在 `**delta**` 这个粗体头行里写了**散文值**
（形如「无（……）」—— 明确声明「本稿不需要 delta」），而不是契约规定的
`added <capability>` / `modified <capability>`，也不是「省略该头行」。

> ⚠ 本稿**刻意不复制那个字面示例**：AC-4 的形态门要扫 `.rddf/improvements/*.md` 里
> `**delta**` 头行的取值 ⇒ 本稿若把被禁形态逐字抄进来，**自己的门会先把自己判红**。
> 该形态的权威示例见生成器的报错文案与上表那 5 份草稿。

⇒ P0 exit 1，报「缺少 **语义要求** 载体（`**语义要求**: <requirement> | <body> | …`）」——
**错误信息指向了错误的病因**（作者确实声明了「无 delta」，却被告知「缺语义要求」），
且 P0 失败时留下空的 `openspec/changes/<c>/specs/` 半成品目录（既有已登记缺陷 L4）。

现存 5 份（都在待审池里 ⇒ 各自立项时都会撞同一堵墙）：

| improvement | 声明形态（散文值，形态各异） |
|---|---|
| `fix-archive-sibling-commit-semantics` | 「先裁决语义…」 |
| `fix-wallclock-perf-assertion-residue` | 「纯测试面债务与新增 lint；不改对外契约…」 |
| `fix-archive-prune-log-escape` | 「行为不变：修的是日志与异常可见性；无需活规范变更」 |
| `sync-session-field-rename-propagation` | 「本稿交付裁决 + 文档 + schema 描述…」 |
| `cleanup-rddf-session-residue` | 「四项均有唯一出口…」 |

**对照**：仓内 343 份 improvement 里，**321 份根本没有 `**delta**` 头行**（⇒ 走
`DeltaNotRequested` 正常路径），15 份有该头行（9 份 `modified`、6 份 `added`）——
⇒ 契约形态本身是清楚的，「散文值」是**少数派写法**，但它恰好是「明确声明不需要 delta」
的人会自然写出来的形式。

## 范围

- **In Scope**:
  - `generate_spec_delta` 的 delta 载体判定：**「显式声明无 delta」应当被识别为
    「未请求 delta」**（⇒ 走 `DeltaNotRequested` 的 exit 3 + SKIP 路径），而不是被推进
    「必须给 `**语义要求**」的死路；
  - 该分支的**错误信息**：当 head 行存在但值不是合法形态时，指名**真实病因**
    （「`delta` 字段的取值不是 `added|modified <capability>`」+「不需要 delta 时应省略该头行」），
    而不是笼统的「缺少语义要求」；
  - 把上述 5 份 improvement 的散文值**规范化为契约形态**（不需要 delta ⇒ 省略该头行，
    意图保留在同一段的引文里）；
  - 一条**形态门**：improvement 若带 `**delta**` 头行，其值必须是 `added|modified <capability>`
    （机械可判），防止同类写法复发；
- **Out Scope**（逐名豁免）：
  - 不改 delta 的**生成语义**、不改 `**语义要求**` 的解析、不改 MODIFIED/ADDED 的形态逻辑；
  - 不改 `DeltaNotRequested` 的 exit 3 + `SKIP:` 协议（调用方已按它处理）；
  - 不动 L4（delta 失败留下空 `specs/` 目录）—— 那是**另一条**已登记缺陷；
  - 不动已归档 change 的工件（`openspec/changes/archive/**`）。

## Why

- 这不是「文档洁癖」：**5 份待审 improvement 都会在自己的 P0 撞同一堵墙**，而 P0 是
  立项的必经之路 ⇒ 每份都要先撞一次「exit 1 + 误导性错误信息 + 半成品目录」，
  靠人肉读错误信息才能绕过。
- 错误信息指向错误病因 ⇒ agent 很容易被诱导去**补 `**语义要求**`**（为一个
  「本稿不需要 delta」的 change 硬造一个 requirement + 一个恒真场景）⇒
  产出**退化 delta**（ADR-0065 明令禁止的 `acceptance-N` / 恒真 WHEN 形态）。
- 「不需要 delta」与「需要 delta」是**两种正当状态**，生成器应能区分；当前实现把
  「显式声明 A」误判成「没声明 B」⇒ 判据缺失，不是阈值问题。

## What Changes

- `skills/rdd-builder/scripts/generate_full_proposal.py::generate_spec_delta`：
  - 抽出「delta 头行的取值解析」：合法形态（`added|modified <cap>`）⇒ 请求 delta；
    **显式无 delta**（`无` / `none` / `no` / `n/a` / 空）⇒ 走 `DeltaNotRequested`；
    其余取值 ⇒ 明确报错并给出「合法取值 + 不需要 delta 时应省略该头行」；
  - 「缺少 `**语义要求**`」的报错只在**确实请求了 delta** 时出现（且措辞保留）；
- 5 份 improvement 的 `**delta**` 头行规范化（省略头行 + 在同段保留意图引文）；
- 新增形态门：improvement 带 `**delta**` 头行 ⇒ 取值必须是合法形态（或显式无 delta 形态）。

## Acceptance

- [ ] **AC-1（判别力：先红后绿）** 布景 = 一份带 `**delta**: 无（…）` 且**无** `**语义要求**`
      的 improvement ⇒ P0（`phase0_approval.sh <change> --from-improvement <name>`）
      **不再** exit 1、不再报「缺少 **语义要求** 载体」；实测：exit 0 + 产出 proposal.md
      + **不产出** `specs/` 目录（无 delta ⇒ 无 delta 载体）
      ⇒ `tests/integration/test_p0_delta_carrier_form.bats` 新增用例断言
- [ ] **AC-2（错误信息指真病因）** 布景 = `**delta**: 不存在的形态`（既不是 `added|modified`，
      也不是显式无 delta 形态）⇒ 报错**指名**该字段的取值非法并给出合法取值清单，
      **不得**报「缺少 **语义要求** 载体」⇒ 同一 bats 断言（断言错误串不含「缺少 **语义要求**」）
- [ ] **AC-3（合法形态不回归）** `**delta**: added <cap>` 与 `**delta**: modified <cap>`
      两路**行为逐值不变**（delta 照常生成、MODIFIED/ADDED 形态照旧）；
      `**delta**` 头行**缺省**时仍走 `DeltaNotRequested`（exit 3 + `SKIP:`）
      ⇒ 同一 bats + 既有 `test_rdd_builder_phase0_source_resolution.bats`（15/15）覆盖
- [ ] **AC-4（5 份草稿已规范化）** 上述 5 份 improvement 不再含散文形态的 `**delta**` 取值
      ⇒ 一条机械断言（扫 `.rddf/improvements/*.md`：`**delta**` 的取值必须属于
      {`added <cap>`, `modified <cap>`, 显式无 delta 形态, 或该头行缺省}）
- [ ] **AC-5（形态门防复发）** 形态门接入既有质量门（`./test.sh --gates`）——
      新增一份 improvement 写散文形态 ⇒ **门红**（不是靠人读）
- [ ] **AC-6（门绿 + 无新增失败）** `./test.sh --gates` ✅ ALL PASSED；
      `bash tests/scripts/report_regression.sh` **新增失败 0**

## Capabilities

- **delta 载体形态可判**（**行为变化**：显式声明「无 delta」的 improvement 现在能正常立项，
  而不是 exit 1 + 误导性错误信息 + 半成品目录）；
- **错误信息指真病因**（非法取值时指名字段与合法取值，而不是指向另一个字段）；
- **形态门防复发**（散文形态的 `**delta**` 取值在 CI 阶段即红）。

## Impact

- **影响面**：`skills/rdd-builder/scripts/generate_full_proposal.py`（delta 载体判定与报错文案）、
  5 份 improvement 草稿（各 1 处头行）、`tests/integration/`（1 个新 bats）+ 形态门接入点。
- **行为变更风险**：**中** —— 动的是 P0 的输入契约判定。缓解：AC-3 把两条合法形态与
  缺省形态逐值钉住；AC-1/AC-2 把新增的两条分支钉住；**不碰** delta 的生成语义本身。
- **不做的事**：不造通用形态框架；不动 L4（空 `specs/` 半成品）；不动已归档工件；
  不给「不需要 delta」的 change 硬造 `**语义要求**`。
- **回滚**：判定改动集中在 `generate_spec_delta` 的头部解析 ⇒ 可单点回退；
  5 份草稿的规范化可单独回退。回滚说明必须写明该代价（= 5 份 improvement 重新撞墙）。
