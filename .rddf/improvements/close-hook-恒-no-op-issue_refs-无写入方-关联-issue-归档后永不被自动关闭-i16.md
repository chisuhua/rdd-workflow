---
issue_ref: 16
gh_repo: chisuhua/rdd-workflow
状态: "✅ **已完成并归档**（2026-12-30 归档） · 原记录：已批准（2026-12-29 · planner 评审收口：metis 1 轮 15 条建议 + 6 条 slop 风险全部逐条处置；D-1/D-2 经用户裁定纳入本 change；标签收敛项因 CI 竞态前提不成立而拆出 backlog:close-issue-label-consumption-contract）"
---
# close-hook-恒-no-op-issue_refs-无写入方-关联-issue-归档后永不被自动关闭-i16

**优先级**: P1 | **来源**: from-issue (chisuhua/rdd-workflow#16)
**issue_ref**: 16
**gh_repo**: chisuhua/rdd-workflow
**类型**: feature
**主题**: [完整多会话支持, 定时循环与事件触发, 提案生成阶段 — 自动跨仓分析]

## metis 结论（planner 阶段固定审查者 · 1 轮 · 2026-12-28）

metis 1 轮给出 6 节共 40 条（隐藏意图 4 / 歧义 7 / AI slop 6 / 缺失的验收标准 12 / 边界情况 13 / 建议修改 15）⇒ **逐条核实后应答**：核实依据 = 本仓代码只读复核（每条附定位 / 复核命令），处置表见本节末。

⚠ **本段的边界（请评审者先读）**：metis 是在**本稿补全后、写入本段前**的文本上运行的；本轮委托限定「不改稿的其它章节内容」，故 metis 指出的**事实性错误**（处置表 D-1..D-5）**未在正文修正** —— 正确事实记在此处并标为**待决**。⇒ **planner 评审须先处置 D-1..D-5**：其中 D-1 / D-2 直接决定本提案的验收面是否成立（不是措辞问题，是「修完能不能达成用户可感知终态」的问题）。

### 隐藏意图（4 条）

- **H-1** 真正要满足的用户可感知终态是「归档即关闭 issue + 提 issue 的人收到已解决信号 + issue 不再被 6h cron 反复选中」，不是「多一个字段」。草稿把问题收窄到 `propose_change.py` 的写侧，但 **canonical v4 路径（`skills/rdd-builder/scripts/phase0_approval.sh` → `generate_full_proposal.py`）根本不生成 `roadmap-meta.yaml`** ⇒ 只修 propose 路径，用户可感知结果仍不达标。**复核属实**。
- **H-2** 本 issue（#16）自身能否被这套修法闭环：其 improvement 稿 frontmatter 带 `issue_ref: 16`，若 change 走 canonical P0 创建 ⇒ 归档时无 `roadmap-meta.yaml` ⇒ 仍不关闭。草稿未自检这一条。
- **H-3** 「双模式覆盖是否真的落地」：草稿 Out of Scope #2 写「lightweight 模式走 `skills/guide-ship/scripts/ship_archive.sh`」，该文件**全仓不存在**；lightweight 归档实际在 `skills/rdd-builder/scripts/phase3_archive.sh` 的 inline 分支，**该分支从头到尾没有调用 close hook**。**复核属实**。
- **H-4** 次生项（标签收敛）的用户可感知目标是「减少 6h 扫描噪音 + 状态可见」，草稿把它写成独立顺手清理，未说明它对终态的贡献是否被验证。

### 歧义（7 条）

- **A-1** 传播源口径：草稿规定只读 frontmatter，但本稿正文也写了 `**issue_ref**: 16` / `**gh_repo**`；「仅正文有、frontmatter 无」时的期望（静默跳过 / 兼容）未定义。
- **A-2** 「同一处扩展」措辞只对骨架分支 `create_skeleton_change` 成立，完整分支 `update_roadmap_meta` 从不读 improvement 文件。
- **A-3** change 名与 improvement 名可能不同（`--from-improvement` 派生），按 change 名查会落空，期望未定义。
- **A-4** `gh_repo`「形态合法」的判据未定义（`.git` 后缀 / 多于 1 个 `/` / 空串 / 带 host 的 SSH 形态）。
- **A-5** 次生项说「可独立拆分」，但其 AC 与主项同列；未定义「只交付主项」时该 AC 是否可留空。
- **A-6** `auto-reported` 同时承担「队列过滤」与「来源注记」两种语义，摘掉等于同时清掉溯源性，取舍未说明。
- **A-7** AC-4 的「改动集不含这些文件」无机判口径（如何用 `git diff --name-only` 过滤），也没说「顺手回填存量」是否算越界。

### AI slop 风险（6 条）

- **S-1** 事实性错误 —— dedup「同样恒不命中」被夸大（**复核属实**：dedup 整体当前仍命中，只有其中一路恒不命中）。
- **S-2** 事实性错误 —— 双模式覆盖面（**复核属实**：lightweight 分支无 hook 调用）。
- **S-3** 行号漂移 —— `_lib/close_issues.py:167` 应为 `:168`（**复核属实**）。
- **S-4** 不可验证条目 —— AC-6 后半句是 live-GitHub 行为却混在单测判据里；「同一处 helper 生成两个键的片段」这条约束无对应可测断言。
- **S-5** 不可复算的「唯一」断言 —— 「`roadmap-meta.yaml` 只有一处写入方」在全仓 grep 层面成立，但掩盖了更要紧的事实：**canonical 路径根本不写该文件**，读者会把「唯一写入方」误读为「所有 change 都有该文件」。
- **S-6** ADR 引用的时效性 —— ADR-0027 §6.1 / §6.3 的代码骨架仍写 `skills/_lib/close_issues.sh` / `guide-ship` 等已删路径（`docs/adr/ADR-0027-continuous-evolution-feedback-loop.md:341-437`）；草稿说「契约正确」却未标注该文档漂移。

### 缺失的验收标准（12 条）

- **M-1** AC-2 对 `gh_repo` 传播**零判别力**：断言值恰等于读侧硬编码缺省 ⇒ 即使 `gh_repo` 根本没写，该断言也过（须换成非缺省仓）。
- **M-2** 完整分支缺前置：为传播而**新增**读取 improvement 文件这件事本身是工作量的一部分，草稿未点明。
- **M-3** 缺「`issue_ref` 合法但 `gh_repo` 缺失 / 非法 ⇒ 两键都不写、且不回落硬编码仓」的断言。
- **M-4** 缺非法值用例（`issue_ref` 非数字 / 带引号 / 为 0 / 负值；`gh_repo` 为多段斜杠、空串、缺仓名）。
- **M-5** 缺「仅正文 `**issue_ref**` 有值、frontmatter 无」的用例与明确期望。
- **M-6** 缺 **canonical 路径**的 AC（P0 走完是否产生可被 `_load_issue_refs` 读到的 `roadmap-meta.yaml` —— 当前为否）。这条比原 AC-2 更接近用户可感知终态。
- **M-7** 缺 **lightweight 归档路径**的端到端 AC。
- **M-8** AC-1 的 grep 判据在无匹配时退出码为 1 ⇒ 按退出码判定会在 `set -e` 下假红；须按 stdout 数值比对。
- **M-9** AC-3 的「不打印告警」无判据（须定义捕获方式：返回结果全空 + 无 stderr 输出）。
- **M-10** AC-6 缺失败路径与 dry-run 路径的期望。
- **M-11** AC-6「不再被标签过滤器选中」缺单测化口径。
- **M-12** AC-4 缺机判命令口径。

### 边界情况（13 条）

- **E-1** canonical 路径无 `roadmap-meta.yaml`。
- **E-2** lightweight 归档无 close hook。
- **E-3** `--from-improvement` 派生名不同 ⇒ 按 change 名查 improvement 落空。
- **E-4** frontmatter 的引号 / 空白 / 尾随空格 / 换行形态。
- **E-5** 多 issue：读侧本就支持列表，写侧不得把列表写坏。
- **E-6** improvement 在 change 创建之后才补写 frontmatter ⇒ 已生成的 meta 不回溯（无同步机制）。
- **E-7** `RDDF_REPORT_CLOSE_ON_ARCHIVE` 两处判定不一致。
- **E-8** `gh` 未安装 / 未认证 ⇒ 输出 manual links（与「无 refs 不打印」是两种不同边界）。
- **E-9** 归档后路径回退：`archive/<date>-<name>/` 后缀匹配；若 change 名是另一个 change 名的后缀会命中错目录。
- **E-10** 标签动作回环：workflow 监听 `labeled` ⇒ 摘标签前后须幂等。
- **E-11** 第三方仓 + 篡改 `gh_repo`：形态合法但仓不对，权限探测拦不住。
- **E-12** `issue_ref` 为 0 / 负值 / 非数字时的传播期望。
- **E-13** 空 `gh_repo` / 多段斜杠形态。

### 建议修改（15 条 → 逐条处置见下表）

| # | metis 建议 | 核实 | 处置 |
|---|---|---|---|
| D-1 | P0-1 「范围 / Why」正面处理 canonical 路径：补「canonical 路径的 change 连该文件都没有」，并决定把 P0 生成 roadmap-meta 纳入本 change 还是列为明示 follow-up | **属实**：`grep -rn "roadmap-meta" skills/rdd-builder/scripts/` 只命中 `phase1_5_deps.sh:92`（只读）；`generate_full_proposal.py` 零引用；`openspec/changes/archive/2026-12-28-*/` 三个最新归档目录只有 `proposal.md` / `specs` / `tasks.md` | **未改稿**（本轮只写本段）—— **已裁定（2026-12-29，用户裁定，编排方转述）：纳入本 change**。理由：canonical 才是 rdd-workflow 实际走的主路径；只修 propose 路径 ⇒ 主路径上的 issue 仍不被关闭 ⇒「归档即关闭 issue」终态不成立。**实现收敛口径**：canonical P0 **产出** `roadmap-meta.yaml` 并写同样两个顶层键，与 propose 侧**共用同一份「读 frontmatter → 写两键」的小 helper**（不让 canonical 复用 propose 的写侧、不复制模板）。已写入正文：`## 范围` In Scope #5、`## What Changes` In Scope #5、**AC-8** |
| D-2 | P0-2 改写 Out of Scope #2 与对应约束行：删除不存在的 `skills/guide-ship/scripts/ship_archive.sh`，改指 `skills/rdd-builder/scripts/phase3_archive.sh` 的 inline 分支，并说明该分支**未调用** close hook | **属实**：`find . -name ship_archive.sh` 无结果；全仓 `close_issues_for_change_hook` 调用点只有 `_lib/archive.sh:1589`（worktree 模式 `archive_change` 内）；`phase3_archive.sh` 的 lightweight inline 分支直接 `openspec archive`，无 hook 调用 ⇒ ADR-0027 §6.1 的「双模式覆盖」在当前路径上**只落地了一半** | **未改稿**（本轮只写本段）—— 正文现文「双模式覆盖已按 §6.1 落地」**不成立**；**已裁定（2026-12-29，用户裁定，编排方转述）：纳入本 change** —— `phase3_archive.sh` 的 inline 分支补一次 `close_issues_for_change` 调用（与 worktree 模式同一函数；`close_issues.py` 的读取语义不动，已有 pre-move + post-move 双候选路径）。已写入正文：`## 范围` In Scope #6 与 Out Scope #2（并更正其中不存在的 `ship_archive.sh` 引用）、`## What Changes` In Scope #6、**AC-9** |
| D-3 | P0-3 替换 AC-2 的仓值为非缺省仓（否则 `gh_repo` 传播断言无判别力） | **属实**：AC-2 断言值 = `_lib/close_issues.py:168` 的硬编码缺省值 ⇒ 不写 `gh_repo` 也过 | **已改稿**（planner 2026-12-29 复核）—— 正文已把 AC-1 / AC-2 / AC-8 的仓值换成非缺省仓 `acme/fork-repo`（`grep -c "acme/fork-repo"` = 4）⇒ **已闭合**，判别力成立 |
| D-4 | P0-4 改写 dedup 结论：只有 roadmap-meta 分支恒不命中，dedup 整体当前仍命中 | **属实**：`from_issue.py:128-160 check_dedup` 同时扫 improvements frontmatter（`:135-143`）与 roadmap-meta（`:145-159`）；而 `write_scaffold` 自己就写 `issue_ref:`（`:196`）⇒ improvements 分支**当前命中** | **已改稿**（planner 2026-12-29 复核）—— 正文「架构依据」段已写「**只有 roadmap-meta 这一路恒不命中**；dedup 整体当前**仍命中**」⇒ **已闭合**（不再夸大） |
| D-5 | P0-5 行号修正：读侧 `gh_repo` 缺省在 `:168`，`:167` 是 `refs = []` | **属实**：`_lib/close_issues.py:165` = `refs = data.get("issue_refs") or []`、`:167` = `refs = []`、`:168` = `gh_repo = data.get("gh_repo") or "chisuhua/rdd-workflow"` ⇒ 正文 4 处 `:167` 引用错误 | **已改稿**（planner 2026-12-29 复核）—— 正文已全部改为 `:168`（`grep -c ":168"` = 8；`:167` 仅存于本表与 metis 段 S-3/D-5 的问题描述中）⇒ **已闭合** |
| D-6 | P1-6 把「两分支同一处 helper」拆成可测 AC：(a) 完整分支需新增读取；(b) 两分支写出的顶层两键形态等同且有单测覆盖 | 属实（见 A-2 / H-3） | **已改稿**（planner 2026-12-29）—— AC-5 增「骨架分支与完整分支写出的顶层两键形态等同」断言；「完整分支需新增读取」已写入 `## 范围` In Scope #1 与 `## What Changes` In Scope #1（正文既有表述）⇒ **已闭合** |
| D-7 | P1-7 补齐 AC：合法 `issue_ref` + 非法/缺失 `gh_repo` ⇒ 两键都不写；非法 `issue_ref` ⇒ 跳过；improvement 缺失 / 无 frontmatter / 仅正文的期望；`--from-improvement` 派生场景的期望 | 属实（见 M-3 / M-4 / M-5 / A-3） | **已改稿**（planner 2026-12-29）—— 新增 **AC-10**（容错：缺失/非法来源的逐条形态）+ **AC-11**（仅正文有值 ⇒ 不传播）+ **AC-12**（`--from-improvement` 派生名场景）⇒ **已闭合** |
| D-8 | P1-8 AC-1 判据按 stdout 数值比对，不按退出码 | 属实（见 M-8） | **已改稿**（planner 2026-12-29）—— AC-1 已加「判据按 stdout 数值比对，不按退出码（`grep` 无匹配退出码 1 ⇒ `set -e` 下假红）」⇒ **已闭合** |
| D-9 | P1-9 AC-6 拆行并补失败路径 / dry-run 路径 | 属实（见 M-10 / M-11）。补充实测：`tools/issue_auto_handler.py:238-241` 的 dry-run 分支在 `_handle_issue` 之前 `continue` ⇒ 当前 dry-run 不建稿 / 不评论 / 不加标签 ⇒ 新增的「摘 `auto-reported`」若放在 `_handle_issue` 内即天然被 dry-run 跳过（须保持该位置）；标签动作失败时 `:248-251` 记 failed 且**不写** `state["processed"]`，下一轮由 `:233` 的已建稿判定挡住重复建稿 | **已改稿 + 前提被推翻**（planner 2026-12-29）—— D-9 的**技术前提在 CI 下不成立**（oracle 复核：CI 的 `.rddf/state/` 被 `.gitignore:10` 忽略 ⇒ 跨 run 无 state；commit/push 在 Python 退出**之后**的独立步骤（workflow `:40-48`）；`_handle_issue` 内加标签触发 `on: issues: [labeled]` ⇒ 同 group + `cancel-in-progress: true`（`:16`）⇒ 新 run 取消在途 run ⇒ **push 前摘票 = 稿永久丢失**）⇒ AC-6 已**改写为「本 change 不做标签动作」**（机判 = 变更文件集合不含 `tools/issue_auto_handler.py`），标签消费项拆出另案（backlog：close-issue-label-consumption-contract）⇒ **闭合（以改写 + 拆出方式）** |
| D-10 | P1-10 补「标签语义取舍」段：摘 `auto-reported` 与其「来源注记」用途的冲突 | 属实（见 A-6；`issue_auto_handler.py:134` 的评论文案承担来源注记） | **已改稿 + 裁定已落**（planner 2026-12-29）—— 新增 `## 标签语义取舍` 段（两语义对照表 + oracle 裁定 + 拆分理由 + 拆出登记）⇒ **闭合**。⚠ 裁定内容（`needs-proposal` 票据 / `auto-reported` 保留为来源与 legacy 兼容 / handler 永不移除 / `triage-in-progress` 不作过滤排除）**属治理/契约决策**，其落地（上游 CI 过滤 + 配置仓写入方切换 + 迁移判据）**不在本 change 范围**，由**另案（backlog：close-issue-label-consumption-contract）** 承接 |
| D-11 | P2-11 固化传播源口径：正文 `**issue_ref**` / `**gh_repo**` 不参与传播 | 属实（见 A-1） | **已改稿**（planner 2026-12-29）—— `## 技术约束` 新增 MUST（传播只读 frontmatter；正文 `**issue_ref**` / `**gh_repo**` 一律不参与）+ **AC-11** ⇒ **已闭合** |
| D-12 | P2-12 定义 `gh_repo` 形态校验判据 | 属实（见 A-4 / E-13） | **已改稿**（planner 2026-12-29）—— `## 技术约束` 新增 MUST（形态判据 `^[^/:]+/[^/:]+$`；不满足 ⇒ 两键都不写、**不**回落硬编码缺省仓）+ AC-10 覆盖空串/多段斜杠/缺仓名 ⇒ **已闭合** |
| D-13 | P2-13 AC-4 补机判命令口径（改动集不含 `openspec/changes/`） | 属实（见 A-7 / M-12） | **已改稿**（planner 2026-12-29）—— AC-4 已给机判命令（`git diff --name-only <base>…<head>` 并列 `git ls-files --others --exclude-standard`，两者皆空），并明确「顺手回填存量」属越界 ⇒ **已闭合** |
| D-14 | P2-14 记录已知不一致：`RDDF_REPORT_CLOSE_ON_ARCHIVE` 两处判定不一致 + ADR-0027 §6.1/§6.3 骨架路径已过期 | 属实：`archive.sh:1906` 只判 `= "no"`（大小写敏感）；`close_issues.py:64` 认 `0/false/no/off`（`.lower()`）⇒ 二者不等价 | **已改稿**（planner 2026-12-29）—— `## Impact` 新增「已知不一致」条目并登记两条 backlog（backlog：close-issue-env-var-parity；backlog：adr-0027-skeleton-path-refresh）⇒ **已闭合** |
| D-15 | P2-15 风险段补两条：frontmatter 后补不回溯；#16 自身走哪条路径归档、能否被本次修法闭环 | 属实（见 E-6 / H-2） | **已改稿**（planner 2026-12-29）—— `## Impact` 新增两条风险（「**不回流**」：frontmatter 后补不回溯；「**本 issue 自身能否闭环**」：#16 走 canonical P0 可闭环、走存量 change 不闭环且本 change 不保证）⇒ **已闭合** |

**处置汇总（planner 2026-12-29 收口）**：metis 15 条建议 + 6 条 AI slop 风险全部**逐条处置完毕**，无一遗留：

- **5 条事实性错误**（D-1 / D-2 / D-3 / D-4 / D-5）—— D-1 / D-2 经用户裁定**纳入本 change**（canonical P0 产出 `roadmap-meta.yaml`；lightweight inline 分支补 close hook 调用）；D-3 / D-4 / D-5 已在正文改正（AC 换非缺省仓 `acme/fork-repo`；dedup 结论不再夸大；行号全部改为 `:168`）。
- **10 条补条目**（D-6..D-15）—— 已一次性补入正文：新增 **AC-10 / AC-11 / AC-12** 三条；AC-1 / AC-4 / AC-5 / AC-6 扩写判据；`## 技术约束` 增 2 条 MUST（传播源只读 frontmatter；`gh_repo` 形态判据 `^[^/:]+/[^/:]+$`）；新增 `## 标签语义取舍` 段；`## Impact` 增「已知不一致」+ 2 条风险。

**无一条需要推翻本提案的立项判断**。⚠ **本次收口的三处边界**：① **oracle 审查（2026-12-29）推翻了 D-9 的技术前提** ⇒ 标签收敛项（摘 `auto-reported`）**从本 change 拆出**（backlog：close-issue-label-consumption-contract），AC-6 改写为「本 change 不做标签动作」—— 拆出理由是**技术前提不成立**（CI 跨 run 无 state + push 在独立步骤 + `cancel-in-progress: true` ⇒ push 前摘票 = 稿永久丢失），非范围偏好；② 标签契约的**最终裁定**（`needs-proposal` 票据 / `auto-reported` 保留为来源与 legacy 兼容 / handler 永不移除 / `triage-in-progress` 不作过滤排除）属治理/契约决策，其落地**不在本 change 范围**；③ `## Impact` 的「已知不一致」与「风险」条目各带 backlog 登记目标（backlog：close-issue-env-var-parity；backlog：adr-0027-skeleton-path-refresh）。


## 架构依据

ADR-0027 §6「Close — archive 时自动关闭 issue」定义的契约是：`openspec/changes/<name>/roadmap-meta.yaml` 的**顶层**同时带 `issue_refs: [N]` 与 `gh_repo`（`docs/adr/ADR-0027-continuous-evolution-feedback-loop.md:452` 的 §7 双向追溯矩阵；`:310` 字段定义；`:390-392` 读法 `data.get("issue_refs")` / `data.get("gh_repo")`）。

该契约的**读侧已完整落地**：

- `_lib/close_issues.py:129 _load_issue_refs` —— 按「active 路径 → archive 日期前缀路径」两段候选读 `roadmap-meta.yaml`，取**顶层** `issue_refs`（`:165`）与 `gh_repo`（`:168`，缺省硬编码 `chisuhua/rdd-workflow`）；对外入口 `:46 close_issues_for_change` 先做写权限探测（ADR-0027 §6.2），不可写时降级为「请手工关闭」提示。
- `_lib/archive.sh:1589` —— 归档成功后 `close_issues_for_change_hook "$name" "$main_root" || true`（失败容忍，不阻断归档）；`:1902` 定义该函数，`:1918` 调 `close_issues_for_change`。

缺的是**写侧**：`roadmap-meta.yaml` 在本仓**只有一个写入文件** —— `skills/propose/scripts/propose_change.py`，两处写点：**骨架分支** `create_skeleton_change`（`:299` 起）与**完整分支** `update_roadmap_meta`（`:370` 定义、`:434` 起写）。两处都只写 `roadmap:` 块内的 `phase / category / priority / change_type / gate_checklist / cross_phase_deps / manual_deps / manual_blocks / parent_feature / category_validation`，**从不写顶层 `issue_refs` / `gh_repo`**。

两分支对 improvement 稿的读取能力**不同**（这决定传播要分别怎么落）：骨架分支已在 `:304-306` 读 `.rddf/improvements/<name>.md` 取 `**类型**` ⇒ 同一处扩展读 frontmatter 即可；完整分支 `update_roadmap_meta` **完全不读**该文件（`change_type` 由 `skills/propose/scripts/propose_change.sh:134` 的调用参数传入，而该调用未传 `change_type` ⇒ 取缺省 `feature`）⇒ 需**新增**一次 frontmatter 读取（该函数已持有 `project_root` + `name` 两个入参，可直接定位稿件）。

而 issue↔提案的关联此刻只活在 **improvement 层的单数字段**里：`skills/add-improve/scripts/from_issue.py:196` 往 `.rddf/improvements/<name>.md` 的 frontmatter 写 `issue_ref: {n}` + `gh_repo: {repo}`。

⇒ 字段名不同（单数 `issue_ref` vs 复数 `issue_refs`）、层级不同（improvement 层 vs change 层）、**中间没有任何一跳做传播** ⇒ 归档时 `_load_issue_refs` 恒返回 `([], "chisuhua/rdd-workflow")` ⇒ close hook 恒 no-op ⇒ 关联 issue 归档后永不被自动关闭。

同一缺口还有第二个受害读方：`skills/add-improve/scripts/from_issue.py:99 _parse_roadmap_meta_issue_refs`（dedup 扫描）也只认 `roadmap-meta.yaml` 顶层的 `issue_refs:` 行 ⇒ **只有 roadmap-meta 这一路恒不命中**；dedup 整体当前**仍命中**（`write_scaffold` 自己写 `issue_ref:` ⇒ improvements frontmatter 分支命中）。

经验面佐证：本仓 `openspec/` 下现存的 **181** 份 `roadmap-meta.yaml` 中，含 `issue_refs` 的 **0** 份、含 `gh_repo` 的 **0** 份（`grep -rl "issue_refs" openspec --include="roadmap-meta.yaml"` 命中 0）⇒ 该字段不是「个别 change 没填」，而是**从未被写出来过**。

## 范围

- **In Scope**:
  1. `skills/propose/scripts/propose_change.py` —— 两处 `roadmap-meta.yaml` 写入（骨架分支 `create_skeleton_change` `:299` 起 / 完整分支 `update_roadmap_meta` `:434` 起）追加**顶层** `issue_refs: [N]` + `gh_repo: <owner/repo>`；来源 = `.rddf/improvements/<name>.md` 的 **frontmatter**（`issue_ref` / `gh_repo`）。骨架分支已在 `:304-306` 读该文件 ⇒ 同处扩展；完整分支当前不读该文件 ⇒ 新增一次 frontmatter 读取（函数已持有 `project_root` + `name`）。
  2. 传播的**判定与容错**：improvement 稿不存在 / 无 frontmatter / `issue_ref` 非数字 / `gh_repo` 不是 `owner/repo` 形态 ⇒ 一律**不写**这两个键（不抛异常、不写空列表）。
  3. 回归用例：新增「`propose_change.py` 写出顶层键 ⇒ `_lib/close_issues.py::_load_issue_refs` 读到非空 refs」的贯通用例（骨架分支 + 完整分支各一），并覆盖「无 issue 关联 ⇒ 不写键」。
  4. （次生，**已拆出本 change** —— 见「标签语义取舍」段）`tools/issue_auto_handler.py` 的标签收敛（摘除 `auto-reported` 以免 6h cron 反复扫到）**不在本 change 范围**，另案立项（backlog：close-issue-label-consumption-contract）。
  5. **canonical 路径也产出该文件**（D-1 裁定纳入）—— `skills/rdd-builder/scripts/phase0_approval.sh` → `skills/rdd-builder/scripts/generate_full_proposal.py`：P0 创建 change 时**产出 `roadmap-meta.yaml`** 并写同样两个顶层键（`issue_refs` + `gh_repo`），来源口径与 propose 侧一致（improvement 稿 frontmatter）。**不让 canonical 去复用 propose 的写侧**，而是两边**共用同一份「读 frontmatter → 写两键」的小 helper**（避免第二份逻辑）。⇒ canonical（rdd-workflow 实际走的主路径）上的 issue 也能被关闭。
  6. **lightweight 归档分支补 hook 调用**（D-2 裁定纳入）—— `skills/rdd-builder/scripts/phase3_archive.sh` 的 inline 分支在 `openspec archive` 之后调用 `close_issues_for_change`（与 worktree 模式 `_lib/archive.sh:1589` 同一函数）⇒ 兑现 ADR-0027 §6.1 的双模式覆盖。`close_issues.py` 已有 pre-move + post-move 双候选路径 ⇒ **不改它的读取语义**。
- **Out Scope**:
  1. 不改 `_lib/close_issues.py` 的**读取语义** —— 顶层键读法已符合 ADR-0027 §6.3 的契约，本次补的是写入侧。
  2. 不改 `_lib/archive.sh` 的 hook 插入点 —— worktree 模式 `:1589` 保持不变；lightweight 分支**新增**一次 hook 调用见 In Scope #6（`close_issues.py` 的读取语义不动）。⚠ 首版此处写「lightweight 模式走 `skills/guide-ship/scripts/ship_archive.sh`」**有误**：该文件全仓不存在，lightweight 归档实际在 `skills/rdd-builder/scripts/phase3_archive.sh` 的 inline 分支，且该分支原先**未调用** close hook。
  3. 不改 ADR-0027 正文 —— 契约本身是对的，缺口在实现侧（ADR-0027 §7 追溯矩阵描述的字段**在实现上不可达**）。
  4. 不改 `_lib/close_issues.py:168` 的 `gh_repo` 缺省硬编码 `chisuhua/rdd-workflow` —— 传播到位后「有 refs 却无 gh_repo」的形态不再产生（本次强制两键成对出现），该缺省值退化为「无 refs 时不可达」的死路径，另案处理（backlog：close-issue-gh-repo-hardcoded-default）。
  5. 不扩 `issue_refs` 的**复数**语义（一次 change 关联多个 issue）—— 本次只补传播通路，多 issue 聚合另案（backlog：issue-refs-multi-issue-aggregation）。
  6. 不动 `.rddf/issues/**` 本地 issue 文件的 `submitted_url` 回写逻辑（ADR-0027 §6.4 的本地同步已由 close hook 实现，本次不扩）。
  7. 不做任何**标签动作**（不改 `tools/issue_auto_handler.py`）—— 标签消费契约与入队票据分离属治理/契约决策，其落地另案（backlog：close-issue-label-consumption-contract）；本 change 只补 `issue_refs` 传播 + close hook 双模式。
  8. 不改上游 CI 的**并发与提交面**（`cancel-in-progress` / commit 步骤的 `if: always()`）—— 那是标签消费案的前置条件（拆出理由见「标签语义取舍」段），不在本 change 范围。

## 关键场景

- GIVEN `.rddf/improvements/<name>.md` 的 frontmatter 带 `issue_ref: 16` + `gh_repo: chisuhua/rdd-workflow`
  WHEN 该 improvement 经 `skills/propose/scripts/propose_change.py` 立项为 change `<name>`
  THEN `openspec/changes/<name>/roadmap-meta.yaml` 的**顶层**（与 `roadmap:` 平级）出现 `issue_refs: [16]` 与 `gh_repo: chisuhua/rdd-workflow`，且 `_lib/close_issues.py::_load_issue_refs("<name>", ".")` 返回 `([16], "chisuhua/rdd-workflow")` 而非 `([], ...)`
- GIVEN 上述 change 已归档（`roadmap-meta.yaml` 随 `openspec archive` 移到 `openspec/changes/archive/<date>-<name>/`）
  WHEN 归档流程执行 close hook（`_lib/archive.sh:1589`）
  THEN `gh issue view 16 --repo chisuhua/rdd-workflow --json state` 返回 `CLOSED`；当前 `gh` 对目标仓无写权限时，输出包含 `https://github.com/chisuhua/rdd-workflow/issues/16` 的「请手工关闭」提示（ADR-0027 §6.2 的降级语义）
- GIVEN 来源 improvement **无** `issue_ref` 的 change
  WHEN 立项并归档
  THEN `roadmap-meta.yaml` 不含 `issue_refs` / `gh_repo` 两个键，close hook 行为与改动前完全一致（no-op、不报错、不打印告警）
- GIVEN 一个已被 auto-handler 处理过的 issue（已建稿、已加 `triage-in-progress`）
  WHEN auto-handler 处理结束
  THEN 该 issue 的 `auto-reported` 标签**保持不变**（本 change 不做任何标签动作；标签消费契约见「标签语义取舍」段，另案立项）⇒ 下一轮 cron 兜底扫描仍按 `auto-reported` 标签过滤（`tools/issue_auto_handler.py:43 _DEFAULT_LABEL`）选中它，但由 `check_dedup`（`skills/add-improve/scripts/from_issue.py:128`）挡住重复建稿 —— **该重复扫描是本 change 明确不解决的问题**（见 Out Scope #7）。

## 技术约束

- MUST: `issue_refs` / `gh_repo` 写成 **yaml 顶层键**（与 `roadmap:` 平级）—— `_lib/close_issues.py:165` / `:168` 用 `data.get("issue_refs")` / `data.get("gh_repo")` 取顶层键，写进 `roadmap:` 块里读不到（这正是本 issue 描述的失效形态本身）。
- MUST: `issue_refs` 的值是**列表**（本次恒为单元素 `[N]`，N 为整数），`gh_repo` 的值是 `owner/repo` 字符串 —— 与 ADR-0027 §6.3 读侧期望的形态一致。
- MUST: 两个键**成对出现** —— 有 `issue_refs` 就必须有 `gh_repo`；否则 `_load_issue_refs` 会回落到硬编码默认仓 `chisuhua/rdd-workflow`，第三方仓的 change 会去**错误的仓**尝试 close（ADR-0027 §6.2 的权限探测拦不住「有权限但仓不对」）。
- MUST: 传播源是 improvement 稿的 **frontmatter**（`issue_ref` / `gh_repo`），不是正文 —— `skills/add-improve/scripts/from_issue.py:196` 写的就是 frontmatter。正文里的 `**issue_ref**` / `**gh_repo**`（本稿自身的写法）**一律不参与传播** ⇒ 「仅正文有值、frontmatter 无」的形态按「无 issue 关联」处理（两个键都不写）。
- MUST: `gh_repo` 的**形态校验判据** = 必须匹配 `^[^/:]+/[^/:]+$`（恰好一段斜杠、两侧非空、不含 scheme / `@` / `.git` 后缀 / 多段斜杠）；不满足 ⇒ **两个键都不写**（**不**回落硬编码缺省仓 `chisuhua/rdd-workflow`）⇒ 第三方仓的 change 不会去错误的仓尝试 close。
- MUST: 骨架分支与完整分支**产出同一形态**（同一处 helper 生成两个键的片段），避免两处再次漂移。
- MUST NOT: 不得把 `issue_refs` / `gh_repo` 写进 `roadmap:` 块内 —— 读方取不到 ⇒ 静默 no-op，且现象与当前 bug **完全一样**（不可观察的失效）。
- MUST NOT: 无来源时不得写 `issue_refs: []`（空列表）—— 与「无 issue」不可区分，且会被 dedup 扫描（`from_issue.py:99`）读成「已关联空集合」；正确形态是**省略**这两个键。
- MUST NOT: 不得改动 `_lib/close_issues.py` 的读取语义、`_lib/archive.sh` 的 hook 位置与 `|| true` 的失败容忍 —— 读侧与插入点已符合 ADR-0027 §6.1 / §6.3。
- MUST NOT: 不得让「读不到 issue 关联」静默退化成「对错误仓的 issue 发 close」—— `gh_repo` 形态不合法时跳过传播并给出告警，而不是写入缺省仓。
- SHOULD: 读 improvement frontmatter 的容错 —— 文件不存在 / 无 frontmatter / `issue_ref` 非数字 / `gh_repo` 非 `owner/repo` ⇒ 视为「无 issue 关联」，跳过传播，不抛异常、不阻断立项。
- SHOULD: 补一条**形态**回归用例（断言 `issue_refs` 出现在顶层而非 `roadmap:` 块内），防止后续重构把键挪进块内。
- SHOULD: （次生，**已拆出本 change**）标签收敛与传播改动**解耦** —— 标签动作失败不得影响立项 / 归档主流程（该约束随标签收敛项一并移到另案（backlog：close-issue-label-consumption-contract））。

## Why

「issue → 改进提案 → 立项 → 归档 → 自动关闭 issue」是 ADR-0027 §6 定义的闭环，用户可感知的终态是「提 issue 的人收到已解决信号」。这条链在**归档那一步**断开：change 确实带着来源 issue 立项了，但归档时 close hook 读到的 `issue_refs` 恒为空，于是**永不关闭**。

具体后果有三层：

1. **闭环信号缺失**：issue 永久挂 open，提 issue 的人收不到任何「已解决」的反馈；上游 `issue-auto-handler` 把它归到 `triage-in-progress` 但**不移除 `auto-reported`**（`tools/issue_auto_handler.py:43`），于是每 6h 的 cron 兜底还会反复扫到它（dedup 保证不重复建稿，但 issue 状态永不变）。
2. **修复动作是「写入侧 + 调用点」级别**（D-1 / D-2 裁定纳入后共 3 处落点）：读侧（`_lib/close_issues.py`）、权限探测（ADR-0027 §6.2）、失败容忍（`_lib/archive.sh:1589` 的 `|| true`）、幂等跳过（已 CLOSED 则 skip）**全部已就位**；缺的是 ① 把 improvement frontmatter 里的 `issue_ref` / `gh_repo` 复制到 change 层的 `roadmap-meta.yaml` 顶层（propose 两处写入 + **canonical P0 产出该文件**）② **lightweight 归档分支补一次 hook 调用**。修完不影响存量 change（无顶层键 ⇒ 仍 no-op），但**只有这三处都补上，「归档即关闭 issue」才在 canonical（主路径）与 lightweight 两条路径上都成立**。
3. **同类问题会复发**：字段名在两层之间不一致（单数 `issue_ref` / 复数 `issue_refs`）本身就是复发温床 —— 读方、dedup 扫描方、ADR 文档三方都按「顶层复数键」写 / 读，只有写方漏了。本次把写入形态钉死并加形态回归用例（见「技术约束」），避免下次重构再漂移。

## What Changes

- **In Scope**:
  1. `skills/propose/scripts/propose_change.py` —— 读 `.rddf/improvements/<name>.md` 的 frontmatter（`issue_ref` / `gh_repo`），在两处 `roadmap-meta.yaml` 写入（骨架 `create_skeleton_change` `:299` 起 / 完整 `update_roadmap_meta` `:434` 起）追加顶层 `issue_refs: [N]` + `gh_repo: <owner/repo>`；无来源时不写这两个键。
  2. `tests/unit/` 新增回归用例 —— 覆盖「骨架分支」「完整分支」「无 issue 关联」三种形态，断言 `roadmap-meta.yaml` 顶层键的存在与位置（顶层 vs `roadmap:` 块内）。
  3. `tests/unit/test_close_issues.py` 增补 —— 用「`propose_change.py` 真实写出的 `roadmap-meta.yaml`」驱动 `_load_issue_refs`，断言读到 `([N], "<owner/repo>")`。
  4. `tools/issue_auto_handler.py`（次生，**已拆出本 change** —— 另案 backlog：close-issue-label-consumption-contract）—— 标签消费契约（入队票据与来源标签分离、消费动作后置到 push 之后）**不在本 change 范围**；本 change 不做任何标签动作。
  5. `skills/rdd-builder/scripts/generate_full_proposal.py` —— canonical P0 路径**产出 `roadmap-meta.yaml`** 并写同样两个顶层键（与 propose 侧共用同一份「读 frontmatter → 写两键」helper；不让 canonical 复用 propose 的写侧）。
  6. `skills/rdd-builder/scripts/phase3_archive.sh` —— lightweight inline 分支在 `openspec archive` 之后调用 `close_issues_for_change`（与 `_lib/archive.sh:1589` 同一函数）。
- **Out Scope**:
  1. 不改 `_lib/close_issues.py` 的读取语义与 `_lib/archive.sh` 的 hook 插入点。
  2. 不改 ADR-0027 正文（契约正确，缺口在实现侧）。
  3. 不改 `_lib/close_issues.py:168` 的 `gh_repo` 缺省硬编码。
  4. 不扩 `issue_refs` 的多 issue 聚合语义。
  5. 不改 `.rddf/issues/**` 的 `submitted_url` 本地回写逻辑。

## Capabilities

- MUST: 立项时把 issue 关联从 improvement 层传播到 change 层 —— `roadmap-meta.yaml` 顶层同时出现 `issue_refs: [N]` 与 `gh_repo: <owner/repo>`。
- MUST: 归档阶段的 close hook 对「由 issue 驱动的 change」读到**非空** `issue_refs`（当前恒空）⇒ 归档后关联 issue 被自动关闭，或在无写权限时给出「请手工关闭」提示。
- MUST: 对「无 issue 关联的 change」**零影响** —— 不写新键、不改读侧行为、不产生新告警。
- MUST: 传播形态对**读方双向兼容** —— 顶层 `issue_refs` 既能被 `_lib/close_issues.py:165` 读到，也能被 `skills/add-improve/scripts/from_issue.py:99` 的 dedup 扫描读到（后者本就按顶层 `issue_refs:` 行解析）。
- MUST: （次生，**已拆出本 change**）auto-handler 的标签消费（摘除入队票据以免 6h cron 反复扫到）**不在本 change 范围** —— 另案 backlog：close-issue-label-consumption-contract。本 change 不做任何标签动作 ⇒ `auto-reported` 保持不变。

## 标签语义取舍（次生项已拆出本 change）

`auto-reported` 这一个标签在当前仓同时承担**两个互不相容**的语义：

| 语义 | 承担者 | 摘掉后会怎样 |
|---|---|---|
| **队列过滤**（机器语义） | `tools/issue_auto_handler.py:43 _DEFAULT_LABEL` + `:143 _fetch_open_reported`（`--label auto-reported`）；上游 CI（`.github/workflows/issue-auto-handler.yml`，`on: issues: [opened, reopened, labeled]` + 6h cron）据此建占位稿 | 已消化的 issue 仍被 6h cron 反复扫到 |
| **来源注记**（人类语义） | `tools/issue_auto_handler.py:134` 的 issue 评论正文 `_Source issue: … (auto-reported)_`；ADR-0027 §3 L2 的 `gh issue create --label auto-reported,<category>,needs-triage` | 溯源信息丢失（读者无法从 issue 标签看出它是自动建稿的） |

**oracle 审查裁定（2026-12-29，治理/契约决策口径）**：**否决**「`auto-reported` 继续作为人工 issue 的长期接入契约」，推荐**三标签分层 + 兼容窗口**的收敛形态 —— `needs-proposal` = 唯一对外入队票据；`auto-reported` = 来源/历史标签 + legacy 兼容入队分支（**handler 永不移除**）；`triage-in-progress` = 现状，且**不得**被 CI 用作过滤排除条件。裁定已固化为 **ADR-0070**（`docs/adr/ADR-0070-issue-queue-label-contract.md`，状态 Draft）⇒ 本稿的标签消费项实现须对齐该 ADR 的 D2 / D4 / D5 / D6。

**据此，标签收敛项（摘 `auto-reported`）从本 change 拆出**，另案立项（backlog：close-issue-label-consumption-contract）。拆分理由（**技术前提被推翻**，非范围偏好）：
- 本 change 原先据 metis D-9 写的「标签动作必须留在 `_handle_issue` 内 ⇒ 天然被 dry-run 跳过」**只在本地跑脚本时成立，在 CI 下不成立** —— CI 的 `.rddf/state/` 被 `.gitignore:10` 忽略 ⇒ 跨 run 无 state；workflow 的 commit/push 在 Python **退出之后**的独立步骤（`.github/workflows/issue-auto-handler.yml:40-48`）；而 `_handle_issue` 内加 `triage-in-progress` 会触发 `on: issues: [labeled]` ⇒ 同 concurrency group 且 `cancel-in-progress: true`（`:16`）⇒ **新 run 取消仍在跑的旧 run**。⇒ 在 push 前摘掉入队标签 = 「已摘票但稿未 push 就被取消」⇒ **稿永久丢失**（issue 上留着建稿评论与 `triage-in-progress`，master 上无稿）。
- 摘 `auto-reported` 的判据在 mock 单测下**测不出**该竞态（`tests/unit/test_issue_auto_handler.py:213-215` 对非 `issue list` 调用静默返回 `"{}"`）⇒ 单测会绿而线上丢稿 ⇒ 「标签动作留在 `_handle_issue` 内 + 补 3 条单测」这条路线本身不成立。
- 同类半失败放大器（同源、不在本 change 范围）：workflow 的 commit 步骤**无 `if: always()`** ⇒ 单个 issue 失败（`_handle_issue` 的 `except` 只捕 `RuntimeError`/`OSError`/`ValueError`（`:248`）⇒ `subprocess.TimeoutExpired` 会炸穿整批）⇒ **本批已建的全部稿不提交**，下一轮 fresh checkout 上 `check_dedup` 查无此稿 ⇒ 全部重跑并重复发 bot 评论。

⇒ **本 change 的 AC 不含任何标签动作**；「已消化 issue 不再被 6h cron 反复扫到」这一目标由**另案（backlog：close-issue-label-consumption-contract）** 承接（该案须一并处理：入队票据与来源标签分离、`cancel-in-progress: false`、消费动作后置到 push 之后、commit 步骤失败仍提交 scaffold）。

## Impact

- MUST NOT: 不得改变 `roadmap-meta.yaml` 既有键的语义 —— `roadmap:` 块内的 `phase / category / priority / change_type / gate_checklist / cross_phase_deps / manual_deps / manual_blocks / parent_feature / category_validation` 全部原样保留（新增的两个键在**顶层**，与该块平级）。
- MUST NOT: 不得让 close hook 的失败阻断归档主流程 —— `_lib/archive.sh:1589` 的 `|| true` 容错必须保留。
- MUST NOT: 不得让「无 issue 关联」被写成「有关联但列表为空」（`issue_refs: []`），也不得让 `gh_repo` 缺省成硬编码仓后对错误仓发 close。
- MUST NOT: 不得修改 `docs/adr/**`（ADR-0027 §6 / §7 的契约表述正确，本次是实现缺口；ADR 变更须走 architect 角色，不在本提案的实施面内）。
- 改动面：`skills/propose/scripts/propose_change.py` + `skills/rdd-builder/scripts/generate_full_proposal.py` + `skills/rdd-builder/scripts/phase3_archive.sh` + `tests/unit/**` ⇒ 4 个实现/测试面（D-1 / D-2 纳入项带来的 canonical 与 lightweight 两处落点；标签收敛项已拆出 ⇒ **不含** `tools/issue_auto_handler.py`），**无新增依赖**、无 schema 变更、无 CLI 参数变化。
- 兼容性：`roadmap-meta.yaml` 顶层新增 2 个**可选**键 ⇒ 存量 change（改动前生成的、无这两个键）行为完全不变（close hook 仍 no-op）⇒ **存量 issue 不会被误关**。
- 风险：`gh_repo` 来自 improvement 稿 frontmatter（可被手写篡改）⇒ 若为 `owner/repo` 形态但指向错误仓，仍可能对错误仓发 close。缓解：形态校验（`^[^/:]+/[^/:]+$`）+ 传播时打日志（写出哪个仓 / 哪个 issue），并保留 close hook 侧既有的权限探测。
- 风险（**不回流**）：improvement 的 frontmatter 若在 change 创建**之后**才补写 `issue_ref` / `gh_repo` ⇒ 已生成的 `roadmap-meta.yaml` **不会回溯**（无同步机制）⇒ 须在立项**前**补齐 frontmatter；本 change 不引入回填机制。
- 风险（**本 issue 自身能否闭环**）：#16 的 improvement 稿 frontmatter 已是 `issue_ref: 16` + `gh_repo: chisuhua/rdd-workflow` ⇒ 本 change 落地后，若 #16 对应的 change 走 canonical P0 路径立项，其 `roadmap-meta.yaml` 会带 `issue_refs: [16]` ⇒ 归档时 close hook 读到非空 refs ⇒ 可闭环。⚠ 但 #16 若走的是**存量** change（在本 change 落地**之前**已立项）⇒ 其 `roadmap-meta.yaml` 无顶层键 ⇒ 仍不闭环 ⇒ **本 change 不保证 #16 已存在的 change 被自动关闭**。
- 已知不一致（**不在本 change 范围**，仅登记）：`RDDF_REPORT_CLOSE_ON_ARCHIVE` 两处判定**不等价** —— `_lib/archive.sh:1906` 只判 `= "no"`（大小写敏感），`_lib/close_issues.py:64` 认 `0/false/no/off`（`.lower()`）⇒ 设为 `NO`/`off` 时两处行为不同；另 ADR-0027 §6.1 / §6.3 的代码骨架仍写已删路径（`skills/_lib/close_issues.sh` / `guide-ship`）⇒ 文档漂移。两者均**另案**处理（backlog：close-issue-env-var-parity；backlog：adr-0027-skeleton-path-refresh）。

## Acceptance

- [ ] **AC-1**（写入形态）`skills/propose/scripts/propose_change.py` 的**两处** `roadmap-meta.yaml` 写入（骨架分支 + 完整分支）在来源 improvement frontmatter 带 `issue_ref: 16` + `gh_repo: acme/fork-repo` 时，都产出**顶层** `issue_refs: [16]` 与 `gh_repo: acme/fork-repo`；判据 = 立项后 `grep -nE '^(issue_refs|gh_repo):' openspec/changes/<name>/roadmap-meta.yaml` **恰好命中 2 行**，且 `grep -cE '^  +(issue_refs|gh_repo):' openspec/changes/<name>/roadmap-meta.yaml` == 0（`roadmap:` 块内的缩进键不计入）。⚠ **判据按 stdout 数值比对，不按退出码**（`grep` 无匹配时退出码为 1 ⇒ 按退出码判定会在 `set -e` 下假红）；⚠ **刻意用非缺省仓 `acme/fork-repo`**（读侧 `_lib/close_issues.py:168` 的硬编码缺省是 `chisuhua/rdd-workflow` ⇒ 用缺省值断言则「`gh_repo` 根本没写」也过 ⇒ 无判别力）。
- [ ] **AC-2**（读侧贯通）用 AC-1 产出的 `roadmap-meta.yaml` 驱动 `_lib/close_issues.py::_load_issue_refs("<name>", ".")`，返回值为 `([16], "acme/fork-repo")`（当前为 `([], "chisuhua/rdd-workflow")`）；判据 = 单测断言该返回值。
- [ ] **AC-3**（无关联零影响）来源 improvement **无** `issue_ref` 时，立项产出的 `roadmap-meta.yaml` 中 `grep -cE '^(issue_refs|gh_repo):'` == 0，且全文不含 `issue_refs: []`；归档时 close hook 仍为 no-op、不打印告警。
- [ ] **AC-4**（存量兼容）改动后本仓**既有**的 `openspec/changes/*/roadmap-meta.yaml` 不被回填顶层键（改动集不含这些文件），close hook 对它们的返回值仍为 `([], "chisuhua/rdd-workflow")` ⇒ 存量 issue 不会被误关。⚠ **机判命令口径** = 变更文件集合 `git diff --name-only <base>…<head> -- 'openspec/changes/**/roadmap-meta.yaml'` 输出为空（**不含**未跟踪文件，故须并列 `git ls-files --others --exclude-standard -- 'openspec/changes/**/roadmap-meta.yaml'` 同样为空）；「顺手回填存量」**不在本 change 范围**（属越界）。
- [ ] **AC-5**（形态回归）存在回归用例断言 `issue_refs` 位于 yaml **顶层**而非 `roadmap:` 块内（防止后续重构把键挪进块内 ⇒ 现象回到本 issue 的静默 no-op）；且断言**骨架分支与完整分支写出的顶层两键形态等同**（同一份 helper 产物 ⇒ 键序、缩进、类型均一致）。
- [ ] **AC-6**（次生已拆出 · 本 change 不做标签动作）本 change 的改动**不含任何标签动作** —— `tools/issue_auto_handler.py` **不被本次改动触及**（`git diff --name-only <base>…<head>` 输出中无该路径），`auto-reported` / `triage-in-progress` 标签的增删行为与改动前完全一致；判据 = 变更文件集合中不含 `tools/issue_auto_handler.py`，且既有 `tests/unit/test_issue_auto_handler.py` 全绿。⚠ 理由见「标签语义取舍」段（摘标签的技术前提在 CI 下不成立 ⇒ 该项另案 backlog：close-issue-label-consumption-contract）。
- [ ] **AC-7**（回归门）`./test.sh --quick` 全绿；`./test.sh --full --regression` 的 KNOWN_FAILURES baseline 对比**无新增失败**（本仓 AGENTS.md「Archive 前全量回归门」为强制项）。
- [ ] **AC-8**（canonical 主路径，D-1 纳入项）走 canonical P0（`skills/rdd-builder/scripts/phase0_approval.sh` → `generate_full_proposal.py`）立项的 change，其 `openspec/changes/<name>/roadmap-meta.yaml` **存在**且带**顶层** `issue_refs: [16]` + `gh_repo: acme/fork-repo`；判据 = 立项后 `grep -nE '^(issue_refs|gh_repo):' …/roadmap-meta.yaml` 恰好命中 2 行，且 `_load_issue_refs("<name>", ".")` 返回 `([16], "acme/fork-repo")`；归档后该 issue 变 CLOSED。
- [ ] **AC-9**（lightweight 双模式，D-2 纳入项）`skills/rdd-builder/scripts/phase3_archive.sh` 的 inline 分支在 `openspec archive` 之后**调用** `close_issues_for_change`（与 worktree 模式 `_lib/archive.sh:1589` 同一函数）；判据 = 集成用例断言该分支路径下 close hook 被调用且目标 issue 被 CLOSED（当前为否）。
- [ ] **AC-10**（容错 · 缺失/非法来源）来源 improvement **缺失** / **无 frontmatter** / **只有正文 `**issue_ref**` 而无 frontmatter `issue_ref`** ⇒ **两个键都不写**（不抛异常、不阻断立项、不回落硬编码仓）；`issue_ref` **非数字 / 带引号 / 为 0 / 负值** ⇒ 跳过传播（同上）；`gh_repo` **为空串 / 多段斜杠 / 缺仓名 / 非 `owner/repo` 形态** ⇒ **两个键都不写**（不回落 `chisuhua/rdd-workflow` 缺省仓）；判据 = 单测逐条覆盖上述形态，断言 `roadmap-meta.yaml` 中 `grep -cE '^(issue_refs|gh_repo):'` == 0。
- [ ] **AC-11**（传播源口径）传播**只读 frontmatter**（`issue_ref` / `gh_repo`），正文里的 `**issue_ref**` / `**gh_repo**` **不参与传播**；判据 = 单测构造「frontmatter 无 `issue_ref` 但正文有 `**issue_ref**: 16`」的 improvement ⇒ 断言两个键都不写。
- [ ] **AC-12**（派生名场景）change 名由 `--from-improvement` 派生（与 improvement 名不同）时，传播源**按 improvement 名**定位（不是按 change 名）⇒ 仍能读到 frontmatter 的 `issue_ref` / `gh_repo` 并写出两个顶层键；判据 = 单测以「change 名 ≠ improvement 名」的组合断言 `_load_issue_refs` 返回非空 refs。

## 上游 Issue 原文

**title**: close hook 恒 no-op：issue_refs 无写入方 ⇒ 关联 issue 归档后永不被自动关闭

<!-- 引用自 https://github.com/chisuhua/rdd-workflow/issues/16 (2026-12-28) -->

## 现象

上游「issue → 改进提案 → 归档 → 自动关闭 issue」这条闭环（ADR-0027 §6）**在归档那一步断掉**：与 change 关联的 GitHub issue 归档后**永不被自动关闭**。

## 事实链（逐条可核）

1. **close hook 已实现且已接上**（2026-08-24 的 `fix-adr-0027-close-hook-dead-code` 修过「读 pre-move 路径」那个死代码）：
   - `_lib/archive.sh:1589` → `close_issues_for_change_hook "$name" "$main_root" || true`
   - `_lib/archive.sh:1902` → `_lib/close_issues.py:46 close_issues_for_change()`
   - 读 `openspec/changes/<name>/roadmap-meta.yaml` 的 **`issue_refs`**（复数）+ `gh_repo`
     （`_lib/close_issues.py:129 _load_issue_refs`，带 archive 后日期前缀路径兜底）
2. **但 `issue_refs` 没有任何写入方**：
   - `roadmap-meta.yaml` 的**唯一**写入方是 `skills/propose/scripts/propose_change.py`（`:299` 骨架分支 / `:434` 完整分支），两处都只写 `roadmap:` 块 —— `phase / category / priority / change_type / gate_checklist / cross_phase_deps / manual_deps / manual_blocks / …`，**没有 `issue_refs`**。
   - 全仓 `grep -rn "issue_refs"` 只命中**读方**（`_lib/close_issues.py`、`skills/add-improve/scripts/from_issue.py` 的 dedup 扫描）与文档 / 测试。
3. **issue↔提案的关联只存在于 improvement 稿的 frontmatter，且是单数字段**：
   - `skills/add-improve/scripts/from_issue.py:196` 写 `issue_ref: {issue_num}` + `gh_repo: {gh_repo}`（落在 `.rddf/improvements/<name>.md` frontmatter）
   - close hook 读的是 **change 层**的**复数** `issue_refs` —— **字段名不同、层级不同**，中间**没有任何一跳做这个传播**。
4. ⇒ 归档时 `_load_issue_refs` 恒返回 `[]` ⇒ close hook 恒 no-op ⇒ **issue 永不被关闭**。
   ⇒ 这对**所有** issue 驱动的 change 都成立（`add-improve --from-issue` 这条标准路径同样如此），不是某条支线的缺陷。

## 影响

- issue 永久挂 open：上游 `issue-auto-handler` 给它加了 `triage-in-progress` 标签，但**不移除 `auto-reported`** ⇒ 每 6h 的 cron 兜底会反复扫到它（dedup 保证不重复建稿，但 issue 状态永不变）。
- 「提案已实施 ⇒ issue 自动关闭」这条**用户可感知**的闭环缺失：提 issue 的人一直收不到"已解决"的信号。
- 第三方仓更糟：`_load_issue_refs` 的 `gh_repo` 缺省是**硬编码** `chisuhua/rdd-workflow` ⇒ 即使有 `issue_refs`，也会去**错误的仓**尝试 close。

## 建议改法

**a. 补那一跳传播（核心）**

写 `roadmap-meta.yaml` 时，若来源 improvement 的 frontmatter 带 `issue_ref` / `gh_repo` ⇒ 一并写进去。

- 落点：`skills/propose/scripts/propose_change.py`（`roadmap-meta.yaml` 的唯一写入方，两处 write 都要改）。
  该文件 `:299` 附近**已经在读** `.rddf/improvements/<name>.md` 取 `**类型**`（change_type）⇒ 同一处扩展读 `issue_ref` / `gh_repo` 即可。
- ⚠ **字段位置**：`_load_issue_refs` 用的是 `data.get("issue_refs")` / `data.get("gh_repo")` ⇒ 必须是 **yaml 顶层**键（与 `roadmap:` **平级**），写进 `roadmap:` 块里读不到。
- close hook 已有实现 + 权限探测（当前 gh 对目标仓无写权限时降级为「请手工关闭」提示）⇒ 传播一到位即自动闭环。

**b. 标签收敛（次生）**

`tools/issue_auto_handler.py` 处理完把 `auto-reported` **摘掉**（`triage-in-progress` 已加）⇒ issue 不再被 6h cron 反复扫。

> **编者注（planner 2026-12-29）**：本条**已拆出本提案**，另案承接（backlog：close-issue-label-consumption-contract）。拆出理由 = 技术前提在 CI 下不成立（详见上方「标签语义取舍」段）：在 push 前摘掉入队标签会与 CI 的 `cancel-in-progress: true` 竞态叠加，导致「已摘票但稿未 push」⇒ 稿永久丢失；且该判据在 mock 单测下测不出。**上面这段是上游 issue 的原始建议文字，未作改写**；本提案的实际范围以 `## 范围` 段为准。

## 复现 / 验证口径

- 造一个带 `issue_ref: N` frontmatter 的 `.rddf/improvements/<name>.md` → 用 `add-improve --from-issue N` 或 `propose` 立项 → 检查生成的 `openspec/changes/<name>/roadmap-meta.yaml` **顶层**有没有 `issue_refs` ⇒ 当前必然没有。
- 归档该 change ⇒ 观察 `gh issue view N --repo <target>` 的 state ⇒ 当前必然仍是 OPEN。
- 修完后：同一流程 ⇒ 顶层出现 `issue_refs: [N]` + `gh_repo: <target>` ⇒ 归档后 issue 变 CLOSED（无写权限时给出「请手工关闭」提示）。

## 备注

本 issue 由 `~/.config/opencode` 的 issue→提案通道起草（该通道只补全 CI 已建的占位稿；关联信息落在 improvement 稿 frontmatter 的 `issue_ref` / `gh_repo`）。

