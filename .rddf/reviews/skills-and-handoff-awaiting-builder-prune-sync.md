# 审稿报告 — `docs/architecture/skills-and-handoff.md` 同步「归档后剪枝」

- **审查对象**：`docs/architecture/skills-and-handoff.md`（主题文档 · 当前态快照面）
- **改动**：`.planner-handoff.json` 段 —— 补「归档后剪枝」的实现事实与契约（+15 行）
- **意图**：让主题文档反映 2026-11-30 新增的实现事实（change 归档成功后被剪出 `awaiting_builder`），
  **不引入新决策、不改既有语义**
- **范围边界**：只在该文档的 `.planner-handoff.json` 段内；不动本文档其它章节
- **审查域**：其他审查（非 `~/.config/opencode/**` 路径）
- **审查者**：oracle（按配对：主题文档同步 ⇒ 只 oracle，不走 critic）
- **判定**：`判定: APPROVE`（无 BLOCKER；2 条必须采纳 + 3 条可选）
- **审查指针**：本文件
- **关联**：`.rddf/improvements/fix-planner-handoff-awaiting-builder-prune.md`（实施侧，commit `bce4f0b8`）

## 可写范围判定（步 1）

`.rddf/config/arch-docs.json` **不存在** ⇒ 判定第 2 态（配置缺失）⇒ 可写范围取 **fallback 目录集**
（含 `docs/architecture/`）⇒ 目标文件在范围内。**未**运行 `/arch-docs-init`（判定第 2 态下最多跑一次
`--dry-run`，本任务不需要新建目录结构）。

## oracle 的 finding 与逐条处置

| # | oracle finding（等级） | 处置 |
|---|---|---|
| 1 | **高影响**：原文「change **归档成功后**…把它移除」在字面上覆盖不到一条真实路径 —— `skills/rdd-builder/scripts/phase0_approval.sh:399` 提示 rdd-quick 完成后「直接 `openspec archive <change> --yes`（跳过 P1-P3）」，该路径**不经 P3** ⇒ 不被剪 ⇒ 原文的强断言过宽 | **已采纳**：主语限定为「经**归档路径**归档成功后」，并显式写出 ⚠️「绕过归档路径直接跑 `openspec archive` 的 change 不会被剪掉」+ 点名 `phase0_approval.sh:399` |
| 2 | **中等**：括号里只点了 `_lib/archive.sh`，读者会以为只有它剪 | **已采纳**：新增「三条调用点」清单 —— `_lib/archive.sh:1283`（tracked=false）、`_lib/archive.sh:1343`（tracked）、`skills/rdd-builder/scripts/phase3_archive.sh:286`（lightweight），并注明均在 `mark_iteration_archived` 之后 |
| 3 | 可选（风格）：写方/读方句式与相邻 `.planner-state.json` / `.planner-feedback.json` 不一致 | **已采纳**：回退为原文「一句写方 + 一句读方」，「归档路径也写这个文件」由新段独立承载（信息不减、句式归一） |
| 4 | 可选（行内精度）：`_lib/builder_deps.py:223,234` → 真正「读 `recommended_route`」在 `:222,242` | **已采纳**：改为 `:222,242` |
| 5 | 可选（防混读）：新段紧跟 `state_revision` 段，读者可能误以为剪枝会 bump revision | **已采纳**：段末补「（只改本文件，不影响 `.planner-state.json` 的 `state_revision`）」 |

## oracle 独立核实的事实（全部复核通过）

| 事实 | 复核 |
|---|---|
| 剪枝契约（幂等 / `os.replace` 原子写 / 缺文件或损坏静默 no-op / 空名 no-op / `OSError` 返回 False） | ✅ `_lib/planner_handoff.py:91-136` 逐条对上 |
| bash 包装（包根取「包含 `_lib/` 的目录」；失败只打提示不影响归档） | ✅ `_lib/archive.sh:1441-1466` |
| 三个调用点都在 `mark_iteration_archived` 之后、归档成功之后 | ✅ `:1282→:1283`、`:1342→:1343`、`phase3_archive.sh:283→:286` |
| 行内引用真实存在 | ✅ `_lib/planner_handoff.py:33,77`、`_lib/planner_state.py:56`、`_lib/builder_deps.py:222,242` |
| 未越界成决策（未触碰 `recommended_route` 的 advisory 定位、必填集、schema、ADR-0048 表述） | ✅ 判据 2 通过；「入队名单」是对 `SKILL.md:114` 的转述，非新决策 |
| rdd-quick 手工归档路径**不经**剪枝 | ✅ `phase0_approval.sh:399` 实测存在 |

## 最终正文（与文件一致）

```markdown
**归档后的剪枝**（2026-11-30）：change 经**归档路径**归档成功后，归档路径
（`_lib/archive.sh::prune_planner_handoff_awaiting` → `_lib/planner_handoff.py::prune_awaiting_builder`）
把它从 `awaiting_builder` 里移除 —— 该数组是 builder P0 的**入队名单**
（`skills/rdd-builder/SKILL.md` 让 agent 查它确认 change 在列），留着已归档的 change
会诱导对它重跑 P0。剪枝是 best-effort：**幂等**、**原子写**（`os.replace`）、
文件缺失或损坏时静默跳过 ⇒ **失败不影响归档**（只改本文件，不影响 `.planner-state.json` 的
`state_revision`）。

三条调用点（均在 `mark_iteration_archived` 之后，即归档成功之后）：
`_lib/archive.sh:1283`（tracked=false 分支）、`_lib/archive.sh:1343`（tracked 分支）、
`skills/rdd-builder/scripts/phase3_archive.sh:286`（lightweight 路径）。
⚠️ **绕过归档路径直接跑 `openspec archive` 的 change 不会被剪掉** —— 例如 rdd-quick 完成后
`phase0_approval.sh:399` 提示的「直接 `openspec archive <change> --yes`（跳过 P1-P3）」；
该路径不经 P3 ⇒ `awaiting_builder` 可能仍留着已归档的条目。
```

## 遗留（只登记，不在本次处理）

- **既有漂移（已单独立项处理）**：`docs/architecture/workflow-phases.md:145-146` 当时仍写
  `.planner-handoff.json (schema v1.1, ...)`，而实现里的 schema 串是 `planner-handoff-v1` /
  `version: 1`（`_lib/planner_handoff.py:63-64`），模块 docstring 又称内部版本为 v1.2
  ⇒ 三处口径不一致。**本条已于 2026-11-30 单独立项修掉**（另走一轮 oracle 审稿，
  报告见 `.rddf/reviews/workflow-phases-schema-version-label-drift.md`）。
  ⚠️ **口径纠正（oracle 第 2 轮指出本报告的旧措辞有误）**：本报告原写「本次只同步
  `skills-and-handoff.md`」并暗示 `workflow-phases.md` 是**唯一**漂移点 —— 该前提**不成立**：
  仓内共有 **8 处**同类漂移（把 schema 文件的散文版本名当成载荷字段值），已在
  `fix-schema-version-label-drift-in-theme-docs` 里登记统一清理。
- **实施侧的遗留注记待更新**（builder 面文件，不在 architect 的写集内）：
  `.rddf/improvements/fix-planner-handoff-awaiting-builder-prune.md` 的「遗留」段仍写着
  「主题文档未同步 … 另案（backlog：…）」⇒ 本次同步完成后该条已兑现 ⇒ 需在 builder 角色下把该注记
  改为「已同步（见 `.rddf/reviews/skills-and-handoff-awaiting-builder-prune-sync.md`）」。
