---
优先级: P3
来源: 2026-12-14 CppHDL spoke 实测 —— `.rddf/checks`（检查台账/登记表）与 `.rddf/handoffs` （跨会话交接）是活跃使用、且纳入
  git 的用户目录，但不在 `RDFF_LAYOUT` ⇒ doctor `layout.unregistered` 每轮报 2 条 INFO（advisory）。
阶段: phase-4
分类: feature
类型: feature
主题: rdd-layout / 用户目录
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-14 · planner 批次审查通过 + 修订（定案源码登记 + 三处同步 + anti-drift 测试）· metis 真审查 1 轮）"
roadmap_ref:
  project_id: 多方对称 + 回归 (P1-P3, 后续)
  phase: phase-4
---

**优先级**: P3 | **来源**: CppHDL spoke 反馈（2026-12-14） | **阶段**: phase-4 | **分类**: feature | **类型**: feature

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 10 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M10-1 **二选一必须定案** | 「源码登记两条」vs「`layout.extra_user_dirs` allowlist」⇒ 设计权旁落 | **采纳（定案）**：**源码登记两条**（`checks` / `handoffs` 进 `RDFF_LAYOUT`）；**否决** allowlist 路线 —— 与「`RDFF_LAYOUT` 是 `.rddf/` 布局**唯一声明点**」的定位冲突（`rddf_layout.py` docstring + `docs/architecture/rddf-layout.md`），且要改 `rddf layout --json` 的**对外契约** |
| M10-2 **三处同步漏了 doc 表（且 doc 表已漂移）** | `docs/architecture/rddf-layout.md:18-33` 的条目表是 manifest 的**第二份副本**，且**已经漂移**（16 行 vs manifest 18 条，缺 `commit-gate.json` / `deferral-exemptions.txt`，**无任何测试比对**）⇒ 只改 manifest + 测试 ⇒ doc 表继续漂 | **采纳**：What Changes 写死「**三处同步**」—— ① `_lib/core/rddf_layout.py` ② `tests/unit/test_rddf_layout.py:84-98` 的 `expected` 精确表 ③ `docs/architecture/rddf-layout.md:18-33` 的表；**外加一条新测试**：doc 表 ↔ `as_dicts()` **全等** ⇒ 顺带修掉已存在的 2 条漂移（形态对齐 `tests/unit/test_agent_role_alignment_doc.py:58-90`） |
| M10-3 **AC-2 恒真** | AC-2「二者仍按 `committed` 对待（不被要求 gitignore）」在本仓**恒真**（本仓没有 `.rddf/checks`） | **采纳**：AC-2 改为**临时仓**机判：`.rddf/checks` 建好 + `git check-ignore .rddf/checks/.probe` **退出 1**（未忽略） |
| M10-4 **AC-3 缺对外契约断言** | `rddf layout --json` 的 `entries` 集合新增两项 ⇒ 对外契约面 | **采纳**：AC-3 补「entries 含两条新路径，**字段集不变**」（`rddf-layout.md:104-106`「增字段=否」）；`schema_version` 是否升版由实施时按该文档判定 |
| M10-5 **8 字段必填，`read_by` 未定** | `LayoutEntry` 有 8 个字段，草稿只写了 `write_by=("user",)` | **采纳**：补全 `read_by=("user",)`、`kind=dir`、`required_when="never"`、`transient=false`、`class="committed"`、`severity="INFO"` |
| M10-6 **命名混淆** | `.rddf/handoffs/`（用户交接档）与 `.rddf/state/.builder-handoff.json`（机器 handoff）易被当成同物 | **采纳**：文档补一句区分说明 |
| M10-7 **边界** | `.rddf/checks` 是**文件**不是目录；大小写；allowlist 条目与已登记条目冲突 | **采纳**：前两项写入 design 的边界清单（登记的是**目录**条目 ⇒ 文件形态仍报 unregistered，属预期）；allowlist 路线已否决 ⇒ 冲突项消失 |
| M10-8 **严重度现实** | `layout.unregistered` 是 **INFO**，fix_hint 已写「a user-owned directory is allowed — this is advisory」 | **采纳**：写进 Impact —— 痛点真实（fix_hint 对 spoke **不可执行**：spoke 没有 `_lib/core/rddf_layout.py` 可改），但严重度是 INFO ⇒ 本提案的收益是**消掉不可执行的建议**，不是消错 |

## 背景与问题（Why）

`_lib/core/rddf_layout.py` 的 `RDFF_LAYOUT` 登记了 `state`(:64) / `wt`(:67) / `detectors`(:70) 等，
但**未登记** `.rddf/checks` 与 `.rddf/handoffs`；`layout_check.py` 对未登记的顶层目录报
`layout.unregistered` INFO（advisory）。二者在 spoke 里是 **committed、user-owned** 的正式工件
（CppHDL：`checks/` 放门定义与登记表，`handoffs/` 放交接档）。

## 变更内容（What Changes）

> **与 `fix-layout-class-mismatch-missing-entry` 的关系**：那条解决 `layout.class-mismatch`（`state`/`detectors`/`actions`/`issues` 等 runtime-only 目录未被 ignore）；本条解决`layout.unregistered`（`checks`/`handoffs` 等 committed 用户目录未被登记）。两者是 layout 分类下的**不同子判据**，互补。

- 在 `RDFF_LAYOUT` 增两条（**定案，2026-12-14 planner 复核 / metis M10-1**）：`checks` / `handoffs`，
  `kind="dir"`、`read_by=("user",)`、`write_by=("user",)`、`required_when="never"`、`transient=false`、
  `class="committed"`、`severity="INFO"`（⇒ 不产生 missing-required、也不要求被 ignore）。
  - **Rejected alternative**：`project.yaml` 的**用户目录 allowlist**（如 `layout.extra_user_dirs: [...]`）
    —— 与「`RDFF_LAYOUT` 是 `.rddf/` 布局**唯一声明点**」的定位冲突（`rddf_layout.py` docstring +
    `docs/architecture/rddf-layout.md`），且要改 `rddf layout --json` 的**对外契约** ⇒ 否决。
- **三处同步（metis M10-2，漏一处就继续漂）**：
  ① `_lib/core/rddf_layout.py` 的 `RDFF_LAYOUT`；
  ② `tests/unit/test_rddf_layout.py:84-98` 的 `expected` **精确字典**（它 pin 全部非 rdd 条目 ⇒ 加两条必红，必须同批改）；
  ③ `docs/architecture/rddf-layout.md:18-33` 的条目表（manifest 的**第二份副本**，**当前已漂移**：16 行 vs manifest 18 条，缺 `commit-gate.json` / `deferral-exemptions.txt`）。
  **外加一条新测试**：doc 表 ↔ `as_dicts()` **全等** ⇒ 顺带修掉那 2 条既有漂移（形态对齐 `tests/unit/test_agent_role_alignment_doc.py:58-90`）。

## 验收标准（Acceptance）

- [ ] **AC-1** 含 `.rddf/checks` / `.rddf/handoffs` 的 spoke：`layout.unregistered` **零** findings。
- [ ] **AC-2（临时仓机判，不靠本仓恒真）** 临时仓建好 `.rddf/checks` ⇒ `git check-ignore .rddf/checks/.probe` **退出 1**（未被忽略）⇒ 仍按 `committed` 对待。
- [ ] **AC-3（对外契约）** `rddf layout --json` 的 `entries` 集合**新增两条**新路径，且**字段集不变**（`rddf-layout.md:104-106`「增字段 = 否」）。
- [ ] **AC-4（反向对照，不误伤）** 其它真正未登记的顶层目录仍报 INFO。
- [ ] **AC-5（三处同步 + anti-drift）** ① manifest 含两条；② `tests/unit/test_rddf_layout.py` 的 `expected` 含两条；③ `docs/architecture/rddf-layout.md` 的表含两行；④ **新测试**：doc 表 ↔ manifest **全等**（⇒ 已存在的 `commit-gate.json` / `deferral-exemptions.txt` 两条漂移也一并修掉）。

## 影响与边界（Impact / Out of Scope）

- 只影响 `layout.unregistered` 这一 advisory；不动 `runtime-only` 的 class-mismatch 判据。
- 不在本提案改动任何 spoke 的 `.gitignore`。
- **严重度现实（2026-12-14 planner 复核 / metis M10-8）**：`layout.unregistered` 是 **INFO**，其 fix_hint 已写「a user-owned directory is allowed — this is advisory」⇒ 痛点真实但**轻**：对 spoke 而言该 hint **不可执行**（spoke 没有 `_lib/core/rddf_layout.py` 可改）⇒ 本提案的收益是**消掉不可执行的建议**，不是消错。
- **文档补一句命名区分（metis M10-6）**：`.rddf/handoffs/`（**用户**交接档，committed）与 `.rddf/state/.builder-handoff.json`（**机器** handoff，runtime-only）不是同物，避免用户误以为同物。
- **边界（metis M10-7）**：本条登记的是**目录**条目 ⇒ `.rddf/checks` 若是**文件**形态仍会报 `unregistered`（预期，不改判据）；大小写不敏感文件系统下的行为写入 design。
