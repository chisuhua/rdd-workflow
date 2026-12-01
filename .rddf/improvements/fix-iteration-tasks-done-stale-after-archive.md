---
优先级: P3
来源: 2026-11-30 change `fix-worktree-archive-artifact-integrity` 归档后实测 —— 归档完成的条目在 iteration.json 里仍显示 `tasks_done=0`
阶段: phase-3
分类: quality-gate
类型: fix
状态: 已落地（2026-12-01 · 归档同步对 `tasks_done`/`tasks_total` 改为「取 max」而非「已存在则不覆盖」，无变更不写盘；存量 A 类 17 条已回填 17/17，`tasks_done=0 且 total>0` 从 78 降到 61（其余 61 条磁盘也未勾选，不可回填））
主题: 归档后 iteration.json 的 tasks_done 仍是立项时的 0（"已存在则不覆盖"）⇒ 已归档条目显示 0/N（实测 382 条 archived 中 78 条同形；其中仅 13 条属本缺陷，64 条来自 2026-11-19 批量种入）
---

**优先级**: P3 | **来源**: change `fix-worktree-archive-artifact-integrity` 归档后实测 | **阶段**: phase-3 | **分类**: quality-gate | **类型**: fix

**主题**: 归档后 iteration.json 的 `tasks_done` 仍是立项时的 0 ⇒ 已归档条目显示 0/N

## metis 结论（2026-12-01 · 本轮 1 轮 · 载体=头部段）

> 本稿经 metis 审稿后**重写**了根因表述与验收标准。metis 指出的问题经本轮**逐条实测复核**后确认成立，
> 据此收敛为「双根因 + 13 条可修」的实现形态（详见下方「架构依据 · 根因实测」）。

- **根因是双重的，原稿只覆盖一个**：78 条中仅 **13 条**是「幂等保护挡掉正确值」（本稿要修的）；
  **64 条**来自 `2026-11-19T13:05` 的**批量种入**（306 条同批种入，其中 107 条 `tasks_done=0`）——
  那次种入的写入者**已不可追溯**（`iteration.json` 整树 gitignored ⇒ 无 git 历史可查）。
  ⇒ 修 `post_archive` 的幂等保护**挡不住下一个批量写入者再写 0**。
- **「幂等」有两个互斥语义**，原稿只取其一：语义 A「重复调用结果不变」vs 语义 B「已存在值不覆盖」。
  `post_archive.py:143-148` 的 docstring 明文写的是 B，而
  `openspec/specs/archive-iteration-sync/spec.md:64-73`（reconcile 的 Idempotent 场景）写的是 A 的
  **字面强形式**（`second invocation MUST NOT modify iteration.json`）⇒ 须显式裁决走哪条。
- **单调契约与 plain-replace 相冲**：`_lib/iteration/writer.py:116-127` 明文是
  「never walk a recorded count backwards（取 max）」，且被 `tests/unit/test_iteration_tasks_total.py` 钉住。
  原稿的「磁盘计数与现值不同就覆盖」是 plain-replace ⇒ 当磁盘变小（归档 `tasks.md` 变骨架且无 snapshot
  ⇒ `count_tasks` 返回 `(0,0)`）会把好值清零 ⇒ 正是 `post_archive.py:87-91` 警告过的 bug 反向复发。
- **「可观测」的通道必须钉死**：`logger.info` 全仓无 `basicConfig` ⇒ root logger 默认 WARNING ⇒ **不可见**
  （假可观测）；`sync_iteration_after_archive` 的返回值 `str` = **失败信号**
  （`_lib/archive.sh:1502-1503` 打 stderr、`archive_sync_cmd.py:101-105` 据此置退出码 1）
  ⇒ 诊断信息塞进返回值会把「成功但有信息」变成「失败」。
- **AC4 的「回填命令」指向不明**：仓内已有 3 个对账入口且**名字解析各不相同**
  （`rddf archive-sync --all` / `bash _lib/archive.sh reconcile` / `skills/reconcile-iteration.sh`）。
  其中 `skills/reconcile-iteration.sh:114-117` **把 `tasks_done` 直接赋成 `tasks_total`**（伪造 green），
  而 `reconcile` 走 `repair.py::force_mark_archived` —— 该函数**根本不碰** `tasks_done`/`tasks_total`
  ⇒ 原稿 AC4 隐含的「现成命令即回填」假设在此断裂。
- **影响面原稿高估**：`rddf status` 从**磁盘** tasks.md 计数（`status_cmd.py:101-111`，不读 iteration.json）；
  `rddf iteration` / `rddf roadmap` 对 archived 条目**只打印名字**（`render.py:101-113`、`roadmap_sprint.py:149-151`）。
  **唯一**渲染 archived `tasks_done/tasks_total` 的是 `rddf dashboard`（`renderer.py:457-478` 与 `:820-840`）。
- **同名多归档现网存在（≥6 组）**：`archive-iteration-sync`（07-21/07-28）、`auto-wave-scheduler`（07-21/07-28）、
  `add-parent-feature-param`（07-21/07-26）、`propose-quality-autohook`（07-26/07-28）、
  `add-workflow-synthesizer`（07-26/07-28）、`add-config-validation`（07-18/07-26）。
  `_find_archive_tasks_md` 用 `sorted()` 取**最早**那份，`repair._find_archive_dir` 用**未排序** `os.listdir`
  ⇒ 两个定位器可能选到不同目录 ⇒ 「总是覆盖」语义下每次同步都可能改值。
- **In Scope 的「或：补 doctor 检测项」是未收敛的二选一**（写者语义修改 vs 只读检测器 = 两个交付物）
  ⇒ 本稿收敛为**只修写者**；检测器另案。
- **`archived_partial` 不适用**：它是合法状态（`store.py::_VALID_STATUSES`、`verifier/discovery.py:30`），
  其定义就是 `done < total` ⇒ 判据必须限定 `archived`（本仓当前 382 条全为 `archived`）。
- **Out of Scope 的「不改单写约定」与现状不符**：`repair.py:127` 与 `skills/reconcile-iteration.sh` **直写**
  （无锁 / 无 schema 校验 / 非原子）⇒ 正确表述是「本 change **不新增**直写路径」。
- 已改：根因段改为双根因 + 分类实测；AC1 具象化（fixture 预置 `tasks_done=0` 且磁盘 total ≠ 记录 total）；
  新增 AC（同名多归档选择规则 / `archived_partial` 不适用 / 观测通道契约 / 覆盖规则三开关 / 文档同步）；
  AC4 改为带分母口径 + 不可回填清单；In Scope 去掉「或」分支；影响面更正为 dashboard。

## 架构依据

`_lib/iteration/post_archive.py::sync_iteration_after_archive`（`:224-231`）：

```python
counts = count_tasks_file(tasks_file) if tasks_file else None
if counts is not None:
    done, total = counts
    if "tasks_done" not in existing:      # ← 已存在则不覆盖
        fields["tasks_done"] = done
    if "tasks_total" not in existing:
        fields["tasks_total"] = total
```

代码**已经**从归档目录正确数出了 `(done, total)`（还专门优先读 `tasks.md.archived-snapshot`，
因为归档时 `tasks.md` 会被替换成骨架 —— 见 `:87-91`），但**只在字段不存在时才写入**。

条目在**立项时**就被登记（那时任务还没勾 ⇒ `tasks_done=0, tasks_total=N`）⇒ 归档时的正确计数
被这条「幂等保护」挡掉 ⇒ 归档完成后仍显示 `0/N`。

### 实测（2026-11-30 初测 / 2026-12-01 复核）

- 本 change 归档后：`.rddf/state/iteration.json` 显示 `tasks_done=0, tasks_total=5`，
  而 tasks.md 归档时 **5/5 全勾**（归档门自己读的是 tasks.md，因此门通过、记录失真）；
- 全仓规模：`status=archived` 的条目 **382 条**，其中 **78 条** `tasks_done=0` 而 `tasks_total>0`。
  ⚠️ **2026-12-01 复核后修正**：78 条**不是同一种病** —— 仅 13 条是本缺陷（磁盘有勾选），
  64 条来自 2026-11-19 批量种入（写入者已不可追溯），1 条磁盘与记录本就一致。
  详见下方「根因实测」。

### 根因实测（2026-12-01 复核 —— 原稿只覆盖了其中一个根因）

78 条按「磁盘真值 vs 记录值」分为**三类**（`count_tasks` 用仓内真源 `_lib/tasks_count.py`）：

| 类 | 条数 | 磁盘真值 | 判读 | 本 change 是否修 |
|---|---|---|---|---|
| **A** | **13** | `done > 0` | **真失真** —— 磁盘有勾选，记录却是 0 ⇒ 本缺陷的受害者 | ✅ 修 |
| **B** | 64 | 多数 `0/N` | `2026-11-19T13:05` **批量种入**所致（306 条同批种入，107 条 `done=0`）⇒ 写入者**已不可追溯**（`iteration.json` gitignored，无 git 历史） | ❌ 修不了（证据已消逝） |
| **C** | 1 | `0/N` | `add-stage-guide-e2e-cross-process-coverage` —— 归档时 tasks 本就未勾选 ⇒ **记录与磁盘一致**，不是失真 | ❌ 无需修 |

A 类逐条实测（磁盘计数 vs 记录 `tasks_done=0`）：

```
fix-worktree-archive-artifact-integrity   5/5      fix-commit-gate-generator-fake-green        9/9
fix-rddf-status-terminal-markers          30/30     fix-builder-handoff-p2-lifecycle-truth     30/30
add-deferral-registration-guard           30/30     add-commit-gate-declaration-bootstrap      25/25
fix-status-issue-list-truncation          25/25     fix-proposal-generator-output-fidelity     33/33
fix-verifier-discovery-disk-derive        30/30     improve-worktree-build-hint                20/20
fix-agents-md-worktree-commit-flow        14/15     add-skills-lib-api-doc                     21/22
fix-spec-v3-naming-sync                  17/18
```

⇒ **「78 条全量回填」不成立**：只有 **13 条**能靠「以磁盘为准」修正；B/C 两类共 65 条在磁盘上没有更准的真值。

### 副作用面（实测更正 —— 原稿高估）

| 消费者 | 是否读 `iteration.json` 的 `tasks_done` | 实测 |
|---|---|---|
| `rddf status` | ❌ 从**磁盘** tasks.md 计数 | `status_cmd.py:101-111` |
| `rddf iteration` | ❌ 对 archived **只打印名字** | `render.py:101-113` |
| `rddf roadmap` | ❌ 对 archived **只打印名字** | `roadmap_sprint.py:149-151` |
| `rddf dashboard` | ✅ **唯一**渲染点（archived top-5） | `renderer.py:457-478`、`:820-840` |
| 归档门 / 验证队列 | ❌ `discover_eligible` 只看 `status ∈ {in_worktree, completed}` + 磁盘 tasks.md | 原稿此处正确 |

⇒ **功能零影响，展示影响面 = dashboard 一行**。这是它该留在 P3 的理由。

### 既有语义契约（与本 change 的关系 —— 必须裁决而非绕过）

| 契约 | 出处 | 与「以磁盘为准覆盖」的关系 |
|---|---|---|
| 「never walk a recorded count backwards（取 max）」 | `_lib/iteration/writer.py:116-127`（P1/P2 写入者 `record_tasks_snapshot`） | **取向相反** —— writer 取 max，post_archive 若 plain-replace 则会拉平 |
| 「`tasks_done`: derived from archive tasks.md; **preserved if already set**」 | `post_archive.py:147`（docstring） | 就是本 change 要改的那句 |
| 「second invocation **MUST NOT** modify iteration.json」 | `openspec/specs/archive-iteration-sync/spec.md:64-73`（reconcile 的 Idempotent 场景） | **字面强形式** —— 覆盖语义与它相冲，须裁决 |
| 「取 max」被测试钉住 | `tests/unit/test_iteration_tasks_total.py:193-210` | 改语义会撞这条 |

**裁决建议**：**取 max 而非 plain-replace**（与 writer 对齐）——
「磁盘计数 > 现值 ⇒ 覆盖为磁盘计数；磁盘计数 ≤ 现值 ⇒ 保留现值」。
这样：① 不违反 writer 的单调契约；② 不把好值清零（骨架 `(0,0)` 场景天然不覆盖）；
③ 幂等语义 A（重复调用结果不变）**仍然成立** ⇒ 无需改 `archive-iteration-sync` 的 reconcile 场景。

### 同名多归档（现网 ≥6 组 —— 覆盖语义会让既有缺陷显形）

`_find_archive_tasks_md`（`post_archive.py:116-120`）用 `sorted(archive_dir.iterdir())` 取**最早**那份；
`repair._find_archive_dir`（`repair.py:50-70`）用**未排序** `os.listdir` ⇒ 两个定位器可能选到不同目录。
现状下该差异被「不覆盖」掩盖；改成覆盖后每次同步都可能改值。
且 `endswith(f"-{change_name}")` 会**误配**（change 名 `iteration-sync` 命中 `...-archive-iteration-sync`）。

### 影响面（更正 —— 原文把 `rddf status` 列为受害方，实测不成立）

- **功能：无**（归档门、验证队列都不读该字段）；
- **展示：有**，但**仅 `rddf dashboard` 一处**（archived top-5 渲染 `tasks_done/tasks_total`）；
  `rddf status` / `rddf iteration` / `rddf roadmap` 均**不读**该字段（原稿此处高估）。

## 范围

**In Scope**（**只修写者** —— 原稿的「或：补 doctor 检测项」分支已去掉：写者语义修改与只读检测器
是两个交付物，检测器另案）：

- **覆盖规则 = 取 max**（与 `_lib/iteration/writer.py:116-127` 的单调契约对齐），三个开关全部钉死：
  1. **磁盘计数 > 现值** ⇒ 覆盖为磁盘计数（这才是「幂等保护挡掉了正确值」的正解）；
  2. **磁盘计数 ≤ 现值** ⇒ **保留现值**（不写盘）⇒ 天然规避「归档 tasks.md 是骨架 ⇒ `(0,0)` ⇒ 把好值清零」
     这类反向复发（`post_archive.py:87-91` 警告过的形态）；
  3. **磁盘计数可解析且与现值不同**才写盘 ⇒ 「值未变 ⇒ 不写盘 / 不打日志」（否则 `rddf archive-sync --all`
     会产生 382 次无谓重写 + 382 行日志）。
- **可观测通道 = stdout 一行**（`tasks_done 0 → 5` 形态），**返回值契约不变**
  （`sync_iteration_after_archive` 仍返回 `None | str`，`str` 仍只表示失败）——
  `logger.info` 全仓无 `basicConfig` ⇒ 不可见；返回值 `str` 是失败信号 ⇒ 塞诊断进去会把「成功」变成「失败」。
  ⇒ 须钉死「新增这行不影响 `rddf archive-sync` 的退出码」。
- **统一归档目录定位**：`_find_archive_tasks_md` 与 `repair._find_archive_dir` 改为**同一套**定位规则
  （去日期前缀后**精确相等**，而非 `endswith` 误配；排序一致）—— 覆盖语义下两者不一致会造成「每次同步都可能改值」。
- **13 条 A 类存量的回填**：复用**既有** `rddf archive-sync --all`（`archive_sync_cmd.py:95-105` 已循环调
  `sync_iteration_after_archive`）⇒ **不新增第 4 个回填命令**；
  回填须输出「不可回填清单」（名字 + 原因：archive 目录缺失 / tasks 文件是骨架 / 名字解析歧义）。

**Out of Scope**：

- 不改 `tasks_done` 的**语义**（仍表示「已勾任务数」）；
- **不新增**直写 `iteration.json` 的路径（注意：既有 `repair.py:127` 与 `skills/reconcile-iteration.sh:114-117`
  **已经**在直写 —— 那是既有债，本 change 不碰也不背书「现状是干净的」）；
- 不动其它字段的幂等保护（`archived_at` / `archive_commit_sha` / `plan_path` 保持「已存在则保留」）；
- **不改** `skills/reconcile-iteration.sh` 的「`tasks_done` = `tasks_total`」伪造 green 行为（另案，且它只对
  **非** archived/archived_partial 条目生效）；
- 不改 `writer.py` 的单调契约（`record_tasks_snapshot` 照旧取 max）；
- 不修 B 类（64 条批量种入）与 C 类（1 条磁盘一致）—— 前者证据已消逝，后者本就不是失真；
- 不补 doctor 检测项（另案）。

## 关键场景

1. 归档一个 5/5 全勾的 change（记录里 `tasks_done=0`）⇒ iteration.json 显示 `5/5`（现状：`0/5`）；
2. 重复跑一次归档同步 ⇒ 值不变**且不写盘**（幂等语义 A 成立，`archive-iteration-sync` 的 reconcile 场景不需改）；
3. 磁盘上找不到该 change 的归档 tasks 文件 ⇒ 保留现值（不写 0/0）；
4. 磁盘计数**小于**现值（如归档 tasks.md 是骨架 ⇒ `(0,0)`）⇒ **保留现值**（不被清零）；
5. `status=archived_partial` 的条目 ⇒ **不适用**本规则（partial 的定义就是 `done < total`）。

## 技术约束

- 覆盖必须**可观测**：stdout 一行 `tasks_done 0 → 5`；**返回值契约不变**（`str` 仍只表示失败）；
  ⇒ 不得用 `logger.info`（全仓无 `basicConfig` ⇒ 不可见）。
- 计数来源与现有实现一致（优先 `tasks.md.archived-snapshot`）。
- **不得手改 `iteration.json`**：修复走 `rddf` CLI / store API（既有直写路径不在本 change 范围内）。
- **单调**：磁盘计数 ≤ 现值时不覆盖（与 `writer.py:116-127` 对齐）。
- 归档目录定位必须**去日期前缀后精确相等**（禁 `endswith` 误配），且两个定位器（`post_archive` / `repair`）一致。
- 变更值才写盘（未变更 ⇒ 不写盘、不打日志）。

## 验收标准

- [x] **AC1（红→绿）** fixture：`status=archived` 前置 + 记录 `tasks_done=0, tasks_total=5` + 磁盘 tasks.md **5/5**
      ⇒ 归档后记录变为 `5/5`；现状红（仍 `0/5`）。
      **断言须同时覆盖 done 与 total 两条路径**（磁盘 total 与记录 total 不同，否则看不出 total 是否被覆盖）。
- [x] **AC2（幂等）** 第二次同步 ⇒ 值不变**且不写盘**（断言文件 mtime/内容未变，不只是值不变）。
- [x] **AC3（无归档文件）** 磁盘无该 change 的归档 tasks ⇒ 保留现值（不写 0/0）。
- [x] **AC3b（骨架 / 计数变小）** 归档 tasks 文件存在但计数 ≤ 现值（含 `(0,0)` 骨架）⇒ **保留现值**，
      不被清零（单调性回归）。
- [x] **AC4（存量回填 · 带分母）** 复用 `rddf archive-sync --all` 回填 A 类 **17 条**；
      输出**不可回填清单**（名字 + 原因）；分母口径写明 = 「A 类 = 磁盘有勾选且记录为 0 的 archived 条目」
      （**不是** 78，更**不是** `tasks_done=0` 的全量 105）。
      **2026-12-01 实测修正**：立项时估算 13 条，实际回填 **17/17 全部成功** ⇒ 分母取 17。
      全量 78 条的其余 **61 条**磁盘 tasks.md 本身也未勾选（不可回填，符合预期）；
      回填后 `tasks_done=0 且 total>0` 的 archived 条目从 78 降到 61。
- [x] **AC5（同名多归档）** 同名多归档目录存在时（`archive-iteration-sync` 07-21/07-28 等 ≥6 组），
      定位规则 = 去日期前缀后精确相等 + 排序确定；且 `post_archive` 与 `repair` 两个定位器**选到同一目录**。
- [x] **AC6（`archived_partial` 不适用）** `status=archived_partial` 的条目不触发本规则。
- [x] **AC7（观测契约）** stdout 出现 `tasks_done 0 → 5` 一行；**返回值仍为 `None`**；
      `rddf archive-sync` 的退出码不受影响（仍 0）。
- [x] **AC8（文档同步）** 三处散文与实现一致：`post_archive.py` 模块头、其 docstring 的
      `preserved if already set` 一句、`_lib/schemas/iteration_schema.json` 的 description。
- [x] **AC9（门）** `./test.sh --full --regression` 全绿（或仅已登记的既有失败）；
      新测试须过**断言质量门 + 测试隔离门**（本仓 4 道本地门，非只有 pytest）。

## Capabilities

- MUST: iteration.json 里的完成度与磁盘事实一致（只允许**向前**修正，不允许清零好值）。
- MUST: 任何覆盖都有可观测记录（stdout）。
- MUST NOT: 手改 `iteration.json`（本 change 不新增直写路径）。
- MUST NOT: 把「已完成」误判为「未完成」—— `archived_partial` 不适用本规则。

## Impact

| 面 | 影响 |
|---|---|
| `_lib/iteration/post_archive.py::sync_iteration_after_archive` | 覆盖语义（取 max）+ 观测行 + 定位规则 |
| `_lib/iteration/repair.py::_find_archive_dir` | 定位规则统一（去 `endswith` 误配、排序一致） |
| `.rddf/state/iteration.json` | A 类 13 条回填（其余 65 条不回填） |
| `rddf archive-sync --all` | 复用为回填入口（不新增命令） |
| `rddf dashboard`（archived top-5） | **唯一**展示受益点 |
| `rddf status` / `rddf iteration` / `rddf roadmap` | **不读该字段 ⇒ 不受影响**（原稿此处高估） |
| 归档门 / 验证队列 | **不受影响**（不读该字段） |
| `openspec/specs/archive-iteration-sync/spec.md` | reconcile 的幂等场景**不需改**（取 max ⇒ 语义 A 仍成立） |

