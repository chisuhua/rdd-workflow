---
优先级: P2
来源: 2026-12-17 OpenCode 会话调用史复盘（rdd-workflow 调用链）—— fix_hint 指向不存在的 `rddf roadmap --reindex`
阶段: phase-1
分类: bugfix
类型: fix
主题: 2026-08-26 文档与代码一致性审计后续修复
状态: "✅ **已完成并归档**（2026-12-18 归档） · 原记录：已批准（2026-12-18 · planner 审查通过 + 修订（metis 1 轮全采纳：refresh-fragments 接 CLI 入 scope / 4 处 fix_hint / 回环 AC / grep 白名单 / 2 条移出 Out of Scope 登记 backlog）· metis 真审查 1 轮）"
roadmap_ref:
  project_id: 2026-08-26 文档与代码一致性审计后续修复
  phase: phase-1
---

**优先级**: P2 | **来源**: 2026-12-17 OpenCode 会话调用史复盘 | **阶段**: phase-1 | **分类**: bugfix | **类型**: fix

**主题**: 2026-08-26 文档与代码一致性审计后续修复

## metis 结论（planner 阶段固定审查者 · 1 轮）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **`rddf roadmap --refresh-fragments` 同样不存在** | `skills/roadmap/scripts/roadmap_refresh_fragments.sh` 存在（其头部自称该用法），但 `_lib/cli/roadmap_cmd.py::_SUBCOMMAND_MAP` 无 `refresh-fragments` ⇒ 实测报「未知子命令」 | **采纳**：把 `refresh-fragments` 接线进 CLI 列入 In Scope（`_SUBCOMMAND_MAP` + `--refresh-fragments` 顶层 flag 特判 + `_help_text()`）；同步脚本头部 usage |
| M-2 **`--update-agent-md` 不是等价修复** | 只重写 AGENTS.md AUTO block，不碰 `.rddf/roadmap.md` 的 `<!-- AUTO-INDEX -->`；3 处 finding 都在说 AUTO-INDEX | **采纳**：hint 只指 `rddf roadmap refresh-fragments`（同时 `render_fragment_index` + `update_agent_md`）；不进 hint |
| M-3 **范围表 4 处而非 3 处** | `roadmap_feature_check.py:139` 的 `"rddf roadmap add-feature (re-fragment-index)"` 也是假 flag/非等价 | **采纳**：纳入第 4 处，改指 `rddf roadmap refresh-fragments` |
| M-4 **缺回环 AC** | 「命令存在」≠「能修好」 | **采纳**：AC 增回环 —— 造 drift 夹具 → 跑 hint 指向的命令 → 对应 check 返回 0 findings |
| M-5 **缺可执行性判据** | 先例 `test_roadmap_add_feature.bats:91-101` 断言 `--help` 列出子命令 | **采纳**：AC 断言 `--help` 列出 `refresh-fragments`、`refresh-fragments --help` exit 0 |
| M-6 **grep 口径留口子** | 「历史记录允许位置」未列举 | **采纳**：AC 写成「`rg -n 'rddf roadmap --reindex' _lib skills/rdd-doctor/scripts/checks` 0 行」+ 白名单（`docs/superpowers/plans/2026-10-07-add-roadmap-phases-and-md-integrity-category.md:257,585`、improvement 自身正文） |
| M-7 **边界：`--main-doc`/env 覆盖 / 哨兵缺失 / `.rddf/roadmap/` 缺失** | `refresh-fragments` 只重造块，不修「缺 `### X` 段」类 finding；缺 fragments 目录非零退出 | **采纳**：AC 的回环场景限定为「AUTO-INDEX drift（缺条目/陈旧条目）」；哨兵/结构缺失类 hint 不改成 refresh-fragments；Out of Scope 写明不承诺修所有 roadmap finding |
| M-8 **同源假命令：`rddf roadmap init` / `advance`** | `skills/roadmap/SKILL.md:44,127`、`skills/rdd-planner/SKILL.md:90,103`、`docs/architecture/roadmap-organization.md` 都在教，但 `_SUBCOMMAND_MAP` 也没有 | **采纳（另案）**：`另案（backlog：roadmap-subcommand-surface-drift）` |
| M-9 `_lib/roadmap_state_wrapper.py:148-162` 有 `return` 后不可达重复块 | 死代码 | **采纳（另案）**：`另案（backlog：roadmap-state-wrapper-dead-duplicate-code）` |
| M-10 AI slop：全仓 fix_hint 命令校验 / 顺手接 `init`/`advance` | 过度设计 / 范围爆炸 | **采纳**：只加本次 4 条针对性断言；不做全仓守卫 |
| M-11 快照 AC | 改 improvement 正文须同 commit 刷新语料快照 | **采纳**：批准提交已刷新；实施期再改正文亦须刷新 |

## 架构依据

三处 fix_hint 建议执行 `rddf roadmap --reindex`（CLI 无此子命令/参数，`rddf roadmap --help` 无该项）：

- `skills/rdd-doctor/scripts/checks/roadmap_feature_check.py:155`（stale：indexed 但无 fragment）
- `skills/rdd-doctor/scripts/checks/roadmap_phases_check.py:92`（disk phase 缺失于 AUTO-INDEX）
- `_lib/roadmap_md_integrity.py:118`（同上）

另发现一处同型假命令：`roadmap_feature_check.py:139` 的 `rddf roadmap add-feature (re-fragment-index)`
（`add-feature` 只创建 fragment 且需 `--phase-refs/--theme`，不重建索引；`(re-fragment-index)` 不是真实 flag）。

**真实等价能力 = `refresh-fragments`**（`skills/roadmap/scripts/roadmap_refresh_fragments.sh` →
`_lib/roadmap_state_wrapper.py::_mode_refresh_fragments`：`render_fragment_index` + `update_agent_md`），
但 `_lib/cli/roadmap_cmd.py::_SUBCOMMAND_MAP` 未注册该子命令（脚本头部自称的 `rddf roadmap --refresh-fragments`
实测报「未知子命令」）⇒ 缺一个稳定可粘贴的 CLI 入口。

## 范围

### In Scope

- **CLI 接线 `refresh-fragments`**（`_lib/cli/roadmap_cmd.py`）：
  - `_SUBCOMMAND_MAP` 增加 `"refresh-fragments": "scripts/roadmap_refresh_fragments.sh"`；
  - 顶层 flag `--refresh-fragments` 特判（同 `--update-agent-md` 先例）；
  - `_help_text()` 列出该子命令；
  - 同步 `skills/roadmap/scripts/roadmap_refresh_fragments.sh` 头部 usage（`:6-7,39`）为真实命令。
- **4 处 fix_hint 改指真实命令**：`roadmap_feature_check.py:155`、`roadmap_feature_check.py:139`、
  `roadmap_phases_check.py:92`、`_lib/roadmap_md_integrity.py:118` → `rddf roadmap refresh-fragments`
  （`--reindex` / `add-feature (re-fragment-index)` 去除；可附一句手工备选）。
- 测试：CLI `--help` / `refresh-fragments --help`；4 处 fix_hint 内容断言；grep 0 残留；回环用例（drift → refresh → 0 findings）。

### Out of Scope

- 不新增 `rddf roadmap --reindex`（该子命令不存在且不引入）。
- 不改 roadmap 校验检测逻辑（只改 hint 与 CLI 接线）。
- 不改 3 条 stale 方向 hint 的措辞（`roadmap_phases_check.py:101`、`roadmap_md_integrity.py:123` 等）。
- 不承诺 `refresh-fragments` 修复所有 roadmap finding（哨兵缺失 / 结构异常 / `.rddf/roadmap/` 缺失等由各自 check 报出）。
- 不做全仓 fix_hint 命令存在性守卫。
- 不接线 `rddf roadmap init` / `advance` → `另案（backlog：roadmap-subcommand-surface-drift）`。
- 不清理 `_lib/roadmap_state_wrapper.py` 的不可达重复块 → `另案（backlog：roadmap-state-wrapper-dead-duplicate-code）`。

## Why

doctor/fix_hint 是自动化引导入口；指向不存在的命令会制造二次故障（照 hint 跑直接报「未知子命令」）。
修复必须让 hint 指向**真实可执行且真能修好**的命令（回环验证）。

## What Changes

- `_lib/cli/roadmap_cmd.py`：注册 `refresh-fragments`（子命令 + `--refresh-fragments` flag + help）。
- 4 处 fix_hint 改为 `rddf roadmap refresh-fragments`；`roadmap_refresh_fragments.sh` 头部 usage 同步。
- 新增/更新测试（CLI + hint + 回环 + grep）。

## Acceptance

- [ ] **AC-1（CLI 接线可执行）** `rddf roadmap --help` 列出 `refresh-fragments`；`rddf roadmap refresh-fragments --help` exit 0；`rddf roadmap --refresh-fragments --help` 亦然（顶层 flag 特判）。脚本 `roadmap_refresh_fragments.sh` 头部 usage 与真实命令一致。
- [ ] **AC-2（4 处 fix_hint 指向真实命令）** `roadmap_feature_check.py:155`、`:139`、`roadmap_phases_check.py:92`、`_lib/roadmap_md_integrity.py:118` 的 fix_hint 含 `rddf roadmap refresh-fragments`，不再出现 `rddf roadmap --reindex` 或 `add-feature (re-fragment-index)`。
- [ ] **AC-3（grep 口径）** `rg -n 'rddf roadmap --reindex' _lib skills/rdd-doctor/scripts/checks` 0 行（允许位置显式白名单：`docs/superpowers/plans/2026-10-07-add-roadmap-phases-and-md-integrity-category.md:257,585` 与本 improvement 自身正文）。
- [ ] **AC-4（回环：照 hint 能修好）** 造最小 AUTO-INDEX drift 夹具（feature/phase 在盘但不在 `.rddf/roadmap.md` AUTO-INDEX）⇒ 跑 `rddf roadmap refresh-fragments` ⇒ 对应 `roadmap-feature` / `roadmap-phases` check 返回 0 findings。
- [ ] **AC-5（门）** 相关既有 doctor/roadmap 测试通过；`./test.sh --gates` 全绿；改 improvement 正文时语料快照已随同提交刷新。

## Capabilities

- `doctor-fix-hints`: roadmap 相关诊断的 fix_hint 指向真实可执行的 `rddf roadmap refresh-fragments`（回环可修好）。
- `roadmap-cli`: `rddf roadmap refresh-fragments`（及 `--refresh-fragments`）可执行，刷新 `.rddf/roadmap.md` AUTO-INDEX + AGENTS.md AUTO block。

## Impact

- 正面：消除误导性修复命令；用户照 hint 跑即可修好 AUTO-INDEX drift。
- 风险：提示文案变化导致断言更新；CLI 接线触及 `roadmap_cmd.py` 需同步 help 文本测试。
- 兼容：不影响检测逻辑；只增 CLI 子命令与改文案。
