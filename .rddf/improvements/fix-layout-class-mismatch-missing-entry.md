---
优先级: P2
来源: 2026-12-14 在用 spoke 仓（HydraForge）实测 —— doctor 的 layout.class-mismatch 恒定 4 条，全部指向该仓根本不存在的目录（state
  / detectors / actions / issues），且该仓 `.gitignore` 里也没有这些条目 ⇒ 上游把「自己的 layout 目录」当成「所有项目的目录」来查
阶段: phase-4
分类: core-impl
类型: bugfix
主题: rdd-workflow
依赖: ADR-0026（layout class 两分类）；`rddf-layout-manifest`（RDFF_LAYOUT 的 class 来源）
roadmap_ref:
  project_id: 多方对称 + 回归 (P1-P3, 后续)
  phase: phase-4
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-14 · planner 批次审查通过 + 修订（门的数据源写死 / 新增双报变单报判据）· metis 真审查 1 轮）"
---

**优先级**: P2 | **来源**: 2026-12-14 spoke 仓实测（4 条误报，指向不存在的目录） | **阶段**: phase-4 | **分类**: core-impl | **类型**: bugfix

**主题**: layout.class-mismatch 对「本仓不存在的 layout 条目」仍做 `.gitignore` 比对 ⇒ 任何不照抄上游目录结构的 spoke 恒报

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 10 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M3-1 意图表述准确 | 「判据不该假定本仓目录结构」的意图表述准确，无性质跃迁 | **采纳**（无需改） |
| M3-2 缺口进 AC | 「加存在性门会不会丢信号」只写在 Impact 里（顺带），没进 AC ⇒ 缺**可判据** | **采纳**：新增 **AC-4（双报变单报）**：临时仓无 `state/` 且 `.gitignore` 不忽略 ⇒ **只有** `layout.missing-required`（WARNING）、**无** `layout.class-mismatch`；并把「`state` 缺失另有 `layout.missing-required` 兜底（`RDFF_LAYOUT` 中 `state` 的 `required_when="always"`）」这一事实写进 What Changes |
| M3-3 门的数据源未写死 | 存在性门用 `present`（`.rddf/` 顶层名集合）还是 `(project_root/e.path).exists()`？当前对 file 条目等价，但草稿只写「`present` 的取法保持不变」⇒ glob 分支与非 glob 分支可能各写一套判定 | **采纳**：What Changes 第 1 条写死「**gate on `present`**（`.rddf/` 顶层名集合），glob 分支维持现状」 |
| M3-4 AC-3 恒真 | AC-3「本仓逐条相同」在本仓恒真（本仓 `.gitignore` 已含 `state/`/`wt/`/`detectors/`/`actions/`/`issues/`）⇒ 零判别力 | **采纳**：AC-3 改为「本仓逐条相同 **且** 临时仓『建 `state/` + `.gitignore` **不**忽略它』仍报 1 条 class-mismatch」 |
| M3-5 边界未覆盖 | ① `.rddf/state` 是**文件**而非目录 ⇒ `present` 命中但探针路径变成 `state/.probe`；② 大小写不敏感文件系统（`State/` vs `state`）⇒ `present` 精确名比较漏判，存在性门会让漏判**从 warning 变成彻底静默**；③ `.rddf/state` 存在但为空目录 ⇒ 仍应比对（`_is_ignored` 用 `.probe` 探针，`layout_check.py:80`） | **采纳**：①②写入 design 的边界清单（**不引入新判据**，避免扩大范围）；③ 确认现状已正确，写入 design |

## Why

`skills/rdd-doctor/scripts/checks/layout_check.py` 的 class-mismatch 段（约 :150-170）：

```python
for e in RDFF_LAYOUT:
    expect_ignored = e.layout_class == "runtime-only"
    if _is_glob(e.path):
        targets = [... 命中 present 的名字 ...]
    else:
        targets = [e.path]          # ← 不判断该条目在本仓是否存在
    for target in targets:
        ignored = _is_ignored(project_root, target, e.kind)
        if ignored is None or ignored == expect_ignored: continue
        ... report "layout.class-mismatch" ...
```

`RDFF_LAYOUT` 是**上游自己的目录清单**（含 `state` / `detectors` / `actions` / `issues` 这类 rdd-workflow 内部目录）。spoke 仓不会有同名顶层目录，`.gitignore` 里自然也没有对应条目 ⇒ `_is_ignored` 返回「未忽略」，而 class = `runtime-only` ⇒ 报「未忽略」。

实测（HydraForge 2026-12-14）：4 条 WARNING，全部 `file=.gitignore`，内容分别是 `'state' / 'detectors' / 'actions' / 'issues' is class=runtime-only but is not ignored by git`；该仓顶层没有这四个目录（`ls -d state detectors actions issues` 为空），`.gitignore` 里也没有这些名字。

注意这与 required-entry 分支不同：那里有 `if e.required_when != "always" or e.path in present: continue`（先看存在性），class 分支缺这道门。

## What Changes

1. class-mismatch 循环里补**存在性门**：条目路径在本仓不存在（且不是 glob）⇒ skip。语义上 `class` 描述的是「某个真实存在的落点是否被忽略」，不存在就没有「是否被忽略」这回事。
   - ⚠ **门的数据源写死为 `present`**（`.rddf/` 顶层名集合，见 `:116`）—— glob 分支与非 glob 分支**共用同一个门**，不得各写一套判定。
   - ⚠ **不会丢信号**：`state` 在 `RDFF_LAYOUT` 中 `required_when="always"` ⇒ 「`state/` 不存在」另有 `layout.missing-required`（WARNING）兜底 ⇒ 加门后是「**双报变单报**」，不是「少报」。`detectors` / `actions` / `issues` 的 `required_when="never"` ⇒ 它们「存在却没被 ignore」仍由本判据覆盖（AC-2）。
2. `present` 的取法保持不变（`{p.name for p in rddf.iterdir()}`）；对 glob 条目仍只在命中集合内比对（现状已对，保留）。
3. 新增单测：① 项目里没有该条目 ⇒ 零 finding；② 项目里**有**该条目且未被忽略 ⇒ 仍报（防过度抑制）；③ `rdd-workflow` 自身输出逐条不变。

## 验收标准

- [ ] **AC-1（不存在即跳过）** 临时项目（`.rddf/` 存在、无 `state`/`detectors`/`actions`/`issues` 顶层目录、`.gitignore` 无对应条目）⇒ **零** class-mismatch finding。**先红后绿**。
- [ ] **AC-2（存在且违规仍报）** 临时项目创建 `state/` 但 `.gitignore` 不忽略 ⇒ 仍产生一条（并非把整条判据关掉）。
- [ ] **AC-3（上游自身不回归，可判别）** `rdd-workflow` 仓自跑 layout 类 finding 与改动前逐条相同 **且** 临时仓「建 `state/` + `.gitignore` **不**忽略它」仍报 1 条 class-mismatch（⚠ 原 AC 只有前半句，在本仓恒真 ⇒ 零判别力）。
- [ ] **AC-4（双报变单报）** 临时仓无 `state/` 且 `.gitignore` 不忽略它 ⇒ findings 的 category 集合**恰为** `{layout.missing-required}`，**不含** `layout.class-mismatch`（断言集合，不只是「不报」）。
- [ ] **AC-5（判别力自证）** 删掉本提案的存在性门（还原 `targets = [e.path]`）⇒ AC-1 的用例**必须变红**。

## Capabilities

- **doctor 侧**：class-mismatch 只对「本仓真实存在的 layout 落点」生效 ⇒ spoke 仓不再被上游目录结构绑架。
- **不改**：`RDFF_LAYOUT` 的内容、`class` 取值域（ADR-0026 两分类）、required-entry 分支。

## Impact

- **行为面**：spoke 仓少 4 条 WARNING（HydraForge 实测 169 → 165）；上游自身不变。
- **风险**：若某项目**故意**把 `state` 放在别处（非顶层），它本来也不该被本判据管 ⇒ skip 是正确语义；AC-2 覆盖「真在顶层却没忽略」的违规。
- **不在本提案**：`layout.missing-required`（`roadmap.md` 缺失）与 `layout.unregistered`（`.rddf/audits` / `.rddf/handoffs` 未登记）—— 两者都属「上游还不知道 spoke 的合法落点」这一族，需要各自的范围决策，不在本条内一并放宽。
- **回滚**：单文件改动。
