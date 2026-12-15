---
优先级: P1
来源: 2026-12-14 在用 spoke 仓（HydraForge）实测 —— 该仓 `docs/adr/` 有 93 份有效 ADR（113 个文件含 36
  份 impl-scope 审计件），arch 写入口正确发现并在 handoff 的 `adr_pattern` 字段里记下 `adr-*.md`，但 `rddf
  doctor` 的 arch-audit 仍报 `0 ADRs found (arch-done gate requires >=1 per ADR-0048
  single-gate)` ⇒ 写者与消费者对「ADR 文件叫什么」的判断不一致
阶段: phase-4
分类: core-impl
类型: bugfix
主题: rdd-workflow
依赖: ADR-0016（handoff 的 `adr_pattern` 字段）；ADR-0048（arch-done single-gate 消费该计数）
roadmap_ref:
  project_id: 多方对称 + 回归 (P1-P3, 后续)
  phase: phase-4
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-14 · planner 批次审查通过 + 修订（单一发现函数 / latest 断言 / 回退场景重写）· metis 真审查 1 轮）"
---

**优先级**: P1 | **来源**: 2026-12-14 spoke 仓实测（HydraForge 93 份 ADR 被判 0） | **阶段**: phase-4 | **分类**: core-impl | **类型**: bugfix

**主题**: doctor 的 arch-audit 硬编码 `ADR-*.md`（大写）⇒ 小写命名仓恒判 0 份 ADR，arch-done 信号看错

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 10 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M2-1 **隐藏意图** | 真正要的是「**写者与消费者同一口径**（单一真源）」；草稿的修法（在 doctor 里**再写一份**候选清单）与该意图**相反** | **采纳**：改为「**一个发现函数 + 两个消费者**」：在 `_lib` 侧提供 `discover_adr_files(project_root)`（读 handoff `adr_pattern` → `project.yaml` 的 `adr.pattern` → 候选 `ADR-*.md` / `adr-*.md`），让 `arch_audit_check` 与 `_lib/adr_catalog.py:82` 共用 |
| M2-2 **危害叙述过头** | `arch_done_gate.sh:45-46` 已用 `DISCOVERED_ADR_DIR` / `DISCOVERED_ADR_PATTERN`（fallback `ADR-*.md`）⇒ **门控对小写仓是对的**，错的只是诊断 ⇒ 原 Why「arch-done 信号看错」会诱导 builder 去动 gate（越界） | **采纳**：Why 改写为「**门控对、诊断错** ⇒ 用户被误导去怀疑『这个项目还没有 ADR』」 |
| M2-3 **同文件第二处硬编码** | `arch_audit_check.py:118` 的 `re.match(r"ADR-(\d{4})-")` 同样只认大写 ⇒ 只改 `:100` 的 glob 的话，`adr_numbers` 恒空 ⇒ `latest` 输出 `ADR-0000` | **采纳**：**纳入本提案**（同文件、同 category、同根因）⇒ AC 增加 `latest` 断言 |
| M2-4 **AC-3 测的是不存在的工件** | `adr_pattern` **自 v1 起就在** `arch_handoff_schema.json` 的 `required` 列表（无版本限定）⇒ 原 AC-3 的「v1/v2 handoff（无 `adr_pattern`）」是构造**不存在的工件** | **采纳**：AC-3 改为三条真实回退场景 —— ① handoff **缺失** ② `adr_pattern` 为**空串** ③ `adr_pattern` 为**非法 glob**（如正则形态 `^adr-\d{4}` 混进 glob 位 ⇒ 永空） |
| M2-5 **目录写死** | `_check_adr_inventory` 写死 `project_root/"docs"/"adr"`，而 handoff 有 `adr_dir` 字段（v1 required）⇒ 把 ADR 放 `docs/adrs/` 的仓仍判 0 | **采纳**：目录来源改为「读 handoff 的 `adr_dir`，缺失时回退 `docs/adr`」 |
| M2-6 **混存仓期望值未定** | `docs/adr/` 同时有 `ADR-*.md` 与 `adr-*.md` 时「取第一个有命中的」⇒ 只数一类 | **采纳**：定案为「候选顺序 `ADR-*.md` → `adr-*.md`，取**第一个有命中**的模式」，并加一条固化用例 |
| M2-7 **slop** | ① 「文案里补『已尝试模式 A/B』」是过程性叙述冒充判据；② 「自己写候选清单 → 自己写候选清单的单测」形成闭环 | **采纳**：① 文案补充降为**辅助信息**，判别力放在「同一发现函数被两个消费者共用」的断言上；② 加一条跨消费者一致性断言（`arch_audit_check` 数到的 ADR 数 == `adr_catalog` 数到的数） |
| M2-8 **范围外残留** | `_lib/adr_catalog.py:82` 的 `root.glob("ADR-*.md")` 是同族硬编码（`adr_pattern` 只用于 ID 正则） | **采纳**：纳入本提案（与 M2-1 的单一发现函数同一件事）；若实施期发现 `_lib/adr_catalog.py` 的调用面过大，则**另案（backlog：adr-catalog-adr-pattern-single-source）**并带登记目标 |

## Why

`skills/rdd-doctor/scripts/checks/arch_audit_check.py:100`：

```python
adr_files = sorted(adr_dir.glob("ADR-*.md"))
```

而**写者**走的是 discovery（`_lib/discover-arch-artifacts.sh` 的 `discover_adr_pattern`，候选顺序 `("ADR-*.md", "adr-*.md")`），并把结果写进 handoff 的 `adr_pattern` 字段（`skills/rdd-arch/scripts/write_arch_handoff.py`）。

于是同一件事有两套口径：

- 小写命名仓（本仓 HydraForge：`docs/adr/adr-0001-*.md`，ADR 数 93）⇒ 写者写出 `adr_pattern: adr-*.md`、`adr_count: 113`；doctor 仍只 glob 大写 ⇒ **`0 ADRs found`**。
- ⚠ **2026-12-14 planner 复核（metis M2-2，重要更正）**：**门控本身是对的** —— `skills/rdd-arch/scripts/arch_done_gate.sh:45-46` 用的是 `DISCOVERED_ADR_DIR` / `DISCOVERED_ADR_PATTERN`（fallback `ADR-*.md`，由 discovery 设置）⇒ **arch-done 单门控对小写仓判得对**。错的只是 **doctor 的诊断** ⇒ 危害不是「arch-done 信号看错」，而是「**用户被一条 INFO 误导去怀疑『这个项目还没有 ADR』**」（该 INFO 的文案自己写着 `arch-done gate requires >=1 per ADR-0048 single-gate`）。⚠ 这条更正同时**收窄了本提案的作用域**：**不动 gate**（动它是越界）。

补充证据（同族但不同根因的已修项）：`fix-arch-version-consumer-drift`（2026-12-08 归档）修的是 doctor 对 handoff **版本**的接受集（1/2 → 1/2/3）；本条是**文件名模式**，未被覆盖。`fix-arch-env-check-adr-count-bug` 是 arch-env-check 侧的计数问题，同样没覆盖「小写命名」。

## What Changes

1. **单一发现函数**（`_lib` 侧新增 `discover_adr_files(project_root)`，两个消费者共用）：
   - 目录来源：优先 handoff 的 `adr_dir`（v1 required 字段）⇒ 回退 `docs/adr`；
   - 模式来源：优先 handoff 的 `adr_pattern`（v1 required 字段）⇒ 回退候选序列 **`ADR-*.md` → `adr-*.md`，取第一个有命中的**；
   - `arch_audit_check.py`（`:100` 的 glob + `:118` 的 `re.match(r"ADR-(\d{4})-")` 编号正则 + ADR 目录写死）**改为消费该函数** ⇒ 小写仓的 `adr_numbers` 与 `latest` 同时正确；
   - `_lib/adr_catalog.py:82` 的 `root.glob("ADR-*.md")` **同族硬编码**：一并接入同一函数（若实施期发现其调用面过大，则**另案（backlog：adr-catalog-adr-pattern-single-source）**并带登记目标）。
   - ⚠ **不得在 check 内另写一份候选元组** —— 那正是本批多条提案要消灭的「同一事实两份不一致副本」。
2. 计数与 INFO 文案同步：文案里的「N ADRs found」用实际模式与数量；`0` 时补一句「（已尝试模式 A / B）」作为**辅助信息**（判别力不靠它，见 AC-4）。
3. 新增单测：小写仓、大写仓、**混存仓**（大写 1 + 小写 2 ⇒ 按候选顺序取大写那一类）、handoff 缺失 / `adr_pattern` 空串 / 非法 glob 三条回退路径。

## 验收标准

- [ ] **AC-1（小写仓）** 临时项目 `docs/adr/adr-0001-x.md` + handoff `adr_pattern: adr-*.md` ⇒ finding 里的 ADR 数 = 1（不是 0），且 **`latest: ADR-0001`**（覆盖 `:118` 的编号正则盲点）。**先红后绿**。
- [ ] **AC-2（大写仓不回归）** 临时项目 `docs/adr/ADR-0001-x.md` ⇒ 行为与改动前一致（数 = 1、`latest: ADR-0001`、finding 级别不变）。
- [ ] **AC-3（回退场景，替换原「v1/v2 handoff」）** ⚠ `adr_pattern` **自 v1 起就在** schema `required` 里（原草稿的「v1/v2 无该字段」是构造不存在的工件）⇒ 改为三条**真实**回退场景各一条用例：① handoff **缺失** ⇒ 回退候选探测、不抛异常；② `adr_pattern` 为**空串** ⇒ 回退候选探测；③ `adr_pattern` 为**非法 glob**（如 `^adr-\d{4}` 正则形态）⇒ 回退候选探测（不得静默判 0）。
- [ ] **AC-4（混存仓 + 跨消费者一致性）** 临时项目 `docs/adr/` 同时含 `ADR-0001-x.md` 与 `adr-0002-y.md`、`adr-0003-z.md` ⇒ 按候选顺序取**大写那一类**，数 = 2；且 `arch_audit_check` 数到的 ADR 数 == `adr_catalog` 数到的数（**同一发现函数 ⇒ 同一口径**，这才是本提案的判别力来源；「文案里出现『已尝试模式 A/B』」不作为判据）。
- [ ] **AC-5（判别力自证）** 删掉本提案的代码改动（把 `:100` 还原为 `glob("ADR-*.md")`）⇒ AC-1 / AC-4 的小写仓用例**必须变红**。

## Capabilities

- **doctor 侧**：arch-audit 对「ADR 文件命名」的判断与写者一致（单一来源 = handoff 的 `adr_pattern`，回退 = discovery 候选）。
- **不改**：handoff schema、写入口、其它 arch-audit 检查项（theme docs 统计、handoff 版本校验）。

## Impact

- **行为面**：小写命名仓的 arch-audit INFO 从 `0 ADRs found` 变为真实计数；大写命名仓无变化。
- **风险**：`adr_pattern` 若被写成无效 glob（人为编辑），发现结果会变空 ⇒ 文案里的「已尝试模式」提示用于暴露该情形；不额外加校验（避免与本提案范围耦合）。
- **不在本提案**：`arch_done_gate.sh` 里的 `ls -d "$DIR"/ADR-*.md`（同族硬编码，见 `fix-arch-env-check-adr-count-bug` 的登记范围）、arch 写入口的 discovery（已正确）。
- **回滚**：单文件改动。
