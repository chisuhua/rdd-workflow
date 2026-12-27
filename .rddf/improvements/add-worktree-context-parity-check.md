---
优先级: P1
priority: P1
来源: "2026-12-28 CppTLM spoke 设施可达性审查（.rddf/reviews/rdd-workflow-feasibility-review-2026-12-28.md §2.2）实测：该仓 .gitignore:64 忽略 openspec/changes/archive/，而 CEP 契约测试读归档件作判据 ⇒ worktree 必然假红（C3/C4 两次人工复制 102 个目录才复跑通过）"
阶段: phase-4
分类: quality-gate
类型: feature
状态: "📋 待批准（2026-12-28 起草 · 待 planner metis 审查 · 待用户裁决后立项）"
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
**语义要求**: worktree SHALL 按声明式清单携带上下文子树 | 项目配置 SHALL 能声明「被 gitignore 但被仓内判据依赖」的子树；worktree 建立时 SHALL 按清单把该子树从主仓复制进 worktree，且只增不删 | 声明的上下文子树出现在新 worktree | 项目配置声明了上下文子树，且从主仓新建一个 worktree | worktree 内该子树存在，且其文件集与主仓一致 ;; worktree 上下文缺失 SHALL 可检出 | worktree 建立后 SHALL 比对主仓与 worktree 在清单子树上的文件集；缺失 SHALL 报出具体相对路径 | 上下文文件被删后被检出 | worktree 内一个上下文文件被删除，且上下文 parity 检查运行 | 检查报出该文件的相对路径 ;; 未声明上下文子树时行为 SHALL 与现状逐字一致 | 未配置上下文清单时 SHALL 既不复制子树也不产出上下文相关报告 | 未声明时零影响 | 项目未配置上下文清单，且 worktree 流程运行 | 无上下文复制发生，且无上下文相关报告 ;; doctor SHALL 识别 openspec 下的子路径排除形态 | gitignore 检查 SHALL 识别 `openspec/` 下任意子路径排除；当 `git.openspec_tracked` 未设时 SHALL 仍给出明确判定而非静默 | 子路径排除被识别 | `.gitignore` 含 `openspec/changes/archive/`，且 `rddf doctor --category gitignore` 运行 | 有一条 finding 具名 `.gitignore` 并说明该排除形态及其上下文依赖风险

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
  1. **声明式上下文清单**：项目配置新增一个清单项（形如 `git.context_paths` / `worktree.context_paths`），
     声明「被 gitignore 但被仓内判据依赖」的子树。
  2. **carry**：worktree 建立时按清单把该子树从主仓复制进 worktree（只增不删 —— 与 `worktree-archive-artifact-integrity`
     的「只覆盖不删除」语义一致，避免把「主仓有、worktree 无」误判成删除意图）。
  3. **parity 检出**：worktree 建立后比对主仓 ↔ worktree 在清单子树上的文件集，缺失即报（具名相对路径）。
  4. **doctor 的 ignore 形态扩展**：`gitignore_check` 识别 `openspec/` 下**任意**排除前缀；
     `git.openspec_tracked` 未设时不再落到盲区（要么判为合法形态、要么判为反向不一致，**不得无输出**）。
  5. `_p2_prereq_check` 增「上下文子树缺失」报项（与既有两条报项并列）。
- **Out of Scope**：
  - ⛔ 不替任何使用方仓决定「跟踪 vs 同步」的取舍（属使用方仓决策）。
  - ⛔ 不改 archive 已有的同步机制与「worktree 副本为权威」规则（`worktree-archive-artifact-integrity` 的既有契约不动）。
  - ⛔ 不改任何使用方仓的测试判据语义（读归档件是否合理，由该仓自己判）。
  - ⛔ 不做「清单内容自动推导」（哪棵子树被判据依赖 ⇒ 静态不可判定 ⇒ 由仓显式声明）。

## Why

**不做的代价**：每个 worktree-mode change 都要先「人肉识别并剔除假红」⇒ 验收判据「无新增失败」不可机判 ⇒
真实回归可能混在环境噪声里被放过（这比假红本身更危险）；同时每个仓都在自己造轮子（人工 rsync 脚本），
轮子之间不共享语义、也不被任何门禁覆盖。

**为什么必须是通用件**：判据「某棵被忽略的子树被仓内测试读取」在**任何**仓都成立，且**只有工具能查**
（人工要逐仓复现）。⇒ 通用件应提供「声明 + 携带 + 检出」三件套，使用方仓只写一行声明。

**为什么不是 P0**：失效后果是「验证噪声 + 人工成本」，不是「静默放行真回归」——后者要等 parity 检出落地后才成立。

## What Changes

1. **配置面**：新增上下文清单配置项（键名与落点由 design 阶段裁决；候选：`.rddf/project.yaml` 的 `git.context_paths`
   或 `.rddf/state/.arch-handoff.json` 同层）。清单为空 ⇒ 行为与现状逐字一致。
2. **carry 侧**：`phase2_execute.sh` 的 worktree 建立流程中，按清单复制子树（只增不删 + 可选 sha256 记录，
   与既有 `record_artifact_baseline` 的形状对齐，便于后续判「谁更新」）。
3. **parity 侧**：worktree 建立后做清单子树的**文件集**比对，缺失项具名报告（不进 git、不自动修复 —— 与
   `_p2_prereq_check` 的「只报告不自动改」纪律一致）。
4. **doctor 侧**：`gitignore_check` 扩展排除形态识别 + `tracked` 未设时的显式判定；新增「上下文依赖风险」提示面。
5. **文档**：`skills/rdd-builder/SKILL.md` 的 worktree 段 + `USAGE.md` 补「上下文子树」说明
   （⚠ 该文档在 **rdd-workflow 仓**，不在使用方仓 —— 使用方仓的 AC 只能引用机制，不得声称改了使用方仓的流程文档）。
6. **测试**：carry 用例 + parity 缺失用例 + **判别力用例**（关掉 carry 分支 ⇒ 主用例变红）+ doctor 形态识别用例。

⚠ **设计待裁决点（交 design 阶段，本稿只列不拍板）**：
① 清单的**粒度**：子树根（如 `openspec/changes/archive/`）还是文件级；
② parity 比对的**强度**：文件集比对（廉价、可漏内容差异）vs 逐文件 sha256（贵、可判内容差异）；
③ 缺失时的**处置等级**：WARNING（报告）还是 fail-closed（阻断 P2）—— 与 `_p2_prereq_check` 现有「只报告」纪律的关系需先定；
④ 清单是否需要「按 phase/change 条件生效」（如只在 worktree 模式生效）。

## Acceptance

- [ ] **AC-1**：配置声明上下文子树后，从主仓新建的 worktree 内该子树存在，且其**文件集**与主仓一致（逐路径比对）。
- [ ] **AC-2**：未配置清单时，worktree 流程**不产生**任何上下文复制与上下文相关报告（现状逐字不变）。
- [ ] **AC-3**：parity 检出可复现 —— 人为删除 worktree 内一个上下文文件后运行检查，报文中含该文件的相对路径。
- [ ] **AC-4**：**判别力**：关掉 carry 分支后，AC-1 的用例变红（变异测试，非空断言）。
- [ ] **AC-5**：doctor 在 `.gitignore` 含 `openspec/changes/archive/` 时产出**至少一条** finding 具名 `.gitignore`；
      `git.openspec_tracked` 未设时该形态**不再无输出**（要么合法、要么反向不一致，二者择一但不得沉默）。
- [ ] **AC-6**：既有 `worktree-archive-artifact-integrity` 与 `gitignore-hard-protection` 的相关用例**全绿**（既有语义未回归）。
- [ ] **AC-7**：carry 语义为「只增不删」—— 主仓有、worktree 无的上下文文件**不会**被 carry 删除（用例断言文件仍在）。
- [ ] **AC-8**：清单里写了**不存在的路径**时，流程**不报错也不静默吞掉**（明确提示该清单项无效）。

## Capabilities

- **新增**：worktree 上下文子树（被 ignore 但被判据依赖）的**声明式携带**能力。
- **新增**：worktree ↔ 主仓的**上下文 parity 机判检出**（把「人肉识别假红」变成可执行判据）。
- **新增**：doctor 对 `openspec/` 下**子路径排除**形态的识别面（消除 `tracked` 未设时的盲区）。

## Impact

- **正面**：worktree-mode change 的「无新增失败」判据首次**可机判**；消除每仓自造 rsync 脚本的重复劳动；
  假红从「噪声」降级为「被声明、被携带、被核验」的一等事实。
- **负面 / 风险**：清单写错（漏声明 ⇒ 老问题仍在；写多 ⇒ 无谓复制）⇒ 需要清晰的提示与 AC-8 的显式反馈；
  parity 的强度选择影响 P2 时长（见设计待裁决点②）。
- **对既有机制的关系**：与 `worktree-archive-artifact-integrity` 是**互补而非替代**——
  后者管「当前 change 的 artifacts 归档回主仓」（方向 worktree → 主仓），本条管「只读上下文进 worktree」（方向 主仓 → worktree）。
  ⚠ 二者的「只增不删 / 只覆盖不删除」语义必须保持一致，否则会出现一处删、一处保的组合行为 —— design 阶段须显式对齐。
- **跨仓说明**：本条改的是 rdd-workflow 仓；使用方仓只需在配置里写一行声明，**不需要在本仓改代码**。
