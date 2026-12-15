---
优先级: P2
来源: 2026-12-14 在用 spoke 仓（HydraForge）实测 —— ai-context-bootstrap 要求往 AGENTS.md 注入「Layer
  0 协议块」，但该仓的 AGENTS.md 是 agent 运行时契约且带 400 行硬顶（本仓 ADR-0093 定的 ratchet），注入即破顶 ⇒ 该仓只能永久保留这条
  WARNING；同类问题还有 roadmap.md 缺失（其唯一写入方会改写 AGENTS.md）
阶段: phase-4
分类: core-impl
类型: feature
主题: rdd-workflow
依赖: 无（新增 per-repo 模式开关，默认行为不变）
roadmap_ref:
  project_id: 多方对称 + 回归 (P1-P3, 后续)
  phase: phase-4
状态: "✅ **已完成并归档**（2026-12-15 归档） · 原记录：已批准（2026-12-14 · planner 批次审查通过 + 修订（落点改为 project.yaml / 砍掉 external 只留 disabled）· metis 真审查 1 轮）"
---

**优先级**: P2 | **来源**: 2026-12-14 spoke 仓实测（注入目标文件受该仓 own 治理约束） | **阶段**: phase-4 | **分类**: core-impl | **类型**: feature

**主题**: ai-context-bootstrap 假定 AGENTS.md 可被追加 ⇒ 与「AGENTS.md 有自己的内容契约」的项目正面冲突

## metis 结论（planner 阶段固定审查者 · 批量 1 轮 · 覆盖本批 10 份草稿）

| # | metis finding | 处置 |
|---|---|---|
| M6-1 **落点冲突（阻断级）** | `.rddf/config/**` 被 `docs/architecture/agent-role-alignment.md:57,111` 定为「rdd 不读不写不校验」的外部工具区，`RDFF_LAYOUT` 的 `config` 条目 `read_by/write_by = external-tool` ⇒ 草稿让 rdd 读取 `.rddf/config/ai-context.json` 与文档冲突 | **采纳（改落点）**：改走 **`.rddf/project.yaml` 的 `doctor.ai_context:` 命名空间**（`project.yaml` 在 `RDFF_LAYOUT` 里 `read_by=rdd, write_by=user` ✅；读法照抄 `v4_residue_check.py:229-250` 的 `doctor:` 命名空间先例）。⚠ **不得**回退到 `.rddf/config/` |
| M6-2 **隐藏意图：不是「开关」而是「写者/消费者口径分叉」** | 草稿的真正问题是「**fix_hint 不可执行**」；而 `ai_context_bootstrap_check.py:6-7` 明写「calls the same detection logic that `rddf setup ai-context` uses」⇒ **配置只影响诊断、不影响写入 = 写者与消费者口径分叉**（与 `fix-arch-audit-adr-pattern-hardcoded` 同病）。`disabled` 开关还会让「该项目其实没部署 Layer 0」这件事**永久不可见** | **采纳（范围收窄）**：**只做 `disabled` + 必填 `reason`**，**砍掉 `external`**（external 要定义「carrier 非空 / sentinel 语义」才有意义，收益低）；并把「写侧分叉」显式记为架构警示 + **另案（backlog：ai-context-check-vs-setup-writer-divergence）** |
| M6-3 **抑制范围未写死** | 只 gate「有文件无块」的 WARNING 分支，还是也 gate「无配置文件」与「部分部署 INFO」？ | **采纳**：定案为**只 gate「有文件无块」这一条 WARNING 分支**（HydraForge 命中的就是它）；其余两条分支**不动** |
| M6-4 **AC-3 恒真 + 文案条款不可机判** | AC-3 自相矛盾（planner 已发现）；「fix_hint 同时列出两条路」是文案条款 | **采纳**：AC-3 拆两条 —— ① findings 的**集合与严重度**与改动前相同；② **fix_hint 同时包含两个关键词**（`rddf setup ai-context` 与 `doctor.ai_context`）⇒ 文案变更变成可机判 |
| M6-5 **缺 fail-closed** | 配置 JSON 坏 / `layer0` 值越界 / `reason` 为空 ⇒ 必须报「配置非法」，不能静默 disabled（fail-open） | **采纳**：新增 **AC-4（fail-closed）** 三条 |
| M6-6 **边界** | `disabled` 与「配置文件已含 sentinel」同时成立时的优先级；`layer0=external` 的 carrier 路径穿越（若保留 external）；branch 3 的 INFO 在 disabled 下是否仍出现 | **采纳**：优先级写死为「**sentinel 在场即 healthy，不报**」；branch 3 的 INFO **不受**本开关影响（只 gate branch 2）；external 已砍掉 ⇒ 路径穿越随之消失（理由写在 Impact） |

## Why

`ai-context-bootstrap` 的判据是「AI 配置文件里必须有 Layer 0 块」，fix_hint 直接建议 `rddf setup ai-context`。对多数项目合理；但对把 `AGENTS.md` 当**工程契约**维护的项目不成立：

- HydraForge 的 `AGENTS.md` 由 ADR-0093 定位为「agent 运行时契约 + 入口索引」，**不承担**流水账/判据正文/操作手册，且有 400 行硬顶 + 只减不增的 ratchet（`tools/check_agents_md_shape.py`）。
- 往它里面注入一段 Layer 0 协议块 ⇒ 直接撞硬顶，且违反「该文件只写契约」的划分。
- 同一族的 `roadmap.md` 缺失警告也是这个结构：`rdd-planner` 的 roadmap 写入方会改写 `AGENTS.md` ⇒ 该仓选择不建 roadmap.md 以守住契约。

本仓实测：169 条 WARNING 里 1 条是 `ai-context-bootstrap`（「找到 1 个 AI 配置文件但均无 Layer 0 块」），它对用户是**不可执行建议** —— 照做就破自己的治理红线。

## What Changes

1. 新增 per-repo 模式配置（**单一开关**）：
   - `.rddf/project.yaml` → `doctor.ai_context: {layer0: "disabled", reason: "<why>"}`：显式声明本项目不使用该机制（**必须带 reason**，与 deferral 豁免的「理由写在独立行」同精神）；
   - **Rejected alternative**：`layer0: external` + `carrier`（原草稿的第一选项）—— 需要额外定义「carrier 非空 / carrier 含 sentinel」的可判定语义（判据弱），且放大「配置只影响诊断、不影响写入」的口径分叉 ⇒ 否决（理由见下方 Impact 的架构警示）；
   - ⚠ **2026-12-14 planner 复核（metis M6-1 / M6-2，范围收窄）**：
     ① **落点改为 `.rddf/project.yaml` 的 `doctor.ai_context:` 命名空间**（**不是** `.rddf/config/ai-context.json` —— 该目录是「rdd 不读不写不校验」的外部工具区）。
     ② **砍掉 `external` 模式，只保留 `disabled`**：`external` 需要额外定义「carrier 非空 / carrier 含 sentinel」的可判定语义（收益低、判据弱），且它把「配置只影响诊断、不影响写入」的口径分叉放大 ⇒ 本稿收敛为**单一开关**：`doctor.ai_context: {layer0: disabled, reason: "<why>"}`。
     ③ **抑制范围**：只 gate「**找到 AI 配置文件但均无 Layer 0 块**」这一条 **WARNING** 分支；「未找到 AI 配置文件」（WARNING）与「部分部署」（INFO）两条分支**不动**。
     ④ **优先级**：配置文件已含 sentinel ⇒ 判 healthy（不报），与 `disabled` 同时成立时以 sentinel 在场为准。
2. 无该配置 ⇒ 行为与今天完全一致（默认仍要求 Layer 0 块）。
3. finding 的 `fix_hint` 同时列出两条路（注入 / 在 `project.yaml` 里显式声明 `doctor.ai_context.layer0: disabled`），不再只给一条会在某些项目里破线的建议。

## 验收标准

- [ ] **AC-1（disabled 模式，先红后绿）** `project.yaml` 写 `doctor.ai_context: {layer0: disabled, reason: "<非空>"}` ⇒ 该 category 的「**有文件无块**」WARNING **不再出现**；同一项目里另一条分支（「未找到 AI 配置文件」）的行为**不变**。
- [ ] **AC-2（reason 必填，防「一行空配置静默关检查」）** `layer0=disabled` 但 `reason` 为 `""` / `"   "` / 键缺失 ⇒ **仍报**，且报的 category 仍是 `ai-context-bootstrap`（**不是**新 category —— 否则「旧断言 0 条」会被新 category 骗过）。
- [ ] **AC-3（默认不变，拆两条可机判）** ① 无配置 ⇒ findings 的**集合与严重度**与改动前**逐条相同**（**唯一允许的差异**是 fix_hint 文案）；② **fix_hint 同时包含两个关键词**（`rddf setup ai-context` 与 `doctor.ai_context`）⇒ 把「文案变更」变成可机判断言。
- [ ] **AC-4（fail-closed）** `project.yaml` 解析失败 / `layer0` 取值不在允许集合内 ⇒ **报「配置非法」**（不得落到 healthy，也不得落到 disabled）。
- [ ] **AC-5（roadmap 同族不被夹带）** 本提案**不**改动 `layout.missing-required`（`roadmap.md`）的判据；若实施时发现需要同一格式的开关，**另案（backlog：layout-missing-required 同族开关）**（避免一条提案承载两个独立决策）。
- [ ] **AC-6（判别力自证）** 删掉本提案的开关读取逻辑 ⇒ AC-1 的用例**必须变红**（WARNING 重新出现）。

## Capabilities

- **doctor 侧**：Agent 上下文引导从「必须注入 AGENTS.md」变为「注入 / **显式声明关闭（必带理由）**」两态；关闭必须留理由。
- **不改**：Layer 0 块的内容定义、其它 category、`rdd setup ai-context` 的写行为（配置只影响**诊断**）。

## Impact

- **行为面**：声明 `disabled` 的项目少 1 条不可执行的 WARNING（HydraForge 实测 169 → 168）；未配置项目零变化。
- **风险**：`disabled` 会成为「一键闭嘴」入口 ⇒ reason 非空（AC-2）+ 默认不启用 + fix_hint 仍给出两条正确路径（AC-3）+ 非法配置 fail-closed（AC-4），是四道闸。
- **不在本提案**：Layer 0 协议本身的内容/版本演进；`rdd setup ai-context` 的写入路径（**硬边界**：本提案只改诊断面，若实施期发现写侧必须同步 ⇒ **另案（backlog：ai-context-check-vs-setup-writer-divergence）**，不在本稿顺带修）；`external` 模式（收窄理由见 What Changes 的 Rejected alternative）。
- **架构警示（2026-12-14 planner 复核 / metis M6-2）**：`ai_context_bootstrap_check.py:6-7` 明写该 check 与 `rddf setup ai-context` **共用同一套检测逻辑** ⇒ 本提案只改**诊断侧**，**写侧分叉**（「诊断说已关闭、写入仍注入」）的风险由 **另案（backlog：ai-context-check-vs-setup-writer-divergence）** 承接。
- **回滚**：新增配置解析 + 分支，回退即回到「必须注入」。
