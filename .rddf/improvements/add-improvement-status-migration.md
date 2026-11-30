---
优先级: P2
来源: 2026-11-30 `split-missing-status-diagnostic` 收口后的追问 —— 「批量迁移脚本能不能做成可复用的 rddf 子命令，比如 doctor 的子命令」—— 一次性脚本落在 /tmp 不入库，别的仓再遇到只能重写；且「读侧发现」与「写侧修复」需要一个归属问题
阶段: phase-3
分类: cli-tooling
类型: improvement
状态: 已实施（2026-11-30 · code 本仓提交 · change `2026-11-30-add-improvement-status-migration` · spec 经 `openspec archive` 合流（新增 capability `improvement-status-migration` + 更正 `rdd-doctor-coverage-completion` 的类别计数 22 → 28））
主题: 「已交付但 状态 不对」的诊断落地为可复用入口 —— doctor 只读类别（发现）+ rddf migrate-improvement-status（修复），两者读同一份判据
---

**优先级**: P2 | **来源**: 2026-11-30 用户追问 | **阶段**: phase-3 | **分类**: cli-tooling | **类型**: improvement

## 架构依据

`split-missing-status-diagnostic`（同系列上一轮）把诊断拆成 `missing status` /
`stale status` 两类，并把本仓 269 份已交付 improvement 的 front matter 补齐了终态
`状态`。但**补齐动作本身是一次性脚本**（`/tmp/opencode/status-split/`）⇒ 不入库 ⇒
别的仓再遇到同样的问题只能重写一遍。

同时暴露一个**归属问题**：这个入口该放哪？

- `rddf doctor` 的契约是**只读**（CLI 描述「Manual read-only diagnostic」+ skill
  「Default: read-only」+ CI 会跑它）⇒ **写操作不能放进去**（CI 里跑一次 doctor 就
  改了用户仓库 = 契约破坏 + 意外写入风险）；
- 但「读侧发现」正是 doctor 的 `--category` 机制擅长的（结构化 finding / severity /
  fix_hint / `--json`），且与既有 `improvement-frontmatter-consistency` 同族。

⇒ 落成**两个入口、一份判据**：

| 入口 | 角色 | 读写 |
|---|---|---|
| `rddf doctor --category improvement-status` | 发现 | **只读** |
| `rddf migrate-improvement-status [--apply]` | 修复 | 默认**只报**，`--apply` 才写 |

## 范围

**In Scope**:

- **结构化判据**（`_lib/dashboard/__init__.py`）：新增 `StatusDiagnostic` dataclass
  （`name` / `kind` / `raw_status` / `delivered` / `source` / `date` / `message`）与
  `PendingSnapshot.status_diagnostics`；`errors` 里的字符串**逐字不变** ⇒ 既有消费者零影响。
  - `delivered` = **已归档**（`openspec/changes/archive/<date>-<name>/`）**或** 台账
    `## 已实施` 段 ⇒ 可写终态标记；
  - 台账 `## 已批准提案` 段（**已批准未实施**）⇒ `delivered=False` ⇒ **不得**写终态标记。
- **doctor category** `improvement-status`：只读面，每个诊断一条 **WARNING** finding，
  `fix_hint` 指向写侧命令；`_CHECKERS` 增一行；`skills/rdd-doctor/SKILL.md` 增表格行 +
  usage 行的 category 列表。
- **写侧命令** `rddf migrate-improvement-status`：默认只报、`--apply` 才写；终态标记
  **只取磁盘既成事实**；已有状态行**保留**（前置终态标记 + `· 原记录：<旧值>`）；
  跳过未交付条目；插入点只认**顶层** front matter 键；每份写完**复验**；`--json` 输出机读格式。
- **spec 合流**：`rdd-doctor-coverage-completion` 的「类别计数」与「CI 护送」两条
  requirement 更正（**顺带修掉既有漂移**：spec 写 22，代码早已 27）；新增 capability
  `improvement-status-migration`。

**Out of Scope**:

- **不改 doctor 的只读契约**（不引入 `--fix` 之类写开关）；doctor 永不写文件。
- **不把 `improvement-status` 接进 CI 护送**（与同族的 `improvement-frontmatter-consistency` 一致）。
- **不改 `rddf status` 的输出**（issue 墙与标题不变）；新命令是**旁路**，不是替代。
- **不动终态词表**（`已批准` / `approved` 仍**不是**终态）。

## 关键场景

1. `rddf doctor --category improvement-status` ⇒ 已交付但状态缺失/陈旧的条目各一条
   WARNING，**零写入**；终态与待办条目零 finding。
2. `rddf migrate-improvement-status`（不带 `--apply`）⇒ 只打印计划，**一个字节都不改**。
3. `--apply` ⇒ 写入终态标记，日期取自归档目录名 / 台账完成时间；已有状态行保留为
   `· 原记录：…`；未交付条目被跳过。
4. 带嵌套映射的 front matter 写后仍可 `yaml.safe_load` 成 mapping（插入点只认顶层键）。
5. 第二次 `--apply` ⇒ 「nothing to do」（幂等）。
6. 两端读到**同一组**条目（doctor 与命令都消费 `status_diagnostics`）。

## 技术约束

- **判据单一真源**：诊断的判定只在 `collect_pending()` 一处；doctor 与命令都读它。
- **doctor 永不写**；写侧独立成命令（与 `migrate-improvements` 同族）。
- **默认只读**：与 `migrate-improvements`（默认执行）相反 —— 本命令**改写项目数据**
  （不是搬目录）⇒ 写入需显式 `--apply`。
- **日期不臆造**：只取归档目录名 / 台账完成时间。
- **原值不销毁**：已有状态行前置终态标记 + `· 原记录：`（分类器只看前导标记）。
- **嵌套 front matter**：插入点只认顶层键，否则会把嵌套映射劈开 ⇒ YAML 失效 ⇒
  整份元数据丢失（2026-11-30 实测命中 2 份）。
- **写后复验**：`yaml.safe_load` + 状态回读判终态；失败即报告且不落盘。

## 验收标准

- [x] **AC1（单一判据）** doctor category 与写侧命令读到**同一组**条目；
- [x] **AC2（只读面）** doctor 类别只产生 finding，**不写任何文件**；
- [x] **AC3（默认只读）** 命令不带 `--apply` 时不改任何文件；
- [x] **AC4（标记可推导）** 日期取自归档目录名 / 台账完成时间；原值保留；未交付跳过；
- [x] **AC5（嵌套 front matter）** 写后仍可解析成 mapping；
- [x] **AC6（幂等）** 第二次 `--apply` ⇒ 「nothing to do」；
- [x] **AC7（门）** `./test.sh --gates` + `./test.sh --quick` 全绿；
      `openspec validate --all` ⇒ 0 failed；doctor SKILL.md 同步 bats 全绿。

## Capabilities

- MUST: 「已交付但 状态 不对」有一个**可复用的读侧入口**（结构化 finding、可 `--json`）。
- MUST: 修复动作有**可复用的写侧入口**，且**默认只读**。
- MUST: 读侧与写侧读**同一份判据**（发现与修复不漂移）。
- MUST: 终态标记的日期**只取磁盘既成事实**，原状态行不丢失。
- MUST NOT: 让 doctor 写文件。
- MUST NOT: 给「已批准未实施」的提案写终态标记。

## Impact

| 面 | 影响 |
|---|---|
| `_lib/dashboard/__init__.py` | `StatusDiagnostic` + `PendingSnapshot.status_diagnostics`（诊断字符串逐字不变） |
| `_lib/cli/migrate_improvement_status_cmd.py` | **新增**：写侧命令 |
| `_lib/cli/__init__.py` | 路由表 + `--help` 描述各增一行 |
| `skills/rdd-doctor/scripts/checks/improvement_status_check.py` | **新增**：只读检查 |
| `skills/rdd-doctor/scripts/doctor_main.py` / `SKILL.md` | `_CHECKERS` + 文档各增一行 |
| `openspec/specs/**` | 新 capability + 类别计数更正 |

**兼容性**：doctor 的 `--category` 取值集合扩大（新增 `improvement-status`）⇒ 任何
枚举了全部 category 的下游需同步；`rddf status` / `rddf dashboard` 的输出**不变**。
