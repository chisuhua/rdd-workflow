---
优先级: P1
来源: 2026-11-29 planner 实测 —— 起草 `fix-worktree-root-resolver-contract` r2 时调用生成器发现；回归引入者 = `fix-commit-gate-generator-fake-green` 的 `_compose_modified` 重写
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已落地（2026-11-29 归档 `2026-11-29-fix-spec-delta-modified-body-duplication`）；它解锁的段 2（两份 capability 的 MODIFIED delta）仍待另开 change
主题: MODIFIED delta 把旧 requirement 正文与作者正文拼接 —— 归档后 requirement 自相矛盾而 validate 仍绿
---

**优先级**: P1 | **来源**: planner 实测（回归） | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: MODIFIED delta 把旧 requirement 正文与作者正文拼接 —— 归档后 requirement 自相矛盾而 validate 仍绿

**delta**: modified spec-delta-generator-fidelity
**语义要求**: spec-delta-modified-target | An improvement that declares `delta: modified <capability>` MUST yield `## MODIFIED Requirements` under `specs/<capability>/` whose requirement body is the AUTHOR's body — the main spec's body is NOT copied into the delta — while every scenario the main spec already declares MUST still be present: a same-named author scenario replaces that scenario's body, an unmentioned one is preserved verbatim, and a missing one is refused with a non-zero exit naming it. | declared target yields a MODIFIED delta with the author's body | an improvement declares `delta: modified <capability>` and its carrier body differs from the main spec's body | the delta is `## MODIFIED Requirements` under `specs/<capability>/`, its requirement body is the author's body only, and every main-spec scenario is still present

## 架构依据

`skills/rdd-builder/scripts/generate_full_proposal.py::_compose_modified` 的 docstring 写：

> MODIFIED 块 = **作者的新正文** + **按场景名**保留/替代的既有 Scenario + 新增 Scenario

但实现里 `header, existing = _split_scenarios(main_block)`，而 `_split_scenarios` 的 `header` 是
「**第一个 `#### Scenario:` 之前的全部行**」—— 既含 `### Requirement:` 标题，也含**旧正文**。
于是 `out = [header, "", req["body"], ""]` 产出的是 **旧正文 + 作者正文**（拼接），不是替换。

**回归证据（同一输入，行为已变）**：

1. 归档产物 `openspec/changes/archive/2026-11-29-fix-commit-gate-generator-fake-green/specs/commit-gate-declaration-bootstrap/spec.md`
   只含作者正文（旧生成器产出）；
2. 用**当前**生成器重跑同一 improvement ⇒ 输出含「旧正文 + 作者正文」两段（实测）；
3. 用 `fix-worktree-root-resolver-contract`（r2）实测：
   `generate_spec_delta(...)` 的输出里 `count("return git toplevel") == 1`（旧 bullet 残留）且作者正文 1 段。

⇒ 归档后的 requirement 会同时断言「invariant_git_probe 返回 git toplevel」与「按上下文表述」，且
`openspec validate` **不报**（与 `fix-commit-gate-generator-fake-green` 的 D-1 实测同型：openspec 只查场景名守恒）。

**为什么现在必须修**：`fix-worktree-root-resolver-contract` 的 delta 语义正是「替换 git_probe 的表述」——
不修则那个 change 的 AC3（归档后 spec 与实现同义）**不可达成**，只能靠作者正文写一句
「以上不适用」来掩盖（本 improvement 明列为禁止做法）。

## 范围

**In Scope**：

- `_compose_modified`：`header` 只取 `### Requirement: <name>` 标题行（旧正文丢弃），作者正文替换；
- 场景守恒逻辑**保持不变**（同名替换 / 未提及保留 / 缺失则 `assert_scenarios_conserved` 报错）；
- 单测：补「旧正文不得残留」断言；补真实语料断言（两个 improvement 生成结果里旧短语不出现）；
- 变异守卫：把 header 改回含正文 ⇒ 新断言必须红。

**Out of Scope**：

- 不改 ADDED 路径（`## ADDED Requirements` 无旧正文，无此问题）；
- 不改 delta 落点目录规则（`specs/<capability>/`，单 capability 限制另案）；
- 不改 `openspec archive` 语义。

## 关键场景

1. 主 spec 的 requirement 含正文 + 作者正文 ⇒ 输出**只**含作者正文（现状两段 ⇒ 红）。
2. 同名场景 ⇒ 用作者版本替换（现状已正确，不得倒退）。
3. 未提及的既有场景 ⇒ 逐字保留（现状已正确，不得倒退）。
4. 作者漏掉既有场景名 ⇒ `assert_scenarios_conserved` 仍报错。

## 技术约束

- 判据必须可机判：断言「旧正文的某个独有短语」在输出中 `count == 0`，不得只断言作者正文存在；
- 真实语料断言用**已归档**的 improvement（`fix-commit-gate-generator-fake-green`，正文不再变）+
  一个 purpose-built fixture；**不得**用仍在演进的 improvement 当语料（会让断言输入随别人的修订漂移，
  形成双向依赖）；
- 修完必须重跑 `tests/unit/test_spec_delta_generator_modified.py` 与语料快照测试，确认既有绿用例不倒退。

## 验收标准

- [ ] **AC1（红→绿）** 单测：main spec requirement 含正文时，MODIFIED 输出**不含**旧正文、只含作者正文
      （现状含两段 ⇒ 红）；
- [ ] **AC2（不倒退）** 同名场景替换、未提及场景保留、缺失场景报错三条既有断言仍绿；
- [ ] **AC3（真实语料）** 对 `fix-commit-gate-generator-fake-green`（已归档、正文稳定）生成 delta ⇒
      该 capability 主 spec 的旧正文短语在输出中 `count == 0`；另加一个 purpose-built fixture
      （main spec 的 requirement 含正文）覆盖同一形态；
      **不得**把 `fix-worktree-root-resolver-contract` 当语料（它会被段 2 之前的修订改写 ⇒ 断言输入不稳定，
      构成双向依赖）；
- [ ] **AC4（变异）** 把 `header` 改回「含旧正文」⇒ AC1 红；
- [ ] **AC5（门）** `./test.sh --full --regression` 全绿（或仅 `KNOWN_FAILURES` 已登记项）；
      `openspec validate --all`（0 failed；本仓的 `--strict` 在全仓本就红 —— strict 会把 warning 升成 error，不是本仓的门）。

## Capabilities

- MUST: MODIFIED 的 requirement 正文 = 作者正文（不与旧正文拼接）。
- MUST: 场景守恒（同名替换 / 未提及保留 / 缺失报错）不倒退。
- MUST NOT: 用「作者正文里写一句 supersedes/以上不适用」绕过（那正是本缺陷的静默形态）。

## Impact

| 面 | 影响 |
|---|---|
| `skills/rdd-builder/scripts/generate_full_proposal.py` | `_compose_modified` 的 header 取法 |
| `tests/unit/test_spec_delta_generator_modified.py` | 新增「旧正文不得残留」+ 真实语料断言 |
| 所有后续 MODIFIED delta 的 change | 归档后 requirement 不再自相矛盾 |
