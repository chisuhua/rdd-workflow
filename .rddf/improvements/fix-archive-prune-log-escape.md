---
优先级: P3
来源: 2026-12-03 change `align-rddf-session-delegate-identity` 归档实跑输出（stderr 原文）
阶段: phase-2
分类: core-impl
类型: bugfix
状态: "✅ **已实施**（2026-12-06 完成 · rdd-quick · commit b617850a）"
主题: 编排能力完善
依赖: ADR-0034
roadmap_ref:
  project_id: 编排能力完善
  phase: phase-2
---

**优先级**: P3 | **来源**: 2026-12-03 归档实跑 | **阶段**: phase-2 | **分类**: core-impl | **类型**: bugfix

**主题**: 编排能力完善

**delta**: 无（行为不变：修的是日志与异常可见性；无需活规范变更）

## metis 结论（planner 阶段固定审查者，批量 1 轮 · 覆盖本批 6 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| P2-2 边界（**事实纠正**） | NameError 发生在 `prune_awaiting_builder()` **成功执行之后**（`archive.sh:1459` 先跑、`1461` 才炸）⇒ 剪枝当前**生效**，坏的是「成功后打印」被 `except` 转成「剪枝跳过」 | **采纳**：本稿描述与判据全部按「日志/异常可见性」重写，**不再声称剪枝失效**；「状态本来就正确」不能作为区分性判据 ⇒ AC 落在 stderr 与消息文本 |
| P2-2 拆分建议 | 3 行引号修复不应被 `proposals_ready` 所有权裁决阻塞；建议拆出走 rdd-quick | **采纳**：独立成稿，且明确标注可 rdd-quick |
| P2-2 歧义 | 「改双引号或先取局部变量」未选定 | **采纳并定案**：**先取局部变量**（`sid = os.environ["CHANGE_NAME"]`），因为改双引号仍需嵌套转义、可读性更差 |
| P2-2 缺 AC | 未回答是否要立**机械判据防再发**（同文件 `mark_iteration_archived` 注释已记同类教训，这是**第二次**踩同坑） | **采纳**：加 grep 级 lint（AC-3），不新增 doctor category |
| P2-2 缺 AC | 验收必须区分状态与日志 | **采纳**：AC-1/AC-2 判日志，AC-4 判「真失败仍要可见」 |
| P2-2 边界 | 现有 `except Exception` 把真失败也吞成「跳过」 | **采纳**：AC-4 要求区分「无内容可剪」与「剪枝抛错」，后者 MUST 以可 grep 的失败态呈现 |

## 架构依据

- `_lib/archive.sh:1441 prune_planner_handoff_awaiting()` 用 `python3 -c '...'`（整段程序包在**单引号**里），而内部 f-string 写了 `os.environ['CHANGE_NAME']` ⇒ 内层单引号**提前闭合** bash 字符串，Python 实际收到裸标识符 `CHANGE_NAME` ⇒ `NameError`。
- 该异常被外层 `except Exception` 捕获并打印成 `ℹ️ planner-handoff 剪枝跳过：<msg>` ⇒ 2026-12-03 归档实跑 stderr 原文即为 `name 'CHANGE_NAME' is not defined`。
- 时序上 `prune_awaiting_builder()` 已先执行 ⇒ **功能正常，日志说谎**：真实发生了剪枝，却报成「跳过」。
- 同文件 `mark_iteration_archived()` 的注释（v2.0.2 安全修复：「bash 变量通过环境变量传递（os.environ），不用 `'$VAR'` 直接拼到 Python 源码。避免单引号路径/注入风险」）正是这一类引号混用的既有教训 ⇒ **本坑是同类问题在本文件的第二次复发**。

## 范围

- **In Scope**
  - 消除引号逃逸：程序体内需要变量时先取到局部变量（或整段改用 heredoc / 双引号安全形态），三处以内。
  - 让成功消息真正打印（`♻️ planner-handoff: 已从 awaiting_builder 移除 …`）。
  - 区分三态并各自可 grep：**无需剪枝**（列表本就不含该 change）／**已剪枝**（成功消息）／**剪枝失败**（明确失败标记，不得再伪装成「跳过」）。
  - 一条 grep 级机械判据（单测 lint，落 `tests/unit/`）：单引号包裹的 `python3 -c` 段内禁止出现 `os.environ['` 形态。
  - 1 个 bats 断言：真实剪枝发生时 stderr 不出现 `is not defined`，且 stdout 出现成功消息。
- **Out Scope**
  - 不改 `proposals_ready` 的清理语义（属 `own-planner-handoff-archive-prune`）。
  - 不引入 FileLock、不改 handoff schema。
  - 不做全仓 `python3 -c` 大扫除：lint 只禁「单引号程序体内出现 `os.environ['`」这一具体逃逸形态，避免误伤合法的 `-c "..."` 用法。

## Why

- 「日志说跳过、实际剪了」是**反向失真**：排障时会让人以为剪枝没跑而去补一层重复清理，制造第二套判定标准；反过来，若哪天真的因为异常没跑，输出与现在**一模一样**——两种情况不可区分。
- 本文件已经因为同类引号问题被修过一次（v2.0.2 的注入/路径教训），没有机械判据就还会第三次。

## What Changes

- `_lib/archive.sh`：修 `prune_planner_handoff_awaiting` 的变量取值与异常分支语义。
- 新增 `tests/unit/test_no_shell_python_quote_escape.py`：扫描 `_lib/**.sh` / `skills/**.sh` 中单引号 `python3 -c` 段，命中 `os.environ['` 即红（含显式白名单机制，当前应为空）。
- 新增/扩展 bats：剪枝三态的 stdout/stderr 断言。

## Acceptance

- [ ] **AC-1** 真实剪枝发生时（`awaiting_builder` 含该 change）：stderr **不含** `is not defined`，stdout **含** `已从 awaiting_builder 移除 <change>`。
- [ ] **AC-2** 无内容可剪时：不报失败、不伪造成功消息（三态可区分）。
- [ ] **AC-3** 新增 lint 单测在当前 HEAD 上即能抓住现存的 `prune_planner_handoff_awaiting`（先红后绿），修复后全仓零命中；白名单为空即通过。
- [ ] **AC-4** 人为注入一次真实失败（例如临时指向不存在的模块/只读目录）⇒ 输出必须是**可 grep 的失败态**，不得再显示「剪枝跳过」。
- [ ] **AC-5** `./test.sh --gates` 绿；`bash tests/scripts/report_regression.sh` 无新增失败。

## Capabilities

- 无新增对外能力；新增一项守卫能力：shell 内嵌 Python 的引号逃逸可机判（lint）。

## Impact

- **影响面**：`_lib/archive.sh`（一个函数）、`tests/unit/`（1 个 lint）、`tests/integration/`（1 个 bats 断言）。
- **实施形态**：改动量在 rdd-quick 适配范围内（无公开 API 变更、无活规范 delta）；但**是否走 rdd-quick 由 builder P0 决定**，本稿不自行判定进入。
- **与 `own-planner-handoff-archive-prune` 的关系**：两稿互不阻塞；若同批实施，本稿应先落（它的 lint 会覆盖对方新增的代码）。
- **风险**：lint 规则若写宽了会误报 `-c "..."` 双引号形态的合法用法 ⇒ 规则限定为「程序体以单引号包裹」的前提。
- **回滚**：还原函数 + 删两个测试文件即可，无状态影响。
