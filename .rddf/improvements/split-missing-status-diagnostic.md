---
优先级: P2
来源: 2026-11-30 用户对 `rddf status` 输出的实测追问（269 条 issue 全标 `stale status`，其中 246 条状态行为空）—— 诊断口径细化 + 项目侧数据治理
阶段: phase-3
分类: cli-tooling
类型: improvement
状态: 已实施（2026-11-30 · code `9e4c7faf` 诊断拆分 + 数据治理 269 份 · change `2026-11-30-split-missing-status-diagnostic` · spec 经 `openspec archive` 合流进 `proposal-lifecycle-sync`）
主题: rddf status 的 issue 诊断分两类 —— 「状态字段缺失」与「状态行陈旧」不再共用一个标签
---

**优先级**: P2 | **来源**: 2026-11-30 `rddf status` 实测追问 | **阶段**: phase-3 | **分类**: cli-tooling | **类型**: improvement

## 架构依据

`rddf status`（Mode A）实测输出（2026-11-30，本仓）：

```
⚠️ 269 improvement issue(s) (unreadable / invalid front matter / stale status lines)
   - RDDF-0001-fix-rddf-session-import-path: stale status — 已归档/已批准，但状态行仍是「」（非终态）
```

269 条 issue 全部落在**同一个标签** `stale status` 下，但拆开看是**两种性质不同**的缺陷：

1. **字段缺失**（246 条）—— improvement 的 YAML front matter **压根没有 `状态` 字段**
   （`_first_str(meta, "status", "状态")` 返回空串；`_lib/state_reader.py:464`）。
   没有状态行 ⇒ **没有「陈旧」的状态行**，只是「从来没写过」。
   ⚠ 部分文件的**正文**里有状态（如 `RDDF-0001-fix-rddf-session-import-path.md` 正文第 4 行
   `> **状态**: Proposed`），但读取器只读 front matter ⇒ 该状态对工具不可见；
   台账 `improvement-approved.md` 里该条的状态列其实已是「已实施」。
2. **措辞非终态**（23 条）—— 状态行有值，但写的是 `已批准 (2026-08-15)` / `approved` /
   `Proposed (2026-08-18)` 这类**非终态措辞**，而对应的 change 确已归档
   ⇒ 这一类**确实是陈旧**（数据没跟上实现进度）。

两者混在一处的实际代价：

- **文案名不副实**：占 91% 的「字段缺失」被报成「状态行陈旧」，读的人会去查「哪句写错了」，
  而真相是「压根没写」；
- **批量治理脚本无法定位**：修复动作完全不同 —— 缺失类要**补写** `状态` 字段，
  陈旧类要**改写**已有字段。一个标签 ⇒ 脚本只能两种都做、或两种都不做。

## 范围

**In Scope**:

- **诊断拆成两类**（`_lib/dashboard/__init__.py::collect_pending`）：
  - 字段缺失（`状态` 键不存在 / 值为空 / 值为空白）⇒ `missing status — 已归档/已批准，但 front matter 缺「状态」字段（缺失或为空）`；
  - 状态行有值但非终态 ⇒ `stale status — …状态行仍是「X」（非终态）`（措辞不变）；
  - **判定顺序不变**：仍先分类后过滤（`fix-rddf-status-terminal-markers` 的 AC 不动）；
  - **pending 池语义不变**：两类都不进 pending 池（实测 pending 数 12 ⇒ 12 不变）；
- **CLI 标题同步**（`_lib/cli/status_cmd.py`）：
  `(unreadable / invalid front matter / missing status / stale status lines)`；
- **项目侧数据治理**：269 份已交付 improvement 的 front matter 补齐**终态** `状态`
  —— 依据只用**磁盘上的既成事实**：`openspec/changes/archive/<date>-<name>/` 的归档日期
  （写 `✅ **已完成并归档**（<date> 归档）`），或台账 `## 已实施` 段的完成时间
  （写 `✅ **已实施**（<date> 完成）`）；已有非终态 `状态` 的条目**前置**终态标记并
  **保留原值**（`· 原记录：<旧值>`），不销毁既有记录；
- **spec 合流**：`proposal-lifecycle-sync` 的 requirement 增补「missing 与 stale 必须可区分」
  子句 + 新增场景；合流经 **change delta + `openspec archive`**（不在主 spec 上直接改）。

**Out of Scope**:

- **不改终态词表**：`已批准` / `approved` **不**加入 `TERMINAL_MARKERS`。
  「已批准」≠「已完成」；加入后**尚未实施**的批准项会从 pending 池消失
  ⇒ 重蹈 `fix-rddf-status-terminal-markers` 修掉的「从所有视图隐身」问题。
  该类条目的正确处置是**改数据**（写终态标记），不是改词表；
- **不改 pending 池的过滤口径**（approved 名称仍不进 pending 池）—— 属既有 spec 场景
  「Active improvement IS in pending」，本次不动；
- **不引入第三个诊断类**（如「已批准待实施」）：会让「issue」列表混入非 issue 条目；
- **不回填正文里的状态**（如 `> **状态**: Proposed`）：读取器只读 front matter，本次不扩读取面。

## 关键场景

1. 已归档 + front matter **无** `状态` 字段 ⇒ 诊断为 `missing status`，**不是** `stale status`。
2. 已归档 + `状态: 已批准 (2026-08-15)`（非终态措辞）⇒ 诊断为 `stale status`，片段原样呈现。
3. 未归档、未批准 + 无 `状态` 字段 ⇒ 仍是 pending 行（标签 `待讨论`），**不产生任何诊断**。
4. `状态:`（空值）⇒ 与「字段不存在」同归 `missing status`（`_first_str` 已把三种情况归一成空串）。
5. 269 份已交付 improvement 补齐终态 `状态` 后 ⇒ `rddf status` 的 issue 计数为 **0**，
   pending 池仍是 12 条。

## 技术约束

- 终态标记的来源**只用既成事实**（归档目录名 / 台账完成时间），不推断、不手填；
- 已有状态行的**原值必须保留**（前置终态标记 + `· 原记录：`）⇒ 分类器只看**前导标记**，
  两者不冲突；
- 写入值一律 YAML 双引号包裹并转义 `\ / "`；写完**逐份复验**（`yaml.safe_load` +
  「状态可回读且判为终态」）⇒ 一份解析失败即该文件判失败（本次实测命中 2 份嵌套
  front matter ⇒ 插入点必须只认**顶层**键，否则会把嵌套映射劈开）；
- 诊断面**只读**（不代项目侧改状态行）—— 本次的数据治理是**一次性迁移**，
  与「工具不写回 improvement」的既有约束不冲突（写回的是项目数据，不是工具行为）。

## 验收标准

- [x] **AC1（分类）** 已归档 + 无 `状态` 字段 ⇒ `missing status`，且**不是** `stale status`
      （`tests/unit/test_collect_pending_stale.py::test_archived_without_status_field_is_reported_as_missing_status`）；
- [x] **AC2（分类）** 已归档 + 非终态措辞 ⇒ `stale status`，片段原样
      （同文件 `test_archived_with_stale_status_is_reported_not_hidden`）；
- [x] **AC3（不越界）** 未归档未批准 + 无 `状态` ⇒ pending 行（`待讨论`）、零诊断
      （同文件 `test_pending_improvement_without_status_is_not_an_error`）；
- [x] **AC4（端到端）** `rddf status` 的 issue 列表两类可分别 grep，标题同时列出两类
      （同文件 `test_status_view_labels_the_two_classes_apart`）；
- [x] **AC5（数据）** 269 份已交付 improvement 补齐终态 `状态` ⇒ `rddf status` issue 计数 **0**、
      pending 池 **12**（不变）；`rddf doctor --category improvement-frontmatter-consistency` 绿；
- [x] **AC6（契约）** `openspec validate --all` ⇒ 0 failed；`proposal-lifecycle-sync` 的
      requirement 含「missing 与 stale 必须可区分」子句 + 新增场景；
- [x] **AC7（门）** `./test.sh --gates` + `./test.sh --quick` 全绿；语料快照随 improvement 改动刷新
      （`tests/fixtures/refresh_proposals_corpus_snapshot.py`）。

## Capabilities

- MUST: 「状态字段缺失」与「状态行陈旧」是**两个可区分**的诊断（批量治理脚本据此分流）。
- MUST: 诊断拆分**不改变** pending 池的成员集合与分类结果。
- MUST: 已交付 improvement 的 `状态` 字段**记录终态**（依据归档目录 / 台账完成时间）。
- MUST NOT: 把「已批准 / approved」判为终态（未交付 ≠ 已交付）。
- MUST NOT: 因写回状态行而丢失该行既有内容。

## Impact

| 面 | 影响 |
|---|---|
| `_lib/dashboard/__init__.py` | `collect_pending` 的诊断分流（missing / stale 两类） |
| `_lib/cli/status_cmd.py` | issue 标题列出两类 |
| `.rddf/improvements/*.md` | 269 份补齐 / 改写 front matter 的 `状态` 字段 |
| `openspec/specs/proposal-lifecycle-sync/spec.md` | requirement 增补子句 + 1 条场景（经 change delta 合流） |
| `tests/fixtures/proposals_corpus_snapshot.json` | 语料快照随 improvement 改动刷新 |

**兼容性**：诊断**标签**变化（新增 `missing status`）⇒ 任何按 `stale status` 字面 grep
issue 列表的下游脚本会漏掉「字段缺失」那一类 —— 这正是本次要的效果（两类分流），
但**依赖旧标签做断言的脚本需同步**。
