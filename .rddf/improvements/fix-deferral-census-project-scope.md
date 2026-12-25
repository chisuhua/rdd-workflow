---
优先级: P1
priority: P1
来源: "2026-12-26 用户复核（CppTLM 会话实测）：`rdd doctor` 的 deferral-registration INFO 对 CppTLM 报 `count=132`，但 `file` 与 `fix_hint` 硬编码 rdd-workflow 仓的相对路径 `docs/audit/deferral-registration-census-2026-12-24.md` —— 该文件是 rdd-workflow 自己的 108 条清单，CppTLM 无 `docs/audit/`"
阶段: phase-3
分类: 质量门
类型: bugfix
状态: "已批准（2026-12-26 · planner 审查通过（用户批准）+ 修订（metis 1 轮全采纳 24 条：表头 6 列纠错 / 列值来源复用分类器 / 外部可粘贴命令 / 删除 CENSUS_DOC / 边界 AC 补全）· metis 真审查 1 轮）"
生成时间: 2026-12-26
主题: 流程定制层
依赖: 已归档 change `fix-deferral-registration-noise`（引入 `CENSUS_DOC` 常量与普查文档）、ADR-0037（欠账须有载体）
roadmap_ref:
  project_id: 流程定制层
  phase: phase-3
---

**主题**: 流程定制层

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-26）

| # | metis finding | 处置 |
|---|---|---|
| m-1 | 真实痛点是「count 与清单范围不一致」：指向过期清单时 count 仍对不上，未说是否做陈旧检测 | **采纳（部分）**：不做陈旧检测（Out of Scope 记理由）；但**存在清单时 hint 也带生成器名**（可重新生成），把过期风险留给读者可见 |
| m-2 | 生成命令若写 `skills/rdd-doctor/scripts/gen_deferral_census.py` 是工具仓相对路径 ⇒ 外部项目粘贴不可执行 | **采纳**：hint 给全局安装路径 `python3 ~/.agents/skills/rdd-doctor/scripts/gen_deferral_census.py --project-root .`（`--out` 缺省派生到被审计项目根下，无需日期参数）；加「外部 cwd 可跑」AC |
| m-3 | 应**删除** `CENSUS_DOC` 常量而非「不再直接使用」 | **采纳**：删常量 + 加 `skills/**`、`_lib/**` 无 `CENSUS_DOC` 残留引用断言 |
| m-4 | 未定 108 条清单是「样本」还是「生成器可复刻产物」 | **采纳**：定 108 条清单是**样本**（不重排、不改内容，Out of Scope）；生成器产格式与样本同列（6 列），不承诺逐字节复刻样本 |
| m-5 | 「表头 5 列」错：实际是 **6 列**（`\| # \| 来源文档 \| 行号 \| 短语 \| 文档终态判定 \| 建议动作 \|`）+ 前言 | **采纳**：全文改为 6 列表头 + 前言（汇总行）；「行数 == …」改为**数据行数** |
| m-6 | 「文档终态判定」/「建议动作」列值来源未定 | **采纳**：improvements 行 = `improvement 终态（{classify_improvement_status 的 label}）`（含 `已推迟`）、reviews 行 = 固定串 `reviews 面（历史审查留痕）`；`建议动作` 固定句；**复用既有分类器**不新造词表 |
| m-7 | 「按文件名日期取最新」的匹配/排序规则未定（`-batch2` / 非零填充） | **采纳**：严格正则 `^deferral-registration-census-(\d{4}-\d{2}-\d{2})\.md$`；按捕获的 ISO 日期字符串取最大；非严格名（`-full` / 无日期 / 非零填充）忽略 |
| m-8 | 无清单时 `Finding.file` 填什么未定 | **采纳**：`file="docs/audit"`（项目内相对目录路径）；AC-1 断言相对 posix、无 `..`、非绝对 |
| m-9 | `--project-root` 缺省 / `--out` 相对基准与先例不一致 | **采纳**：对齐先例 `gen_spec_residue_census.py` —— `--project-root` 缺省 `$RDDF_PROJECT_ROOT` 或 `.`；`--out` 相对路径按 `<project_root>/out` 解析；`--out` 缺省 `<root>/docs/audit/deferral-registration-census-<date>.md` |
| m-10 | 默认文件名带日期 + 要求幂等 ⇒ 测试依赖系统时钟 | **采纳**：新增 `--date YYYY-MM-DD`（缺省今天本地日期）；同 `--date` 二次运行字节一致；正文日期 = 同一 date |
| m-11 | AC-3 自相矛盾（写死 `count=108` vs 动态 `len(...)`） | **采纳**：去掉写死 108，只断言 `snippet` 含 `count={len(scan_terminal_findings(PROJECT_ROOT))}` |
| m-12 | AC-5「输出落 docs/audit ⇒ scan_project 0 条」恒真（docs/audit 从不在 SCAN_DIRS） | **采纳**：换为判别性断言 —— 生成后 `run(root)` 无新增 WARNING 且 INFO 指向新产物；生成前后 `scan_terminal_findings` 计数不变 |
| m-13 | AC-1 只锁一个字面文件名抓不住「换日期硬编码」 | **采纳**：断言 hint/file 不含**任何** `docs/audit/deferral-registration-census-` 字面路径（无清单时），也不含工具仓绝对路径 |
| m-14 | AC-8 依赖 `/workspace/main/CppTLM` 外部绝对路径，CI 不可复现 | **采纳**：AC-8 降级为**人工一次性复核**（不入 gates、不写死 132）；CI 覆盖改由 tmp 项目承担 |
| m-15 | SKILL.md 口径重复风险 | **采纳**：就地改既有 `deferral-registration` 行，不另起段 |
| m-16 | 缺「多份清单取最新」AC | **采纳**：新增 AC-4（同日/多日期/非严格名边界） |
| m-17 | 缺生成器列值正确性 AC | **采纳**：并入 AC-5（label 复用断言） |
| m-18 | 缺生成器→doctor 端到端 AC | **采纳**：新增 AC-6（默认 `--out` 生成 → `run(root)` 指向真实产物） |
| m-19 | 缺空结果 / 建父目录 / CLI 退出码 AC | **采纳**：并入 AC-7 / AC-8 |
| m-20 | 缺「拒写 SCAN_DIRS 真落盘断言（含 `..`/绝对路径绕过）」 | **采纳**：`resolve()` + `is_relative_to`；AC-8 断言文件与父目录均未创建，退出码 2 |
| m-21 | 缺「外部项目 cwd 调生成器」场景 / 全局安装下 `_lib` 解析 | **采纳**：生成器同法用 `Path(__file__).resolve()` 向上定位 repo root 注入 `sys.path`；加「cwd ≠ 项目根 ≠ 工具仓」用例（AC-8） |
| m-22 | slop：勿照搬 `gen_spec_residue_census.py` 的 `PRIOR_LEDGERS` / 围栏豁免 / PRIOR_SPECS | **采纳**：Out of Scope 明写「不复刻这些机制」 |
| m-23 | 纽约时区/并发/原子写未定 | **采纳**：不做并发原子写（Out of Scope 记入）；不做跨会话锁 |
| m-24 | 磁盘草稿与审查文本有微差 | **采纳**：以本文件（磁盘版）为准合并 |

## 架构依据

- **ADR-0037**（feedback / 欠账契约）：终态文档里的历史 deferral 是「供 planner 决定是否补载体」的欠账输入 —— 普查清单本身是**用户交付物**，落点必须可被该项目的 planner 找到。
- **已归档 change `fix-deferral-registration-noise`**（2026-12-24）：引入终态降噪 + 一条 INFO 汇总 + 普查文档 `docs/audit/deferral-registration-census-2026-12-24.md`。该文档当时只作为 **rdd-workflow 仓自身**的交付物落盘；实现把它的相对路径写成了模块常量（`deferral_registration_check.py:54`）⇒ 跨项目误指。
- **doctor 只读铁律**（`skills/rdd-doctor/SKILL.md:47`）：不修改任何 tracked / gitignored 文件（除 `--json` 的 `.rddf/state/.doctor-report.json`）⇒ 普查落盘只能走独立生成器，不能塞进 `run()`。
- **先例** `skills/rdd-doctor/scripts/gen_spec_residue_census.py`：独立的 `--out` 生成器 + doctor 只读指向 —— 本稿照此形态补 deferral 侧生成器（但**不**复刻它的 spec-residue 专属机制）。

## 范围

**In Scope**:

- `skills/rdd-doctor/scripts/checks/deferral_registration_check.py`：
  - **删除** `CENSUS_DOC` 常量（含 docstring 中把它当「the census document」的措辞）；
  - 新增按 `project_root` 解析项目内普查清单：`<project_root>/docs/audit/deferral-registration-census-*.md`，严格匹配 `^deferral-registration-census-(\d{4}-\d{2}-\d{2})\.md$`，按捕获的 ISO 日期字符串取最大；返回相对 `project_root` 的 posix 路径；
  - **找到** ⇒ `file=rel`、`fix_hint=f"历史欠账清单见 {rel}（供 planner 决定是否补载体；更新用 gen_deferral_census.py 重生成）"`；
  - **找不到** ⇒ `file="docs/audit"`、`fix_hint` 明写「本仓尚无普查清单」+ 可粘贴命令：
    `python3 ~/.agents/skills/rdd-doctor/scripts/gen_deferral_census.py --project-root .`；
  - 任何路径解析失败（不可读 / `docs/audit` 是文件 / 权限）⇒ 按「无清单」处理，不抛异常（不得变成「检查失败」WARNING）。
- 新增 `skills/rdd-doctor/scripts/gen_deferral_census.py`（独立生成器）：
  - CLI：`--project-root <root>`（缺省 `$RDDF_PROJECT_ROOT` 或 `.`）、`--out <path>`（缺省 `<root>/docs/audit/deferral-registration-census-<date>.md`；相对路径按 `root / out` 解析）、`--date YYYY-MM-DD`（缺省今日本地日期）；
  - 数据源：`_lib.deferral_registration.scan_terminal_findings(project_root)`（同一口径，不新建扫描 / 词表）；
  - 输出（与样本同形）：前言（汇总行 `共 **N** 条：improvements 终态文档 X 条 + .rddf/reviews/** 历史留痕 Y 条`）+ 6 列表头 `# | 来源文档 | 行号 | 短语 | 文档终态判定 | 建议动作` + 数据行；
    - `文档终态判定`：improvements 行 = `improvement 终态（{classify_improvement_status 的 label}）`（`_lib.dashboard.improvement_status`；覆盖 `已推迟`）；reviews 行 = `reviews 面（历史审查留痕）`；
    - `建议动作`：固定句（同样本）；
  - 排序 `(path, line, phrase)`；无时间戳；同 `--date` 二次运行字节一致；空集合也产出合法文档（0 数据行）；
  - 落盘前建父目录；`--out` 经 `resolve()` 落进 `SCAN_DIRS`（`.rddf/improvements` / `.rddf/reviews`）⇒ **拒绝**（退出码 2，不建文件也不建父目录）；
  - `_lib` 导入：同 `deferral_registration_check.py` 的向上定位 repo root（`Path(__file__).resolve()` 语义）+ `sys.path` 注入 ⇒ 任意 cwd 可运行；
  - **不复刻** `gen_spec_residue_census.py` 的 `PRIOR_LEDGERS` / `PRIOR_SPECS` / 围栏豁免段。
- 测试：`tests/unit/test_deferral_registration_check.py`（去掉字面路径断言；加按项目解析 / 未生成分支 / 只读断言）；新增 `tests/unit/test_gen_deferral_census.py`；
- `skills/rdd-doctor/SKILL.md` 既有 `deferral-registration` 行：就地补 INFO 落点口径（项目根相对路径）与生成器入口；
- 同 PR 刷新 `tests/fixtures/proposals_corpus_snapshot.json`（本 improvement 入库后语料计数变化）。

**Out of Scope**:

- 不改 `_lib/deferral_registration.py` 的扫描规则（终态词表 / 登记目标正则 / 引用判定 / `SCAN_DIRS`）；不顺手优化 `run()` 的重复扫描；
- 不让 doctor 落盘（只读铁律）；
- **不做陈旧检测**（清单存在但过期时 count 与行数仍可能不一致 —— 不做比对；hint 给重生成命令作为缓解）；
- 不改任何被审计项目（含 CppTLM）的内容 —— 其 132 条是否补载体属项目侧 planner 决策；
- 不重排 / 不改写 `docs/audit/deferral-registration-census-2026-12-24.md` 的 108 行内容（它是**样本**，不是生成器必须逐字节复刻的产物）；
- 不复刻 `gen_spec_residue_census.py` 的 `PRIOR_LEDGERS` / `PRIOR_SPECS` / 围栏豁免机制；
- 不做并发原子写（两会话同写同一 `--out` 的竞争不在本范围）。

## Why

实测（2026-12-26，本机）：

| 事实 | 证据 |
|---|---|
| 常量是硬编码相对路径，不拼 `project_root` | `deferral_registration_check.py:54` `CENSUS_DOC = "docs/audit/deferral-registration-census-2026-12-24.md"`；`:93` `file=CENSUS_DOC`；`:100` `fix_hint=f"历史欠账清单见 {CENSUS_DOC}（供 planner 决定是否补载体）"` |
| `count` 按**被审计项目**算 | `:87` `scan_terminal_findings(project_root, exemptions)`；实测 CppTLM `count=132`，rdd-workflow `count=108` |
| 该路径实际是工具仓自己的清单 | `/workspace/main/rdd-workflow/docs/audit/deferral-registration-census-2026-12-24.md` 第 10 行「共 108 条」；`/workspace/main/CppTLM/docs/audit/` 不存在 |
| doctor 从不落盘 | `run()` 无任何写操作；doctor 只读（`SKILL.md:47`）；无 deferral 侧生成器（仅 spec residue 有 `gen_spec_residue_census.py`） |
| 测试锁死错误契约 | `tests/unit/test_deferral_registration_check.py:53`（tmp_path 项目断言 `fix_hint` 含字面路径）、`:69`（只校验工具仓自身 doc） |

后果：

1. **跨项目误指**：对 CppTLM，doctor 输出 `[deferral-registration] docs/audit/deferral-registration-census-2026-12-24.md` —— 该项目下无此文件。
2. **计数与清单自相矛盾**：`count=132` 与所指文件「共 108 条」不是同一批数据 ⇒ planner 照单立项指向别项目的欠账。
3. **无生成途径**：hint 只说「见 <path>」，非 rdd-workflow 项目既无该文件也无生成手段。
4. **测试面不可见**：tmp_path 用例反而把字面路径钉死成期望 ⇒ 跨项目误指永远不会被发现。

## What Changes

### 候选方案

| 方案 | 内容 | 结论 / 理由 |
|---|---|---|
| **A（推荐）按项目根解析 + 独立生成器** | doctor 按 `project_root` 找项目内 `docs/audit/deferral-registration-census-*.md`（严格日期名取最新），存在则指向它、不存在则在 hint 给可粘贴生成命令；新增 `gen_deferral_census.py`（`--project-root` / `--out` / `--date`）；doctor 保持只读 | 推荐：修正误指、保留「欠账清单」用户交付物价值、不破坏 doctor 只读铁律 |
| B doctor `run()` 直接落盘 census | 扫描后写 `<project_root>/docs/audit/...` | 拒绝：违反 doctor 只读铁律（`SKILL.md:47`）；诊断工具不应有写副作用 |
| C 只报 count、删掉路径与文件指引 | 去掉 `CENSUS_DOC` 引用 | 拒绝：最简但丢掉既有的用户交付物（普查清单供 planner 决定补载体）；是删功能不是修正落点 |
| D 共享单文件、按项目覆盖 | 写同一路径 | 拒绝：多项目互相污染，仍跨项目 |

**推荐 A**。

### 具体动作

1. `deferral_registration_check.py`：删 `CENSUS_DOC`；项目根解析（严格正则 + ISO 日期最大 + 相对 posix 路径）；有清单/无清单两分支的 `file` 与 `fix_hint` 如上；路径异常按「无清单」处理；同步 docstring。
2. 新增 `skills/rdd-doctor/scripts/gen_deferral_census.py`：CLI / 数据源 / 6 列表与前言 / 排序幂等 / `--date` / `--out` 基准与缺省 / `SCAN_DIRS` 拒绝（`resolve()`+`is_relative_to`，退出码 2）/ 建父目录 / 空集合。
3. 测试与文档（见 In Scope）；同 PR 刷新语料快照。

## Acceptance

- [ ] **AC-1（跨项目不引用工具仓路径）**：构造 tmp_path 项目（含 terminal deferral、无 `docs/audit/`）调 `run(str(root))`：INFO 的 `file == "docs/audit"`（相对 posix、无 `..`、非绝对）；`fix_hint` **不含**任何 `docs/audit/deferral-registration-census-` 字面路径，也不含工具仓绝对路径；`fix_hint` 含 `gen_deferral_census.py` 与 `--project-root .`。
- [ ] **AC-2（项目内存在则指向自己）**：tmp_path 项目放 `docs/audit/deferral-registration-census-2026-12-24.md` ⇒ INFO 的 `file == "docs/audit/deferral-registration-census-2026-12-24.md"`、`fix_hint` 含该路径且含 `gen_deferral_census.py`。
- [ ] **AC-3（工具仓自身）**：`run(str(PROJECT_ROOT))` 的 INFO 指向 `docs/audit/deferral-registration-census-2026-12-24.md`；`snippet` 含 `count={len(scan_terminal_findings(PROJECT_ROOT))}`（**不写死 108**）。
- [ ] **AC-4（多份清单取最新 + 非严格名忽略）**：tmp 项目同时有 `...-2026-11-01.md` 与 `...-2026-12-24.md` ⇒ 指向 `2026-12-24`；另放 `...-2026-12-24-full.md` / `...-batch2.md` / `deferral-registration-census.md`（无日期）/ `...-2026-1-5.md`（非零填充）⇒ 均被忽略。
- [ ] **AC-5（生成器输出 schema + 列值）**：`python3 skills/rdd-doctor/scripts/gen_deferral_census.py --project-root <tmp> --out <out> --date 2026-12-26` 生成文档：表头为 6 列 `# | 来源文档 | 行号 | 短语 | 文档终态判定 | 建议动作`；**数据行数** == `len(scan_terminal_findings(<tmp>))`；`文档终态判定` 列 improvements 行取自 `classify_improvement_status` 的 label、reviews 行为固定串；同 `--date` 连跑两次产物字节一致；空集合（0 条）产出合法文档（0 数据行）。
- [ ] **AC-6（端到端：生成器 → doctor 指向真实产物）**：tmp 项目跑生成器（缺省 `--out`）⇒ 落点 `docs/audit/deferral-registration-census-<date>.md`；再 `run(root)` ⇒ INFO 的 `file` == 该相对路径；无新增 WARNING；生成前后 `len(scan_terminal_findings(root))` 不变。
- [ ] **AC-7（doctor 仍只读 + 路径异常容错）**：`run(str(root))` 对 tmp 项目的文件集合与内容前后不变（无 write/mkdir）；`docs/audit` 是普通文件 / 不可读目录时 `run()` 按「无清单」返回 INFO、不抛异常、不产生「检查失败」WARNING。
- [ ] **AC-8（生成器边界 + 外部 cwd）**：`--out` 指向 `.rddf/improvements/` 或 `.rddf/reviews/`（含 `../` 或绝对路径绕过写法）⇒ 退出码 2、不建文件也不建父目录；`--out` 缺省时自动建 `docs/audit/` 父目录；在 cwd ≠ 项目根 ≠ 工具仓（tmp 外部目录）下 `python3 <工具仓>/skills/rdd-doctor/scripts/gen_deferral_census.py --project-root <tmp>` 可正常 import `_lib` 并产出；`--project-root` 缺省读 `$RDDF_PROJECT_ROOT`（未设则 `.`）。
- [ ] **AC-9（残留清零 + 既有测试适配 + 语料快照 + 门禁）**：`skills/**/*.py` 与 `_lib/**/*.py` 无 `CENSUS_DOC` 引用（grep 断言）；`tests/unit/test_deferral_registration_check.py` 的字面路径断言改为按项目解析断言；同 PR 刷新 `tests/fixtures/proposals_corpus_snapshot.json`；`./test.sh --gates` 与 `python3 -m pytest tests/unit/test_deferral_registration_check.py tests/unit/test_deferral_registration_rules.py tests/unit/test_gen_deferral_census.py -q` 全绿。
- [ ] **AC-10（真实跨仓人工复核，非 CI）**：一次性人工跑 `run('/workspace/main/CppTLM')`：count 与 `len(scan_terminal_findings('/workspace/main/CppTLM'))` 一致；输出中不出现 rdd-workflow 的路径/清单；`git -C /workspace/main/CppTLM status --porcelain` 不变。**不入 gates、不写死 132**。

## Capabilities

- **MUST**：被审计项目的 deferral-registration INFO 只引用**该项目根下**的普查清单（相对路径）；清单不存在时给出可粘贴的生成命令，不指向别的项目。
- **MUST**：doctor 的 `run()` 保持只读（不落盘）；普查生成是独立生成器入口，且拒绝写入 `SCAN_DIRS`。
- **MUST NOT**：不新建 deferral 扫描 / 终态词表第二份（复用 `_lib.deferral_registration` 与既有分类器）；不改被审计项目（含 CppTLM）的内容。

## Impact

- **触及**：`skills/rdd-doctor/scripts/checks/deferral_registration_check.py`、新增 `skills/rdd-doctor/scripts/gen_deferral_census.py`、`skills/rdd-doctor/SKILL.md`（既有行）、`tests/unit/test_deferral_registration_check.py`、新增 `tests/unit/test_gen_deferral_census.py`、`tests/fixtures/proposals_corpus_snapshot.json`（刷新）。
- **风险**：低 —— 只改一条 INFO 的 `file`/`fix_hint` 文案与新增独立生成器；WARNING 判定（活跃文档面）零变化；扫描规则零变化。
- **回滚**：revert 上述文件即可；不影响 rdd-workflow 既有的 108 条普查文档。
- **关联**：`.rddf/improvements/fix-deferral-registration-noise.md`（已归档）、`.rddf/improvements/add-deferral-registration-guard.md`（已归档）、`docs/audit/deferral-registration-census-2026-12-24.md`。
