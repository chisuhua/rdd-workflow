---
优先级: P1
priority: P1
来源: "2026-12-28 CppTLM spoke 设施可达性审查（.rddf/reviews/rdd-workflow-feasibility-review-2026-12-28.md §2.2）实测：该仓 .gitignore:64 忽略 openspec/changes/archive/，而 CEP 契约测试读归档件作判据 ⇒ worktree 必然假红（C3/C4 两次人工复制 102 个目录才复跑通过）"
阶段: phase-4
分类: quality-gate
类型: feature
状态: "✅ **已完成并归档**（2026-12-28 归档） · 原记录：已批准（2026-12-28 · planner 审查通过 + 修订（metis 1 轮 P0/P1 全采纳，AC 8→14）· metis 真审查 1 轮）"
生成时间: 2026-12-28
主题: 多方对称与回归
依赖: 无
roadmap_ref:
  project_id: 多方对称与回归
  phase: phase-4
---

# add-worktree-context-parity-check

**主题**: 多方对称与回归
**副题**: worktree 建立时按声明式清单携带「被 gitignore 但被仓内判据依赖」的子树，并可机判上下文缺失

**delta**: added worktree-context-parity
**语义要求**: worktree SHALL 按声明式清单携带上下文子树 | 项目配置 `.rddf/project.yaml` 的 `git.context_paths`（相对路径列表）SHALL 能声明「被 gitignore 但被仓内判据依赖」的子树；worktree 建立时 SHALL 按清单把该子树从主仓复制进 worktree，语义为**只补缺失**（目标已存在且内容不同 ⇒ 不覆盖并告警；永不删除） | 声明的上下文子树出现在新 worktree | 项目配置声明了 `git.context_paths` 子树，且从主仓新建一个 worktree | worktree 内该子树存在，常规文件（regular file）集合与主仓逐路径一致 ;; worktree 上下文缺失 SHALL 可检出 | worktree 建立后 SHALL 比对主仓与 worktree 在清单子树上的常规文件集合；缺失 SHALL 在 stderr 报出相对项目根的路径，独立检查入口 SHALL 以非零退出码标出 | 上下文文件被删后被检出 | worktree 内一个上下文文件被删除，且上下文 parity 检查运行 | 检查报出该文件的相对路径且退出码非零 ;; 未声明上下文子树时行为 SHALL 与现状逐字一致 | 未配置 `git.context_paths`（未设或空列表）时 SHALL 既不复制子树也不产出上下文相关报告 | 未声明时零影响 | 项目未配置上下文清单，且 worktree 流程运行 | 无上下文复制发生，且无上下文相关报告 ;; doctor SHALL 识别 openspec 下的子路径排除形态 | `rddf doctor --category gitignore` SHALL 识别 `openspec/<子路径>` 形式的排除条目并落入 3×3 真值表判定：tracked=false 且已有 `openspec/` 或 `openspec/changes/` 合法形态时子路径条目不再额外告警；tracked=false 且仅有子路径排除时 SHALL 报 WARNING 具名 `.gitignore`（子路径排除不满足硬防护契约）；tracked 为 true 或未设且仅有子路径排除时 SHALL 报反向不一致 WARNING 具名 `.gitignore`（不得静默） | 子路径排除被识别 | `.gitignore` 含 `openspec/changes/archive/` 且 `git.openspec_tracked` 未设，`rddf doctor --category gitignore` 运行 | 有一条 WARNING 具名 `.gitignore` 并指出该子路径排除与 tracked 设定不一致

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-28）

| # | metis finding | 处置 |
|---|---|---|
| M-1 **P0** AC-5「要么合法、要么反向不一致，二者择一」不可机判；盲区适用范围被写松（`tracked=false` 不是盲区） | **采纳**：给出完整真值表（见 语义要求 第 4 条 + AC-5）：tracked=false + 合法形态 + 子路径 ⇒ 不额外告警（本仓 `openspec/schemas/` 零噪音）；tracked=false + 仅子路径 ⇒ WARNING；tracked=true/未设 + 仅子路径 ⇒ 反向不一致 WARNING；均具名 `.gitignore` |
| M-2 **P0**「`openspec/` 下任意子路径」过拟合（本仓 `openspec/schemas/` 会假报） | **采纳**：子路径仅在「没有合法形态兜底」时告警；本仓形态（tracked=false + `openspec/changes/` + `openspec/schemas/`）断言无新 WARNING |
| M-3 **P0**「只增不删」误述；与 `worktree-archive-artifact-integrity` 的「只覆盖不删除」不同义；不得写入共享 `artifact_baseline` | **采纳**：改写为「只补缺失；已存在且内容不同 ⇒ 不覆盖 + stderr 告警；永不删除」；显式声明与 archive 语义不同且不写 `artifact_baseline`（AC-7） |
| M-4 **P0** parity 落点未定；`_p2_prereq_check` 只在主路径调用（降级路径没有） | **采纳**：carry + parity 统一挂 `_carry_artifacts`（主路径与降级路径两处建树都调用它）内的单一 helper `_carry_worktree_context`；去掉「`_p2_prereq_check` 增报项」；输出全走 stderr；独立可调用入口 `python3 -m _lib.worktree_context_parity`（AC-10/AC-11） |
| M-5 **P0** AC 缺硬断言：symlink 政策 / 空目录 / 路径校验（不存在、绝对、`..`、自引用）/ 基准时刻 / 配置读取口径 / schema 同步 / 两条路径都测 / P2 重跑 / AC-2 负前置 / AC-4 可复跑机制 | **采纳**：AC-8（路径无效 6 类）、AC-9（`git.context_paths` + `config_schema.json` 同步）、AC-12（仅 regular files，symlink 不进 carry/parity、空目录不算差异）、AC-13（P2 重跑不覆盖不重复）、AC-2（负前置：stderr 无上下文字样）、AC-4（`RDDF_CONTEXT_CARRY=0` 跳过 carry ⇒ AC-1 变红）、AC-10（两路径经 `_carry_artifacts` 单一入口） |
| M-6 **P0** 配置面候选混层（`.arch-handoff.json` 是 stage 状态文件）；`.git.additionalProperties:false` 需同步 schema | **采纳**：配置落点定为 `.rddf/project.yaml` 的 `git.context_paths`（list[str]）；删掉 `.arch-handoff.json` 候选；AC-9 含 schema 更新与校验 |
| M-7 **P1** carry 打「只增不删」与 archive 语义须一致是错的 | **采纳**：Impact 改为显式区分（方向相反、语义不同：本条「只补缺失/不覆盖/不删」；archive「只覆盖不删除」），不写共享 `artifact_baseline` |
| M-8 **P1**「未声明清单时 doctor 对 subpath 的 gitignore finding」与「未声明时零影响」边界 | **采纳**：范围/语义要求写清 doctor 子路径 finding 属**形态检查**（只在 `.gitignore` 有子路径排除时出现，与是否声明 `context_paths` 无关）；AC-2 的「零影响」限定 worktree 流程输出 |
| M-9 **P1** 设计待裁决点②（file-set vs sha256）悬空 ⇒ AC 口径不落地；④「按 phase/change 条件生效」无证据 | **采纳**：parity 口径钉为「常规文件集合比对（存在性）」，内容差异由 carry 的「已存在且不同 ⇒ 跳过+告警」覆盖；删掉裁决点④；剩余待裁决点全部给默认（见 What Changes 末） |
| M-10 **P1** 性能（610 文件量级）、基准漂移、内容冲突、`context_paths` 视为只读、归档写路径重叠 | **采纳**：Impact 写明「`context_paths` 在 worktree 内视为只读」假设；parity 基准 = 运行时主仓（carry 后即时比对）；文件集合比对 O(files)；归档写路径重叠的后果写入 Impact（不自动同步回主仓） |
| M-11 **P2** `env_checks.sh::_check_gitignore` 与 `gitignore_check.py` 是两处重复逻辑 | **采纳**：本次只改 doctor（`gitignore_check.py`）；bash 侧 `_check_gitignore` 保持现状，登记 `另案（backlog：env-checks-gitignore-subpath-parity）`；AC-6 断言既有 bats 绿 |
| M-12 **P2** delta 归属（新 capability vs `gitignore-hard-protection` modify） | **采纳**：`**delta**` 为 `added worktree-context-parity`（`**delta**` 头行只读第一条）；doctor 子路径要求作为本 capability 新 Requirement，不改 `gitignore-hard-protection` 既有 Requirement/Scenario（其两合法形态与 4 场景不变，AC-6） |
| M-13 **P1/P2** 缺混合态（tracked/ignored 两侧来源）、`.gitignore` 形态（带 `*`、注释、取反、CRLF）、混合仓、并发假设 | **采纳**：混合态由「只补缺失」自然覆盖（已 tracked 文件已在 worktree；ignored 缺失文件被 carry）；`.gitignore` 匹配沿用现有行级正则语义（AC-5 夹具覆盖带尾斜杠与 CRLF 行）；并发沿用既有「单进程假设、无锁」注释；写入 Impact |

## 架构依据

**通用失效形态（与具体仓无关）**：worktree 由 `git worktree add` 从 HEAD 建立 ⇒ **被 gitignore 的子树不进 worktree**。
若仓内判据（测试 / 闸）读取这类子树 ⇒ worktree 内**必然假红** ⇒ 「无新增失败」类验收判据不可判定 ⇒ 真实回归被环境噪声淹没。

**现有设施的覆盖边界（三处相邻但都差一点）**：

| 位置 | 覆盖 | 缺口 |
|---|---|---|
| `skills/rdd-builder/scripts/phase2_execute.sh::_carry_artifacts`（`:174-185`） | 只 carry `openspec/changes/$CHANGE_NAME` + `.rddf/plans/$CHANGE_NAME.md` | **不含**「被 gitignore 的上下文子树」（历史归档树等） |
| `_lib/archive.sh` + capability `worktree-archive-artifact-integrity`（2026-11-30 归档） | 归档前把**当前 change** 的 artifacts 从 worktree 同步回主仓（sha256 基线 + fail-closed） | 同上；且方向相反（worktree → 主仓） |
| `phase2_execute.sh::_p2_prereq_check`（`:196+`） | 报「主仓有未提交 tracked 改动」「HEAD 领先基线」 | 用 `--untracked-files=no` ⇒ **故意不看 untracked/ignored** ⇒ 查不到上下文缺失 |
| `skills/rdd-doctor/scripts/checks/gitignore_check.py`（`:22-24`） | 识别 `^\s*openspec/\s*$` 与 `^\s*openspec/changes/?\s*$` | **不识别子路径排除**（`openspec/changes/archive/`）；且 `git.openspec_tracked` 未设时 `tracked=None` ⇒ 该形态落在「合法」与「反向不一致」两分支之间的**盲区** |

**实测（2026-12-28，CppTLM spoke）**：`.gitignore:64` = `openspec/changes/archive/`；
`git ls-files openspec/changes/archive` = 610 个 tracked 文件，磁盘 `ls openspec/changes/archive` = 231 个目录
⇒ **混合态**（部分入库、部分整体被忽略）⇒ 新 worktree 必然缺目录 ⇒ 读归档件的 CEP 契约测试假红。
该仓连续两次（C3 / C4）靠「人工从主仓 `cp -rn` 复制归档目录」才把基线复跑到绿。

**为什么这不是「那个仓的特殊问题」**：任何一个 spoke 只要出现「gitignore 掉一棵仓内判据依赖的树 + 用 worktree 模式做 change」，
就会命中同一形态。仓内已存在 `worktree-context-persistence` capability，但它管的是**agent 的 cd 纪律**（Requirement 1 已退役），
**不涉及 ignored 子树的携带** ⇒ 无既有 capability 覆盖本条。

## 范围

- **In Scope**：
  1. **声明式上下文清单**：`.rddf/project.yaml` 的 `git.context_paths`（相对路径列表，如 `- openspec/changes/archive`）；`_lib/schemas/config_schema.json` 的 `git.properties` 增 `context_paths`（array of string，允许 `additionalProperties: false` 下合法通过）。
  2. **新模块 `_lib/worktree_context_parity.py`**（单一真源，可独立调用）：
     - `read_context_paths(project_root)`：读 `.rddf/project.yaml` 的 `git.context_paths`；
     - `validate_context_paths(project_root, paths)`：拒绝空项 / 绝对路径 / 含 `..` / `.` / 位于 `.rddf/wt` 下 / 主仓不存在 / 非目录；
     - `carry_context_paths(main_root, worktree_root, paths)`：**只补缺失**（目标缺失 ⇒ 复制；目标已存在且内容不同 ⇒ 不覆盖、记入 skipped；永不删除；只处理常规文件，跳过 symlink、不建空目录）；
     - `missing_context_files(main_root, worktree_root, paths)`：常规文件集合比对，返回相对项目根的缺失路径列表；
     - CLI：`carry --main A --worktree B`（打印无效项/跳过项到 stderr）与 `check --main A --worktree B`（缺失则打印路径、exit 1；齐备 exit 0）。
  3. **carry 接线**：`phase2_execute.sh` 的 `_carry_artifacts` 内增单一 helper `_carry_worktree_context`（调上面模块的 carry + parity；输出全走 stderr；`RDDF_CONTEXT_CARRY=0` 仅测试用开关跳过 carry）。主路径与 lightweight→worktree 降级路径都经 `_carry_artifacts` ⇒ 两路径同覆盖。**不再**在 `_p2_prereq_check` 增项。
  4. **doctor 侧**：`gitignore_check.py` 识别 `openspec/<子路径>` 排除条目并按 3×3 真值表判定（见 语义要求 第 4 条）：tracked=false + 合法形态（`openspec/` / `openspec/changes/`）存在 ⇒ 子路径条目不再额外告警（本仓形态零噪音）；tracked=false + 仅子路径 ⇒ WARNING 具名 `.gitignore`（子路径排除不满足硬防护契约，并提及 `git.context_paths`）；tracked=true/未设 + 仅子路径 ⇒ 反向不一致 WARNING 具名 `.gitignore`；tracked=true/未设 + 无 openspec 排除 ⇒ 仍静默；tracked=false + 无排除 ⇒ 既有 WARNING 不变。
  5. **文档**：`skills/rdd-builder/SKILL.md` worktree 段 + `USAGE.md`（若存在）补 `git.context_paths` 与 parity 说明；`skills/rdd-doctor/SKILL.md` 的 `gitignore` 段补子路径形态。
  6. **测试**：pytest（`_lib/worktree_context_parity.py` 的 carry/parity/validate/CLI）+ bats（`phase2_execute.sh` 上下文携带端到端、`RDDF_CONTEXT_CARRY=0` 判别力、P2 重跑、doctor 真值表夹具）。
- **Out of Scope**：
  - ⛔ 不替任何使用方仓决定「跟踪 vs 同步」的取舍（属使用方仓决策）。
  - ⛔ 不改 archive 已有的同步机制与「worktree 副本为权威」规则（`worktree-archive-artifact-integrity` 的既有契约不动）；**不写**共享 `artifact_baseline`。
  - ⛔ 不改 `_lib/env_checks.sh::_check_gitignore`（bash 侧保持现状）—— 登记 `另案（backlog：env-checks-gitignore-subpath-parity）`。
  - ⛔ 不改 `gitignore-hard-protection` capability 既有 Requirement 与 Scenario 文本（其两合法形态与 4 场景不变；doctor 子路径判定由本 capability 新 Requirement 承接）。
  - ⛔ 不做「清单内容自动推导」（哪棵子树被判据依赖 ⇒ 静态不可判定 ⇒ 由仓显式声明）。
  - ⛔ 不做内容级（sha256）parity（口径 = 文件集合比对；内容冲突由 carry 的「已存在且不同 ⇒ 跳过 + 告警」覆盖）。
  - ⛔ 不做并发加锁（沿用既有「单进程假设、无锁」注释）。

## 关键场景

- GIVEN 项目配置 `git.context_paths: [openspec/changes/archive]`（被 gitignore 但被判据依赖）
  WHEN 从主仓新建 worktree（`_carry_artifacts` 经 `_carry_worktree_context`）
  THEN worktree 内该子树出现，常规文件集合与主仓逐路径一致
- GIVEN 项目未配置 `git.context_paths`
  WHEN 新建 worktree
  THEN 不发生上下文复制、stdout/stderr 无上下文相关输出（现状逐字不变）
- GIVEN worktree 内一个上下文文件被删除
  WHEN 运行 `python3 -m _lib.worktree_context_parity check --main <main> --worktree <wt>`
  THEN 输出含该文件相对项目根的路径且 exit 1
- GIVEN worktree 内已存在与主仓内容不同的上下文文件
  WHEN 运行 carry
  THEN 该文件保持 worktree 版本不被覆盖，stderr 具名告警；主仓有 worktree 无的文件被补齐；无任何文件被删除
- GIVEN `.gitignore` 含 `openspec/changes/archive/` 且 `git.openspec_tracked` 未设
  WHEN 运行 `rddf doctor --category gitignore`
  THEN 1 条 WARNING 具名 `.gitignore`（反向不一致）
- GIVEN `.gitignore` 含 `openspec/changes/` 与 `openspec/schemas/` 且 `git.openspec_tracked: false`（本仓形态）
  WHEN 运行 `rddf doctor --category gitignore`
  THEN 无 WARNING（既有合法形态 + 子路径不额外告警）

## Why

**不做的代价**：每个 worktree-mode change 都要先「人肉识别并剔除假红」⇒ 验收判据「无新增失败」不可机判 ⇒
真实回归可能混在环境噪声里被放过（这比假红本身更危险）；同时每个仓都在自己造轮子（人工 rsync 脚本），
轮子之间不共享语义、也不被任何门禁覆盖。

**为什么必须是通用件**：判据「某棵被忽略的子树被仓内测试读取」在**任何**仓都成立，且**只有工具能查**
（人工要逐仓复现）。⇒ 通用件应提供「声明 + 携带 + 检出」三件套，使用方仓只写一行声明。

**为什么不是 P0**：失效后果是「验证噪声 + 人工成本」，不是「静默放行真回归」——后者要等 parity 检出落地后才成立。

## What Changes

1. **配置面**：`.rddf/project.yaml` 的 `git.context_paths`（list[str]）+ `config_schema.json` 同步；清单为空/未设 ⇒ 行为与现状逐字一致（不调 carry、无输出）。
2. **新模块** `_lib/worktree_context_parity.py`：`read_context_paths` / `validate_context_paths` / `carry_context_paths` / `missing_context_files` + CLI `carry` / `check`。
3. **carry + parity 接线**：`_carry_artifacts` 内单一 helper `_carry_worktree_context`（主路径与降级路径共用），输出 stderr；`RDDF_CONTEXT_CARRY=0` 仅测试用开关。
4. **doctor 侧**：`gitignore_check.py` 子路径排除识别 + 3×3 真值表（见范围 4）。
5. **文档**：`skills/rdd-builder/SKILL.md` worktree 段 + `USAGE.md` + `skills/rdd-doctor/SKILL.md` gitignore 段。
6. **测试**：pytest + bats（含 `RDDF_CONTEXT_CARRY=0` 判别力用例、P2 重跑用例、doctor 真值表夹具）。

**已定默认（原设计待裁决点，现由 planner 钉死）**：
① 清单粒度 = 子树根（目录相对路径，禁 `.`/绝对/`..`/`.rddf/wt` 下）；
② parity 强度 = **常规文件集合比对**（存在性；内容差异由 carry 的跳过+告警覆盖）；
③ 缺失处置 = **WARNING 报告不阻断 P2**（与 `_p2_prereq_check` 「只报告」纪律一致；独立 CLI `check` 用 exit 1 供机判）；
④ 触发条件一律（worktree 模式内）；无按 phase/change 条件（删掉原裁决点④）。

## Acceptance

- [ ] **AC-1**：配置 `git.context_paths` 声明一个被 ignore 的子树后，从主仓新建的 worktree 内该子树存在，其**常规文件相对路径集合**与主仓一致（逐路径比对）。
- [ ] **AC-2**：未配置 `git.context_paths`（未设或空列表）时，worktree 流程**不产生**任何上下文复制与上下文相关输出（负前置：stdout/stderr 不含 `上下文` / `context` 字样；现状逐字不变）。
- [ ] **AC-3**：parity 可检出可复现 —— 人为删除 worktree 内一个上下文文件后运行 `python3 -m _lib.worktree_context_parity check --main <main> --worktree <wt>`，输出含该文件相对项目根的路径且 exit 1；齐备时 exit 0。
- [ ] **AC-4**：**判别力**：`RDDF_CONTEXT_CARRY=0`（仅测试用开关）跳过 carry 后，AC-1 的用例变红；默认（未设）开启。
- [ ] **AC-5**：doctor `gitignore` 真值表 —— `.gitignore` 含 `openspec/changes/archive/` 且 `tracked` 未设 ⇒ 至少 1 条 WARNING 具名 `.gitignore`；`tracked=false` + 仅子路径 ⇒ WARNING 具名 `.gitignore`（提及 `git.context_paths`）；`tracked=false` + `openspec/changes/` 与 `openspec/schemas/` 并存 ⇒ 无 WARNING；`tracked=true/未设` + 无 openspec 排除 ⇒ `[]`；`tracked=false` + 无排除 ⇒ 既有 WARNING 不变。
- [ ] **AC-6**：既有 `worktree-archive-artifact-integrity`、`gitignore-hard-protection` 相关用例与 `tests/integration/test_phase2_carry_artifacts.bats` 全绿（`_check_gitignore` bash 侧逐字不变）。
- [ ] **AC-7**：carry 语义 =「只补缺失、不覆盖、不删除」—— worktree 内已存在且内容不同的上下文文件保持原内容并 stderr 具名告警；主仓有、worktree 无的被补齐；carry 不删除任何文件（含仅 worktree 有的文件）；不写共享 `artifact_baseline`。
- [ ] **AC-8**：清单项无效 ⇒ 不 abort 且不静默 —— 空项 / 绝对路径 / 含 `..` / `.` / `.rddf/wt` 下 / 主仓不存在 / 非目录，每项一条具名 stderr 提示（含该项原文与 `无效` 或 `invalid`）；流程 exit 0 继续。
- [ ] **AC-9**：配置读取口径 + schema：`git.context_paths` 为 YAML list[str]；`_lib/schemas/config_schema.json` 的 `git` 段新增 `context_paths` 且含该键的 `.rddf/project.yaml` 通过 schema 校验（既有 config 校验测试绿）。
- [ ] **AC-10**：单一入口：上下文 carry/parity 只在 `_carry_artifacts` 内的 `_carry_worktree_context` 调用（源码断言两处建树路径均经 `_carry_artifacts`）；bats 覆盖主路径端到端携带。
- [ ] **AC-11**：输出通道：上下文相关输出全部走 stderr，P2 stdout 不含 `上下文` / `context` 字样。
- [ ] **AC-12**：symlink / 空目录政策一致：carry 与 parity 只计**常规文件**（symlink 不复制、不计入 parity；空目录不算文件差异）。
- [ ] **AC-13**：P2 重跑幂等：worktree 已存在时重跑 `_carry_artifacts` —— 已存在内容不同的文件不被覆盖、缺失仍被补齐或报出、不重复复制。
- [ ] **AC-14**：文档 + 门：`skills/rdd-builder/SKILL.md` 与 `USAGE.md`（若存在）提及 `git.context_paths`；`skills/rdd-doctor/SKILL.md` gitignore 段更新子路径形态；相关 pytest/bats 与 `./test.sh --gates` 全绿。

## Capabilities

- **新增**：worktree 上下文子树（被 ignore 但被判据依赖）的**声明式携带**能力。
- **新增**：worktree ↔ 主仓的**上下文 parity 机判检出**（把「人肉识别假红」变成可执行判据）。
- **新增**：doctor 对 `openspec/` 下**子路径排除**形态的识别面（3×3 真值表，消除 `tracked` 未设时的盲区；既有合法形态零噪音）。

## Impact

- **正面**：worktree-mode change 的「无新增失败」判据首次**可机判**；消除每仓自造 rsync 脚本的重复劳动；
  假红从「噪声」降级为「被声明、被携带、被核验」的一等事实。
- **负面 / 风险**：清单写错（漏声明 ⇒ 老问题仍在；写多 ⇒ 无谓复制）⇒ 需要清晰的提示与 AC-8 的显式反馈；
  parity 的强度选择影响 P2 时长（见设计待裁决点②）。
- **对既有机制的关系**：与 `worktree-archive-artifact-integrity` 是**互补而非替代**——
  后者管「当前 change 的 artifacts 归档回主仓」（方向 worktree → 主仓，语义「只覆盖不删除」），
  本条管「只读上下文进 worktree」（方向 主仓 → worktree，语义「只补缺失、不覆盖、不删除」）。
  两者方向相反、语义**不同**（显式区分，不写共享 `artifact_baseline`）。
- **假设与限制**：`context_paths` 在 worktree 内**视为只读**；若 worktree 内对该子树写入（如归档写路径重叠），
  新增不会自动同步回主仓（仅报告）。parity 基准 = 运行时主仓（carry 后即时比对）；无并发锁（沿用单进程假设）；
  文件集合比对不做内容级 sha256。
- **跨仓说明**：本条改的是 rdd-workflow 仓；使用方仓只需在配置里写一行声明，**不需要在本仓改代码**。
