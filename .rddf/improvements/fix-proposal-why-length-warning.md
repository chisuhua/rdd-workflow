---
优先级: P2
priority: P2
来源: "2026-12-24 归档实测（本批 4/4 change：fix-v4-recommender-ladder-routing / fix-v4-phase-status-handoff-read / fix-deferral-registration-noise / fix-planner-handoff-objective-drift 归档时均触发）：`openspec archive` 打印非阻断 warning「Proposal warnings in proposal.md (non-blocking): ⚠ Why section should not exceed 1000 characters」"
阶段: phase-2
分类: 质量门
类型: bugfix
状态: "✅ **已完成并归档**（2026-12-26 归档） · 原记录：已批准（2026-12-24 · planner 审查通过 + 修订（metis 1 轮全采纳 16 条：UTF-16 计数口径 / 指针需 improvement_name 参数 / 截断降级链与围栏规则 / 短 Why 固定 fixture 断言 / 全语料不变量 + 快照必刷 / 去掉不可机判的变异与「改动前 diff」AC）· metis 真审查 1 轮）"
生成时间: 2026-12-24
主题: 阶段步骤化执行
依赖: ADR-0065（P0 生成器从 improvement 5 段生成完整 proposal：`## Why` = improvement 的 `## Why` + `## 架构依据`）、ADR-0025（P0 approve 生成 proposal.md）
roadmap_ref:
  project_id: 阶段步骤化执行
  phase: phase-2
---

# fix-proposal-why-length-warning

**主题**: 阶段步骤化执行

## metis 结论（planner 阶段固定审查者 · 批外 1 轮 · 覆盖本批 2 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| B-1 | 隐藏意图：proposal 是 improvement 的派生视图，Why 应精简、完整论证留 improvement；且修未来所有 P0 生成（源头） | **采纳**：本稿即源头修复（生成器收敛）；指针行指回 improvement |
| B-2 | 截断后 `## Why` 不再逐字对应 ⇒ 必须用可机读指针，否则等于文档漂移 | **采纳**：指针固定 `.rddf/improvements/<improvement_name>.md`，写进 Capabilities / AC-1 |
| B-3 | **计数口径**：openspec 是 JS zod `.max(1000)`（UTF-16 code units），Python `len()` 数 code point（emoji/增补平面差 2×） | **采纳**：`MAX_WHY_CHARS = 1000` 按 **JS UTF-16 口径**（`len(s.encode("utf-16-le")) // 2`）+ trim 后；AC-1 含 emoji/中文/1001 边界测试 |
| B-4 | 截断降级链未定义（首段 >1000 / 超长无标点 / 围栏表格 / 指针预算） | **采纳**：写死降级链（段落 → 换行/句末 → 硬截加 `…`）；围栏/表格整块保留否则回退硬截并闭合围栏；指针行与 `…` 计入 1000 预算 |
| B-5 | `generate_full_proposal(change_name, improvements_md)` 拿不到 improvement 文件名（ADR-0065 允许 change 名 ≠ improvement 名） | **采纳**：函数加可选参数 `improvement_name: str | None = None`（兼容旧两参调用）；`__main__` 用 `SOURCE_IMPROVEMENT`（回退 improvement 文件 basename）传入；同步 `phase0_approval.sh` / `tests/fixtures/refresh_proposals_corpus_snapshot.py`；指针**不得**用 change_name 代替 |
| B-6 | 「短 Why 不回归（diff 为空）」无对照基线 | **采纳**：改固定短 Why fixture 逐字断言期望输出（含 =1000 边界） |
| B-7 | 不做智能摘要/可配置模板；不引入新配置面 | **采纳**：确定性收敛 + 指针，无配置项 |
| B-8 | 不动上游、不走 `--json` 隐藏、不新增 flag/env | **采纳**：写进 Out of Scope |
| B-9 | AC-1 缺边界/计数口径（999/1000/1001、emoji、全中文、空 Why、只有架构依据、首段超长、围栏表格、指针入预算、派生 change 名） | **采纳**：AC-1 测试清单逐项列出（写进「具体动作 4」+ AC-1） |
| B-10 | AC-2 不可机判 → 固定 fixture + 期望字符串 / golden sha256 | **采纳**：AC-2 改为固定短 Why fixture 完整期望输出（逐字） |
| B-11 | AC-4「变异验证」不可机判 | **采纳**：AC 改为「原始合并 Why 的 UTF-16 长度 > 1000 且生成结果 ≤ 1000 且含指针」的显式断言；人工变异确认写入验证报告、不列 AC |
| B-12 | 语料快照必然变化：AC-5 不能是条件句；且要独立不变量防「刷新快照把 bug 烘进去」 | **采纳**：快照必须同 commit 刷新；新增 AC-4 全语料不变量（`tracked_improvements()` 每份生成的 `## Why` UTF-16 ≤ 1000，不依赖快照） |
| B-13 | 缺「指针不污染其他段」AC | **采纳**：AC-3（`## Acceptance` 逐字节一致 + `## Why` 之外各段逐字节不变） |
| B-14 | 边界：Why 缺失但架构依据在（合并顺序 Why 先）/ 都缺的占位文本早退 / 末尾空白 trim 差异 / `SOURCE_IMPROVEMENT` vs basename / 未 git add 的草稿不入语料 | **采纳**：写进「具体动作」与边界段；`SOURCE_IMPROVEMENT` 优先、回退 basename 写死 |
| B-15 | 上游 `MAX_WHY_SECTION_LENGTH` 升级会漂移 | **采纳**：常量注释锚定 `@fission-ai/openspec` v1.14.3 `dist/core/validation/constants.js:8`；版本变化时测试提示（xfail/说明），写进风险段 |
| B-16 | 下游消费：`generate_spec_delta` 是否依赖 Why 内容 | **采纳**：AC-6 要求确认 `generate_spec_delta` 不读 Why（断言/验证证据）；`## Acceptance` 逐字节守卫（ADR-0065 AC-2）保持绿 |

## 架构依据

- **上游 openspec CLI（`@fission-ai/openspec` v1.14.3）**：`MAX_WHY_SECTION_LENGTH = 1000` 硬编码（`dist/core/validation/constants.js:8`），判定点 `dist/core/schemas/change.schema.js:20`（zod `.max()`），计数口径 = **从 `## Why` 到下一个 `#` / `##` 之间的全部正文，含 `###` 子节**（围栏代码块内的 `#`/`##` 不截断正文），整体 trim 后按 **JS UTF-16 code units** 计长（`dist/core/parsers/change-parser.js:20,40` + `markdown-parser.js:93-104`）；无任何配置/env/flag 可调阈值。
- **触发点只有 `openspec archive`**（`dist/core/archive.js:1162,1176`，informative only，不影响退出码；`openspec validate` / `change validate` 走 delta 校验，**从不报**）。本仓 4 处调用全是 `openspec archive <name> --yes`（`_lib/archive.sh:1434/1480`、`skills/rdd-builder/scripts/phase3_archive.sh:277`、`_lib/quick_closeout.sh:322`），输出不捕获 ⇒ 告警原样冲终端。
- **本仓产出侧**：`skills/rdd-builder/scripts/generate_full_proposal.py` 把 improvement 的 `## Why` + `## 架构依据` 原样拼进 proposal 的 `## Why`（≈`:358-362` / `:427`；无长度约束）。
- **ADR-0065 AC-2**：`## Acceptance` 必须与源 improvement 逐字节一致（本稿只动 `## Why`）。

## 范围

**In Scope**:

- `skills/rdd-builder/scripts/generate_full_proposal.py`：
  - 新增 `MAX_WHY_CHARS = 1000`（注释锚定上游常量出处）与**确定性长度收敛**：按 JS UTF-16 口径 trim 后计算；超长 ⇒ 降级链截断（段落边界 → 换行/句末标点 → 硬截加 `…`）+ 指针行（计入预算）；
  - `generate_full_proposal(..., improvement_name: str | None = None)` 可选参数（旧两参调用兼容），指针固定 `.rddf/improvements/<improvement_name>.md`；`__main__` 用 `SOURCE_IMPROVEMENT`（回退 improvement 文件名 basename）传入；`phase0_approval.sh` / `tests/fixtures/refresh_proposals_corpus_snapshot.py` 同步；
  - 围栏代码块 / 表格跨截断点：整块保留或回退硬截并闭合围栏（不产出未闭合 fence）。
- **守卫测试**（见 AC 与「具体动作」）。
- 语料快照 `tests/fixtures/proposals_corpus_snapshot.json` **同 commit 刷新**。

**Out of Scope**:

- 不改 `openspec` CLI / node_modules / 上游硬编码阈值；
- 不改 4 处 `openspec archive` 调用形态（不加 `--json` / `--no-validate`，不加新 flag/env 开关）；
- 不改 improvement 的 `## Why` 内容/判据（完整论证留在 improvement）；
- 不改 `## Acceptance` 逐字节一致（ADR-0065 AC-2）；不改 `## 架构依据` 合并优先级（Why 先、架构依据后），仅对合并后的 Why 收敛；
- 不改 `generate_spec_delta` 逻辑（验证其不依赖 Why 内容即可）；
- 不动治理面（`~/.config/opencode/**`）。

## Why

**症状：每次归档都刷一条本仓无法通过配置消除的非阻断 warning，4/4 命中。**

```
Proposal warnings in proposal.md (non-blocking):
  ⚠ Why section should not exceed 1000 characters
```

- 上游阈值硬编码（1000，JS UTF-16），**无任何配置项**；仅 `openspec archive` 打印，`openspec validate` 永不报 ⇒ CI 抓不到，只有归档现场冒出来，且与本批另一条失真 warning（`fix-archive-warning-signal-truth`）混在同一输出里 ⇒ 告警疲劳。
- 本仓 P0 生成器把 improvement 的 `## Why` + `## 架构依据` **原样**拼进 proposal 的 `## Why` ⇒ 5 段式 improvement 的长 Why 必然踩线（本批 4/4）。
- 触发它不是内容错误，而是「proposal 复制了 improvement 的完整论证」这一派生形态：proposal 应是精简派生视图、完整论证留在 improvement。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **(A) 生成器把 `## Why` 收敛到 ≤1000（UTF-16）+ 指回 improvement 的指针行** | 源头修复，确定性收敛 | **推荐**：唯一干净解法（上游无配置可调）；信息不丢（improvement 保留完整论证 + 指针）；一次修未来所有 P0 生成 |
| (B) 调 `openspec archive --json` 让告警不打印 | 改调用 flag | 拒绝：`--json` 改输出形态需适配下游；且只是**藏**告警（CI/人工仍会踩） |
| (C) 文档注明「非阻断 warning，可忽略」 | no-op | 拒绝：告警仍在每次归档输出里，与真 warning 混排，告警疲劳不解决 |

**推荐 (A)**。

### 具体动作

1. `skills/rdd-builder/scripts/generate_full_proposal.py`：
   - `MAX_WHY_CHARS = 1000`（注释锚定 `@fission-ai/openspec` v1.14.3 `dist/core/validation/constants.js:8`）；
   - 长度函数 `_js_len(s) = len(s.encode("utf-16-le")) // 2`（与 zod 的 UTF-16 `.length` 同口径），输入先 `trim()`；
   - `why_budget` = `1000 - len(指针行)`（指针行与 `…` 计入预算）；未超长 ⇒ 原样输出（短 Why 逐字不变）；
   - 降级链：段落边界（`\n\n`）→ 换行 / 句末标点（`。` `！` `？` `.` `!` `?`）→ 硬截（末尾加 `…`）；截断前若落在未闭合 code fence / 表格行内 ⇒ 回退到上一安全边界；仍不行 ⇒ 硬截并闭合 fence；
   - 指针行固定：`> 完整 Why 见 \`.rddf/improvements/{improvement_name}.md\``；
   - `generate_full_proposal(change_name, improvements_md, improvement_name=None)`（兼容旧两参）；`__main__` 从 `SOURCE_IMPROVEMENT`（回退 improvements 文件 basename）取值并传入；`phase0_approval.sh` / `tests/fixtures/refresh_proposals_corpus_snapshot.py` 同步调用参数；
   - Why 与架构依据都缺失时既有占位文本（很短）早退不改；`## 架构依据` 合并优先级不变。
2. 守卫测试：
   - **口径/边界**（AC-1）：999 / 1000 / 1001（UTF-16 口径）、含 emoji（如 ♻️/⚠️）、全中文、空 Why、只有 `## 架构依据`、首段 >1000、含围栏代码块/表格跨截断点；
   - **指针**（AC-1）：含 `.rddf/improvements/<真实 improvement 名>.md`（派生 change：change 名 ≠ improvement 名时指针仍指 improvement）；
   - **短 Why 不回归**（AC-2）：固定短 Why fixture（≤1000，含 =1000 边界）断言完整期望字符串逐字一致；
   - **其它段不动**（AC-3）：`## Acceptance` 与源 improvement 逐字节一致；`## Why` 之外各段（含 `ac_sharing` 头行）与改动前逐字节一致；
   - **全语料不变量**（AC-4）：对 `tracked_improvements()` 全部条目生成 proposal，断言每个 `## Why` 的 UTF-16 长度 ≤ 1000（不依赖快照）；快照 diff 仅原超限条目 sha256 变化；
   - **守卫敏感度**（AC-5）：测试显式断言「原始合并 Why 的 UTF-16 长度 > 1000 且生成结果 ≤ 1000 且含指针」。

## Acceptance

- [ ] **AC-1（生成结果 ≤1000 + 指针 · UTF-16 口径）**：超长 Why fixture（999/1000/1001、含 emoji、全中文、首段 >1000、围栏/表格、**含 `###` 子节**）⇒ 生成 proposal 的 `## Why`（到下一个 `#`/`##` 为止的整段，trim 后）**JS UTF-16 长度 ≤ 1000**，且含指向 `.rddf/improvements/<improvement_name>.md` 的指针行；派生 change（change 名 ≠ improvement 名）指针仍指 improvement；无未闭合 code fence
- [ ] **AC-2（短 Why 不回归）**：固定短 Why fixture（含 =1000 边界）⇒ 生成输出与固定期望字符串**逐字一致**
- [ ] **AC-3（其它段不动）**：`## Acceptance` 与源 improvement 逐字节一致；`## Why` 之外各段与改动前逐字节一致
- [ ] **AC-4（全语料不变量 + 快照必刷）**：对 `tracked_improvements()` 全部条目生成 proposal，每个 `## Why` UTF-16 长度 ≤ 1000；`tests/fixtures/proposals_corpus_snapshot.json` 同 commit 刷新且 diff 仅原超限条目受影响
- [ ] **AC-5（守卫敏感度 · 可机判）**：测试显式断言「原始合并 Why 的 UTF-16 长度 > 1000 且生成结果 ≤ 1000 且含指针」（删长度收敛即红）
- [ ] **AC-6（门 + 下游确认）**：`python3 -m pytest tests/unit/ -q` 绿 + `./test.sh --gates` 绿；确认 `generate_spec_delta` 不读 Why 内容（断言或验证证据）

## Capabilities

- **MUST**：P0 生成的 proposal.md 的 `## Why` 正文（trim 后）**JS UTF-16 长度** ≤ 1000（含指针行与省略号）。
- **MUST**：超长收敛后保留指向源 improvement 的指针（`.rddf/improvements/<improvement_name>.md`），信息不静默丢失。
- **MUST**：指针用 **improvement 名**（`SOURCE_IMPROVEMENT` 优先、回退文件名 basename），不得用 change 名代替。
- **MUST NOT**：不得改 `openspec` CLI / node_modules / 上游硬编码阈值；不得用 `--json`/`--no-validate` 藏或绕过；不得新增配置项/flag/env 开关。
- **MUST NOT**：不得静默截断到半句或留未闭合 fence/表格；不得改 `## Acceptance` 逐字节一致与 `## 架构依据` 合并优先级。

## Impact

- 触及：`skills/rdd-builder/scripts/generate_full_proposal.py`、`skills/rdd-builder/scripts/phase0_approval.sh`（传参）、`tests/fixtures/refresh_proposals_corpus_snapshot.py`（传参）、`tests/fixtures/proposals_corpus_snapshot.json`（刷新）、`tests/unit/`（生成器测试）。
- 不受影响：openspec CLI、归档门、improvement 内容、`## Acceptance` 生成逻辑、`generate_spec_delta`、治理面。
- 风险：低-中 —— 收敛后 proposal 的 Why 短于 improvement 原文（指针兜信息）；上游常量升级会漂移（常量注释锚定 v1.14.3，测试在 openspec 版本变化时提示/xfail）；`SOURCE_IMPROVEMENT` 与文件名不一致时按 `SOURCE_IMPROVEMENT` 优先（写死）。
- 关联：与 `fix-archive-warning-signal-truth` 同批归档实测，无代码依赖、可并行。
- 回滚：`generate_full_proposal.py`（+ 两处调用方传参）revert；新增守卫测试与快照可保留。
