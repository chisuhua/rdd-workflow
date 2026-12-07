---
优先级: P1
来源: 2026-09-22 objective `objective-onboard-new-skill` §10 next_sprint_candidates
  第 1 条 + 用户 2026-12-07 裁决「B2：编排 + 自动写注册清单」
阶段: phase-3
分类: infra-setup
类型: feature
状态: "✅ **已完成并归档**（2026-12-07 归档，目录 `2026-12-07-add-skill-onboarding`） · 原记录：已批准（2026-12-07 · 用户裁决 B2 · planner 立项 · metis 第 1 轮 10 阻塞项全闭合）"
主题: 流程定制层
依赖: ADR-0021, ADR-0025, ADR-0028, ADR-0051, ADR-0053
生成时间: 2026-12-07
roadmap_ref:
  project_id: 流程定制层
  phase: phase-3
last_feedback_id: feedback-20261207-001
last_feedback_at: '2026-12-07T06:25:16+00:00'
feedback_status: noted
---

# add-skill-onboarding

**优先级**: P1 | **来源**: objective `objective-onboard-new-skill`（2026-09-22）+ 用户 2026-12-07 裁决「B2」 | **阶段**: phase-3 | **分类**: infra-setup | **类型**: feature

**主题**: 流程定制层

**依赖**: ADR-0021, ADR-0025, ADR-0028, ADR-0051, ADR-0053

**objective**: objective-onboard-new-skill（done-when #1 = `skill_use("add-skill-onboarding")` 可调用）

**metis 结论**: 2026-12-07 第 1 轮（planner 固定审查者）—— 结论「需修订后可立项」，10 条阻塞项**全部已闭合**（逐条见文末「metis 审查闭合记录」）；12 条建议改中 11 条已采纳，1 条（扩写 USAGE/README/AGENTS 计数）按用户 B2 裁决**显式推迟**（另案（backlog：注册计数句全仓自动同步））。第 2 轮不新增维度。

## 架构依据

**问题陈述（2026-12-07 实测，非推测）**

新增一个 skill 需要手工登记 **7 处主清单 + 5 处派生计数**，彼此不同步、事后才发现：

| # | 位置 | 内容 | 谁会红 |
|---|------|------|--------|
| 1 | `package.json:32-59` | `skills[]` 数组（26 项，须字典序） | `tests/integration/test_rdd_boot_brief_rename.bats:71-86`（字典序守卫）、`test_skill_metadata_consistency.bats:11-62`（三方集合相等） |
| 2 | `skills/INSTALL.md:28-55` | 子技能表行（表头 L28，26 行数据行，末行 L55） | `tests/unit/test_doc_contracts.py:248-274`（表行数 == 磁盘数） |
| 3 | `skills/INSTALL.md:4/18/22/72` | 4 处计数句 | `tests/integration/test_skill_metadata_consistency.bats:99-105`（sentinel：`skills/INSTALL.md` 的 `当前\s*(\d+)\s*个`）、`test_doc_contracts.bats:67-82` |
| 4 | `USAGE.md:131` | 「26 个 per-skill 子目录」 | `test_skill_metadata_consistency.bats:99-102`（sentinel：`(\d+)\s*个 per-skill 子目录`） |
| 5 | `README.md:33` + `:416-447` | 计数句 + 目录树（漏列即失败） | `test_doc_contracts.py:438-470`（不得遗漏任何磁盘上的 skill）、`:190-198` |
| 6 | `AGENTS.md:116/163` | 「26 个子技能 symlink 完整性」/「26 SKILL.md + INSTALL.md」 | `test_doc_contracts.bats:32-51`、`test_doc_contracts.py:190-198` |
| 7 | `docs/architecture/overview.md:8` + `:81-103` | 「**26 skills**」计数句 + Sub-skills 表 | 无自动守卫（**静默漂移**） |

另有 3 处派生计数**同样会漂**但守卫不对称：`docs/architecture/skills-and-handoff.md:3`（「26 skills (19 of them `user-invocable: true`)」）、`docs/architecture/extension-points.md:7`（「the project ships 26」）、`tests/unit/test_doc_contracts.py:480-483`（`_COUNT_CLAIM_EXEMPT` 硬编码 `"26 个子技能"` / `"26 SKILL.md"` ⇒ 27 个 skill 时 `test_docs_do_not_hardcode_directory_composition_counts`（`:501-521`）**必红**）。

**`install.sh` 不需要改，但也没有「新增 skill 即刻生效」**

`install.sh:20-28` 用磁盘 glob `skills/*/SKILL.md` 推导 `SUB_SKILLS`（排除 `_lib`/`__pycache__`/`cli`），`:118-129` 逐个建全局 symlink ⇒ **新 skill 在下一次 `bash install.sh --global` 时自动进全局安装清单**。但这是**运行时**行为：新增 skill 的那一刻，`~/.agents/skills/<name>` **并不存在**，须重跑 `install.sh --global` 才物化。

⚠ **objective Go#3 的可证伪性缺口**：objective §9.2 第 3 条 Go 判据是「自动注册到全局安装清单」，而**没有任何 ritual 步骤会重跑 `install.sh --global`**；若冒烟只在 dev checkout 下靠 `RDD_WORKFLOW_SRC` 命中第 3 级 fallback，则该判据**恒绿、不可证伪**。本稿必须给 Go#3 一个**可判定的载体**（见 AC-13：`install.sh --global` 后 symlink 数 == 磁盘计数 + 目标目录确有 `SKILL.md`）。

**步骤散落三处、彼此不同步**

- `docs/architecture/extension-points.md:9-18` —— 「Adding a New Skill」8 步散文 checklist（Step 6 只说「Register in install.sh if needed」，与事实不符：install.sh 不需登记；Step 7 要求改 `overview.md` 与 `skills-and-handoff.md`，无守卫）
- `docs/change-quality-guide.md:72-82` —— 「新增 skill 注册 checklist」5 项（来自已归档提案 `add-skill-registration-checklist`，2026-08-04）；其末句自述「自动化校验覆盖了第 1、2、3 项」（= `INSTALL.md` 计数 / `INSTALL.md` 表 / `package.json`）—— **与本稿 B2 的写集完全一致**
- `skills/add-improve/` —— proposal 入口 + HARD-GATE

三处各说一部分，**没有任何一处说「完整 ritual」**；作者要自己拼出「idea → proposal → 写 SKILL.md → 登记 → 验证」这条链。

**门禁只检测、不消除**

`tests/integration/test_skill_metadata_consistency.bats`、`tests/unit/test_doc_contracts.py`、`_lib/docs_consistency.py:42-110`（`rddf doctor --category docs-consistency` → CRITICAL）都能**发现**漂移，但漂移发生在**提交前的手工步骤**里 ⇒ 作者的实际成本是「跑测试 → 红 → 找散点 → 改 → 再跑」的往返，而不是「漏了没登记」。本提案补**生成侧**，不是再加检测侧。

**没有一句话入口**

仓内**无任何代码解析 `skill_use` 字符串**（`_lib/**`/`skills/**` 里的 `skill_use(...)` 全是提示文案，如 `_lib/gate.py:376`）；它是 OpenCode 平台按「目录名 == skill 名 + 目录内含 SKILL.md」发现的原生机制。仓内的名称→目录映射助手是 `_lib/skill_root.sh:23-43`（`resolve_rdd_skill_dir`，3 级 fallback）与 `_lib/resolve_skill_name.sh:5-47`（短名模糊解析）；`rddf guide` 的推荐阶梯在 `_lib/recommender.py:126`（`scan_state`）——它只从**阶段状态**推导 `rdd-arch` / `rdd-planner` / `rdd-builder` **三个**阶段名，**不查 `package.json::skills[]`**，故新 skill 在推荐器里不可见。

**计数语义是双轨的（必须显式择一）**

- **count 侧**排除 `metadata.deprecated` 的 shim：`_lib/docs_consistency.py:42-55`（`_count_disk_skill_md`）、`tests/unit/test_doc_contracts.py:201-220`（`_count_skill_files`）
- **set 侧**（`package.json::skills[]`、`INSTALL.md` 表行）**不排除** deprecated

今日仓内 deprecated = 0 ⇒ 两值相等（26 = 26）；一旦出现 deprecated shim 就会分裂。本稿的脚本按 **canonical（排除 deprecated）** 计数（对齐 count 侧守卫），并在发现「集合侧含 deprecated 条目」时**显式报 WARN**（不静默择一）。

**不与既有件重叠**

- `skills/rdd-env-bootstrap/`（ADR-0053）只做**环境层** 4-phase（detect/diagnose/suggest/guided-fix），auto-fix 白名单仅 `ai-context-bootstrap`（`skills/rdd-env-bootstrap/scripts/diagnose.py:19-23`、`references/fix-decisions.md:7-17`）⇒ 不覆盖「注册新 skill」。
- `skills/add-improve/` + `skills/rdd-workflow-brainstorm/` 已提供「5 段 improvement 草稿 + HARD-GATE」，**复用**而不重做。

**复用的契约**

- ADR-0021（扩展点：per-skill helper 迁移）、ADR-0028（role-model：`role.boundaries`）、ADR-0025（design 阶段独立化 ⇒ openspec proposal 由 rdd-builder P0 创建，不是本提案的产物）、ADR-0051（skill description 约定 + frontmatter）、ADR-0053（rdd-env-bootstrap 编排层）、ADR-0052（install ≠ setup ≠ doctor 三层语义）
- 既有门禁：`tests/smoke.bats:42-47`（frontmatter 首行 `---`）、`tests/unit/test_skill_role_schema.py:82-86`（**只 yield 带 `role:` 的** skill ⇒ 新 skill 若写 `role:` 段即受 schema 约束）、`tests/unit/test_skill_md_hook_doc.py:5-9`（**硬编码 5 个 stage skill 路径、不做前缀发现** ⇒ 对 `add-skill-onboarding` **不适用**）、`tests/integration/test_skill_layer1_self_contained.bats:9-18`（SKILL.md 不得引用 `../docs/`）
- HARD-GATE 脚本真实路径：`skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh`（其主题来源读 `.rddf/roadmap/{phases,features}/*.md` 的 `主题:` 行，见 `:71-91`）

## 范围

- **In Scope**:
  1. 新 skill `skills/add-skill-onboarding/`（`SKILL.md` + `scripts/`）—— 6 阶段 ritual 编排入口（objective done-when #1：`skill_use("add-skill-onboarding")` 可调用）
  2. `scripts/sync_skill_manifest.py` —— **写集 = `package.json` + `skills/INSTALL.md`**（用户 2026-12-07 B2 裁决边界），按**正向白名单锚点表**（见 What Changes §2）幂等写；提供 `--check`（只读、有差异 exit 1）与 `--dry-run`（预览 diff、exit 0）
  3. `scripts/verify_onboarding.sh <name>` —— 注册完整性 + frontmatter 合规 + **first-use 冒烟**（校验命中目录确有 `SKILL.md` + 输出命中级别 1/2/3，仅命中第 3 级标 WARN）+ **动作清单**（file + 锚点 + 期望内容 + severity 分级「守卫会红 / 无守卫静默」）
  4. **必要的既有文件改动**（⚠ 原稿「0 个既有文件被改」是事实错误 —— ritual 首次真实运行必然改动下列文件）：
     - `tests/unit/test_doc_contracts.py:480-483` —— `_COUNT_CLAIM_EXEMPT` 由硬编码 `"26 个子技能"` / `"26 SKILL.md"` 改为**动态** `f"{disk} 个子技能"` / `f"{disk} SKILL.md"`（否则 27 个 skill 时该守卫必红）
     - `docs/architecture/extension-points.md:7-18` —— 8 步 checklist 改为**指向新 ritual**；`:7` 的「the project ships 26」改为指向 `package.json::skills[]` 的表述（消除该计数漂移源）
     - `docs/change-quality-guide.md:72-82` —— 5 项 checklist 改为**指向新 ritual**
  5. `tests/integration/test_add_skill_onboarding.bats` ≥ 4 例（幂等 / `--check` 检出漏登记 / `--check` **陈旧项不删** / **无副作用** / 计数全锚点 / `--dry-run` 只读）
  6. **dogfood 自举**：本提案自身即**第一次真实新增 skill** —— 自举顺序固定为「先落 skill + 脚本 → 跑 sync → 再按动作清单补人工项 → 跑全量门」，避免手工登记与脚本互相污染
  7. **端到端实测 ≥ 2 次取均值**（对齐 objective Go#2 的「平均」口径），记录载体 = change 的 `tasks.md`「实测记录」段
- **Out Scope**:
  - **不自动写 `USAGE.md` / `README.md` / `AGENTS.md` / `overview.md` / `skills-and-handoff.md` 的计数** —— 用户 2026-12-07 B2 裁决的写集是「`package.json::skills[]` + `INSTALL.md` 计数与表行」；扩到全仓散文计数会扩大自动写脚本的爆炸半径（散文句式不一、误伤面不可预判）。**另案（backlog：注册计数句全仓自动同步）**。缓解：verify 输出的**动作清单**逐条给出 file + 锚点 + 期望内容 + severity，且 AC-15 要求「端到端后全量门绿」⇒ 这些人工项被**强制且有界**（≤6 处）
  - 不生成 SKILL.md 脚手架模板（用户 2026-12-07 裁决取 B2，不取 B3「生成骨架」档）
  - 不改 `install.sh`（磁盘 glob 已自动发现，改它是无效劳动）
  - 不改 `add-improve` / `rdd-workflow-brainstorm` 的既有流程与门禁 —— 另案（backlog：brainstorm 门禁措辞漂移收敛）：`skills/add-improve/SKILL.md:97` 称主题「匹配 `.rddf/roadmap.md` Theme 列」，而 `skills/rdd-workflow-brainstorm/scripts/pre_create_brainstorm_check.sh:71-91` 实际读 `.rddf/roadmap/{phases,features}/*.md` 的 `主题:` 行；`skills/rdd-workflow-brainstorm/SKILL.md` 的 5 段（架构依据/范围/关键场景/技术约束/验收标准）与门禁的 7 段（`架构依据/范围/Why/What Changes/Acceptance/Capabilities/Impact`）不一致
  - 不新增 ADR（复用 ADR-0021/0028/0051/0053；改动是增量脚本 + 文档同步 + 一处测试豁免动态化，**不引入**新 handoff 文件 / 新 gate / 新 schema / 新状态字段 ⇒ 不构成结构性契约变更。仅当将来引入 `skills/manifest.json` 这类新注册清单契约文件并成为真源时，才需要补充一篇 ADR —— 本稿走「磁盘推导」路线，不触发该条件）
  - 不做跨仓 / Hub 侧 onboarding（ADR-0030 域）
  - 不引入新运行时依赖（纯 Python 3 标准库 + bash）

## Why

- **目标**：把「新增一个 skill」从散落三处的散文 checklist 变成**一句话入口 + 可执行 ritual**，并让「≤30 分钟」从主观感受变成可测指标。
- **真实增量在哪**：objective done-when #2（自动生成 5 段 improvement 草稿）**已由 `add-improve` 满足**；done-when #3 的「安装清单收录」**已由 `install.sh` 磁盘 glob 满足**（但如上所述，**新增那一刻不物化** ⇒ 需 ritual 显式重跑）。真正无人负责的是三段：**入口**（没有 `skill_use("add-skill-onboarding")`）、**注册清单**（7 处主清单 + 5 处派生计数，其中 2 处无守卫）、**first-use 验证**（装上了但调不到，无人测）。
- **为什么不是「再写一份文档」**：漂移已经在发生（`overview.md` / `skills-and-handoff.md` 的计数至今无自动守卫），散文清单不产生机械动作。
- **为什么不是「再加强守卫」**：守卫已在（`test_skill_metadata_consistency.bats` + `test_doc_contracts.py` + `doctor --category docs-consistency`），红了之后仍然要人找散点。**检测侧饱和、生成侧空白**。
- **为什么自动化率不是 100%**（诚实陈述）：B2 写集只覆盖 `package.json` + `INSTALL.md`（≈30% 的手工登记点）⇒ 其余散文计数由**动作清单 + 绿仓 AC** 兜底，而非自动改写。这是有意的取舍：自动改写散文的风险高于收益。

## What Changes

### 1. 新增 `skills/add-skill-onboarding/SKILL.md`（6 阶段）

| Phase | 做什么 | 复用既有件 |
|-------|--------|-------------|
| 0 命名与唯一性 | kebab-case；查磁盘 + `package.json::skills[]` 双重去重；**同名目录已存在 ⇒ 报红并中止**（不覆盖） | `extension-points.md:11` |
| 1 提案 | `skill_use("add-improve")` → `.rddf/improvements/<name>.md`（5 段 + HARD-GATE 7 段校验，脚本在 `skills/rdd-workflow-brainstorm/scripts/`） | `skills/add-improve/`、`pre_create_brainstorm_check.sh` |
| 2 attach | `rddf planner attach <name> --project-id "<主题>" --phase <phase>`；`--project-id` 的可接受值 = Phase Skeleton Theme ∪ fragment `主题:`（`_lib/planner_attach.py:136-144`），`--theme` 是可选的存储字段（`_lib/cli/planner_cmd.py:40-47`） | `_lib/planner_attach.py` |
| 3 写 SKILL.md 本体 | frontmatter：`name`/`description`/`license`/`compatibility`/`metadata.{author,version,evolved-from,user-invocable}`；**`role:` 段必填**（ADR-0028 要求每个 skill 有 role.boundaries；写了才受 `test_skill_role_schema.py:82-86` 约束）；**`user-invocable: true`**（面向用户的入口 skill）；body **不得引用 `../docs/`**（`test_skill_layer1_self_contained.bats:9-18`）⇒ 引用仓内文档用仓根相对路径文本，或放进 `scripts/` / `references/`；`rdd-*` 前缀才需 Stage 1 Hook（本 skill 非该前缀 ⇒ **不适用**） | ADR-0051、ADR-0028、`test_skill_role_schema.py`、`test_skill_layer1_self_contained.bats` |
| 4 同步注册清单 | `python3 skills/add-skill-onboarding/scripts/sync_skill_manifest.py`（默认写；`--check` 只读；`--dry-run` 预览） | 本提案新增脚本 |
| 5 验证 | `bash skills/add-skill-onboarding/scripts/verify_onboarding.sh <name>` + 按其**动作清单**补齐剩余人工项 + 重跑全局安装 | 本提案新增脚本 |

**不放** openspec proposal 的生成（per ADR-0025：那是 rdd-builder P0 的产物）；**不**自动 commit（planner 单门控，见 objective §5 反例）。

### 2. 新增 `skills/add-skill-onboarding/scripts/sync_skill_manifest.py`

**正向白名单（写集：仅 `package.json` + `skills/INSTALL.md`）**

| 目标 | 锚点 | 期望值来源 | 语义 |
|------|------|-----------|------|
| `package.json` | `"skills": [ … ]` 数组文本块 | 磁盘 canonical skill 名（字典序） | **只替换该数组文本块**，保留原缩进/键序，`ensure_ascii=False`；**禁止**整文件 `json.dump` 重排 |
| `skills/INSTALL.md:4` | `全部\s*(\d+)\s*个子技能` | canonical 计数 | 定向数字替换 |
| `skills/INSTALL.md:18` | `当前\s*(\d+)\s*个` | canonical 计数 | 定向数字替换（**守卫 sentinel 所在，漏改必红**） |
| `skills/INSTALL.md:22` | `(\d+)\s*个\s*子技能` | canonical 计数 | 定向数字替换 |
| `skills/INSTALL.md:72` | `(\d+)\s*个\s*子技能` | canonical 计数 | 定向数字替换 |
| `skills/INSTALL.md` 子技能表 | 缺行 ⇒ **追加到表尾** | 新 skill 名 + **人工中文一句话用途** | 追加行允许事后人工润色（不阻塞）；已存在的行**不改**（避免覆盖人工润色） |

- **canonical 计数** = 磁盘 `skills/*/SKILL.md` 数，**排除 `metadata.deprecated`**（对齐 `_lib/docs_consistency.py:42-55` / `tests/unit/test_doc_contracts.py:201-220`）；与 `install.sh:20-28` 的 glob「**今日等价、语义不同**」（后者不排除 deprecated）⇒ 出现 deprecated 条目时脚本**报 WARN**，不静默择一
- **替换范围限定在 `skills/INSTALL.md` 的 4 个锚点行**（逐行匹配，不做全文泛化数字替换）⇒ 误伤面为零（实测同文件 `:40` 的「4 个 phase」、`:367-368` 的「~190 个 unit 文件」均不命中 `(\d+)\s*个\s*子技能`）
- **未识别句式**（在目标文件里发现形似计数但不在白名单）⇒ 显式报 **WARN**，禁止静默跳过（下游/fork 仓可移植性）
- **陈旧项**（清单里有、磁盘已无）⇒ **只报不改**：绝不删除 `package.json` 条目（可能删掉别人正在创建的 skill）

**三态语义**

| 模式 | 行为 | 退出码 |
|------|------|--------|
| 默认（写） | 按白名单原子写（复用 `_lib/core/atomic_write.py`）→ **写后回读校验** → 失败行回显（哪一行、期望值、实际值） | 0 = 成功；非 0 = 有失败项 |
| `--check` | **同检**集合漂移（缺登记 / 陈旧项）+ 计数漂移（4 个锚点）⇒ 打印全部差异 | **有差异 ⇒ 1**；无差异 ⇒ 0；**不写盘** |
| `--dry-run` | 打印 unified diff，**不写盘** | **恒 0**（预览不是门禁） |

### 3. 新增 `skills/add-skill-onboarding/scripts/verify_onboarding.sh <name>`

- **frontmatter 校验**：首行 `---`、YAML 可解析、必填 `name`/`description`/`license`/`compatibility`/`metadata.{author,version}`、`role:` 段过 `_lib/schemas/skill_role_schema.json`、`user-invocable: true`
- **注册完整性**：`package.json::skills[]` ∋ `<name>`；`INSTALL.md` 表 ∋ `<name>`；4 个锚点 == canonical 计数
- **first-use 冒烟**：`resolve_rdd_skill_dir <name>` 命中 ⇒ **命中目录下必须确有 `SKILL.md`**（只看目录存在会被骗：`install.sh:124-127` 的 `rm -f` 对真实目录无效，`ln -sf` 会在目录**内部**建同名 symlink ⇒ 目录存在 ≠ skill 可用）；输出**命中级别**（1 本地 `.opencode/skills` / 2 全局 `~/.agents/skills` / 3 源码 `RDD_WORKFLOW_SRC`），**仅命中第 3 级 ⇒ 标 WARN**（意味「还没重装全局」）；`RDD_WORKFLOW_SRC` **仅在未设置时**设置（不覆盖用户可能指向别的 checkout 的同名变量）
- **契约测试子集**（**含 README 树守卫与计数豁免守卫**）：
  - `bats tests/integration/test_skill_metadata_consistency.bats tests/integration/test_doc_contracts.bats`
  - `python3 -m pytest tests/unit/test_doc_contracts.py -q`（README 目录树 + `_COUNT_CLAIM_EXEMPT` 守卫**只在这里**）
  - `python3 -m pytest tests/unit/test_docs_consistency.py -q`
- **动作清单**（file + 锚点 + 期望内容 + severity；severity 分「**守卫会红**」/「**无守卫静默**」两级）：

  | 文件 | 锚点 | 期望 | severity |
  |------|------|------|----------|
  | `USAGE.md:131` | `(\d+)\s*个 per-skill 子目录` | canonical 计数 | 守卫会红（`test_skill_metadata_consistency.bats:99-102` sentinel） |
  | `README.md:33` | `(\d+)\s*个子技能` | canonical 计数 | 守卫会红（`test_doc_contracts.py:190-198`） |
  | `README.md:416-447` 目录树 | 新增 `skills/<name>/` 行 | 存在 | 守卫会红（`test_doc_contracts.py:438-470`） |
  | `AGENTS.md:116` | `(\d+)\s*个子技能` | canonical 计数 | 守卫会红（`test_doc_contracts.bats:32-51`） |
  | `AGENTS.md:163` | `(\d+)\s*SKILL\.md` | canonical 计数 | 守卫会红（`test_doc_contracts.py:190-198`） |
  | `docs/architecture/overview.md:8` | `\*\*(\d+)\s*skills\*\*` | canonical 计数 | 无守卫静默 |
  | `docs/architecture/overview.md:81-103` 表 | 新增行 | 存在 | 无守卫静默 |
  | `docs/architecture/skills-and-handoff.md:3` | `ships (\d+) skills \((\d+) of them` | 两个数（skill 总数 / `user-invocable` 数） | 无守卫静默 |

  ⇒ 动作清单**按运行时取行号**（行号会漂移 ⇒ 硬编码行号不可复核）；`docs/architecture/extension-points.md:7` 的计数在本提案内已改为指向 `package.json::skills[]` 的表述 ⇒ 漂移源消除，不再入清单。

### 4. 既有文件的必要改动（3 处，见范围 In Scope 4）

- `tests/unit/test_doc_contracts.py:480-483` —— `_COUNT_CLAIM_EXEMPT` 动态化
- `docs/architecture/extension-points.md:7-18` —— 8 步 ⇒ 指向新 ritual；`:7` 计数改表述
- `docs/change-quality-guide.md:72-82` —— 5 项 checklist ⇒ 指向新 ritual

### 5. 新增 `tests/integration/test_add_skill_onboarding.bats`（≥ 4 例）

- 幂等（**hermetic**：比对 `git diff --exit-code -- package.json skills/INSTALL.md` 或前后哈希，**不用裸 `git diff`** —— 当前工作树已脏，裸 diff 恒非零）
- `--check` 检出「磁盘有、清单无」⇒ exit 1 + 指出缺失 + **不写盘**
- `--check` 检出「清单有、磁盘无」（陈旧项）⇒ exit 1 + 指出多余 + **不删除** `package.json` 条目
- **无副作用**：sync 运行后除 `package.json` + `skills/INSTALL.md` 外**无文件被修改**（含 `docs/adr/**`、`CHANGELOG.md`、`openspec/**`）
- 4 个计数锚点全部 == canonical 计数
- `--dry-run` 输出 diff 且不写盘、exit 0
- ⚠ 本仓 lint 约束：bats 内联 `python3 -c '…'` 的**载荷不得含单引号**（有 lint 强制）⇒ 用双引号或拆成独立 `.py`

## Acceptance

> 所有命令的 **cwd = 仓根**；Python 依赖按 `requirements.txt`（PyYAML / jsonschema / pytest）；静态门用 `./test.sh --gates`（含 ruff + mypy strict）。

- [ ] **AC-1** `skills/add-skill-onboarding/SKILL.md` 存在，frontmatter 合规：首行 `---`、YAML 可解析、必填字段齐、`role:` 段过 `_lib/schemas/skill_role_schema.json`、`user-invocable: true`；`tests/smoke.bats:42-47` 绿
- [ ] **AC-2** sync **幂等（hermetic）**：连续两次运行后 `git diff --exit-code -- package.json skills/INSTALL.md` 为空（或前后哈希相等）
- [ ] **AC-3** `--check` 检出「磁盘有 skill、清单未登记」⇒ exit 1 + 指出缺失项 + **未写盘**
- [ ] **AC-4** `--check` 检出「清单有条目、磁盘已无」（陈旧项）⇒ exit 1 + 指出多余项 + **未删除** `package.json` 条目
- [ ] **AC-5** `--dry-run` 输出 unified diff、**未写盘**、exit 0
- [ ] **AC-6** 默认写模式：原子写 + **写后回读校验**通过；失败时回显具体行、期望值、实际值
- [ ] **AC-7** `skills/INSTALL.md` 的 **4 个锚点全部** == canonical 计数（**含 `:18` 的「当前 N 个」** —— `test_skill_metadata_consistency.bats:99-105` 的 sentinel 命中处，漏改必红）
- [ ] **AC-8** 写入后 `package.json::skills[]` 保持**字典序**，且 `git diff -- package.json` 只落在 `skills` 数组块内（键序/缩进/其余字段零变化）
- [ ] **AC-9** **无副作用**：sync 运行后，除 `package.json` + `skills/INSTALL.md` 外**无任何文件被修改**（显式断言 `docs/adr/**`、`CHANGELOG.md`、`openspec/**`、`README.md`、`AGENTS.md` 均零 diff）
- [ ] **AC-10** `verify_onboarding.sh <name>` 对「已登记的新 skill」全绿；对「未登记的」报红并指出缺失处
- [ ] **AC-11** verify 的 **first-use 冒烟**校验命中目录下确有 `SKILL.md`；仅命中第 3 级 fallback 时输出 **WARN**（不判 PASS）
- [ ] **AC-12** verify 的**动作清单**含 `USAGE.md` / `README.md`（计数句 + 目录树）/ `AGENTS.md`（2 处）/ `overview.md`（计数句 + 表）/ `skills-and-handoff.md` 的锚点与期望值，并按「守卫会红 / 无守卫静默」分级
- [ ] **AC-13** **objective Go#3 的可判定载体**：`bash install.sh --global` 后，`~/.agents/skills/` 下 rdd-workflow 子技能 symlink 数 == canonical 计数，且 `~/.agents/skills/add-skill-onboarding/SKILL.md` 存在（可读）
- [ ] **AC-14** 必要既有改动已落：`_COUNT_CLAIM_EXEMPT` 动态化（`f"{disk} 个子技能"` / `f"{disk} SKILL.md"`）；`extension-points.md:7-18` 与 `change-quality-guide.md:72-82` 指向新 ritual；`extension-points.md:7` 不再含会漂移的 skill 计数
- [ ] **AC-15** **端到端绿仓**：走完 ritual 后 `./test.sh --gates` 绿、`./test.sh --full --regression` **无新增失败** ⇒ 动作清单里的每项要么已改、要么被证明无需改
- [ ] **AC-16** 新增 bats ≥ 4 例全绿（含幂等 / 漏登记检出 / 陈旧项不删 / 无副作用 / 4 锚点计数 / `--dry-run` 只读）；且 `bats tests/integration/test_skill_metadata_consistency.bats tests/integration/test_doc_contracts.bats`、`python3 -m pytest tests/unit/test_doc_contracts.py tests/unit/test_docs_consistency.py -q` 全绿
- [ ] **AC-17** **dogfood**：本 change 自身即一次**真实新增 skill**（走完 ritual 后仓内新增该 skill 且全量门绿），自举顺序 = 落 skill+脚本 → sync → 人工项 → 全量门
- [ ] **AC-18** **≥2 次**端到端实测取**均值** ≤ 30 分钟（对齐 objective Go#2 的「平均」口径），用时记录落在 change 的 `tasks.md`「实测记录」段（含各阶段耗时）

## Capabilities

1. **`skill_use("add-skill-onboarding")` 一句话入口** —— objective done-when #1 的实现载体；6 阶段把「新增 skill」从散落三处的散文收敛成一条有序 ritual
2. **注册清单自动同步器**（写集 `package.json::skills[]` + `INSTALL.md` 表 + 4 个计数锚点）—— 幂等、原子写、`--check` 可作 CI 零漂移判据、`--dry-run` 可预览
3. **first-use 冒烟** —— 把「skill 装上了但调不到」（目录存在但无 `SKILL.md` / `resolve_rdd_skill_dir` 不可解析 / frontmatter 不合规 / 尚未重装全局）从「用户报障」变成「Phase 5 就红或 WARN」
4. **≤30 分钟目标可测** —— ritual 每阶段用时记录在 change 的 `tasks.md`「实测记录」段，≥2 次取均值；objective 的 Go#2 从主观感受变为实测值
5. **SSOT 收敛** —— `extension-points.md`（8 步）与 `change-quality-guide.md`（5 项）改为指向新 ritual，「怎么加 skill」从此只有**一个**入口说法

## Impact

| 维度 | 影响 |
|---|---|
| **正面** | 新增 skill 的机械登记从「7 处主清单 + 5 处派生计数的手工散点 + 事后红」变为「1 条命令 + 幂等校验 + 6 项动作清单」；objective 的 3 条 done-when 全部有实现载体（Go#3 由 AC-13 变成可判定）；`overview.md` / `skills-and-handoff.md` 这类无守卫散点被收进动作清单 |
| **既有文件改动（⚠ 原稿「0 个既有文件被改」是事实错误，已更正）** | **新增** 4 个文件（`SKILL.md` + `sync_skill_manifest.py` + `verify_onboarding.sh` + 新 bats）；**改动** 3 个既有文件（`tests/unit/test_doc_contracts.py` 豁免动态化、`docs/architecture/extension-points.md`、`docs/change-quality-guide.md`）+ ritual 首次真实运行必然改动的登记点（`package.json`、`skills/INSTALL.md`，以及动作清单里的 ≤6 处散文计数/目录树） |
| **负面/风险** | ① **计数句定向替换**：只在 `skills/INSTALL.md` 的 4 个锚点行做定向替换（同文件其他数字句式不命中）⇒ 误伤面近零；但若上游改写句式，脚本会**报 WARN**而非静默跳过 ② **自动改用户工件**（`package.json`/`INSTALL.md`）：原子写 + 写后回读 + `--check`/`--dry-run` 只读 + 「无副作用」AC ③ **自动化率 ≈30%**（B2 写集边界）：其余散文计数仍需人工（≤6 处，AC-15 强制收口）—— 这是**刻意的取舍**：自动改写散文的风险高于收益 ④ **动作清单的行号会漂移** ⇒ 清单按运行时取行号，不硬编码 ⑤ **deprecated 语义双轨**：脚本按 canonical 计数，发现集合侧含 deprecated 条目时报 WARN，不静默择一 |
| **兼容性** | `install.sh` 零改动；现有 26 个 skill 的清单内容不变（仅新增时计数 26→27）；既有测试仅 1 处改动（豁免动态化，语义从「白名单」变「动态」，**更严**而非更松） |
| **依赖** | 复用 `add-improve` HARD-GATE、`rddf planner attach`、ADR-0051 frontmatter、`skill_role_schema.json`、`_lib/core/atomic_write.py`、既有契约测试；不新增运行时依赖（Python 3 标准库 + bash） |
| **边界** | 本提案**不创建** `openspec/changes/**`（那是 rdd-builder P0 的产物，per ADR-0025）；本提案**不自动 commit**（planner 单门控，per objective §5 反例） |

---

## metis 审查闭合记录（2026-12-07 · planner 固定审查者 · 第 1 轮）

**metis 结论**：需修订后可立项（10 阻塞 + 12 建议）。**本稿逐条处置如下**：

| # | metis 阻塞项 | 处置 |
|---|--------------|------|
| 1 | 计数句规则无正向白名单；`INSTALL.md:18` 的「当前 N 个」漏改（sentinel 必红） | ✅ 已闭合：架构依据 §2 改为**正向白名单表**（文件 → 锚点正则 → 期望值来源），含 `:18` 的 `当前\s*(\d+)\s*个`；写集限定 `package.json` + `skills/INSTALL.md`；「USAGE/README/AGENTS 计数一并自动改」这半条**按用户 B2 裁决显式推迟**（另案（backlog：注册计数句全仓自动同步）），改由**动作清单 + AC-15 绿仓**兜底 |
| 2 | 「0 个既有文件被改 / 既有测试零改动」事实错误；`_COUNT_CLAIM_EXEMPT` 硬编码必红 | ✅ 已闭合：Impact 增设「既有文件改动」行并逐文件列出；`_COUNT_CLAIM_EXEMPT` 动态化列入**必要的既有改动**（In Scope 4 + AC-14） |
| 3 | 契约测试子集漏 `tests/unit/test_doc_contracts.py`（README 树 + 计数豁免守卫只在这里） | ✅ 已闭合：What Changes §3 补 3 组命令；AC-16 逐组列出 |
| 4 | objective Go#3 无实现载体、不可证伪 | ✅ 已闭合：架构依据新增「`install.sh` 没有『新增即刻生效』」段；AC-13 给出可判定载体（`install.sh --global` 后 symlink 数 == 磁盘计数 + 目标目录确有 `SKILL.md`） |
| 5 | 手工同步清单须是**动作清单**（锚点 + 期望 + severity），并补 `overview.md:8` / `skills-and-handoff.md:3` / `extension-points.md:7` / README 树 / overview 表 | ✅ 已闭合：What Changes §3 给出 8 行动作清单表（含 severity 两级）；`extension-points.md:7` 的计数改为指向 `package.json::skills[]` 的表述 ⇒ 漂移源消除，故不入清单 |
| 6 | 幂等判据 `git diff --exit-code` 不 hermetic（工作树已脏） | ✅ 已闭合：AC-2 限定 pathspec `-- package.json skills/INSTALL.md`（或前后哈希）；bats 侧同款修正 |
| 7 | 缺失败路径 AC（陈旧项 / 目录已存在 / frontmatter 非法 / 无副作用） | ✅ 已闭合：AC-3 / AC-4 / AC-9 / AC-10 覆盖；What Changes §2「陈旧项只报不改」+ §1 Phase 0「同名目录 ⇒ 报红并中止」 |
| 8 | 计数真源锚点应为 `_count_disk_skill_md` / `_count_skill_files`（排除 deprecated），非 `install.sh` glob | ✅ 已闭合：架构依据新增「计数语义是双轨的」段；What Changes §2 改为 canonical（排除 deprecated）+ 与 `install.sh` glob「今日等价、语义不同」+ deprecated 时报 WARN |
| 9 | 新 skill 的 `user-invocable` 取值未定（`skills-and-handoff.md:3` 的 19→20） | ✅ 已闭合：定死 `user-invocable: true`（What Changes §1 Phase 3 + AC-1）；动作清单含该行两个数 |
| 10 | SSOT 未收敛：既论证要收敛三处、又不碰其中两处 | ✅ 已闭合：`extension-points.md:7-18` 与 `change-quality-guide.md:72-82` 改为**指向新 ritual**，列入 In Scope 4 + AC-14；Capabilities 增第 5 项「SSOT 收敛」 |

| # | metis 建议改（非阻塞） | 处置 |
|---|----------------------|------|
| 11 | 修 3 处引用（`test_skill_md_hook_doc.py` 实为硬编码 5 路径不做前缀发现；`recommender.py` 只返回 3 个阶段名；`INSTALL.md` 表 = 28-55）+ 补 `pre_create_brainstorm_check.sh` 真实路径 | ✅ 全部采纳并已自验（`INSTALL.md` 表 off-by-one 在第 1 轮就已改为 28-55） |
| 12 | Phase 3 补「SKILL.md 内不得出现 `../docs/`」 | ✅ 采纳（What Changes §1 Phase 3） |
| 13 | Phase 2 明确 `--project-id` vs `--theme` 与可接受值来源 | ✅ 采纳（What Changes §1 Phase 2） |
| 14 | `--check` 同检集合+计数；`--dry-run` 退出码；原子写 + 回读 + 回显 | ✅ 采纳（What Changes §2 三态语义表） |
| 15 | `package.json` 只替换数组文本块，禁整文件重排 | ✅ 采纳（AC-8） |
| 16 | INSTALL.md 新行追加表尾 + 描述人工中文一句话 | ✅ 采纳（What Changes §2 表末行） |
| 17 | 「≤30 分钟」改 ≥2 次均值 + 指定记录载体 | ✅ 采纳（AC-18 + Capabilities 4） |
| 18 | AC 标注 cwd + 补 `--gates` 与依赖口径 | ✅ 采纳（Acceptance 前置说明） |
| 19 | 冒烟校验命中目录含 `SKILL.md`；`RDD_WORKFLOW_SRC` 仅未设置时设；输出命中级别、仅第 3 级标 WARN | ✅ 采纳（AC-11 + What Changes §3） |
| 20 | dogfood 自举声明与顺序 | ✅ 采纳（In Scope 6 + AC-17） |
| 21 | bats 内 `python3 -c '…'` 载荷禁单引号 | ✅ 采纳（What Changes §5 末条） |
| 22 | 未识别句式显式报 WARN | ✅ 采纳（What Changes §2） |
| — | 「扩写 USAGE/README/AGENTS 计数」 | ⏸ **显式推迟**（用户 2026-12-07 B2 裁决的写集边界）—— 另案（backlog：注册计数句全仓自动同步）；缓解 = 动作清单 + AC-15 绿仓 AC |

## Feedback

### feedback-20261207-001

- **source**: rdd-builder
- **kind**: noted
- **created_at**: 2026-12-07T06:25:16+00:00
- **resolution**: open

#### Body

## 实施期发现（2026-12-07 · add-skill-onboarding P3 验证期）
Concern: `_lib/verifier/protocol.py::build_verification_context` 的 `codebase_commit` 默认取 `_current_commit(project_root)`（= HEAD），而 `skills/rdd-verifier/SKILL.md` Step 5 明文要求写**实现分支 tip**（`git rev-parse --verify --quiet openspec/<change>`）；归档门 `_lib/verifier/archive_gate.py::_resolve_anchor` 用的也是分支 tip ⇒ 若 agent 直接照抄 staged context 的值，产出的 cache 会被判 stale 并拒绝归档。
Severity: info（有文档兜底：SKILL.md 已明确要求写分支 tip，照文档做不会错；本次即照文档写 687bf280 后归档通过）
Suggested action: 让 `build_verification_context` 优先用 `resolve_implementation_commit()`（分支 tip），仅在解析不到时回落 HEAD；或在 context 里加 `codebase_commit_source` 字段并在 agent 指引里显式警告该字段可能不是锚。
Related ADR: ADR-0034 / ADR-0045
实测：`rddf rdd-verify` staged context 的 codebase_commit = bde28139（merge commit / HEAD），而分支 tip = 687bf280。
