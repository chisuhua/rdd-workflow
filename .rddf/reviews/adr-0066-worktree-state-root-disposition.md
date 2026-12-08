# ADR-0066 审稿记录

- **对象**：`docs/adr/ADR-0066-worktree-state-root-disposition.md`（Status = Proposed）
- **审稿流程**：oracle（第 1 轮）→ critic（第 1 轮，**不可用**）→ 内置自检
- **结论**：ADR 保持 **Proposed**，**未转 Accepted** —— critic 未完成，不满足「ADR 完成的标志」第 2 条

## oracle 第 1 轮

**判定：REJECT**（4 节结构返回；事实断言已逐条核对为真）

| # | oracle finding | 处置 |
|---|---|---|
| 1 | 「state-only」名不副实：`write_arch_handoff.sh:52-80` 的 reflect / `safe_recompute_planner_feedback` 用同一 root 读写 | ✅ Decision 1 增加「四个写入落点」表（handoff / quality report / planner-feedback / friction log）+ `safe_recompute_planner_feedback` 拆 `(artifact_root, state_root)` |
| 2 | Python 门单根签名（`verify(project_root)` 的 `ctx` 只有一个键） | ✅ Decision 1 末段要求 `verify` 双根；V-1 明确「只拆 bash 变量 ⇒ 本条红」 |
| 3 | 消费者名单不完整（`rdd-planner/SKILL.md:242,251` 相对 cwd；`rdd-arch/SKILL.md:147` + `:235/294/431`） | ✅ Decision 5 消费者表 + V-12 |
| 4 | `adr_count` 无消费者比对；`version==1` vs 写者 `version:3` 永久 warning | ✅ Decision 3 的 `adr_fingerprint` + V-7；version 冲突登记为既有缺陷（独立立项） |
| 5 | 「A 树裁决 + B 树状态」 | ✅ `.arch-quality-report.json` 落 `state_root`（Decision 1 表） |
| 6 | Decision 2 路径判据假阴/假阳；`PROJECT_ROOT` 是 skill 自设变量，不能当逃生阀 | ✅ 改为 OR 判据（路径前缀 / branch `openspec/*` / 树内 change 目录）+ 独立开关 `RDDF_ALLOW_WORKTREE_STATE=1` + V-4/V-6 |
| 7 | `state_root` 解析权威未点名，与 `_resolve_project_root_contract.yaml` 的 RDDF 优先冲突 | ✅ Decision 1 点名 `_resolve_project_root`；Decision 2 增加「`state_root != main_repo_root` ⇒ 拒绝」 |
| 8 | submodule 自身是 worktree（`_lib/worktree.sh:76-81` 绕过归一）；同 phase 内 sessions.json 分居 | ✅ Decision 4 两条组合登记 |
| 9 | V-9 不可判；V-4/V-8 需可机判 | ✅ V-10 改为「最终内容与 revision 等于后一个写者」；V-4/V-11 改成可观察断言 |
| 10 | 选项 2 的否决理由过强 | ✅ 备选表改为「没有跨树语义合并」（语义错，不是可见性问题） |

oracle 10 条全部处置，无遗留。

## critic 第 1 轮：不可用

- 调用返回：`Model unavailable: commandcode/minimax/minimax-m4`
- 按「审查调用失败不重试」（一次失败即降级，不换模型重试）**未重试**。
- 后果：**ADR 不满足完成标志**（oracle + critic 双审），保持 `Proposed`。

## 内置自检（arch 档判据摘要逐条）

**BLOCKER 四类**

| 判据 | 结论 |
|---|---|
| 与已签批 ADR 冲突且未走取代流程 | 通过：ADR-0033（submodule 自身根）一致；ADR-0064 Decision 2 的分歧在 Decision 4 **显式登记**；`_resolve_project_root_contract.yaml` 的 RDDF 优先在 Decision 1 点名、Decision 2 兜住；已归档 `fix-worktree-state-write-target`（mixed 守卫）范围不重叠 |
| 决策缺备选方案 / 取舍理由 / 回滚路径 | 通过：备选 7 行（每行结论 + 理由）；「后果 / 代价」章末补**回滚路径**（撤销双根拆分 + 增量字段可忽略 + 无数据迁移） |
| 文档内自相矛盾 | 通过：`PROJECT_ROOT` 不作逃生阀（Decision 2 + V-6 一致）；`state_root` 用 resolver 但必须等于 `main_repo_root`（Decision 1 + Decision 2 一致） |
| 把未决问题写成已决 | 通过：submodule-worktree 缺口（Decision 4-1）、`version==1` 缺陷、session 层统一均写「未修 / 另案」 |

**SHOULD_FIX 六类**

| 判据 | 结论 |
|---|---|
| 决策陈述被稀释（正文 >250 行且决策占比 < 一半） | 通过：180 行；决策 + 备选 + 后果 ≈ 110 行 |
| 过程日志混入 | 通过：oracle 修订映射已移出正文（本记录持有）；正文只留「五个失败模式」的事实陈述 |
| 缺独立「后果 / 代价」章 | 通过 |
| Verification 只写实测日志 | 通过：V-1..V-12 全是前瞻判据 |
| 元数据头膨胀 | 通过：Status 行精简为一行，无版本史 |
| 一篇 ADR 承载多个独立决策点 | 通过：Decision 1-4 是同一决策（state 根处置）的实现约束；Decision 5 已改名为「影响面约束」 |

## 机器门

- `bash skills/rdd-arch/scripts/adr_shape_check.sh` ⇒ ✓
- `python3 _lib/adr_index_generator.py --check` ⇒ OK
- `rddf doctor --gate structural` ⇒ 0 CRITICAL（arch-audit 的 1 条 warning = Proposed 非终态，预期）

## 待办（交用户裁决）

- critic 不可用导致 ADR 停在 `Proposed`。可选：① 等 critic 模型恢复后补审再转 Accepted；② 用户接受「oracle 单审 + 内置自检」，由用户口令批准转 Accepted（记录豁免原因）；③ 换可用的审查模型重跑（需用户明确授权换模型）。

---

## 收口记录（2026-12-08 · 转 Accepted）

**用户裁决**：critic 连续不可用（`Model unavailable`），用户明确批准「oracle 单审 + 内置自检」豁免，ADR-0066 转 **Accepted**。

**豁免的可观测代价**（不隐瞒）：
- 没有第二双眼睛审「与既有 ADR/契约的冲突面」；本记录中的内置自检结论是唯一替代。
- 段 A 实施期实际发现的三个契约缺口（见下）说明这道审查并非可省——它们由实现与测试兜住了，但本应由 critic 提前指出。

**段 A 实施结果（`align-arch-state-root-in-worktree`，已归档）**：

| ADR 判据 | 交付情况 |
|---|---|
| V-1 三角色 + 双根门 | ✅ AC-1 / AC-3（AC-3 为 partial：gate 层 strict 未单测） |
| V-2 四个写入落点 | ✅ AC-2（friction log 的存在性由引擎语义决定，落点已保证） |
| V-3 持久 worktree 归一 | ✅ AC-2 |
| V-4 change worktree 拒绝（含假阴/假阳） | ✅ AC-4 / AC-5 |
| V-5 state_root 非 canonical | ✅ AC-6 |
| V-6 逃生阀 | ✅ AC-7（partial：PROJECT_ROOT+持久 worktree 场景未单测） |
| V-7 artifact 读根不回归 | ✅ AC-3 / AC-17（fingerprint 检测留段 B） |
| V-8 幂等 + revision | ✅ AC-10 |
| V-9 写失败不回落 | ✅ AC-9 |
| V-10 并发确定性 | ❌ 段 B |
| V-11 submodule 语义 | ❌ 段 B |
| V-12 消费者对齐 | 部分：`arch status` ✅ AC-13；planner 两条 ❌ 段 B |

**实施期新发现（本 ADR 的契约缺口，由实现兜住）**：
1. `write_arch_handoff_env.py` 的 `_repo_root` 原为 `parent.parent.parent`（= `skills/`），无法 `import skills.*`；已改 `parents[3]`。三安装布局中只有源码布局被验证（AC-14 partial）。
2. `_check_handoff_actionable` 的 `version == 1` 与写者 `version: 3` 冲突导致永久 warning —— 已在本 change 修（接受 1 与 3），从「已登记缺陷」变为「已修」。
3. sourced 函数不能 `exit`（会杀调用方 shell 并跳过 `rddf_session_hook_close`）—— 用 `return 3` + 调用点 `|| exit 3`，AC-8 有机判断言。

**段 B 的验收项**（本 ADR 的 V-10 / V-11 / V-12 剩余部分）：fingerprint 检测（`artifact_root` + `adr_fingerprint` + 消费侧告警）、并发确定性、submodule 两条路径断言、`rdd-planner/SKILL.md:242,251` 的读路径。

---

## 段 B 收口（2026-12-08 · `align-arch-state-root-diagnostics` 归档后回填）

**段 B = `align-arch-state-root-diagnostics`**（已归档 2026-12-08；验收 **9 pass / 0 partial / 0 fail**；报告 `.rddf/reviews/align-arch-state-root-diagnostics-verify.md`）。本段是 ADR 元数据「审稿报告」指针所指的**段 B 交付与遗留**落点。

| ADR 判据 | 段 B 交付 | 证据 |
|---|---|---|
| V-7（fingerprint 比对半） | ✅ AC-4 / AC-5：handoff 携带 `adr_fingerprint`，消费者在指纹或 `artifact_root` 不一致时各产生一条**非阻断** notice | `_lib/arch_fingerprint.py`、`tests/unit/test_arch_quality_gate_dual_root.py`、端到端 `run_arch_quality_report` 输出 |
| V-10 并发确定性 | **部分**：跨树 notice 机制已交付（AC-4 / AC-5），但「两棵 worktree 按固定顺序写 ⇒ 最终内容与 revision 等于**后一个**写者」这条**直接断言未写**（段 B 拆解时被换成 notice 类 AC）。行为由「单文件原子写 + `arch_complete_revision` 递增」保证 | `tests/unit/test_arch_quality_gate_dual_root.py`；**断言缺口登记为遗留** |
| V-11 submodule 语义 | ✅ AC-7（**落点与本篇 V-11 / Decision 4-2 的措辞不符 —— 错在 ADR 文本，不在实现**，见下方 errata） | `tests/integration/test_arch_submodule_paths.bats`（4 条，本机真跑未 skip） |
| V-12 消费者对齐 | ✅ AC-8（**粒度较本篇要求粗**：本篇要求「两个读路径各一条断言」，实落 **1 条命令级** bats（默认读空 + resolver 命中两半）） | `tests/integration/test_arch_submodule_paths.bats` 的 planner 读路径用例；`skills/rdd-planner/SKILL.md:242,251` |

**其它遗留（不在本篇范围，登记待裁）**：

1. `_lib/loop/actions.py:350` / `_lib/loop/detectors.py:184` 仍以单根调用 `_read_arch_handoff_paths(project_root)`；段 B 只提供了 `state_root` 关键字（单参零改动），这两个调用点没有 canonical 根信息 ⇒ 未改。
2. V-10 的「两棵 worktree 按序写」直接断言缺失：建议与第 1 条合并为一个小的 change 补齐。
3. 本篇 `ADR:27` / `ADR:118`（背景失败模式 4 / Decision 5 表的「现状：相对 cwd 读」）在段 A / 段 B 后已陈旧 —— **只登记，不修改**（背景与决策表不在本次修订面）。

### errata（本篇文本与代码事实不符之处）

| 位置 | 本篇原文 | 代码事实 | 处置 |
|---|---|---|---|
| `Decision 4-2` / V-11 | 「`rddf_session_hook_close` 写 `sessions.json` 到 superproject」 | `sessions.json` 用 `PROJECT_ROOT`（= `git rev-parse --show-toplevel`）⇒ 落 **submodule 自身根**（`skills/rddf-session/scripts/rddf_session_hooks.sh:492,498,529`）；只有治理 `ledger.jsonl` 用 `_rddf_resolve_state_root` ⇒ superproject（`:502`） | **本篇文本错，实现正确**。判据文本属决策面，事后改判据 = 移动球门 ⇒ 本次不改，另开 errata / change 走审查 |
| 「未决」条目 `version == 1` vs `version: 3` | 「既有缺陷，独立立项」 | `_lib/arch_quality_gate.py:734` 已为 `not in (1, 3)`（段 A 修） | **已闭合（2026-12-08）**：按 oracle 判定的形状 A 处理 —— 正文原句保留 + 句末加勘误指针 + 文末「修订 2026-12-08（段 A / 段 B 交付后的勘误）」段集中记录今日事实；正文行号指针（`:723` / `:183`）是**签批时快照**（已用 `git show 38fca6b8^1` 核对：段 A 之前确实命中那两处） |

### 补充登记（同批，2026-12-08 · oracle 第 2 轮抓出）

| 位置 | 情况 | 处置 |
|---|---|---|
| 背景首句（`:13`） | 「今天两者都用一个 `PROJECT_ROOT` 变量承担三个角色」—— 段 A 已拆成三角色，时间性断言已不成立 | 已勘误（文末修订段第 1 条 + 句末指针） |
| 背景失败模式 4 的 `adr_count` 半句 | **仍字面为真**：`adr_count` 标量至今无消费者与 artifact 集比对（它是 handoff schema 必填字段；`_lib/recommender.py:182-183` 以 `adr_count < 1` 作恢复路由输入，是其唯一非展示用途）；段 B 补上的是**集合**这一半（`adr_fingerprint`） | 修订段明确区分两半，**不**把标量半句标成已覆盖（避免过度更正） |
| Decision 3（`:100`） | 本篇写 `adr_fingerprint` = 「`adr_count` + 排序后 `completed_adr_ids` 的哈希」，实现只哈希 id 集（`_lib/arch_fingerprint.py`） | **登记不改**（决策面）：实现为准，另案 |
| 背景章表格的 `arch_quality_gate.py:70,706` 与 `:723` / `:183` 等行号指针 | 段 A 增行后部分指针已漂移 | 正文保留（**签批时快照**），另案统一刷新 |
| 背景失败模式 3（`:27`）/ Decision 5 表（`:118`） | 「现状：相对 cwd 读」在段 A / 段 B 后已陈旧 | **登记不改**（背景与决策表不在本次修订面），另案 |
| 代码注释 `_lib/arch_quality_gate.py` 的 `_check_handoff_actionable` docstring | 仍写「`version` is 1 (consumer compatibility)」，与实现（接受 1 与 3）矛盾 | **属实现面（builder 域）**，architect 不写 `_lib/**` ⇒ 另案交 builder |

**形状选择（记录）**：本轮采用 oracle 推荐的**形状 A**（正文原句保留 + 句末勘误指针 + 文末修订段），依据 = 本仓 ADR 不可变口径（`docs/architecture/extension-points.md`「ADRs are immutable historical records」；`ADR-0057` / `ADR-0046` 的「头部加指针、不改正文」先例；同型先例 `ADR-0017` 的「Status 前向指针 + 文末修订段」（critic 指出同型不止一处：`ADR-0060` / `ADR-0036` / `ADR-0061` 亦是「正文指针 + 修订段」））。形状 B（就地改写正文）与该口径冲突，已排除。

**backlog 登记**：Status 行已 172 字符（< `ARCH_ADR_STATUS_MAX` 200），行内既有审稿史负担属既有债；本轮范围不动 Status 原措辞 ⇒ 登记 backlog，不在本轮处理。

**闭合复审后的追加登记（2026-12-08）**

| 位置 | 情况 | 处置 |
|---|---|---|
| `rddf doctor` 的 arch-audit 检查（`skills/rdd-doctor/scripts/checks/arch_audit_check.py`） | 仍只接受 `version` 1 / 2，而写者产 `version: 3` ⇒ 用当前写者跑过 arch 的项目，每次 `rddf doctor` 仍报一条 `WARNING: unknown schema version: 3` —— 与本篇「永久 warning」同根因的**滞后消费者**（本仓自身未暴露：其 `.rddf/state/.arch-handoff.json` 是 2026-08-15 的 v2 旧件） | **登记不改**（属实现面 / builder 域），另案；修订段第 2、3 条的「接受 1 与 3」已限定到 `_check_handoff_actionable` |
| 修订段第 2 条括注「消费者接受 1 与 3」 | 原措辞过宽（绝对化断言） | 已限定到具体 check，并指向 doctor 那条另案 |
| 未决章条目句末「。」 | 加指针时被删（与 `:28` / `:155` 不一致） | 已补回 |
