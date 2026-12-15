---
优先级: P2
来源: 2026-12-14 在用 spoke 仓（HydraForge）实测 —— 该仓的归档目录用「名字在前、日期在后」（例 `wave-3-finetune-base-model-pilot-phase1-2026-09-23`），与上游假定的「日期在前」相反
  ⇒ 「已归档 ⇒ plan 出范围」这条豁免从未生效，历史 plan 每次都被报；再叠加「最近 30 天有 git 提交」把治理性编辑（只改注释里的引用）当成「plan
  可能还会被执行」
阶段: phase-4
分类: core-impl
类型: bugfix
主题: rdd-workflow
依赖: enforce-plan-tdd-5step-new（2026-08-16 归档，建了本检查）
roadmap_ref:
  project_id: 多方对称 + 回归 (P1-P3, 后续)
  phase: phase-4
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-14 · planner 批次审查通过 + 修订（recency 判据收敛为 creation 时间 / 边界门替换长度门）· metis 真审查 1 轮）"
---

**优先级**: P2 | **来源**: 2026-12-14 spoke 仓实测（归档命名是日期后缀；治理提交重置 recency） | **阶段**: phase-4 | **分类**: core-impl | **类型**: bugfix

**主题**: plan-tdd 的「已归档 ⇒ 出范围」只认日期**前缀**的归档名；recency 被治理提交重置

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 10 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M4-1 **性质跃迁（两个目标合一）** | 本稿合订了两个不同目标：① 归档豁免命中率（**纯降噪**）② recency 语义（**改变判据语义**）⇒ 草稿因此在 What Changes 里自己写出了两个互斥方案 | **采纳**：两条**拆开**——recency 语义改判据的部分单列（见 M4-2），本稿主体仍是降噪；What Changes 第 3 条收敛为**单一方案**（creation 时间），另一个候选降为 Rejected alternative |
| M4-2 **候选方案必须收敛** | 「diff 触及非注释行」需要词法分析（不可测），且草稿的 AC-3 措辞（"注释性编辑"）恰好在描述**已被自己否决**的方案 ⇒ 会诱导 builder 去实现注释检测（scope creep） | **采纳**：What Changes 第 3 条只留「**creation 时间**」；「diff 触及非注释行」写入 **Rejected alternatives**（理由：需词法分析、不可测）；AC-3 的措辞改为 min/max 判别用例，**不出现「注释性」** |
| M4-3 **命令写错 + 时间基准不一致** | 草稿写 `git log -1 --format=%at -- <plan>` 取的是**最近一次**提交（与「creation」正好相反）；且 `%at`（author）与现有代码的 `%ct`（committer）基准不同（rebase/amend 后二者不同） | **采纳**：实现定为「在现有**单趟** `git log --name-only` 的结果上按键取 **min**」（不引入第二趟 git 调用、**不切** `%at`/`%ct` 基准）；若换实现，`--diff-filter=A` 属等价路径（但要保持 `%ct`） |
| M4-4 **边界规则二义** | 草稿同时写「≥ 8 字符长度门」与「前缀边界（`stem + "-"`）」⇒ 两条规则并存时 AC-2 的用例（`bar` vs `barbaz-phase1`）实际是**靠长度门**通过的，**根本没测到边界门** | **采纳**：边界规则**二选一并写死**为 `archived == stem or archived.startswith(stem + "-")`，**移除**独立的长度门；AC-2 改为**边界门**用例（`bar-amend` vs 归档 `bar-amendments-x` ⇒ 仍报） |
| M4-5 **前缀放宽的真副作用** | `archived = _archived_change_names(...) - active`（`:182`）⇒ 前缀放宽后，若**同族另一个 change 仍 active**，plan 会被误判为历史（真实 false negative） | **采纳**：`active` **也**参与前缀比较且**优先**（active 命中 ⇒ in scope），写进 What Changes 与 AC |
| M4-6 **诊断输出不确定** | 同族多条归档都前缀命中时，`archived` 是 `set` ⇒ 取哪条不确定 | **采纳**：`sorted(archived)` 后取第一条，写进 AC |
| M4-7 **缺保守方向回归** | ① plan **未提交**（untracked）⇒ 现状 `_is_in_scope`（`:167-170`）返回 `True`（仍 in scope），改 creation 语义不得破坏它；② 非 git 仓 / git 超时 ⇒ `stamps is None` ⇒ 全 in scope（docstring `:92-95` 的承诺） | **采纳**：新增 **AC-5（保守方向不得被破坏）** 两条用例 |
| M4-8 **shallow clone / git mv** | `--depth 1` 的 clone 里 creation 与 last 相同 ⇒ recency 污染复现；`git mv` 改名 plan 时 min/creation 都取到改名那次 ⇒ 历史 plan 重新计入 scope | **采纳**：写入 design 的已知边界（**不改判据**），并写明「shallow clone 下本判据退化为现状」 |
| M4-9 **deferral 无登记目标** | Out Scope 的「plan↔change 命名契约问题，需 `rdd-planner` 侧对齐，另案」**没有登记目标** ⇒ 会被 `deferral-registration` 判 WARNING | **采纳**：改为「另案（backlog：plan↔change 命名契约对齐）」 |

## Why

`skills/rdd-doctor/scripts/checks/plan_tdd_check.py` 的 out-of-scope 判据是：

```python
if plan_file.stem in archived:      # ← 靠名字相等
    return False
...
return timestamp >= cutoff           # ← 30 天内动过就算 in scope
```

`_archived_change_names()` 用 `_ARCHIVE_DATE_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}-")` 剥日期。问题有两条：

1. **日期后缀**：spoke 仓的归档目录可以叫 `<change>-<YYYY-MM-DD>`（HydraForge 实测 `openspec/changes/archive/wave-3-finetune-base-model-pilot-phase1-2026-09-23/`）⇒ 前缀正则剥不掉 ⇒ `archived` 集合里存的是带日期全名 ⇒ 与 plan 的 stem 不相等 ⇒ 豁免不触发。
2. **名字不相等**：即使剥日期成功，计划名（`wave-3-finetune-base-model`）与 change 名（`wave-3-finetune-base-model-pilot-phase1`）也**不相等**（前者是后者的前缀）⇒ 判据依旧不命中。
3. **recency 被治理提交污染**：该 plan 最后一次 git 提交是 2026-12-13 的一次**治理**提交（只把文件里的「AGENTS.md 登记」类引用改成新落点，正文任务未动）⇒ `timestamp >= cutoff` 成立 ⇒ 一个 2026-09、change 早已归档的历史 plan 被当成「可能还会执行」。

后果：`plan-tdd` 对历史 plan 反复报警；用户能做的只有两种都不好的选择 —— 给历史 plan 硬塞 TDD 5 步标记（伪造可执行性），或删掉历史 plan（丢范围边界记录）。

## What Changes

1. 归档名归一化改为**双向剥日期**：前缀 `^\d{4}-\d{2}-\d{2}-` 与后缀 `-\d{4}-\d{2}-\d{2}$` 都处理。
2. 豁免判据从「名字相等」放宽到「**归档 change 名以 plan stem 为前缀边界**」：`archived == stem or archived.startswith(stem + "-")`（**移除**原草稿里独立的「≥ 8 字符长度门」——两条规则并存会让 AC 无法判定）；诊断输出保留「命中的是哪条归档」，且按 `sorted(archived)` 取**第一条**（确定性）。
   - ⚠ `active` **也**参与前缀比较且**优先**（active 命中 ⇒ in scope）：`archived = _archived_change_names(...) - active`（`:182`）的差集只按**全名**相减，前缀放宽后若同族另一 change 仍 active，plan 会被误判为历史。
3. **recency 以「创建提交时间」为准**（唯一方案）：plan 一旦创建，它「是否还会被执行」由 change 状态决定，不由后续润色决定 ⇒ 实现为**在现有单趟 `git log --name-only` 的结果上按键取 min**（`_git_last_commit_ts` 现在取 max，`:126-130`）；**不引入第二趟 git 调用**、**不切** `%at`/`%ct` 基准（现有代码用 `%ct`，`:99`；rebase/amend 后二者不同）。
   - **Rejected alternative**：「最近一次 diff 触及非注释行」—— 需要词法分析（不可测）且会把判据从「时间窗」变成「内容启发式」⇒ 否决。
   - ⚠ **未入库（untracked）的 plan 保持 in scope**：现状 `_is_in_scope`（`:167-170`）在 `stamps is None` 或该文件无提交时间时返回 `True` ⇒ 新判据不得把 untracked plan 误判为 out of scope。
   - ⚠ **已知边界**（写入 design，不改判据）：shallow clone（`--depth 1`）里 creation 与 last 相同 ⇒ recency 污染复现；`git mv` 改名 plan 时 min 也取到改名那次 ⇒ 历史 plan 重新计入 scope。

## 验收标准

- [ ] **AC-1（日期后缀）** 归档目录名 `<change>-2026-09-23` ⇒ 该 change 的 plan **不报**。**先红后绿**。
- [ ] **AC-2（边界门，替换原「长度门 + 边界门」并存）** plan `foo` + 归档 change `foo-phase1` ⇒ 不报；plan `bar-amend` vs 归档 `bar-amendments-x`（`bar-amend` 不是 `bar-amendments-x` 的**前缀边界**）⇒ **仍报**（防「前缀匹配过宽」）。
- [ ] **AC-3（recency 取 creation：min/max 判别，不靠措辞）** 用 `GIT_AUTHOR_DATE` / `GIT_COMMITTER_DATE` 回填构造三条：plan A（90 天前 1 笔提交）⇒ out of scope；plan B（90 天前首提交 + 1 天前再改）⇒ **仍 out of scope**（creation 语义 ⇒ 取 min，不是 max）；plan C（1 天前创建）⇒ in scope。⚠ 判据**不含**「注释性编辑」这类措辞（该措辞描述的是已被否决的候选方案）。
- [ ] **AC-4（真在用的 plan 仍报）** 未归档、近期创建的 plan 缺 5 步标记 ⇒ 仍产出一条 WARNING（本提案不放宽主判据）。
- [ ] **AC-5（保守方向不得被破坏）** ① **未入库**（untracked / 无任何提交）的 plan ⇒ **仍 in scope**（现状 `_is_in_scope` `:167-170` 即如此）；② 非 git 仓 / git 超时（`stamps is None`）⇒ **全部 in scope**（`:92-95` docstring 的承诺）。
- [ ] **AC-6（active 优先 + 确定性输出）** ① 同族另一 change **仍 active** 时，其 plan ⇒ **仍 in scope**（active 命中优先于归档前缀）；② 同族多条归档都前缀命中时，诊断输出指向 `sorted(archived)` 的**第一条**（确定性）。

## Capabilities

- **doctor 侧**：plan-tdd 的 scope 判定对两种归档命名都成立；「历史 plan」与「待执行 plan」可分辨。
- **不改**：`_STEP_MARKERS` 五个标记的定义、finding 的 severity/分类、其它 category。

## Impact

- **行为面**：spoke 仓的历史 plan 不再被报（HydraForge 实测 169 → 168）；上游自身不变。
- **风险**：前缀匹配有过度豁免的可能 ⇒ AC-2（边界判定）、AC-4（真在用的 plan 仍报）、AC-6（active 优先）作为护栏。
- **不在本提案**：plan 与 change 的命名一致性（这是 `.rddf/plans/<name>.md` ↔ `openspec/changes/<name>/` 的**契约**问题，需 `rdd-planner` 侧对齐 ⇒ 另案（backlog：plan↔change 命名契约对齐））。
- **回滚**：单文件改动。
