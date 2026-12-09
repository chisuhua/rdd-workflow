# ADR-0067 / ADR-0047 增补 — 审稿记录

- **产物**：`docs/adr/ADR-0067-quick-mode-a-closeout.md`（新）+ `docs/adr/ADR-0047-rdd-quick-bypass-path.md`（增补指针）+ `docs/adr/README.md`（索引）
- **日期**：2026-12-09
- **触发**：user 口令「切 architect，做 ADR-0047 增补（补一句 mode (a) 回收语义 + 指向 ADR-0048），然后 B 立项」
- **review_profile**：`arch`

## 意图检查点（architect 路径）

| 项 | 结论 |
|---|---|
| 意图 | 要解决的问题 = ADR-0047 D7（quick 不接入 iteration.json）与 ADR-0048 §3b（mode (a) 走 openspec archive）字面相反，阻塞 `fix-rdd-quick-closeout-gaps` 立项 |
| 范围边界 | 只定义 mode (a) 的记账收口语义；不改 ADR-0048、不改 ADR-0047 的 D1–D6/D8 字面、不写实现代码、不动 `_lib/**` 与 `skills/**` |
| 是否需 metis 先行 | 否 —— 意图明确、无 ≥2 种合理解读；下游 improvement 已含 metis 第 1 轮 18 条处置（本篇是其架构层解） |

## oracle 第 1 轮：REJECT（10 条 finding）

| # | finding | 核验 | 处置（落 ADR-0067） |
|---|---|---|---|
| F1 | Decision 1 与 Decision 7 互斥（复用既有实现 vs `plan_path` 需新参数） | 成立：`post_archive.py:323-325` 硬编码 `.rddf/plans/<name>.md` 且仅在字段缺失时写；`repair.py:161-166` fallback 不写 plan_path | Decision 7：「归档侧入口带参数调用既有写入函数，**缺省行为不变**」+ Decision 1「不改 `_lib/archive.sh` 字节」 |
| F2 | 收口执行者落点未定 | 成立：B 稿 `:46` 脚本落 `skills/rdd-quick/scripts/` | Decision 1 定死落点（`_lib/` 侧）+ V-10 可机验归属判据 |
| F3 | 半完成态无持久表示 | 成立：`quick_history_schema.json:63-75`（三值 + `additionalProperties:false`）；`cleanup_context.sh:43-46` 只两值；spec 要求每次恰好一行 | Decision 6：既有 `unverified` + `verdict_summary.fail ≥ 1`；**也写一行**；不升 schema 的理由（ADR-0016）；`--reason` 第三值 |
| F4 | Decision 4 的 fallback 可达，产永久僵尸 | 部分成立（`phase0_approval.sh:584` handoff 写是 non-blocking） | Decision 4 补第三来源（磁盘事实）+ `--assume-mode-a` 逃生阀 |
| F5 | 记账面清单不完整 | 成立：四个函数全在 `archive_change` 内 | Decision 9（逐项表态）—— **第 1 轮只覆盖 4 项，第 2 轮补 6 项，见下** |
| F6 | `dispatch_quick_outcome` 与架构文档口径不一致 | 成立：`v4-pipeline-data-flow.md:466-468` vs `:600` vs `:601` | Decision 8（唯一写入方）+ 契约面表列三处互斥点 |
| F7 | V-5 恒假、V-8/V-3/V-9 不可机判 | 成立：`rddf_session_hooks.sh:412-427` 写 `sessions.json` | V-5 改「`changes[]` 无新增 + `roadmap-state.json` 逐字节 + `.rddf/wt/` 无新增」+ Decision 10 豁免；V-3/V-8/V-9 改判据形态 |
| F8 | 选项 C 的事实前提错误 | 成立：注册块在 case 1（`:421-478`），case 5（`:497-597`）不注册 | 背景「三个边界事实」第 1 条 + 选项 C 否决理由均改 |
| F9 | `SKILL.md` 硬约束与 mode (a) 矛盾，未列同步点 | 成立：`:253`/`:343`/`:345`/`:347` vs `:103`/`:107-124`/`:143` | 契约面表新增 SKILL.md 行（第 2 轮补 `:253`） |
| F10 | `cleanup_context.sh` 往审计日志写非 schema 行 | 成立：`:63-64` | 契约面表末行 + Decision 6 正文（第 2 轮从表中移入正文） |

### 形式变更（oracle 未提，本轮自查）

oracle 第 1 轮审的是「ADR-0047 文末长修订段」形态。自查发现该形态两处不合规约：

1. **超长**：ADR-0047 增补后 340 行，超「正文 ≤ 250 行」。
2. **形态**：该段实为**独立决策**（自带选项对比 / 后果 / Verification），不是对签批文字的勘误 —— 勘误形态（ADR-0066 段 A）适用的是事实性修正。

⇒ 改为本仓最新先例形态：**独立 ADR-0067 承载决策 + ADR-0047 只留指针**（同 ADR-0064 之于 ADR-0017）。ADR-0047 回到 220 行。

## oracle 第 2 轮（复审）：REJECT，F5 部分未闭合

复审只验 F1–F10 闭合 + 新 diff 是否引入新 BLOCKER。结论：

| 判据 | 结论 |
|---|---|
| R-1..R-4 | 闭合 |
| **R-5** | **未闭合** —— Decision 9 只覆盖 F5 点名的 4 项，`archive_change` 还有 6 步未表态：`close_issues_for_change_hook`（`:1364`）、`collect_l2_count_wrapper`（`:1390`）、`check_tasks_completion`（`:1387`）、tasks.md sidecar（`:1397-1408`）、`reflect_engine`（`:1417-1442`）、`git commit --amend`（`:1451-1453`）。其中 `collect_l2_count_wrapper` 经 `_lib/iteration/l2.py:10-12` **直接写 `iteration.json`**、`close_issues_for_change_hook` 属 issue 记账 —— 与 F5 同类 |
| R-6..R-10 | 闭合（附带低优先级：`:253` 漏项、Decision 6 正文位置） |
| R-N1 | 未引入三类新 BLOCKER |
| **R-N2** | 引入形式缺陷：ADR-0047 有**两个 `## 参考` 段** |

### 第 2 轮处置

| 项 | 处置 |
|---|---|
| F5 残余 6 步 | ✅ Decision 9 表补 6 行（含 `collect_l2_count_wrapper` 的「必须与 iteration 收口同批执行」、`git commit --amend` 的「必须排在 `post_archive_cleanup` 之后」）；表尾加「覆盖 `archive_change` 的全部步骤，逐个函数名可点数」的自我约束 |
| V-11 | ✅ 从「三项」扩为逐函数名断言（覆盖上表全部「必须复用」项） |
| R-N2 重复 `## 参考` | ✅ 删掉原段（保留含 ADR-0067 链接的末段） |
| `:253` 漏项（低） | ✅ 契约面表补入 |
| Decision 6 正文位置（低） | ✅ 「不得依赖审计日志每行合 schema」从契约面表移入 Decision 6 正文 |

## critic

**未执行** —— 模型不可用（`Model unavailable: commandcode/minimax/minimax-m4`）。按 `prompts/build.md` 的「审查者不可用时」走降级：

1. 执行 architect 的内置自检清单（下方）；
2. 在响应正文首行注明 `⚠️ 未启用 critic 审查`；
3. 不把「不可用」当成「通过」。

按「审查调用失败不重试」的规则（额度 / 模型类失败是持续态），未换模型重试。

### 内置自检 ①：必备四要素

| 要素 | 结论 |
|---|---|
| 元数据（Status / Date / Author / Parent / 关联 change / AC 映射） | ✅ Status / Date / Author / Amends（= Parent）/ 关联 change 齐；AC 映射写 `backlog: fix-rdd-quick-closeout-gaps` + 「立项后回填」—— 符合「change 未立项时允许暂缺」 |
| 选项对比表 ≥ 3 行，每行含结论 + 理由 | ✅ 6 行（A 采纳 / B–F 否决，各带理由） |
| 独立「后果 / 代价」章（正面 / 负面 / 风险） | ✅ 含正面 / 负面 / 风险 / **回滚**（回滚为本轮自查后补，原缺） |
| Verification 章 = 前瞻判据 | ✅ 12 条 V，明写「前瞻判据；change 立项后由 planner 映射」 |

### 内置自检 ②：arch 档 BLOCKER 四类

| 类别 | 结论 |
|---|---|
| 与已签批 ADR 冲突且未走取代流程 | ✅ 无 —— ADR-0067 是**增补**（Amends 字段明写「不取代」），ADR-0047 有指针段；ADR-0048 §3b 是 mode (a) 的来源不是冲突；D8 四锁经核验不在 Decision 7 的改动面内（`post_archive.py` / `repair.py` 都不在四锁清单） |
| 决策缺备选方案 / 取舍理由 / 回滚路径 | ✅ 本轮自查后齐（回滚路径原缺，已补） |
| 文档内对同一决策自相矛盾 | ✅ Decision 2（两段完成）/ 6（半完成写 `unverified`）/ 8（outcome 联动）三者自洽；Decision 4（三来源 + 不依赖单一来源）与 Decision 5（cleanup 最后跑）是**防御性冗余**不是矛盾（前者说「别只靠一个」，后者说「让那个也仍在」） |
| 把未决问题写成已决 | ✅ Decision 9 第 2 轮已改为逐个函数名可点数；「部分复用」的 `archive_gate_check` 逐门写明等价物 |

### 内置自检 ③：arch 档 SHOULD_FIX 六类

| 类别 | 结论 |
|---|---|
| 决策陈述被稀释（正文 → 决策+后果+备选不足一半） | ✅ 201 行；Decision 90 行 + 备选 11 行 + 后果 29 行 = 130 行 > 半 |
| 过程日志混入决策文档 | ✅ 本轮自查已修 —— 「审稿记录」章（oracle 10 条表）移出到本文件，ADR 只留「审稿」段一行指针 |
| 缺独立后果 / 代价章 | ✅ 有 |
| Verification 只写实测日志无前瞻判据 | ✅ 全前瞻 |
| 元数据头膨胀 | ✅ 本轮自查已修 —— Status 从「Accepted（2026-12-09，oracle 第 1 轮 REJECT → 10 条 finding 全部闭合，见文末…）」精简为「Accepted（2026-12-09）」+ 一行审稿指针 |
| 一篇 ADR 承载多个独立决策点 | ✅ 10 条 Decision 均服务于「mode (a) 收口语义」这一个决策；Decision 9 的「归档侧步骤取舍」不是独立决策点（它是同一决策的实施边界） |

## 探针记录（探针不可用 ⇒ 交回）

`subagent({agent: "critic"})` 返回 `Model unavailable: commandcode/minimax/minimax-m4`。属**模型类持续性失败**，按规则不重试。

## 遗留清扫（本次范围内）

- 无 TODO / FIXME / 注释掉的代码 / 临时日志 / 被 skip 的测试（本次只改文档）。
- 引用行号逐条核对：`post_archive.py:244-262`（fallback）/ `:323-325`（plan_path）/ `:189`（sync）、`repair.py:120` / `:161-166`、`builder_handoff.py:57`（枚举）/ `:117-123`（校验）、`phase0_approval.sh:421-478`（case 1）/ `:497-597`（case 5）/ `:584`（非阻断写）、`archive.sh:699`（gate）/ `:715-719`（verifier contract）/ `:721-734`（tasks 门）/ `:736-752`（二次归档守卫）/ `:1195`（preflight）/ `:1258-1453`（archive_change 全段）/ `:1321`/`:1329`/`:1364`/`:1376`/`:1380-1381`/`:1387`/`:1390`/`:1397-1408`/`:1417-1442`/`:1451-1453`/`:1521-1566`（mark_iteration_archived）/ `:1553-1554`（python 桥只传 sha）、`l2.py:10-12`、`quick_history_schema.json:63-75`/`:49-57`、`cleanup_context.sh:43-46`/`:63-64`、`rddf_session_hooks.sh:412-427`、`SKILL.md:32`/`:45-58`/`:103`/`:107-124`/`:143`/`:253`/`:343`/`:345`/`:347`、`post_archive_cleanup.sh:120` —— 全部核对无误。
- ADR-0067 一处路径笔误（`.rdfd` → `.rddf`）已修；ADR-0047 重复 `## 参考` 段已删。

## 下游待办（不由 architect 做）

`fix-rdd-quick-closeout-gaps` 立项时需同步修正 B 稿三处（`planner` 写集）：

1. `.rddf/improvements/fix-rdd-quick-closeout-gaps.md:46` 的脚本落点 `skills/rdd-quick/scripts/finalize_archive.sh` → 改到 `_lib/` 侧（`_lib/quick_closeout.sh` 或等价 `rddf` 子命令），否则与 Decision 1 / V-10 冲突。
2. 同文件 `:38` 的「二次归档用 archive 目录前置判定」→ 改为「复用 `archive_gate_check` 的二次归档守卫（`:736-752`）」，避免 quick 侧重实现守卫（与 R1 的「单一实现」相反）。
3. AC 清单需对齐 ADR-0067 的 V-1..V-12（当前 AC-1..AC-9 缺 V-10 归属判据、V-11 步骤复用、V-12 improvement 迁移）。
